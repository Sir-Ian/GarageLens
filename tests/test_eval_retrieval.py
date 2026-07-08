from __future__ import annotations

from garagelens.evals.cases import SEED_EVAL_CASES
from garagelens.evals.retrieval import (
    RetrievalCoverageCaseResult,
    RetrievalCoverageEvalSummary,
    canonical_expected_sources,
    format_retrieval_source_coverage_eval,
)


def test_seed_retrieval_eval_pack_covers_requested_categories():
    categories = {case.category for case in SEED_EVAL_CASES}

    assert 10 <= len(SEED_EVAL_CASES) <= 15
    assert {
        "general buyer summary",
        "engine/powertrain complaints",
        "brake complaints",
        "electrical issues",
        "official recall lookup",
        "manufacturer communication lookup",
        "source-aware vs normal retrieval",
        "thin/no-evidence question",
    }.issubset(categories)


def test_canonical_expected_sources_accepts_legacy_eval_labels():
    assert canonical_expected_sources(("complaints", "recalls", "tsbs", "tsbs")) == (
        "complaint",
        "recall",
        "manufacturer_communication",
    )


def test_retrieval_source_coverage_eval_format_reports_missing_sources():
    summary = RetrievalCoverageEvalSummary(
        top_k=9,
        results=(
            RetrievalCoverageCaseResult(
                case_id="demo",
                category="general buyer summary",
                query="What should I know?",
                retrieval_run_id=42,
                top_k=9,
                expected_source_types=("complaint", "recall"),
                retrieved_counts={
                    "complaint": 3,
                    "recall": 0,
                    "manufacturer_communication": 2,
                },
                missing_source_types=("recall",),
                result_count=5,
            ),
        ),
    )

    output = format_retrieval_source_coverage_eval(summary)

    assert "failed: 1" in output
    assert "- demo: fail" in output
    assert "category: general buyer summary" in output
    assert "missing: recall" in output


def test_no_evidence_retrieval_case_passes_only_with_zero_results():
    passing = RetrievalCoverageCaseResult(
        case_id="thin",
        category="thin/no-evidence question",
        query="missing vehicle",
        retrieval_run_id=1,
        top_k=9,
        expected_source_types=(),
        retrieved_counts={
            "complaint": 0,
            "recall": 0,
            "manufacturer_communication": 0,
        },
        missing_source_types=(),
        result_count=0,
        expected_no_results=True,
    )
    failing = RetrievalCoverageCaseResult(
        case_id="thin",
        category="thin/no-evidence question",
        query="missing vehicle",
        retrieval_run_id=1,
        top_k=9,
        expected_source_types=(),
        retrieved_counts={
            "complaint": 1,
            "recall": 0,
            "manufacturer_communication": 0,
        },
        missing_source_types=(),
        result_count=1,
        expected_no_results=True,
    )

    assert passing.passed is True
    assert failing.passed is False
