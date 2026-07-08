# Database

GarageLens uses local Postgres with pgvector for structured NHTSA records, source-aware
RAG documents, vector storage, retrieval logs, answer logs, and eval results.

## Preferred Setup: Docker Desktop

Install Docker Desktop, then start the database:

```bash
make db-up
make db-check
```

The Docker image is `pgvector/pgvector:pg16`. The container initialization script runs:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Default connection string:

```text
postgresql+psycopg://garagelens:garagelens@localhost:5432/garagelens
```

Apply migrations after the readiness check passes:

```bash
PYTHONPATH=src python3 -m alembic upgrade head
```

## Fallback Setup: Homebrew Postgres

If Docker is unavailable, install and run Postgres locally, then install pgvector for that
Postgres instance. Set `DATABASE_URL` in `.env` to the local database.

Then run:

```bash
make db-check
PYTHONPATH=src python3 -m alembic upgrade head
```

If Docker is missing, `make db-check` prints:

```text
Docker was not found. Either install Docker Desktop and rerun `make db-up`, or run Postgres locally via Homebrew and set DATABASE_URL.
```

Tests do not require Docker, Postgres, or pgvector by default.

## Schema Foundation

The first Alembic migration creates:

- `raw_downloads`
- `vehicles`
- `complaints`
- `recalls`
- `manufacturer_communications`
- `rag_documents`
- `document_embeddings`
- `retrieval_runs`
- `retrieval_results`
- `answer_runs`
- `eval_cases`
- `eval_runs`
- `eval_results`

The first fully shaped tables are complaints, recalls, manufacturer communications,
unified RAG documents, document embeddings, retrieval runs, and retrieval results.

`document_embeddings.embedding` is `vector(768)` for the default
`BAAI/bge-base-en-v1.5` embedding model. Switching to `BAAI/bge-small-en-v1.5` requires a
schema change to `vector(384)` or a separate embedding table/column.

Useful indexes are included for vehicle filters, source type, component, source date, and
embedding-to-document joins. A vector ANN index is intentionally deferred until real
embeddings exist and the project can choose the right index type and parameters from
observed data volume.

## Why Postgres + pgvector

GarageLens is a local-first RAG portfolio project. Postgres keeps normalized records,
RAG documents, retrieval traces, answer traces, and eval results in one inspectable local
database. pgvector keeps vector retrieval local too, instead of hiding retrieval behavior
inside a hosted vector database.

That makes the system easier to audit:

- source rows can be traced to RAG documents
- metadata filters can be expressed in SQL
- retrieval results can be persisted and evaluated
- no paid API or managed vector store is required
