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
from garagelens.demo import format_demo_workflow, run_demo_workflow
from garagelens.embeddings.local import format_embedding_info, inspect_embedding_configuration
from garagelens.embeddings.service import format_embedding_check, run_embedding_check
from garagelens.evals.answer import format_answer_eval_summary, run_answer_eval
from garagelens.evals.retrieval import (
    format_retrieval_source_coverage_eval,
    run_retrieval_source_coverage_eval,
)
from garagelens.llm.lmstudio import check_lmstudio, format_lmstudio_health
from garagelens.rag.answer import AnswerRequest, format_answer_summary, generate_answer
from garagelens.rag.embed import (
    EmbeddingJobOptions,
    format_embedding_counts,
    format_embedding_job_summary,
    get_embedding_counts,
    run_embedding_job,
)
from garagelens.rag.retrieval import (
    SOURCE_AWARE_RETRIEVAL_STRATEGY,
    RetrievalFilters,
    RetrievalQuery,
    format_retrieval_summary,
    retrieve_documents,
    validate_retrieval_strategy,
)

DEMO_VEHICLE_MAKE = "FORD"
DEMO_VEHICLE_MODEL = "BRONCO SPORT"
DEMO_VEHICLE_MODEL_YEAR = 2021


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


def _cmd_embedding_check(_args: argparse.Namespace) -> int:
    result = run_embedding_check()
    print(format_embedding_check(result))
    return 0 if result.ok else 1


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


def _cmd_embed_documents(args: argparse.Namespace) -> int:
    summary = run_embedding_job(options=_embedding_options_from_args(args))
    print(format_embedding_job_summary(summary))
    return 0 if summary.failed_count == 0 else 1


def _cmd_embed_demo_vehicle(args: argparse.Namespace) -> int:
    summary = run_embedding_job(
        options=EmbeddingJobOptions(
            vehicle_filter=build_vehicle_filter(
                make=DEMO_VEHICLE_MAKE,
                model=DEMO_VEHICLE_MODEL,
                model_year=DEMO_VEHICLE_MODEL_YEAR,
            ),
            force=args.force,
            batch_size=args.batch_size,
        )
    )
    print(
        f"Demo vehicle embedding: "
        f"{DEMO_VEHICLE_MODEL_YEAR} {DEMO_VEHICLE_MAKE} {DEMO_VEHICLE_MODEL}"
    )
    print(format_embedding_job_summary(summary))
    return 0 if summary.failed_count == 0 else 1


def _cmd_embedding_counts(_args: argparse.Namespace) -> int:
    counts = get_embedding_counts()
    print(format_embedding_counts(counts))
    return 0


def _cmd_retrieve(args: argparse.Namespace) -> int:
    summary = retrieve_documents(
        RetrievalQuery(
            query=args.query,
            filters=RetrievalFilters(
                vehicle_filter=_vehicle_filter_from_args(args),
                component=args.component,
                source_type=args.source_type,
            ),
            top_k=args.top_k,
            source_strategy=_retrieval_strategy_from_args(args),
        )
    )
    print(format_retrieval_summary(summary))
    return 0


def _cmd_answer(args: argparse.Namespace) -> int:
    summary = generate_answer(
        AnswerRequest(
            query=args.query,
            vehicle_filter=_vehicle_filter_from_args(args),
            component=args.component,
            source_type=args.source_type,
            top_k=args.top_k,
            source_strategy=_retrieval_strategy_from_args(args),
        )
    )
    print(format_answer_summary(summary))
    return 0 if summary.citation_audit.ok else 1


def _cmd_eval_retrieval(args: argparse.Namespace) -> int:
    case_ids = _eval_case_ids_from_args(args)
    summary = run_retrieval_source_coverage_eval(top_k=args.top_k, case_ids=case_ids)
    print(format_retrieval_source_coverage_eval(summary))
    return 0 if summary.ok else 1


def _cmd_eval_answer(args: argparse.Namespace) -> int:
    summary = run_answer_eval(top_k=args.top_k)
    print(format_answer_eval_summary(summary))
    return 0 if summary.ok else 1


def _cmd_eval(args: argparse.Namespace) -> int:
    return _cmd_eval_retrieval(args)


def _cmd_demo(_args: argparse.Namespace) -> int:
    summary = run_demo_workflow()
    print(format_demo_workflow(summary))
    return 0 if summary.ok else 1


def _eval_case_ids_from_args(args: argparse.Namespace) -> tuple[str, ...]:
    if args.all_cases:
        return ()
    if args.case_id:
        return tuple(args.case_id)
    return ()


def _retrieval_strategy_from_args(args: argparse.Namespace) -> str:
    return validate_retrieval_strategy(
        getattr(args, "retrieval_mode", SOURCE_AWARE_RETRIEVAL_STRATEGY)
    )


