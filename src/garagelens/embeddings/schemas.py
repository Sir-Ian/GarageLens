"""Schemas for local embedding configuration."""

from __future__ import annotations

from dataclasses import dataclass

from garagelens.config import Settings

DEFAULT_EMBEDDING_PROVIDER = "sentence_transformers"
DEFAULT_EMBEDDING_MODEL = "BAAI/bge-base-en-v1.5"
DEFAULT_EMBEDDING_DIM = 768
KNOWN_EMBEDDING_DIMS = {
    DEFAULT_EMBEDDING_MODEL: DEFAULT_EMBEDDING_DIM,
    "BAAI/bge-small-en-v1.5": 384,
}


@dataclass(frozen=True)
class EmbeddingConfig:
    """Local embedding provider configuration."""

    provider: str
    model: str
    dimension: int

    @property
    def expected_dimension(self) -> int | None:
        """Return the known embedding dimension for this model, when known."""

        return KNOWN_EMBEDDING_DIMS.get(self.model)

    @property
    def dimension_matches_known_model(self) -> bool:
        """Whether the configured dimension matches the known model dimension."""

        expected = self.expected_dimension
        return expected is None or expected == self.dimension

    @classmethod
    def from_settings(cls, settings: Settings) -> EmbeddingConfig:
        """Build embedding config from application settings."""

        return cls(
            provider=settings.embedding_provider,
            model=settings.embedding_model,
            dimension=settings.embedding_dim,
        )
