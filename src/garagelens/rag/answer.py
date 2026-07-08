"""Evidence-backed answer generation using retrieved GarageLens documents only."""

from __future__ import annotations

import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.orm import Session, sessionmaker

from garagelens.config import Settings, get_settings
from garagelens.data.vehicle_filters import VehicleFilter
from garagelens.db.connection import session_scope
from garagelens.db.models import AnswerRun
from garagelens.embeddings.local import EmbeddingProvider
from garagelens.llm.lmstudio import ChatMessage, LMStudioChatClient
from garagelens.llm.schemas import LMStudioConfig
from garagelens.rag.prompts import (
    ANSWER_PROMPT_VERSION,
    ANSWER_SYSTEM_PROMPT,
    ANSWER_USER_TEMPLATE,
)
from garagelens.rag.retrieval import (
    SOURCE_AWARE_RETRIEVAL_STRATEGY,
    RetrievalFilters,
    RetrievalQuery,
    RetrievedDocument,
    SourceBudgetSummary,
    format_evidence_mix,
    retrieve_documents,
)
from garagelens.rag.source_types import RAG_SOURCE_TYPES, SOURCE_TYPE_LABELS

CITATION_PATTERN = re.compile(r"\[([a-z_]+:[^\]]+)\]")


class ChatCompleter(Protocol):
    """Minimal chat completion interface used by answer generation."""

    def complete(
        self,
        messages: tuple[ChatMessage, ...],
        *,
        temperature: float = 0.1,
        max_tokens: int = 900,
    ) -> str:
        """Return assistant text for a chat request."""


@dataclass(frozen=True)
class AnswerRequest:
    """Structured request for evidence-backed answer generation."""

    query: str
    vehicle_filter: VehicleFilter = VehicleFilter()
    component: str | None = None
    source_type: str | None = None
    top_k: int = 8
    source_strategy: str = SOURCE_AWARE_RETRIEVAL_STRATEGY
    max_evidence_chars_per_document: int = 1200


@dataclass(frozen=True)
class CitationAudit:
    """Citation validation result for a generated answer."""

    allowed_citations: tuple[str, ...]
    cited_sources: tuple[str, ...]
    unknown_citations: tuple[str, ...]
    missing_citation: bool

    @property
    def ok(self) -> bool:
        """Whether citations are present and all citations point to retrieved sources."""

        return not self.missing_citation and not self.unknown_citations


@dataclass(frozen=True)
class AnswerSummary:
    """Summary for one answer generation run."""

    answer_run_id: int
    retrieval_run_id: int
    query: str
    answer: str
    generation_model: str
    evidence_counts: dict[str, int]
    evidence_mix: tuple[SourceBudgetSummary, ...]
    evidence_documents: tuple[RetrievedDocument, ...]
    citation_audit: CitationAudit
    runtime_seconds: float


