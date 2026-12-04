from presales.gaps.backup_rules import RULES
from presales.gaps.engine import generate_questions, to_markdown
from presales.gaps.models import Priority, Question, QuestionKind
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

EV_A = Evidence(document="rfp.txt", location="section 2", quote="approximately 150 servers")
EV_B = Evidence(document="rfp.txt", location="section 4", quote="Servers to be protected | 145")


def stated_int(value: int, unit: str = "servers") -> Extracted[int]:
    return Extracted[int](
        value=value, unit=unit, status=Status.STATED, confidence=0.9, evidence=[EV_A]
    )


def stated_float(value: float, unit: str) -> Extracted[float]:
    return Extracted[float](
        value=value, unit=unit, status=Status.STATED, confidence=0.9, evidence=[EV_A]
    )


def fields_of(questions: list[Question]) -> list[str]:
    return [q.field for q in questions]


def test_every_extracted_field_has_a_rule() -> None:
    # Adding a field to the schema without deciding how to ask about it fails here.
    assert set(BackupRequirements().extracted_fields()) <= set(RULES)


def test_empty_requirements_ask_about_everything_most_important_first() -> None:
    questions = generate_questions(BackupRequirements())
    assert len(questions) == len(RULES) + 1  # every field, plus the workloads question
    assert questions[0].priority is Priority.CRITICAL
    assert questions[-1].priority is Priority.OPTIONAL
    ranks = [list(Priority).index(q.priority) for q in questions]
    assert ranks == sorted(ranks)


def test_stated_values_produce_no_question() -> None:
    req = BackupRequirements(total_data_tb=stated_float(450.0, "TB"))
    assert "total_data_tb" not in fields_of(generate_questions(req))


def test_conflict_question_shows_both_quotes_and_comes_first() -> None:
    req = BackupRequirements(
        server_count=Extracted[int](
            status=Status.CONFLICTING, confidence=0.5, evidence=[EV_A, EV_B]
        )
    )
    questions = generate_questions(req)
    first = questions[0]
    assert first.kind is QuestionKind.CONFLICTING and first.field == "server_count"
    assert "approximately 150 servers" in first.text and "section 4" in first.text
    assert len(first.evidence) == 2


def test_inferred_value_is_asked_as_a_confirmation() -> None:
    req = BackupRequirements(
        site_count=Extracted[int](
            value=2,
            unit="sites",
            status=Status.INFERRED,
            confidence=0.5,
            note="primary and DR site",
            evidence=[EV_A],
        )
    )
    q = next(q for q in generate_questions(req) if q.field == "site_count")
    assert q.kind is QuestionKind.INFERRED
    assert "is 2 (primary and DR site)" in q.text and "confirm" in q.text


def test_workload_counts_that_do_not_add_up_are_flagged() -> None:
    req = BackupRequirements(
        server_count=stated_int(150),
        workloads=[
            Workload(type=WorkloadType.VMWARE_VM, count=stated_int(90)),
            Workload(type=WorkloadType.PHYSICAL_LINUX, count=stated_int(35)),
        ],
    )
    q = next(q for q in generate_questions(req) if q.kind is QuestionKind.CROSS_CHECK)
    assert "add up to 125" in q.text and "150" in q.text
    assert q.priority is Priority.CRITICAL


def test_workload_counts_that_add_up_raise_no_cross_check() -> None:
    req = BackupRequirements(
        server_count=stated_int(125),
        workloads=[
            Workload(type=WorkloadType.VMWARE_VM, count=stated_int(90)),
            Workload(type=WorkloadType.PHYSICAL_LINUX, count=stated_int(35)),
        ],
    )
    assert not [q for q in generate_questions(req) if q.kind is QuestionKind.CROSS_CHECK]


def test_datasets_larger_than_the_total_are_flagged() -> None:
    req = BackupRequirements(
        total_data_tb=stated_float(100.0, "TB"),
        datasets=[Dataset(type=DatasetType.FILE_SHARE, data_tb=stated_float(120.0, "TB"))],
    )
    q = next(q for q in generate_questions(req) if q.kind is QuestionKind.CROSS_CHECK)
    assert "120 TB" in q.text and "100 TB" in q.text


def test_a_workload_row_without_a_count_asks_how_many() -> None:
    req = BackupRequirements(workloads=[Workload(type=WorkloadType.HYPERV_VM)])
    texts = [q.text for q in generate_questions(req) if q.field == "workloads"]
    assert texts == ["How many hyperv vm servers are there?"]


def test_same_input_gives_the_same_questions() -> None:
    req = BackupRequirements(server_count=stated_int(150))
    assert generate_questions(req) == generate_questions(req)


def test_markdown_groups_by_priority_and_numbers_questions() -> None:
    questions = generate_questions(BackupRequirements())
    md = to_markdown(questions, customer="ABC Enterprises")
    assert md.startswith("# Clarification questions for ABC Enterprises")
    assert md.index("## Critical") < md.index("## Important") < md.index("## Optional")
    assert "1. " in md and f"{len(questions)}. " in md and "*Why we ask:* " in md


def test_markdown_for_no_questions_says_so() -> None:
    assert "No open questions." in to_markdown([])
