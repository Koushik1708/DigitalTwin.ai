"""Domain intelligence contracts for DigitalTwin.ai.

Enforces distinctions:
- Evidence is machine-referenceable.
- Confidence is a multi-factor object distinct from Probability.
- Prediction vs CauseHypothesis vs Recommendation vs Intervention vs Outcome.
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict

from domain.enums import (
    EvidenceType,
    ConfidenceLevel,
    PredictionType,
    RecommendationAction,
    UrgencyLevel,
    InterventionStatus,
)


class Evidence(BaseModel):
    """Machine-referenceable supporting evidence item."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_id: str
    evidence_type: EvidenceType
    source_reference: str
    timestamp: datetime
    metric_or_observation: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    explanation: Optional[str] = None


class Confidence(BaseModel):
    """Explicit multi-factor confidence meta-assessment.
    
    INVARIANT 5: Confidence is NOT a single random number or probability score.
    """
    model_config = ConfigDict(frozen=True, extra="forbid")

    score: float = Field(ge=0.0, le=1.0)
    level: ConfidenceLevel
    data_completeness: float = Field(ge=0.0, le=1.0)
    evidence_strength: float = Field(ge=0.0, le=1.0)
    sensor_coverage_weight: float = Field(ge=0.0, le=1.0)
    uncertainty_reasons: List[str] = Field(default_factory=list)


class Prediction(BaseModel):
    """Probabilistic forecast of a future bottleneck, degradation, or quality risk.
    
    INVARIANT 4: Important predictions MUST reference machine-readable evidence IDs.
    """
    model_config = ConfigDict(frozen=True, extra="forbid")

    prediction_id: str
    prediction_type: PredictionType
    target_station_id: str
    created_at: datetime
    horizon_minutes: float = Field(gt=0.0)
    probability: float = Field(ge=0.0, le=1.0)
    confidence: Confidence
    projected_wip_impact: Optional[int] = None
    evidence_ids: List[str] = Field(min_length=1)
    algorithm_version: str


class CauseHypothesis(BaseModel):
    """Ranked candidate explanation isolating probable origin station or process variation."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    hypothesis_id: str
    target_event_id: str
    candidate_origin_station_id: str
    rank: int = Field(ge=1)
    probability: float = Field(ge=0.0, le=1.0)
    confidence: Confidence
    evidence_ids: List[str] = Field(min_length=1)
    reasoning_method: str
    alternative_candidate_station_ids: List[str] = Field(default_factory=list)


class Recommendation(BaseModel):
    """Human-in-the-loop decision support recommendation.
    
    INVARIANT 9: Recommendation does NOT represent autonomous factory control.
    """
    model_config = ConfigDict(frozen=True, extra="forbid")

    recommendation_id: str
    prediction_id: str
    target_station_id: str
    action: RecommendationAction
    reason: str
    expected_impact: str
    urgency: UrgencyLevel
    confidence: Confidence
    evidence_ids: List[str] = Field(min_length=1)
    created_at: datetime


class Intervention(BaseModel):
    """Action actually performed by human plant personnel."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    intervention_id: str
    recommendation_id: str
    actor_role: str
    action_taken: str
    timestamp: datetime
    status: InterventionStatus
    notes: Optional[str] = None


class Outcome(BaseModel):
    """Evaluation record comparing prediction/intervention against actual state."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    outcome_id: str
    prediction_id: str
    intervention_id: Optional[str] = None
    evaluated_at: datetime
    actual_state: str
    prediction_was_correct: bool
    lead_time_minutes: float
    notes: Optional[str] = None
