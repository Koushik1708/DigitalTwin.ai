"""Verification test for static 02B world model immutability during 8-hour discrete event simulation execution."""

import pytest
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine


def test_static_02b_world_model_immutability_during_8_hour_simulation():
    """Verify that StationDefinition, RouteDefinition, SensorDefinition, topology node/edge identities, and plant metadata remain 100% untouched after an 8-hour simulation run."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    
    # Capture complete static representations before simulation
    stations_before = [s.model_dump() for s in wm.get_all_stations()]
    routes_before = [r.model_dump() for r in wm.get_all_routes()]
    sensors_before = [s.model_dump() for s in wm._factory_def.sensors]
    station_ids_before = [s.station_id for s in wm.get_all_stations()]
    route_ids_before = [r.route_id for r in wm.get_all_routes()]
    node_count_before = wm.topology.node_count
    edge_count_before = wm.topology.edge_count
    edges_before = sorted([(st.station_id, down_id) for st in wm.get_all_stations() for down_id in st.downstream_station_ids])
    meta_before = (wm._factory_def.plant.model_dump(), wm._factory_def.line.model_dump(), wm._factory_def.topology_version)
    
    # Run simulation for exactly 8 simulation hours (28,800,000,000 microseconds)
    eight_hours_us = 8 * 3600 * 1_000_000
    engine = SimulatorEngine(wm, master_seed=42)
    engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine.inject_vehicle("V001_FEEDER", "SEDAN_STD", "ST_BODY_04", intended_target_vin="V001")
    engine.inject_vehicle("V002", "SUV_HYBRID", "ST_BODY_01")
    engine.run_until(eight_hours_us)
    
    # Verify clock reached exactly 8 hours
    assert engine.clock.current_time_us == eight_hours_us
    assert engine.clock.current_iso == "2026-01-01T16:00:00.000Z"
    
    # Capture complete static representations after simulation
    stations_after = [s.model_dump() for s in wm.get_all_stations()]
    routes_after = [r.model_dump() for r in wm.get_all_routes()]
    sensors_after = [s.model_dump() for s in wm._factory_def.sensors]
    station_ids_after = [s.station_id for s in wm.get_all_stations()]
    route_ids_after = [r.route_id for r in wm.get_all_routes()]
    node_count_after = wm.topology.node_count
    edge_count_after = wm.topology.edge_count
    edges_after = sorted([(st.station_id, down_id) for st in wm.get_all_stations() for down_id in st.downstream_station_ids])
    meta_after = (wm._factory_def.plant.model_dump(), wm._factory_def.line.model_dump(), wm._factory_def.topology_version)
    
    # Assert 100% exact equality across all static aspects
    assert stations_before == stations_after
    assert routes_before == routes_after
    assert sensors_before == sensors_after
    assert station_ids_before == station_ids_after
    assert route_ids_before == route_ids_after
    assert node_count_before == node_count_after
    assert edge_count_before == edge_count_after
    assert edges_before == edges_after
    assert meta_before == meta_after
