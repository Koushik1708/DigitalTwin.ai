"""Unit and integration test suite for Phase 4 Mission 04A Flow Analyzer.

Enforces:
- Deterministic calculation of flow metrics.
- Read-only boundary with respect to TwinGraphState.
- Encapsulated topology access (zero NetworkX non-leakage).
- Ground truth isolation.
- Sensor coverage tier behavior (HIGH, MEDIUM, LOW, NONE).
"""

from datetime import datetime, timezone
import pytest

from domain.enums import EventType, SensorTier
from domain.events import EventEnvelope
from domain.invariants import assert_ground_truth_isolation
from twin.state.twin_graph import TwinGraphState
from twin.flow.analyzer import FlowAnalyzer
from twin.flow.models import FlowAnalyzerConfig, StationFlowMetrics
from twin.flow.metrics import (
    calculate_effective_cycle_time,
    calculate_service_rate,
    calculate_utilization,
    calculate_queue_growth_rate,
    calculate_cycle_time_drift,
)


@pytest.fixture
def twin_state():
    """Fixture providing initialized canonical TwinGraphState."""
    return TwinGraphState()


@pytest.fixture
def flow_analyzer():
    """Fixture providing initialized FlowAnalyzer with default config."""
    return FlowAnalyzer()


# 1. Arrival-Rate Calculation
def test_arrival_rate_calculation(flow_analyzer, twin_state):
    st_id = "ST_BODY_01"
    now = datetime(2026, 1, 1, 8, 5, 0, tzinfo=timezone.utc)
    twin_state._current_time = now

    # Record 3 passages over 180 seconds window
    for i in range(3):
        env = EventEnvelope(
            event_id=f"EVT_PASSAGE_{i}",
            correlation_id=f"CORR_{i}",
            event_type=EventType.VEHICLE_ENTERED_STATION,
            event_timestamp=now,
            ingestion_timestamp=now,
            source="SYNTHETIC_SIMULATOR",
            entity_id=f"VIN_00{i}",
            payload={"vin": f"VIN_00{i}", "station_id": st_id, "passage_id": f"PASS_{i}"},
        )
        flow_analyzer.record_event(env)

    metrics = flow_analyzer.analyze_station(st_id, twin_state)
    expected_rate = 3.0 / 180.0  # 0.016667 vps
    assert pytest.approx(metrics.arrival_rate_vps, abs=1e-5) == expected_rate


# 2. Service-Rate Calculation
def test_service_rate_calculation():
    eff_ct = 45.0
    mu = calculate_service_rate(eff_ct)
    assert mu == round(1.0 / 45.0, 6)


# 3. Utilization Calculation
def test_utilization_calculation():
    arr_rate = 0.02
    eff_ct = 45.0
    rho = calculate_utilization(arr_rate, eff_ct)
    assert rho == round(0.02 * 45.0, 6)  # 0.90


# 4. Cycle-Time Drift
def test_cycle_time_drift_calculation():
    eff_ct = 56.25  # +25%
    nominal_ct = 45.0
    drift = calculate_cycle_time_drift(eff_ct, nominal_ct)
    assert drift == 0.25


# 5. Queue Accumulation Rate
def test_queue_accumulation_rate():
    arr_rate = 0.03
    srv_rate = 0.02
    q_growth = calculate_queue_growth_rate(arr_rate, srv_rate)
    assert q_growth == 0.01


# 6. Rolling-Window Behavior (Eviction of old events)
def test_rolling_window_eviction(flow_analyzer, twin_state):
    st_id = "ST_BODY_01"
    t_old = datetime(2026, 1, 1, 8, 0, 0, tzinfo=timezone.utc)
    t_new = datetime(2026, 1, 1, 8, 10, 0, tzinfo=timezone.utc)  # > 180s later

    # Record old event
    env_old = EventEnvelope(
        event_id="EVT_OLD",
        correlation_id="CORR_OLD",
        event_type=EventType.VEHICLE_ENTERED_STATION,
        event_timestamp=t_old,
        ingestion_timestamp=t_old,
        source="SYNTHETIC_SIMULATOR",
        entity_id="VIN_OLD",
        payload={"vin": "VIN_OLD", "station_id": st_id},
    )
    flow_analyzer.record_event(env_old)

    # Set twin state current time to t_new
    twin_state._current_time = t_new

    metrics = flow_analyzer.analyze_station(st_id, twin_state)
    # Old event evicted; falls back to nominal rate
    assert pytest.approx(metrics.arrival_rate_vps, abs=1e-4) == (1.0 / metrics.nominal_cycle_time_seconds)


