"""Command-line interface for GarageLens."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from garagelens.data.download import (
    download_public_nhtsa_data,
    format_download_summary,
    format_inspection_report,
    inspect_nhtsa_raw_files,
)


def _cmd_download_data(args: argparse.Namespace) -> int:
    summary = download_public_nhtsa_data(project_root=Path("."), force=args.force)
    print(format_download_summary(summary))
    return 0 if summary.ok else 1


def _cmd_inspect_data(_args: argparse.Namespace) -> int:
    inspections = inspect_nhtsa_raw_files(project_root=Path("."))
    print(format_inspection_report(inspections))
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

    download_parser = subparsers.add_parser("download-data")
    download_parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download files even when a non-empty local file already exists.",
    )
    download_parser.set_defaults(handler=_cmd_download_data)

    inspect_parser = subparsers.add_parser("inspect-data")
    inspect_parser.set_defaults(handler=_cmd_inspect_data)

    commands = {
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