def _vehicle_filter_from_args(args: argparse.Namespace):
    return build_vehicle_filter(
        make=getattr(args, "make", None),
        model=getattr(args, "model", None),
        model_year=getattr(args, "model_year", None),
    )


def _embedding_options_from_args(args: argparse.Namespace) -> EmbeddingJobOptions:
    return EmbeddingJobOptions(
        vehicle_filter=_vehicle_filter_from_args(args),
        source_type=args.source_type,
        component=args.component,
        limit=args.limit,
        force=args.force,
        batch_size=args.batch_size,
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


def _add_rag_filter_options(parser: argparse.ArgumentParser) -> None:
    _add_vehicle_filter_options(parser)
    parser.add_argument("--component", help="Filter by normalized component.")
    parser.add_argument(
        "--source-type",
        choices=("complaint", "recall", "manufacturer_communication"),
        help="Filter by RAG document source type.",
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

    embedding_check_parser = subparsers.add_parser("embedding-check")
    embedding_check_parser.set_defaults(handler=_cmd_embedding_check)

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

    embed_parser = subparsers.add_parser("embed-documents")
    _add_rag_filter_options(embed_parser)
    embed_parser.add_argument(
        "--limit",
        type=int,
        help="Maximum documents to embed. Defaults to 500 when no filters are supplied.",
    )
    embed_parser.add_argument(
        "--batch-size",
        type=int,
        default=16,
        help="Number of documents per LM Studio embeddings request.",
    )
    embed_parser.add_argument(
        "--force",
        action="store_true",
        help="Re-embed selected documents for the configured embedding model.",
    )
    embed_parser.set_defaults(handler=_cmd_embed_documents)

    embed_demo_parser = subparsers.add_parser("embed-demo-vehicle")
    embed_demo_parser.add_argument(
        "--batch-size",
        type=int,
        default=16,
        help="Number of documents per LM Studio embeddings request.",
    )
    embed_demo_parser.add_argument(
        "--force",
        action="store_true",
        help="Re-embed all demo-vehicle documents for the configured embedding model.",
    )
    embed_demo_parser.set_defaults(handler=_cmd_embed_demo_vehicle)

    embedding_counts_parser = subparsers.add_parser("embedding-counts")
    embedding_counts_parser.set_defaults(handler=_cmd_embedding_counts)

    retrieve_parser = subparsers.add_parser("retrieve")
    _add_rag_filter_options(retrieve_parser)
    retrieve_parser.add_argument(
        "--query",
        required=True,
        help="Query text to retrieve evidence for.",
    )
    retrieve_parser.add_argument(
        "--top-k",
        type=int,
        default=10,
        help="Number of results to return.",
    )
    _add_retrieval_mode_option(retrieve_parser)
    retrieve_parser.set_defaults(handler=_cmd_retrieve)

    answer_parser = subparsers.add_parser("answer")
    _add_rag_filter_options(answer_parser)
    answer_parser.add_argument(
        "--query",
        required=True,
        help="Question to answer from retrieved evidence.",
    )
    answer_parser.add_argument(
        "--top-k",
        type=int,
        default=8,
        help="Number of retrieved documents to ground the answer.",
    )
    _add_retrieval_mode_option(answer_parser)
    answer_parser.set_defaults(handler=_cmd_answer)

    eval_parser = subparsers.add_parser("eval")
    _add_eval_retrieval_options(eval_parser)
    eval_parser.set_defaults(handler=_cmd_eval)

    eval_retrieval_parser = subparsers.add_parser("eval-retrieval")
    _add_eval_retrieval_options(eval_retrieval_parser)
    eval_retrieval_parser.set_defaults(handler=_cmd_eval_retrieval)

    eval_answer_parser = subparsers.add_parser("eval-answer")
    eval_answer_parser.add_argument(
        "--top-k",
        type=int,
        default=9,
        help="Total retrieval budget to distribute across source types.",
    )
    eval_answer_parser.set_defaults(handler=_cmd_eval_answer)

    demo_parser = subparsers.add_parser("demo")
    demo_parser.set_defaults(handler=_cmd_demo)

    return parser


def _add_retrieval_mode_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--retrieval-mode",
        choices=("source-aware", "normal"),
        default="source-aware",
        help="Use source-aware budgets or one normal global nearest-neighbor pool.",
    )


def _add_eval_retrieval_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--top-k",
        type=int,
        default=9,
        help="Total retrieval budget to distribute across source types.",
    )
    parser.add_argument(
        "--case-id",
        action="append",
        help="Run one eval case by case_id. Defaults to the demo Bronco Sport case.",
    )
    parser.add_argument(
        "--all-cases",
        action="store_true",
        help="Run every seed retrieval eval case. This is the default when no case is selected.",
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run the GarageLens CLI."""

    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
