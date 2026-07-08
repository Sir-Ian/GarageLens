from __future__ import annotations

from garagelens.data.vehicle_filters import build_vehicle_filter
from garagelens.rag.embed import (
    DEFAULT_EMBEDDING_LIMIT,
    EmbeddingJobOptions,
    build_embedding_document_query,
    effective_embedding_limit,
    has_embedding_filters,
    validate_embedding_batch,
)


def test_embedding_job_defaults_to_safe_limit_without_filters():
    options = EmbeddingJobOptions()

    assert not has_embedding_filters(options)
    assert effective_embedding_limit(options) == DEFAULT_EMBEDDING_LIMIT


def test_embedding_job_removes_default_limit_when_filters_are_supplied():
    options = EmbeddingJobOptions(
        vehicle_filter=build_vehicle_filter(make="FORD", model="BRONCO SPORT", model_year=2021)
    )

    assert has_embedding_filters(options)
    assert effective_embedding_limit(options) is None


def test_embedding_job_respects_explicit_limit_with_filters():
    options = EmbeddingJobOptions(
        vehicle_filter=build_vehicle_filter(make="FORD"),
        limit=300,
    )

    assert effective_embedding_limit(options) == 300


def test_embedding_query_skips_existing_embeddings_unless_forced():
    normal_sql = str(
        build_embedding_document_query(
            EmbeddingJobOptions(limit=10),
            embedding_model="text-embedding-nomic-embed-text-v1.5",
        )
    )
    forced_sql = str(
        build_embedding_document_query(
            EmbeddingJobOptions(limit=10, force=True),
            embedding_model="text-embedding-nomic-embed-text-v1.5",
        )
    )

    assert "EXISTS" in normal_sql
    assert "document_embeddings" in normal_sql
    assert "EXISTS" not in forced_sql


def test_embedding_query_uses_source_balanced_order_without_source_filter():
    balanced_sql = str(
        build_embedding_document_query(
            EmbeddingJobOptions(limit=9),
            embedding_model="text-embedding-nomic-embed-text-v1.5",
        )
    ).lower()
    source_filtered_sql = str(
        build_embedding_document_query(
            EmbeddingJobOptions(source_type="complaint", limit=9),
            embedding_model="text-embedding-nomic-embed-text-v1.5",
        )
    ).lower()

    assert "row_number() over" in balanced_sql
    assert "partition by rag_documents.source_type" in balanced_sql
    assert "row_number() over" not in source_filtered_sql


def test_embedding_batch_validation_catches_count_and_dimension_mismatches():
    validate_embedding_batch([[1.0, 2.0]], expected_count=1, dimension=2)

    try:
        validate_embedding_batch([[1.0, 2.0]], expected_count=2, dimension=2)
    except ValueError as exc:
        assert "Expected 2 embeddings" in str(exc)
    else:  # pragma: no cover - assertion guard
        raise AssertionError("Expected count mismatch to raise")

    try:
        validate_embedding_batch([[1.0, 2.0, 3.0]], expected_count=1, dimension=2)
    except ValueError as exc:
        assert "dimension mismatch" in str(exc)
    else:  # pragma: no cover - assertion guard
        raise AssertionError("Expected dimension mismatch to raise")
