import json
from pathlib import Path
from typing import Any

import pytest

from presales.core.fake_llm import FakeLLM
from presales.core.llm import LLMError
from presales.extraction.backup import ExtractionError, extract_backup_requirements
from presales.schemas import (
    BackupRequirements,
    Dataset,
    DatasetType,
    Evidence,
    Extracted,
    NotStatedError,
    Status,
    Workload,
    WorkloadType,
)

SAMPLE = Path("data/samples/synthetic/rfp_abc_enterprises.txt").read_text(encoding="utf-8")


def ev(snippet: str, location: str = "section 2") -> Evidence:
    assert snippet in SAMPLE, f"test quote is not in the sample document: {snippet}"
    return Evidence(document="rfp_abc_enterprises.txt", location=location, quote=snippet)


def stated_int(value: int, unit: str, evidence: Evidence) -> Extracted[int]:
    return Extracted[int](
        value=value, unit=unit, status=Status.STATED, confidence=0.9, evidence=[evidence]
    )


def good_requirements() -> BackupRequirements:
    return BackupRequirements(
        workloads=[
            Workload(
                type=WorkloadType.VMWARE_VM,
                count=stated_int(
                    90, "servers", ev("90 virtual machines running on VMware vSphere")
                ),
            )
        ],
        total_data_tb=Extracted[float](
            value=450.0,
            unit="TB",
            status=Status.STATED,
            confidence=0.95,
            evidence=[ev("Total protected data is 450 TB")],
        ),
        retention_daily_days=stated_int(
            30, "days", ev("Backups must be retained for 30 days", "section 3.2")
        ),
    )


def test_happy_path_fills_fields_and_leaves_gaps_missing() -> None:
    llm = FakeLLM([good_requirements().model_dump_json()])
    result = extract_backup_requirements(SAMPLE, llm, document_name="rfp_abc_enterprises.txt")
    req = result.requirements
    assert result.attempts == 1 and result.flagged == []
    assert req.total_data_tb.stated_value() == 450.0
    assert req.retention_daily_days.stated_value() == 30
    assert "rpo_hours" in req.missing_fields()
    assert "total_data_tb" not in req.missing_fields()


def test_prompt_contains_the_document() -> None:
    llm = FakeLLM([good_requirements().model_dump_json()])
    extract_backup_requirements(SAMPLE, llm)
    assert "Total protected data is 450 TB" in llm.prompts[0]


def test_invalid_json_is_retried_with_the_error() -> None:
    llm = FakeLLM(["this is not json", good_requirements().model_dump_json()])
    result = extract_backup_requirements(SAMPLE, llm)
    assert result.attempts == 2
    assert "previous reply was rejected" in llm.prompts[1]


def test_schema_violation_is_retried() -> None:
    bad: dict[str, Any] = BackupRequirements().model_dump(mode="json")
    bad["total_data_tb"] = {"value": 450.0, "unit": "TB", "status": "stated", "confidence": 0.9}
    llm = FakeLLM([json.dumps(bad), good_requirements().model_dump_json()])  # no evidence
    assert extract_backup_requirements(SAMPLE, llm).attempts == 2


def test_gives_up_after_max_attempts() -> None:
    with pytest.raises(ExtractionError):
        extract_backup_requirements(SAMPLE, FakeLLM(["nope", "still nope"]), max_attempts=2)


def test_provider_errors_are_not_swallowed() -> None:
    with pytest.raises(LLMError):
        extract_backup_requirements(SAMPLE, FakeLLM([]))


def test_invented_quote_is_downgraded_to_inferred() -> None:
    req = BackupRequirements(
        total_data_tb=Extracted[float](
            value=450.0,
            unit="TB",
            status=Status.STATED,
            confidence=0.95,
            evidence=[
                Evidence(document="d", location="s2", quote="the customer has 450 TB of data")
            ],
        )
    )
    result = extract_backup_requirements(SAMPLE, FakeLLM([req.model_dump_json()]))
    field = result.requirements.total_data_tb
    assert field.status is Status.INFERRED and field.confidence <= 0.4
    assert result.flagged and result.flagged[0].startswith("total_data_tb")
    with pytest.raises(NotStatedError):
        field.stated_value()


