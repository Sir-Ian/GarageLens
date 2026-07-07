"""Retrieval interfaces and placeholders."""

from dataclasses import dataclass, field
from typing import Any


class RetrievalNotConfiguredError(RuntimeError):
    """Raised when retrieval is called before embeddings and indexes exist."""


@dataclass(frozen=True)
class RetrievalQuery:
    """Structured retrieval request."""

    question: str
    filters: dict[str, Any] = field(default_factory=dict)
    top_k: int = 8


@dataclass(frozen=True)
class RetrievalResult:
    """One ranked retrieval result."""

    document_id: str
    score: float
    rank: int
    metadata: dict[str, Any] = field(default_factory=dict)


def retrieve(_query: RetrievalQuery) -> list[RetrievalResult]:
    """Placeholder retrieval entry point."""

    raise RetrievalNotConfiguredError(
        "Retrieval is not configured yet. Build RAG documents, generate local embeddings, "
        "and create pgvector-backed search before calling retrieve()."
    )
