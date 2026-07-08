# Architecture

GarageLens is planned as a local-first RAG system with separate stages for raw data,
normalized source records, RAG document construction, retrieval, answer generation, and
evaluation.

## Local Runtime

- Python 3.11+ for ingestion, normalization, retrieval, and evaluation code
- Postgres for source records, pipeline metadata, and run logs
- pgvector for locally generated embeddings
- Docker Compose for the database
- SQLAlchemy or psycopg for database access
- Alembic for schema migrations
- Pydantic for settings and schema validation
- pytest and Ruff for local quality checks

## Pipeline Flow

1. Download public NHTSA files into `data/raw/nhtsa/`.
2. Record file metadata in `raw_downloads`, including source type and checksums.
3. Extract raw records into source-specific staging logic.
4. Normalize vehicles and source records into relational tables.
5. Build citation-ready `rag_documents`.
6. Create local embeddings and write vectors to `document_embeddings`.
7. Run retrieval queries and persist `retrieval_runs` plus `retrieval_results`.
8. Generate grounded answers and persist `answer_runs`.
9. Run eval cases and persist `eval_runs` plus `eval_results`.

## Planned Tables

### `raw_downloads`

Tracks each downloaded public source file, its origin, local path, checksum, timestamp,
and source-specific metadata.

### `vehicles`

Canonical vehicle records keyed by model year, make, model, and eventually trim or series
when the source data supports it.

### `complaints`

Owner complaint records with complaint IDs, vehicle references, component fields,
incident dates, failure mileage, narrative text, and source metadata.

### `recalls`

Official NHTSA recall records with recall numbers, campaign metadata, affected vehicle
references, component, consequence, remedy, and report dates.

### `manufacturer_communications`

Manufacturer communication and TSB-like records with communication IDs, vehicle
references, components, summaries, dates, and source document metadata.

### `rag_documents`

Chunked, retrieval-ready text generated from normalized source records. Each document
should include source type, source ID, vehicle metadata, component tags, date fields, and
citation metadata.

### `document_embeddings`

Vector rows for `rag_documents`, including embedding provider, model name, vector
dimension, created timestamp, and embedding values stored with pgvector.

### `retrieval_runs`

One row per retrieval request, including query text, filters, retrieval strategy,
embedding model, reranking settings, and runtime metadata.

### `retrieval_results`

The ranked document results returned for a retrieval run, including score, rank, and
matching strategy details.

### `answer_runs`

One row per generated answer, linked to the retrieval run used for grounding. Metadata
captures the prompt version, evidence counts, allowed citations, cited sources, unknown
citations, and citation-audit status.

### `eval_cases`

Curated evaluation questions with expected source types, target vehicles, relevant
concepts, and notes about what good evidence should include.

### `eval_runs`

Execution metadata for an evaluation pass, including code version, retrieval settings,
local model settings, and run timestamp.

### `eval_results`

Per-case metrics and notes, such as recall hit rate, complaint coverage, citation
grounding, answer faithfulness, and manual review fields.

## First Implementation Boundary

The initial scaffold defines the project shape, configuration, database connection
helpers, source inventory, CLI placeholders, and smoke tests. Ingestion, normalization,
embedding, retrieval, and generation are implemented incrementally with visible tests and
database migrations where schema changes are needed.
