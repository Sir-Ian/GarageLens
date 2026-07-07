"""NHTSA source inventory for GarageLens."""

from dataclasses import dataclass
from enum import StrEnum


class NHTSASourceType(StrEnum):
    """Supported NHTSA source families."""

    COMPLAINTS = "complaints"
    RECALLS = "recalls"
    TSBS = "tsbs"


@dataclass(frozen=True)
class NHTSAFileSource:
    """A downloadable public NHTSA source file planned for ingestion."""

    source_type: NHTSASourceType
    filename: str
    description: str


NHTSA_DOWNLOADS: tuple[NHTSAFileSource, ...] = (
    NHTSAFileSource(
        source_type=NHTSASourceType.COMPLAINTS,
        filename="COMPLAINTS_RECEIVED_2020-2024.zip",
        description="Owner complaint files for recent model years and report dates.",
    ),
    NHTSAFileSource(
        source_type=NHTSASourceType.COMPLAINTS,
        filename="COMPLAINTS_RECEIVED_2025-2026.zip",
        description="Owner complaint files for the newest reporting window.",
    ),
    NHTSAFileSource(
        source_type=NHTSASourceType.COMPLAINTS,
        filename="CMPL.txt",
        description="NHTSA complaints flat-file export.",
    ),
    NHTSAFileSource(
        source_type=NHTSASourceType.RECALLS,
        filename="FLAT_RCL_POST_2010.zip",
        description="Recall flat-file export for post-2010 campaigns.",
    ),
    NHTSAFileSource(
        source_type=NHTSASourceType.RECALLS,
        filename="RCL.txt",
        description="NHTSA recall flat-file export.",
    ),
    NHTSAFileSource(
        source_type=NHTSASourceType.TSBS,
        filename="TSBS_RECEIVED_2020-2024.zip",
        description="Manufacturer communications received from 2020 through 2024.",
    ),
    NHTSAFileSource(
        source_type=NHTSASourceType.TSBS,
        filename="TSBS_RECEIVED_2025-2026.zip",
        description="Manufacturer communications received in the newest reporting window.",
    ),
    NHTSAFileSource(
        source_type=NHTSASourceType.TSBS,
        filename="TSBS.txt",
        description="NHTSA manufacturer communications flat-file export.",
    ),
)

NHTSA_API_PATTERNS: dict[NHTSASourceType, str] = {
    NHTSASourceType.COMPLAINTS: (
        "https://api.nhtsa.gov/complaints/complaintsByVehicle"
        "?make={MAKE}&model={MODEL}&modelYear={MODEL_YR}"
    ),
    NHTSASourceType.RECALLS: (
        "https://api.nhtsa.gov/recalls/recallsByVehicle"
        "?make={MAKE}&model={MODEL}&modelYear={MODEL_YR}"
    ),
}


def sources_by_type(source_type: NHTSASourceType) -> tuple[NHTSAFileSource, ...]:
    """Return planned source files for one NHTSA source family."""

    return tuple(source for source in NHTSA_DOWNLOADS if source.source_type == source_type)
