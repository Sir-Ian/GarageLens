from __future__ import annotations

from garagelens.evals.retrieval import (
    RetrievalCoverageCaseResult,
    RetrievalCoverageEvalSummary,
    canonical_expected_sources,
    format_retrieval_source_coverage_eval,
)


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
            ),
        ),
    )

    output = format_retrieval_source_coverage_eval(summary)

    assert "failed: 1" in output
    assert "- demo: fail" in output
    assert "missing: recall" in output
