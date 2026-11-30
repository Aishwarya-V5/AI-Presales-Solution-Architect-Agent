# Architecture (v0.2, 2026-11-30)

## Style
Modular monolith: one deployable, strict internal module boundaries (ADR 0001). Product first (ADR 0008).

## Layers
```mermaid
flowchart TD
  UI[Streamlit portal] --> API[FastAPI]
  API --> ORCH[LangGraph orchestrator]
  ORCH --> ING[Ingestion]
  ORCH --> EXT[Extraction and gaps]
  ORCH --> SIZ[Sizing and BOM]
  ORCH --> RAG[RAG and drafts]
  ING --> FS[(File storage)]
  EXT --> LLM[LLM provider]
  RAG --> LLM
  RAG --> PG[(Postgres + pgvector)]
  EXT --> PG
  SIZ --> PG
```

## Case flow
```mermaid
flowchart LR
  A[Upload] --> B[Parse] --> C[Extract] --> D[Check gaps]
  D -- missing info --> Q[Ask the user] --> C
  D -- complete --> E[Recommend] --> F[Draft BOM] --> G[Documents] --> H[Human review]
```
LLM steps: extract, recommend, documents. Code, rules, or a person: upload, parse, gap check, BOM, review.

## Modules
| Module | Responsibility | Phase |
|---|---|---|
|extraction | prompt, validate, verify quotes, per domain | 1 |
| core | config, logging (built); database and LLM client | 0-1 |
| schemas | Requirements envelope and domain models (ADR 0009) | 1 |
| ingestion | PDF/Excel/DOCX to text and tables with source references | 1 |
| graph | LangGraph orchestration; plain functions first | 1-2 |
| sizing, skills | Calculators and per-domain skills | 2 |
| rag | Chunking, embeddings, hybrid retrieval, rerank (ADR 0004) | 2 |
| generators | HLD, LLD, proposal, SOW | 2 |
| api, ui | FastAPI and Streamlit; thin, no business logic | 1 (basic), 3 (auth) |

Dependency rule: api and ui call graph; graph calls the stage modules; stage modules use core and schemas.

## Data
- Raw uploads stored outside the database by SHA-256; Postgres holds a pointer.
- Two corpora, never mixed: case chunks (customer-private, filtered by case) and knowledge-base chunks
  (shared vendor knowledge).
- Multi-user isolation by Row-Level Security (ADR 0007), built in Phase 3.

## Environment
Postgres 17 + pgvector in Docker on 127.0.0.1:5433. LLM provider selected by configuration.
Logging: structlog, stdout only, no document text (ADR 0006 and the 2026-11-26 logging policy).