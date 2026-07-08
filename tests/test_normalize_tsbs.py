from __future__ import annotations

import zipfile
from pathlib import Path

from garagelens.data.normalize import (
    build_manufacturer_communication_rag_document,
    manufacturer_communication_stable_key,
    normalize_manufacturer_communication_row,
)
from garagelens.data.raw_readers import RawRow, RawWarningCollector, iter_nhtsa_source_rows
from garagelens.data.sources import NHTSAFileSource, NHTSASourceCategory


def _tsb_row(values: list[str], source_group: str = "tsbs_tsv") -> RawRow:
    return RawRow(
        source_name="tsbs-fixture",
        source_group=source_group,
        source_path="fixture.zip",
        contained_filename="TSBS.txt",
        row_number=3,
        values=tuple(values),
    )


def test_tsb_tsv_normalization_uses_richer_flat_file_fields():
    values = [""] * 14
    values[0] = "10074303"
    values[2] = "20240102"
    values[3] = "23-NA-058"
    values[6] = "Service Bulletin / Repair Instructions"
    values[7] = " ford "
    values[8] = " Bronco   Sport "
    values[9] = "2021"
    values[10] = " electrical system "
    values[13] = " Harness   inspection procedure. "

    records = normalize_manufacturer_communication_row(_tsb_row(values))

    assert len(records) == 1
    record = records[0]
    assert record.nhtsa_id == "10074303"
    assert record.document_id == "23-NA-058"
    assert record.make == "FORD"
    assert record.model == "BRONCO SPORT"
    assert record.model_year == 2021
    assert record.component == "ELECTRICAL SYSTEM"
    assert record.communication_type == "Service Bulletin / Repair Instructions"
    assert record.summary == "Harness inspection procedure."
    assert record.date_added.isoformat() == "2024-01-02"


def test_tsb_csv_rows_expand_multiple_model_years_and_preserve_raw_values():
    records = normalize_manufacturer_communication_row(
        _tsb_row(
            [
                "10074312",
                "FORD",
                "BRONCO SPORT",
                "2021,2022",
                "Diagnostic tips for a warning light.",
            ],
            source_group="tsbs_csv",
        )
    )

    assert [record.model_year for record in records] == [2021, 2022]
    assert {record.document_id for record in records} == {"10074312"}
    assert all(record.component is None for record in records)
    assert records[0].raw_record_json["source_format"] == "csv"
    assert records[0].raw_record_json["expanded_model_year"] == 2021


def test_tsb_stable_key_and_rag_document_shape():
    values = [""] * 14
    values[0] = "10074303"
    values[2] = "20240102"
    values[3] = "23-NA-058"
    values[6] = "Service Bulletin"
    values[7] = "FORD"
    values[8] = "BRONCO SPORT"
    values[9] = "2021"
    values[10] = "ELECTRICAL"
    values[13] = "Inspect the electrical harness."
    record = normalize_manufacturer_communication_row(_tsb_row(values))[0]

    assert (
        manufacturer_communication_stable_key(record)
        == "23-NA-058|FORD|BRONCO SPORT|2021|ELECTRICAL"
    )

    document = build_manufacturer_communication_rag_document(record)

    assert document is not None
    assert document.source_type == "manufacturer_communication"
    assert document.title == "Manufacturer Communication: 2021 FORD BRONCO SPORT ELECTRICAL"
    assert "Source Type: Manufacturer Communication / TSB" in document.search_text
    assert "Communication Type: Service Bulletin" in document.search_text
    assert "Date Added: 2024-01-02" in document.search_text


def test_raw_reader_continues_after_malformed_row_and_counts_warning(tmp_path: Path):
    source = NHTSAFileSource(
        name="tsbs-fixture",
        category=NHTSASourceCategory.TSBS,
        url="https://static.nhtsa.gov/TSBS_RECEIVED_2020-2024.zip",
        destination_dir=Path("data/raw/nhtsa/tsbs"),
        filename="TSBS_RECEIVED_2020-2024.zip",
        required=True,
        description="Fixture TSB source.",
    )
    zip_path = tmp_path / source.relative_path
    zip_path.parent.mkdir(parents=True)
    valid_row = "\t".join(str(index) for index in range(14))
    malformed_row = "too\tfew\tcolumns"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("TSBS_RECEIVED_2020-2024.txt", f"{valid_row}\n{malformed_row}\n")

    warnings = RawWarningCollector()
    rows = list(iter_nhtsa_source_rows(source, project_root=tmp_path, warnings=warnings))

    assert len(rows) == 2
    assert rows[0].values == tuple(str(index) for index in range(14))
    assert rows[1].values == ("too", "few", "columns")
    assert warnings.count == 1
    assert warnings.details[0].message == "Unexpected column count."
