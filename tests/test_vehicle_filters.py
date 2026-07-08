from __future__ import annotations

from dataclasses import dataclass

from garagelens.data.vehicle_filters import (
    DEFAULT_VEHICLE_ALLOWLIST,
    build_vehicle_filter,
    format_allowlist,
    matches_allowlist,
    matches_vehicle_filter,
    should_include_record,
)


@dataclass(frozen=True)
class _VehicleRecord:
    model_year: int | None
    make: str | None
    model: str | None


def test_default_allowlist_matches_controlled_development_vehicles():
    record = _VehicleRecord(2021, " ford ", " Bronco   Sport ")

    assert matches_allowlist(record)
    assert len(DEFAULT_VEHICLE_ALLOWLIST) == 10
    assert "2021 FORD BRONCO SPORT" in format_allowlist()


def test_vehicle_filter_supports_partial_filters():
    vehicle_filter = build_vehicle_filter(make="ford")

    assert matches_vehicle_filter(_VehicleRecord(2017, "FORD", "FOCUS"), vehicle_filter)
    assert matches_vehicle_filter(
        _VehicleRecord(2021, "FORD", "BRONCO SPORT"),
        vehicle_filter,
    )
    assert not matches_vehicle_filter(_VehicleRecord(2021, "TESLA", "MODEL Y"), vehicle_filter)


def test_safe_default_uses_allowlist_unless_full_or_custom_filter_is_set():
    allowlisted = _VehicleRecord(2021, "FORD", "BRONCO SPORT")
    other = _VehicleRecord(2024, "FORD", "MUSTANG")

    assert should_include_record(allowlisted)
    assert not should_include_record(other)
    assert should_include_record(other, full=True)
    assert should_include_record(other, vehicle_filter=build_vehicle_filter(make="FORD"))
    assert not should_include_record(
        allowlisted,
        vehicle_filter=build_vehicle_filter(make="TESLA"),
    )