# 7. Empty-Window Behavior (Cold Start)
def test_empty_window_behavior(flow_analyzer, twin_state):
    st_id = "ST_PAINT_11"
    metrics = flow_analyzer.analyze_station(st_id, twin_state)
    assert metrics.data_completeness == 0.30
    assert metrics.arrival_rate_vps > 0.0


# 8. Insufficient-Data Behavior
def test_insufficient_data_behavior(flow_analyzer, twin_state):
    st_id = "ST_FINAL_21"
    metrics = flow_analyzer.analyze_station(st_id, twin_state)
    assert isinstance(metrics, StationFlowMetrics)
    assert metrics.data_completeness < 1.0


# 9. Deterministic Repeated Calculation
def test_deterministic_repeated_calculation(flow_analyzer, twin_state):
    st_id = "ST_BODY_02"
    m1 = flow_analyzer.analyze_station(st_id, twin_state)
    m2 = flow_analyzer.analyze_station(st_id, twin_state)
    assert m1.model_dump() == m2.model_dump()


# 10. Station Isolation
def test_station_isolation(flow_analyzer, twin_state):
    m1 = flow_analyzer.analyze_station("ST_BODY_01", twin_state)
    m2 = flow_analyzer.analyze_station("ST_PAINT_15", twin_state)
    assert m1.station_id != m2.station_id


# 11. Fan-In Station Behavior (ST_BODY_07, ST_FINAL_28)
def test_fan_in_station_behavior(flow_analyzer, twin_state):
    m_body07 = flow_analyzer.analyze_station("ST_BODY_07", twin_state)
    assert m_body07.is_fan_in_junction is True
    assert len(m_body07.fan_in_feeder_station_ids) > 1

    m_final28 = flow_analyzer.analyze_station("ST_FINAL_28", twin_state)
    assert m_final28.is_fan_in_junction is True
    assert len(m_final28.fan_in_feeder_station_ids) > 1


# 12. Topology Access Boundary
def test_topology_access_boundary(flow_analyzer):
    up = flow_analyzer.topology_adapter.get_upstream_station_ids("ST_BODY_07")
    down = flow_analyzer.topology_adapter.get_downstream_station_ids("ST_BODY_07")
    assert isinstance(up, list)
    assert isinstance(down, list)
    assert len(up) >= 2


# 13. NetworkX Type Non-Leakage
def test_networkx_type_non_leakage(flow_analyzer):
    for method in [
        flow_analyzer.topology_adapter.get_upstream_station_ids,
        flow_analyzer.topology_adapter.get_downstream_station_ids,
        flow_analyzer.topology_adapter.get_fan_in_feeder_ids,
    ]:
        res = method("ST_BODY_07")
        assert type(res) is list
        for item in res:
            assert type(item) is str


# 14. Read-Only TwinGraphState Boundary
def test_read_only_twin_state_boundary(flow_analyzer, twin_state):
    st_count_before = twin_state.event_count
    wip_count_before = twin_state.wip_tracker.active_vehicle_count

    flow_analyzer.analyze_all_stations(twin_state)

    assert twin_state.event_count == st_count_before
    assert twin_state.wip_tracker.active_vehicle_count == wip_count_before


# 15. Ground-Truth Isolation
def test_ground_truth_isolation(flow_analyzer, twin_state):
    metrics = flow_analyzer.analyze_station("ST_BODY_01", twin_state)
    assert metrics is not None
    # Verify no GroundTruthStore object in metrics
    assert_ground_truth_isolation(metrics)


# 16. Candidate Parameter Configurability
def test_candidate_parameter_configurability(twin_state):
    custom_config = FlowAnalyzerConfig(
        rolling_window_seconds=300.0,
        utilization_critical_threshold=0.85,
        degraded_cycle_time_threshold_pct=0.15,
    )
    analyzer = FlowAnalyzer(config=custom_config)
    assert analyzer.config.rolling_window_seconds == 300.0
    assert analyzer.config.utilization_critical_threshold == 0.85


# 17. Zero / Invalid Cycle-Time Handling
def test_zero_invalid_cycle_time_handling():
    eff_ct = calculate_effective_cycle_time(0.0, None, 45.0)
    assert eff_ct == 45.0
    mu = calculate_service_rate(0.0)
    assert mu > 0.0


# 18. Missing Telemetry Behavior
def test_missing_telemetry_behavior(flow_analyzer, twin_state):
    m = flow_analyzer.analyze_station("ST_BODY_01", twin_state)
    assert m.effective_cycle_time_seconds == m.nominal_cycle_time_seconds


