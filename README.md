# GarageLens

GarageLens is a local-first RAG project for exploring public vehicle safety data from
the National Highway Traffic Safety Administration (NHTSA).

The project is designed as a portfolio-quality engineering case study: ingestion,
normalization, metadata modeling, retrieval, evidence grounding, and evaluation all live
in one inspectable local stack.

## Current Status

GarageLens now has an end-to-end local demo path:

- download, inspect, and profile official NHTSA source files
- normalize a controlled vehicle subset into complaints, recalls, and manufacturer
  communications
- load normalized records into Postgres with pgvector and build unified `rag_documents`
- embed documents locally through LM Studio or a SentenceTransformers fallback
- retrieve balanced evidence across source types
- generate citation-audited answers from retrieved documents only
- run retrieval and answer evals
- serve a FastAPI backend and React/Vite portfolio demo UI

The default workflow stays intentionally small and local-first so the stack can be
reproduced, inspected, and extended without paid APIs or hosted vector databases.

## Why This Exists

Vehicle safety data is public, useful, and messy in exactly the ways that make RAG
systems interesting. Owner complaints contain natural language with inconsistent wording.
Recalls provide higher-confidence official evidence. Manufacturer communications add a
service-bulletin-like layer that can help explain patterns before or outside recall scope.

GarageLens uses that dataset to demonstrate practical RAG engineering without depending
on hosted LLM APIs, paid data providers, or managed vector databases.

## Example Questions

- What should I know before buying a 2021 Ford Bronco Sport?
- What are common complaints for a 2017 Ford Focus transmission?
- Compare owner complaints and recalls between a 2018 BMW X3 and 2018 Audi Q5.
- Are there official recalls or manufacturer communications related to electrical issues
  on this model?

## Local-First Philosophy

GarageLens should run on a developer laptop. Public HTTP calls are allowed for downloading
official NHTSA data, but the core app should avoid paid APIs and hosted services.

Implemented local components:

- Postgres with pgvector for structured records and embedding storage
- Python ingestion, normalization, and document-building pipelines
- Local embeddings through LM Studio, with SentenceTransformers/BGE as an optional
  fallback
- Local generation through LM Studio's OpenAI-compatible server
- Reproducible retrieval and answer evaluation harnesses

## Data Sources

The initial source plan focuses on official NHTSA data:

- Owner complaints: messy user narratives for semantic retrieval
- Recalls: official safety recall records for high-confidence evidence
- Manufacturer communications / TSBs: service communication records for issue context

See [docs/data_sources.md](docs/data_sources.md) for the detailed source inventory.

## Architecture

The project is organized as a staged RAG pipeline:

1. Download public NHTSA source files into `data/raw/`.
2. Extract and inspect raw layouts.
3. Normalize vehicles, complaints, recalls, and manufacturer communications.
4. Build grounded RAG documents with stable source metadata.
5. Embed documents locally and store vectors in pgvector.
6. Retrieve evidence for questions and generate answers with citations.
7. Evaluate retrieval quality, grounding, and answer usefulness.

See [docs/architecture.md](docs/architecture.md), [docs/rag_plan.md](docs/rag_plan.md),
[docs/database.md](docs/database.md), [docs/local_models.md](docs/local_models.md), and
[docs/eval_plan.md](docs/eval_plan.md). The runnable local demo workflow is in
[docs/demo.md](docs/demo.md).

## Setup

Requirements:

- Python 3.11+
- Docker Desktop and Docker Compose for the preferred Postgres path
- Or a local Homebrew Postgres install with pgvector enabled

Create a virtual environment and install the project:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Create a local environment file:

```bash
cp .env.example .env
```

You can also run the setup target:

```bash
make setup
```

## Start Postgres

Preferred path: start the local Postgres database with pgvector enabled:

```bash
make db-up
make db-check
```

The default connection string is:

```text
postgresql+psycopg://garagelens:garagelens@localhost:5432/garagelens
```

Stop the database:

```bash
make db-down
```

If Docker is not installed, `make db-check` explains the fallback path: run Postgres
locally, install pgvector, and set `DATABASE_URL` in `.env`.

Apply migrations after Postgres is reachable:

```bash
PYTHONPATH=src python3 -m alembic upgrade head
```

## Step 1: Download NHTSA Data

Fetch the official public NHTSA source files into `data/raw/nhtsa/`, write download
metadata to `data/artifacts/download_manifest.jsonl`, and inspect the local files:

```bash
make setup
make download-data
make inspect-data
make profile-data
```

Equivalent Python commands:

```bash
python scripts/download_nhtsa_data.py
python scripts/download_nhtsa_data.py --force
python scripts/inspect_raw_files.py
python scripts/profile_raw_data.py
python -m garagelens.cli download-data
python -m garagelens.cli inspect-data
python -m garagelens.cli profile-data
```

The downloader streams each source to a temporary `.part` file before renaming it,
skips existing non-empty files by default, supports `--force`, and records file size,
SHA256 checksum, timestamp, status, and any error message in the manifest. The inspector
lists expected files by category, shows ZIP member names without extracting the archives,
prints the first 40 lines of data dictionaries, and reports missing required files.