def generate_answer(
    request: AnswerRequest,
    *,
    settings: Settings | None = None,
    embedding_provider: EmbeddingProvider | None = None,
    chat_client: ChatCompleter | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> AnswerSummary:
    """Retrieve evidence, generate a grounded answer, and persist `answer_runs`."""

    started_at = time.monotonic()
    selected_settings = settings or get_settings()
    retrieval_summary = retrieve_documents(
        RetrievalQuery(
            query=request.query,
            filters=RetrievalFilters(
                vehicle_filter=request.vehicle_filter,
                component=request.component,
                source_type=request.source_type,
            ),
            top_k=request.top_k,
            source_strategy=request.source_strategy,
        ),
        settings=selected_settings,
        provider=embedding_provider,
        session_factory=session_factory,
    )
    evidence = build_evidence_text(
        retrieval_summary.results,
        max_chars_per_document=request.max_evidence_chars_per_document,
    )
    evidence_counts = count_evidence_by_source_type(retrieval_summary.results)
    allowed_citations = allowed_citation_keys(retrieval_summary.results)

    if not retrieval_summary.results:
        answer = (
            "No retrieved evidence was available for this question, so GarageLens cannot "
            "generate an evidence-backed answer from the local database."
        )
    else:
        selected_chat_client = chat_client or LMStudioChatClient(
            config=LMStudioConfig.from_settings(selected_settings)
        )
        answer = selected_chat_client.complete(
            build_answer_messages(question=request.query, evidence=evidence),
            temperature=0.1,
            max_tokens=1200,
        )

    citation_audit = audit_answer_citations(answer, allowed_citations=allowed_citations)
    metadata = {
        "prompt_version": ANSWER_PROMPT_VERSION,
        "evidence_counts": evidence_counts,
        "allowed_citations": list(allowed_citations),
        "cited_sources": list(citation_audit.cited_sources),
        "unknown_citations": list(citation_audit.unknown_citations),
        "citation_audit_ok": citation_audit.ok,
        "retrieval_result_count": len(retrieval_summary.results),
        "evidence_mix": [
            {
                "source_type": row.source_type,
                "budget": row.requested_count,
                "retrieved": row.retrieved_count,
            }
            for row in retrieval_summary.evidence_mix
        ],
    }

    with session_scope(session_factory) as session:
        answer_run = AnswerRun(
            query=request.query,
            answer=answer,
            generation_model=selected_settings.lmstudio_model,
            retrieval_run_id=retrieval_summary.retrieval_run_id,
            metadata_json=metadata,
        )
        session.add(answer_run)
        session.flush()
        answer_run_id = int(answer_run.id)

    return AnswerSummary(
        answer_run_id=answer_run_id,
        retrieval_run_id=retrieval_summary.retrieval_run_id,
        query=request.query,
        answer=answer,
        generation_model=selected_settings.lmstudio_model,
        evidence_counts=evidence_counts,
        evidence_mix=retrieval_summary.evidence_mix,
        evidence_documents=retrieval_summary.results,
        citation_audit=citation_audit,
        runtime_seconds=time.monotonic() - started_at,
    )


def build_answer_messages(*, question: str, evidence: str) -> tuple[ChatMessage, ...]:
    """Build the local Gemma chat messages for answer generation."""

    return (
        ChatMessage(role="system", content=ANSWER_SYSTEM_PROMPT),
        ChatMessage(
            role="user",
            content=ANSWER_USER_TEMPLATE.format(question=question, evidence=evidence),
        ),
    )


def build_evidence_text(
    documents: tuple[RetrievedDocument, ...],
    *,
    max_chars_per_document: int = 1200,
) -> str:
    """Build grouped evidence text for the answer prompt."""

    grouped: dict[str, list[RetrievedDocument]] = defaultdict(list)
    for document in documents:
        grouped[document.source_type].append(document)

    sections: list[str] = []
    for source_type in RAG_SOURCE_TYPES:
        label = SOURCE_TYPE_LABELS[source_type]
        sections.append(f"## {label}")
        source_documents = grouped.get(source_type, [])
        if not source_documents:
            sections.append(f"No retrieved {label.lower()} evidence was available.")
            continue
        for document in source_documents:
            citation_key = citation_key_for_document(document)
            sections.extend(
                [
                    f"### [{citation_key}]",
                    f"Rank: {document.rank}",
                    f"Distance: {document.distance:.6f}",
                    f"Vehicle: {document.vehicle}",
                    f"Component: {document.component or 'UNKNOWN'}",
                    f"Title: {document.title or 'untitled'}",
                    "Evidence:",
                    truncate_evidence(document.evidence_text, max_chars=max_chars_per_document),
                ]
            )
    return "\n".join(sections)


def citation_key_for_document(document: RetrievedDocument) -> str:
    """Return the required source citation key for a retrieved document."""

    return f"{document.source_type}:{official_source_identifier(document.source_id)}"


def official_source_identifier(source_id: str) -> str:
    """Return the human-sized official source identifier from a stable source key."""

    source_id = source_id.strip()
    if "|" not in source_id:
        return source_id
    return source_id.split("|", maxsplit=1)[0]


def allowed_citation_keys(documents: tuple[RetrievedDocument, ...]) -> tuple[str, ...]:
    """Return citation keys that are allowed in an answer."""

    return tuple(citation_key_for_document(document) for document in documents)


def audit_answer_citations(answer: str, *, allowed_citations: tuple[str, ...]) -> CitationAudit:
    """Check that generated citation keys are present and came from retrieved docs."""

    cited_sources = extract_citation_keys(answer)
    allowed_set = set(allowed_citations)
    unknown = tuple(citation for citation in cited_sources if citation not in allowed_set)
    return CitationAudit(
        allowed_citations=allowed_citations,
        cited_sources=cited_sources,
        unknown_citations=unknown,
        missing_citation=bool(allowed_citations) and not cited_sources,
    )


def extract_citation_keys(answer: str) -> tuple[str, ...]:
    """Extract one or more citation keys from square-bracket citation groups."""

    citations: list[str] = []
    for bracket_content in CITATION_PATTERN.findall(answer):
        citations.extend(
            citation.strip() for citation in re.split(r"[,;]", bracket_content) if citation.strip()
        )
    return tuple(dict.fromkeys(citations))


def count_evidence_by_source_type(documents: tuple[RetrievedDocument, ...]) -> dict[str, int]:
    """Count retrieved evidence by source type."""

    counts = Counter(document.source_type for document in documents)
    return {source_type: counts.get(source_type, 0) for source_type in RAG_SOURCE_TYPES}


def truncate_evidence(text: str, *, max_chars: int) -> str:
    """Keep prompt evidence bounded without dropping source metadata."""

    compact = " ".join(text.split())
    if len(compact) <= max_chars:
        return compact
    return f"{compact[: max_chars - 3]}..."


def format_answer_summary(summary: AnswerSummary) -> str:
    """Format generated answer output for CLI display."""

    lines = [
        "Evidence-backed answer",
        f"answer_run_id: {summary.answer_run_id}",
        f"retrieval_run_id: {summary.retrieval_run_id}",
        f"generation_model: {summary.generation_model}",
        f"runtime_seconds: {summary.runtime_seconds:.2f}",
        "evidence_mix:",
    ]
    lines.extend(format_evidence_mix(summary.evidence_mix))
    lines.extend(["", "evidence_counts:"])
    lines.extend(
        f"- {source_type}: {count}" for source_type, count in summary.evidence_counts.items()
    )
    lines.extend(
        [
            f"citation_audit_ok: {str(summary.citation_audit.ok).lower()}",
            "",
            "answer:",
            summary.answer,
        ]
    )
    if summary.citation_audit.unknown_citations:
        lines.extend(["", "unknown citations:"])
        lines.extend(f"- {citation}" for citation in summary.citation_audit.unknown_citations)
    if summary.citation_audit.missing_citation:
        lines.append("warning: answer did not include citations to retrieved evidence.")
    return "\n".join(lines)
