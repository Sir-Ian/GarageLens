"""LM Studio OpenAI-compatible embedding provider."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import httpx

from garagelens.embeddings.schemas import EmbeddingConfig

DEFAULT_EMBEDDING_TIMEOUT_SECONDS = 30.0


class EmbeddingProviderError(RuntimeError):
    """Raised when a local embedding provider returns an unusable response."""


@dataclass
class LMStudioEmbeddingProvider:
    """OpenAI-compatible embeddings client for LM Studio's local server."""

    config: EmbeddingConfig
    timeout_seconds: float = DEFAULT_EMBEDDING_TIMEOUT_SECONDS
    client: httpx.Client | None = None

    @property
    def embeddings_url(self) -> str:
        """Return the OpenAI-compatible embeddings endpoint."""

        if not self.config.base_url:
            raise EmbeddingProviderError("LM Studio base URL is required for embeddings.")
        return f"{self.config.base_url.rstrip('/')}/embeddings"

    def load(self) -> None:
        """No-op for API-backed local embeddings."""

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a sequence of texts through LM Studio."""

        if not texts:
            return []

        payload = build_embedding_request_payload(model=self.config.model, texts=texts)
        headers = (
            {"Authorization": f"Bearer {self.config.api_key}"} if self.config.api_key else None
        )
        try:
            if self.client is None:
                with httpx.Client(timeout=self.timeout_seconds) as owned_client:
                    response = owned_client.post(self.embeddings_url, json=payload, headers=headers)
            else:
                response = self.client.post(self.embeddings_url, json=payload, headers=headers)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise EmbeddingProviderError(
                f"LM Studio embeddings returned HTTP {exc.response.status_code}."
            ) from exc
        except httpx.RequestError as exc:
            raise EmbeddingProviderError(f"LM Studio embeddings are unreachable: {exc}") from exc

        try:
            return parse_embedding_response(response.json())
        except ValueError as exc:
            raise EmbeddingProviderError(
                f"LM Studio embeddings response was not usable: {exc}"
            ) from exc


def build_embedding_request_payload(*, model: str, texts: Sequence[str]) -> dict[str, Any]:
    """Build the OpenAI-compatible embeddings request payload."""

    return {"model": model, "input": list(texts)}


def parse_embedding_response(payload: Any) -> list[list[float]]:
    """Parse an OpenAI-compatible embeddings response."""

    if not isinstance(payload, dict):
        raise ValueError("response payload must be an object")
    data = payload.get("data")
    if not isinstance(data, list):
        raise ValueError("response payload must contain a data list")

    indexed_vectors: list[tuple[int, list[float]]] = []
    unindexed_vectors: list[list[float]] = []
    for fallback_index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError("embedding data item must be an object")
        embedding = item.get("embedding")
        if not isinstance(embedding, list):
            raise ValueError("embedding data item must contain an embedding list")
        vector = [_coerce_float(value) for value in embedding]
        index = item.get("index")
        if isinstance(index, int):
            indexed_vectors.append((index, vector))
        else:
            indexed_vectors.append((fallback_index, vector))
            unindexed_vectors.append(vector)

    if unindexed_vectors and len(unindexed_vectors) == len(data):
        return unindexed_vectors
    return [vector for _index, vector in sorted(indexed_vectors, key=lambda pair: pair[0])]


def infer_embedding_dimension(vectors: Sequence[Sequence[float]]) -> int | None:
    """Return the embedding dimension when at least one vector is present."""

    if not vectors:
        return None
    return len(vectors[0])


def _coerce_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"embedding value is not numeric: {value!r}") from exc
