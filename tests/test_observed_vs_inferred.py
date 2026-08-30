"""Tests for Invariants 2 & 8: Observed State vs Inferred State distinction."""

from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from domain import (
    ObservedState,
    InferredState,
    StationState,
    StationOperationalState,
    ProvenanceType,
    DomainInvariantError,
    assert_observed_vs_inferred_separated,
    TelemetryEvent,
)


def test_observed_vs_inferred_isolation():
    now = datetime.now(timezone.utc)
    
    obs = ObservedState(
        operational_state=StationOperationalState.NORMAL,
        current_cycle_time_seconds=58.5,
        wip_count=2,
        telemetry_count=120,
        last_telemetry_timestamp=now,
    )
    
    inf = InferredState(
        operational_state=StationOperationalState.DEGRADED,
        estimated_cycle_time_seconds=64.2,
        predicted_queue_buildup=5,
        confidence_score=0.75,
        provenance=ProvenanceType.INFERRED,
        inference_method="NEIGHBOR_GRAPH_PROPAGATION",
        evidence_ids=["EVD-101", "EVD-102"],
    )
    
    state = StationState(
        station_id="ST-12",
        timestamp=now,
        observed_state=obs,
        inferred_state=inf,
    )
    
    assert state.observed_state.operational_state == StationOperationalState.NORMAL
    assert state.inferred_state.operational_state == StationOperationalState.DEGRADED
    assert state.inferred_state.provenance == ProvenanceType.INFERRED
    
    # Assert invariant checker passes clean state
    assert_observed_vs_inferred_separated(state)


def test_telemetry_event_provenance_immutable():
    now = datetime.now(timezone.utc)

    te = TelemetryEvent(
        event_id="TE-001",
        correlation_id="CORR-1001",
        event_timestamp=now,
        ingestion_timestamp=now,
        station_id="ST-05",
        sensor_id="SNS-99",
        metric_type="CYCLE_TIME",
        value=61.2,
        unit="seconds",
        data_quality_score=0.98,
    )

    assert te.provenance == ProvenanceType.DIRECT_SENSOR

    # Attempting to mutate frozen provenance must raise ValidationError
    with pytest.raises(ValidationError):
        te.provenance = ProvenanceType.INFERRED  # type: ignore
