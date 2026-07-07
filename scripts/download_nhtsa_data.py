"""Show planned NHTSA downloads.

This script intentionally performs no network calls yet.
"""

from garagelens.data.download import planned_downloads


def main() -> int:
    """Print planned public NHTSA source files."""

    for source in planned_downloads():
        print(f"{source.source_type.value}\t{source.filename}\t{source.description}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
