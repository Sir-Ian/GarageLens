"""Embedding jobs and coverage counts for persisted RAG documents."""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import delete, distinct, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.sql import Select

from garagelens.config import Settings, get_settings
from garagelens.data.normalize import clean_upper
from garagelens.data.vehicle_filters import VehicleFilter
from garagelens.db.connection import session_scope
from garagelens.db.models import DocumentEmbedding, RagDocument
from garagelens.embeddings.local import EmbeddingProvider, make_embedding_provider

DEFAULT_EMBEDDING_LIMIT = 500
DEFAULT_EMBEDDING_BATCH_SIZE = 16


@dataclass(frozen=True)
class EmbeddingJobOptions:
    """Options for a bounded embedding job."""

    vehicle_filter: VehicleFilter = VehicleFilter()
    source_type: str | None = None
    component: str | None = None
    limit: int | None = None
    force: bool = False
    batch_size: int = DEFAULT_EMBEDDING_BATCH_SIZE


@dataclass(frozen=True)
class EmbeddingJobSummary:
    """User-facing summary for one embedding job."""

    selected_count: int
    embedded_count: int
    skipped_count: int
    failed_count: int
    model: str
    dimension: int
    runtime_seconds: float
    errors: tuple[str, ...] = ()


@dataclass(frozen=True)
class EmbeddingModelCount:
    """Count of embeddings for one model."""

    model: str
    count: int


@dataclass(frozen=True)
class EmbeddingCoverageRow:
    """Coverage count for one grouped dimension."""

    label: str
    rag_documents: int
    embedded_documents: int


@dataclass(frozen=True)
class EmbeddingCounts:
    """Embedding coverage counts for loaded RAG documents."""

    rag_documents_total: int
    document_embeddings_total: int
    by_model: tuple[EmbeddingModelCount, ...]
    by_vehicle: tuple[EmbeddingCoverageRow, ...]
    by_source_type: tuple[EmbeddingCoverageRow, ...]
    by_vehicle_source_type: tuple[EmbeddingCoverageRow, ...]


