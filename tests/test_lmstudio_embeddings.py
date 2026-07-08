from __future__ import annotations

import httpx

from garagelens.config import Settings
from garagelens.embeddings.lmstudio import (
    LMStudioEmbeddingProvider,
    build_embedding_request_payload,
    infer_embedding_dimension,
    parse_embedding_response,
)
from garagelens.embeddings.schemas import EmbeddingConfig
from garagelens.embeddings.service import run_embedding_check


def test_lmstudio_embedding_provider_sends_openai_compatible_payload():
    settings = Settings(_env_file=None, embedding_model="test-embed", embedding_dim=3)
    config = EmbeddingConfig.from_settings(settings)

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://localhost:1234/v1/embeddings"
        assert request.headers["authorization"] == "Bearer lm-studio"
        assert request.read() == (b'{"model":"test-embed","input":["first text","second text"]}')
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": 1, "embedding": [4, 5, 6]},
                    {"index": 0, "embedding": [1, 2, 3]},
                ]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        provider = LMStudioEmbeddingProvider(config=config, client=client)
        vectors = provider.embed_texts(["first text", "second text"])

    assert vectors == [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]
    assert infer_embedding_dimension(vectors) == 3


def test_embedding_payload_and_response_parsing_are_explicit():
    payload = build_embedding_request_payload(model="text-embedding", texts=["sample text"])
    vectors = parse_embedding_response({"data": [{"embedding": ["1.5", 2, 3]}]})

    assert payload == {"model": "text-embedding", "input": ["sample text"]}
    assert vectors == [[1.5, 2.0, 3.0]]


def test_embedding_check_reports_dimension_mismatch_with_mocked_client():
    settings = Settings(_env_file=None, embedding_model="test-embed", embedding_dim=4)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"embedding": [1, 2, 3]}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = run_embedding_check(settings, client=client)

    assert result.ok is False
    assert result.returned_dimension == 3
    assert "dimension mismatch" in (result.error_message or "")


def test_embedding_check_fails_gracefully_when_lmstudio_is_unreachable():
    settings = Settings(_env_file=None, embedding_model="test-embed", embedding_dim=3)

    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("not listening")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = run_embedding_check(settings, client=client)

    assert result.ok is False
    assert "unreachable" in (result.error_message or "")


def test_embedding_config_uses_lmstudio_defaults():
    settings = Settings(_env_file=None)
    config = EmbeddingConfig.from_settings(settings)

    assert config.provider == "lmstudio"
    assert config.model == "text-embedding-nomic-embed-text-v1.5"
    assert config.dimension == 768
    assert config.base_url == "http://localhost:1234/v1"
