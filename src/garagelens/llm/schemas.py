"""Schemas for local LLM provider configuration."""

from __future__ import annotations

from dataclasses import dataclass

from garagelens.config import Settings


@dataclass(frozen=True)
class LMStudioConfig:
    """Configuration for LM Studio's OpenAI-compatible local API."""

    base_url: str
    model: str
    api_key: str

    @property
    def models_url(self) -> str:
        """Return the OpenAI-compatible models endpoint URL."""

        return f"{self.base_url.rstrip('/')}/models"

    @property
    def chat_completions_url(self) -> str:
        """Return the OpenAI-compatible chat completions endpoint URL."""

        return f"{self.base_url.rstrip('/')}/chat/completions"

    @classmethod
    def from_settings(cls, settings: Settings) -> LMStudioConfig:
        """Build LM Studio config from application settings."""

        return cls(
            base_url=settings.lmstudio_base_url,
            model=settings.lmstudio_model,
            api_key=settings.lmstudio_api_key,
        )
