# ADR 0008: Product-first delivery order
- Status: accepted
- Date: 2026-11-30

## Context
Early work went to environment, database, and authentication design. The brief's deliverable is a working
Presales AI Portal, and the risky unknowns are extraction quality and recommendation quality.

## Decision
Build a thin end-to-end slice first (upload, extract, gaps, questions, recommendation, draft BOM), then
deepen intelligence (RAG, calculators, HLD/LLD, evaluation), then the platform (auth, roles, history,
multi-user per ADR 0007), then more domains. Start with synthetic documents and a synthetic catalog.
The reference case is a mixed environment (VMware VMs plus physical servers).

## Consequences
Nothing is persisted per user in Phase 1. Accounts and Row-Level Security are built in Phase 3 against a
schema that already exists. Revisit if real users are needed before Phase 3.