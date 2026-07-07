"""NHTSA source inventory for GarageLens."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class NHTSASourceCategory(StrEnum):
    """Supported NHTSA source families."""

    COMPLAINTS = "complaints"
    RECALLS = "recalls"
    TSBS = "tsbs"


NHTSASourceType = NHTSASourceCategory


@dataclass(frozen=True)
class NHTSAFileSource:
    """A downloadable public NHTSA source file."""

    name: str
    category: NHTSASourceCategory
    url: str
    destination_dir: Path
    filename: str
    required: bool
    description: str

    @property
    def source_type(self) -> NHTSASourceCategory:
        """Backward-compatible alias for earlier scaffold code."""

        return self.category

    @property
    def relative_path(self) -> Path:
        """Project-relative local destination for this source."""

        return self.destination_dir / self.filename


COMPLAINTS_DIR = Path("data/raw/nhtsa/complaints")
RECALLS_DIR = Path("data/raw/nhtsa/recalls")
TSBS_DIR = Path("data/raw/nhtsa/tsbs")


NHTSA_DOWNLOADS: tuple[NHTSAFileSource, ...] = (
    NHTSAFileSource(
        name="complaints-2020-2024",
        category=NHTSASourceCategory.COMPLAINTS,
        url="https://static.nhtsa.gov/odi/ffdd/cmpl/COMPLAINTS_RECEIVED_2020-2024.zip",
        destination_dir=COMPLAINTS_DIR,
        filename="COMPLAINTS_RECEIVED_2020-2024.zip",
        required=True,
        description="Owner complaint ZIP files for the 2020-2024 reporting window.",
    ),
    NHTSAFileSource(
        name="complaints-2025-2026",
        category=NHTSASourceCategory.COMPLAINTS,
        url="https://static.nhtsa.gov/odi/ffdd/cmpl/COMPLAINTS_RECEIVED_2025-2026.zip",
        destination_dir=COMPLAINTS_DIR,
        filename="COMPLAINTS_RECEIVED_2025-2026.zip",
        required=True,
        description="Owner complaint ZIP files for the 2025-2026 reporting window.",
    ),
    NHTSAFileSource(
        name="complaints-data-dictionary",
        category=NHTSASourceCategory.COMPLAINTS,
        url="https://static.nhtsa.gov/odi/ffdd/cmpl/CMPL.txt",
        destination_dir=COMPLAINTS_DIR,
        filename="CMPL.txt",
        required=True,
        description="Data dictionary for NHTSA complaint flat files.",
    ),
    NHTSAFileSource(
        name="recalls-post-2010",
        category=NHTSASourceCategory.RECALLS,
        url="https://static.nhtsa.gov/odi/ffdd/rcl/FLAT_RCL_POST_2010.zip",
        destination_dir=RECALLS_DIR,
        filename="FLAT_RCL_POST_2010.zip",
        required=True,
        description="Recall ZIP export for post-2010 campaigns.",
    ),
    NHTSAFileSource(
        name="recalls-data-dictionary",
        category=NHTSASourceCategory.RECALLS,
        url="https://static.nhtsa.gov/odi/ffdd/rcl/RCL.txt",
        destination_dir=RECALLS_DIR,
        filename="RCL.txt",
        required=True,
        description="Data dictionary for NHTSA recall flat files.",
    ),
    NHTSAFileSource(
        name="manufacturer-communications-2020-2024",
        category=NHTSASourceCategory.TSBS,
        url="https://static.nhtsa.gov/odi/ffdd/tsbs/MFR_COMMS_RECEIVED_2020-2024.zip",
        destination_dir=TSBS_DIR,
        filename="MFR_COMMS_RECEIVED_2020-2024.zip",
        required=True,
        description="Manufacturer communications ZIP files for the 2020-2024 reporting window.",
    ),
    NHTSAFileSource(
        name="manufacturer-communications-2025-2026",
        category=NHTSASourceCategory.TSBS,
        url="https://static.nhtsa.gov/odi/ffdd/tsbs/MFR_COMMS_RECEIVED_2025-2026.zip",
        destination_dir=TSBS_DIR,
        filename="MFR_COMMS_RECEIVED_2025-2026.zip",
        required=True,
        description="Manufacturer communications ZIP files for the 2025-2026 reporting window.",
    ),
    NHTSAFileSource(
        name="tsbs-2020-2024",
        category=NHTSASourceCategory.TSBS,
        url="https://static.nhtsa.gov/odi/ffdd/tsbs/TSBS_RECEIVED_2020-2024.zip",
        destination_dir=TSBS_DIR,
        filename="TSBS_RECEIVED_2020-2024.zip",
        required=True,
        description="Technical service bulletin ZIP files for the 2020-2024 reporting window.",
    ),
    NHTSAFileSource(
        name="tsbs-2025-2026",
        category=NHTSASourceCategory.TSBS,
        url="https://static.nhtsa.gov/odi/ffdd/tsbs/TSBS_RECEIVED_2025-2026.zip",
        destination_dir=TSBS_DIR,
        filename="TSBS_RECEIVED_2025-2026.zip",
        required=True,
        description="Technical service bulletin ZIP files for the 2025-2026 reporting window.",
    ),
    NHTSAFileSource(
        name="tsbs-data-dictionary",
        category=NHTSASourceCategory.TSBS,
        url="https://static.nhtsa.gov/odi/ffdd/tsbs/TSBS.txt",
        destination_dir=TSBS_DIR,
        filename="TSBS.txt",
        required=True,
        description="Data dictionary for NHTSA manufacturer communications and TSB flat files.",
    ),
)

NHTSA_API_PATTERNS: dict[NHTSASourceCategory, str] = {
    NHTSASourceCategory.COMPLAINTS: (
        "https://api.nhtsa.gov/complaints/complaintsByVehicle"
        "?make={MAKE}&model={MODEL}&modelYear={MODEL_YR}"
    ),
    NHTSASourceCategory.RECALLS: (
        "https://api.nhtsa.gov/recalls/recallsByVehicle"
        "?make={MAKE}&model={MODEL}&modelYear={MODEL_YR}"
    ),
}


def sources_by_category(category: NHTSASourceCategory) -> tuple[NHTSAFileSource, ...]:
    """Return planned source files for one NHTSA source family."""

    return tuple(source for source in NHTSA_DOWNLOADS if source.category == category)


def sources_by_type(source_type: NHTSASourceCategory) -> tuple[NHTSAFileSource, ...]:
    """Backward-compatible alias for category-based source lookup."""

    return sources_by_category(source_type)
