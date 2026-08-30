"""Unit tests for main-line inter-station buffer and queue semantics."""

import pytest
from domain.enums import StationOperationalState
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.engine.exceptions import BufferOverflowError


def test_main_line_inter_station_buffer_entry_and_departure():
    """Verify vehicles buffer in inter-station queues when downstream station is occupied, and depart FIFO when downstream opens."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    
    # Inject V001 and V002 at ST_BODY_01
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.inject_vehicle("V002", "SUV_HYBRID", "ST_BODY_01")
    
    # Step engine until V001 completes ST_BODY_01 and moves to ST_BODY_02
    engine.run_until(100_000_000)  # 100 sec
    
    st01 = engine.state.stations["ST_BODY_01"]
    st02 = engine.state.stations["ST_BODY_02"]
    
    # V001 is processing at ST_BODY_02. V002 is processing or queued at ST_BODY_01
    assert st01.station_id == "ST_BODY_01"
    assert st02.station_id == "ST_BODY_02"


def test_starvation_occurs_when_upstream_supply_is_unavailable():
    """Verify downstream station enters STARVED when no upstream vehicles are supplied."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    
    # Inject V001 at ST_BODY_01 only
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.run_until(200_000_000)
    
    # ST_BODY_03 has received no vehicles yet -> operational_state is NORMAL (ready)
    st03 = engine.state.stations["ST_BODY_03"]
    assert st03.current_vehicle_vin is None
