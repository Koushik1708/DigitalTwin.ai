"""Unit tests for ConfidenceModel tier baseline weights and exponential freshness decay."""

import pytest
from datetime import datetime, timezone, timedelta

from domain.enums import SensorTier
from twin.inference.confidence_model import ConfidenceModel


def test_confidence_model_baseline_weights_and_exponential_decay():
    """Verify tier baseline weights (HIGH=1.0, MEDIUM=0.75, LOW=0.50, NONE=0.25) and time decay math."""
    model = ConfidenceModel(lambda_decay=0.001)

    assert model.get_baseline_weight(SensorTier.HIGH) == 1.0
    assert model.get_baseline_weight(SensorTier.MEDIUM) == 0.75
    assert model.get_baseline_weight(SensorTier.LOW) == 0.50
    assert model.get_baseline_weight(SensorTier.NONE) == 0.25

    t0 = datetime(2026, 1, 1, 8, 0, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(seconds=1000)

    score_fresh = model.calculate_confidence(SensorTier.HIGH, t0, t0)
    score_decayed = model.calculate_confidence(SensorTier.HIGH, t0, t1)

    assert score_fresh == 1.0
    assert score_decayed < score_fresh
    assert 0.0 <= score_decayed <= 1.0
