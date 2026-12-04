"""Requirements for the backup and disaster-recovery domain (ADR 0009)."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, model_validator

from presales.schemas.requirements import Extracted, Status, missing


class WorkloadType(StrEnum):
    VMWARE_VM = "vmware_vm"
    HYPERV_VM = "hyperv_vm"
    PHYSICAL_WINDOWS = "physical_windows"
    PHYSICAL_LINUX = "physical_linux"
    OTHER = "other"


class DatasetType(StrEnum):
    FILE_SHARE = "file_share"
    DATABASE = "database"
    OTHER = "other"


class StorageTarget(StrEnum):
    DISK = "disk"
    OBJECT_STORAGE = "object_storage"
    TAPE = "tape"
    CLOUD = "cloud"
    HYBRID = "hybrid"


class LicensingModel(StrEnum):
    SUBSCRIPTION = "subscription"
    PERPETUAL = "perpetual"
    NO_PREFERENCE = "no_preference"


class Workload(BaseModel):
    """A kind of machine to protect. Counts across workloads add up to the server count."""

    type: WorkloadType
    count: Extracted[int] = Field(default_factory=missing)
    data_tb: Extracted[float] = Field(default_factory=missing)


class Dataset(BaseModel):
    """Data held ON the workloads. Its servers are already counted in `workloads`."""

    type: DatasetType
    servers: Extracted[int] = Field(default_factory=missing)  # how many servers hold it
    data_tb: Extracted[float] = Field(default_factory=missing)


# Canonical unit per field. Extraction must convert (for example GB to TB) before filling the envelope.
EXPECTED_UNITS: dict[str, str] = {
    "server_count": "servers",
    "total_data_tb": "TB",
    "daily_change_rate_pct": "%",
    "annual_growth_pct": "%",
    "retention_daily_days": "days",
    "retention_weekly_weeks": "weeks",
    "retention_monthly_months": "months",
    "retention_yearly_years": "years",
    "rpo_hours": "hours",
    "rto_hours": "hours",
    "wan_bandwidth_mbps": "Mbps",
}


class BackupRequirements(BaseModel):
    workloads: list[Workload] = Field(default_factory=list)
    datasets: list[Dataset] = Field(default_factory=list)
    server_count: Extracted[int] = Field(default_factory=missing)
    total_data_tb: Extracted[float] = Field(default_factory=missing)
    daily_change_rate_pct: Extracted[float] = Field(default_factory=missing)
    annual_growth_pct: Extracted[float] = Field(default_factory=missing)
    retention_daily_days: Extracted[int] = Field(default_factory=missing)
    retention_weekly_weeks: Extracted[int] = Field(default_factory=missing)
    retention_monthly_months: Extracted[int] = Field(default_factory=missing)
    retention_yearly_years: Extracted[int] = Field(default_factory=missing)
    rpo_hours: Extracted[float] = Field(default_factory=missing)
    rto_hours: Extracted[float] = Field(default_factory=missing)
    immutability_required: Extracted[bool] = Field(default_factory=missing)
    encryption_required: Extracted[bool] = Field(default_factory=missing)
    dr_required: Extracted[bool] = Field(default_factory=missing)
    site_count: Extracted[int] = Field(default_factory=missing)
    wan_bandwidth_mbps: Extracted[float] = Field(default_factory=missing)
    target_storage: Extracted[StorageTarget] = Field(default_factory=missing)
    existing_backup_product: Extracted[str] = Field(default_factory=missing)
    licensing_preference: Extracted[LicensingModel] = Field(default_factory=missing)

    @model_validator(mode="after")
    def _check_units(self) -> BackupRequirements:
        for name, unit in EXPECTED_UNITS.items():
            field: Extracted[Any] = getattr(self, name)
            if field.value is not None and field.unit != unit:
                raise ValueError(f"{name} must use unit {unit!r}, got {field.unit!r}")
        return self

    def extracted_fields(self) -> dict[str, Extracted[Any]]:
        return {
            name: value
            for name in type(self).model_fields
            if isinstance(value := getattr(self, name), Extracted)
        }

    def missing_fields(self) -> list[str]:
        """Names of fields still to be found. Input to gap detection (step 3)."""
        names = [n for n, f in self.extracted_fields().items() if f.status is Status.MISSING]
        if not self.workloads:
            names.insert(0, "workloads")
        return names
