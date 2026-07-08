"""Normalization helpers for NHTSA records and vehicle metadata."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, fields, is_dataclass
from datetime import date
from typing import Any

from garagelens.data.raw_readers import RawRow


@dataclass(frozen=True)
class VehicleKey:
    """Canonical vehicle identity used for joins and retrieval filters."""

    model_year: int
    make: str
    model: str


@dataclass(frozen=True)
class NormalizedComplaint:
    """Normalized NHTSA owner complaint record."""

    odi_number: str | None
    manufacturer_name: str | None
    make: str | None
    model: str | None
    model_year: int | None
    component: str | None
    summary: str | None
    crash: bool | None
    fire: bool | None
    injury: int | None
    death: int | None
    date_received: date | None
    raw_record_json: dict[str, Any]


@dataclass(frozen=True)
class NormalizedRecall:
    """Normalized NHTSA recall record."""

    record_id: str | None
    campaign_number: str | None
    make: str | None
    model: str | None
    model_year: int | None
    component: str | None
    manufacturer_name: str | None
    summary: str | None
    consequence: str | None
    remedy: str | None
    notes: str | None
    report_received_date: date | None
    raw_record_json: dict[str, Any]


@dataclass(frozen=True)
class NormalizedManufacturerCommunication:
    """Normalized NHTSA manufacturer communication or TSB record."""

    nhtsa_id: str | None
    document_id: str | None
    make: str | None
    model: str | None
    model_year: int | None
    component: str | None
    communication_type: str | None
    summary: str | None
    date_added: date | None
    raw_record_json: dict[str, Any]


@dataclass(frozen=True)
class NormalizedRagDocument:
    """Unified source-aware document ready for database loading."""

    source_type: str
    source_id: str
    make: str | None
    model: str | None
    model_year: int | None
    component: str | None
    title: str
    body: str
    search_text: str
    source_date: date | None
    risk_flags_json: dict[str, Any]
    metadata_json: dict[str, Any]


COMPLAINT_FIELD_NAMES: tuple[str, ...] = (
    "CMPLID",
    "ODINO",
    "MFR_NAME",
    "MAKETXT",
    "MODELTXT",
    "YEARTXT",
    "CRASH",
    "FAILDATE",
    "FIRE",
    "INJURED",
    "DEATHS",
    "COMPDESC",
    "CITY",
    "STATE",
    "VIN",
    "DATEA",
    "LDATE",
    "MILES",
    "OCCURENCES",
    "CDESCR",
    "CMPL_TYPE",
    "POLICE_RPT_YN",
    "PURCH_DT",
    "ORIG_OWNER_YN",
    "ANTI_BRAKES_YN",
    "CRUISE_CONT_YN",
    "NUM_CYLS",
    "DRIVE_TRAIN",
    "FUEL_SYS",
    "FUEL_TYPE",
    "TRANS_TYPE",
    "VEH_SPEED",
    "DOT",
    "TIRE_SIZE",
    "LOC_OF_TIRE",
    "TIRE_FAIL_TYPE",
    "ORIG_EQUIP_YN",
    "MANUF_DT",
    "SEAT_TYPE",
    "RESTRAINT_TYPE",
    "DEALER_NAME",
    "DEALER_TEL",
    "DEALER_CITY",
    "DEALER_STATE",
    "DEALER_ZIP",
    "PROD_TYPE",
    "REPAIRED_YN",
    "MEDICAL_ATTN",
    "VEHICLES_TOWED_YN",
    "STATE_OF_INCIDENT",
    "VEHICLE_OPERATOR",
)

RECALL_FIELD_NAMES: tuple[str, ...] = (
    "RECORD_ID",
    "CAMPNO",
    "MAKETXT",
    "MODELTXT",
    "YEARTXT",
    "MFGCAMPNO",
    "COMPNAME",
    "MFGNAME",
    "BGMAN",
    "ENDMAN",
    "RCLTYPECD",
    "POTAFF",
    "ODATE",
    "INFLUENCED_BY",
    "MFGTXT",
    "RCDATE",
    "DATEA",
    "RPNO",
    "FMVSS",
    "DESC_DEFECT",
    "CONEQUENCE_DEFECT",
    "CORRECTIVE_ACTION",
    "NOTES",
    "RCL_CMPT_ID",
    "MFR_COMP_NAME",
    "MFR_COMP_DESC",
    "MFR_COMP_PTNO",
    "DO_NOT_DRIVE",
    "PARK_OUTSIDE",
)

TSB_TSV_FIELD_NAMES: tuple[str, ...] = (
    "NHTSA_ID_NUMBER",
    "REPLACEMENT_SERVICE_BULLETIN_NUMBER",
    "DATE_ADDED_TO_FILE",
    "TSB_DOCUMENT_ID",
    "MFR_COMMUNICATION_DATE",
    "MFR_INTERNAL_CAMPAIGN_ID_SOFTWARE_VERSION",
    "COMMUNICATION_TYPE",
    "MAKE",
    "MODEL",
    "MODEL_YEAR",
    "NHTSA_COMPONENTS",
    "MFR_COMPONENT_SYSTEM",
    "MFR_COMPONENT_SUBSYSTEM",
    "SUMMARY",
)

TSB_CSV_FIELD_NAMES: tuple[str, ...] = (
    "TSB_DOCUMENT_ID",
    "MAKE",
    "MODEL",
    "MODEL_YEAR",
    "CONCISE_SUMMARY",
)


def normalize_make(value: str) -> str:
    """Normalize a vehicle make to a stable uppercase representation."""

    normalized = " ".join(value.strip().split()).upper()
    if not normalized:
        raise ValueError("Vehicle make cannot be empty.")
    return normalized


def normalize_model(value: str) -> str:
    """Normalize a vehicle model to a stable uppercase representation."""

    normalized = " ".join(value.strip().split()).upper()
    if not normalized:
        raise ValueError("Vehicle model cannot be empty.")
    return normalized


def normalize_model_year(value: int | str) -> int:
    """Normalize and validate a model year."""

    model_year = int(value)
    if model_year < 1900 or model_year > 2100:
        raise ValueError(f"Model year is outside the expected range: {model_year}")
    return model_year


def build_vehicle_key(model_year: int | str, make: str, model: str) -> VehicleKey:
    """Build a canonical vehicle key from raw source values."""

    return VehicleKey(
        model_year=normalize_model_year(model_year),
        make=normalize_make(make),
        model=normalize_model(model),
    )


def normalize_complaint_row(row: RawRow) -> NormalizedComplaint | None:
    """Normalize one raw NHTSA complaint row."""

    odi_number = clean_text(_get(row.values, 1))
    if not odi_number:
        return None

    return NormalizedComplaint(
        odi_number=odi_number,
        manufacturer_name=clean_text(_get(row.values, 2)),
        make=clean_upper(_get(row.values, 3)),
        model=clean_upper(_get(row.values, 4)),
        model_year=parse_model_year(_get(row.values, 5)),
        component=clean_upper(_get(row.values, 11)),
        summary=clean_text(_get(row.values, 19)),
        crash=parse_bool(_get(row.values, 6)),
        fire=parse_bool(_get(row.values, 8)),
        injury=parse_int(_get(row.values, 9)),
        death=parse_int(_get(row.values, 10)),
        date_received=parse_nhtsa_date(_get(row.values, 16)),
        raw_record_json=build_raw_record_json(row, COMPLAINT_FIELD_NAMES),
    )


def normalize_recall_row(row: RawRow) -> NormalizedRecall | None:
    """Normalize one raw NHTSA recall row."""

    record_id = clean_text(_get(row.values, 0))
    campaign_number = clean_text(_get(row.values, 1))
    if not record_id and not campaign_number:
        return None

    return NormalizedRecall(
        record_id=record_id,
        campaign_number=campaign_number,
        make=clean_upper(_get(row.values, 2)),
        model=clean_upper(_get(row.values, 3)),
        model_year=parse_model_year(_get(row.values, 4)),
        component=clean_upper(_get(row.values, 6)),
        manufacturer_name=clean_text(_get(row.values, 7)),
        summary=clean_text(_get(row.values, 19)),
        consequence=clean_text(_get(row.values, 20)),
        remedy=clean_text(_get(row.values, 21)),
        notes=clean_text(_get(row.values, 22)),
        report_received_date=parse_nhtsa_date(_get(row.values, 15)),
        raw_record_json=build_raw_record_json(row, RECALL_FIELD_NAMES),
    )


def normalize_manufacturer_communication_row(
    row: RawRow,
) -> tuple[NormalizedManufacturerCommunication, ...]:
    """Normalize one raw manufacturer communication row.

    CSV rows can contain multiple model years in a single field, so they may expand to
    multiple normalized records. TSV rows are already product/component-specific.
    """

    if row.source_group == "tsbs_csv":
        return _normalize_tsb_csv_row(row)
    normalized = _normalize_tsb_tsv_row(row)
    return (normalized,) if normalized is not None else ()


def normalize_record_for_group(
    row: RawRow,
) -> tuple[NormalizedComplaint | NormalizedRecall | NormalizedManufacturerCommunication, ...]:
    """Normalize a raw row based on its profile group."""

    if row.source_group == "complaints":
        complaint = normalize_complaint_row(row)
        return (complaint,) if complaint is not None else ()
    if row.source_group == "recalls":
        recall = normalize_recall_row(row)
        return (recall,) if recall is not None else ()
    if row.source_group in {"tsbs_csv", "tsbs_tsv"}:
        return normalize_manufacturer_communication_row(row)
    return ()


def build_rag_document(
    record: NormalizedComplaint | NormalizedRecall | NormalizedManufacturerCommunication,
) -> NormalizedRagDocument | None:
    """Build one unified RAG document from a normalized source record."""

    if isinstance(record, NormalizedComplaint):
        return build_complaint_rag_document(record)
    if isinstance(record, NormalizedRecall):
        return build_recall_rag_document(record)
    if isinstance(record, NormalizedManufacturerCommunication):
        return build_manufacturer_communication_rag_document(record)
    return None


def build_complaint_rag_document(record: NormalizedComplaint) -> NormalizedRagDocument | None:
    """Build the unified document for a normalized complaint."""

    source_id = complaint_stable_key(record)
    if source_id is None:
        return None

    vehicle = format_vehicle(record.model_year, record.make, record.model)
    component = record.component or "UNKNOWN"
    title = f"Complaint: {vehicle} {component}"
    body = record.summary or ""
    lines = [
        "Source Type: Consumer Complaint",
        f"Vehicle: {vehicle}",
        f"Component: {component}",
        f"Crash: {_bool_text(record.crash)}",
        f"Fire: {_bool_text(record.fire)}",
        f"Injury: {record.injury if record.injury is not None else 'unknown'}",
        f"Death: {record.death if record.death is not None else 'unknown'}",
    ]
    if record.date_received is not None:
        lines.append(f"Date Received: {record.date_received.isoformat()}")
    lines.extend(["Summary:", body])

    return NormalizedRagDocument(
        source_type="complaint",
        source_id=source_id,
        make=record.make,
        model=record.model,
        model_year=record.model_year,
        component=record.component,
        title=title,
        body=body,
        search_text="\n".join(lines),
        source_date=record.date_received,
        risk_flags_json={
            "crash": record.crash,
            "fire": record.fire,
            "injury": record.injury,
            "death": record.death,
        },
        metadata_json={
            "odi_number": record.odi_number,
            "stable_key": source_id,
            "source_row": _source_row_metadata(record.raw_record_json),
        },
    )


def build_recall_rag_document(record: NormalizedRecall) -> NormalizedRagDocument | None:
    """Build the unified document for a normalized recall."""

    source_id = recall_stable_key(record)
    if source_id is None:
        return None

    vehicle = format_vehicle(record.model_year, record.make, record.model)
    component = record.component or "UNKNOWN"
    campaign = record.campaign_number or "unknown"
    title = f"Recall: {vehicle} {component} campaign {campaign}"
    body = "\n\n".join(
        part for part in (record.summary, record.consequence, record.remedy, record.notes) if part
    )
    lines = [
        "Source Type: NHTSA Recall",
        f"Vehicle: {vehicle}",
        f"Component: {component}",
        f"Campaign Number: {campaign}",
    ]
    if record.report_received_date is not None:
        lines.append(f"Report Received Date: {record.report_received_date.isoformat()}")
    lines.extend(
        [
            "Summary:",
            record.summary or "",
            "Consequence:",
            record.consequence or "",
            "Remedy:",
            record.remedy or "",
            "Notes:",
            record.notes or "",
        ]
    )

    return NormalizedRagDocument(
        source_type="recall",
        source_id=source_id,
        make=record.make,
        model=record.model,
        model_year=record.model_year,
        component=record.component,
        title=title,
        body=body,
        search_text="\n".join(lines),
        source_date=record.report_received_date,
        risk_flags_json={},
        metadata_json={
            "record_id": record.record_id,
            "campaign_number": record.campaign_number,
            "stable_key": source_id,
            "source_row": _source_row_metadata(record.raw_record_json),
        },
    )


def build_manufacturer_communication_rag_document(
    record: NormalizedManufacturerCommunication,
) -> NormalizedRagDocument | None:
    """Build the unified document for a normalized manufacturer communication."""

    source_id = manufacturer_communication_stable_key(record)
    if source_id is None:
        return None

    vehicle = format_vehicle(record.model_year, record.make, record.model)
    component = record.component or "UNKNOWN"
    title = f"Manufacturer Communication: {vehicle} {component}"
    body = record.summary or ""
    lines = [
        "Source Type: Manufacturer Communication / TSB",
        f"Vehicle: {vehicle}",
        f"Component: {component}",
    ]
    if record.communication_type:
        lines.append(f"Communication Type: {record.communication_type}")
    if record.date_added is not None:
        lines.append(f"Date Added: {record.date_added.isoformat()}")
    lines.extend(["Summary:", body])

    return NormalizedRagDocument(
        source_type="manufacturer_communication",
        source_id=source_id,
        make=record.make,
        model=record.model,
        model_year=record.model_year,
        component=record.component,
        title=title,
        body=body,
        search_text="\n".join(lines),
        source_date=record.date_added,
        risk_flags_json={},
        metadata_json={
            "nhtsa_id": record.nhtsa_id,
            "document_id": record.document_id,
            "stable_key": source_id,
            "source_row": _source_row_metadata(record.raw_record_json),
        },
    )


def complaint_stable_key(record: NormalizedComplaint) -> str | None:
    """Return the practical stable key for a complaint/component row."""

    if not record.odi_number:
        return None
    return _join_stable_key(
        record.odi_number,
        record.make,
        record.model,
        record.model_year,
        record.component,
    )


def recall_stable_key(record: NormalizedRecall) -> str | None:
    """Return the practical stable key for a recall product/component row."""

    base = record.campaign_number or record.record_id
    if not base:
        return None
    return _join_stable_key(
        base,
        record.make,
        record.model,
        record.model_year,
        record.component,
    )


def manufacturer_communication_stable_key(
    record: NormalizedManufacturerCommunication,
) -> str | None:
    """Return the practical stable key for a communication product/component row."""

    base = record.document_id or record.nhtsa_id
    if not base:
        return None
    return _join_stable_key(
        base,
        record.make,
        record.model,
        record.model_year,
        record.component,
    )


def clean_text(value: Any) -> str | None:
    """Strip and whitespace-normalize a raw text value."""

    if value is None:
        return None
    text = " ".join(str(value).strip().split())
    return text or None


def clean_upper(value: Any) -> str | None:
    """Strip, whitespace-normalize, and uppercase a raw text value."""

    text = clean_text(value)
    return text.upper() if text else None


def parse_nhtsa_date(value: Any) -> date | None:
    """Parse NHTSA YYYYMMDD dates when possible."""

    text = clean_text(value)
    if not text or text in {"0", "00000000", "99999999"}:
        return None
    if not re.fullmatch(r"\d{8}", text):
        return None
    try:
        return date(int(text[0:4]), int(text[4:6]), int(text[6:8]))
    except ValueError:
        return None


def parse_bool(value: Any) -> bool | None:
    """Parse common NHTSA boolean encodings."""

    text = clean_text(value)
    if text is None:
        return None
    normalized = text.upper()
    if normalized in {"Y", "YES", "TRUE", "T", "1"}:
        return True
    if normalized in {"N", "NO", "FALSE", "F", "0"}:
        return False
    return None


def parse_int(value: Any) -> int | None:
    """Parse an integer, returning null for blank or malformed values."""

    text = clean_text(value)
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def parse_model_year(value: Any) -> int | None:
    """Parse a model year, treating 9999 and malformed values as null."""

    parsed = parse_int(value)
    if parsed is None or parsed == 9999:
        return None
    if parsed < 1900 or parsed > 2100:
        return None
    return parsed


def parse_model_year_values(value: Any) -> tuple[int | None, ...]:
    """Parse one or more model years from compact CSV fields."""

    text = clean_text(value)
    if not text:
        return (None,)

    years: list[int] = []
    for part in re.split(r"[,;/\s]+", text):
        parsed = parse_model_year(part)
        if parsed is not None and parsed not in years:
            years.append(parsed)
    return tuple(years) if years else (None,)


def build_raw_record_json(row: RawRow, field_names: tuple[str, ...]) -> dict[str, Any]:
    """Preserve source context, raw values, and best-effort named columns."""

    columns = {
        field_name: row.values[index] if index < len(row.values) else None
        for index, field_name in enumerate(field_names)
    }
    raw_record: dict[str, Any] = {
        "source_name": row.source_name,
        "source_group": row.source_group,
        "source_path": row.source_path,
        "contained_filename": row.contained_filename,
        "row_number": row.row_number,
        "values": list(row.values),
        "columns": columns,
    }
    if row.header is not None:
        raw_record["header"] = list(row.header)
    if len(row.values) > len(field_names):
        raw_record["extra_values"] = list(row.values[len(field_names) :])
    return raw_record


def record_to_json_dict(record: Any) -> dict[str, Any]:
    """Serialize a normalized dataclass to a JSONL-ready dictionary."""

    if not is_dataclass(record):
        raise TypeError(f"Expected dataclass record, got {type(record)!r}")
    return {field.name: _json_ready(getattr(record, field.name)) for field in fields(record)}


def complaint_from_json_dict(data: dict[str, Any]) -> NormalizedComplaint:
    """Load a normalized complaint from a JSON dictionary."""

    return NormalizedComplaint(
        odi_number=data.get("odi_number"),
        manufacturer_name=data.get("manufacturer_name"),
        make=data.get("make"),
        model=data.get("model"),
        model_year=data.get("model_year"),
        component=data.get("component"),
        summary=data.get("summary"),
        crash=data.get("crash"),
        fire=data.get("fire"),
        injury=data.get("injury"),
        death=data.get("death"),
        date_received=parse_iso_date(data.get("date_received")),
        raw_record_json=data.get("raw_record_json") or {},
    )


def recall_from_json_dict(data: dict[str, Any]) -> NormalizedRecall:
    """Load a normalized recall from a JSON dictionary."""

    return NormalizedRecall(
        record_id=data.get("record_id"),
        campaign_number=data.get("campaign_number"),
        make=data.get("make"),
        model=data.get("model"),
        model_year=data.get("model_year"),
        component=data.get("component"),
        manufacturer_name=data.get("manufacturer_name"),
        summary=data.get("summary"),
        consequence=data.get("consequence"),
        remedy=data.get("remedy"),
        notes=data.get("notes"),
        report_received_date=parse_iso_date(data.get("report_received_date")),
        raw_record_json=data.get("raw_record_json") or {},
    )


def manufacturer_communication_from_json_dict(
    data: dict[str, Any],
) -> NormalizedManufacturerCommunication:
    """Load a normalized manufacturer communication from a JSON dictionary."""

    return NormalizedManufacturerCommunication(
        nhtsa_id=data.get("nhtsa_id"),
        document_id=data.get("document_id"),
        make=data.get("make"),
        model=data.get("model"),
        model_year=data.get("model_year"),
        component=data.get("component"),
        communication_type=data.get("communication_type"),
        summary=data.get("summary"),
        date_added=parse_iso_date(data.get("date_added")),
        raw_record_json=data.get("raw_record_json") or {},
    )


def parse_iso_date(value: Any) -> date | None:
    """Parse ISO dates from local JSONL artifacts."""

    if isinstance(value, date):
        return value
    text = clean_text(value)
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def format_vehicle(model_year: int | None, make: str | None, model: str | None) -> str:
    """Format vehicle metadata for titles and search text."""

    parts: list[str] = []
    if model_year is not None:
        parts.append(str(model_year))
    if make:
        parts.append(make)
    if model:
        parts.append(model)
    return " ".join(parts) if parts else "UNKNOWN VEHICLE"


def _normalize_tsb_tsv_row(row: RawRow) -> NormalizedManufacturerCommunication | None:
    nhtsa_id = clean_text(_get(row.values, 0))
    document_id = clean_text(_get(row.values, 3))
    if not nhtsa_id and not document_id:
        return None

    return NormalizedManufacturerCommunication(
        nhtsa_id=nhtsa_id,
        document_id=document_id,
        make=clean_upper(_get(row.values, 7)),
        model=clean_upper(_get(row.values, 8)),
        model_year=parse_model_year(_get(row.values, 9)),
        component=clean_upper(_get(row.values, 10)),
        communication_type=clean_text(_get(row.values, 6)),
        summary=clean_text(_get(row.values, 13)),
        date_added=parse_nhtsa_date(_get(row.values, 2)),
        raw_record_json=build_raw_record_json(row, TSB_TSV_FIELD_NAMES),
    )


def _normalize_tsb_csv_row(row: RawRow) -> tuple[NormalizedManufacturerCommunication, ...]:
    document_id = clean_text(_get(row.values, 0))
    if not document_id:
        return ()

    raw_record = build_raw_record_json(row, TSB_CSV_FIELD_NAMES)
    raw_record["source_format"] = "csv"
    records: list[NormalizedManufacturerCommunication] = []
    for model_year in parse_model_year_values(_get(row.values, 3)):
        record_raw = dict(raw_record)
        record_raw["expanded_model_year"] = model_year
        records.append(
            NormalizedManufacturerCommunication(
                nhtsa_id=None,
                document_id=document_id,
                make=clean_upper(_get(row.values, 1)),
                model=clean_upper(_get(row.values, 2)),
                model_year=model_year,
                component=None,
                communication_type=None,
                summary=clean_text(_get(row.values, 4)),
                date_added=None,
                raw_record_json=record_raw,
            )
        )
    return tuple(records)


def _get(values: tuple[str, ...], index: int) -> str | None:
    return values[index] if index < len(values) else None


def _bool_text(value: bool | None) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    return "unknown"


def _join_stable_key(*parts: object) -> str:
    return "|".join("" if part is None else str(part).strip() for part in parts)


def _source_row_metadata(raw_record_json: dict[str, Any]) -> dict[str, Any]:
    return {
        key: raw_record_json.get(key)
        for key in (
            "source_name",
            "source_group",
            "source_path",
            "contained_filename",
            "row_number",
        )
    }


def _json_ready(value: Any) -> Any:
    if isinstance(value, date):
        return value.isoformat()
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, dict):
        return {key: _json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(item) for item in value]
    return value
