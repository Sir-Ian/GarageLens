"""Shared RAG source-type constants and helpers."""

from __future__ import annotations

RAG_SOURCE_TYPES = ("complaint", "recall", "manufacturer_communication")

SOURCE_TYPE_LABELS = {
    "complaint": "Owner complaints",
    "recall": "Official recalls",
    "manufacturer_communication": "Manufacturer communications",
}

SOURCE_TYPE_ALIASES = {
    "complaints": "complaint",
    "owner_complaints": "complaint",
    "recalls": "recall",
    "official_recalls": "recall",
    "tsb": "manufacturer_communication",
    "tsbs": "manufacturer_communication",
    "manufacturer_communications": "manufacturer_communication",
}


def canonical_source_type(source_type: str) -> str:
    """Normalize user-facing source names to stored RAG source types."""

    normalized = source_type.strip().lower()
    return SOURCE_TYPE_ALIASES.get(normalized, normalized)
