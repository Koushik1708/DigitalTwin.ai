"""Unit tests for ObservationStream, policy, multi-tier emissions, quality detection, and semantic replay."""

import pytest
import json
import tempfile
from pathlib import Path
import jsonschema

from domain.enums import SensorTier, MetricType, OperatorObservationType, EventType
from domain.events import EventEnvelope
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.observation import ObservationPolicy, ObservationGenerator, ObservationStream, JSONLObservationSink
from simulator.scenario import ScenarioInjector
from tests.test_json_schema_compliance import SCHEMA_STORE, validate_json_schema


def test_observation_stream_and_jsonl_sink():
    """Verify ObservationStream emits envelopes to subscribers and JSONLObservationSink writes valid JSONL lines."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    stream = ObservationStream()
    gen = ObservationGenerator(wm)
    engine.attach_observation_stream(stream, gen)

    with tempfile.TemporaryDirectory() as tmpdir:
        jsonl_file = Path(tmpdir) / "observations.jsonl"
        sink = JSONLObservationSink(jsonl_file)
        sink.attach_to_stream(stream)

        engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
        engine.run_until(200_000_000)

        assert len(stream.events) > 0
        assert jsonl_file.exists()

        with open(jsonl_file, "r", encoding="utf-8") as f:
            lines = [json.loads(line) for line in f if line.strip()]

        assert len(lines) == len(stream.events)
        assert lines[0]["event_type"] in ("VEHICLE_ENTERED_STATION", "TELEMETRY_RECORDED")


def test_sensor_outage_suppresses_emissions():
    """Verify sensor outage suppresses passage and telemetry emissions during active outage."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    stream = ObservationStream()
    gen = ObservationGenerator(wm)
    engine.attach_observation_stream(stream, gen)

    # Start outage on ST_BODY_01 immediately
    injector = ScenarioInjector.from_dict({
        "scenario_id": "OUTAGE_TEST",
        "events": [
            {
                "trigger_time_us": 0,
                "action": "START_SENSOR_OUTAGE",
                "target_id": "ST_BODY_01",
                "payload": {},
            }
        ],
    })
    injector.inject_into_engine(engine)

    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.run_until(200_000_000)

    # Emissions for ST_BODY_01 must be suppressed during active outage
    body01_events = [e for e in stream.events if e.payload.get("station_id") == "ST_BODY_01"]
    assert len(body01_events) == 0


def test_quality_event_dynamic_detection_matching():
    """Verify QualityEvent is emitted at Zone 4 inspection station without exposing origin_station_id."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    stream = ObservationStream()
    gen = ObservationGenerator(wm)
    engine.attach_observation_stream(stream, gen)

    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.inject_vehicle("V001_SUB1", "SEDAN_STD", "ST_BODY_04", intended_target_vin="V001")
    engine.inject_vehicle("V001_SUB2", "SEDAN_STD", "ST_FINAL_21", intended_target_vin="V001")
    engine.step()  # Arrival
    engine.step()  # ProcessStarted

    # Inject latent defect at ST_BODY_01
    injector = ScenarioInjector.from_dict({
        "scenario_id": "DEFECT_SCENARIO",
        "events": [
            {
                "trigger_time_us": engine.clock.current_time_us,
                "action": "INJECT_DEFECT",
                "target_id": "ST_BODY_01",
                "payload": {
                    "defect_code": "DEF_WELD_POROSITY",
                    "severity": 0.85,
                },
            }
        ],
    })
    injector.inject_into_engine(engine)

    # Run simulation until vehicle reaches Zone 4 inspection stations (e.g. 8 hours / 3600s)
    engine.run_until(3_600_000_000)

    # Find emitted QualityEvents
    quality_events = [e for e in stream.events if e.event_type == EventType.DEFECT_DETECTED]
    assert len(quality_events) >= 1
    
    q_payload = quality_events[0].payload
    assert q_payload["vin"] == "V001"
    assert q_payload["detection_station_id"].startswith("ST_INSP_")
    # Verify origin_station_id is NOT in payload
    assert "origin_station_id" not in q_payload


def test_operator_observation_generation():
    """Verify OperatorObservation envelope generation with provenance = OPERATOR."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    stream = ObservationStream()
    gen = ObservationGenerator(wm)
    engine.attach_observation_stream(stream, gen)

    injector = ScenarioInjector.from_dict({
        "scenario_id": "OPERATOR_TEST",
        "events": [
            {
                "trigger_time_us": 100_000,
                "action": "OPERATOR_OBSERVATION",
                "target_id": "ST_BODY_07",
                "payload": {
                    "observation_type": "TOOL_WEAR",
                    "content": "Weld gun tip wear observed on robot 2",
                    "operator_role": "FLOOR_SUPERVISOR",
                },
            }
        ],
    })
    injector.inject_into_engine(engine)
    engine.run_until(200_000)

    op_events = [e for e in stream.events if e.event_type == EventType.OPERATOR_OBSERVATION]
    assert len(op_events) == 1
    assert op_events[0].payload["provenance"] == "OPERATOR"
    assert op_events[0].payload["observation_type"] == "TOOL_WEAR"


def test_6tuple_semantic_scenario_replay():
    """Verify identical 6-tuple (Simulator Version, Environment, Topology, Scenario, Config, Master Seed) produces identical semantic event streams."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    scenario_dict = {
        "scenario_id": "REPLAY_TEST",
        "events": [
            {
                "trigger_time_us": 100_000,
                "action": "DEGRADE_CYCLE_TIME",
                "target_id": "ST_BODY_01",
                "payload": {"cycle_time_multiplier": 1.5},
            }
        ],
    }

    # Run 1
    engine1 = SimulatorEngine(wm, master_seed=42001)
    stream1 = ObservationStream()
    engine1.attach_observation_stream(stream1, ObservationGenerator(wm))
    ScenarioInjector.from_dict(scenario_dict).inject_into_engine(engine1)
    engine1.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine1.run_until(1000_000_000)

    # Run 2
    engine2 = SimulatorEngine(wm, master_seed=42001)
    stream2 = ObservationStream()
    engine2.attach_observation_stream(stream2, ObservationGenerator(wm))
    ScenarioInjector.from_dict(scenario_dict).inject_into_engine(engine2)
    engine2.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine2.run_until(1000_000_000)

    assert len(stream1.events) == len(stream2.events)
    for e1, e2 in zip(stream1.events, stream2.events):
        assert e1.event_type == e2.event_type
        assert e1.event_timestamp == e2.event_timestamp
        assert e1.ingestion_timestamp == e2.ingestion_timestamp
        assert e1.entity_id == e2.entity_id


def test_phase1_draft202012_schema_compliance():
    """Validate all emitted EventEnvelopes against Phase 1 JSON Schema Draft 2020-12."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    stream = ObservationStream()
    gen = ObservationGenerator(wm)
    engine.attach_observation_stream(stream, gen)

    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.run_until(500_000_000)

    assert len(stream.events) > 0
    for envelope in stream.events:
        serialized = json.loads(envelope.model_dump_json())
        validate_json_schema(serialized, "event_envelope.json")
