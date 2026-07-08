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
from garagelens.data.load import (
    format_database_counts,
    format_load_summary,
    format_normalization_summary,
    get_database_counts,
    load_nhtsa_subset,
    normalize_nhtsa_data,
)
from garagelens.data.profile import (
    DEFAULT_PROFILE_PATH,
    format_profile_summary,
    profile_raw_nhtsa_data,
)
from garagelens.data.vehicle_filters import build_vehicle_filter
from garagelens.db.check import format_database_check, run_database_check
from garagelens.embeddings.local import format_embedding_info, inspect_embedding_configuration
from garagelens.llm.lmstudio import check_lmstudio, format_lmstudio_health


def _cmd_download_data(args: argparse.Namespace) -> int:
    summary = download_public_nhtsa_data(project_root=Path("."), force=args.force)
    print(format_download_summary(summary))
    return 0 if summary.ok else 1


def _cmd_inspect_data(_args: argparse.Namespace) -> int:
    inspections = inspect_nhtsa_raw_files(project_root=Path("."))
    print(format_inspection_report(inspections))
    return 0


def _cmd_profile_data(_args: argparse.Namespace) -> int:
    artifact = profile_raw_nhtsa_data(project_root=Path("."), artifact_path=DEFAULT_PROFILE_PATH)
    print(format_profile_summary(artifact, artifact_path=DEFAULT_PROFILE_PATH))
    return 0


def _cmd_db_check(_args: argparse.Namespace) -> int:
    result = run_database_check()
    print(format_database_check(result))
    return 0 if result.ok else 1


def _cmd_llm_check(_args: argparse.Namespace) -> int:
    health = check_lmstudio()
    print(format_lmstudio_health(health))
    return 0 if health.ok else 1


def _cmd_embedding_info(args: argparse.Namespace) -> int:
    info = inspect_embedding_configuration(load_model=args.load)
    print(format_embedding_info(info))
    return 0 if info.ok else 1


def _cmd_normalize_data(args: argparse.Namespace) -> int:
    summary = normalize_nhtsa_data(
        project_root=Path("."),
        full=args.full,
        limit_per_source=args.limit_per_source,
        vehicle_filter=_vehicle_filter_from_args(args),
    )
    print(format_normalization_summary(summary))
    return 0


def _cmd_load_subset(args: argparse.Namespace) -> int:
    summary = load_nhtsa_subset(
        project_root=Path("."),
        full=args.full,
        vehicle_filter=_vehicle_filter_from_args(args),
    )
    print(format_load_summary(summary))
    return 0


def _cmd_db_counts(args: argparse.Namespace) -> int:
    counts = get_database_counts(vehicle_filter=_vehicle_filter_from_args(args))
    print(format_database_counts(counts))
    return 0


def _cmd_retrieve(_args: argparse.Namespace) -> int:
    print("retrieve is scaffolded but not implemented yet.")
    print("Next step: add local embeddings and metadata-filtered pgvector retrieval.")
    return 1


def _cmd_eval(_args: argparse.Namespace) -> int:
    print("eval is scaffolded but not implemented yet.")
    print("Next step: persist eval cases and compare retrieval or answer runs.")
    return 1


def _vehicle_filter_from_args(args: argparse.Namespace):
    return build_vehicle_filter(
        make=getattr(args, "make", None),
        model=getattr(args, "model", None),
        model_year=getattr(args, "model_year", None),
    )


def _add_vehicle_filter_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--make", help="Filter records by normalized vehicle make.")
    parser.add_argument("--model", help="Filter records by normalized vehicle model.")
    parser.add_argument("--model-year", type=int, help="Filter records by vehicle model year.")


def _add_subset_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--full",
        action="store_true",
        help="Disable the default development allowlist and process all matching records.",
    )
    parser.add_argument(
        "--limit-per-source",
        type=int,
        help="Limit raw rows read from each source file for development/testing.",
    )
    _add_vehicle_filter_options(parser)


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

    profile_parser = subparsers.add_parser("profile-data")
    profile_parser.set_defaults(handler=_cmd_profile_data)

    db_check_parser = subparsers.add_parser("db-check")
    db_check_parser.set_defaults(handler=_cmd_db_check)

    llm_check_parser = subparsers.add_parser("llm-check")
    llm_check_parser.set_defaults(handler=_cmd_llm_check)

    embedding_info_parser = subparsers.add_parser("embedding-info")
    embedding_info_parser.add_argument(
        "--load",
        action="store_true",
        help="Actually load the local embedding model. This may download it if absent.",
    )
    embedding_info_parser.set_defaults(handler=_cmd_embedding_info)

    normalize_parser = subparsers.add_parser("normalize-data")
    _add_subset_options(normalize_parser)
    normalize_parser.set_defaults(handler=_cmd_normalize_data)

    load_subset_parser = subparsers.add_parser("load-subset")
    load_subset_parser.add_argument(
        "--full",
        action="store_true",
        help="Disable the default development allowlist and load all artifact records.",
    )
    _add_vehicle_filter_options(load_subset_parser)
    load_subset_parser.set_defaults(handler=_cmd_load_subset)

    db_counts_parser = subparsers.add_parser("db-counts")
    _add_vehicle_filter_options(db_counts_parser)
    db_counts_parser.set_defaults(handler=_cmd_db_counts)

    for name, handler in {"retrieve": _cmd_retrieve, "eval": _cmd_eval}.items():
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
