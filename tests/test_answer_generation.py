from __future__ import annotations

from garagelens.rag.answer import (
    allowed_citation_keys,
    audit_answer_citations,
    build_answer_messages,
    build_evidence_text,
    citation_key_for_document,
    count_evidence_by_source_type,
    extract_citation_keys,
    official_source_identifier,
)
from garagelens.rag.retrieval import RetrievedDocument


def _document(
    *,
    rank: int,
    source_type: str,
    source_id: str,
    evidence_text: str,
) -> RetrievedDocument:
    return RetrievedDocument(
        rank=rank,
        source_rank=rank,
        distance=0.42,
        source_type=source_type,
        source_id=source_id,
        vehicle="2021 FORD BRONCO SPORT",
        component="ENGINE",
        title="Complaint: 2021 FORD BRONCO SPORT ENGINE",
        preview=evidence_text[:60],
        evidence_text=evidence_text,
        rag_document_id=rank,
    )


def test_evidence_text_groups_sources_and_includes_source_ids():
    complaint = _document(
        rank=1,
        source_type="complaint",
        source_id="114|FORD|BRONCO SPORT|2021|ENGINE",
        evidence_text="Source Type: Consumer Complaint Summary: engine stalled.",
    )
    recall = _document(
        rank=2,
        source_type="recall",
        source_id="23V123|FORD|BRONCO SPORT|2021|ENGINE",
        evidence_text="Source Type: NHTSA Recall Summary: engine issue.",
    )

    evidence = build_evidence_text((complaint, recall), max_chars_per_document=200)

    assert "## Owner complaints" in evidence
    assert "## Official recalls" in evidence
    assert "[complaint:114]" in evidence
    assert "[recall:23V123]" in evidence
    assert "No retrieved manufacturer communications evidence was available." in evidence


def test_answer_messages_restrict_model_to_retrieved_evidence():
    messages = build_answer_messages(
        question="What should I know?",
        evidence="## Owner complaints\n### [complaint:1]\nEvidence: engine stalled.",
    )

    assert messages[0].role == "system"
    assert "only the retrieved evidence" in messages[0].content
    assert "Do not use outside knowledge" in messages[0].content
    assert messages[1].role == "user"
    assert "Question:\nWhat should I know?" in messages[1].content
    assert "[complaint:1]" in messages[1].content


def test_citation_audit_allows_only_retrieved_source_ids():
    document = _document(
        rank=1,
        source_type="complaint",
        source_id="114|FORD|BRONCO SPORT|2021|ENGINE",
        evidence_text="engine stalled",
    )
    allowed = allowed_citation_keys((document,))

    ok_audit = audit_answer_citations(
        "The engine stalled [complaint:114].",
        allowed_citations=allowed,
    )
    unknown_audit = audit_answer_citations(
        "The engine stalled [complaint:made-up].",
        allowed_citations=allowed,
    )
    missing_audit = audit_answer_citations("The engine stalled.", allowed_citations=allowed)

    assert ok_audit.ok is True
    assert unknown_audit.ok is False
    assert unknown_audit.unknown_citations == ("complaint:made-up",)
    assert missing_audit.ok is False
    assert missing_audit.missing_citation is True


def test_citation_extraction_splits_combined_brackets():
    citations = extract_citation_keys(
        "Power loss was reported [complaint:11506164, complaint:11527510]."
    )

    assert citations == ("complaint:11506164", "complaint:11527510")


def test_citation_keys_and_counts_are_source_aware():
    complaint = _document(
        rank=1,
        source_type="complaint",
        source_id="c1|FORD|BRONCO SPORT|2021|ENGINE",
        evidence_text="a",
    )
    communication = _document(
        rank=2,
        source_type="manufacturer_communication",
        source_id="m1",
        evidence_text="b",
    )

    assert citation_key_for_document(complaint) == "complaint:c1"
    assert official_source_identifier("c1|FORD|BRONCO SPORT|2021|ENGINE") == "c1"
    assert allowed_citation_keys((complaint, communication)) == (
        "complaint:c1",
        "manufacturer_communication:m1",
    )
    assert count_evidence_by_source_type((complaint, communication)) == {
        "complaint": 1,
        "recall": 0,
        "manufacturer_communication": 1,
    }
