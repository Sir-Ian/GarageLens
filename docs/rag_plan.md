# RAG Plan

GarageLens should demonstrate retrieval-augmented generation as an engineered local
system, not as one prompt wrapped around loose text files.

## Pipeline

```text
NHTSA raw files
  ↓
Raw profile
  ↓
Normalize complaints/recalls/communications
  ↓
Unified rag_documents
  ↓
Local BGE embeddings
  ↓
Postgres pgvector retrieval
  ↓
Metadata filters + vector search
  ↓
LM Studio/Gemma answer generation
  ↓
Evidence-backed buyer summary
  ↓
Eval harness
```

Key design principle:

```text
RAG quality should come from document shaping, metadata, retrieval, source weighting, and evals. The LLM should not be asked to compensate for bad retrieval.
```

## Current Foundation

Step 2 adds:

- streaming raw-file profiling into `data/artifacts/raw_profile.json`
- local Postgres/pgvector readiness checks
- Alembic schema foundation for normalized records, documents, embeddings, retrieval logs,
  answer logs, and eval logs
- LM Studio configuration and readiness checks
- SentenceTransformers/BGE embedding configuration without a full embedding job

Step 3 adds:

- streaming raw readers for NHTSA ZIP files without permanent extraction
- normalized complaints, recalls, and manufacturer communication records
- a safe default vehicle allowlist for local development
- JSONL artifacts under `data/processed/`
- Postgres loading for `complaints`, `recalls`, `manufacturer_communications`, and
  `rag_documents`
- `db-counts` with optional vehicle filters

Embeddings and generation remain out of scope for Step 3.

Step 4 adds:

- LM Studio OpenAI-compatible embeddings as the default provider
- `embedding-check` to verify the live vector dimension before writing data
- bounded `embed-documents` jobs over persisted `rag_documents`
- embedding coverage counts by model, vehicle, and source type
- pgvector cosine-distance retrieval with metadata filters
- persisted `retrieval_runs` and `retrieval_results`

Generation remains out of scope for Step 4. Retrieval quality should be inspected before
Gemma is asked to write an answer.

Step 5 adds:

- answer generation through LM Studio/Gemma
- prompts that include only retrieved `rag_documents`
- evidence grouping for complaints, recalls, and manufacturer communications
- source-ID citation instructions and citation auditing
- persisted `answer_runs` linked to the `retrieval_runs` row used for the answer

## Document Construction

Each normalized source record should become one or more `rag_documents` with:

- source type: complaint, recall, or manufacturer communication
- source record ID, such as complaint ODI number, recall campaign number, or TSB/document ID
- model year, make, model, and component metadata
- event, report, received, or publication dates where available
- risk flags extracted from source fields
- citation-ready metadata
- body and `search_text` optimized for retrieval

The unified document layer is the main contract between ingestion and retrieval.

Current Step 3 document shaping:

- Complaint title: `Complaint: {year} {make} {model} {component}`
- Recall title: `Recall: {year} {make} {model} {component} campaign {campaign}`
- Manufacturer communication title:
  `Manufacturer Communication: {year} {make} {model} {component}`
- `search_text` starts with a clear source type and repeats exact metadata fields before
  the prose summary sections.

This keeps semantic retrieval useful later while preserving structured metadata for exact
SQL filters.

## Retrieval Strategy

Start with a simple local embedding search over pgvector, then add filtering and logging:

- vehicle filters: make, model, model year
- evidence filters: complaints, recalls, manufacturer communications
- component filters: powertrain, electrical, brakes, airbags, steering, visibility
- date filters where useful
- top-k retrieval with persisted scores and ranks

Current Step 4 retrieval embeds the query through LM Studio using
`text-embedding-nomic-embed-text-v1.5`, searches `document_embeddings.embedding` with
pgvector cosine distance, joins to `rag_documents`, applies metadata filters, and records
the run/result rows. It prints ranked evidence rows instead of generating an LLM answer.

Later improvements can include:

- hybrid lexical plus vector retrieval
- query rewriting for make/model/component extraction
- reranking with a local cross-encoder
- per-source retrieval budgets so recalls do not get drowned out by complaints

## Answer Grounding

Answers should distinguish evidence types:

- "Owner complaints commonly mention..."
- "NHTSA recall records show..."
- "Manufacturer communications describe..."

The system should avoid unsupported claims. If evidence is thin, the answer should say so
and show what was searched.

Current Step 5 answer generation follows these guardrails:

- run retrieval first and pass only retrieved documents into the answer prompt
- label every evidence item with a short official-source citation key such as
  `[complaint:11414378]`
- instruct Gemma to cite source IDs for factual claims
- separate answer sections for owner complaints, official recalls, and manufacturer
  communications
- persist `answer_runs` with prompt version, evidence counts, allowed citations, cited
  sources, unknown citations, and citation audit status

Citation auditing verifies that generated citations point to retrieved source IDs. It is
not a full semantic faithfulness proof, so human review and evals remain important.

## Eval Direction

Eval cases should exercise realistic buyer and owner questions:

- one-vehicle buyer summaries
- issue-specific complaint clustering
- recall and communication lookup
- compare-and-contrast questions across similar vehicles

Retrieval evals should verify that the right source types and documents are found before
answer generation is judged.
