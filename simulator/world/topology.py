"""NetworkX topology adapter with strict boundary isolation for DigitalTwin.ai."""

from typing import List, Dict, Set, Optional
import networkx as nx

from simulator.world.models import StationDefinition, FactoryDefinition


class SimulatorTopologyAdapter:
    """Encapsulates internal NetworkX graph algorithms behind domain-safe facade interfaces.
    
    ARCHITECTURAL SAFETY RULE:
    No NetworkX graph objects (nx.DiGraph, nx.Graph, etc.) or internal graph nodes
    may be returned by any public method, property, or attribute of this adapter.
    """

    def __init__(self, factory_def: FactoryDefinition):
        self._station_map: Dict[str, StationDefinition] = {
            s.station_id: s for s in factory_def.stations
        }
        self._graph: nx.DiGraph = nx.DiGraph()
        self._build_graph(factory_def)

    def _build_graph(self, factory_def: FactoryDefinition) -> None:
        """Populate internal NetworkX graph nodes and directed edges."""
        for station in factory_def.stations:
            self._graph.add_node(station.station_id, stage=station.stage.value)

        for station in factory_def.stations:
            for down_id in station.downstream_station_ids:
                self._graph.add_edge(station.station_id, down_id)

    @property
    def node_count(self) -> int:
        """Total number of station nodes in graph."""
        return self._graph.number_of_nodes()

    @property
    def edge_count(self) -> int:
        """Total number of directed edges connecting stations."""
        return self._graph.number_of_edges()

    def is_dag(self) -> bool:
        """Return True if internal graph is a Directed Acyclic Graph."""
        return nx.is_directed_acyclic_graph(self._graph)

    def find_self_loops(self) -> List[str]:
        """Return list of station IDs that contain self-loops."""
        return list(nx.nodes_with_selfloops(self._graph))

    def find_cycles(self) -> List[List[str]]:
        """Return list of simple cycles found in graph."""
        return list(nx.simple_cycles(self._graph))

    def has_station(self, station_id: str) -> bool:
        """Check if station ID exists in plant graph."""
        return station_id in self._station_map

    def get_station(self, station_id: str) -> StationDefinition:
        """Retrieve static station definition by station ID."""
        if station_id not in self._station_map:
            raise KeyError(f"Station ID '{station_id}' not found in topology graph.")
        return self._station_map[station_id]

    def get_all_stations(self) -> List[StationDefinition]:
        """Return list of all static station definitions in plant topology."""
        return list(self._station_map.values())

    def predecessor_ids(self, station_id: str) -> List[str]:
        """Return list of direct upstream predecessor station IDs."""
        if not self.has_station(station_id):
            raise KeyError(f"Station ID '{station_id}' not found in topology graph.")
        return list(self._graph.predecessors(station_id))

    def successor_ids(self, station_id: str) -> List[str]:
        """Return list of direct downstream successor station IDs."""
        if not self.has_station(station_id):
            raise KeyError(f"Station ID '{station_id}' not found in topology graph.")
        return list(self._graph.successors(station_id))

    def upstream_stations(self, station_id: str) -> List[StationDefinition]:
        """Return static station definitions for all direct upstream predecessors."""
        return [self.get_station(pid) for pid in self.predecessor_ids(station_id)]

    def downstream_stations(self, station_id: str) -> List[StationDefinition]:
        """Return static station definitions for all direct downstream successors."""
        return [self.get_station(sid) for sid in self.successor_ids(station_id)]

    def has_path(self, source_station_id: str, target_station_id: str) -> bool:
        """Check if a directed path exists from source station to target station."""
        if not self.has_station(source_station_id) or not self.has_station(target_station_id):
            return False
        return nx.has_path(self._graph, source_station_id, target_station_id)

    def shortest_path_ids(self, source_station_id: str, target_station_id: str) -> List[str]:
        """Return ordered list of station IDs along shortest directed path from source to target."""
        if not self.has_path(source_station_id, target_station_id):
            raise ValueError(f"No directed path exists from '{source_station_id}' to '{target_station_id}'.")
        return list(nx.shortest_path(self._graph, source_station_id, target_station_id))

    def topological_sort_ids(self) -> List[str]:
        """Return topologically sorted list of station IDs."""
        return list(nx.topological_sort(self._graph))

    def fan_in_stations(self) -> List[StationDefinition]:
        """Return stations with multiple upstream feeder branches (in-degree > 1)."""
        return [
            self._station_map[node]
            for node, in_deg in self._graph.in_degree()
            if in_deg > 1
        ]

    def fan_out_stations(self) -> List[StationDefinition]:
        """Return stations with multiple downstream distribution branches (out-degree > 1)."""
        return [
            self._station_map[node]
            for node, out_deg in self._graph.out_degree()
            if out_deg > 1
        ]
