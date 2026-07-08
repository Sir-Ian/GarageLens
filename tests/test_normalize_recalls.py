from __future__ import annotations

from garagelens.data.normalize import (
    build_recall_rag_document,
    normalize_recall_row,
    recall_stable_key,
)
from garagelens.data.raw_readers import RawRow


def _recall_row(values: list[str]) -> RawRow:
    return RawRow(
        source_name="recalls-fixture",
        source_group="recalls",
        source_path="fixture.zip",
        contained_filename="FLAT_RCL.txt",
        row_number=7,
        values=tuple(values),
    )


def test_recall_normalization_cleans_fields_and_preserves_raw_record():
    values = [""] * 29
    values[0] = "81716"
    values[1] = "23V123000"
    values[2] = " ford "
    values[3] = " Bronco   Sport "
    values[4] = "2021"
    values[6] = " power train "
    values[7] = "Ford Motor Company"
    values[15] = "20230506"
    values[19] = " Defect   summary. "
    values[20] = " Consequence summary. "
    values[21] = " Remedy summary. "
    values[22] = " Notes summary. "

    record = normalize_recall_row(_recall_row(values))

    assert record is not None
    assert record.record_id == "81716"
    assert record.campaign_number == "23V123000"
    assert record.make == "FORD"
    assert record.model == "BRONCO SPORT"
    assert record.model_year == 2021
    assert record.component == "POWER TRAIN"
    assert record.summary == "Defect summary."
    assert record.consequence == "Consequence summary."
    assert record.remedy == "Remedy summary."
    assert record.notes == "Notes summary."
    assert record.report_received_date.isoformat() == "2023-05-06"
    assert record.raw_record_json["columns"]["CAMPNO"] == "23V123000"


def test_recall_stable_key_and_rag_document_shape():
    values = [""] * 29
    values[0] = "81716"
    values[1] = "23V123000"
    values[2] = "FORD"
    values[3] = "BRONCO SPORT"
    values[4] = "2021"
    values[6] = "POWER TRAIN"
    values[15] = "20230506"
    values[19] = "Transmission may fail."
    values[20] = "Loss of motive power."
    values[21] = "Dealers will inspect."
    values[22] = "Owner notification planned."
    record = normalize_recall_row(_recall_row(values))

    assert record is not None
    assert recall_stable_key(record) == "23V123000|FORD|BRONCO SPORT|2021|POWER TRAIN"

    document = build_recall_rag_document(record)

    assert document is not None
    assert document.source_type == "recall"
    assert document.title == "Recall: 2021 FORD BRONCO SPORT POWER TRAIN campaign 23V123000"
    assert "Source Type: NHTSA Recall" in document.search_text
    assert "Campaign Number: 23V123000" in document.search_text
    assert "Consequence:" in document.search_text
    assert document.source_date.isoformat() == "2023-05-06"


def test_recall_model_year_9999_becomes_null():
    values = [""] * 29
    values[0] = "81716"
    values[2] = "FORD"
    values[3] = "FOCUS"
    values[4] = "9999"

    record = normalize_recall_row(_recall_row(values))

    assert record is not None
    assert record.model_year is None


def test_recall_without_record_or_campaign_is_skipped():
    assert normalize_recall_row(_recall_row([""] * 29)) is None
