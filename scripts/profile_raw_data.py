"""Profile downloaded NHTSA raw files and write data/artifacts/raw_profile.json."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from garagelens.data.profile import (  # noqa: E402
    DEFAULT_PROFILE_PATH,
    format_profile_summary,
    profile_raw_nhtsa_data,
)


def main() -> int:
    """Run the raw data profiler."""

    artifact = profile_raw_nhtsa_data(project_root=REPO_ROOT, artifact_path=DEFAULT_PROFILE_PATH)
    print(format_profile_summary(artifact, artifact_path=DEFAULT_PROFILE_PATH))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
