"""Tests for Invariants 1 & 10: Ground Truth Isolation."""

import pytest
from domain import (
    assert_ground_truth_isolation,
    DomainInvariantError,
)


class MockGroundTruthState:
    def __init__(self):
        self.is_ground_truth = True
        self.station_degradation_cause = "BEARING_WEAR"


class MockObservationPayload:
    def __init__(self):
        self.provenance = "DIRECT_SENSOR"
        self.cycle_time = 62.0


def test_ground_truth_isolation_assertion():
    clean_obs = MockObservationPayload()
    # Clean observation passes
    assert_ground_truth_isolation(clean_obs)

    ground_truth = MockGroundTruthState()
    # Leaked ground truth triggers invariant error
    with pytest.raises(DomainInvariantError) as exc_info:
        assert_ground_truth_isolation(ground_truth)
    assert "Ground truth state object leaked" in str(exc_info.value)
