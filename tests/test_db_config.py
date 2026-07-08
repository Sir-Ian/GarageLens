from __future__ import annotations

from garagelens.config import Settings
from garagelens.db.check import (
    check_postgres,
    format_database_check,
    redact_database_url,
    run_database_check,
)


class _ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def scalar(self):
        return self.value


class _HealthyConnection:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute(self, statement):
        sql = str(statement)
        if "SHOW server_version" in sql:
            return _ScalarResult("16.3")
        return _ScalarResult(True)


class _HealthyEngine:
    def connect(self):
        return _HealthyConnection()

    def dispose(self):
        return None


class _FailingEngine:
    def connect(self):
        raise OSError("connection refused")

    def dispose(self):
        return None


def test_database_url_redaction_hides_password():
    redacted = redact_database_url(
        "postgresql+psycopg://garagelens:super-secret@localhost:5432/garagelens"
    )

    assert "super-secret" not in redacted
    assert "garagelens" in redacted
    assert "***" in redacted


def test_check_postgres_uses_injected_engine_without_running_database():
    settings = Settings(_env_file=None)

    result = check_postgres(settings, engine_factory=lambda _url, _timeout: _HealthyEngine())

    assert result.reachable is True
    assert result.server_version == "16.3"
    assert result.vector_available is True
    assert result.vector_enabled is True


def test_db_check_formats_missing_docker_and_unreachable_postgres(monkeypatch):
    settings = Settings(_env_file=None)
    monkeypatch.setattr("garagelens.db.check.shutil.which", lambda _name: None)

    result = run_database_check(settings, engine_factory=lambda _url, _timeout: _FailingEngine())
    report = format_database_check(result)

    assert result.ok is False
    assert "Docker was not found" in report
    assert "Postgres: unreachable" in report
    assert "connection refused" in report
