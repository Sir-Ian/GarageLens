"""Inspect downloaded NHTSA raw files without extracting ZIP contents."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from garagelens.data.download import format_inspection_report, inspect_nhtsa_raw_files  # noqa: E402


def main() -> int:
    """Print a grouped raw-file inspection report."""

    inspections = inspect_nhtsa_raw_files(project_root=REPO_ROOT)
    print(format_inspection_report(inspections))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
