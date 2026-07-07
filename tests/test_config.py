from pathlib import Path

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
