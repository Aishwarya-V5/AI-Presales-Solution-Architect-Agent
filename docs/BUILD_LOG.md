## 2026-12-04 - Held-out evaluation
**Result:** tuned cases 99% (243/246); held-out contoso_rfq 100% (60/60), northwind_traders 95% (63/66); all six 98.4%.
0 inventions and 0 wrong values on 372 scored items. Distractor numbers and unit conversions handled correctly.
**Weakness:** a figure that differs between narrative and an annex table is often reported as stated (abc server_count 1/3, northwind
total_data_tb 3/3). Occasional bare numbers in nested fields (`datasets.0.servers`), recovered by retry.
**Backlog:** focused "conflict scan" call merged in code; prompt clarification for nested objects. No more tuning on these cases.
**Caveat:** two held-out documents, three runs each, all written by the same author.

**Decided:** persistence uses SQLAlchemy 2.0 (sync) and Alembic, added at the persistence step (ADR 0010). Not installed yet.

## 2026-12-01 - Extraction cleanup after live runs
**Changed:** empty workload/dataset rows are removed in code (`prune_empty_entries`) and the prompt says to list only mentioned types;
the Gemini client remembers a schema rejection; `httpx` request lines are quiet.
**Findings:** the split works live (workloads 90/35/25, file shares as a dataset). A 503 was retried successfully. Output is not
perfectly repeatable at temperature 0: `site_count` changed from stated to inferred and a text value changed between runs.
**Next:** an evaluation harness (several runs against an answer key) before relying on any single run.
**Verified:** (paste your pytest and run output).

## 2026-11-30 - Phase 1, step 2a: extraction pipeline (fake LLM)
**Changed:** `core/llm.py` (provider interface), `core/fake_llm.py`, `extraction/backup.py` (prompt, JSON validation, one retry
with the error, `ExtractionError`), `extraction/verify.py` (evidence quotes must appear in the document; invented quotes downgrade
stated to inferred, conflicting to missing), synthetic sample RFP with traps, `tests/unit/test_extraction.py`.
Schema: added `server_count` (needed to represent the 150 vs 145 conflict).
**Decided:** a rejected reply is retried once with the validation error; logs carry counts and error types only.
**Verified:** `python -m pytest -q`: 39 passed. `python scripts/check_gemini.py`: key and network OK, 49 models, structured reply from
`gemini-2.5-flash`. `python scripts/run_extraction.py` on the synthetic RFP (two runs, identical results): 1 attempt, 0 flagged quotes.
Correct on every trap: server count conflicting (150 vs 145), total data 450 TB (not the 120,000 GB file-server figure), RPO and change
rate missing, RTO 4 hours, 90/35/25 workloads. 21-40 s per run, 7k-12k tokens (thinking tokens vary).
**Findings:** Gemini rejects the full schema ("too many states for serving"); the client falls back to schema-in-prompt JSON mode and the
schema rules still validate the result. Confidence is 1.00 on every field, so it is informational only. File shares are listed next to
platform workloads, which double-counts servers.
**Decided:** development model is `gemini-2.5-flash`. Model comparison deferred until there is more than one sample document.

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