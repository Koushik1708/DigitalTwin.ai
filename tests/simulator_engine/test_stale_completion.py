"""Unit tests for process execution ID versioning and stale completion handling."""

import pytest
from domain.enums import StationOperationalState
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.engine.events import ProcessCompletedEvent, EventPriorityTier


def test_stale_process_completion_event_handled_gracefully():
    """Verify that a process completion event whose process_execution_id does not match the station's active_process_execution_id is discarded gracefully without crashing."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.step()  # Step 1: VehicleArrivalEvent -> schedules ProcessStartedEvent
    engine.step()  # Step 2: ProcessStartedEvent -> sets active_process_execution_id and starts processing
    
    st_state = engine.state.stations["ST_BODY_01"]
    original_proc_id = st_state.active_process_execution_id
    assert original_proc_id is not None
    assert st_state.operational_state == StationOperationalState.DEGRADED
    
    st_state.active_process_execution_id = "NEW_PROC_ID_999"
    
    stale_event = ProcessCompletedEvent(
        scheduled_timestamp_us=engine.clock.current_time_us + 1000,
        priority_tier=EventPriorityTier.TIER_2_PROCESS_EXECUTION,
        station_id="ST_BODY_01",
        vehicle_vin="V001",
        process_execution_id=original_proc_id,
    )
    
    engine._dispatch_event(stale_event)
    
    assert st_state.active_process_execution_id == "NEW_PROC_ID_999"
    
    superseded_logs = [log for log in engine.state.event_log if log.get("event_type") == "ProcessCompletionSuperseded"]
    assert len(superseded_logs) == 1
    assert superseded_logs[0]["event_proc_id"] == original_proc_id
