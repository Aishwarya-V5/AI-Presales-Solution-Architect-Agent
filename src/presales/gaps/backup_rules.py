"""Which questions to ask for the backup domain, and how important each one is.

This is the file a presales engineer should review and edit. One entry per field: how critical it
is, how to name it, the question to ask when it is missing, and why the answer matters.
"""

from __future__ import annotations

from dataclasses import dataclass

from presales.gaps.models import Priority

C, I, O = Priority.CRITICAL, Priority.IMPORTANT, Priority.OPTIONAL


@dataclass(frozen=True)
class FieldRule:
    priority: Priority
    label: str  # used inside conflict and confirmation wording
    question: str  # asked when the field is missing
    why: str


WORKLOADS_RULE = FieldRule(
    C,
    "workload types",
    "Which kinds of servers must be protected (VMware, Hyper-V, physical Windows, physical Linux) "
    "and how many of each?",
    "Decides agents, proxies, and licensing.",
)

RULES: dict[str, FieldRule] = {
    "server_count": FieldRule(
        C,
        "the number of servers",
        "How many servers must be protected in total?",
        "Sets licensing and the number of backup jobs.",
    ),
    "total_data_tb": FieldRule(
        C,
        "the total data size",
        "What is the total amount of data to protect, in TB?",
        "Sets repository capacity.",
    ),
    "daily_change_rate_pct": FieldRule(
        C,
        "the daily change rate",
        "What percentage of the data changes each day?",
        "Drives the size of incremental backups and repository capacity.",
    ),
    "retention_daily_days": FieldRule(
        C,
        "the daily retention",
        "For how many days must daily restore points be kept?",
        "Retention multiplies the backup storage needed.",
    ),
    "rpo_hours": FieldRule(
        C,
        "the RPO",
        "What is the recovery point objective (RPO): how much data loss, in hours, is acceptable?",
        "Sets backup frequency and replication design.",
    ),
    "rto_hours": FieldRule(
        C,
        "the RTO",
        "What is the recovery time objective (RTO): how many hours may a restore take?",
        "Sets restore performance and the architecture.",
    ),
    "annual_growth_pct": FieldRule(
        I,
        "the annual data growth",
        "What annual data growth do you expect?",
        "The repository must cover growth over the contract term.",
    ),
    "immutability_required": FieldRule(
        I,
        "the immutability requirement",
        "Must backup copies be immutable (protected from deletion and ransomware)?",
        "Restricts which storage targets can be used.",
    ),
    "encryption_required": FieldRule(
        I,
        "the encryption requirement",
        "Must backup data be encrypted in transit and at rest?",
        "Affects licensing, key management, and performance.",
    ),
    "dr_required": FieldRule(
        I,
        "the disaster recovery requirement",
        "Is disaster recovery to a second site required?",
        "Adds a second site, replication, and network requirements.",
    ),
    "site_count": FieldRule(
        I,
        "the number of sites",
        "How many sites are involved, and which is primary and which is DR?",
        "Sets how many repositories and backup components are needed.",
    ),
    "wan_bandwidth_mbps": FieldRule(
        I,
        "the WAN bandwidth",
        "What bandwidth is available between the sites, in Mbps?",
        "Decides whether replication or offsite copies fit the backup window.",
    ),
    "target_storage": FieldRule(
        I,
        "the backup target storage",
        "What backup storage is preferred or available (disk, object storage, tape, cloud)?",
        "Decides the repository type and the hardware in the BOM.",
    ),
    "retention_weekly_weeks": FieldRule(
        O,
        "the weekly retention",
        "For how many weeks must weekly restore points be kept?",
        "Adds to the backup storage needed.",
    ),
    "retention_monthly_months": FieldRule(
        O,
        "the monthly retention",
        "For how many months must monthly restore points be kept?",
        "Adds to the backup storage needed.",
    ),
    "retention_yearly_years": FieldRule(
        O,
        "the yearly retention",
        "For how many years must yearly restore points be kept?",
        "Adds to the backup storage needed.",
    ),
    "existing_backup_product": FieldRule(
        O,
        "the existing backup product",
        "Is there an existing backup product, and what should happen to it?",
        "Affects migration scope and licensing.",
    ),
    "licensing_preference": FieldRule(
        O,
        "the licensing model",
        "Do you prefer subscription or perpetual licensing?",
        "Affects the licensing lines in the BOM.",
    ),
}
