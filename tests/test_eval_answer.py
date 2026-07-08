from __future__ import annotations

from garagelens.evals.answer import evaluate_answer_summary, format_answer_eval_summary
from garagelens.rag.answer import AnswerSummary, CitationAudit
from garagelens.rag.retrieval import RetrievedDocument, SourceBudgetSummary


def _answer_summary(answer: str) -> AnswerSummary:
    return AnswerSummary(
        answer_run_id=7,
        retrieval_run_id=6,
        query="What should I know?",
        answer=answer,
        generation_model="gemma",
        evidence_counts={
            "complaint": 3,
            "recall": 3,
            "manufacturer_communication": 3,
        },
        evidence_mix=(
            SourceBudgetSummary("complaint", 3, 3),
            SourceBudgetSummary("recall", 3, 3),
            SourceBudgetSummary("manufacturer_communication", 3, 3),
        ),
        evidence_documents=(
            RetrievedDocument(
                rank=1,
                source_rank=1,
                distance=0.1,
                source_type="complaint",
                source_id="1",
                vehicle="2021 FORD BRONCO SPORT",
                component="ENGINE",
                title="Complaint",
                preview="owner complaint",
                evidence_text="owner complaint",
                rag_document_id=1,
            ),
        ),
        citation_audit=CitationAudit(
            allowed_citations=("complaint:1",),
            cited_sources=("complaint:1",),
            unknown_citations=(),
            missing_citation=False,
        ),
        runtime_seconds=1.2,
    )


def test_answer_eval_checks_citations_mix_sections_and_limits():
    summary = evaluate_answer_summary(
        _answer_summary(
            """
            ## Short answer
            Use the retrieved evidence only [complaint:1].
            ## Owner complaints
            Complaint evidence is present [complaint:1].
            ## Official recalls
            Recall evidence is present [complaint:1].
            ## Manufacturer communications
            Manufacturer communications are present [complaint:1].
            ## Evidence limits
            Evidence limits remain because this only covers retrieved local records.
            """
        )
    )

    assert summary.ok is True
    assert "passed: 5" in format_answer_eval_summary(summary)


def test_answer_eval_flags_unsupported_claim_markers():
    summary = evaluate_answer_summary(
        _answer_summary(
            "Complaint recall manufacturer evidence limits. A class action proves everything."
        )
    )

    failed_checks = {check.name for check in summary.checks if not check.passed}

    assert "unsupported_claim_prevention" in failed_checks
