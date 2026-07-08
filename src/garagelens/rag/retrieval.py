"""pgvector-backed retrieval over persisted GarageLens RAG documents."""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from garagelens.config import Settings, get_settings
from garagelens.data.normalize import clean_upper
from garagelens.data.vehicle_filters import VehicleFilter
from garagelens.db.connection import session_scope
from garagelens.db.models import RetrievalResult as DbRetrievalResult
from garagelens.db.models import RetrievalRun
from garagelens.embeddings.local import EmbeddingProvider, make_embedding_provider
from garagelens.rag.embed import validate_embedding_batch
from garagelens.rag.source_types import RAG_SOURCE_TYPES

SOURCE_AWARE_RETRIEVAL_STRATEGY = "source_aware"
NORMAL_RETRIEVAL_STRATEGY = "normal"
RETRIEVAL_STRATEGIES = (SOURCE_AWARE_RETRIEVAL_STRATEGY, NORMAL_RETRIEVAL_STRATEGY)


@dataclass(frozen=True)
class RetrievalFilters:
    """Metadata filters for retrieval."""

    vehicle_filter: VehicleFilter = VehicleFilter()
    component: str | None = None
    source_type: str | None = None


@dataclass(frozen=True)
class RetrievalQuery:
    """Structured retrieval request."""

    query: str
    filters: RetrievalFilters = RetrievalFilters()
    top_k: int = 8
    source_strategy: str = SOURCE_AWARE_RETRIEVAL_STRATEGY


@dataclass(frozen=True)
class RetrievedDocument:
    """One ranked retrieval result with source metadata."""

    rank: int
    source_rank: int
    distance: float
    source_type: str
    source_id: str
    vehicle: str
    component: str | None
    title: str | None
    preview: str
    evidence_text: str
    rag_document_id: int


@dataclass(frozen=True)
class SourceBudgetSummary:
    """Requested and retrieved evidence counts for one source type."""

    source_type: str
    requested_count: int
    retrieved_count: int
    budgeted: bool = True


@dataclass(frozen=True)
class RetrievalSummary:
    """Result of one persisted retrieval run."""

    retrieval_run_id: int
    query: str
    embedding_model: str
    top_k: int
    source_strategy: str
    evidence_mix: tuple[SourceBudgetSummary, ...]
    results: tuple[RetrievedDocument, ...]
    runtime_seconds: float


