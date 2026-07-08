"""Vehicle allowlist and filter helpers for controlled local NHTSA loading."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from garagelens.data.normalize import (
    VehicleKey,
    clean_upper,
    normalize_make,
    normalize_model,
    normalize_model_year,
)


class VehicleLike(Protocol):
    """Minimal vehicle fields shared by normalized source records."""

    make: str | None
    model: str | None
    model_year: int | None


@dataclass(frozen=True)
class VehicleFilter:
    """Optional vehicle metadata filter."""

    make: str | None = None
    model: str | None = None
    model_year: int | None = None

    @property
    def is_empty(self) -> bool:
        """Whether this filter has no constraints."""

        return self.make is None and self.model is None and self.model_year is None


DEFAULT_VEHICLE_ALLOWLIST: tuple[VehicleKey, ...] = (
    VehicleKey(2021, "FORD", "BRONCO SPORT"),
    VehicleKey(2017, "FORD", "FOCUS"),
    VehicleKey(2021, "TESLA", "MODEL Y"),
    VehicleKey(2018, "BMW", "X3"),
    VehicleKey(2018, "AUDI", "Q5"),
    VehicleKey(2022, "TOYOTA", "RAV4"),
    VehicleKey(2020, "HONDA", "CR-V"),
    VehicleKey(2019, "JEEP", "WRANGLER"),
    VehicleKey(2020, "HYUNDAI", "PALISADE"),
    VehicleKey(2020, "CHEVROLET", "SILVERADO"),
)


def build_vehicle_filter(
    *,
    make: str | None = None,
    model: str | None = None,
    model_year: int | str | None = None,
) -> VehicleFilter:
    """Build a normalized partial vehicle filter from CLI-style values."""

    return VehicleFilter(
        make=normalize_make(make) if make else None,
        model=normalize_model(model) if model else None,
        model_year=normalize_model_year(model_year) if model_year is not None else None,
    )


def matches_vehicle_filter(record: VehicleLike, vehicle_filter: VehicleFilter) -> bool:
    """Return whether a record satisfies a partial vehicle filter."""

    if vehicle_filter.make is not None and clean_upper(record.make) != vehicle_filter.make:
        return False
    if vehicle_filter.model is not None and clean_upper(record.model) != vehicle_filter.model:
        return False
    if vehicle_filter.model_year is not None and record.model_year != vehicle_filter.model_year:
        return False
    return True


def matches_allowlist(
    record: VehicleLike,
    allowlist: tuple[VehicleKey, ...] = DEFAULT_VEHICLE_ALLOWLIST,
) -> bool:
    """Return whether a record matches the default controlled vehicle allowlist."""

    return any(
        record.model_year == allowed.model_year
        and clean_upper(record.make) == allowed.make
        and clean_upper(record.model) == allowed.model
        for allowed in allowlist
    )


def should_include_record(
    record: VehicleLike,
    *,
    full: bool = False,
    vehicle_filter: VehicleFilter | None = None,
    allowlist: tuple[VehicleKey, ...] = DEFAULT_VEHICLE_ALLOWLIST,
) -> bool:
    """Apply the Step 3 safe-default selection policy."""

    selected_filter = vehicle_filter or VehicleFilter()
    if not selected_filter.is_empty:
        return matches_vehicle_filter(record, selected_filter)
    if full:
        return True
    return matches_allowlist(record, allowlist)


def format_allowlist(
    allowlist: tuple[VehicleKey, ...] = DEFAULT_VEHICLE_ALLOWLIST,
) -> str:
    """Format the default allowlist for docs or command output."""

    return "\n".join(
        f"- {vehicle.model_year} {vehicle.make} {vehicle.model}" for vehicle in allowlist
    )
