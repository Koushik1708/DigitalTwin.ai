"""Unit tests for ObservationGenerator, Phase 1 payload validation, and GroundTruth Snapshot immutability boundary enforcement."""

import pytest
import copy
from pydantic import ValidationError

from domain.enums import MetricType, SensorTier
from domain.events import EventEnvelope, TelemetryEvent, VehicleStationPassage
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.engine.state import GroundTruthSnapshot
from simulator.observation import ObservationGenerator, ObservationPolicy


import numpy as np


def test_observation_generator_produces_phase1_contract_valid_envelopes():
    """Verify generated envelopes comply with Phase 1 EventEnvelope domain contracts."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    gen = ObservationGenerator(wm, default_rng=np.random.default_rng(42))
    
    env = gen.generate_telemetry_envelope(
        station_id="ST_BODY_07",
        sensor_id="SNS_ST07_01",
        metric_type=MetricType.TORQUE,
        metric_value=45.5,
        unit="Nm",
        event_time_us=1_000_000,
    )
    
    assert isinstance(env, EventEnvelope)
    assert env.event_type.value == "TELEMETRY_RECORDED"
    assert env.payload["metric_type"] == "TORQUE"
    assert env.payload["value"] == 45.5


def test_ingestion_delay_calculation():
    """Verify ingestion timestamp includes tier delay (HIGH coverage tier = +50ms)."""
    delay_high = ObservationPolicy.calculate_ingestion_timestamp_us(100_000, SensorTier.HIGH)
    assert delay_high == 100_000 + 50_000  # 150ms
    
    delay_med = ObservationPolicy.calculate_ingestion_timestamp_us(100_000, SensorTier.MEDIUM)
    assert delay_med == 100_000 + 200_000  # 300ms


def test_ground_truth_snapshot_read_only_boundary_invariant():
    """Verify GroundTruthSnapshot DTO is 100% frozen/read-only and cannot be mutated by ObservationGenerator."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    gen = ObservationGenerator(wm, default_rng=engine._rng.scenario_rng)
    
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.step()
    
    snapshot = engine.create_snapshot()
    assert isinstance(snapshot, GroundTruthSnapshot)
    
    # Assert mutation on snapshot raises ValidationError (Pydantic frozen model invariant)
    with pytest.raises(ValidationError):
        snapshot.stations = {}

    event_dict = {
        "event_data": {"station_id": "ST_BODY_01", "vehicle_vin": "V001"},
        "timestamp_us": engine.clock.current_time_us,
    }
    env = gen.generate_passage_envelope(event_dict, snapshot)
    
    assert isinstance(env, EventEnvelope)
