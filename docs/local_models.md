# Local Models

GarageLens uses local models only. The project should not call OpenAI, Anthropic, or
other paid hosted model APIs for generation or embeddings.

## Local Generation

Generation is planned through LM Studio's OpenAI-compatible local server.

Default configuration:

```env
LMSTUDIO_BASE_URL=http://localhost:1234/v1
LMSTUDIO_MODEL=google/gemma-4-31b-qat
LMSTUDIO_API_KEY=lm-studio
```

The base URL must include `/v1`. A LAN IP is fine for a local workstation setup, but it
belongs in `.env`, not in source code.

Check LM Studio readiness:

```bash
make llm-check
```

This calls `GET {LMSTUDIO_BASE_URL}/models` and reports connection failures without a
stack trace. It does not generate answers.

## Local Embeddings

Embeddings use SentenceTransformers locally, not LM Studio.

Default configuration:

```env
EMBEDDING_PROVIDER=sentence_transformers
EMBEDDING_MODEL=BAAI/bge-base-en-v1.5
EMBEDDING_DIM=768
```

The default database schema uses `vector(768)` to match `BAAI/bge-base-en-v1.5`.

A faster fallback is:

```env
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
EMBEDDING_DIM=384
```

Switching to `bge-small-en-v1.5` requires a schema change to `vector(384)` or a separate
embedding table/column. Do not mix dimensions in the current `document_embeddings`
column.

Inspect embedding configuration without loading a model:

```bash
make embedding-info
```

To intentionally load the configured model:

```bash
PYTHONPATH=src python3 -m garagelens.cli embedding-info --load
```

The `--load` path may download weights if the model is not already cached. Normal tests
and readiness checks do not load or download embedding models.
