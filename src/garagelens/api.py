"""FastAPI app for the local GarageLens portfolio demo UI."""

from __future__ import annotations

from collections import defaultdict
from typing import Annotated

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from garagelens.data.vehicle_filters import build_vehicle_filter
from garagelens.rag.answer import (
    AnswerRequest,
    AnswerSummary,
    citation_key_for_document,
    generate_answer,
)
from garagelens.rag.retrieval import (
    NORMAL_RETRIEVAL_STRATEGY,
    SOURCE_AWARE_RETRIEVAL_STRATEGY,
)
from garagelens.rag.source_types import RAG_SOURCE_TYPES, SOURCE_TYPE_LABELS

DEFAULT_TOP_K = 9


class AskRequest(BaseModel):
    """Request body for asking GarageLens a vehicle question."""

    year: Annotated[int, Field(ge=1900, le=2100)]
    make: Annotated[str, Field(min_length=1, max_length=80)]
    model: Annotated[str, Field(min_length=1, max_length=120)]
    question: Annotated[str, Field(min_length=3, max_length=1000)]
    balanced_retrieval: bool = True
    top_k: Annotated[int, Field(ge=1, le=30)] = DEFAULT_TOP_K


class EvidenceMixItem(BaseModel):
    """Evidence mix row returned to the UI."""

    source_type: str
    label: str
    retrieved_count: int
    requested_count: int
    budgeted: bool


class CitationItem(BaseModel):
    """Citation/source identifier displayed by the UI."""

    citation_key: str
    source_type: str
    source_id: str
    title: str | None


class EvidenceItem(BaseModel):
    """One retrieved evidence row for grouped display."""

    rank: int
    source_rank: int
    distance: float
    source_type: str
    source_id: str
    citation_key: str
    vehicle: str
    component: str | None
    title: str | None
    preview: str
    evidence_text: str


class EvidenceGroup(BaseModel):
    """Evidence rows grouped by source type."""

    source_type: str
    label: str
    items: list[EvidenceItem]


class CitationAuditResponse(BaseModel):
    """Citation audit details for a generated answer."""

    ok: bool
    allowed_citations: list[str]
    cited_sources: list[str]
    unknown_citations: list[str]
    missing_citation: bool


class AskResponse(BaseModel):
    """Response body for one GarageLens answer."""

    answer_run_id: int
    retrieval_run_id: int
    query: str
    vehicle: str
    generation_model: str
    retrieval_strategy: str
    answer: str
    citation_audit_ok: bool
    citation_audit: CitationAuditResponse
    evidence_mix: list[EvidenceMixItem]
    citations: list[CitationItem]
    evidence_groups: list[EvidenceGroup]
    empty: bool


class HealthResponse(BaseModel):
    """Lightweight API health response."""

    ok: bool
    service: str


app = FastAPI(title="GarageLens Demo API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Return a lightweight health response for local UI startup."""

    return HealthResponse(ok=True, service="garagelens-demo-api")


@app.post("/api/ask", response_model=AskResponse)
def ask_garagelens(request: AskRequest) -> AskResponse:
    """Generate a local evidence-backed answer for a vehicle question."""

    try:
        answer_summary = generate_answer(
            AnswerRequest(
                query=request.question,
                vehicle_filter=build_vehicle_filter(
                    make=request.make,
                    model=request.model,
                    model_year=request.year,
                ),
                top_k=request.top_k,
                source_strategy=(
                    SOURCE_AWARE_RETRIEVAL_STRATEGY
                    if request.balanced_retrieval
                    else NORMAL_RETRIEVAL_STRATEGY
                ),
            )
        )
    except Exception as exc:  # noqa: BLE001 - user-facing local service diagnostics.
        raise HTTPException(
            status_code=503,
            detail=(
                "GarageLens could not answer with the local stack. Check Postgres, "
                f"pgvector, LM Studio, and loaded embeddings. Error: {exc}"
            ),
        ) from exc
    return build_ask_response(answer_summary, request=request)


def build_ask_response(answer_summary: AnswerSummary, *, request: AskRequest) -> AskResponse:
    """Build the API response from one generated answer summary."""

    evidence_groups = _group_evidence(answer_summary)
    return AskResponse(
        answer_run_id=answer_summary.answer_run_id,
        retrieval_run_id=answer_summary.retrieval_run_id,
        query=answer_summary.query,
        vehicle=f"{request.year} {request.make.upper()} {request.model.upper()}",
        generation_model=answer_summary.generation_model,
        retrieval_strategy=(
            SOURCE_AWARE_RETRIEVAL_STRATEGY
            if request.balanced_retrieval
            else NORMAL_RETRIEVAL_STRATEGY
        ),
        answer=answer_summary.answer,
        citation_audit_ok=answer_summary.citation_audit.ok,
        citation_audit=CitationAuditResponse(
            ok=answer_summary.citation_audit.ok,
            allowed_citations=list(answer_summary.citation_audit.allowed_citations),
            cited_sources=list(answer_summary.citation_audit.cited_sources),
            unknown_citations=list(answer_summary.citation_audit.unknown_citations),
            missing_citation=answer_summary.citation_audit.missing_citation,
        ),
        evidence_mix=[
            EvidenceMixItem(
                source_type=row.source_type,
                label=SOURCE_TYPE_LABELS[row.source_type],
                retrieved_count=row.retrieved_count,
                requested_count=row.requested_count,
                budgeted=row.budgeted,
            )
            for row in answer_summary.evidence_mix
        ],
        citations=_citation_items(answer_summary),
        evidence_groups=evidence_groups,
        empty=not answer_summary.evidence_documents,
    )


def _citation_items(answer_summary: AnswerSummary) -> list[CitationItem]:
    citations: dict[str, CitationItem] = {}
    for document in answer_summary.evidence_documents:
        citation_key = citation_key_for_document(document)
        citations.setdefault(
            citation_key,
            CitationItem(
                citation_key=citation_key,
                source_type=document.source_type,
                source_id=document.source_id,
                title=document.title,
            ),
        )
    return list(citations.values())


def _group_evidence(answer_summary: AnswerSummary) -> list[EvidenceGroup]:
    grouped: dict[str, list[EvidenceItem]] = defaultdict(list)
    for document in answer_summary.evidence_documents:
        grouped[document.source_type].append(
            EvidenceItem(
                rank=document.rank,
                source_rank=document.source_rank,
                distance=document.distance,
                source_type=document.source_type,
                source_id=document.source_id,
                citation_key=citation_key_for_document(document),
                vehicle=document.vehicle,
                component=document.component,
                title=document.title,
                preview=document.preview,
                evidence_text=document.evidence_text,
            )
        )
    return [
        EvidenceGroup(
            source_type=source_type,
            label=SOURCE_TYPE_LABELS[source_type],
            items=grouped[source_type],
        )
        for source_type in RAG_SOURCE_TYPES
    ]


def main() -> None:
    """Run the local API server for development."""

    uvicorn.run("garagelens.api:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
