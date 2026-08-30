"""Tests for Invariant 4: Machine-referenceable Evidence IDs in predictions and hypotheses."""

from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from domain import (
    Evidence,
    EvidenceType,
    Prediction,
    PredictionType,
    Confidence,
    ConfidenceLevel,
    assert_evidence_referenceable,
    DomainInvariantError,
)


def test_evidence_referencing():
    now = datetime.now(timezone.utc)
    
    evd1 = Evidence(
        evidence_id="EVD-101",
        evidence_type=EvidenceType.SENSOR,
        source_reference="SNS-ST12-CT",
        timestamp=now,
        metric_or_observation="Cycle time increased from nominal 58s to 67s (+15.5%)",
        relevance_score=0.95,
        explanation="Direct cycle time sensor reading at Station 12",
    )
    
    conf = Confidence(
        score=0.9,
        level=ConfidenceLevel.HIGH,
        data_completeness=1.0,
        evidence_strength=0.9,
        sensor_coverage_weight=1.0,
        uncertainty_reasons=[],
    )
    
    pred = Prediction(
        prediction_id="PRD-101",
        prediction_type=PredictionType.BOTTLENECK,
        target_station_id="ST-12",
        created_at=now,
        horizon_minutes=15.0,
        probability=0.85,
        confidence=conf,
        evidence_ids=[evd1.evidence_id],
        algorithm_version="v1.0.0",
    )
    
    assert pred.evidence_ids == ["EVD-101"]
    assert_evidence_referenceable(pred)


def test_prediction_without_evidence_rejected_by_pydantic():
    now = datetime.now(timezone.utc)
    conf = Confidence(
        score=0.8,
        level=ConfidenceLevel.MEDIUM,
        data_completeness=0.8,
        evidence_strength=0.8,
        sensor_coverage_weight=0.8,
        uncertainty_reasons=[],
    )
    
    # Must fail validation if evidence_ids is empty
    with pytest.raises(ValidationError):
        Prediction(
            prediction_id="PRD-NO-EVD",
            prediction_type=PredictionType.BOTTLENECK,
            target_station_id="ST-12",
            created_at=now,
            horizon_minutes=15.0,
            probability=0.85,
            confidence=conf,
            evidence_ids=[],  # Empty list violates min_length=1
            algorithm_version="v1.0.0",
        )
