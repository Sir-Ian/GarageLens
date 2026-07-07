# RAG Plan

GarageLens should demonstrate retrieval-augmented generation as an engineered system, not
as a single prompt around loose text files.

## Document Construction

Each normalized source record should become one or more `rag_documents` with:

- Stable document ID
- Source type: complaint, recall, or manufacturer communication
- Source record ID
- Model year, make, model, and optional trim metadata
- Component tags from source fields
- Event, report, or publication dates where available
- Citation text suitable for answer grounding
- Clean body text optimized for retrieval

## Retrieval Strategy

Start with a simple local embedding search over pgvector, then add filtering and logging:

- Vehicle filters: make, model, model year
- Evidence filters: complaints, recalls, manufacturer communications
- Component filters: powertrain, electrical, brakes, airbags, steering, visibility
- Date filters where useful
- Top-k retrieval with persisted scores and ranks

Later improvements can include:

- Hybrid lexical plus vector retrieval
- Query rewriting for make/model/component extraction
- Reranking with a local cross-encoder
- Per-source retrieval budgets so recalls do not get drowned out by complaints

## Answer Grounding

Answers should distinguish evidence types:

- "Owner complaints commonly mention..."
- "NHTSA recall records show..."
- "Manufacturer communications describe..."

The system should avoid unsupported claims. If evidence is thin, the answer should say so
and show what was searched.

## Local Model Extension Points

Embedding providers should be adapter-based so the project can support local options such
as:

- SentenceTransformers
- Ollama embeddings
- Other local embedding servers

Generation should follow the same pattern. No hosted LLM provider is part of the initial
design.
