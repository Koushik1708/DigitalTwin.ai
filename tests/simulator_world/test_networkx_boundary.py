"""Architectural Safety Test: Verification of NetworkX Boundary Isolation.

Proves that no NetworkX types (nx.DiGraph, nx.Graph, nx.Node, etc.) leak into
the public world model interface, adapter methods, properties, or Phase 1 domain entities.
"""

import pytest
import inspect
import networkx as nx

from simulator.config import FactoryConfigLoader
from simulator.world import SimulatorWorldModel, SimulatorTopologyAdapter, StationDefinition
import domain


def test_internal_graph_property_does_not_exist():
    """Verify that internal_graph_for_validation_only or any graph-returning property is NOT exposed as a public API."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    topology = wm.topology
    
    assert not hasattr(topology, "internal_graph_for_validation_only"), (
        "SimulatorTopologyAdapter must not expose internal_graph_for_validation_only!"
    )
    assert not hasattr(wm, "internal_graph_for_validation_only"), (
        "SimulatorWorldModel must not expose internal_graph_for_validation_only!"
    )


def test_public_world_model_properties_and_methods_free_from_networkx_types():
    """Verify that calling all public properties and methods of SimulatorWorldModel returns NO NetworkX objects."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    
    # Check return values of all public properties
    assert not isinstance(wm.plant, (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.line, (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.topology_version, (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.entry_station_ids, (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.exit_station_ids, (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.topology, (nx.Graph, nx.DiGraph))

    # Check return values of all public methods
    assert not isinstance(wm.get_all_stations(), (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.get_station("ST_BODY_01"), (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.get_stations_by_zone(domain.StageType.BODY_CONSTRUCTION), (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.get_upstream_stations("ST_BODY_07"), (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.get_downstream_stations("ST_BODY_07"), (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.get_all_routes(), (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.get_route("SEDAN_STD"), (nx.Graph, nx.DiGraph))
    assert not isinstance(wm.get_sensors_for_station("ST_BODY_07"), (nx.Graph, nx.DiGraph))


def test_topology_adapter_public_methods_and_properties_free_from_networkx_returns():
    """Verify that every public method and property of SimulatorTopologyAdapter returns built-ins or domain models, NEVER NetworkX types."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    topology = wm.topology
    
    # Check public properties
    assert not isinstance(topology.node_count, (nx.Graph, nx.DiGraph))
    assert not isinstance(topology.edge_count, (nx.Graph, nx.DiGraph))
    assert isinstance(topology.node_count, int)
    assert isinstance(topology.edge_count, int)

    # Check public methods
    public_methods = [
        ("has_station", ("ST_BODY_01",)),
        ("get_station", ("ST_BODY_01",)),
        ("get_all_stations", ()),
        ("predecessor_ids", ("ST_BODY_07",)),
        ("successor_ids", ("ST_BODY_07",)),
        ("upstream_stations", ("ST_BODY_07",)),
        ("downstream_stations", ("ST_BODY_07",)),
        ("has_path", ("ST_BODY_01", "ST_INSP_40")),
        ("shortest_path_ids", ("ST_BODY_01", "ST_INSP_40")),
        ("topological_sort_ids", ()),
        ("fan_in_stations", ()),
        ("fan_out_stations", ()),
        ("is_dag", ()),
        ("find_self_loops", ()),
        ("find_cycles", ()),
    ]
    
    for method_name, args in public_methods:
        method = getattr(topology, method_name)
        result = method(*args)
        
        # Assert result itself is not a NetworkX object
        assert not isinstance(result, (nx.Graph, nx.DiGraph)), f"Method {method_name} returned NetworkX object!"
        
        # If result is a list, assert elements are not NetworkX objects
        if isinstance(result, list):
            for elem in result:
                assert not isinstance(elem, (nx.Graph, nx.DiGraph)), f"Method {method_name} returned list containing NetworkX object!"


def test_phase1_domain_contracts_have_no_networkx_dependency():
    """Verify that Phase 1 domain package imports contain zero references to networkx."""
    domain_modules = [
        domain.entities,
        domain.enums,
        domain.events,
        domain.intelligence,
        domain.invariants,
        domain.state,
    ]
    
    for mod in domain_modules:
        source_code = inspect.getsource(mod)
        assert "networkx" not in source_code, f"Phase 1 domain module '{mod.__name__}' contains NetworkX import or reference!"
        assert "nx." not in source_code, f"Phase 1 domain module '{mod.__name__}' contains NetworkX usage!"