def test_quote_matching_ignores_case_and_extra_whitespace() -> None:
    req = BackupRequirements(
        total_data_tb=Extracted[float](
            value=450.0,
            unit="TB",
            status=Status.STATED,
            confidence=0.9,
            evidence=[
                Evidence(document="d", location="s2", quote="TOTAL  protected   data is 450 TB")
            ],
        )
    )
    result = extract_backup_requirements(SAMPLE, FakeLLM([req.model_dump_json()]))
    assert result.flagged == []
    assert result.requirements.total_data_tb.status is Status.STATED


def test_conflicting_server_count_survives_when_both_quotes_are_real() -> None:
    req = BackupRequirements(
        server_count=Extracted[int](
            status=Status.CONFLICTING,
            confidence=0.5,
            evidence=[
                ev("approximately 150 servers"),
                ev("Servers to be protected | 145", "section 4"),
            ],
        )
    )
    result = extract_backup_requirements(SAMPLE, FakeLLM([req.model_dump_json()]))
    assert result.requirements.server_count.status is Status.CONFLICTING


def test_conflict_with_an_invented_quote_becomes_missing() -> None:
    req = BackupRequirements(
        server_count=Extracted[int](
            status=Status.CONFLICTING,
            confidence=0.5,
            evidence=[
                ev("approximately 150 servers"),
                Evidence(document="d", location="x", quote="made up"),
            ],
        )
    )
    result = extract_backup_requirements(SAMPLE, FakeLLM([req.model_dump_json()]))
    assert result.requirements.server_count.status is Status.MISSING


def test_file_servers_are_a_dataset_and_workloads_add_up() -> None:
    workloads = [
        Workload(
            type=WorkloadType.VMWARE_VM,
            count=stated_int(90, "servers", ev("90 virtual machines running on VMware vSphere")),
        ),
        Workload(
            type=WorkloadType.PHYSICAL_WINDOWS,
            count=stated_int(35, "servers", ev("35 physical Windows servers")),
        ),
        Workload(
            type=WorkloadType.PHYSICAL_LINUX,
            count=stated_int(25, "servers", ev("25 physical Linux servers")),
        ),
    ]
    dataset = Dataset(
        type=DatasetType.FILE_SHARE,
        servers=stated_int(2, "servers", ev("The two file servers alone hold")),
        data_tb=Extracted[float](
            value=120.0,
            unit="TB",
            status=Status.STATED,
            confidence=0.9,
            evidence=[ev("hold 120,000 GB of unstructured data")],
        ),
    )
    reply = BackupRequirements(workloads=workloads, datasets=[dataset]).model_dump_json()
    result = extract_backup_requirements(SAMPLE, FakeLLM([reply]))
    req = result.requirements
    assert result.flagged == []
    assert sum(w.count.stated_value() for w in req.workloads) == 150
    assert req.datasets[0].data_tb.stated_value() == 120.0


def test_empty_workload_rows_are_removed() -> None:
    req = BackupRequirements(
        workloads=[
            Workload(
                type=WorkloadType.VMWARE_VM,
                count=stated_int(
                    90, "servers", ev("90 virtual machines running on VMware vSphere")
                ),
            ),
            Workload(type=WorkloadType.HYPERV_VM),  # nothing found: a placeholder row
            Workload(type=WorkloadType.OTHER),
        ]
    )
    result = extract_backup_requirements(SAMPLE, FakeLLM([req.model_dump_json()]))
    assert result.pruned == 2
    assert [w.type for w in result.requirements.workloads] == [WorkloadType.VMWARE_VM]


def test_a_deferred_answer_is_rejected_for_a_category_field() -> None:
    bad = BackupRequirements().model_dump(mode="json")
    bad["target_storage"] = {
        "value": "to be proposed by bidder",
        "status": "stated",
        "confidence": 1.0,
        "evidence": [
            {
                "document": "d",
                "location": "section 4",
                "quote": "Backup repository capacity | to be proposed by bidder",
            }
        ],
    }
    good = BackupRequirements(
        total_data_tb=Extracted[float](
            value=450.0,
            unit="TB",
            status=Status.STATED,
            confidence=0.9,
            evidence=[ev("Total protected data is 450 TB")],
        )
    )
    llm = FakeLLM([json.dumps(bad), good.model_dump_json()])
    result = extract_backup_requirements(SAMPLE, llm)
    assert result.attempts == 2  # the free-text value was rejected, then the model corrected it
    assert result.requirements.target_storage.status is Status.MISSING
