"""Retrieve evidence documents from local pgvector storage."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from garagelens.cli import main as cli_main  # noqa: E402


def main() -> int:
    """Run the retrieve CLI command from the repository root."""

    return cli_main(["retrieve", *sys.argv[1:]])


if __name__ == "__main__":
    raise SystemExit(main())
