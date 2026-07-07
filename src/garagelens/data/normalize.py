"""Normalization helpers for vehicle metadata."""

from dataclasses import dataclass


@dataclass(frozen=True)
class VehicleKey:
    """Canonical vehicle identity used for joins and retrieval filters."""

    model_year: int
    make: str
    model: str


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
