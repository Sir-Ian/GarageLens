from garagelens.data.sources import NHTSA_API_PATTERNS, NHTSA_DOWNLOADS, NHTSASourceType


def test_nhtsa_source_inventory_contains_required_files():
    filenames = {source.filename for source in NHTSA_DOWNLOADS}

    assert "COMPLAINTS_RECEIVED_2020-2024.zip" in filenames
    assert "COMPLAINTS_RECEIVED_2025-2026.zip" in filenames
    assert "CMPL.txt" in filenames
    assert "FLAT_RCL_POST_2010.zip" in filenames
    assert "RCL.txt" in filenames
    assert "TSBS_RECEIVED_2020-2024.zip" in filenames
    assert "TSBS_RECEIVED_2025-2026.zip" in filenames
    assert "TSBS.txt" in filenames


def test_api_patterns_include_vehicle_lookup_endpoints():
    assert "complaintsByVehicle" in NHTSA_API_PATTERNS[NHTSASourceType.COMPLAINTS]
    assert "recallsByVehicle" in NHTSA_API_PATTERNS[NHTSASourceType.RECALLS]
