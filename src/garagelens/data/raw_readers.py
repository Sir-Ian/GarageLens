"""Streaming readers for raw NHTSA flat files."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Iterator, MutableSequence
from dataclasses import dataclass, field
from pathlib import Path

from garagelens.data.download import resolve_source_path
from garagelens.data.profile import profile_group_for_source
from garagelens.data.sources import NHTSAFileSource

EXPECTED_COLUMNS_BY_GROUP: dict[str, int] = {
    "complaints": 51,
    "recalls": 29,
    "tsbs_csv": 5,
    "tsbs_tsv": 14,
}
CSV_FIELD_SIZE_LIMIT = 16 * 1024 * 1024

csv.field_size_limit(CSV_FIELD_SIZE_LIMIT)


@dataclass(frozen=True)
class RawReaderWarning:
    """One non-fatal issue encountered while reading a raw source row."""

    source_name: str
    source_group: str
    source_path: str
    message: str
    contained_filename: str | None = None
    row_number: int | None = None
    expected_columns: int | None = None
    observed_columns: int | None = None


@dataclass
class RawWarningCollector:
    """Bounded warning collector that preserves the total warning count."""

    max_details: int = 200
    count: int = 0
    details: list[RawReaderWarning] = field(default_factory=list)

    def record(self, warning: RawReaderWarning) -> None:
        """Record one warning, keeping detailed examples bounded."""

        self.count += 1
        if len(self.details) < self.max_details:
            self.details.append(warning)


WarningSink = RawWarningCollector | MutableSequence[RawReaderWarning] | None


@dataclass(frozen=True)
class RawRow:
    """One raw data row with source context and preserved field values."""

    source_name: str
    source_group: str
    source_path: str
    contained_filename: str | None
    row_number: int
    values: tuple[str, ...]
    header: tuple[str, ...] | None = None


def iter_nhtsa_source_rows(
    source: NHTSAFileSource,
    *,
    project_root: Path = Path("."),
    limit: int | None = None,
    warnings: WarningSink = None,
) -> Iterator[RawRow]:
    """Yield rows for one registered NHTSA source without permanent extraction."""

    if limit is not None and limit < 1:
        return

    source_group = profile_group_for_source(source)
    if source_group == "data_dictionaries":
        return

    source_path = resolve_source_path(source, project_root)
    expected_columns = EXPECTED_COLUMNS_BY_GROUP.get(source_group)
    yielded = 0

    if not source_path.exists():
        _record_warning(
            warnings,
            RawReaderWarning(
                source_name=source.name,
                source_group=source_group,
                source_path=str(source_path),
                message="File is missing.",
            ),
        )
        return

    if source_path.suffix.lower() == ".zip":
        try:
            with zipfile.ZipFile(source_path) as archive:
                members = [
                    member.filename
                    for member in archive.infolist()
                    if not member.is_dir() and not Path(member.filename).name.startswith(".")
                ]
                if not members:
                    _record_warning(
                        warnings,
                        RawReaderWarning(
                            source_name=source.name,
                            source_group=source_group,
                            source_path=str(source_path),
                            message="ZIP archive does not contain readable files.",
                        ),
                    )
                    return

                for member in members:
                    delimiter = delimiter_for_source(source_group, member)
                    if delimiter is None:
                        _record_warning(
                            warnings,
                            RawReaderWarning(
                                source_name=source.name,
                                source_group=source_group,
                                source_path=str(source_path),
                                contained_filename=member,
                                message="Could not determine delimiter.",
                            ),
                        )
                        continue

                    with archive.open(member) as binary_file:
                        text_file = io.TextIOWrapper(
                            binary_file,
                            encoding="utf-8-sig",
                            errors="replace",
                            newline="",
                        )
                        for row in _iter_delimited_rows(
                            text_file,
                            delimiter=delimiter,
                            quoting=_quoting_for_delimiter(delimiter),
                            source=source,
                            source_group=source_group,
                            source_path=source_path,
                            contained_filename=member,
                            expected_columns=expected_columns,
                            warnings=warnings,
                        ):
                            yield row
                            yielded += 1
                            if limit is not None and yielded >= limit:
                                return
        except (OSError, zipfile.BadZipFile, csv.Error) as exc:
            _record_warning(
                warnings,
                RawReaderWarning(
                    source_name=source.name,
                    source_group=source_group,
                    source_path=str(source_path),
                    message=f"Could not finish reading ZIP archive: {exc}",
                ),
            )
        return

    delimiter = delimiter_for_source(source_group, source_path.name)
    if delimiter is None:
        _record_warning(
            warnings,
            RawReaderWarning(
                source_name=source.name,
                source_group=source_group,
                source_path=str(source_path),
                message="Could not determine delimiter.",
            ),
        )
        return

    try:
        with source_path.open("r", encoding="utf-8-sig", errors="replace", newline="") as text_file:
            for row in _iter_delimited_rows(
                text_file,
                delimiter=delimiter,
                quoting=_quoting_for_delimiter(delimiter),
                source=source,
                source_group=source_group,
                source_path=source_path,
                contained_filename=None,
                expected_columns=expected_columns,
                warnings=warnings,
            ):
                yield row
                yielded += 1
                if limit is not None and yielded >= limit:
                    return
    except (OSError, csv.Error) as exc:
        _record_warning(
            warnings,
            RawReaderWarning(
                source_name=source.name,
                source_group=source_group,
                source_path=str(source_path),
                message=f"Could not finish reading delimited file: {exc}",
            ),
        )


def delimiter_for_source(source_group: str, filename: str) -> str | None:
    """Return the expected delimiter for a source group and filename."""

    suffix = Path(filename).suffix.lower()
    if source_group in {"complaints", "recalls", "tsbs_tsv"} or suffix == ".txt":
        return "\t"
    if source_group == "tsbs_csv" or suffix == ".csv":
        return ","
    return None


def warning_count(warnings: WarningSink) -> int:
    """Return the total warning count for either supported warning sink."""

    if warnings is None:
        return 0
    if isinstance(warnings, RawWarningCollector):
        return warnings.count
    return len(warnings)


def _quoting_for_delimiter(delimiter: str) -> int:
    return csv.QUOTE_NONE if delimiter == "\t" else csv.QUOTE_MINIMAL


def _iter_delimited_rows(
    text_file: io.TextIOBase,
    *,
    delimiter: str,
    quoting: int,
    source: NHTSAFileSource,
    source_group: str,
    source_path: Path,
    contained_filename: str | None,
    expected_columns: int | None,
    warnings: WarningSink,
) -> Iterator[RawRow]:
    reader = csv.reader(text_file, delimiter=delimiter, quoting=quoting)
    header: tuple[str, ...] | None = None
    saw_first_nonempty_row = False

    try:
        for values in reader:
            if not values:
                continue

            row_number = reader.line_num
            if not saw_first_nonempty_row:
                saw_first_nonempty_row = True
                if _looks_like_header(values):
                    header = tuple(values)
                    continue

            if expected_columns is not None and len(values) != expected_columns:
                _record_warning(
                    warnings,
                    RawReaderWarning(
                        source_name=source.name,
                        source_group=source_group,
                        source_path=str(source_path),
                        contained_filename=contained_filename,
                        row_number=row_number,
                        expected_columns=expected_columns,
                        observed_columns=len(values),
                        message="Unexpected column count.",
                    ),
                )

            yield RawRow(
                source_name=source.name,
                source_group=source_group,
                source_path=str(source_path),
                contained_filename=contained_filename,
                row_number=row_number,
                values=tuple(values),
                header=header,
            )
    except csv.Error as exc:
        _record_warning(
            warnings,
            RawReaderWarning(
                source_name=source.name,
                source_group=source_group,
                source_path=str(source_path),
                contained_filename=contained_filename,
                row_number=reader.line_num,
                message=f"CSV parser stopped early: {exc}",
            ),
        )


def _record_warning(warnings: WarningSink, warning: RawReaderWarning) -> None:
    if warnings is None:
        return
    if isinstance(warnings, RawWarningCollector):
        warnings.record(warning)
    else:
        warnings.append(warning)


def _looks_like_header(values: list[str]) -> bool:
    normalized = [value.strip().lower() for value in values]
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
