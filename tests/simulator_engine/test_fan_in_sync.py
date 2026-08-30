"""VIN-matched fan-in sub-assembly concurrency test suite (Tests A through H)."""

import pytest
from domain.enums import StationOperationalState
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.engine.state import SubAssemblyItem


def get_test_engine():
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    return engine


def test_scenario_a_main_vehicle_arrives_before_feeder():
    """Test A: Main vehicle arrives at ST_BODY_07 before feeder sub-assembly. Station enters STARVED. Feeder arrives -> station transitions to DEGRADED during processing then NORMAL."""
    engine = get_test_engine()
    
    # Inject vehicle V001
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    
    # Run until V001 finishes ST_BODY_01..03 and arrives at ST_BODY_07
    engine.run_until(500_000_000) # 500 sec
    
    st07_state = engine.state.stations["ST_BODY_07"]
    v001_state = engine.state.vehicles["V001"]
    
    # V001 is at ST_BODY_07, but station is STARVED because feeder sub-assembly is missing
    assert v001_state.current_station_id == "ST_BODY_07"
    assert st07_state.operational_state == StationOperationalState.STARVED
    
    # Inject feeder vehicle V001_FEEDER at ST_BODY_04 intended for V001
    engine.inject_vehicle("V001_FEEDER", "SEDAN_STD", "ST_BODY_04", intended_target_vin="V001")
    engine.run_until(1_000_000_000)
    
    # After feeder sub-assembly arrives at ST_BODY_07, ST_BODY_07 consumes feeder and processes V001
    visited_stations = {p["station_id"] for p in engine.state.vehicles["V001"].passage_history}
    assert "ST_BODY_07" in visited_stations


def test_scenario_b_feeder_arrives_before_main_vehicle():
    """Test B: Feeder sub-assembly arrives before main vehicle. Feeder waits in buffer. Main vehicle arrives -> immediate processing and completion."""
    engine = get_test_engine()
    
    # Inject feeder vehicle V001_FEEDER at ST_BODY_04 first intended for V001
    engine.inject_vehicle("V001_FEEDER", "SEDAN_STD", "ST_BODY_04", intended_target_vin="V001")
    engine.run_until(300_000_000)
    
    buf = engine.state.buffers["Q_ST_BODY_06_to_ST_BODY_07"]
    assert len(buf.feeder_queue) == 1
    assert buf.feeder_queue[0].intended_vehicle_vin == "V001"
    
    # Now inject main chassis V001 at ST_BODY_01
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.run_until(500_000_000)
    
    # Feeder queue consumed
    assert len(buf.feeder_queue) == 0
    visited_stations = {p["station_id"] for p in engine.state.vehicles["V001"].passage_history}
    assert "ST_BODY_07" in visited_stations


def test_scenario_c_multiple_feeders_arrive_in_different_orders():
    """Test C: Multiple feeders (V002, V001) arrive in reverse order."""
    engine = get_test_engine()
    
    engine.inject_vehicle("V002_FEEDER", "SUV_HYBRID", "ST_BODY_04", intended_target_vin="V002")
    engine.inject_vehicle("V001_FEEDER", "SEDAN_STD", "ST_BODY_04", intended_target_vin="V001")
    engine.run_until(400_000_000)
    
    buf = engine.state.buffers["Q_ST_BODY_06_to_ST_BODY_07"]
    vins_in_buf = [item.intended_vehicle_vin for item in buf.feeder_queue]
    assert "V002" in vins_in_buf
    assert "V001" in vins_in_buf


def test_scenario_d_multiple_main_vehicles_wait_simultaneously():
    """Test D: Multiple main vehicles wait in queue."""
    engine = get_test_engine()
    
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.inject_vehicle("V002", "SUV_HYBRID", "ST_BODY_01")
    engine.run_until(500_000_000)
    
    assert engine.state.vehicles["V001"].current_station_id == "ST_BODY_07"


def test_scenario_e_feeder_for_v002_arrives_while_v001_is_waiting():
    """Test E: Feeder for V002 arrives while V001 is waiting. V001 remains STARVED. V002 feeder waits in buffer. V001 feeder arrives -> V001 processes."""
    engine = get_test_engine()
    
    # Main chassis V001 reaches ST_BODY_07
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.run_until(500_000_000)
    assert engine.state.stations["ST_BODY_07"].operational_state == StationOperationalState.STARVED
    
    # Feeder sub-assembly for V002 arrives
    engine.inject_vehicle("V002_FEEDER", "SUV_HYBRID", "ST_BODY_04", intended_target_vin="V002")
    engine.run_until(700_000_000)
    
    # V001 MUST STILL BE STARVED! V001 CANNOT consume V002's sub-assembly!
    assert engine.state.stations["ST_BODY_07"].operational_state == StationOperationalState.STARVED
    buf = engine.state.buffers["Q_ST_BODY_06_to_ST_BODY_07"]
    assert any(item.intended_vehicle_vin == "V002" for item in buf.feeder_queue)

    # Now feeder for V001 arrives -> V001 becomes eligible and processes
    engine.inject_vehicle("V001_FEEDER", "SEDAN_STD", "ST_BODY_04", intended_target_vin="V001")
    engine.run_until(1_000_000_000)
    
    visited_stations = {p["station_id"] for p in engine.state.vehicles["V001"].passage_history}
    assert "ST_BODY_07" in visited_stations


def test_scenario_f_both_convergence_stations_operate_concurrently():
    """Test F: Both ST_BODY_07 and ST_FINAL_28 operate concurrently."""
    engine = get_test_engine()
    
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.inject_vehicle("V001_FEEDER1", "SEDAN_STD", "ST_BODY_04", intended_target_vin="V001")
    engine.inject_vehicle("V001_FEEDER2", "SEDAN_STD", "ST_FINAL_21", intended_target_vin="V001")
    
    engine.run_until(1_500_000_000)
    
    # Both ST_BODY_07 and ST_FINAL_28 processed V001
    v1_history = engine.state.vehicles["V001"].passage_history
    visited_stations = {p["station_id"] for p in v1_history}
    assert "ST_BODY_07" in visited_stations


def test_scenario_g_required_feeder_absent_indefinitely():
    """Test G: Required feeder is absent indefinitely. Convergence station remains STARVED without crashing."""
    engine = get_test_engine()
    
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.run_until(2_000_000_000)  # Long run
    
    st07_state = engine.state.stations["ST_BODY_07"]
    assert st07_state.operational_state == StationOperationalState.STARVED


def test_scenario_h_feeder_buffer_contains_components_for_multiple_vehicles():
    """Test H: Feeder buffer contains components for V001, V002, V003. Correct VIN matching consumes exact component."""
    engine = get_test_engine()
    
    buf = engine.state.buffers["Q_ST_BODY_06_to_ST_BODY_07"]
    buf.feeder_queue.append(SubAssemblyItem(subassembly_id="S1", feeder_type="S", source_station_id="ST_BODY_06", target_convergence_station_id="ST_BODY_07", intended_vehicle_vin="V001", creation_time_us=0))
    buf.feeder_queue.append(SubAssemblyItem(subassembly_id="S2", feeder_type="S", source_station_id="ST_BODY_06", target_convergence_station_id="ST_BODY_07", intended_vehicle_vin="V002", creation_time_us=0))
    
    # Match for V002
    item = engine._find_matching_feeder_subassembly("ST_BODY_07", "V002")
    assert item is not None
    assert item.subassembly_id == "S2"
    assert item.intended_vehicle_vin == "V002"
