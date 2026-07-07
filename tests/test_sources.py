from pathlib import Path

from garagelens.data.sources import (
    NHTSA_API_PATTERNS,
    NHTSA_DOWNLOADS,
    NHTSASourceCategory,
    NHTSASourceType,
)


def test_nhtsa_source_inventory_contains_required_files():
    filenames = {source.filename for source in NHTSA_DOWNLOADS}

    assert "COMPLAINTS_RECEIVED_2020-2024.zip" in filenames
    assert "COMPLAINTS_RECEIVED_2025-2026.zip" in filenames
    assert "CMPL.txt" in filenames
    assert "FLAT_RCL_POST_2010.zip" in filenames
    assert "RCL.txt" in filenames
    assert "TSBS_RECEIVED_2020-2024.zip" in filenames
    assert "TSBS_RECEIVED_2025-2026.zip" in filenames
    assert "MFR_COMMS_RECEIVED_2020-2024.zip" in filenames
    assert "MFR_COMMS_RECEIVED_2025-2026.zip" in filenames
    assert "TSBS.txt" in filenames


def test_nhtsa_source_inventory_has_expected_categories():
    categories = {source.category for source in NHTSA_DOWNLOADS}

    assert categories == {
        NHTSASourceCategory.COMPLAINTS,
        NHTSASourceCategory.RECALLS,
        NHTSASourceCategory.TSBS,
    }


def test_nhtsa_source_destinations_are_project_raw_paths():
    paths = {source.filename: source.relative_path for source in NHTSA_DOWNLOADS}

    assert paths["CMPL.txt"] == Path("data/raw/nhtsa/complaints/CMPL.txt")
    assert paths["RCL.txt"] == Path("data/raw/nhtsa/recalls/RCL.txt")
    assert paths["TSBS.txt"] == Path("data/raw/nhtsa/tsbs/TSBS.txt")


def test_nhtsa_sources_include_required_metadata():
    for source in NHTSA_DOWNLOADS:
        assert source.name
        assert source.url.startswith("https://static.nhtsa.gov/")
        assert source.required is True
        assert source.description


def test_api_patterns_include_vehicle_lookup_endpoints():
    assert "complaintsByVehicle" in NHTSA_API_PATTERNS[NHTSASourceType.COMPLAINTS]
    assert "recallsByVehicle" in NHTSA_API_PATTERNS[NHTSASourceType.RECALLS]
