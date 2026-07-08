"""Load normalized NHTSA subset artifacts into local Postgres."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from garagelens.cli import main as cli_main  # noqa: E402


def main() -> int:
    """Run the load-subset CLI command from the repository root."""

    return cli_main(["load-subset", *sys.argv[1:]])


if __name__ == "__main__":
    raise SystemExit(main())
