"""Streaming raw NHTSA data profiling helpers."""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from garagelens.data.download import resolve_source_path
from garagelens.data.sources import NHTSA_DOWNLOADS, NHTSAFileSource

DEFAULT_PROFILE_PATH = Path("data/artifacts/raw_profile.json")
PROFILE_SAMPLE_LIMIT = 5
PROFILE_GROUPS = ("complaints", "recalls", "tsbs_csv", "tsbs_tsv", "data_dictionaries")


@dataclass
class RawFileProfile:
    """Profile data for one raw file or one file contained inside a ZIP archive."""

    source_name: str
    group: str
    path: str
    exists: bool
    file_size: int | None
    contained_filename: str | None = None
    delimiter: str | None = None
    delimiter_char: str | None = None
    physical_row_count: int = 0
    row_count: int = 0
    header: list[str] | None = None
    sample_rows: list[list[str]] = field(default_factory=list)
    min_column_count: int | None = None
    max_column_count: int | None = None
    column_count_histogram: dict[str, int] = field(default_factory=dict)
    min_row_chars: int | None = None
    max_row_chars: int | None = None
    dictionary_field_count: int | None = None
    schema_notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize this profile to JSON-ready primitives."""

        return asdict(self)


@dataclass(frozen=True)
class RawProfileArtifact:
    """Grouped profile artifact for downloaded NHTSA raw files."""

    generated_at: str
    files: tuple[RawFileProfile, ...]

    @property
    def groups(self) -> dict[str, tuple[RawFileProfile, ...]]:
        """Return file profiles grouped by the stable profile group names."""

        grouped: dict[str, list[RawFileProfile]] = {group: [] for group in PROFILE_GROUPS}
        for profile in self.files:
            grouped.setdefault(profile.group, []).append(profile)
        return {group: tuple(profiles) for group, profiles in grouped.items()}

    def to_dict(self) -> dict[str, Any]:
        """Serialize the grouped artifact to JSON-ready primitives."""

        groups: dict[str, dict[str, Any]] = {}
        for group, profiles in self.groups.items():
            warning_count = sum(len(profile.warnings) for profile in profiles)
            groups[group] = {
                "file_count": len(profiles),
                "total_rows": sum(profile.row_count for profile in profiles),
                "warnings_count": warning_count,
                "files": [profile.to_dict() for profile in profiles],
            }

        return {
            "generated_at": self.generated_at,
            "groups": groups,
        }


def profile_raw_nhtsa_data(
    *,
    project_root: Path = Path("."),
    artifact_path: Path = DEFAULT_PROFILE_PATH,
    sources: tuple[NHTSAFileSource, ...] = NHTSA_DOWNLOADS,
    generated_at: datetime | None = None,
) -> RawProfileArtifact:
    """Profile configured raw NHTSA files and write a JSON artifact."""

    profiles: list[RawFileProfile] = []
    for source in sources:
        profiles.extend(profile_source(source, project_root=project_root))

    _add_dictionary_match_notes(profiles)
    artifact = RawProfileArtifact(
        generated_at=(generated_at or datetime.now(UTC)).isoformat(),
        files=tuple(profiles),
    )
    output_path = artifact_path if artifact_path.is_absolute() else project_root / artifact_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(artifact.to_dict(), indent=2, sort_keys=True), encoding="utf-8"
    )
    return artifact


def profile_source(
    source: NHTSAFileSource,
    *,
    project_root: Path = Path("."),
) -> tuple[RawFileProfile, ...]:
    """Profile one configured source, preserving errors as profile data."""

    group = profile_group_for_source(source)
    path = resolve_source_path(source, project_root)
    if not path.exists():
        return (
            RawFileProfile(
                source_name=source.name,
                group=group,
                path=str(path),
                exists=False,
                file_size=None,
                warnings=["File is missing."],
            ),
        )

    file_size = path.stat().st_size
    if path.suffix.lower() != ".zip":
        return (_profile_dictionary_file(source, path, group, file_size),)

    try:
        with zipfile.ZipFile(path) as archive:
            members = [
                info.filename
                for info in archive.infolist()
                if not info.is_dir() and not Path(info.filename).name.startswith(".")
            ]
            if not members:
                return (
                    RawFileProfile(
                        source_name=source.name,
                        group=group,
                        path=str(path),
                        exists=True,
                        file_size=file_size,
                        warnings=["ZIP archive does not contain profileable files."],
                    ),
                )

            return tuple(
                _profile_zip_member(source, path, archive, member, group, file_size)
                for member in members
            )
    except (OSError, zipfile.BadZipFile) as exc:
        return (
            RawFileProfile(
                source_name=source.name,
                group=group,
                path=str(path),
                exists=True,
                file_size=file_size,
                error_message=str(exc),
                warnings=["Could not open ZIP archive."],
            ),
        )


def profile_group_for_source(source: NHTSAFileSource) -> str:
    """Map a configured NHTSA source into the profile groups used in artifacts."""

    filename = source.filename.lower()
    if filename.endswith(".txt") and not filename.endswith(".zip"):
        return "data_dictionaries"
    if filename.startswith("complaints_"):
        return "complaints"
    if filename.startswith("flat_rcl"):
        return "recalls"
    if filename.startswith("mfr_comms"):
        return "tsbs_csv"
    if filename.startswith("tsbs_"):
        return "tsbs_tsv"
    return source.category.value


def format_profile_summary(
    artifact: RawProfileArtifact, artifact_path: Path = DEFAULT_PROFILE_PATH
) -> str:
    """Return a human-readable summary for the raw profile artifact."""

    lines = [
        "NHTSA raw data profile",
        f"artifact: {artifact_path}",
        f"generated_at: {artifact.generated_at}",
    ]
    for group, profiles in artifact.groups.items():
        if not profiles:
            continue
        total_rows = sum(profile.row_count for profile in profiles)
        warning_count = sum(len(profile.warnings) for profile in profiles)
        lines.extend(["", f"{group}: {len(profiles)} file(s), {total_rows} data row(s)"])
        for profile in profiles:
            name = profile.contained_filename or Path(profile.path).name
            delimiter = profile.delimiter or "n/a"
            columns = _format_column_range(profile)
            warning_suffix = f", warnings={len(profile.warnings)}" if profile.warnings else ""
            lines.append(
                f"- {name}: rows={profile.row_count}, delimiter={delimiter}, {columns}"
                f"{warning_suffix}"
            )
        if warning_count:
            lines.append(f"  group warnings: {warning_count}")
    return "\n".join(lines)


def _profile_zip_member(
    source: NHTSAFileSource,
    path: Path,
    archive: zipfile.ZipFile,
    member: str,
    group: str,
    file_size: int,
) -> RawFileProfile:
    delimiter_name, delimiter_char = _detect_delimiter_for_file(member, group)
    profile = RawFileProfile(
        source_name=source.name,
        group=group,
        path=str(path),
        exists=True,
        file_size=file_size,
        contained_filename=member,
        delimiter=delimiter_name,
        delimiter_char=delimiter_char,
    )
    if delimiter_char is None:
        profile.warnings.append("Could not determine delimiter.")
        return profile

    try:
        with archive.open(member) as binary:
            text_file = io.TextIOWrapper(binary, encoding="utf-8-sig", errors="replace", newline="")
            _profile_delimited_rows(text_file, delimiter_char, profile)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        profile.error_message = str(exc)
        profile.warnings.append("Could not finish profiling delimited member.")
    return profile


def _profile_dictionary_file(
    source: NHTSAFileSource,
    path: Path,
    group: str,
    file_size: int,
) -> RawFileProfile:
    profile = RawFileProfile(
        source_name=source.name,
        group=group,
        path=str(path),
        exists=True,
        file_size=file_size,
    )
    field_numbers: list[int] = []
    try:
        with path.open("r", encoding="utf-8", errors="replace") as file:
            for line in file:
                row = line.rstrip("\n")
                profile.physical_row_count += 1
                profile.row_count += 1
                row_chars = len(row)
                profile.min_row_chars = _min_value(profile.min_row_chars, row_chars)
                profile.max_row_chars = _max_value(profile.max_row_chars, row_chars)
                if len(profile.sample_rows) < PROFILE_SAMPLE_LIMIT:
                    profile.sample_rows.append([row])
                match = re.match(r"^\s*(\d+)\s+", row)
                if match:
                    field_numbers.append(int(match.group(1)))
    except OSError as exc:
        profile.error_message = str(exc)
        profile.warnings.append("Could not finish profiling data dictionary.")

    if field_numbers:
        profile.dictionary_field_count = max(field_numbers)
        profile.schema_notes.append(
            f"Dictionary appears to define {profile.dictionary_field_count} numbered fields."
        )
    else:
        profile.schema_notes.append("No numbered field definitions were detected.")
    return profile


def _profile_delimited_rows(
    text_file: io.TextIOBase, delimiter: str, profile: RawFileProfile
) -> None:
    reader = csv.reader(text_file, delimiter=delimiter)
    column_counts: Counter[int] = Counter()
    first_row: list[str] | None = None

    try:
        for row in reader:
            if not row:
                continue
            profile.physical_row_count += 1
            column_count = len(row)
            column_counts[column_count] += 1
            profile.min_column_count = _min_value(profile.min_column_count, column_count)
            profile.max_column_count = _max_value(profile.max_column_count, column_count)
            row_chars = sum(len(value) for value in row)
            profile.min_row_chars = _min_value(profile.min_row_chars, row_chars)
            profile.max_row_chars = _max_value(profile.max_row_chars, row_chars)

            if first_row is None:
                first_row = row
                if _looks_like_header(row):
                    profile.header = row
                    continue

            profile.row_count += 1
            if len(profile.sample_rows) < PROFILE_SAMPLE_LIMIT:
                profile.sample_rows.append(row)
    except csv.Error as exc:
        profile.error_message = str(exc)
        profile.warnings.append(f"CSV parser stopped early near line {reader.line_num}: {exc}")

    profile.column_count_histogram = {
        str(column_count): count for column_count, count in sorted(column_counts.items())
    }
    if profile.header is not None:
        profile.schema_notes.append(f"Header detected with {len(profile.header)} column(s).")
    else:
        profile.schema_notes.append("No header row detected by heuristic.")

    if profile.min_column_count is not None and profile.max_column_count is not None:
        if profile.min_column_count == profile.max_column_count:
            profile.schema_notes.append(f"Observed {profile.max_column_count} column(s) per row.")
        else:
            profile.warnings.append(
                "Observed variable column counts: "
                f"min={profile.min_column_count}, max={profile.max_column_count}."
            )


def _detect_delimiter_for_file(filename: str, group: str) -> tuple[str | None, str | None]:
    suffix = Path(filename).suffix.lower()
    if group in {"complaints", "recalls", "tsbs_tsv"} or suffix == ".txt":
        return "tab", "\t"
    if group == "tsbs_csv" or suffix == ".csv":
        return "comma", ","
    return None, None


def _looks_like_header(row: list[str]) -> bool:
    if not row:
        return False
    normalized = [value.strip().lower() for value in row]
    alpha_fields = sum(bool(re.search(r"[a-z_]", value)) for value in normalized)
    numeric_or_date_fields = sum(bool(re.fullmatch(r"\d{4,9}", value)) for value in normalized)
    known_markers = {
        "id",
        "date",
        "make",
        "model",
        "summary",
        "component",
        "campaign",
        "document",
        "type",
    }
    marker_hits = sum(any(marker in value for marker in known_markers) for value in normalized)
    compact_enough = all(len(value) <= 80 for value in normalized)
    return compact_enough and marker_hits >= 2 and alpha_fields > numeric_or_date_fields


def _add_dictionary_match_notes(profiles: list[RawFileProfile]) -> None:
    dictionary_counts: dict[str, int] = {}
    for profile in profiles:
        if profile.dictionary_field_count is None:
            continue
        path_name = Path(profile.path).name.lower()
        if path_name == "cmpl.txt":
            dictionary_counts["complaints"] = profile.dictionary_field_count
        elif path_name == "rcl.txt":
            dictionary_counts["recalls"] = profile.dictionary_field_count
        elif path_name == "tsbs.txt":
            dictionary_counts["tsbs_tsv"] = profile.dictionary_field_count

    for profile in profiles:
        expected_count = dictionary_counts.get(profile.group)
        if expected_count is None or profile.max_column_count is None:
            if profile.group == "tsbs_csv":
                profile.schema_notes.append(
                    "Manufacturer communications CSV is a compact search layout; "
                    "the TSV dictionary is not treated as a strict column-count match."
                )
            continue

        if profile.min_column_count == profile.max_column_count == expected_count:
            profile.schema_notes.append(
                f"Observed column count matches dictionary field count ({expected_count})."
            )
        else:
            profile.warnings.append(
                f"Observed column count does not match dictionary field count ({expected_count})."
            )


def _format_column_range(profile: RawFileProfile) -> str:
    if profile.min_column_count is None or profile.max_column_count is None:
        return "columns=n/a"
    if profile.min_column_count == profile.max_column_count:
        return f"columns={profile.max_column_count}"
    return f"columns={profile.min_column_count}-{profile.max_column_count}"


def _min_value(current: int | None, value: int) -> int:
    return value if current is None else min(current, value)


def _max_value(current: int | None, value: int) -> int:
    return value if current is None else max(current, value)
