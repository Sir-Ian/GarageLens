"""RAG document primitives."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RAGDocument:
    """A retrieval-ready document with source metadata."""

    document_id: str
    source_type: str
    source_id: str
    title: str
    body: str
    metadata: dict[str, Any] = field(default_factory=dict)


def make_document_id(namespace: str, source_id: str) -> str:
    """Create a stable document ID from a namespace and source record ID."""

    cleaned_namespace = namespace.strip().lower()
    cleaned_source_id = source_id.strip()
    if not cleaned_namespace or not cleaned_source_id:
        raise ValueError("Document namespace and source ID are required.")
    return f"{cleaned_namespace}:{cleaned_source_id}"
