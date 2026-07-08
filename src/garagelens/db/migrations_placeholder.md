# Migration Notes

Alembic is initialized at the repository root. The initial local RAG foundation schema is
defined in:

```text
alembic/versions/20260707_0001_local_rag_foundation.py
```

The Postgres container still enables the `vector` extension through
`docker/postgres/init/001-enable-vector.sql`, and the migration also runs
`CREATE EXTENSION IF NOT EXISTS vector` for local Postgres installs.

Run the database readiness check first:

```bash
make db-check
```

Then apply migrations when Postgres is reachable:

```bash
PYTHONPATH=src alembic upgrade head
```