# 19. Low Sensor Coverage Behavior (LOW)
def test_low_sensor_coverage_behavior(flow_analyzer, twin_state):
    # ST_BODY_02 has LOW sensor coverage tier in canonical factory.json
    m = flow_analyzer.analyze_station("ST_BODY_02", twin_state)
    assert m.sensor_tier == SensorTier.LOW
    assert m.provenance_source == "INFERRED_TIER_LOW"


# 20. NONE Sensor Coverage Behavior (NONE)
def test_none_sensor_coverage_behavior(flow_analyzer, twin_state):
    # ST_BODY_03 has NONE sensor coverage tier in canonical factory.json
    m = flow_analyzer.analyze_station("ST_BODY_03", twin_state)
    assert m.sensor_tier == SensorTier.NONE
    assert m.provenance_source == "INFERRED_TIER_NONE"


# 21. Composite Calibration: Genuine Sustained Degradation
def test_composite_genuine_sustained_degradation(flow_analyzer, twin_state):
    st_id = "ST_BODY_01"
    tracker = twin_state.station_trackers[st_id]
    tracker._current_cycle_time_sec = 145.6
    tracker._telemetry_count = 10
    tracker._reevaluate_fsm()
    
    metrics = flow_analyzer.analyze_station(st_id, twin_state)
    assert metrics.cycle_time_drift > 0.20
    assert metrics.utilization >= 0.90
    assert metrics.is_bottleneck_candidate is True


# 22. Composite Calibration: Normal High Utilization
def test_composite_normal_high_utilization(flow_analyzer, twin_state):
    st_id = "ST_BODY_01"
    tracker = twin_state.station_trackers[st_id]
    tracker._current_cycle_time_sec = 56.7
    tracker._telemetry_count = 10
    tracker._reevaluate_fsm()

    metrics = flow_analyzer.analyze_station(st_id, twin_state)
    assert metrics.utilization >= 0.90
    assert metrics.cycle_time_drift < 0.20
    assert metrics.is_bottleneck_candidate is False


# 23. Composite Calibration: Temporary Cycle-Time Spike Recovery
def test_composite_transient_cycle_time_spike(flow_analyzer, twin_state):
    st_id = "ST_BODY_01"
    tracker = twin_state.station_trackers[st_id]
    tracker._current_cycle_time_sec = 58.2
    tracker._telemetry_count = 10
    tracker._reevaluate_fsm()

    metrics = flow_analyzer.analyze_station(st_id, twin_state)
    assert metrics.cycle_time_drift < 0.20
    assert metrics.is_bottleneck_candidate is False


# 24. Composite Calibration: Queue Burst Without CT Degradation
def test_composite_queue_burst_without_ct_degradation(flow_analyzer, twin_state):
    st_id = "ST_BODY_01"
    tracker = twin_state.station_trackers[st_id]
    tracker._current_cycle_time_sec = 55.0
    tracker._telemetry_count = 10
    tracker._reevaluate_fsm()

    metrics = flow_analyzer.analyze_station(st_id, twin_state)
    assert metrics.cycle_time_drift == 0.0
    assert metrics.is_bottleneck_candidate is False


# 25. Composite Calibration: Sensor Outage / Low Coverage Isolation
def test_composite_sensor_outage_isolation(flow_analyzer, twin_state):
    st_id = "ST_BODY_01"
    tracker = twin_state.station_trackers[st_id]
    tracker._telemetry_count = 0
    tracker._active_outage = True
    tracker._reevaluate_fsm()

    metrics = flow_analyzer.analyze_station(st_id, twin_state)
    assert metrics.data_completeness == 0.30
    assert metrics.is_bottleneck_candidate is False


# 26. Existing Demo 2.5x Degradation Verification
def test_composite_demo_degradation_verification(flow_analyzer, twin_state):
    st_id = "ST_BODY_01"
    tracker = twin_state.station_trackers[st_id]
    tracker._current_cycle_time_sec = 145.6
    tracker._telemetry_count = 10
    tracker._reevaluate_fsm()

    metrics = flow_analyzer.analyze_station(st_id, twin_state)
    assert metrics.is_bottleneck_candidate is True
    assert metrics.effective_cycle_time_seconds == 145.6
    assert metrics.cycle_time_drift > 1.0


# 27. Determinism Check
def test_composite_determinism_check(flow_analyzer, twin_state):
    m1 = flow_analyzer.analyze_station("ST_BODY_01", twin_state)
    m2 = flow_analyzer.analyze_station("ST_BODY_01", twin_state)
    assert m1.model_dump() == m2.model_dump()


# 28. Ground-Truth Isolation Check
def test_composite_ground_truth_isolation_check(flow_analyzer, twin_state):
    m = flow_analyzer.analyze_station("ST_BODY_01", twin_state)
    assert_ground_truth_isolation(m)