The profiler streams ZIP members without extracting them, detects tab/comma delimiters,
captures row counts, headers, samples, field-count ranges, warnings, and writes:

```text
data/artifacts/raw_profile.json
```

## Step 2: Local RAG Foundation

Check database readiness:

```bash
make db-check
python scripts/check_db.py
PYTHONPATH=src python3 -m garagelens.cli db-check
```

Check local model configuration:

```bash
make llm-check
make embedding-info
PYTHONPATH=src python3 -m garagelens.cli embedding-info --load
```

`llm-check` uses LM Studio's local OpenAI-compatible `/models` endpoint. It does not
generate answers. `embedding-info` does not load or download the BGE model unless
`--load` is provided.

## Step 3: Normalize and Load a Local Subset

Step 3 proves the local ingestion path before embeddings. It streams raw NHTSA ZIP
members, normalizes complaints, recalls, and manufacturer communications, writes small
debuggable JSONL artifacts, loads them into Postgres, and creates unified
`rag_documents`.

The default is intentionally controlled: unless `--full` is provided, records are limited
to this local development allowlist:

```text
2021 FORD BRONCO SPORT
2017 FORD FOCUS
2021 TESLA MODEL Y
2018 BMW X3
2018 AUDI Q5
2022 TOYOTA RAV4
2020 HONDA CR-V
2019 JEEP WRANGLER
2020 HYUNDAI PALISADE
2020 CHEVROLET SILVERADO
```

Normalize the subset into local artifacts:

```bash
make normalize-data
PYTHONPATH=src python3 -m garagelens.cli normalize-data
python scripts/normalize_nhtsa_data.py
```

Useful filter options:

```bash
PYTHONPATH=src python3 -m garagelens.cli normalize-data --limit-per-source 10000
PYTHONPATH=src python3 -m garagelens.cli normalize-data --make FORD --model "BRONCO SPORT" --model-year 2021
PYTHONPATH=src python3 -m garagelens.cli normalize-data --full
```

Artifacts are written to:

```text
data/processed/complaints_subset.jsonl
data/processed/recalls_subset.jsonl
data/processed/manufacturer_communications_subset.jsonl
```

After Postgres is reachable and migrations are applied, load the artifacts and inspect
counts:

```bash
make load-subset
make db-counts
PYTHONPATH=src python3 -m garagelens.cli db-counts --make FORD --model "BRONCO SPORT" --model-year 2021
python scripts/load_nhtsa_subset.py
```

`normalize-data` and `load-subset` print rows scanned, matched, skipped, warnings, and
runtime. `load-subset` also prints inserted, updated, and upserted counts.

Each normalized record becomes one source-aware `rag_documents` row. Search text keeps
structured metadata for exact filtering, such as source type, vehicle, component, dates,
campaign number, risk flags, and the source summary. Embeddings are intentionally not
implemented in Step 3.

Known data issues for this stage:

- the recalls flat file can have variable columns across old and current rows
- manufacturer communication CSV and TSV records can overlap
- TSB rows can repeat across products and components
- model normalization and deduplication are future work
- complaint `ODINO` can repeat across components, so the practical stable key includes
  ODI number, vehicle, and component

## Step 4: Local Embeddings and Retrieval

Step 4 embeds persisted `rag_documents` with LM Studio's local OpenAI-compatible
embeddings endpoint, stores vectors in Postgres/pgvector, and retrieves evidence before
any answer generation is added.

Default embedding configuration:

```env
EMBEDDING_PROVIDER=lmstudio
EMBEDDING_MODEL=text-embedding-nomic-embed-text-v1.5
EMBEDDING_DIM=768
```

SentenceTransformers/BGE remains an optional fallback, but it is not the default for this
step. On this local Apple Silicon setup, SentenceTransformers/PyTorch failed because
`torch` was installed with x86_64 binaries. LM Studio embeddings avoid that issue while
keeping the stack fully local.

Check the live embedding endpoint and returned dimension:

```bash
make embedding-check
PYTHONPATH=src python3 -m garagelens.cli embedding-check
```

Embed a bounded vehicle subset:

```bash
PYTHONPATH=src python3 -m garagelens.cli embed-documents \
  --make FORD \
  --model "BRONCO SPORT" \
  --model-year 2021 \
  --limit 300
```

Embed every currently loaded RAG document for the demo 2021 Ford Bronco Sport:

```bash
PYTHONPATH=src python3 -m garagelens.cli embed-demo-vehicle
make embed-demo-vehicle
```

Without filters, `embed-documents` defaults to a safe 500-document limit. It skips
documents that already have an embedding for the configured model unless `--force` is
provided. When a run is not filtered to one source type, document selection is ordered
across complaints, recalls, and manufacturer communications before the limit is applied.
That keeps bounded jobs from being filled entirely by whichever source has the most rows.

Inspect coverage:

```bash
make embedding-counts
PYTHONPATH=src python3 -m garagelens.cli embedding-counts
```

