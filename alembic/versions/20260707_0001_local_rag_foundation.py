"""Create local RAG foundation tables.

Revision ID: 20260707_0001
Revises:
Create Date: 2026-07-07
"""

from __future__ import annotations

from alembic import op

revision = "20260707_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the initial local Postgres/pgvector schema."""

    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(
        """
        CREATE TABLE raw_downloads (
            id BIGSERIAL PRIMARY KEY,
            source_name TEXT NOT NULL,
            source_type TEXT NOT NULL,
            source_url TEXT NOT NULL,
            local_path TEXT NOT NULL,
            file_size_bytes BIGINT,
            checksum_sha256 TEXT,
            downloaded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb
        )
        """
    )
    op.execute(
        """
        CREATE TABLE vehicles (
            id BIGSERIAL PRIMARY KEY,
            make TEXT NOT NULL,
            model TEXT NOT NULL,
            model_year INTEGER NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (make, model, model_year)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE complaints (
            id BIGSERIAL PRIMARY KEY,
            odi_number TEXT NOT NULL,
            manufacturer_name TEXT,
            make TEXT,
            model TEXT,
            model_year INTEGER,
            component TEXT,
            summary TEXT,
            crash BOOLEAN,
            fire BOOLEAN,
            injury INTEGER,
            death INTEGER,
            date_received DATE,
            raw_record_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE recalls (
            id BIGSERIAL PRIMARY KEY,
            record_id TEXT,
            campaign_number TEXT,
            make TEXT,
            model TEXT,
            model_year INTEGER,
            component TEXT,
            manufacturer_name TEXT,
            summary TEXT,
            consequence TEXT,
            remedy TEXT,
            notes TEXT,
            report_received_date DATE,
            raw_record_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE manufacturer_communications (
            id BIGSERIAL PRIMARY KEY,
            nhtsa_id TEXT,
            document_id TEXT,
            make TEXT,
            model TEXT,
            model_year INTEGER,
            component TEXT,
            communication_type TEXT,
            summary TEXT,
            date_added DATE,
            raw_record_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE rag_documents (
            id BIGSERIAL PRIMARY KEY,
            source_type TEXT NOT NULL CHECK (
                source_type IN ('complaint', 'recall', 'manufacturer_communication')
            ),
            source_id TEXT NOT NULL,
            make TEXT,
            model TEXT,
            model_year INTEGER,
            component TEXT,
            title TEXT,
            body TEXT NOT NULL,
            search_text TEXT NOT NULL,
            source_date DATE,
            risk_flags_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE document_embeddings (
            id BIGSERIAL PRIMARY KEY,
            rag_document_id BIGINT NOT NULL REFERENCES rag_documents(id) ON DELETE CASCADE,
            embedding_model TEXT NOT NULL,
            embedding_dim INTEGER NOT NULL DEFAULT 768 CHECK (embedding_dim = 768),
            embedding vector(768) NOT NULL,
            embedded_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE retrieval_runs (
            id BIGSERIAL PRIMARY KEY,
            query TEXT NOT NULL,
            make TEXT,
            model TEXT,
            model_year INTEGER,
            component TEXT,
            embedding_model TEXT,
            top_k INTEGER NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb
        )
        """
    )
    op.execute(
        """
        CREATE TABLE retrieval_results (
            id BIGSERIAL PRIMARY KEY,
            retrieval_run_id BIGINT NOT NULL REFERENCES retrieval_runs(id) ON DELETE CASCADE,
            rag_document_id BIGINT NOT NULL REFERENCES rag_documents(id) ON DELETE CASCADE,
            rank INTEGER NOT NULL,
            score DOUBLE PRECISION,
            source_type TEXT,
            metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE answer_runs (
            id BIGSERIAL PRIMARY KEY,
            query TEXT NOT NULL,
            answer TEXT,
            generation_model TEXT,
            retrieval_run_id BIGINT REFERENCES retrieval_runs(id) ON DELETE SET NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb
        )
        """
    )
    op.execute(
        """
        CREATE TABLE eval_cases (
            id BIGSERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            query TEXT NOT NULL,
            make TEXT,
            model TEXT,
            model_year INTEGER,
            component TEXT,
            expected_sources_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE eval_runs (
            id BIGSERIAL PRIMARY KEY,
            name TEXT,
            retrieval_run_id BIGINT REFERENCES retrieval_runs(id) ON DELETE SET NULL,
            answer_run_id BIGINT REFERENCES answer_runs(id) ON DELETE SET NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb
        )
        """
    )
    op.execute(
        """
        CREATE TABLE eval_results (
            id BIGSERIAL PRIMARY KEY,
            eval_run_id BIGINT NOT NULL REFERENCES eval_runs(id) ON DELETE CASCADE,
            eval_case_id BIGINT NOT NULL REFERENCES eval_cases(id) ON DELETE CASCADE,
            score DOUBLE PRECISION,
            passed BOOLEAN,
            notes TEXT,
            metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    op.execute("CREATE INDEX ix_raw_downloads_source_type ON raw_downloads (source_type)")
    op.execute("CREATE INDEX ix_complaints_vehicle ON complaints (make, model, model_year)")
    op.execute("CREATE INDEX ix_recalls_vehicle ON recalls (make, model, model_year)")
    op.execute(
        """
        CREATE INDEX ix_manufacturer_communications_vehicle
        ON manufacturer_communications (make, model, model_year)
        """
    )
    op.execute("CREATE INDEX ix_rag_documents_vehicle ON rag_documents (make, model, model_year)")
    op.execute("CREATE INDEX ix_rag_documents_source_type ON rag_documents (source_type)")
    op.execute("CREATE INDEX ix_rag_documents_component ON rag_documents (component)")
    op.execute("CREATE INDEX ix_rag_documents_source_date ON rag_documents (source_date)")
    op.execute(
        """
        CREATE INDEX ix_document_embeddings_rag_document_id
        ON document_embeddings (rag_document_id)
        """
    )


def downgrade() -> None:
    """Drop the local RAG foundation tables."""

    op.execute("DROP TABLE IF EXISTS eval_results")
    op.execute("DROP TABLE IF EXISTS eval_runs")
    op.execute("DROP TABLE IF EXISTS eval_cases")
    op.execute("DROP TABLE IF EXISTS answer_runs")
    op.execute("DROP TABLE IF EXISTS retrieval_results")
    op.execute("DROP TABLE IF EXISTS retrieval_runs")
    op.execute("DROP TABLE IF EXISTS document_embeddings")
    op.execute("DROP TABLE IF EXISTS rag_documents")
    op.execute("DROP TABLE IF EXISTS manufacturer_communications")
    op.execute("DROP TABLE IF EXISTS recalls")
    op.execute("DROP TABLE IF EXISTS complaints")
    op.execute("DROP TABLE IF EXISTS vehicles")
    op.execute("DROP TABLE IF EXISTS raw_downloads")
