"""Initial SQLAlchemy models.

Full schema coverage will be added through Alembic migrations as ingestion stages become
real. The first model captures raw file provenance because it is the root of the pipeline.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for SQLAlchemy models."""


class RawDownload(Base):
    """Metadata for an immutable downloaded source file."""

    __tablename__ = "raw_downloads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    local_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    checksum_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    downloaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    source_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
