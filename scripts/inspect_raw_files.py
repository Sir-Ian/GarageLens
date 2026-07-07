"""Inspect raw GarageLens data files."""

from garagelens.config import get_settings
from garagelens.data.extract import describe_raw_files


def main() -> int:
    """Print local raw data files."""

    settings = get_settings()
    raw_files = describe_raw_files(settings.data_dir)
    if not raw_files:
        print(f"No raw data files found under {settings.raw_data_dir}.")
        return 0

    for raw_file in raw_files:
        print(raw_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
