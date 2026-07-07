# GarageLens

GarageLens is a local-first RAG project for exploring public vehicle safety data from
the National Highway Traffic Safety Administration (NHTSA).

The project is designed as a portfolio-quality engineering case study: ingestion,
normalization, metadata modeling, retrieval, evidence grounding, and evaluation all live
in one inspectable local stack.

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

Planned local components:

- Postgres with pgvector for structured records and embedding storage
- Python ingestion, normalization, and document-building pipelines
- Local embedding and generation adapters, such as SentenceTransformers or Ollama
- Reproducible retrieval and answer evaluation harnesses

## Data Sources

The initial source plan focuses on official NHTSA data:

- Owner complaints: messy user narratives for semantic retrieval
- Recalls: official safety recall records for high-confidence evidence
- Manufacturer communications / TSBs: service communication records for issue context

See [docs/data_sources.md](docs/data_sources.md) for the detailed source inventory.

## Planned Architecture

The project is organized as a staged RAG pipeline:

1. Download public NHTSA source files into `data/raw/`.
2. Extract and inspect raw layouts.
3. Normalize vehicles, complaints, recalls, and manufacturer communications.
4. Build grounded RAG documents with stable source metadata.
5. Embed documents locally and store vectors in pgvector.
6. Retrieve evidence for questions and generate answers with citations.
7. Evaluate retrieval quality, grounding, and answer usefulness.

See [docs/architecture.md](docs/architecture.md), [docs/rag_plan.md](docs/rag_plan.md),
and [docs/eval_plan.md](docs/eval_plan.md).

## Setup

Requirements:

- Python 3.11+
- Docker and Docker Compose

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

## Start Postgres

Start the local Postgres database with pgvector enabled:

```bash
docker compose up -d postgres
```

The default connection string is:

```text
postgresql+psycopg://garagelens:garagelens@localhost:5432/garagelens
```

Stop the database:

```bash
docker compose down
```

## Current CLI Placeholders

After installing the package, the scaffold supports these commands:

```bash
python -m garagelens.cli download-data
python -m garagelens.cli inspect-data
python -m garagelens.cli normalize-data
python -m garagelens.cli retrieve
python -m garagelens.cli eval
```

The commands are intentionally conservative right now. They describe planned behavior and
fail clearly where a real implementation has not been added.

Equivalent Make targets are also available:

```bash
make download-data
make inspect-data
make normalize-data
make retrieve
make eval
```

## Development Commands

```bash
make test
make lint
make format
make db-up
make db-down
```

## Roadmap

- Initialize Alembic migrations and create the first normalized tables.
- Implement NHTSA source downloaders with checksums and raw download manifests.
- Add parsers for complaints, recalls, and manufacturer communications.
- Create document builders with citation-ready metadata.
- Add local embedding adapters and pgvector storage.
- Implement retrieval runs and result logging.
- Add answer generation using a local model provider.
- Build an evaluation set for retrieval, grounding, and answer quality.
- Optionally add a FastAPI backend and lightweight local UI.
