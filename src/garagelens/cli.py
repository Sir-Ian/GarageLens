"""Command-line interface for GarageLens."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from garagelens.config import get_settings
from garagelens.data.download import planned_downloads
from garagelens.data.extract import describe_raw_files


def _cmd_download_data(_args: argparse.Namespace) -> int:
    print("Planned public NHTSA downloads:")
    for source in planned_downloads():
        print(f"- {source.source_type.value}: {source.filename} ({source.description})")
    print()
    print(
        "Downloader implementation is intentionally not enabled yet. "
        "Next step: verify public file URLs, checksums, and raw_downloads persistence."
    )
    return 0


def _cmd_inspect_data(_args: argparse.Namespace) -> int:
    settings = get_settings()
    raw_files = describe_raw_files(settings.data_dir)

    if not raw_files:
        print(f"No raw data files found under {settings.raw_data_dir}.")
        print(
            "Run download-data after the downloader is implemented, or place files there manually."
        )
        return 0

    print("Raw data files:")
    for raw_file in raw_files:
        print(f"- {raw_file}")
    return 0


def _not_implemented(command_name: str, next_step: str) -> int:
    print(f"{command_name} is scaffolded but not implemented yet.")
    print(f"Next step: {next_step}")
    return 1


def _cmd_normalize_data(_args: argparse.Namespace) -> int:
    return _not_implemented(
        "normalize-data",
        "add source parsers and Alembic-backed normalized tables.",
    )


def _cmd_retrieve(_args: argparse.Namespace) -> int:
    return _not_implemented(
        "retrieve",
        "build RAG documents, local embeddings, and pgvector retrieval.",
    )


def _cmd_eval(_args: argparse.Namespace) -> int:
    return _not_implemented(
        "eval",
        "persist eval cases and compare retrieval or answer runs.",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the GarageLens CLI parser."""

    parser = argparse.ArgumentParser(
        prog="garagelens",
        description="Local-first RAG tooling for public vehicle safety data.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    commands = {
        "download-data": _cmd_download_data,
        "inspect-data": _cmd_inspect_data,
        "normalize-data": _cmd_normalize_data,
        "retrieve": _cmd_retrieve,
        "eval": _cmd_eval,
    }

    for name, handler in commands.items():
        command_parser = subparsers.add_parser(name)
        command_parser.set_defaults(handler=handler)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the GarageLens CLI."""

    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
