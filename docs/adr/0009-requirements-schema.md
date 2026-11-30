# ADR 0009: Requirements schema
- Status: accepted
- Date: 2026-11-30

## Context
Every pipeline stage reads or writes the extracted requirements. Loose text would make each stage
re-interpret the RFP. The agent must separate what the customer stated from what it guessed.

## Options considered
A. One typed Pydantic model per domain, sharing a common envelope.
B. A generic key-value list with field definitions as data.

## Decision
Option A. Each extracted fact is wrapped in an envelope: value, unit, status, confidence, and evidence.
- Status values: stated, inferred, missing, conflicting, needs_confirmation.
- Evidence: source location (document, page or sheet, cell or table) plus a short quote. Quotes live in
  the database only and never in logs.
- A value with status other than stated cannot flow into a BOM as if it were stated.
- The backup domain model describes a mix of workload types (VMware VM, Hyper-V VM, physical Windows,
  physical Linux, databases, file shares), total data size, change and growth rates, retention, RPO/RTO,
  immutability, encryption, sites and WAN, DR, target storage, and licensing preference.

## Consequences
A new domain needs a new model class (about 30 lines). The envelope, evidence handling, and downstream
stages stay generic. A data-driven option B can be added on top later if domains must be added without code.