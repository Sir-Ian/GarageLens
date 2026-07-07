# Migrations Placeholder

Alembic is included as a project dependency, but the first migration has not been created
yet. The next database task should initialize Alembic and add migrations for:

1. `raw_downloads`
2. `vehicles`
3. `complaints`
4. `recalls`
5. `manufacturer_communications`
6. `rag_documents`
7. `document_embeddings`
8. run logging and eval tables

The Postgres container already enables the `vector` extension through
`docker/postgres/init/001-enable-vector.sql`.
