## 2026-11-30 - Phase 1, step 2a: extraction pipeline (fake LLM)
**Changed:** `core/llm.py` (provider interface), `core/fake_llm.py`, `extraction/backup.py` (prompt, JSON validation, one retry
with the error, `ExtractionError`), `extraction/verify.py` (evidence quotes must appear in the document; invented quotes downgrade
stated to inferred, conflicting to missing), synthetic sample RFP with traps, `tests/unit/test_extraction.py`.
Schema: added `server_count` (needed to represent the 150 vs 145 conflict).
**Decided:** a rejected reply is retried once with the validation error; logs carry counts and error types only.
**Verified:** (paste your pytest and ruff results). Sandbox: ruff, mypy, 27 tests clean.
**Not done:** real model call (step 2b); documents longer than the model's context; extraction in smaller passes if a
small model needs it.

## 2026-11-30 - LLM provider decision
**Decided:** Gemini API for development (no Anthropic key); native endpoint; synthetic data only on the unpaid tier (ADR 0003 amended).
**Open items:** create the key and add it to `.env`; confirm the company network allows calls to Google's API; choose the model from the key's list.

# Roadmap (revised 2026-11-30: product first)

## Phase 1 - Working end-to-end prototype (thin slice)
Upload RFP/BOQ (PDF, DOCX, XLSX) -> extract content -> LLM extracts requirements -> identify missing
information -> clarification questions -> preliminary solution -> draft BOM. Basic Streamlit page.
Synthetic documents and a synthetic product catalog.

| Step | What | Status |
|---|---|---|
| 1 | Requirements schema (typed envelope, backup domain model, tests) | **Verified:** `python -m pytest -q`: 18 passed (9 earlier, 9 schema). Empty `BackupRequirements` reports 18 missing fields, starting with workloads. `ruff format` and `ruff check` clean. mypy not run locally (blocked); sandbox run was clean. |
| 2 | LLM interface and one extraction call on a plain-text RFP | Blocked on LLM provider decision |
| 3 | Gap detection and clarification questions | - |
| 4 | Document parsing (PDF, DOCX, XLSX with page and cell references) | - |
| 5 | Recommendation and draft BOM from the synthetic catalog | - |
| 6 | Streamlit page wrapping the pipeline | - |

Exit: the reference case runs end to end and produces every output, with each unverified claim flagged.

## Phase 2 - Intelligence
Document normalization; vendor knowledge base with hybrid RAG, reranking and citations (ADR 0004);
deterministic calculators; HLD, LLD, proposal and SOW generation; evaluation datasets and quality tests.
A small RAG is introduced early in this phase, once document-to-requirements works.

## Phase 3 - Application platform
Registration and login; roles; chat history and project persistence; document management; multi-user
(ADR 0007). Database migrations (Alembic) arrive here.

## Phase 4 - More solution domains
Backup (Veeam) first, then further domains as skills with their own calculators.

## Hard rules
- The LLM never invents SKUs, prices, or technical specifications; missing approved data is flagged
  "needs confirmation".
- Numbers come from tested calculators or are labeled estimates.
- Docs ship with code (ADR 0006).

## Reference case
Mixed environment: VMware virtual machines plus physical Windows and Linux servers, about 150 servers and
450 TB, 30-day retention. Proxy sizing applies to the virtual part only.

## Status
Foundation done: repo, Docker + pgvector, config, logging, tests, ADRs, build log.