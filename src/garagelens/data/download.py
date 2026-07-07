"""Download and inspection utilities for public NHTSA data."""

from __future__ import annotations

import hashlib
import json
import zipfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

import httpx

from garagelens.data.sources import NHTSA_DOWNLOADS, NHTSAFileSource, NHTSASourceCategory

DEFAULT_MANIFEST_PATH = Path("data/artifacts/download_manifest.jsonl")
DEFAULT_TIMEOUT_SECONDS = 60.0
DOWNLOAD_CHUNK_SIZE = 1024 * 1024
DICTIONARY_PREVIEW_LINES = 40


class DownloadStatus(StrEnum):
    """Download result states persisted in the manifest."""

    DOWNLOADED = "downloaded"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass(frozen=True)
class DownloadManifestRecord:
    """One JSONL manifest record for a source download attempt."""

    source_name: str
    url: str
    local_path: str
    file_size: int | None
    sha256: str | None
    downloaded_at: str
    status: str
    error_message: str | None = None

    def to_json(self) -> str:
        """Serialize the manifest record as one JSONL line."""

        return json.dumps(asdict(self), sort_keys=True)


@dataclass(frozen=True)
class DownloadResult:
    """A source paired with its persisted manifest record."""

    source: NHTSAFileSource
    record: DownloadManifestRecord


@dataclass(frozen=True)
class DownloadSummary:
    """Aggregate download results for display and exit-code decisions."""

    results: tuple[DownloadResult, ...]

    @property
    def downloaded(self) -> tuple[DownloadResult, ...]:
        """Files downloaded during this run."""

        return tuple(
            result for result in self.results if result.record.status == DownloadStatus.DOWNLOADED
        )

    @property
    def skipped(self) -> tuple[DownloadResult, ...]:
        """Files skipped because an existing non-empty file was present."""

        return tuple(
            result for result in self.results if result.record.status == DownloadStatus.SKIPPED
        )

    @property
    def failed(self) -> tuple[DownloadResult, ...]:
        """Files that failed to download."""

        return tuple(
            result for result in self.results if result.record.status == DownloadStatus.FAILED
        )

    @property
    def required_failures(self) -> tuple[DownloadResult, ...]:
        """Failed files marked as required in the source registry."""

        return tuple(result for result in self.failed if result.source.required)

    @property
    def total_bytes(self) -> int:
        """Total bytes for downloaded or skipped local files."""

        return sum(result.record.file_size or 0 for result in self.downloaded + self.skipped)

    @property
    def ok(self) -> bool:
        """Whether all required sources are present."""

        return not self.required_failures


@dataclass(frozen=True)
class RawFileInspection:
    """Inspection details for one registered raw source file."""

    source: NHTSAFileSource
    path: Path
    exists: bool
    file_size: int | None
    zip_members: tuple[str, ...] = ()
    dictionary_preview: tuple[str, ...] = ()
    error_message: str | None = None


def planned_downloads(
    category: NHTSASourceCategory | None = None,
) -> tuple[NHTSAFileSource, ...]:
    """Return the source files currently planned for download."""

    if category is None:
        return NHTSA_DOWNLOADS

    return tuple(source for source in NHTSA_DOWNLOADS if source.category == category)


def resolve_source_path(source: NHTSAFileSource, project_root: Path = Path(".")) -> Path:
    """Resolve a source destination relative to the project root."""

    destination = source.relative_path
    if destination.is_absolute():
        return destination
    return project_root / destination


def sha256_file(path: Path, chunk_size: int = DOWNLOAD_CHUNK_SIZE) -> str:
    """Return the SHA256 checksum for a local file without loading it into memory."""

    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_manifest_record(
    *,
    source: NHTSAFileSource,
    local_path: Path,
    status: DownloadStatus,
    error_message: str | None = None,
    downloaded_at: datetime | None = None,
) -> DownloadManifestRecord:
    """Create a manifest record for a source attempt."""

    timestamp = downloaded_at or datetime.now(UTC)
    file_size = local_path.stat().st_size if local_path.exists() else None
    checksum = sha256_file(local_path) if local_path.exists() and local_path.is_file() else None
    return DownloadManifestRecord(
        source_name=source.name,
        url=source.url,
        local_path=str(local_path),
        file_size=file_size,
        sha256=checksum,
        downloaded_at=timestamp.isoformat(),
        status=status.value,
        error_message=error_message,
    )