def retrieve_documents(
    request: RetrievalQuery,
    *,
    settings: Settings | None = None,
    provider: EmbeddingProvider | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> RetrievalSummary:
    """Embed a query, search pgvector, and persist retrieval traces."""

    started_at = time.monotonic()
    selected_settings = settings or get_settings()
    selected_provider = provider or make_embedding_provider(selected_settings)
    config = selected_provider.config

    vectors = selected_provider.embed_texts([request.query])
    validate_embedding_batch(vectors, expected_count=1, dimension=config.dimension)
    query_vector = vectors[0]
    source_budgets = source_budgets_for_request(request)
    retrieval_strategy = validate_retrieval_strategy(request.source_strategy)

    with session_scope(session_factory) as session:
        retrieval_run = RetrievalRun(
            query=request.query,
            make=request.filters.vehicle_filter.make,
            model=request.filters.vehicle_filter.model,
            model_year=request.filters.vehicle_filter.model_year,
            component=clean_upper(request.filters.component),
            embedding_model=config.model,
            top_k=request.top_k,
            metadata_json={
                "source_type": request.filters.source_type,
                "source_budgets": dict(source_budgets),
                "retrieval_strategy": retrieval_strategy,
            },
        )
        session.add(retrieval_run)
        session.flush()

        results: list[RetrievedDocument] = []
        if retrieval_strategy == NORMAL_RETRIEVAL_STRATEGY:
            sql, params = build_retrieval_sql(
                request,
                embedding_model=config.model,
                query_vector=query_vector,
            )
            rows = session.execute(text(sql), params).mappings().all()
            source_ranks: Counter[str] = Counter()
            for row in rows:
                source_type = str(row["source_type"])
                source_ranks[source_type] += 1
                rank = len(results) + 1
                results.append(
                    _persist_and_build_result(
                        session=session,
                        retrieval_run_id=int(retrieval_run.id),
                        row=row,
                        rank=rank,
                        source_rank=source_ranks[source_type],
                        source_budget=None,
                        embedding_model=config.model,
                    )
                )
        else:
            for source_type, source_budget in source_budgets:
                if source_budget <= 0:
                    continue
                sql, params = build_retrieval_sql(
                    request,
                    embedding_model=config.model,
                    query_vector=query_vector,
                    source_type_override=source_type,
                    top_k_override=source_budget,
                )
                rows = session.execute(text(sql), params).mappings().all()
                for source_rank, row in enumerate(rows, start=1):
                    rank = len(results) + 1
                    results.append(
                        _persist_and_build_result(
                            session=session,
                            retrieval_run_id=int(retrieval_run.id),
                            row=row,
                            rank=rank,
                            source_rank=source_rank,
                            source_budget=source_budget,
                            embedding_model=config.model,
                        )
                    )

        retrieval_run_id = int(retrieval_run.id)

    return RetrievalSummary(
        retrieval_run_id=retrieval_run_id,
        query=request.query,
        embedding_model=config.model,
        top_k=request.top_k,
        source_strategy=retrieval_strategy,
        evidence_mix=summarize_evidence_mix(
            source_budgets,
            tuple(results),
            budgeted=retrieval_strategy == SOURCE_AWARE_RETRIEVAL_STRATEGY,
        ),
        results=tuple(results),
        runtime_seconds=time.monotonic() - started_at,
    )


def build_retrieval_sql(
    request: RetrievalQuery,
    *,
    embedding_model: str,
    query_vector: list[float],
    source_type_override: str | None = None,
    top_k_override: int | None = None,
) -> tuple[str, dict[str, Any]]:
    """Build pgvector retrieval SQL and bound parameters."""

    filters = request.filters
    where_clauses = ["de.embedding_model = :embedding_model"]
    params: dict[str, Any] = {
        "embedding_model": embedding_model,
        "query_vector": format_pgvector_literal(query_vector),
        "top_k": request.top_k if top_k_override is None else top_k_override,
    }

    if filters.vehicle_filter.make is not None:
        where_clauses.append("rd.make = :make")
        params["make"] = filters.vehicle_filter.make
    if filters.vehicle_filter.model is not None:
        where_clauses.append("rd.model = :model")
        params["model"] = filters.vehicle_filter.model
    if filters.vehicle_filter.model_year is not None:
        where_clauses.append("rd.model_year = :model_year")
        params["model_year"] = filters.vehicle_filter.model_year
    if filters.component:
        where_clauses.append("rd.component = :component")
        params["component"] = clean_upper(filters.component)
    selected_source_type = source_type_override or filters.source_type
    if selected_source_type:
        where_clauses.append("rd.source_type = :source_type")
        params["source_type"] = selected_source_type

    where_sql = " AND ".join(where_clauses)
    sql = f"""
        SELECT
            rd.id AS rag_document_id,
            rd.source_type,
            rd.source_id,
            rd.make,
            rd.model,
            rd.model_year,
            rd.component,
            rd.title,
            rd.body,
            rd.search_text,
            de.embedding <=> CAST(:query_vector AS vector) AS distance
        FROM document_embeddings de
        JOIN rag_documents rd ON rd.id = de.rag_document_id
        WHERE {where_sql}
        ORDER BY de.embedding <=> CAST(:query_vector AS vector), rd.id
        LIMIT :top_k
    """
    return sql, params


def _persist_and_build_result(
    *,
    session: Session,
    retrieval_run_id: int,
    row: Any,
    rank: int,
    source_rank: int,
    source_budget: int | None,
    embedding_model: str,
) -> RetrievedDocument:
    """Persist one retrieval result row and return its typed summary."""

    distance = float(row["distance"])
    metadata_json = {
        "source_id": row["source_id"],
        "distance": distance,
        "embedding_model": embedding_model,
        "source_rank": source_rank,
    }
    if source_budget is not None:
        metadata_json["source_budget"] = source_budget
    session.add(
        DbRetrievalResult(
            retrieval_run_id=retrieval_run_id,
            rag_document_id=int(row["rag_document_id"]),
            rank=rank,
            score=distance,
            source_type=str(row["source_type"]),
            metadata_json=metadata_json,
        )
    )
    return RetrievedDocument(
        rank=rank,
        source_rank=source_rank,
        distance=distance,
        source_type=str(row["source_type"]),
        source_id=str(row["source_id"]),
        vehicle=_format_vehicle(row["model_year"], row["make"], row["model"]),
        component=row["component"],
        title=row["title"],
        preview=_preview(_evidence_text(row["search_text"], row["body"])),
        evidence_text=_evidence_text(row["search_text"], row["body"]),
        rag_document_id=int(row["rag_document_id"]),
    )


def validate_retrieval_strategy(source_strategy: str) -> str:
    """Validate and normalize a retrieval strategy name."""

    normalized = source_strategy.strip().lower().replace("-", "_")
    if normalized not in RETRIEVAL_STRATEGIES:
        raise ValueError(
            f"Unknown retrieval strategy {source_strategy!r}. "
            f"Expected one of: {', '.join(RETRIEVAL_STRATEGIES)}."
        )
    return normalized


def source_budgets_for_request(request: RetrievalQuery) -> tuple[tuple[str, int], ...]:
    """Return per-source retrieval budgets for a request."""

    if validate_retrieval_strategy(request.source_strategy) == NORMAL_RETRIEVAL_STRATEGY:
        if request.filters.source_type:
            return ((request.filters.source_type, 0),)
        return tuple((source_type, 0) for source_type in RAG_SOURCE_TYPES)
    if request.filters.source_type:
        return ((request.filters.source_type, max(0, request.top_k)),)
    return default_source_budgets(request.top_k)


def default_source_budgets(top_k: int) -> tuple[tuple[str, int], ...]:
    """Distribute top-k across RAG source types in stable source order."""

    bounded_top_k = max(0, top_k)
    base_budget, remainder = divmod(bounded_top_k, len(RAG_SOURCE_TYPES))
    return tuple(
        (
            source_type,
            base_budget + (1 if index < remainder else 0),
        )
        for index, source_type in enumerate(RAG_SOURCE_TYPES)
    )


def summarize_evidence_mix(
    source_budgets: tuple[tuple[str, int], ...],
    results: tuple[RetrievedDocument, ...],
    *,
    budgeted: bool = True,
) -> tuple[SourceBudgetSummary, ...]:
    """Count retrieved evidence against the requested source budgets."""

    counts = Counter(result.source_type for result in results)
    return tuple(
        SourceBudgetSummary(
            source_type=source_type,
            requested_count=requested_count,
            retrieved_count=counts.get(source_type, 0),
            budgeted=budgeted,
        )
        for source_type, requested_count in source_budgets
    )


def format_pgvector_literal(vector: list[float]) -> str:
    """Format a Python vector as a pgvector literal."""

    return "[" + ",".join(str(float(value)) for value in vector) + "]"


def format_retrieval_summary(summary: RetrievalSummary) -> str:
    """Format retrieval results for CLI output."""

    lines = [
        "Retrieval results",
        f"retrieval_run_id: {summary.retrieval_run_id}",
        f"query: {summary.query}",
        f"embedding_model: {summary.embedding_model}",
        f"retrieval_strategy: {summary.source_strategy}",
        f"top_k: {summary.top_k}",
        f"runtime_seconds: {summary.runtime_seconds:.2f}",
        "evidence_mix:",
    ]
    lines.extend(format_evidence_mix(summary.evidence_mix))
    lines.extend(["", "results:"])
    if not summary.results:
        lines.append("- none")
        return "\n".join(lines)

    for result in summary.results:
        lines.extend(
            [
                f"{result.rank}. distance={result.distance:.6f}",
                f"   source_type: {result.source_type}",
                f"   source_rank: {result.source_rank}",
                f"   source_id: {result.source_id}",
                f"   vehicle: {result.vehicle}",
                f"   component: {result.component or 'UNKNOWN'}",
                f"   title: {result.title or 'untitled'}",
                f"   preview: {result.preview}",
            ]
        )
    return "\n".join(lines)


def format_evidence_mix(evidence_mix: tuple[SourceBudgetSummary, ...]) -> list[str]:
    """Format requested versus retrieved evidence counts by source type."""

    if not evidence_mix:
        return ["- none"]
    return [
        _format_evidence_mix_row(row)
        for row in evidence_mix
    ]


def _format_evidence_mix_row(row: SourceBudgetSummary) -> str:
    if not row.budgeted:
        return f"- {row.source_type}: {row.retrieved_count} retrieved (no reserved budget)"
    return (
        f"- {row.source_type}: {row.retrieved_count} retrieved "
        f"(budget {row.requested_count})"
    )


def _format_vehicle(model_year: Any, make: Any, model: Any) -> str:
    parts = [
        str(model_year) if model_year is not None else None,
        str(make) if make else None,
        str(model) if model else None,
    ]
    return " ".join(part for part in parts if part) or "UNKNOWN VEHICLE"


def _preview(text_value: str, *, max_chars: int = 260) -> str:
    compact = " ".join(text_value.split())
    if len(compact) <= max_chars:
        return compact
    return f"{compact[: max_chars - 3]}..."


def _evidence_text(search_text: Any, body: Any) -> str:
    return str(search_text or body or "")
