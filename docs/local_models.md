# Local Models

GarageLens uses local models only. The project should not call OpenAI, Anthropic, or
other paid hosted model APIs for generation or embeddings.

## Local Generation

Generation uses LM Studio's OpenAI-compatible local server.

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

Generate an evidence-backed answer:

```bash
PYTHONPATH=src python3 -m garagelens.cli answer \
  --make FORD \
  --model "BRONCO SPORT" \
  --model-year 2021 \
  --query "engine stalling and loss of power" \
  --top-k 8
```

The answer command uses local retrieval first, supplies only the retrieved documents to
Gemma, separates complaints/recalls/manufacturer communications, and persists
`answer_runs`.

## Local Embeddings

Embeddings use LM Studio's OpenAI-compatible local embeddings endpoint by default.

Default configuration:

```env
EMBEDDING_PROVIDER=lmstudio
EMBEDDING_MODEL=text-embedding-nomic-embed-text-v1.5
EMBEDDING_DIM=768
```

The default database schema uses `vector(768)` to match
`text-embedding-nomic-embed-text-v1.5`.

Check the live embedding endpoint and returned dimension:

```bash
make embedding-check
```

This calls `POST {LMSTUDIO_BASE_URL}/embeddings` with the configured embedding model and
compares the returned vector length to `EMBEDDING_DIM`.

Inspect embedding configuration without loading a model:

```bash
make embedding-info
```

To intentionally load the configured model:

```bash
PYTHONPATH=src python3 -m garagelens.cli embedding-info --load
```

For the LM Studio provider, `--load` is a no-op because the model is served by the local
LM Studio process.

SentenceTransformers remains optional:

```env
EMBEDDING_PROVIDER=sentence_transformers
EMBEDDING_MODEL=BAAI/bge-base-en-v1.5
SENTENCE_TRANSFORMERS_MODEL=BAAI/bge-base-en-v1.5
EMBEDDING_DIM=768
```

On this local Apple Silicon setup, SentenceTransformers/PyTorch failed because `torch`
was installed with x86_64 binaries. LM Studio embeddings avoid that issue and keep the
stack fully local. Switching to a different dimension, such as `bge-small-en-v1.5` at
384 dimensions, requires a schema change to `vector(384)` or a separate embedding
table/column.

## Step 4 Commands

Embed a subset:

```bash
PYTHONPATH=src python3 -m garagelens.cli embed-documents \
  --make FORD \
  --model "BRONCO SPORT" \
  --model-year 2021 \
  --limit 300
```

Retrieve evidence:

```bash
PYTHONPATH=src python3 -m garagelens.cli retrieve \
  --make FORD \
  --model "BRONCO SPORT" \
  --model-year 2021 \
  --query "engine stalling and loss of power" \
  --top-k 10
```

The retrieval command remains useful on its own. It helps evaluate whether the evidence
set is right before generation is trusted.
