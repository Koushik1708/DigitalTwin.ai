"""Unit tests for Scenario Injection architecture, TIER_1 priority execution, degradation, defects, outages, and RNG stream isolation."""

import pytest
import tempfile
from pathlib import Path

from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.engine.events import EventPriorityTier, ScenarioTriggerEvent
from simulator.scenario import ScenarioConfig, ScenarioEventSpec, ScenarioActionType, ScenarioInjector


def test_scenario_config_parsing():
    """Verify ScenarioConfig model validation from dictionary."""
    data = {
        "scenario_id": "SCENARIO_TEST_01",
        "scenario_version": "1.0.0",
        "master_seed": 42001,
        "events": [
            {
                "trigger_time_us": 100_000,
                "action": "DEGRADE_CYCLE_TIME",
                "target_id": "ST_BODY_08",
                "payload": {"cycle_time_multiplier": 1.5, "variance_multiplier": 2.0},
            },
            {
                "trigger_time_us": 200_000,
                "action": "INJECT_DEFECT",
                "target_id": "ST_BODY_01",
                "payload": {"defect_code": "DEF_WELD_POROSITY", "severity": 0.85},
            },
            {
                "trigger_time_us": 300_000,
                "action": "START_SENSOR_OUTAGE",
                "target_id": "ST_PAINT_11",
                "payload": {},
            },
        ],
    }
    config = ScenarioConfig.model_validate(data)
    assert config.scenario_id == "SCENARIO_TEST_01"
    assert len(config.events) == 3
    assert config.events[0].action == ScenarioActionType.DEGRADE_CYCLE_TIME


def test_scenario_tier1_queue_priority():
    """Verify TIER_1_SCENARIO events execute before simultaneous vehicle movement events."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)

    # Inject vehicle at t=0
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    
    # Schedule scenario event at t=0
    scenario_evt = ScenarioTriggerEvent(
        scheduled_timestamp_us=0,
        priority_tier=EventPriorityTier.TIER_1_SCENARIO,
        action="DEGRADE_CYCLE_TIME",
        target_id="ST_BODY_01",
        payload={"cycle_time_multiplier": 1.4},
    )
    engine.queue.schedule(scenario_evt, 0)

    # Step engine once - TIER_1_SCENARIO event must pop first
    first_event = engine.step()
    assert isinstance(first_event, ScenarioTriggerEvent)
    assert first_event.priority_tier == EventPriorityTier.TIER_1_SCENARIO
    assert engine.state.stations["ST_BODY_01"].cycle_time_multiplier == 1.4


def test_cycle_time_degradation_execution():
    """Verify station cycle times scale per scenario degradation multiplier."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    injector = ScenarioInjector.from_dict({
        "scenario_id": "DEGRADATION_TEST",
        "events": [
            {
                "trigger_time_us": 0,
                "action": "DEGRADE_CYCLE_TIME",
                "target_id": "ST_BODY_01",
                "payload": {"cycle_time_multiplier": 2.0, "variance_multiplier": 1.0},
            }
        ],
    })
    injector.inject_into_engine(engine)

    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.run_until(300_000_000)

    st_state = engine.state.stations["ST_BODY_01"]
    assert st_state.cycle_time_multiplier == 2.0
    assert st_state.degradation_factor > 0.0


def test_declarative_defect_injection_ownership():
    """Verify latent defect is injected into vehicle state with correct origin_station_id."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)

    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.step()  # Arrival
    engine.step()  # ProcessStarted

    injector = ScenarioInjector.from_dict({
        "scenario_id": "DEFECT_TEST",
        "events": [
            {
                "trigger_time_us": engine.clock.current_time_us,
                "action": "INJECT_DEFECT",
                "target_id": "ST_BODY_01",
                "payload": {
                    "defect_code": "DEF_WELD_POROSITY",
                    "severity": 0.9,
                    "description": "Porosity defect at weld gun",
                },
            }
        ],
    })
    injector.inject_into_engine(engine)
    engine.step()  # ScenarioTriggerEvent

    v_state = engine.state.vehicles["V001"]
    assert len(v_state.latent_defects) == 1
    defect = v_state.latent_defects[0]
    assert defect["origin_station_id"] == "ST_BODY_01"
    assert defect["defect_code"] == "DEF_WELD_POROSITY"
    assert defect["is_detected"] is False


def test_sensor_outage_lifecycle():
    """Verify START_SENSOR_OUTAGE and END_SENSOR_OUTAGE toggle station outage state."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    injector = ScenarioInjector.from_dict({
        "scenario_id": "OUTAGE_TEST",
        "events": [
            {
                "trigger_time_us": 100_000,
                "action": "START_SENSOR_OUTAGE",
                "target_id": "ST_BODY_07",
                "payload": {},
            },
            {
                "trigger_time_us": 500_000,
                "action": "END_SENSOR_OUTAGE",
                "target_id": "ST_BODY_07",
                "payload": {},
            },
        ],
    })
    injector.inject_into_engine(engine)

    engine.run_until(200_000)
    assert engine.state.stations["ST_BODY_07"].sensor_outage_active is True

    engine.run_until(600_000)
    assert engine.state.stations["ST_BODY_07"].sensor_outage_active is False


def test_scenario_rng_isolation():
    """Verify that injecting scenario events uses scenario_rng and leaves station cycle-time RNG streams 100% identical."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    
    # Run 1: Normal execution without scenario
    engine1 = SimulatorEngine(wm, master_seed=42)
    engine1.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine1.run_until(200_000_000)
    history1 = engine1.state.vehicles["V001"].passage_history

    # Run 2: With scenario event injected
    engine2 = SimulatorEngine(wm, master_seed=42)
    injector = ScenarioInjector.from_dict({
        "scenario_id": "ISOLATION_TEST",
        "events": [
            {
                "trigger_time_us": 50_000,
                "action": "START_SENSOR_OUTAGE",
                "target_id": "ST_BODY_07",
                "payload": {},
            }
        ],
    })
    injector.inject_into_engine(engine2)
    engine2.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine2.run_until(200_000_000)
    history2 = engine2.state.vehicles["V001"].passage_history

    # Cycle time for ST_BODY_01 must be 100% identical in both runs
    assert history1[0]["duration_us"] == history2[0]["duration_us"]
