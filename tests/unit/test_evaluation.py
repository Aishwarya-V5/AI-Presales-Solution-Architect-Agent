import json
from pathlib import Path
from typing import Any

from presales.core.fake_llm import FakeLLM
from presales.evaluation.cases import EvalCase, load_cases
from presales.evaluation.runner import run_case
from presales.evaluation.scoring import (
    Outcome,
    Score,
    format_summary,
    score_requirements,
    summarize,
    values_match,
)
from presales.schemas import (
    BackupRequirements,
    Dataset,
    DatasetType,
    Evidence,
    Extracted,
    Status,
    Workload,
    WorkloadType,
)

EV = Evidence(document="d", location="s1", quote="q")
EVAL_DIR = Path("data/eval")


def stated(value: float | bool | str, unit: str | None = None) -> Extracted[Any]:
    return Extracted(value=value, unit=unit, status=Status.STATED, confidence=0.9, evidence=[EV])


def outcome_of(scores: list[Score], item: str) -> Outcome:
    return next(s.outcome for s in scores if s.item == item)


def test_nothing_found_in_a_document_with_nothing_scores_perfectly() -> None:
    case = next(c for c in load_cases(EVAL_DIR) if c.name == "vague_request")
    scores = score_requirements(BackupRequirements(), case.key)
    assert all(s.outcome is Outcome.HIT for s in scores)


def test_nothing_found_in_a_rich_document_is_all_misses() -> None:
    case = next(c for c in load_cases(EVAL_DIR) if c.name == "abc_enterprises")
    scores = score_requirements(BackupRequirements(), case.key)
    assert outcome_of(scores, "total_data_tb") is Outcome.MISS
    assert outcome_of(scores, "workloads.vmware_vm") is Outcome.MISS
    assert outcome_of(scores, "rpo_hours") is Outcome.HIT  # correctly missing


def test_a_value_where_the_document_has_none_is_an_invention() -> None:
    req = BackupRequirements(rpo_hours=stated(1.0, "hours"))
    assert outcome_of(score_requirements(req, {}), "rpo_hours") is Outcome.INVENTION


def test_wrong_value_and_wrong_status_are_told_apart() -> None:
    key = {
        "fields": {
            "total_data_tb": {"status": "stated", "value": 450},
            "server_count": {"status": "conflicting"},
        }
    }
    req = BackupRequirements(total_data_tb=stated(120.0, "TB"), server_count=stated(150, "servers"))
    scores = score_requirements(req, key)
    assert outcome_of(scores, "total_data_tb") is Outcome.WRONG_VALUE
    assert outcome_of(scores, "server_count") is Outcome.WRONG_STATUS


def test_several_statuses_can_be_accepted() -> None:
    key = {"fields": {"site_count": {"status": ["stated", "inferred"], "value": 2}}}
    inferred = Extracted[int](value=2, unit="sites", status=Status.INFERRED, confidence=0.5)
    req = BackupRequirements(site_count=inferred)
    assert outcome_of(score_requirements(req, key), "site_count") is Outcome.HIT


def test_value_matching_rules() -> None:
    assert values_match(450, 452.0) and not values_match(450, 500)  # 1% tolerance
    assert values_match("tape", "legacy tape-based product")
    assert values_match(True, True) and not values_match(True, 1)  # booleans must be exact
    assert not values_match(False, True)


def test_workload_rows_of_the_same_type_are_added_and_extras_are_inventions() -> None:
    key = {"workloads": {"physical_windows": 10}}
    req = BackupRequirements(
        workloads=[
            Workload(type=WorkloadType.PHYSICAL_WINDOWS, count=stated(5, "servers")),
            Workload(type=WorkloadType.PHYSICAL_WINDOWS, count=stated(5, "servers")),
            Workload(type=WorkloadType.HYPERV_VM, count=stated(3, "servers")),
        ]
    )
    scores = score_requirements(req, key)
    assert outcome_of(scores, "workloads.physical_windows") is Outcome.HIT
    assert outcome_of(scores, "workloads.hyperv_vm") is Outcome.INVENTION


def test_datasets_are_scored_by_data_size() -> None:
    req = BackupRequirements(
        datasets=[Dataset(type=DatasetType.FILE_SHARE, data_tb=stated(120.0, "TB"))]
    )
    scores = score_requirements(req, {"datasets": {"file_share": 120}})
    assert outcome_of(scores, "datasets.file_share") is Outcome.HIT


def test_every_case_has_a_valid_answer_key() -> None:
    fields = set(BackupRequirements().extracted_fields())
    statuses = {s.value for s in Status}
    cases = load_cases(EVAL_DIR)
    assert len(cases) >= 4
    for case in cases:
        for name, spec in case.key.get("fields", {}).items():
            assert name in fields, f"{case.name}: unknown field {name}"
            listed = spec["status"] if isinstance(spec["status"], list) else [spec["status"]]
            assert set(listed) <= statuses, f"{case.name}: bad status for {name}"
        for kind in case.key.get("workloads", {}):
            WorkloadType(kind)
        for kind in case.key.get("datasets", {}):
            DatasetType(kind)


def test_runner_scores_each_run_and_counts_failures() -> None:
    case = EvalCase("tiny", "Total protected data is 450 TB.", {"fields": {}})
    good = BackupRequirements().model_dump_json()
    pauses: list[float] = []
    result = run_case(
        case,
        FakeLLM([good, "garbage", "garbage", good]),
        runs=3,
        pause_seconds=2,
        sleep=pauses.append,
    )
    assert len(result.runs) == 2 and result.failures == 1
    assert pauses == [2, 2]


def test_summary_counts_and_report_lists_only_problem_items() -> None:
    key = {"fields": {"total_data_tb": {"status": "stated", "value": 450}}}
    good = score_requirements(BackupRequirements(total_data_tb=stated(450.0, "TB")), key)
    bad = score_requirements(BackupRequirements(), key)
    summary = summarize([good, bad])
    assert summary.per_item["total_data_tb"]["hit"] == 1
    assert summary.per_item["total_data_tb"]["miss"] == 1
    text = format_summary("demo", summary)
    assert "total_data_tb: hit 1/2" in text and "rpo_hours" not in text


def test_answer_key_files_are_valid_json() -> None:
    for path in EVAL_DIR.glob("*.expected.json"):
        json.loads(path.read_text(encoding="utf-8"))


def test_problem_report_shows_expected_and_actual() -> None:
    from presales.evaluation.report import describe_problems

    row = {
        "item": "rto_hours",
        "outcome": "wrong_status",
        "expected": "conflicting",
        "actual": "stated 2",
    }
    ok = {"item": "total_data_tb", "outcome": "hit", "expected": "stated", "actual": "stated"}
    report = {"cases": {"initech": {"runs": [[row, ok], [row, ok]]}, "clean": {"runs": [[ok]]}}}
    lines = describe_problems(report)
    assert lines == [
        "initech:",
        "  rto_hours [wrong_status] x2: expected conflicting; got stated 2",
    ]
