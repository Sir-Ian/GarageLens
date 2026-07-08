"""Check local Postgres/pgvector readiness for GarageLens."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from garagelens.db.check import format_database_check, run_database_check  # noqa: E402


def main() -> int:
    """Run database readiness checks."""

    result = run_database_check()
    print(format_database_check(result))
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
