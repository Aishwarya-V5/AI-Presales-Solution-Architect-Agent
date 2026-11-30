# Roadmap (revised 2026-11-30: product first)

## Phase 1 - Working end-to-end prototype (thin slice)
Upload RFP/BOQ (PDF, DOCX, XLSX) -> extract content -> LLM extracts requirements -> identify missing
information -> clarification questions -> preliminary solution -> draft BOM. Basic Streamlit page.
Synthetic documents and a synthetic product catalog.

| Step | What | Status |
|---|---|---|
| 1 | Requirements schema (typed envelope, backup domain model, tests) | Next |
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