The coverage report includes totals by model, by vehicle, by source type, and by
vehicle/source-type pair.

Retrieve evidence without generating an answer:

```bash
PYTHONPATH=src python3 -m garagelens.cli retrieve \
  --make FORD \
  --model "BRONCO SPORT" \
  --model-year 2021 \
  --query "engine stalling and loss of power" \
  --top-k 10
```

Retrieval embeds the query with the same local model, searches `document_embeddings`
joined to `rag_documents` using pgvector cosine distance, applies metadata filters, and
persists `retrieval_runs` and `retrieval_results`. The point is to inspect retrieval
quality before asking a local LLM to summarize. Without `--source-type`, retrieval
distributes `--top-k` across complaints, recalls, and manufacturer communications so
official sources are not drowned out by complaint volume.

## Step 5: Evidence-Backed Answer Generation

Step 5 generates answers with LM Studio/Gemma from retrieved documents only. The answer
path always runs retrieval first, passes only those retrieved documents into the prompt,
separates complaints, recalls, and manufacturer communications, asks Gemma to cite source
IDs, audits citations against the retrieved source IDs, and persists `answer_runs`.
Citation keys use the official source identifier, such as an ODI number, recall campaign
number, or manufacturer communication document ID.

Generate an answer from the local Bronco Sport evidence subset:

```bash
PYTHONPATH=src python3 -m garagelens.cli answer \
  --make FORD \
  --model "BRONCO SPORT" \
  --model-year 2021 \
  --query "engine stalling and loss of power" \
  --top-k 8
```

Equivalent script and Make target:

```bash
python scripts/answer_question.py --make FORD --model "BRONCO SPORT" --model-year 2021 --query "engine stalling and loss of power"
make answer
```

The generated prompt includes grouped evidence sections:

- owner complaints
- official recalls
- manufacturer communications

If a source type has no retrieved evidence, the answer should say so. If the generated
answer cites a source ID that was not retrieved, the command reports the citation audit
failure rather than hiding it.

The answer command also prints an `evidence_mix` block showing how many documents were
retrieved from each source type against the requested source budget.

Run the demo retrieval source-coverage eval:

```bash
PYTHONPATH=src python3 -m garagelens.cli eval-retrieval --top-k 9
make eval-retrieval
```

Run the answer eval or the full local demo workflow:

```bash
make eval-answer
make demo
```

## Portfolio Demo UI

GarageLens also includes a small local web demo:

- FastAPI backend: `POST /api/ask`
- React/Vite frontend in `frontend/`
- local LM Studio chat and embeddings
- local Postgres/pgvector retrieval

Start the local services:

```bash
make db-up
make db-check
make llm-check
make embedding-check
```

For the validated three-source demo path, make sure the Bronco Sport documents are
embedded:

```bash
make embed-demo-vehicle
```

Run the backend and frontend in two terminals:

```bash
make api
make frontend-dev
```

Then open `http://127.0.0.1:5173`.

The UI includes:

- year, make, model, and question fields
- a balanced retrieval toggle
- a `2021 KIA Stinger GT` preset
- a validated `2021 Ford Bronco Sport` sample
- grounded answer text
- evidence mix counts
- citation/source IDs
- evidence grouped by complaints, recalls, and manufacturer communications

The current controlled local dataset is already embedded for the Bronco Sport sample. The
Kia Stinger GT preset is present for demo exploration, but it may show the no-evidence
state unless matching local NHTSA rows have been normalized, loaded, and embedded.

## Current CLI Commands

After installing the package, the scaffold supports these commands:

```bash
python -m garagelens.cli download-data
python -m garagelens.cli inspect-data
python -m garagelens.cli profile-data
python -m garagelens.cli db-check
python -m garagelens.cli llm-check
python -m garagelens.cli embedding-info
python -m garagelens.cli embedding-check
python -m garagelens.cli normalize-data
python -m garagelens.cli load-subset
python -m garagelens.cli db-counts
python -m garagelens.cli embed-documents
python -m garagelens.cli embed-demo-vehicle
python -m garagelens.cli embedding-counts
python -m garagelens.cli retrieve
python -m garagelens.cli answer
python -m garagelens.cli eval
python -m garagelens.cli eval-retrieval
python -m garagelens.cli eval-answer
python -m garagelens.cli demo
```

Equivalent Make targets are also available:

```bash
make download-data
make inspect-data
make profile-data
make db-check
make llm-check
make embedding-info
make embedding-check
make normalize-data
make load-subset
make db-counts
make embed-documents
make embed-demo-vehicle
make embedding-counts
make retrieve
make balanced-retrieval
make answer
make balanced-answer
make eval
make eval-retrieval
make eval-answer
make demo
make api
make frontend-install
make frontend-dev
make frontend-build
```

## Development Commands

```bash
make test
make lint
make format
make db-up
make db-check
make db-down
```

## Roadmap

- Broaden the fixture/evaluation set beyond the current controlled demo vehicles.
- Improve model normalization and cross-source deduplication.
- Add more UI affordances for inspecting saved retrieval and answer runs.
