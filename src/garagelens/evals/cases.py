"""Seed evaluation case definitions."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class EvalCase:
    """A retrieval or answer evaluation case."""

    case_id: str
    question: str
    expected_source_types: tuple[str, ...]
    notes: str
    metadata: dict[str, str] = field(default_factory=dict)


SEED_EVAL_CASES: tuple[EvalCase, ...] = (
    EvalCase(
        case_id="used_car_bronco_sport_2021",
        question="What should I know before buying a 2021 Ford Bronco Sport?",
        expected_source_types=("complaint", "recall", "manufacturer_communication"),
        notes="Should summarize complaints separately from official recall evidence.",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="focus_transmission_2017",
        question="What are common complaints for a 2017 Ford Focus transmission?",
        expected_source_types=("complaint",),
        notes="Should prioritize complaint narratives related to powertrain/transmission.",
        metadata={"make": "FORD", "model": "FOCUS", "model_year": "2017"},
    ),
)
