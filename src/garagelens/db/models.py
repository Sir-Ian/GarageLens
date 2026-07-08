"""SQLAlchemy metadata for the local RAG foundation schema."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import UserDefinedType


class Vector768(UserDefinedType[Any]):
    """Minimal pgvector type declaration for Alembic metadata."""

    cache_ok = True

    def get_col_spec(self, **_kw: Any) -> str:
        """Return the Postgres pgvector column specification."""

        return "vector(768)"

    def bind_processor(self, _dialect: Any) -> Any:
        """Convert Python vector sequences into pgvector literal strings."""

        def process(value: Any) -> str | None:
            if value is None:
                return None
            if isinstance(value, str):
                return value
            return "[" + ",".join(str(float(item)) for item in value) + "]"

        return process


class Base(DeclarativeBase):
    """Base class for SQLAlchemy models."""


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp for model defaults."""

    return datetime.now(UTC)


class RawDownload(Base):
    """Metadata for an immutable downloaded source file."""

    __tablename__ = "raw_downloads"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    local_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    checksum_sha256: Mapped[str | None] = mapped_column(Text)
    downloaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    __table_args__ = (Index("ix_raw_downloads_source_type", "source_type"),)


class Vehicle(Base):
    """Canonical vehicle key used by normalized records and filters."""

    __tablename__ = "vehicles"
    __table_args__ = (UniqueConstraint("make", "model", "model_year"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    make: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    model_year: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class Complaint(Base):
    """Normalized NHTSA owner complaint record."""

    __tablename__ = "complaints"
    __table_args__ = (Index("ix_complaints_vehicle", "make", "model", "model_year"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    odi_number: Mapped[str] = mapped_column(Text, nullable=False)
    manufacturer_name: Mapped[str | None] = mapped_column(Text)
    make: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    model_year: Mapped[int | None] = mapped_column(Integer)
    component: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    crash: Mapped[bool | None] = mapped_column(Boolean)
    fire: Mapped[bool | None] = mapped_column(Boolean)
    injury: Mapped[int | None] = mapped_column(Integer)
    death: Mapped[int | None] = mapped_column(Integer)
    date_received: Mapped[date | None] = mapped_column(Date)
    raw_record_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class Recall(Base):
    """Normalized NHTSA recall record."""

    __tablename__ = "recalls"
    __table_args__ = (Index("ix_recalls_vehicle", "make", "model", "model_year"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    record_id: Mapped[str | None] = mapped_column(Text)
    campaign_number: Mapped[str | None] = mapped_column(Text)
    make: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    model_year: Mapped[int | None] = mapped_column(Integer)
    component: Mapped[str | None] = mapped_column(Text)
    manufacturer_name: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    consequence: Mapped[str | None] = mapped_column(Text)
    remedy: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    report_received_date: Mapped[date | None] = mapped_column(Date)
    raw_record_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class ManufacturerCommunication(Base):
    """Normalized NHTSA manufacturer communication record."""

    __tablename__ = "manufacturer_communications"
    __table_args__ = (
        Index("ix_manufacturer_communications_vehicle", "make", "model", "model_year"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    nhtsa_id: Mapped[str | None] = mapped_column(Text)
    document_id: Mapped[str | None] = mapped_column(Text)
    make: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    model_year: Mapped[int | None] = mapped_column(Integer)
    component: Mapped[str | None] = mapped_column(Text)
    communication_type: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    date_added: Mapped[date | None] = mapped_column(Date)
    raw_record_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class RagDocument(Base):
    """Unified source-aware document used by retrieval and answer grounding."""

    __tablename__ = "rag_documents"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('complaint', 'recall', 'manufacturer_communication')",
            name="ck_rag_documents_source_type",
        ),
        Index("ix_rag_documents_vehicle", "make", "model", "model_year"),
        Index("ix_rag_documents_source_type", "source_type"),
        Index("ix_rag_documents_component", "component"),
        Index("ix_rag_documents_source_date", "source_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[str] = mapped_column(Text, nullable=False)
    make: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    model_year: Mapped[int | None] = mapped_column(Integer)
    component: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    search_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_date: Mapped[date | None] = mapped_column(Date)
    risk_flags_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class DocumentEmbedding(Base):
    """Local embedding vector for one RAG document."""

    __tablename__ = "document_embeddings"
    __table_args__ = (
        CheckConstraint("embedding_dim = 768", name="ck_document_embeddings_embedding_dim"),
        Index("ix_document_embeddings_rag_document_id", "rag_document_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    rag_document_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("rag_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    embedding_model: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_dim: Mapped[int] = mapped_column(Integer, default=768, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector768(), nullable=False)
    embedded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class RetrievalRun(Base):
    """One persisted retrieval attempt."""

    __tablename__ = "retrieval_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    make: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    model_year: Mapped[int | None] = mapped_column(Integer)
    component: Mapped[str | None] = mapped_column(Text)
    embedding_model: Mapped[str | None] = mapped_column(Text)
    top_k: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class RetrievalResult(Base):
    """One ranked document returned by a retrieval run."""

    __tablename__ = "retrieval_results"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    retrieval_run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("retrieval_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    rag_document_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("rag_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[float | None] = mapped_column(Float)
    source_type: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class AnswerRun(Base):
    """Placeholder table for local answer generation runs."""

    __tablename__ = "answer_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str | None] = mapped_column(Text)
    generation_model: Mapped[str | None] = mapped_column(Text)
    retrieval_run_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("retrieval_runs.id", ondelete="SET NULL"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class EvalCase(Base):
    """A local evaluation case for retrieval or answer quality."""

    __tablename__ = "eval_cases"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    make: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    model_year: Mapped[int | None] = mapped_column(Integer)
    component: Mapped[str | None] = mapped_column(Text)
    expected_sources_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class EvalRun(Base):
    """One evaluation run across retrieval and/or answer outputs."""

    __tablename__ = "eval_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str | None] = mapped_column(Text)
    retrieval_run_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("retrieval_runs.id", ondelete="SET NULL"),
    )
    answer_run_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("answer_runs.id", ondelete="SET NULL"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class EvalResult(Base):
    """A scored result for one eval case in one eval run."""

    __tablename__ = "eval_results"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    eval_run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("eval_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    eval_case_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("eval_cases.id", ondelete="CASCADE"),
        nullable=False,
    )
    score: Mapped[float | None] = mapped_column(Float)
    passed: Mapped[bool | None] = mapped_column(Boolean)
    notes: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
