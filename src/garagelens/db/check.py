"""Database readiness checks for local Postgres and pgvector."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url

from garagelens.config import Settings, get_settings

VECTOR_AVAILABLE_SQL = """
SELECT EXISTS (
    SELECT 1 FROM pg_available_extensions WHERE name = 'vector'
)
"""
VECTOR_ENABLED_SQL = """
SELECT EXISTS (
    SELECT 1 FROM pg_extension WHERE extname = 'vector'
)
"""


@dataclass(frozen=True)
class DockerCheck:
    """Docker CLI discovery result."""

    available: bool
    path: str | None


@dataclass(frozen=True)
class PostgresCheck:
    """Postgres and pgvector readiness result."""

    reachable: bool
    server_version: str | None = None
    vector_available: bool | None = None
    vector_enabled: bool | None = None
    error_message: str | None = None


@dataclass(frozen=True)
class DatabaseCheck:
    """Combined local database readiness report."""

    redacted_database_url: str
    docker: DockerCheck
    postgres: PostgresCheck

    @property
    def ok(self) -> bool:
        """Whether the configured DB is reachable and pgvector is enabled."""

        return self.postgres.reachable and self.postgres.vector_enabled is True


EngineFactory = Callable[[str, float], Engine]


def redact_database_url(database_url: str) -> str:
    """Return a DATABASE_URL display string with the password redacted."""

    try:
        return make_url(database_url).render_as_string(hide_password=True)
    except Exception:  # noqa: BLE001 - redaction must be best-effort for diagnostics.
        return _fallback_redact_database_url(database_url)


def check_docker_cli() -> DockerCheck:
    """Check whether the Docker CLI is available on PATH."""

    path = shutil.which("docker")
    return DockerCheck(available=path is not None, path=path)


def check_postgres(
    settings: Settings | None = None,
    *,
    connect_timeout_seconds: float = 3.0,
    engine_factory: EngineFactory | None = None,
) -> PostgresCheck:
    """Check configured Postgres reachability and pgvector extension state."""

    selected_settings = settings or get_settings()
    engine: Engine | None = None
    try:
        engine = (
            engine_factory(selected_settings.database_url, connect_timeout_seconds)
            if engine_factory
            else _make_check_engine(selected_settings.database_url, connect_timeout_seconds)
        )
        with engine.connect() as connection:
            server_version = connection.execute(text("SHOW server_version")).scalar_one_or_none()
            vector_available = bool(connection.execute(text(VECTOR_AVAILABLE_SQL)).scalar())
            vector_enabled = bool(connection.execute(text(VECTOR_ENABLED_SQL)).scalar())
        return PostgresCheck(
            reachable=True,
            server_version=str(server_version) if server_version else None,
            vector_available=vector_available,
            vector_enabled=vector_enabled,
        )
    except Exception as exc:  # noqa: BLE001 - this is a user-facing readiness check.
        return PostgresCheck(reachable=False, error_message=str(exc))
    finally:
        if engine is not None:
            engine.dispose()


def run_database_check(
    settings: Settings | None = None,
    *,
    connect_timeout_seconds: float = 3.0,
    engine_factory: EngineFactory | None = None,
) -> DatabaseCheck:
    """Run all local database readiness checks."""

    selected_settings = settings or get_settings()
    return DatabaseCheck(
        redacted_database_url=redact_database_url(selected_settings.database_url),
        docker=check_docker_cli(),
        postgres=check_postgres(
            selected_settings,
            connect_timeout_seconds=connect_timeout_seconds,
            engine_factory=engine_factory,
        ),
    )


def format_database_check(result: DatabaseCheck) -> str:
    """Format DB readiness results with next steps instead of a stack trace."""

    lines = [
        "GarageLens database readiness check",
        f"DATABASE_URL: {result.redacted_database_url}",
        f"Docker CLI: {'found at ' + result.docker.path if result.docker.path else 'not found'}",
    ]
    if not result.docker.available:
        lines.append(
            "Docker was not found. Either install Docker Desktop and rerun `make db-up`, "
            "or run Postgres locally via Homebrew and set DATABASE_URL."
        )

    postgres = result.postgres
    if not postgres.reachable:
        lines.extend(
            [
                "Postgres: unreachable",
                f"Error: {postgres.error_message or 'unknown connection error'}",
                "Next steps:",
                "- With Docker Desktop installed: run `make db-up`, then `make db-check`.",
                "- Without Docker: install PostgreSQL and pgvector locally, then set DATABASE_URL.",
            ]
        )
        return "\n".join(lines)

    lines.append(f"Postgres: reachable ({postgres.server_version or 'version unknown'})")
    if postgres.vector_available:
        lines.append("pgvector extension: available")
    else:
        lines.append("pgvector extension: not available in this Postgres installation")
    if postgres.vector_enabled:
        lines.append("pgvector extension: enabled in the configured database")
    else:
        lines.extend(
            [
                "pgvector extension: not enabled in the configured database",
                "Next step: run migrations or execute `CREATE EXTENSION IF NOT EXISTS vector;`.",
            ]
        )
    return "\n".join(lines)


def _make_check_engine(database_url: str, connect_timeout_seconds: float) -> Engine:
    return create_engine(
        database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": int(connect_timeout_seconds)},
    )


def _fallback_redact_database_url(database_url: str) -> str:
    if "@" not in database_url or ":" not in database_url.split("@", maxsplit=1)[0]:
        return database_url
    prefix, suffix = database_url.rsplit("@", maxsplit=1)
    scheme_and_user, _password = prefix.rsplit(":", maxsplit=1)
    return f"{scheme_and_user}:***@{suffix}"
