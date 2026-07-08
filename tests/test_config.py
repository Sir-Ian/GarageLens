from pathlib import Path

import pytest

from garagelens.config import Settings


def test_settings_defaults_are_local_first(monkeypatch):
    monkeypatch.delenv("POSTGRES_HOST", raising=False)
    monkeypatch.delenv("POSTGRES_PORT", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DATA_DIR", raising=False)

    settings = Settings(_env_file=None)

    assert settings.postgres_host == "localhost"
    assert settings.postgres_port == 5432
    assert settings.database_url.startswith("postgresql+psycopg://")
    assert settings.data_dir == Path("data")


def test_settings_reads_data_dir_from_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))

    settings = Settings(_env_file=None)

    assert settings.data_dir == tmp_path
    assert settings.nhtsa_raw_dir == tmp_path / "raw" / "nhtsa"


def test_settings_include_local_model_defaults(monkeypatch):
    monkeypatch.delenv("LMSTUDIO_BASE_URL", raising=False)
    monkeypatch.delenv("LMSTUDIO_MODEL", raising=False)
    monkeypatch.delenv("LMSTUDIO_API_KEY", raising=False)
    monkeypatch.delenv("EMBEDDING_PROVIDER", raising=False)
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)
    monkeypatch.delenv("EMBEDDING_DIM", raising=False)

    settings = Settings(_env_file=None)

    assert settings.lmstudio_base_url == "http://localhost:1234/v1"
    assert settings.lmstudio_model == "google/gemma-4-31b-qat"
    assert settings.lmstudio_api_key == "lm-studio"
    assert settings.embedding_provider == "lmstudio"
    assert settings.embedding_model == "text-embedding-nomic-embed-text-v1.5"
    assert settings.embedding_dim == 768
    assert settings.sentence_transformers_model == "BAAI/bge-base-en-v1.5"


def test_known_embedding_model_dimension_must_match():
    settings = Settings(
        _env_file=None,
        embedding_model="BAAI/bge-small-en-v1.5",
        embedding_dim=384,
    )

    assert settings.embedding_dim == 384

    with pytest.raises(ValueError, match="embedding dimension 768"):
        Settings(
            _env_file=None,
            embedding_model="BAAI/bge-base-en-v1.5",
            embedding_dim=384,
        )
