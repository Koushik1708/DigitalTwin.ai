"""Tests for Invariant 5: Probability vs Confidence distinction."""

import pytest
from pydantic import ValidationError

from domain import (
    Confidence,
    ConfidenceLevel,
    Prediction,
    PredictionType,
    assert_confidence_probability_distinction,
    DomainInvariantError,
)
from datetime import datetime, timezone


def test_probability_and_confidence_structure():
    now = datetime.now(timezone.utc)
    
    conf = Confidence(
        score=0.91,
        level=ConfidenceLevel.HIGH,
        data_completeness=0.95,
        evidence_strength=0.92,
        sensor_coverage_weight=1.0,
        uncertainty_reasons=[],
    )
    
    pred = Prediction(
        prediction_id="PRD-5001",
        prediction_type=PredictionType.BOTTLENECK,
        target_station_id="ST-12",
        created_at=now,
        horizon_minutes=20.0,
        probability=0.87,
        confidence=conf,
        projected_wip_impact=8,
        evidence_ids=["EVD-001", "EVD-002"],
        algorithm_version="v1.0.0",
    )
    
    assert pred.probability == 0.87
    assert pred.confidence.score == 0.91
    assert pred.confidence.level == ConfidenceLevel.HIGH
    
    assert_confidence_probability_distinction(pred.confidence, pred.probability)


def test_invalid_probability_out_of_bounds():
    now = datetime.now(timezone.utc)
    conf = Confidence(
        score=0.8,
        level=ConfidenceLevel.MEDIUM,
        data_completeness=0.8,
        evidence_strength=0.8,
        sensor_coverage_weight=0.8,
        uncertainty_reasons=[],
    )
    
    with pytest.raises(ValidationError):
        Prediction(
            prediction_id="PRD-ERR",
            prediction_type=PredictionType.BOTTLENECK,
            target_station_id="ST-12",
            created_at=now,
            horizon_minutes=15.0,
            probability=1.45,  # Out of bounds (>1.0)
            confidence=conf,
            evidence_ids=["EVD-01"],
            algorithm_version="v1.0.0",
        )
