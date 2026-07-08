from __future__ import annotations

import httpx

from garagelens.config import Settings
from garagelens.embeddings.local import format_embedding_info, inspect_embedding_configuration
from garagelens.embeddings.schemas import EmbeddingConfig
from garagelens.llm.lmstudio import (
    ChatMessage,
    LMStudioChatClient,
    build_chat_completion_payload,
    check_lmstudio,
    format_lmstudio_health,
    parse_chat_completion_response,
)
from garagelens.llm.schemas import LMStudioConfig


def test_lmstudio_config_builds_models_url_without_trailing_slash():
    settings = Settings(_env_file=None, lmstudio_base_url="http://localhost:1234/v1/")

    config = LMStudioConfig.from_settings(settings)

    assert config.base_url == "http://localhost:1234/v1"
    assert config.models_url == "http://localhost:1234/v1/models"
    assert config.chat_completions_url == "http://localhost:1234/v1/chat/completions"


def test_lmstudio_check_lists_models_with_mocked_client():
    settings = Settings(_env_file=None)

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://localhost:1234/v1/models"
        return httpx.Response(200, json={"data": [{"id": "google/gemma-4-31b-qat"}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        health = check_lmstudio(settings, client=client)

    assert health.ok is True
    assert health.models == ("google/gemma-4-31b-qat",)
    assert "reachable" in format_lmstudio_health(health)


def test_lmstudio_check_handles_connection_failure_with_mocked_client():
    settings = Settings(_env_file=None)

    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("not listening")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        health = check_lmstudio(settings, client=client)

    assert health.ok is False
    assert "unreachable" in format_lmstudio_health(health)
    assert "not listening" in (health.error_message or "")


def test_lmstudio_chat_client_sends_openai_compatible_payload():
    settings = Settings(_env_file=None, lmstudio_model="test-gemma")
    config = LMStudioConfig.from_settings(settings)

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://localhost:1234/v1/chat/completions"
        payload = request.read()
        assert b'"model":"test-gemma"' in payload
        assert b'"role":"system"' in payload
        assert b'"role":"user"' in payload
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Grounded answer [complaint:1]."}}]},
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        answer = LMStudioChatClient(config=config, client=client).complete(
            (
                ChatMessage(role="system", content="Use evidence only."),
                ChatMessage(role="user", content="Question and evidence."),
            )
        )

    assert answer == "Grounded answer [complaint:1]."


def test_chat_payload_and_response_parsing_are_explicit():
    payload = build_chat_completion_payload(
        model="gemma",
        messages=(ChatMessage(role="user", content="hi"),),
        temperature=0.1,
        max_tokens=100,
    )
    content = parse_chat_completion_response(
        {"choices": [{"message": {"content": "hello [complaint:1]"}}]}
    )

    assert payload["model"] == "gemma"
    assert payload["messages"] == [{"role": "user", "content": "hi"}]
    assert payload["temperature"] == 0.1
    assert payload["max_tokens"] == 100
    assert content == "hello [complaint:1]"


def test_embedding_info_does_not_load_model_by_default():
    settings = Settings(_env_file=None)

    info = inspect_embedding_configuration(settings)
    report = format_embedding_info(info)

    assert info.ok is True
    assert info.loaded is False
    assert "text-embedding-nomic-embed-text-v1.5" in report
    assert "model_loaded: no" in report


def test_embedding_config_knows_lmstudio_and_bge_dimensions():
    config = EmbeddingConfig(
        provider="lmstudio",
        model="text-embedding-nomic-embed-text-v1.5",
        dimension=768,
    )
    bge_config = EmbeddingConfig(
        provider="sentence_transformers",
        model="BAAI/bge-base-en-v1.5",
        dimension=768,
    )

    assert config.expected_dimension == 768
    assert config.dimension_matches_known_model is True
    assert bge_config.expected_dimension == 768
    assert bge_config.dimension_matches_known_model is True
