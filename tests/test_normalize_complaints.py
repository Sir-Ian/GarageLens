from __future__ import annotations

from garagelens.data.normalize import (
    build_complaint_rag_document,
    complaint_stable_key,
    normalize_complaint_row,
    parse_bool,
    parse_nhtsa_date,
)
from garagelens.data.raw_readers import RawRow


def _complaint_row(values: list[str]) -> RawRow:
    return RawRow(
        source_name="complaints-fixture",
        source_group="complaints",
        source_path="fixture.zip",
        contained_filename="COMPLAINTS.txt",
        row_number=1,
        values=tuple(values),
    )


def test_complaint_normalization_cleans_core_fields_and_preserves_raw_values():
    values = [""] * 51
    values[1] = " 11292384 "
    values[2] = "Ford Motor Company"
    values[3] = " ford "
    values[4] = " Bronco   Sport "
    values[5] = "2021"
    values[6] = "Y"
    values[8] = "No"
    values[9] = "1"
    values[10] = "0"
    values[11] = " engine "
    values[16] = "20230304"
    values[19] = " Engine   stalled\nwhile driving. "

    record = normalize_complaint_row(_complaint_row(values))

    assert record is not None
    assert record.odi_number == "11292384"
    assert record.make == "FORD"
    assert record.model == "BRONCO SPORT"
    assert record.model_year == 2021
    assert record.component == "ENGINE"
    assert record.summary == "Engine stalled while driving."
    assert record.crash is True
    assert record.fire is False
    assert record.injury == 1
    assert record.death == 0
    assert record.date_received.isoformat() == "2023-03-04"
    assert record.raw_record_json["values"][1] == " 11292384 "
    assert record.raw_record_json["columns"]["ODINO"] == " 11292384 "


def test_complaint_stable_key_and_rag_document_include_source_metadata():
    values = [""] * 51
    values[1] = "11292384"
    values[3] = "ford"
    values[4] = "bronco sport"
    values[5] = "2021"
    values[6] = "N"
    values[8] = "N"
    values[11] = "engine"
    values[16] = "20230304"
    values[19] = "The vehicle stalled."
    record = normalize_complaint_row(_complaint_row(values))

    assert record is not None
    assert complaint_stable_key(record) == "11292384|FORD|BRONCO SPORT|2021|ENGINE"

    document = build_complaint_rag_document(record)

    assert document is not None
    assert document.source_type == "complaint"
    assert document.source_id == "11292384|FORD|BRONCO SPORT|2021|ENGINE"
    assert document.title == "Complaint: 2021 FORD BRONCO SPORT ENGINE"
    assert "Source Type: Consumer Complaint" in document.search_text
    assert "Vehicle: 2021 FORD BRONCO SPORT" in document.search_text
    assert "Crash: false" in document.search_text
    assert document.risk_flags_json["fire"] is False


def test_complaint_normalization_handles_malformed_rows_without_crashing():
    record = normalize_complaint_row(_complaint_row(["cmplid", "112"]))

    assert record is not None
    assert record.odi_number == "112"
    assert record.make is None
    assert record.model_year is None
    assert record.raw_record_json["values"] == ["cmplid", "112"]
    assert record.raw_record_json["columns"]["MFR_NAME"] is None


def test_complaint_without_odi_number_is_skipped():
    assert normalize_complaint_row(_complaint_row(["cmplid", ""])) is None


def test_date_and_boolean_parsing_are_defensive():
    assert parse_nhtsa_date("20240131").isoformat() == "2024-01-31"
    assert parse_nhtsa_date("20241331") is None
    assert parse_nhtsa_date("") is None
    assert parse_bool("YES") is True
    assert parse_bool("0") is False
    assert parse_bool("maybe") is None
