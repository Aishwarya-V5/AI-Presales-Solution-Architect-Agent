import pytest
from pydantic import ValidationError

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

EV = Evidence(document="rfp.pdf", location="p.3, table 1", quote="150 servers")
EV2 = Evidence(document="boq.xlsx", location="BOQ!C12", quote="120 servers")


def test_stated_needs_value_and_evidence() -> None:
    ok = Extracted[int](
        value=150, unit="servers", status=Status.STATED, confidence=0.9, evidence=[EV]
    )
    assert ok.stated_value() == 150
    with pytest.raises(ValidationError):
        Extracted[int](value=150, status=Status.STATED, confidence=0.9)  # no evidence
    with pytest.raises(ValidationError):
        Extracted[int](status=Status.STATED, confidence=0.9, evidence=[EV])  # no value


def test_missing_cannot_carry_a_value() -> None:
    with pytest.raises(ValidationError):
        Extracted[int](value=3, status=Status.MISSING, confidence=0.0)


def test_conflicting_needs_two_pieces_of_evidence() -> None:
    with pytest.raises(ValidationError):
        Extracted[int](status=Status.CONFLICTING, confidence=0.5, evidence=[EV])
    both = Extracted[int](status=Status.CONFLICTING, confidence=0.5, evidence=[EV, EV2])
    assert both.value is None


def test_only_stated_values_can_be_read_as_facts() -> None:
    guess = Extracted[int](value=150, status=Status.INFERRED, confidence=0.4, note="from BOQ rows")
    with pytest.raises(NotStatedError):
        guess.stated_value()


def test_confidence_bounds_and_quote_length() -> None:
    with pytest.raises(ValidationError):
        Extracted[int](status=Status.MISSING, confidence=1.5)
    with pytest.raises(ValidationError):
        Evidence(document="d", location="l", quote="x" * 201)


def test_empty_backup_requirements_are_all_missing() -> None:
    req = BackupRequirements()
    assert req.missing_fields()[0] == "workloads"
    assert "total_data_tb" in req.missing_fields()
    assert len(req.missing_fields()) == len(req.extracted_fields()) + 1


def test_filled_field_leaves_the_missing_list() -> None:
    req = BackupRequirements(
        total_data_tb=Extracted[float](
            value=450.0, unit="TB", status=Status.STATED, confidence=0.95, evidence=[EV]
        ),
        workloads=[Workload(type=WorkloadType.VMWARE_VM)],
    )
    assert "total_data_tb" not in req.missing_fields()
    assert "workloads" not in req.missing_fields()


def test_wrong_unit_is_rejected() -> None:
    with pytest.raises(ValidationError):
        BackupRequirements(
            total_data_tb=Extracted[float](
                value=450000.0, unit="GB", status=Status.STATED, confidence=0.9, evidence=[EV]
            )
        )


def test_json_roundtrip_and_schema_for_the_llm() -> None:
    req = BackupRequirements(workloads=[Workload(type=WorkloadType.PHYSICAL_LINUX)])
    assert BackupRequirements.model_validate_json(req.model_dump_json()) == req
    schema = BackupRequirements.model_json_schema()
    assert "total_data_tb" in schema["properties"]


def test_file_shares_are_datasets_not_workloads() -> None:
    with pytest.raises(ValidationError):
        Workload.model_validate({"type": "file_share"})
    dataset = Dataset(
        type=DatasetType.FILE_SHARE,
        data_tb=Extracted[float](
            value=120.0, unit="TB", status=Status.STATED, confidence=0.9, evidence=[EV]
        ),
    )
    req = BackupRequirements(datasets=[dataset])
    assert BackupRequirements.model_validate_json(req.model_dump_json()) == req
    assert "workloads" in req.missing_fields()  # datasets do not count as machines
