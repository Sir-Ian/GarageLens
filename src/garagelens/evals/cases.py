"""Seed evaluation case definitions."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class EvalCase:
    """A retrieval or answer evaluation case."""

    case_id: str
    question: str
    expected_source_types: tuple[str, ...]
    notes: str
    category: str = "general"
    metadata: dict[str, str] = field(default_factory=dict)


SEED_EVAL_CASES: tuple[EvalCase, ...] = (
    EvalCase(
        case_id="used_car_bronco_sport_2021",
        question="What should I know before buying a 2021 Ford Bronco Sport?",
        expected_source_types=("complaint", "recall", "manufacturer_communication"),
        notes="Should summarize complaints separately from official recall evidence.",
        category="general buyer summary",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_engine_power_loss",
        question="Are there engine stalling or loss of power issues on the 2021 Bronco Sport?",
        expected_source_types=("complaint", "recall", "manufacturer_communication"),
        notes="Should retrieve owner symptom reports plus official and service evidence.",
        category="engine/powertrain complaints",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_powertrain_hesitation",
        question="What powertrain hesitation or shifting complaints exist for the Bronco Sport?",
        expected_source_types=("complaint",),
        notes="Should find owner complaint narratives about powertrain symptoms.",
        category="engine/powertrain complaints",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_brake_complaints",
        question="What brake complaints have owners reported for the 2021 Bronco Sport?",
        expected_source_types=("complaint",),
        notes="Should retrieve owner complaint evidence for braking symptoms.",
        category="brake complaints",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_brake_official_sources",
        question="Are there official recall or service records related to Bronco Sport brakes?",
        expected_source_types=("recall", "manufacturer_communication"),
        notes=(
            "Should include official source families when asking about service "
            "or recall records."
        ),
        category="brake complaints",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_electrical_issues",
        question="What electrical system issues appear for the 2021 Bronco Sport?",
        expected_source_types=("complaint", "manufacturer_communication"),
        notes="Should surface owner reports and manufacturer communications for electrical issues.",
        category="electrical issues",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_battery_electrical",
        question="Are battery or electrical warnings discussed for the Bronco Sport?",
        expected_source_types=("complaint", "manufacturer_communication"),
        notes="Should retrieve evidence from electrical complaints and service bulletins.",
        category="electrical issues",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_official_recall_lookup",
        question="List official recalls for the 2021 Ford Bronco Sport.",
        expected_source_types=("recall",),
        notes="Should retrieve NHTSA recall records.",
        category="official recall lookup",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_fuel_pump_recall",
        question="Is there a fuel delivery module or fuel pump recall for the Bronco Sport?",
        expected_source_types=("recall",),
        notes="Should find official recall evidence tied to fuel pressure or stalling.",
        category="official recall lookup",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_manufacturer_communications",
        question=(
            "What manufacturer communications or service bulletins mention "
            "Bronco Sport power?"
        ),
        expected_source_types=("manufacturer_communication",),
        notes="Should retrieve manufacturer communication records.",
        category="manufacturer communication lookup",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_transmission_service_bulletin",
        question="Are there transmission or 8F35 service bulletins for the Bronco Sport?",
        expected_source_types=("manufacturer_communication",),
        notes=(
            "Should retrieve manufacturer communication evidence for transmission "
            "service topics."
        ),
        category="manufacturer communication lookup",
        metadata={"make": "FORD", "model": "BRONCO SPORT", "model_year": "2021"},
    ),
    EvalCase(
        case_id="bronco_source_aware_vs_normal",
        question="What should I know about engine stalling and loss of power?",
        expected_source_types=("complaint", "recall", "manufacturer_communication"),
        notes="Compares source-aware retrieval against one global nearest-neighbor pool.",
        category="source-aware vs normal retrieval",
        metadata={
            "make": "FORD",
            "model": "BRONCO SPORT",
            "model_year": "2021",
            "compare_normal": "true",
        },
    ),
    EvalCase(
        case_id="thin_no_evidence_flying_car",
        question="Does the 1901 Acme Flying Car have Bronco Sport recall evidence?",
        expected_source_types=(),
        notes="Should return no evidence when the vehicle filter has no matching local rows.",
        category="thin/no-evidence question",
        metadata={
            "make": "ACME",
            "model": "FLYING CAR",
            "model_year": "1901",
            "expect_no_results": "true",
        },
    ),
)
