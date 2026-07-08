"""Normalization artifact writing and Postgres loading for NHTSA subsets."""

from __future__ import annotations

import json
import time
from collections.abc import Iterable, Iterator
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, sessionmaker

from garagelens.data.normalize import (
    NormalizedComplaint,
    NormalizedManufacturerCommunication,
    NormalizedRagDocument,
    NormalizedRecall,
    build_rag_document,
    complaint_from_json_dict,
    manufacturer_communication_from_json_dict,
    normalize_record_for_group,
    recall_from_json_dict,
    record_to_json_dict,
)
from garagelens.data.profile import profile_group_for_source
from garagelens.data.raw_readers import RawWarningCollector, iter_nhtsa_source_rows
from garagelens.data.sources import NHTSA_DOWNLOADS, NHTSAFileSource
from garagelens.data.vehicle_filters import VehicleFilter, should_include_record
from garagelens.db.connection import session_scope
from garagelens.db.models import (
    Complaint,
    ManufacturerCommunication,
    RagDocument,
    Recall,
)

DEFAULT_PROCESSED_DIR = Path("data/processed")
PROCESSED_FILENAMES: dict[str, str] = {
    "complaints": "complaints_subset.jsonl",
    "recalls": "recalls_subset.jsonl",
    "manufacturer_communications": "manufacturer_communications_subset.jsonl",
}
SOURCE_KIND_BY_GROUP: dict[str, str] = {
    "complaints": "complaints",
    "recalls": "recalls",
    "tsbs_csv": "manufacturer_communications",
    "tsbs_tsv": "manufacturer_communications",
}

NormalizedRecord = NormalizedComplaint | NormalizedRecall | NormalizedManufacturerCommunication
UpsertAction = Literal["inserted", "updated", "skipped"]


@dataclass
class PipelineStats:
    """Counters for one pipeline source or destination."""

    rows_scanned: int = 0
    rows_matched: int = 0
    rows_written: int = 0
    rows_inserted: int = 0
    rows_updated: int = 0
    rows_skipped: int = 0
    warnings_count: int = 0

    @property
    def rows_upserted(self) -> int:
        """Rows inserted or updated."""

        return self.rows_inserted + self.rows_updated


@dataclass(frozen=True)
class NormalizationRunSummary:
    """Result of writing normalized local JSONL artifacts."""

    output_paths: dict[str, Path]
    stats: dict[str, PipelineStats]
    runtime_seconds: float
    warning_examples: tuple[str, ...] = ()


@dataclass(frozen=True)
class LoadRunSummary:
    """Result of loading normalized artifacts into Postgres."""

    input_paths: dict[str, Path]
    stats: dict[str, PipelineStats]
    runtime_seconds: float


@dataclass(frozen=True)
class DatabaseCounts:
    """Table counts from the local database."""

    complaints: int
    recalls: int
    manufacturer_communications: int
    rag_documents: int
    vehicle_filter: VehicleFilter


def normalize_nhtsa_data(
    *,
    project_root: Path = Path("."),
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    full: bool = False,
    limit_per_source: int | None = None,
    vehicle_filter: VehicleFilter | None = None,
    sources: Iterable[NHTSAFileSource] = NHTSA_DOWNLOADS,
) -> NormalizationRunSummary:
    """Stream raw NHTSA files into normalized local JSONL artifacts."""

    started_at = time.monotonic()
    output_paths = _processed_paths(project_root, processed_dir)
    for output_path in output_paths.values():
        output_path.parent.mkdir(parents=True, exist_ok=True)

    stats = _empty_stats(include_rag_documents=False)
    warnings = RawWarningCollector()

    with ExitStack() as stack:
        writers = {
            kind: stack.enter_context(path.open("w", encoding="utf-8"))
            for kind, path in output_paths.items()
        }

        for source in sources:
            source_group = profile_group_for_source(source)
            kind = SOURCE_KIND_BY_GROUP.get(source_group)
            if kind is None:
                continue

            warning_count_before_source = warnings.count
            for raw_row in iter_nhtsa_source_rows(
                source,
                project_root=project_root,
                limit=limit_per_source,
                warnings=warnings,
            ):
                stats[kind].rows_scanned += 1
                records = normalize_record_for_group(raw_row)
                if not records:
                    stats[kind].rows_skipped += 1
                    continue

                matched_row = False
                for record in records:
                    if not should_include_record(
                        record,
                        full=full,
                        vehicle_filter=vehicle_filter,
                    ):
                        continue

                    writers[kind].write(json.dumps(record_to_json_dict(record), sort_keys=True))
                    writers[kind].write("\n")
                    stats[kind].rows_matched += 1
                    stats[kind].rows_written += 1
                    matched_row = True

                if not matched_row:
                    stats[kind].rows_skipped += 1

            stats[kind].warnings_count += warnings.count - warning_count_before_source

    return NormalizationRunSummary(
        output_paths=output_paths,
        stats=stats,
        runtime_seconds=time.monotonic() - started_at,
        warning_examples=tuple(warning.message for warning in warnings.details[:10]),
    )


