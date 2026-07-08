from __future__ import annotations

import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from garagelens.data.profile import profile_group_for_source, profile_raw_nhtsa_data
from garagelens.data.sources import NHTSAFileSource, NHTSASourceCategory


def _source(
    *,
    name: str,
    filename: str,
    category: NHTSASourceCategory = NHTSASourceCategory.TSBS,
) -> NHTSAFileSource:
    return NHTSAFileSource(
        name=name,
        category=category,
        url=f"https://static.nhtsa.gov/{filename}",
        destination_dir=Path("data/raw/nhtsa/test"),
        filename=filename,
        required=True,
        description="Fixture source.",
    )


def test_profile_group_for_source_maps_expected_raw_files():
    assert (
        profile_group_for_source(
            _source(
                name="complaints",
                filename="COMPLAINTS_RECEIVED_2020-2024.zip",
                category=NHTSASourceCategory.COMPLAINTS,
            )
        )
        == "complaints"
    )
    assert (
        profile_group_for_source(
            _source(
                name="recalls",
                filename="FLAT_RCL_POST_2010.zip",
                category=NHTSASourceCategory.RECALLS,
            )
        )
        == "recalls"
    )
    assert (
        profile_group_for_source(_source(name="mfr", filename="MFR_COMMS_RECEIVED_2020-2024.zip"))
        == "tsbs_csv"
    )
    assert (
        profile_group_for_source(_source(name="tsb", filename="TSBS_RECEIVED_2020-2024.zip"))
        == "tsbs_tsv"
    )
    assert (
        profile_group_for_source(_source(name="dict", filename="TSBS.txt")) == "data_dictionaries"
    )


def test_profile_raw_data_writes_grouped_artifact_from_fixture_zips(tmp_path):
    complaint_source = _source(
        name="complaints-2020-2024",
        filename="COMPLAINTS_RECEIVED_2020-2024.zip",
        category=NHTSASourceCategory.COMPLAINTS,
    )
    csv_source = _source(
        name="manufacturer-communications-2020-2024",
        filename="MFR_COMMS_RECEIVED_2020-2024.zip",
    )
    dictionary_source = _source(name="complaints-data-dictionary", filename="CMPL.txt")

    complaint_path = tmp_path / complaint_source.relative_path
    csv_path = tmp_path / csv_source.relative_path
    dictionary_path = tmp_path / dictionary_source.relative_path
    complaint_path.parent.mkdir(parents=True)

    with zipfile.ZipFile(complaint_path, "w") as archive:
        archive.writestr(
            "COMPLAINTS_RECEIVED_2020-2024.txt",
            "1\t1001\tFORD\tFOCUS\n2\t1002\tFORD\tBRONCO\n3\t1003\tFORD\n",
        )
    with zipfile.ZipFile(csv_path, "w") as archive:
        archive.writestr(
            "MFR_COMMS_RECEIVED_2020-2024.csv",
            "NHTSA ID Number,TSB/Document ID,Make,Model,Summary\n"
            "123,ABC-1,FORD,FOCUS,Shift concern\n",
        )
    dictionary_path.write_text(
        "FIELDS:\n1       CMPLID            CHAR(9)\n2       ODINO             CHAR(9)\n",
        encoding="utf-8",
    )

    artifact_path = Path("data/artifacts/raw_profile.json")
    artifact = profile_raw_nhtsa_data(
        project_root=tmp_path,
        artifact_path=artifact_path,
        sources=(complaint_source, csv_source, dictionary_source),
        generated_at=datetime(2026, 7, 7, tzinfo=UTC),
    )

    output = json.loads((tmp_path / artifact_path).read_text(encoding="utf-8"))

    assert artifact.generated_at == "2026-07-07T00:00:00+00:00"
    assert output["groups"]["complaints"]["total_rows"] == 3
    complaint_profile = output["groups"]["complaints"]["files"][0]
    assert complaint_profile["delimiter"] == "tab"
    assert complaint_profile["contained_filename"] == "COMPLAINTS_RECEIVED_2020-2024.txt"
    assert complaint_profile["max_column_count"] == 4
    assert complaint_profile["min_column_count"] == 3
    assert complaint_profile["warnings"]

    csv_profile = output["groups"]["tsbs_csv"]["files"][0]
    assert csv_profile["delimiter"] == "comma"
    assert csv_profile["header"] == [
        "NHTSA ID Number",
        "TSB/Document ID",
        "Make",
        "Model",
        "Summary",
    ]
    assert csv_profile["row_count"] == 1

    dictionary_profile = output["groups"]["data_dictionaries"]["files"][0]
    assert dictionary_profile["dictionary_field_count"] == 2
