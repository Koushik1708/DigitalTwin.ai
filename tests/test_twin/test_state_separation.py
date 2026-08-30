"""Unit tests for ObservedState vs InferredState separation and schema compliance."""

import pytest
from datetime import datetime, timezone

from domain.enums import SensorTier, StationOperationalState
from domain.state import StationState, ObservedState, InferredState
from tests.test_json_schema_compliance import validate_json_schema
from twin.state.station_tracker import StationTracker


def test_station_state_enforces_separate_observed_and_inferred_fields():
    """Verify StationState DTO strictly separates observed_state and inferred_state."""
    tracker = StationTracker("ST_BODY_01", SensorTier.HIGH, nominal_cycle_time_sec=45.0)
    now = datetime(2026, 1, 1, 8, 0, 0, tzinfo=timezone.utc)

    st_state = tracker.build_station_state(now)
    assert isinstance(st_state, StationState)
    assert isinstance(st_state.observed_state, ObservedState)
    assert isinstance(st_state.inferred_state, InferredState)

    # Validate against Phase 1 JSON Schema draft 2020-12
    raw_json = st_state.model_dump(mode="json")
    validate_json_schema(raw_json, "station_state.json")
