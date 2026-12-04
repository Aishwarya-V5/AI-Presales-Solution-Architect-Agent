# ADR 0010: Persistence with SQLAlchemy 2.0 and Alembic
- Status: accepted
- Date: 2026-12-02

## Context
The database (Postgres 17 with pgvector) is running but unused. Cases, documents, requirements, questions, chunks, and later users
and chats must be saved. Schema changes must be versioned and reproducible.

## Options considered
1. Raw psycopg with hand-written SQL and migrations.
2. SQLModel (pydantic and SQLAlchemy combined).
3. SQLAlchemy 2.0 (sync) with Alembic migrations.

## Decision
Option 3. The domain models stay in pydantic; SQLAlchemy models only describe storage. Extracted requirements are stored as a JSON
column, so adding a schema field needs no migration. Tables for relations and ownership (cases, documents, users). pgvector columns
via the `pgvector` package. LangGraph checkpoints keep using psycopg directly, in the same database.

## Consequences
Typed queries and parameterized SQL (no string-built SQL with customer text). Every schema change is a migration file in Git.
Two model layers (pydantic domain, SQLAlchemy storage) need a small mapping step. Check that both packages install under the
laptop's Application Control policy before relying on them.