def append_manifest_record(manifest_path: Path, record: DownloadManifestRecord) -> None:
    """Append a manifest record to the JSONL manifest."""

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("a", encoding="utf-8") as manifest:
        manifest.write(record.to_json())
        manifest.write("\n")


def download_source(
    source: NHTSAFileSource,
    *,
    project_root: Path = Path("."),
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    force: bool = False,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    client: httpx.Client | None = None,
) -> DownloadResult:
    """Download one source file, stream it through a .part file, and record metadata."""

    local_path = resolve_source_path(source, project_root)
    local_manifest_path = (
        manifest_path if manifest_path.is_absolute() else project_root / manifest_path
    )
    local_path.parent.mkdir(parents=True, exist_ok=True)

    if local_path.exists() and local_path.stat().st_size > 0 and not force:
        record = create_manifest_record(
            source=source,
            local_path=local_path,
            status=DownloadStatus.SKIPPED,
        )
        append_manifest_record(local_manifest_path, record)
        return DownloadResult(source=source, record=record)

    part_path = local_path.with_name(f"{local_path.name}.part")

    try:
        if client is None:
            with httpx.Client(follow_redirects=True, timeout=timeout) as owned_client:
                _stream_to_part_file(owned_client, source.url, part_path)
        else:
            _stream_to_part_file(client, source.url, part_path)

        if part_path.stat().st_size == 0:
            raise ValueError("downloaded file is empty")

        part_path.replace(local_path)
        record = create_manifest_record(
            source=source,
            local_path=local_path,
            status=DownloadStatus.DOWNLOADED,
        )
    except Exception as exc:  # noqa: BLE001 - failures are data in the manifest.
        if part_path.exists():
            part_path.unlink()
        record = create_manifest_record(
            source=source,
            local_path=local_path,
            status=DownloadStatus.FAILED,
            error_message=str(exc),
        )

    append_manifest_record(local_manifest_path, record)
    return DownloadResult(source=source, record=record)


def _stream_to_part_file(client: httpx.Client, url: str, part_path: Path) -> None:
    """Stream a URL response into a temporary part file."""

    with client.stream("GET", url) as response:
        response.raise_for_status()
        with part_path.open("wb") as output:
            for chunk in response.iter_bytes(chunk_size=DOWNLOAD_CHUNK_SIZE):
                if chunk:
                    output.write(chunk)


def download_public_nhtsa_data(
    *,
    project_root: Path = Path("."),
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    force: bool = False,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    sources: tuple[NHTSAFileSource, ...] = NHTSA_DOWNLOADS,
    client: httpx.Client | None = None,
) -> DownloadSummary:
    """Download all configured public NHTSA sources and return a summary."""

    results = tuple(
        download_source(
            source,
            project_root=project_root,
            manifest_path=manifest_path,
            force=force,
            timeout=timeout,
            client=client,
        )
        for source in sources
    )
    return DownloadSummary(results=results)


def format_download_summary(summary: DownloadSummary) -> str:
    """Return a human-readable download summary."""

    lines = [
        "NHTSA download summary",
        f"downloaded: {len(summary.downloaded)}",
        f"skipped: {len(summary.skipped)}",
        f"failed: {len(summary.failed)}",
        f"total bytes: {summary.total_bytes}",
        "",
        "Files:",
    ]
    for result in summary.results:
        marker = result.record.status
        lines.append(f"- {marker}: {result.record.local_path}")

    if summary.failed:
        lines.extend(["", "Failures:"])
        for result in summary.failed:
            required = "required" if result.source.required else "optional"
            error = result.record.error_message or "unknown error"
            lines.append(f"- {result.source.name} ({required}): {error}")

    return "\n".join(lines)


