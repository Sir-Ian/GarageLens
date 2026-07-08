from __future__ import annotations

from garagelens.data.vehicle_filters import build_vehicle_filter
from garagelens.rag.retrieval import (
    RetrievalFilters,
    RetrievalQuery,
    build_retrieval_sql,
    format_pgvector_literal,
)


def test_retrieval_sql_uses_pgvector_cosine_distance_and_filters():
    request = RetrievalQuery(
        query="engine stalling",
        filters=RetrievalFilters(
            vehicle_filter=build_vehicle_filter(
                make="FORD",
                model="BRONCO SPORT",
                model_year=2021,
            ),
            component="engine",
            source_type="complaint",
        ),
        top_k=10,
    )

    sql, params = build_retrieval_sql(
        request,
        embedding_model="text-embedding-nomic-embed-text-v1.5",
        query_vector=[0.1, 0.2, 0.3],
    )

    assert "de.embedding <=> CAST(:query_vector AS vector)" in sql
    assert "JOIN rag_documents rd ON rd.id = de.rag_document_id" in sql
    assert "rd.make = :make" in sql
    assert "rd.source_type = :source_type" in sql
    assert params["embedding_model"] == "text-embedding-nomic-embed-text-v1.5"
    assert params["query_vector"] == "[0.1,0.2,0.3]"
    assert params["make"] == "FORD"
    assert params["model"] == "BRONCO SPORT"
    assert params["model_year"] == 2021
    assert params["component"] == "ENGINE"
    assert params["source_type"] == "complaint"
    assert params["top_k"] == 10


def test_pgvector_literal_formats_float_values():
    assert format_pgvector_literal([1, 2.5, -3]) == "[1.0,2.5,-3.0]"
