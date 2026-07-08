"""Small retrieval evaluations for source coverage."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from garagelens.config import Settings
from garagelens.data.vehicle_filters import build_vehicle_filter
from garagelens.embeddings.local import EmbeddingProvider
from garagelens.evals.cases import SEED_EVAL_CASES, EvalCase
from garagelens.rag.retrieval import (
    NORMAL_RETRIEVAL_STRATEGY,
    SOURCE_AWARE_RETRIEVAL_STRATEGY,
    RetrievalFilters,
    RetrievalQuery,
    RetrievedDocument,
    retrieve_documents,
)
from garagelens.rag.source_types import RAG_SOURCE_TYPES, canonical_source_type


@dataclass(frozen=True)
class RetrievalCoverageCaseResult:
    """Source-coverage result for one retrieval eval case."""

    case_id: str
    category: str
    query: str
    retrieval_run_id: int
    top_k: int
    expected_source_types: tuple[str, ...]
    retrieved_counts: dict[str, int]
    missing_source_types: tuple[str, ...]
    result_count: int
    expected_no_results: bool = False
    normal_retrieval_run_id: int | None = None
    normal_retrieved_counts: dict[str, int] | None = None
    normal_result_count: int | None = None

    @property
    def passed(self) -> bool:
        """Whether the case met its source-coverage expectation."""

        if self.expected_no_results:
            return self.result_count == 0
        return not self.missing_source_types


@dataclass(frozen=True)
class RetrievalCoverageEvalSummary:
    """Source-coverage retrieval eval summary."""

    top_k: int
    results: tuple[RetrievalCoverageCaseResult, ...]

    @property
    def passed_count(self) -> int:
        """Count eval cases with all expected source types present."""

        return sum(1 for result in self.results if result.passed)

    @property
    def failed_count(self) -> int:
        """Count eval cases missing at least one expected source type."""

        return len(self.results) - self.passed_count

    @property
    def ok(self) -> bool:
        """Whether every retrieval coverage case passed."""

        return self.failed_count == 0


def run_retrieval_source_coverage_eval(
    *,
    top_k: int = 9,
    case_ids: tuple[str, ...] = (),
    settings: Settings | None = None,
    provider: EmbeddingProvider | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> RetrievalCoverageEvalSummary:
    """Run seed retrieval cases and check expected source-type coverage."""

    selected_cases = tuple(
        case for case in SEED_EVAL_CASES if not case_ids or case.case_id in case_ids
    )
    results: list[RetrievalCoverageCaseResult] = []
    for case in selected_cases:
        retrieval_summary = retrieve_documents(
            RetrievalQuery(
                query=case.question,
                filters=_retrieval_filters_for_case(case),
                top_k=top_k,
                source_strategy=SOURCE_AWARE_RETRIEVAL_STRATEGY,
            ),
            settings=settings,
            provider=provider,
            session_factory=session_factory,
        )
        retrieved_counts = count_results_by_source_type(retrieval_summary.results)
        expected = canonical_expected_sources(case.expected_source_types)
        missing = tuple(
            source_type for source_type in expected if retrieved_counts[source_type] == 0
        )
        normal_retrieval_run_id: int | None = None
        normal_retrieved_counts: dict[str, int] | None = None
        normal_result_count: int | None = None
        if _bool_metadata(case, "compare_normal"):
            normal_summary = retrieve_documents(
                RetrievalQuery(
                    query=case.question,
                    filters=_retrieval_filters_for_case(case),
                    top_k=top_k,
                    source_strategy=NORMAL_RETRIEVAL_STRATEGY,
                ),
                settings=settings,
                provider=provider,
                session_factory=session_factory,
            )
            normal_retrieval_run_id = normal_summary.retrieval_run_id
            normal_retrieved_counts = count_results_by_source_type(normal_summary.results)
            normal_result_count = len(normal_summary.results)
        results.append(
            RetrievalCoverageCaseResult(
                case_id=case.case_id,
                category=case.category,
                query=case.question,
                retrieval_run_id=retrieval_summary.retrieval_run_id,
                top_k=top_k,
                expected_source_types=expected,
                retrieved_counts=retrieved_counts,
                missing_source_types=missing,
                result_count=len(retrieval_summary.results),
                expected_no_results=_bool_metadata(case, "expect_no_results"),
                normal_retrieval_run_id=normal_retrieval_run_id,
                normal_retrieved_counts=normal_retrieved_counts,
                normal_result_count=normal_result_count,
            )
        )
    return RetrievalCoverageEvalSummary(top_k=top_k, results=tuple(results))


def canonical_expected_sources(source_types: tuple[str, ...]) -> tuple[str, ...]:
    """Return expected source types in canonical storage form."""

    return tuple(dict.fromkeys(canonical_source_type(source_type) for source_type in source_types))


def count_results_by_source_type(results: tuple[RetrievedDocument, ...]) -> dict[str, int]:
    """Count retrieved documents by source type."""

    counts = Counter(result.source_type for result in results)
    return {source_type: counts.get(source_type, 0) for source_type in RAG_SOURCE_TYPES}


def format_retrieval_source_coverage_eval(summary: RetrievalCoverageEvalSummary) -> str:
    """Format retrieval source-coverage eval output."""

    lines = [
        "Retrieval source coverage eval",
        f"top_k: {summary.top_k}",
        f"cases: {len(summary.results)}",
        f"passed: {summary.passed_count}",
        f"failed: {summary.failed_count}",
        "",
        "case_results:",
    ]
    if not summary.results:
        lines.append("- none")
        return "\n".join(lines)

    for result in summary.results:
        lines.extend(
            [
                f"- {result.case_id}: {'pass' if result.passed else 'fail'}",
                f"  category: {result.category}",
                f"  retrieval_run_id: {result.retrieval_run_id}",
                f"  expected: {_format_expected_sources(result.expected_source_types)}",
                f"  result_count: {result.result_count}",
                f"  retrieved: {_format_counts(result.retrieved_counts)}",
            ]
        )
        if result.expected_no_results:
            lines.append("  expected_no_results: true")
        if result.missing_source_types:
            lines.append(f"  missing: {', '.join(result.missing_source_types)}")
        if result.normal_retrieved_counts is not None:
            lines.extend(
                [
                    f"  normal_retrieval_run_id: {result.normal_retrieval_run_id}",
                    f"  normal_result_count: {result.normal_result_count}",
                    f"  normal_retrieved: {_format_counts(result.normal_retrieved_counts)}",
                ]
            )
    return "\n".join(lines)


def _retrieval_filters_for_case(case: EvalCase) -> RetrievalFilters:
    return RetrievalFilters(
        vehicle_filter=_vehicle_filter_for_case(case),
        component=case.metadata.get("component"),
        source_type=case.metadata.get("source_type"),
    )


def _vehicle_filter_for_case(case: EvalCase):
    metadata = case.metadata
    model_year = metadata.get("model_year")
    return build_vehicle_filter(
        make=metadata.get("make"),
        model=metadata.get("model"),
        model_year=int(model_year) if model_year is not None else None,
    )


def _format_counts(counts: dict[str, int]) -> str:
    return ", ".join(
        f"{source_type}={counts.get(source_type, 0)}" for source_type in RAG_SOURCE_TYPES
    )


def _format_expected_sources(expected_source_types: tuple[str, ...]) -> str:
    return ", ".join(expected_source_types) if expected_source_types else "none"


def _bool_metadata(case: EvalCase, key: str) -> bool:
    return case.metadata.get(key, "").strip().lower() in {"1", "true", "yes"}
