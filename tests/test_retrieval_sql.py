from __future__ import annotations

from garagelens.data.vehicle_filters import build_vehicle_filter
from garagelens.rag.retrieval import (
    NORMAL_RETRIEVAL_STRATEGY,
    RetrievalFilters,
    RetrievalQuery,
    RetrievedDocument,
    build_retrieval_sql,
    default_source_budgets,
    format_evidence_mix,
    format_pgvector_literal,
    source_budgets_for_request,
    summarize_evidence_mix,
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


def test_default_source_budgets_distribute_top_k_across_source_types():
    assert default_source_budgets(9) == (
        ("complaint", 3),
        ("recall", 3),
        ("manufacturer_communication", 3),
    )
    assert default_source_budgets(10) == (
        ("complaint", 4),
        ("recall", 3),
        ("manufacturer_communication", 3),
    )
    assert source_budgets_for_request(
        RetrievalQuery(
            query="engine",
            filters=RetrievalFilters(source_type="recall"),
            top_k=5,
        )
    ) == (("recall", 5),)
    assert source_budgets_for_request(
        RetrievalQuery(
            query="engine",
            top_k=9,
            source_strategy=NORMAL_RETRIEVAL_STRATEGY,
        )
    ) == (
        ("complaint", 0),
        ("recall", 0),
        ("manufacturer_communication", 0),
    )


def test_retrieval_sql_can_override_source_type_and_budget():
    request = RetrievalQuery(query="engine stalling", top_k=9)

    _sql, params = build_retrieval_sql(
        request,
        embedding_model="text-embedding-nomic-embed-text-v1.5",
        query_vector=[0.1, 0.2, 0.3],
        source_type_override="recall",
        top_k_override=3,
    )

    assert params["source_type"] == "recall"
    assert params["top_k"] == 3


def test_evidence_mix_reports_retrieved_counts_against_budgets():
    document = RetrievedDocument(
        rank=1,
        source_rank=1,
        distance=0.12,
        source_type="complaint",
        source_id="1",
        vehicle="2021 FORD BRONCO SPORT",
        component="ENGINE",
        title="Complaint",
        preview="engine stalled",
        evidence_text="engine stalled",
        rag_document_id=1,
    )

    evidence_mix = summarize_evidence_mix(
        (
            ("complaint", 2),
            ("recall", 2),
        ),
        (document,),
    )

    assert format_evidence_mix(evidence_mix) == [
        "- complaint: 1 retrieved (budget 2)",
        "- recall: 0 retrieved (budget 2)",
    ]

    normal_mix = summarize_evidence_mix(
        (
            ("complaint", 0),
            ("recall", 0),
        ),
        (document,),
        budgeted=False,
    )

    assert format_evidence_mix(normal_mix) == [
        "- complaint: 1 retrieved (no reserved budget)",
        "- recall: 0 retrieved (no reserved budget)",
    ]
