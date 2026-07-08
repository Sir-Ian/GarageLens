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
