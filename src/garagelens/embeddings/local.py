"""Local embedding provider selection and optional SentenceTransformers support."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from garagelens.config import Settings, get_settings
from garagelens.embeddings.schemas import (
    DEFAULT_EMBEDDING_PROVIDER,
    SENTENCE_TRANSFORMERS_PROVIDER,
    EmbeddingConfig,
)


class EmbeddingProvider(Protocol):
    """Minimal embedding provider interface for future ingestion jobs."""

    config: EmbeddingConfig

    def load(self) -> None:
        """Load the underlying embedding model."""

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a sequence of texts."""


@dataclass
class SentenceTransformerEmbeddingProvider:
    """Lazy local SentenceTransformers provider."""

    config: EmbeddingConfig
    _model: Any = field(default=None, init=False, repr=False)

    def load(self) -> None:
        """Load the configured SentenceTransformers model only when requested."""

        if self._model is not None:
            return
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is not installed. Run `make setup` or "
                '`python3 -m pip install -e ".[dev]"`.'
            ) from exc
        self._model = SentenceTransformer(self.config.model)

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed texts with normalized vectors."""

        self.load()
        vectors = self._model.encode(  # type: ignore[union-attr]
            list(texts),
            normalize_embeddings=True,
        )
        return [list(map(float, vector)) for vector in vectors]


@dataclass(frozen=True)
class EmbeddingInfo:
    """User-facing embedding configuration and optional load result."""

    config: EmbeddingConfig
    loaded: bool = False
    error_message: str | None = None

    @property
    def ok(self) -> bool:
        """Whether the requested inspection succeeded."""

        return self.error_message is None


def make_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    """Create the configured local embedding provider without loading heavy resources."""

    config = EmbeddingConfig.from_settings(settings or get_settings())
    if config.provider == DEFAULT_EMBEDDING_PROVIDER:
        from garagelens.embeddings.lmstudio import LMStudioEmbeddingProvider

        return LMStudioEmbeddingProvider(config=config)
    if config.provider == SENTENCE_TRANSFORMERS_PROVIDER:
        return SentenceTransformerEmbeddingProvider(config=config)
    raise ValueError(f"Unsupported embedding provider: {config.provider}")


def inspect_embedding_configuration(
    settings: Settings | None = None,
    *,
    load_model: bool = False,
) -> EmbeddingInfo:
    """Inspect embedding configuration, optionally loading the local model."""

    config = EmbeddingConfig.from_settings(settings or get_settings())
    if not load_model:
        return EmbeddingInfo(config=config)

    try:
        provider = make_embedding_provider(settings)
        provider.load()
    except Exception as exc:  # noqa: BLE001 - this is a readiness command.
        return EmbeddingInfo(config=config, loaded=False, error_message=str(exc))
    return EmbeddingInfo(config=config, loaded=True)


def format_embedding_info(info: EmbeddingInfo) -> str:
    """Return a user-facing embedding configuration report."""

    lines = [
        "Embedding configuration",
        f"provider: {info.config.provider}",
        f"model: {info.config.model}",
        f"dimension: {info.config.dimension}",
    ]
    if info.config.base_url and info.config.provider == DEFAULT_EMBEDDING_PROVIDER:
        lines.append(f"base_url: {info.config.base_url}")
    if info.config.expected_dimension is not None:
        lines.append(f"known_model_dimension: {info.config.expected_dimension}")
    if not info.loaded:
        lines.append("model_loaded: no")
        lines.append("Use `embedding-info --load` to load the model explicitly.")
    else:
        lines.append("model_loaded: yes")
    if info.error_message:
        lines.append(f"load_error: {info.error_message}")
    return "\n".join(lines)
