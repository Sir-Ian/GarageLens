import pytest

from garagelens.data.normalize import build_vehicle_key, normalize_make, normalize_model


def test_vehicle_key_normalization_collapses_spacing_and_case():
    vehicle = build_vehicle_key("2021", " ford ", "Bronco  Sport")

    assert vehicle.model_year == 2021
    assert vehicle.make == "FORD"
    assert vehicle.model == "BRONCO SPORT"


def test_make_and_model_require_values():
    with pytest.raises(ValueError):
        normalize_make("   ")

    with pytest.raises(ValueError):
        normalize_model("")
