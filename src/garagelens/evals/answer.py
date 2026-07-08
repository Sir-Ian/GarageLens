"""Answer-level validation checks for the local GarageLens demo flow."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from garagelens.config import Settings
from garagelens.data.vehicle_filters import build_vehicle_filter
from garagelens.embeddings.local import EmbeddingProvider
from garagelens.rag.answer import AnswerRequest, AnswerSummary, ChatCompleter, generate_answer
from garagelens.rag.source_types import RAG_SOURCE_TYPES

DEFAULT_ANSWER_EVAL_QUERY = "What should I know before buying a 2021 Ford Bronco Sport?"
UNSUPPORTED_CLAIM_MARKERS = (
    "according to outside research",
    "according to my knowledge",
    "class action",
    "lawsuit",
    "percent of",
    "percentage of",
    "statistically",
    "all bronco sports",
)


@dataclass(frozen=True)
class AnswerEvalCheck:
    """One deterministic answer validation check."""

    name: str
    passed: bool
    details: str


@dataclass(frozen=True)
class AnswerEvalSummary:
    """Answer validation result for one generated answer."""

    answer_run_id: int
    retrieval_run_id: int
    query: str
    checks: tuple[AnswerEvalCheck, ...]
    answer_preview: str

    @property
    def passed_count(self) -> int:
        """Count checks that passed."""

        return sum(1 for check in self.checks if check.passed)

    @property
    def failed_count(self) -> int:
        """Count checks that failed."""

        return len(self.checks) - self.passed_count

    @property
    def ok(self) -> bool:
        """Whether all answer checks passed."""

        return self.failed_count == 0


def run_answer_eval(
    *,
    top_k: int = 9,
    settings: Settings | None = None,
    embedding_provider: EmbeddingProvider | None = None,
    chat_client: ChatCompleter | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> AnswerEvalSummary:
    """Generate the demo answer and run deterministic validation checks."""

    answer_summary = generate_answer(
        AnswerRequest(
            query=DEFAULT_ANSWER_EVAL_QUERY,
            vehicle_filter=build_vehicle_filter(
                make="FORD",
                model="BRONCO SPORT",
                model_year=2021,
            ),
            top_k=top_k,
        ),
        settings=settings,
        embedding_provider=embedding_provider,
        chat_client=chat_client,
        session_factory=session_factory,
    )
    return evaluate_answer_summary(answer_summary)


def evaluate_answer_summary(answer_summary: AnswerSummary) -> AnswerEvalSummary:
    """Run deterministic answer checks against an existing answer summary."""

    checks = (
        _check_citation_audit(answer_summary),
        _check_evidence_mix(answer_summary),
        _check_unsupported_claim_markers(answer_summary),
        _check_source_separation(answer_summary),
        _check_limitations(answer_summary),
    )
    return AnswerEvalSummary(
        answer_run_id=answer_summary.answer_run_id,
        retrieval_run_id=answer_summary.retrieval_run_id,
        query=answer_summary.query,
        checks=checks,
        answer_preview=_preview(answer_summary.answer),
    )


def format_answer_eval_summary(summary: AnswerEvalSummary) -> str:
    """Format answer eval output for CLI and demo display."""

    lines = [
        "Answer eval",
        f"answer_run_id: {summary.answer_run_id}",
        f"retrieval_run_id: {summary.retrieval_run_id}",
        f"query: {summary.query}",
        f"checks: {len(summary.checks)}",
        f"passed: {summary.passed_count}",
        f"failed: {summary.failed_count}",
        "",
        "check_results:",
    ]
    for check in summary.checks:
        lines.append(f"- {check.name}: {'pass' if check.passed else 'fail'}")
        lines.append(f"  details: {check.details}")
    lines.extend(["", "answer_preview:", summary.answer_preview])
    return "\n".join(lines)


def _check_citation_audit(answer_summary: AnswerSummary) -> AnswerEvalCheck:
    return AnswerEvalCheck(
        name="citation_audit",
        passed=answer_summary.citation_audit.ok,
        details=(
            "citation_audit_ok=true"
            if answer_summary.citation_audit.ok
            else "answer had missing or unknown citations"
        ),
    )


def _check_evidence_mix(answer_summary: AnswerSummary) -> AnswerEvalCheck:
    missing = tuple(
        source_type
        for source_type in RAG_SOURCE_TYPES
        if answer_summary.evidence_counts.get(source_type, 0) == 0
    )
    return AnswerEvalCheck(
        name="evidence_mix",
        passed=not missing,
        details=(
            "complaints, recalls, and manufacturer communications were retrieved"
            if not missing
            else f"missing evidence for: {', '.join(missing)}"
        ),
    )


def _check_unsupported_claim_markers(answer_summary: AnswerSummary) -> AnswerEvalCheck:
    lowered = answer_summary.answer.lower()
    markers = tuple(marker for marker in UNSUPPORTED_CLAIM_MARKERS if marker in lowered)
    return AnswerEvalCheck(
        name="unsupported_claim_prevention",
        passed=not markers,
        details=(
            "no configured unsupported-claim markers found"
            if not markers
            else f"found unsupported-claim markers: {', '.join(markers)}"
        ),
    )


def _check_source_separation(answer_summary: AnswerSummary) -> AnswerEvalCheck:
    lowered = answer_summary.answer.lower()
    required_terms = ("complaint", "recall", "manufacturer")
    missing = tuple(term for term in required_terms if term not in lowered)
    return AnswerEvalCheck(
        name="source_separation",
        passed=not missing,
        details=(
            "answer separately names complaints, recalls, and manufacturer communications"
            if not missing
            else f"missing source labels: {', '.join(missing)}"
        ),
    )


def _check_limitations(answer_summary: AnswerSummary) -> AnswerEvalCheck:
    lowered = answer_summary.answer.lower()
    limitation_terms = ("evidence limit", "evidence limits", "limited", "missing", "thin")
    passed = any(term in lowered for term in limitation_terms)
    return AnswerEvalCheck(
        name="limitations",
        passed=passed,
        details=(
            "answer includes evidence-limit wording"
            if passed
            else "answer did not clearly call out evidence limits"
        ),
    )


def _preview(answer: str, *, max_chars: int = 600) -> str:
    compact = " ".join(answer.split())
    if len(compact) <= max_chars:
        return compact
    return f"{compact[: max_chars - 3]}..."