def run_embedding_job(
    *,
    options: EmbeddingJobOptions,
    settings: Settings | None = None,
    provider: EmbeddingProvider | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> EmbeddingJobSummary:
    """Embed selected RAG documents and persist vectors in Postgres."""

    started_at = time.monotonic()
    selected_settings = settings or get_settings()
    selected_provider = provider or make_embedding_provider(selected_settings)
    config = selected_provider.config
    batch_size = max(1, options.batch_size)
    errors: list[str] = []
    embedded_count = 0
    failed_count = 0

    with session_scope(session_factory) as session:
        total_matching = count_matching_documents(
            session,
            options=options,
            embedding_model=config.model,
            include_existing=True,
        )
        statement = build_embedding_document_query(options, embedding_model=config.model)
        documents = list(session.execute(statement).scalars())
        selected_ids = [document.id for document in documents]

        if options.force and selected_ids:
            session.execute(
                delete(DocumentEmbedding).where(
                    DocumentEmbedding.embedding_model == config.model,
                    DocumentEmbedding.rag_document_id.in_(selected_ids),
                )
            )

        for batch in _batches(documents, batch_size):
            texts = [document.search_text for document in batch]
            try:
                vectors = selected_provider.embed_texts(texts)
                validate_embedding_batch(
                    vectors,
                    expected_count=len(batch),
                    dimension=config.dimension,
                )
            except Exception as exc:  # noqa: BLE001 - continue after reporting batch failure.
                failed_count += len(batch)
                errors.append(str(exc))
                continue

            for document, vector in zip(batch, vectors, strict=True):
                session.add(
                    DocumentEmbedding(
                        rag_document_id=document.id,
                        embedding_model=config.model,
                        embedding_dim=config.dimension,
                        embedding=vector,
                    )
                )
                embedded_count += 1

    skipped_count = 0 if options.force else max(0, total_matching - len(selected_ids))
    return EmbeddingJobSummary(
        selected_count=len(selected_ids),
        embedded_count=embedded_count,
        skipped_count=skipped_count,
        failed_count=failed_count,
        model=config.model,
        dimension=config.dimension,
        runtime_seconds=time.monotonic() - started_at,
        errors=tuple(errors[:10]),
    )


def build_embedding_document_query(
    options: EmbeddingJobOptions,
    *,
    embedding_model: str,
) -> Select[tuple[RagDocument]]:
    """Build the SQLAlchemy selection query for an embedding job."""

    statement = select(RagDocument)
    statement = apply_document_filters(statement, options)
    if not options.force:
        existing_embedding = (
            select(DocumentEmbedding.id)
            .where(DocumentEmbedding.rag_document_id == RagDocument.id)
            .where(DocumentEmbedding.embedding_model == embedding_model)
            .exists()
        )
        statement = statement.where(~existing_embedding)

    limit = effective_embedding_limit(options)
    statement = statement.order_by(*embedding_order_columns(options))
    if limit is not None:
        statement = statement.limit(limit)
    return statement


def embedding_order_columns(options: EmbeddingJobOptions) -> tuple[Any, ...]:
    """Return source-balanced ordering for embedding selection."""

    if options.source_type:
        return (RagDocument.id,)
    return (
        func.row_number().over(
            partition_by=RagDocument.source_type,
            order_by=RagDocument.id,
        ),
        RagDocument.source_type,
        RagDocument.id,
    )


def count_matching_documents(
    session: Session,
    *,
    options: EmbeddingJobOptions,
    embedding_model: str,
    include_existing: bool,
) -> int:
    """Count matching documents using the same filter policy as the embedding job."""

    count_options = (
        options
        if include_existing
        else EmbeddingJobOptions(
            vehicle_filter=options.vehicle_filter,
            source_type=options.source_type,
            component=options.component,
            limit=None,
            force=options.force,
            batch_size=options.batch_size,
        )
    )
    statement = select(func.count()).select_from(RagDocument)
    statement = apply_document_filters(statement, count_options)
    if not include_existing and not options.force:
        existing_embedding = (
            select(DocumentEmbedding.id)
            .where(DocumentEmbedding.rag_document_id == RagDocument.id)
            .where(DocumentEmbedding.embedding_model == embedding_model)
            .exists()
        )
        statement = statement.where(~existing_embedding)
    return int(session.execute(statement).scalar_one())


def apply_document_filters(statement: Select[Any], options: EmbeddingJobOptions) -> Select[Any]:
    """Apply source and vehicle filters to a RAG document query."""

    vehicle_filter = options.vehicle_filter
    if vehicle_filter.make is not None:
        statement = statement.where(RagDocument.make == vehicle_filter.make)
    if vehicle_filter.model is not None:
        statement = statement.where(RagDocument.model == vehicle_filter.model)
    if vehicle_filter.model_year is not None:
        statement = statement.where(RagDocument.model_year == vehicle_filter.model_year)
    if options.source_type:
        statement = statement.where(RagDocument.source_type == options.source_type)
    if options.component:
        statement = statement.where(RagDocument.component == clean_upper(options.component))
    return statement


def has_embedding_filters(options: EmbeddingJobOptions) -> bool:
    """Return whether an embedding job has any user-supplied limiting filter."""

    return (
        not options.vehicle_filter.is_empty
        or options.source_type is not None
        or options.component is not None
    )


def effective_embedding_limit(options: EmbeddingJobOptions) -> int | None:
    """Return the safe default limit for an embedding job."""

    if options.limit is not None:
        return options.limit
    if has_embedding_filters(options):
        return None
    return DEFAULT_EMBEDDING_LIMIT


def validate_embedding_batch(
    vectors: Sequence[Sequence[float]],
    *,
    expected_count: int,
    dimension: int,
) -> None:
    """Validate returned embedding batch shape and dimensions."""

    if len(vectors) != expected_count:
        raise ValueError(f"Expected {expected_count} embeddings, got {len(vectors)}.")
    for index, vector in enumerate(vectors):
        if len(vector) != dimension:
            raise ValueError(
                f"Embedding {index} dimension mismatch: expected {dimension}, got {len(vector)}."
            )


def get_embedding_counts(
    *,
    session_factory: sessionmaker[Session] | None = None,
) -> EmbeddingCounts:
    """Return embedding coverage counts for the local database."""

    with session_scope(session_factory) as session:
        rag_total = int(session.execute(select(func.count()).select_from(RagDocument)).scalar_one())
        embedding_total = int(
            session.execute(select(func.count()).select_from(DocumentEmbedding)).scalar_one()
        )
        by_model = tuple(
            EmbeddingModelCount(model=str(model), count=int(count))
            for model, count in session.execute(
                select(DocumentEmbedding.embedding_model, func.count())
                .group_by(DocumentEmbedding.embedding_model)
                .order_by(DocumentEmbedding.embedding_model)
            )
        )
        by_vehicle = tuple(
            EmbeddingCoverageRow(
                label=_vehicle_label(model_year, make, model),
                rag_documents=int(total),
                embedded_documents=int(embedded),
            )
            for make, model, model_year, total, embedded in session.execute(
                select(
                    RagDocument.make,
                    RagDocument.model,
                    RagDocument.model_year,
                    func.count(distinct(RagDocument.id)),
                    func.count(distinct(DocumentEmbedding.rag_document_id)),
                )
                .outerjoin(DocumentEmbedding, DocumentEmbedding.rag_document_id == RagDocument.id)
                .group_by(RagDocument.make, RagDocument.model, RagDocument.model_year)
                .order_by(RagDocument.make, RagDocument.model, RagDocument.model_year)
            )
        )
        by_source_type = tuple(
            EmbeddingCoverageRow(
                label=str(source_type),
                rag_documents=int(total),
                embedded_documents=int(embedded),
            )
            for source_type, total, embedded in session.execute(
                select(
                    RagDocument.source_type,
                    func.count(distinct(RagDocument.id)),
                    func.count(distinct(DocumentEmbedding.rag_document_id)),
                )
                .outerjoin(DocumentEmbedding, DocumentEmbedding.rag_document_id == RagDocument.id)
                .group_by(RagDocument.source_type)
                .order_by(RagDocument.source_type)
            )
        )
        by_vehicle_source_type = tuple(
            EmbeddingCoverageRow(
                label=f"{_vehicle_label(model_year, make, model)} / {source_type}",
                rag_documents=int(total),
                embedded_documents=int(embedded),
            )
            for make, model, model_year, source_type, total, embedded in session.execute(
                select(
                    RagDocument.make,
                    RagDocument.model,
                    RagDocument.model_year,
                    RagDocument.source_type,
                    func.count(distinct(RagDocument.id)),
                    func.count(distinct(DocumentEmbedding.rag_document_id)),
                )
                .outerjoin(DocumentEmbedding, DocumentEmbedding.rag_document_id == RagDocument.id)
                .group_by(
                    RagDocument.make,
                    RagDocument.model,
                    RagDocument.model_year,
                    RagDocument.source_type,
                )
                .order_by(
                    RagDocument.make,
                    RagDocument.model,
                    RagDocument.model_year,
                    RagDocument.source_type,
                )
            )
        )

    return EmbeddingCounts(
        rag_documents_total=rag_total,
        document_embeddings_total=embedding_total,
        by_model=by_model,
        by_vehicle=by_vehicle,
        by_source_type=by_source_type,
        by_vehicle_source_type=by_vehicle_source_type,
    )


def format_embedding_job_summary(summary: EmbeddingJobSummary) -> str:
    """Format embedding job output."""

    lines = [
        "Document embedding summary",
        f"model: {summary.model}",
        f"dimension: {summary.dimension}",
        f"selected_documents: {summary.selected_count}",
        f"embedded_count: {summary.embedded_count}",
        f"skipped_count: {summary.skipped_count}",
        f"failed_count: {summary.failed_count}",
        f"runtime_seconds: {summary.runtime_seconds:.2f}",
    ]
    if summary.errors:
        lines.append("errors:")
        lines.extend(f"- {error}" for error in summary.errors)
    return "\n".join(lines)


def format_embedding_counts(counts: EmbeddingCounts, *, max_coverage_rows: int = 25) -> str:
    """Format embedding coverage counts for CLI output."""

    lines = [
        "Embedding coverage counts",
        f"rag_documents total: {counts.rag_documents_total}",
        f"document_embeddings total: {counts.document_embeddings_total}",
        "",
        "embedded by model:",
    ]
    if counts.by_model:
        lines.extend(f"- {row.model}: {row.count}" for row in counts.by_model)
    else:
        lines.append("- none")

    lines.extend(["", "coverage by make/model/year:"])
    lines.extend(_format_coverage_rows(counts.by_vehicle, max_rows=max_coverage_rows))
    lines.extend(["", "coverage by source_type:"])
    lines.extend(_format_coverage_rows(counts.by_source_type, max_rows=max_coverage_rows))
    lines.extend(["", "coverage by make/model/year/source_type:"])
    lines.extend(_format_coverage_rows(counts.by_vehicle_source_type, max_rows=max_coverage_rows))
    return "\n".join(lines)


def _format_coverage_rows(rows: tuple[EmbeddingCoverageRow, ...], *, max_rows: int) -> list[str]:
    if not rows:
        return ["- none"]
    visible_rows = rows[:max_rows]
    lines = [f"- {row.label}: {row.embedded_documents}/{row.rag_documents}" for row in visible_rows]
    if len(rows) > max_rows:
        lines.append(f"- ... {len(rows) - max_rows} more")
    return lines


def _vehicle_label(model_year: int | None, make: str | None, model: str | None) -> str:
    parts = [
        str(model_year) if model_year is not None else "UNKNOWN",
        make or "UNKNOWN",
        model or "UNKNOWN",
    ]
    return " ".join(parts)


def _batches(documents: Sequence[RagDocument], batch_size: int) -> list[Sequence[RagDocument]]:
    return [documents[index : index + batch_size] for index in range(0, len(documents), batch_size)]
