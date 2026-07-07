"""Raw file inspection helpers."""

from pathlib import Path

IGNORED_FILENAMES = {".DS_Store", ".gitkeep"}


def inspect_raw_directory(data_dir: Path) -> list[Path]:
    """Return raw files found under the configured data directory."""

    raw_dir = data_dir / "raw"
    if not raw_dir.exists():
        return []

    return sorted(
        path for path in raw_dir.rglob("*") if path.is_file() and path.name not in IGNORED_FILENAMES
    )


def describe_raw_files(data_dir: Path) -> list[str]:
    """Return display-friendly raw file descriptions."""

    return [str(path.relative_to(data_dir)) for path in inspect_raw_directory(data_dir)]
