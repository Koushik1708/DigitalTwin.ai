"""Explicit domain invariant verification rules for DigitalTwin.ai."""

from typing import Any
from domain.events import QualityEvent, TelemetryEvent
from domain.state import StationState, ObservedState, InferredState
from domain.intelligence import Prediction, CauseHypothesis, Confidence, Recommendation


class DomainInvariantError(ValueError):
    """Raised when a fundamental domain invariant is violated."""
    pass


def assert_ground_truth_isolation(input_object: Any) -> None:
    """INVARIANT 1 & 10: Ground truth objects must NEVER be passed as inputs to inference logic."""
    if hasattr(input_object, "is_ground_truth") or getattr(input_object, "provenance", None) == "SIMULATION_GROUND":
        raise DomainInvariantError(
            "INVARIANT VIOLATION: Ground truth state object leaked into predictive/twin state engine!"
        )


def assert_observed_vs_inferred_separated(station_state: StationState) -> None:
    """INVARIANT 2 & 8: Observed state must remain strictly distinct from Inferred state."""
    if not isinstance(station_state.observed_state, ObservedState):
        raise DomainInvariantError("INVARIANT VIOLATION: Observed state must be an instance of ObservedState.")
    if not isinstance(station_state.inferred_state, InferredState):
        raise DomainInvariantError("INVARIANT VIOLATION: Inferred state must be an instance of InferredState.")
    if station_state.observed_state is station_state.inferred_state:
        raise DomainInvariantError("INVARIANT VIOLATION: Observed and Inferred state objects must not be identical.")


def assert_quality_detection_vs_origin(quality_event: QualityEvent, hypothesis: CauseHypothesis) -> None:
    """INVARIANT 3: Detection station must NOT automatically equal probable origin station."""
    # A hypothesis must provide reasoned justification even if candidate origin equals detection station
    if hypothesis.candidate_origin_station_id == quality_event.detection_station_id and hypothesis.rank == 1:
        if len(hypothesis.evidence_ids) == 0:
            raise DomainInvariantError(
                "INVARIANT VIOLATION: Origin station cannot default to detection station without supporting evidence IDs!"
            )


def assert_evidence_referenceable(prediction_or_hypothesis: Any) -> None:
    """INVARIANT 4: All predictions and hypotheses MUST reference at least one machine-readable evidence ID."""
    evidence_ids = getattr(prediction_or_hypothesis, "evidence_ids", None)
    if not evidence_ids or len(evidence_ids) == 0:
        raise DomainInvariantError(
            f"INVARIANT VIOLATION: {type(prediction_or_hypothesis).__name__} must reference at least one evidence ID!"
        )


def assert_confidence_probability_distinction(confidence: Confidence, probability: float) -> None:
    """INVARIANT 5: Confidence object must not be confused with a raw probability float."""
    if not isinstance(confidence, Confidence):
        raise DomainInvariantError("INVARIANT VIOLATION: Confidence must be a multi-factor Confidence instance.")
    if not (0.0 <= probability <= 1.0):
        raise DomainInvariantError("INVARIANT VIOLATION: Probability must be a float between 0.0 and 1.0.")


def assert_recommendation_non_autonomous(recommendation: Recommendation) -> None:
    """INVARIANT 9: Recommendations are decision-support outputs, not automated control signals."""
    if "EXECUTE_LINE_STOP" in recommendation.action:
        raise DomainInvariantError(
            "INVARIANT VIOLATION: DigitalTwin.ai recommendations cannot issue autonomous PLC line stop commands."
        )
