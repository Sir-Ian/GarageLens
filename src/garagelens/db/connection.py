"""Database connection utilities."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from garagelens.config import Settings, get_settings


def make_engine(settings: Settings | None = None) -> Engine:
    """Create a SQLAlchemy engine for the configured Postgres database."""

    selected_settings = settings or get_settings()
    return create_engine(selected_settings.database_url, pool_pre_ping=True)


def make_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    """Create a SQLAlchemy session factory."""

    selected_engine = engine or make_engine()
    return sessionmaker(bind=selected_engine, autoflush=False, expire_on_commit=False)


@contextmanager
def session_scope(session_factory: sessionmaker[Session] | None = None) -> Iterator[Session]:
    """Provide a transactional session boundary for command and pipeline code."""

    selected_factory = session_factory or make_session_factory()
    session = selected_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
