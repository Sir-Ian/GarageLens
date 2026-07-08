"""LM Studio local API readiness checks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from garagelens.config import Settings, get_settings
from garagelens.llm.schemas import LMStudioConfig


@dataclass(frozen=True)
class LMStudioHealth:
    """Result from a lightweight LM Studio connectivity check."""

    config: LMStudioConfig
    ok: bool
    status_code: int | None = None
    models: tuple[str, ...] = ()
    error_message: str | None = None


class LMStudioChatError(RuntimeError):
    """Raised when local LM Studio chat generation fails."""


@dataclass(frozen=True)
class ChatMessage:
    """OpenAI-compatible chat message."""

    role: str
    content: str


@dataclass
class LMStudioChatClient:
    """Minimal OpenAI-compatible chat client for LM Studio."""

    config: LMStudioConfig
    timeout_seconds: float = 120.0
    client: httpx.Client | None = None

    def complete(
        self,
        messages: tuple[ChatMessage, ...],
        *,
        temperature: float = 0.1,
        max_tokens: int = 900,
    ) -> str:
        """Generate a local chat completion."""

        payload = build_chat_completion_payload(
            model=self.config.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        headers = (
            {"Authorization": f"Bearer {self.config.api_key}"} if self.config.api_key else None
        )
        try:
            if self.client is None:
                with httpx.Client(timeout=self.timeout_seconds) as owned_client:
                    response = owned_client.post(
                        self.config.chat_completions_url,
                        json=payload,
                        headers=headers,
                    )
            else:
                response = self.client.post(
                    self.config.chat_completions_url,
                    json=payload,
                    headers=headers,
                )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise LMStudioChatError(
                f"LM Studio chat returned HTTP {exc.response.status_code}."
            ) from exc
        except httpx.RequestError as exc:
            raise LMStudioChatError(f"LM Studio chat is unreachable: {exc}") from exc

        try:
            return parse_chat_completion_response(response.json())
        except ValueError as exc:
            raise LMStudioChatError(f"LM Studio chat response was not usable: {exc}") from exc


def check_lmstudio(
    settings: Settings | None = None,
    *,
    timeout_seconds: float = 5.0,
    client: httpx.Client | None = None,
) -> LMStudioHealth:
    """Try to list local LM Studio models without raising normal connection errors."""

    config = LMStudioConfig.from_settings(settings or get_settings())
    headers = {"Authorization": f"Bearer {config.api_key}"} if config.api_key else None

    try:
        if client is None:
            with httpx.Client(timeout=timeout_seconds) as owned_client:
                response = owned_client.get(config.models_url, headers=headers)
        else:
            response = client.get(config.models_url, headers=headers)

        if response.status_code >= 400:
            return LMStudioHealth(
                config=config,
                ok=False,
                status_code=response.status_code,
                error_message=f"LM Studio returned HTTP {response.status_code}.",
            )

        models = _extract_model_ids(response.json())
        return LMStudioHealth(
            config=config,
            ok=True,
            status_code=response.status_code,
            models=models,
        )
    except httpx.RequestError as exc:
        return LMStudioHealth(
            config=config,
            ok=False,
            error_message=f"LM Studio is unreachable: {exc}",
        )
    except ValueError as exc:
        return LMStudioHealth(
            config=config,
            ok=False,
            error_message=f"LM Studio responded, but the response was not valid JSON: {exc}",
        )


def format_lmstudio_health(health: LMStudioHealth) -> str:
    """Return a user-facing LM Studio readiness report."""

    lines = [
        "LM Studio readiness check",
        f"base_url: {health.config.base_url}",
        f"model: {health.config.model}",
    ]
    if health.ok:
        lines.append(f"status: reachable (HTTP {health.status_code})")
        if health.models:
            lines.append("models:")
            lines.extend(f"- {model}" for model in health.models)
        else:
            lines.append("models: none returned by /models")
    else:
        lines.append("status: unreachable or not ready")
        lines.append(f"message: {health.error_message or 'unknown error'}")
        lines.append("Next step: start LM Studio local server, then rerun `make llm-check`.")
    return "\n".join(lines)


def build_chat_completion_payload(
    *,
    model: str,
    messages: tuple[ChatMessage, ...],
    temperature: float,
    max_tokens: int,
) -> dict[str, Any]:
    """Build an OpenAI-compatible chat completions payload."""

    return {
        "model": model,
        "messages": [{"role": message.role, "content": message.content} for message in messages],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }


def parse_chat_completion_response(payload: Any) -> str:
    """Extract assistant content from an OpenAI-compatible chat response."""

    if not isinstance(payload, dict):
        raise ValueError("response payload must be an object")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("response payload must contain at least one choice")
    first_choice = choices[0]
    if not isinstance(first_choice, dict):
        raise ValueError("chat choice must be an object")
    message = first_choice.get("message")
    if not isinstance(message, dict):
        raise ValueError("chat choice must contain a message object")
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("chat message content is empty")
    return content.strip()


def _extract_model_ids(payload: Any) -> tuple[str, ...]:
    if not isinstance(payload, dict):
        return ()
    data = payload.get("data")
    if not isinstance(data, list):
        return ()
    model_ids: list[str] = []
    for item in data:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            model_ids.append(item["id"])
    return tuple(model_ids)
