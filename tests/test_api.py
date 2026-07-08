from __future__ import annotations

from fastapi.testclient import TestClient

from garagelens.api import app
from garagelens.rag.answer import AnswerSummary, CitationAudit
from garagelens.rag.retrieval import RetrievedDocument, SourceBudgetSummary


def test_ask_api_returns_answer_mix_citations_and_grouped_evidence(monkeypatch):
    def fake_generate_answer(_request):
        return AnswerSummary(
            answer_run_id=10,
            retrieval_run_id=20,
            query="What should I know before buying this car?",
            answer="Grounded answer [complaint:1] [recall:2] [manufacturer_communication:3].",
            generation_model="gemma",
            evidence_counts={
                "complaint": 1,
                "recall": 1,
                "manufacturer_communication": 1,
            },
            evidence_mix=(
                SourceBudgetSummary("complaint", 3, 1),
                SourceBudgetSummary("recall", 3, 1),
                SourceBudgetSummary("manufacturer_communication", 3, 1),
            ),
            evidence_documents=(
                _document(1, "complaint"),
                _document(2, "recall"),
                _document(3, "manufacturer_communication"),
            ),
            citation_audit=CitationAudit(
                allowed_citations=("complaint:1", "recall:2", "manufacturer_communication:3"),
                cited_sources=("complaint:1", "recall:2", "manufacturer_communication:3"),
                unknown_citations=(),
                missing_citation=False,
            ),
            runtime_seconds=1.0,
        )

    monkeypatch.setattr("garagelens.api.generate_answer", fake_generate_answer)

    response = TestClient(app).post(
        "/api/ask",
        json={
            "year": 2021,
            "make": "Ford",
            "model": "Bronco Sport",
            "question": "What should I know before buying this car?",
            "balanced_retrieval": True,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["citation_audit_ok"] is True
    assert payload["retrieval_strategy"] == "source_aware"
    assert [row["retrieved_count"] for row in payload["evidence_mix"]] == [1, 1, 1]
    assert {item["citation_key"] for item in payload["citations"]} == {
        "complaint:1",
        "recall:2",
        "manufacturer_communication:3",
    }
    assert [group["source_type"] for group in payload["evidence_groups"]] == [
        "complaint",
        "recall",
        "manufacturer_communication",
    ]


def _document(rank: int, source_type: str) -> RetrievedDocument:
    return RetrievedDocument(
        rank=rank,
        source_rank=1,
        distance=0.1,
        source_type=source_type,
        source_id=str(rank),
        vehicle="2021 FORD BRONCO SPORT",
        component="ENGINE",
        title=f"{source_type} title",
        preview=f"{source_type} preview",
        evidence_text=f"{source_type} evidence",
        rag_document_id=rank,
    )
