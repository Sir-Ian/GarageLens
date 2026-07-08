"""Embedding provider checks and shared embedding utilities."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from garagelens.config import Settings, get_settings
from garagelens.embeddings.lmstudio import (
    LMStudioEmbeddingProvider,
    infer_embedding_dimension,
)
from garagelens.embeddings.local import make_embedding_provider
from garagelens.embeddings.schemas import DEFAULT_EMBEDDING_PROVIDER, EmbeddingConfig


@dataclass(frozen=True)
class EmbeddingCheckResult:
    """Result of a live embedding provider dimension check."""

    config: EmbeddingConfig
    ok: bool
    returned_dimension: int | None = None
    error_message: str | None = None


def run_embedding_check(
    settings: Settings | None = None,
    *,
    sample_text: str = "GarageLens local embedding dimension check.",
    timeout_seconds: float = 30.0,
    client: httpx.Client | None = None,
) -> EmbeddingCheckResult:
    """Call the configured local embedding provider and validate vector dimensions."""

    selected_settings = settings or get_settings()
    config = EmbeddingConfig.from_settings(selected_settings)
    try:
        provider = make_embedding_provider(selected_settings)
        if config.provider == DEFAULT_EMBEDDING_PROVIDER and client is not None:
            provider = LMStudioEmbeddingProvider(
                config=config,
                timeout_seconds=timeout_seconds,
                client=client,
            )
        vectors = provider.embed_texts([sample_text])
        returned_dimension = infer_embedding_dimension(vectors)
        if returned_dimension != config.dimension:
            return EmbeddingCheckResult(
                config=config,
                ok=False,
                returned_dimension=returned_dimension,
                error_message=(
                    f"Embedding dimension mismatch: expected {config.dimension}, "
                    f"got {returned_dimension}."
                ),
            )
        return EmbeddingCheckResult(
            config=config,
            ok=True,
            returned_dimension=returned_dimension,
        )
    except Exception as exc:  # noqa: BLE001 - readiness command should not stack trace.
        return EmbeddingCheckResult(config=config, ok=False, error_message=str(exc))


def format_embedding_check(result: EmbeddingCheckResult) -> str:
    """Format a user-facing embedding check report."""

    lines = [
        "Embedding readiness check",
        f"provider: {result.config.provider}",
        f"model: {result.config.model}",
        f"base_url: {result.config.base_url or 'n/a'}",
        f"configured_dimension: {result.config.dimension}",
    ]
    if result.returned_dimension is not None:
        lines.append(f"returned_dimension: {result.returned_dimension}")
    if result.ok:
        lines.append("status: ready")
    else:
        lines.append("status: failed")
        lines.append(f"message: {result.error_message or 'unknown error'}")
        lines.append("Next step: start LM Studio local server and load the embedding model.")
    return "\n".join(lines)