def inspect_source(
    source: NHTSAFileSource,
    *,
    project_root: Path = Path("."),
    dictionary_lines: int = DICTIONARY_PREVIEW_LINES,
) -> RawFileInspection:
    """Inspect one configured raw source without extracting ZIP contents."""

    path = resolve_source_path(source, project_root)
    if not path.exists():
        return RawFileInspection(source=source, path=path, exists=False, file_size=None)

    file_size = path.stat().st_size
    try:
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as archive:
                return RawFileInspection(
                    source=source,
                    path=path,
                    exists=True,
                    file_size=file_size,
                    zip_members=tuple(archive.namelist()),
                )

        if path.suffix.lower() == ".txt":
            preview = _read_preview_lines(path, dictionary_lines)
            return RawFileInspection(
                source=source,
                path=path,
                exists=True,
                file_size=file_size,
                dictionary_preview=tuple(preview),
            )
    except (OSError, UnicodeDecodeError, zipfile.BadZipFile) as exc:
        return RawFileInspection(
            source=source,
            path=path,
            exists=True,
            file_size=file_size,
            error_message=str(exc),
        )

    return RawFileInspection(source=source, path=path, exists=True, file_size=file_size)


def _read_preview_lines(path: Path, line_count: int) -> list[str]:
    """Read up to line_count text lines from a data dictionary."""

    lines: list[str] = []
    with path.open("r", encoding="utf-8", errors="replace") as file:
        for _ in range(line_count):
            line = file.readline()
            if not line:
                break
            lines.append(line.rstrip("\n"))
    return lines


def inspect_nhtsa_raw_files(
    *,
    project_root: Path = Path("."),
    sources: tuple[NHTSAFileSource, ...] = NHTSA_DOWNLOADS,
) -> tuple[RawFileInspection, ...]:
    """Inspect all registered NHTSA raw files."""

    return tuple(inspect_source(source, project_root=project_root) for source in sources)


def format_inspection_report(inspections: tuple[RawFileInspection, ...]) -> str:
    """Return a grouped raw-file inspection report."""

    lines: list[str] = ["NHTSA raw file inspection"]
    by_category: dict[NHTSASourceCategory, list[RawFileInspection]] = {}
    for inspection in inspections:
        by_category.setdefault(inspection.source.category, []).append(inspection)

    for category in NHTSASourceCategory:
        category_inspections = by_category.get(category, [])
        if not category_inspections:
            continue
        lines.extend(["", f"{category.value}:"])
        for inspection in category_inspections:
            status = "exists" if inspection.exists else "missing"
            size = _format_size(inspection.file_size)
            lines.append(f"- {inspection.source.filename}: {status}, {size}")
            lines.append(f"  path: {inspection.path}")

            if inspection.zip_members:
                lines.append("  zip contents:")
                lines.extend(f"  - {member}" for member in inspection.zip_members)

            if inspection.dictionary_preview:
                lines.append("  first 40 lines:")
                lines.extend(f"  {line}" for line in inspection.dictionary_preview)

            if inspection.error_message:
                lines.append(f"  inspection error: {inspection.error_message}")

    missing_required = [
        inspection
        for inspection in inspections
        if inspection.source.required and not inspection.exists
    ]
    if missing_required:
        lines.extend(["", "Missing required files:"])
        lines.extend(
            f"- {inspection.source.category.value}: {inspection.source.filename}"
            for inspection in missing_required
        )

    return "\n".join(lines)


def _format_size(file_size: int | None) -> str:
    """Format a byte count for display."""

    if file_size is None:
        return "size unknown"
    return f"{file_size} bytes"


def manifest_record_from_json(line: str) -> dict[str, Any]:
    """Parse a manifest JSONL line for callers that need lightweight inspection."""

    return json.loads(line)
