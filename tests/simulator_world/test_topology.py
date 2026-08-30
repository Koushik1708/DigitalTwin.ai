"""Tests for topology graph traversal and sub-assembly fan-in relationships."""

import pytest
from simulator.config import FactoryConfigLoader


def test_topology_graph_properties():
    """Verify exact node count of 40, exact calculated directed edge count of 39, and topological sorting."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    topology = wm.topology
    
    assert topology.node_count == 40
    assert topology.edge_count == 39  # Canonical 40-station topology contains exactly 39 directed edges
    
    topo_order = topology.topological_sort_ids()
    assert len(topo_order) == 40
    assert topo_order[0] in wm.entry_station_ids
    assert topo_order[-1] == "ST_INSP_40"


def test_subassembly_fan_in_relationships():
    """Verify explicit sub-assembly fan-in points in Body Framing and Chassis Marriage."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    topology = wm.topology
    
    fan_in_stations = topology.fan_in_stations()
    fan_in_ids = [s.station_id for s in fan_in_stations]
    
    # Body Main Framing Marriage (ST_BODY_07) merges Underbody (ST_BODY_03) and Side Framing (ST_BODY_06)
    assert "ST_BODY_07" in fan_in_ids
    body_preds = topology.predecessor_ids("ST_BODY_07")
    assert set(body_preds) == {"ST_BODY_03", "ST_BODY_06"}
    
    # Chassis Marriage (ST_FINAL_28) merges Powertrain (ST_FINAL_23) and Main Trim (ST_FINAL_27)
    assert "ST_FINAL_28" in fan_in_ids
    chassis_preds = topology.predecessor_ids("ST_FINAL_28")
    assert set(chassis_preds) == {"ST_FINAL_23", "ST_FINAL_27"}


def test_path_existence_and_traversal():
    """Verify directed path existence from entry to exit inspection gate."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    topology = wm.topology
    
    assert topology.has_path("ST_BODY_01", "ST_INSP_40")
    assert topology.has_path("ST_BODY_04", "ST_INSP_40")
    assert topology.has_path("ST_FINAL_21", "ST_INSP_40")
    
    path = topology.shortest_path_ids("ST_BODY_01", "ST_INSP_40")
    assert path[0] == "ST_BODY_01"
    assert path[-1] == "ST_INSP_40"