def load_nhtsa_subset(
    *,
    project_root: Path = Path("."),
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    full: bool = False,
    vehicle_filter: VehicleFilter | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> LoadRunSummary:
    """Load normalized JSONL artifacts into Postgres and build RAG documents."""

    started_at = time.monotonic()
    input_paths = _processed_paths(project_root, processed_dir)
    stats = _empty_stats(include_rag_documents=True)

    with session_scope(session_factory) as session:
        for kind, path in input_paths.items():
            if not path.exists():
                stats[kind].warnings_count += 1
                stats[kind].rows_skipped += 1
                continue

            for record in _read_records(kind, path):
                stats[kind].rows_scanned += 1
                if not should_include_record(
                    record,
                    full=full,
                    vehicle_filter=vehicle_filter,
                ):
                    stats[kind].rows_skipped += 1
                    continue

                action = _upsert_source_record(session, record)
                if action == "skipped":
                    stats[kind].rows_skipped += 1
                    continue

                stats[kind].rows_matched += 1
                _count_action(stats[kind], action)

                rag_document = build_rag_document(record)
                rag_action = (
                    _upsert_rag_document(session, rag_document)
                    if rag_document is not None
                    else "skipped"
                )
                if rag_action == "skipped":
                    stats["rag_documents"].rows_skipped += 1
                else:
                    stats["rag_documents"].rows_scanned += 1
                    stats["rag_documents"].rows_matched += 1
                    _count_action(stats["rag_documents"], rag_action)

    return LoadRunSummary(
        input_paths=input_paths,
        stats=stats,
        runtime_seconds=time.monotonic() - started_at,
    )


def get_database_counts(
    *,
    vehicle_filter: VehicleFilter | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> DatabaseCounts:
    """Count loaded source and RAG tables, optionally applying vehicle filters."""

    selected_filter = vehicle_filter or VehicleFilter()
    with session_scope(session_factory) as session:
        return DatabaseCounts(
            complaints=_count_model(session, Complaint, selected_filter),
            recalls=_count_model(session, Recall, selected_filter),
            manufacturer_communications=_count_model(
                session,
                ManufacturerCommunication,
                selected_filter,
            ),
            rag_documents=_count_model(session, RagDocument, selected_filter),
            vehicle_filter=selected_filter,
        )


def format_normalization_summary(summary: NormalizationRunSummary) -> str:
    """Format normalization results for CLI output."""

    lines = [
        "NHTSA normalization summary",
        f"runtime_seconds: {summary.runtime_seconds:.2f}",
        "outputs:",
    ]
    for kind, path in summary.output_paths.items():
        lines.append(f"- {kind}: {path}")
    lines.extend(["", "rows:"])
    lines.extend(_format_stats(summary.stats, include_written=True))
    lines.append("rows inserted/upserted: n/a (normalize-data writes JSONL artifacts only)")
    if summary.warning_examples:
        lines.extend(["", "warning examples:"])
        for warning in summary.warning_examples:
            lines.append(f"- {warning}")
    return "\n".join(lines)


def format_load_summary(summary: LoadRunSummary) -> str:
    """Format load results for CLI output."""

    lines = [
        "NHTSA subset load summary",
        f"runtime_seconds: {summary.runtime_seconds:.2f}",
        "inputs:",
    ]
    for kind, path in summary.input_paths.items():
        lines.append(f"- {kind}: {path}")
    lines.extend(["", "rows:"])
    lines.extend(_format_stats(summary.stats, include_written=False))
    return "\n".join(lines)


def format_database_counts(counts: DatabaseCounts) -> str:
    """Format table counts for CLI output."""

    filter_text = _format_filter(counts.vehicle_filter)
    return "\n".join(
        [
            "GarageLens database counts",
            f"filters: {filter_text}",
            f"complaints: {counts.complaints}",
            f"recalls: {counts.recalls}",
            f"manufacturer_communications: {counts.manufacturer_communications}",
            f"rag_documents: {counts.rag_documents}",
        ]
    )


def _read_records(kind: str, path: Path) -> Iterator[NormalizedRecord]:
    loader = {
        "complaints": complaint_from_json_dict,
        "recalls": recall_from_json_dict,
        "manufacturer_communications": manufacturer_communication_from_json_dict,
    }[kind]

    with path.open("r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            yield loader(json.loads(line))


def _upsert_source_record(session: Session, record: NormalizedRecord) -> UpsertAction:
    if isinstance(record, NormalizedComplaint):
        return _upsert_complaint(session, record)
    if isinstance(record, NormalizedRecall):
        return _upsert_recall(session, record)
    return _upsert_manufacturer_communication(session, record)


def _upsert_complaint(session: Session, record: NormalizedComplaint) -> UpsertAction:
    if not record.odi_number:
        return "skipped"

    existing = (
        session.execute(
            select(Complaint).where(
                Complaint.odi_number == record.odi_number,
                _nullable_eq(Complaint.make, record.make),
                _nullable_eq(Complaint.model, record.model),
                _nullable_eq(Complaint.model_year, record.model_year),
                _nullable_eq(Complaint.component, record.component),
            )
        )
        .scalars()
        .first()
    )
    values = {
        "odi_number": record.odi_number,
        "manufacturer_name": record.manufacturer_name,
        "make": record.make,
        "model": record.model,
        "model_year": record.model_year,
        "component": record.component,
        "summary": record.summary,
        "crash": record.crash,
        "fire": record.fire,
        "injury": record.injury,
        "death": record.death,
        "date_received": record.date_received,
        "raw_record_json": record.raw_record_json,
    }
    return _apply_orm_upsert(session, existing, Complaint, values)


def _upsert_recall(session: Session, record: NormalizedRecall) -> UpsertAction:
    if not record.campaign_number and not record.record_id:
        return "skipped"

    existing = (
        session.execute(
            select(Recall).where(
                _nullable_eq(Recall.campaign_number, record.campaign_number),
                _nullable_eq(Recall.record_id, record.record_id),
                _nullable_eq(Recall.make, record.make),
                _nullable_eq(Recall.model, record.model),
                _nullable_eq(Recall.model_year, record.model_year),
                _nullable_eq(Recall.component, record.component),
            )
        )
        .scalars()
        .first()
    )
    values = {
        "record_id": record.record_id,
        "campaign_number": record.campaign_number,
        "make": record.make,
        "model": record.model,
        "model_year": record.model_year,
        "component": record.component,
        "manufacturer_name": record.manufacturer_name,
        "summary": record.summary,
        "consequence": record.consequence,
        "remedy": record.remedy,
        "notes": record.notes,
        "report_received_date": record.report_received_date,
        "raw_record_json": record.raw_record_json,
    }
    return _apply_orm_upsert(session, existing, Recall, values)


def _upsert_manufacturer_communication(
    session: Session,
    record: NormalizedManufacturerCommunication,
) -> UpsertAction:
    if not record.document_id and not record.nhtsa_id:
        return "skipped"

    existing = (
        session.execute(
            select(ManufacturerCommunication).where(
                _nullable_eq(ManufacturerCommunication.document_id, record.document_id),
                _nullable_eq(ManufacturerCommunication.nhtsa_id, record.nhtsa_id),
                _nullable_eq(ManufacturerCommunication.make, record.make),
                _nullable_eq(ManufacturerCommunication.model, record.model),
                _nullable_eq(ManufacturerCommunication.model_year, record.model_year),
                _nullable_eq(ManufacturerCommunication.component, record.component),
            )
        )
        .scalars()
        .first()
    )
    values = {
        "nhtsa_id": record.nhtsa_id,
        "document_id": record.document_id,
        "make": record.make,
        "model": record.model,
        "model_year": record.model_year,
        "component": record.component,
        "communication_type": record.communication_type,
        "summary": record.summary,
        "date_added": record.date_added,
        "raw_record_json": record.raw_record_json,
    }
    return _apply_orm_upsert(session, existing, ManufacturerCommunication, values)


def _upsert_rag_document(
    session: Session,
    document: NormalizedRagDocument | None,
) -> UpsertAction:
    if document is None:
        return "skipped"

    existing = (
        session.execute(
            select(RagDocument).where(
                RagDocument.source_type == document.source_type,
                RagDocument.source_id == document.source_id,
                _nullable_eq(RagDocument.make, document.make),
                _nullable_eq(RagDocument.model, document.model),
                _nullable_eq(RagDocument.model_year, document.model_year),
                _nullable_eq(RagDocument.component, document.component),
            )
        )
        .scalars()
        .first()
    )
    values = {
        "source_type": document.source_type,
        "source_id": document.source_id,
        "make": document.make,
        "model": document.model,
        "model_year": document.model_year,
        "component": document.component,
        "title": document.title,
        "body": document.body,
        "search_text": document.search_text,
        "source_date": document.source_date,
        "risk_flags_json": document.risk_flags_json,
        "metadata_json": document.metadata_json,
    }
    return _apply_orm_upsert(session, existing, RagDocument, values)


def _apply_orm_upsert(
    session: Session,
    existing: Any,
    model: type[Any],
    values: dict[str, Any],
) -> UpsertAction:
    if existing is None:
        session.add(model(**values))
        return "inserted"

    for key, value in values.items():
        setattr(existing, key, value)
    return "updated"


def _count_model(session: Session, model: type[Any], vehicle_filter: VehicleFilter) -> int:
    statement = _apply_vehicle_filter(
        select(func.count()).select_from(model),
        model,
        vehicle_filter,
    )
    return int(session.execute(statement).scalar_one())


def _apply_vehicle_filter(
    statement: Select[tuple[int]],
    model: type[Any],
    vehicle_filter: VehicleFilter,
) -> Select[tuple[int]]:
    if vehicle_filter.make is not None:
        statement = statement.where(model.make == vehicle_filter.make)
    if vehicle_filter.model is not None:
        statement = statement.where(model.model == vehicle_filter.model)
    if vehicle_filter.model_year is not None:
        statement = statement.where(model.model_year == vehicle_filter.model_year)
    return statement


def _nullable_eq(column: Any, value: Any) -> Any:
    return column.is_(None) if value is None else column == value


def _processed_paths(project_root: Path, processed_dir: Path) -> dict[str, Path]:
    base_dir = processed_dir if processed_dir.is_absolute() else project_root / processed_dir
    return {kind: base_dir / filename for kind, filename in PROCESSED_FILENAMES.items()}


def _empty_stats(*, include_rag_documents: bool) -> dict[str, PipelineStats]:
    keys = list(PROCESSED_FILENAMES)
    if include_rag_documents:
        keys.append("rag_documents")
    return {key: PipelineStats() for key in keys}


def _count_action(stats: PipelineStats, action: UpsertAction) -> None:
    if action == "inserted":
        stats.rows_inserted += 1
    elif action == "updated":
        stats.rows_updated += 1
    else:
        stats.rows_skipped += 1


def _format_stats(stats: dict[str, PipelineStats], *, include_written: bool) -> list[str]:
    lines: list[str] = []
    for kind, kind_stats in stats.items():
        parts = [
            f"scanned={kind_stats.rows_scanned}",
            f"matched={kind_stats.rows_matched}",
        ]
        if include_written:
            parts.append(f"written={kind_stats.rows_written}")
        else:
            parts.extend(
                [
                    f"inserted={kind_stats.rows_inserted}",
                    f"updated={kind_stats.rows_updated}",
                    f"upserted={kind_stats.rows_upserted}",
                ]
            )
        parts.extend(
            [
                f"skipped={kind_stats.rows_skipped}",
                f"warnings={kind_stats.warnings_count}",
            ]
        )
        lines.append(f"- {kind}: " + ", ".join(parts))
    return lines


def _format_filter(vehicle_filter: VehicleFilter) -> str:
    parts: list[str] = []
    if vehicle_filter.make:
        parts.append(f"make={vehicle_filter.make}")
    if vehicle_filter.model:
        parts.append(f"model={vehicle_filter.model}")
    if vehicle_filter.model_year is not None:
        parts.append(f"model_year={vehicle_filter.model_year}")
    return ", ".join(parts) if parts else "none"
