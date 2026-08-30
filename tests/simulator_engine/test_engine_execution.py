"""Integration tests for end-to-end discrete event simulation execution."""

import pytest
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.engine.events import VehicleArrivalEvent, EventPriorityTier


def test_end_to_end_discrete_event_simulation_run():
    """Verify discrete event simulation runs for 1 hour and processes events cleanly."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.inject_vehicle("V001_FEEDER", "SEDAN_STD", "ST_BODY_04", intended_target_vin="V001")
    
    one_hour_us = 3600 * 1_000_000
    events_processed = engine.run_until(one_hour_us)
    
    assert events_processed > 0
    assert engine.clock.current_time_us == one_hour_us
    assert len(engine.state.event_log) > 0
    
    v1 = engine.state.vehicles["V001"]
    assert len(v1.passage_history) > 0


def test_run_until_time_boundary_execution():
    """Verify run_until(T) advances clock to T, executes events up to and including T, and leaves future events (> T) unexecuted in queue."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    
    # Schedule event at T = 100_000_000 us (100 sec)
    event_at_t = VehicleArrivalEvent(
        scheduled_timestamp_us=100_000_000,
        priority_tier=EventPriorityTier.TIER_4_VEHICLE_MOVEMENT,
        station_id="ST_BODY_01",
        vehicle_vin="V_TEST_100",
    )
    # Schedule event at T + delta = 150_000_000 us (150 sec)
    event_after_t = VehicleArrivalEvent(
        scheduled_timestamp_us=150_000_000,
        priority_tier=EventPriorityTier.TIER_4_VEHICLE_MOVEMENT,
        station_id="ST_BODY_01",
        vehicle_vin="V_TEST_150",
    )
    
    engine.inject_vehicle("V_TEST_100", "SEDAN_STD", "ST_BODY_01")
    engine.inject_vehicle("V_TEST_150", "SEDAN_STD", "ST_BODY_01")
    
    engine.queue.schedule(event_at_t, 0)
    engine.queue.schedule(event_after_t, 0)
    
    # Run until target_time = 100_000_000 us
    engine.run_until(100_000_000)
    
    # 1. Clock is exactly T
    assert engine.clock.current_time_us == 100_000_000
    
    # 2. Event at T executed
    event_log_types = [log.get("event_type") for log in engine.state.event_log]
    assert "VehicleArrivalEvent" in event_log_types
    
    # 3. Future event at > 100s remains queued and has NOT executed
    next_queued = engine.queue.peek_next()
    assert next_queued is not None
    assert next_queued.scheduled_timestamp_us > 100_000_000
