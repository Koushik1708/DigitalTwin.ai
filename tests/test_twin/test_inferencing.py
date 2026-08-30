"""Unit tests for LOW/NONE coverage inferencing and sensor outage reconciliation."""

import pytest
from datetime import datetime, timezone

from domain.enums import SensorTier, StationOperationalState, ProvenanceType
from twin.inference.graph_inferencer import GraphInferencer
from twin.state.station_tracker import StationTracker


def test_inferencing_for_low_and_none_sensor_coverage_stations():
    """Verify LOW/NONE stations produce InferredState marked with ProvenanceType.INFERRED."""
    inferencer = GraphInferencer()
    now = datetime(2026, 1, 1, 8, 0, 0, tzinfo=timezone.utc)

    inf_state = inferencer.infer_station_state(
        station_id="ST_FINAL_25",
        sensor_tier=SensorTier.NONE,
        current_time=now,
        upstream_passage_time=now,
        nominal_cycle_time_sec=45.0,
    )

    assert inf_state.provenance == ProvenanceType.INFERRED
    assert inf_state.confidence_score <= 0.25
    assert inf_state.inference_method == "UPSTREAM_TRANSIT_PROPAGATION"


def test_sensor_outage_reconciles_state_to_unknown_in_inferred_state():
    """Verify active sensor outage triggers UNKNOWN operational state and 0.0 confidence score."""
    inferencer = GraphInferencer()
    now = datetime(2026, 1, 1, 8, 0, 0, tzinfo=timezone.utc)

    outage_state = inferencer.infer_station_state(
        station_id="ST_BODY_01",
        sensor_tier=SensorTier.HIGH,
        current_time=now,
        active_sensor_outage=True,
    )

    assert outage_state.operational_state == StationOperationalState.UNKNOWN
    assert outage_state.confidence_score == 0.0
    assert outage_state.inference_method == "SENSOR_OUTAGE_SUPPRESSION_FALLBACK"
