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

## Step 3: Normalize and Load a Local Subset

The Step 3 load path uses the existing schema and keeps the first database load small and
auditable. Normalize raw rows first:

```bash
make normalize-data
```

This writes:

```text
data/processed/complaints_subset.jsonl
data/processed/recalls_subset.jsonl
data/processed/manufacturer_communications_subset.jsonl
```

Then load the artifacts:

```bash
make load-subset
make db-counts
```

Filtered counts are available:

```bash
PYTHONPATH=src python3 -m garagelens.cli db-counts --make FORD --model "BRONCO SPORT" --model-year 2021
```

By default, `normalize-data` and `load-subset` use the local development allowlist. Pass
`--full` only when intentionally processing all artifact records or all raw source rows.

Practical stable keys:

- complaints: ODI number plus make, model, model year, and component
- recalls: campaign number, or record ID fallback, plus make, model, model year, and
  component
- manufacturer communications: document ID, or NHTSA ID fallback, plus make, model,
  model year, and component
- RAG documents: source type, source ID, make, model, model year, and component

Complaint ODI numbers can repeat for multiple components, so the loader does not treat
ODI number alone as unique.

## Step 4: Local Embeddings and Retrieval

Step 4 stores one local vector per embedded `rag_documents` row in
`document_embeddings`. The current vector column is `vector(768)` and is intended for:

```text
text-embedding-nomic-embed-text-v1.5
```

Check the live embedding model before writing vectors:

```bash
make embedding-check
```

Embed a bounded subset:

```bash
PYTHONPATH=src python3 -m garagelens.cli embed-documents \
  --make FORD \
  --model "BRONCO SPORT" \
  --model-year 2021 \
  --limit 300
```

Inspect coverage:

```bash
make embedding-counts
```

Retrieval uses pgvector cosine distance:

```sql
document_embeddings.embedding <=> CAST(:query_vector AS vector)
```

The retrieval command embeds the query locally, joins `document_embeddings` to
`rag_documents`, applies filters for vehicle, component, and source type, and writes:

- one `retrieval_runs` row per query
- one `retrieval_results` row per returned document

Answer generation is intentionally deferred until retrieval quality can be inspected.

## Step 5: Evidence-Backed Answer Generation

Step 5 writes `answer_runs` after a retrieval-backed generation flow. Each answer run is
linked to the `retrieval_runs` row that produced the evidence:

- `query`: the user question
- `answer`: the generated local Gemma answer
- `generation_model`: the configured LM Studio generation model
- `retrieval_run_id`: the retrieval trace used for grounding
- `metadata_json`: prompt version, evidence counts, allowed citations, cited sources,
  unknown citations, citation audit status, and retrieval result count

The answer generator does not query raw tables directly and does not add outside context
to the prompt. It uses only the retrieved `rag_documents` in the linked retrieval run.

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
