"""Download planning utilities for public NHTSA data."""

from garagelens.data.sources import NHTSA_DOWNLOADS, NHTSAFileSource, NHTSASourceType


def planned_downloads(source_type: NHTSASourceType | None = None) -> tuple[NHTSAFileSource, ...]:
    """Return the source files currently planned for download.

    The actual network downloader will be added after the raw file URLs and checksum
    strategy are verified.
    """

    if source_type is None:
        return NHTSA_DOWNLOADS

    return tuple(source for source in NHTSA_DOWNLOADS if source.source_type == source_type)


def download_public_nhtsa_data(*, dry_run: bool = True) -> tuple[NHTSAFileSource, ...]:
    """Placeholder for the future public NHTSA downloader."""

    if dry_run:
        return planned_downloads()

    raise NotImplementedError(
        "NHTSA downloading is not implemented yet. Add verified public file URLs, "
        "checksums, and raw_downloads persistence before enabling network writes."
    )
