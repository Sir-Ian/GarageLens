"""Download official public NHTSA source files into data/raw/nhtsa."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from garagelens.data.download import (  # noqa: E402
    download_public_nhtsa_data,
    format_download_summary,
)


def main() -> int:
    """Run the NHTSA data downloader."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download files even when a non-empty local file already exists.",
    )
    args = parser.parse_args()

    summary = download_public_nhtsa_data(project_root=REPO_ROOT, force=args.force)
    print(format_download_summary(summary))
    return 0 if summary.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
