"""End-to-end local demo workflow for the Bronco Sport validation pack."""

from __future__ import annotations

import time
from dataclasses import dataclass

from garagelens.data.vehicle_filters import build_vehicle_filter
from garagelens.db.check import DatabaseCheck, format_database_check, run_database_check
from garagelens.evals.answer import (
    AnswerEvalSummary,
    evaluate_answer_summary,
    format_answer_eval_summary,
)
from garagelens.evals.retrieval import (
    RetrievalCoverageEvalSummary,
    format_retrieval_source_coverage_eval,
    run_retrieval_source_coverage_eval,
)
from garagelens.rag.answer import (
    AnswerRequest,
    AnswerSummary,
    format_answer_summary,
    generate_answer,
)
from garagelens.rag.embed import EmbeddingCounts, format_embedding_counts, get_embedding_counts
from garagelens.rag.retrieval import (
    RetrievalFilters,
    RetrievalQuery,
    RetrievalSummary,
    format_retrieval_summary,
    retrieve_documents,
)

DEMO_QUERY = "engine stalling and loss of power"
DEMO_TOP_K = 9


@dataclass(frozen=True)
class DemoWorkflowSummary:
    """Summary for the local Bronco Sport demo workflow."""

    db_check: DatabaseCheck
    embedding_counts: EmbeddingCounts | None
    retrieval_summary: RetrievalSummary | None
    answer_summary: AnswerSummary | None
    retrieval_eval: RetrievalCoverageEvalSummary | None
    answer_eval: AnswerEvalSummary | None
    runtime_seconds: float

    @property
    def ok(self) -> bool:
        """Whether the demo workflow passed all local gates."""

        return (
            self.db_check.ok
            and self.embedding_counts is not None
            and self.retrieval_summary is not None
            and self.answer_summary is not None
            and self.answer_summary.citation_audit.ok
            and self.retrieval_eval is not None
            and self.retrieval_eval.ok
            and self.answer_eval is not None
            and self.answer_eval.ok
        )


def run_demo_workflow() -> DemoWorkflowSummary:
    """Run the full local Bronco Sport validation and demo flow."""

    started_at = time.monotonic()
    db_check = run_database_check()
    if not db_check.ok:
        return DemoWorkflowSummary(
            db_check=db_check,
            embedding_counts=None,
            retrieval_summary=None,
            answer_summary=None,
            retrieval_eval=None,
            answer_eval=None,
            runtime_seconds=time.monotonic() - started_at,
        )

    embedding_counts = get_embedding_counts()
    retrieval_summary = retrieve_documents(
        RetrievalQuery(
            query=DEMO_QUERY,
            filters=RetrievalFilters(vehicle_filter=_demo_vehicle_filter()),
            top_k=DEMO_TOP_K,
        )
    )
    answer_summary = generate_answer(
        AnswerRequest(
            query=DEMO_QUERY,
            vehicle_filter=_demo_vehicle_filter(),
            top_k=DEMO_TOP_K,
        )
    )
    retrieval_eval = run_retrieval_source_coverage_eval(top_k=DEMO_TOP_K)
    answer_eval = evaluate_answer_summary(answer_summary)
    return DemoWorkflowSummary(
        db_check=db_check,
        embedding_counts=embedding_counts,
        retrieval_summary=retrieval_summary,
        answer_summary=answer_summary,
        retrieval_eval=retrieval_eval,
        answer_eval=answer_eval,
        runtime_seconds=time.monotonic() - started_at,
    )


def format_demo_workflow(summary: DemoWorkflowSummary) -> str:
    """Format the full demo workflow output."""

    sections = [
        "GarageLens Bronco Sport demo workflow",
        f"runtime_seconds: {summary.runtime_seconds:.2f}",
        f"status: {'pass' if summary.ok else 'fail'}",
        "",
        "== DB check ==",
        format_database_check(summary.db_check),
    ]
    if summary.embedding_counts is not None:
        sections.extend(
            ["", "== Embedding coverage ==", format_embedding_counts(summary.embedding_counts)]
        )
    if summary.retrieval_summary is not None:
        sections.extend(
            ["", "== Balanced retrieval ==", format_retrieval_summary(summary.retrieval_summary)]
        )
    if summary.answer_summary is not None:
        sections.extend(
            ["", "== Balanced answer ==", format_answer_summary(summary.answer_summary)]
        )
    if summary.retrieval_eval is not None:
        sections.extend(
            [
                "",
                "== Retrieval eval ==",
                format_retrieval_source_coverage_eval(summary.retrieval_eval),
            ]
        )
    if summary.answer_eval is not None:
        sections.extend(["", "== Answer eval ==", format_answer_eval_summary(summary.answer_eval)])
    return "\n".join(sections)


def _demo_vehicle_filter():
    return build_vehicle_filter(make="FORD", model="BRONCO SPORT", model_year=2021)
