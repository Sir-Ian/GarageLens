"""Evaluation scoring placeholders."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RetrievalScore:
    """Simple retrieval score container for future eval implementations."""

    case_id: str
    top_k: int
    relevant_count: int

    @property
    def precision_at_k(self) -> float:
        """Return precision at k for manually labeled retrieval results."""

        if self.top_k <= 0:
            return 0.0
        return self.relevant_count / self.top_k
