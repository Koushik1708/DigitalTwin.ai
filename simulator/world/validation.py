"""Topology validation engine and custom exception hierarchy for DigitalTwin.ai."""

from typing import List, Dict, Set

from domain.enums import StageType
from simulator.world.models import FactoryDefinition, StationDefinition
from simulator.world.topology import SimulatorTopologyAdapter


class TopologyValidationError(Exception):
    """Base exception for all topology validation failures."""
    pass


class DuplicateStationError(TopologyValidationError):
    """Raised when duplicate station IDs exist in configuration."""
    pass


class UnknownStationError(TopologyValidationError):
    """Raised when a referenced station ID does not exist in configuration."""
    pass


class InvalidTopologyError(TopologyValidationError):
    """Raised when graph structure violates topology constraints (cycles, disconnected nodes, etc.)."""
    pass


class InvalidZoneTransitionError(TopologyValidationError):
    """Raised when edge direction violates zone ordering (e.g. backward zone transitions)."""
    pass


# Production zone ordering hierarchy for directional validation
ZONE_ORDER: Dict[StageType, int] = {
    StageType.BODY_CONSTRUCTION: 0,
    StageType.PAINT: 1,
    StageType.FINAL_ASSEMBLY: 2,
    StageType.INSPECTION: 3,
}


class TopologyValidator:
    """Validates structural integrity, directional zone progression, and DAG requirements."""

    @staticmethod
    def validate_factory_definition(factory: FactoryDefinition, topology: SimulatorTopologyAdapter) -> None:
        """Run complete suite of deterministic topology validations."""
        TopologyValidator.validate_duplicate_stations(factory.stations)
        station_map = {s.station_id: s for s in factory.stations}
        
        TopologyValidator.validate_unknown_references(factory, station_map)
        TopologyValidator.validate_entry_exit_declarations(factory, station_map)
        TopologyValidator.validate_zone_transitions(factory.stations, station_map)
        TopologyValidator.validate_graph_integrity(topology, factory, station_map)

    @staticmethod
    def validate_duplicate_stations(stations: List[StationDefinition]) -> None:
        """Ensure all station IDs are unique."""
        seen: Set[str] = set()
        for station in stations:
            if station.station_id in seen:
                raise DuplicateStationError(
                    f"Duplicate station ID discovered in topology configuration: '{station.station_id}'"
                )
            seen.add(station.station_id)

    @staticmethod
    def validate_unknown_references(factory: FactoryDefinition, station_map: Dict[str, StationDefinition]) -> None:
        """Ensure all referenced upstream/downstream station IDs exist."""
        for station in factory.stations:
            for up_id in station.upstream_station_ids:
                if up_id not in station_map:
                    raise UnknownStationError(
                        f"Station '{station.station_id}' references unknown upstream station '{up_id}'"
                    )
            for down_id in station.downstream_station_ids:
                if down_id not in station_map:
                    raise UnknownStationError(
                        f"Station '{station.station_id}' references unknown downstream station '{down_id}'"
                    )

    @staticmethod
    def validate_entry_exit_declarations(factory: FactoryDefinition, station_map: Dict[str, StationDefinition]) -> None:
        """Ensure declared entry and exit station IDs exist and are valid."""
        for entry_id in factory.entry_station_ids:
            if entry_id not in station_map:
                raise UnknownStationError(f"Declared factory entry station '{entry_id}' does not exist.")
            
        for exit_id in factory.exit_station_ids:
            if exit_id not in station_map:
                raise UnknownStationError(f"Declared factory exit station '{exit_id}' does not exist.")
            st = station_map[exit_id]
            if st.stage != StageType.INSPECTION:
                raise InvalidTopologyError(
                    f"Declared factory exit station '{exit_id}' must belong to StageType.INSPECTION, got '{st.stage}'"
                )

    @staticmethod
    def validate_zone_transitions(stations: List[StationDefinition], station_map: Dict[str, StationDefinition]) -> None:
        """Enforce directional zone ordering: same-zone and forward-zone allowed; backward-zone rejected."""
        for station in stations:
            current_rank = ZONE_ORDER[station.stage]
            for down_id in station.downstream_station_ids:
                down_st = station_map[down_id]
                down_rank = ZONE_ORDER[down_st.stage]
                if down_rank < current_rank:
                    raise InvalidZoneTransitionError(
                        f"Backward zone transition prohibited: '{station.station_id}' ({station.stage}) "
                        f"-> '{down_st.station_id}' ({down_st.stage})"
                    )

    @staticmethod
    def validate_graph_integrity(
        topology: SimulatorTopologyAdapter, factory: FactoryDefinition, station_map: Dict[str, StationDefinition]
    ) -> None:
        """Verify DAG property, absence of self-loops, and graph connectivity/reachability."""
        # 1. Self-loops check
        self_loops = topology.find_self_loops()
        if self_loops:
            raise InvalidTopologyError(f"Prohibited self-loop detected on station node(s): {self_loops}")

        # 2. Directed Acyclic Graph (DAG) assertion
        if not topology.is_dag():
            cycles = topology.find_cycles()
            raise InvalidTopologyError(
                f"Prohibited cycle detected in static assembly line topology: {cycles}. "
                "Base production graph must be a Directed Acyclic Graph (DAG)."
            )

        # 3. Connectivity check: Every station must be reachable from at least one entry station
        for station_id in station_map:
            has_entry_path = any(
                topology.has_path(entry_id, station_id)
                for entry_id in factory.entry_station_ids
            )
            if not has_entry_path and station_id not in factory.entry_station_ids:
                raise InvalidTopologyError(
                    f"Station '{station_id}' is disconnected: unreachable from any declared entry station {factory.entry_station_ids}."
                )

            # 4. Reachability to exit check
            has_exit_path = any(
                topology.has_path(station_id, exit_id)
                for exit_id in factory.exit_station_ids
            )
            if not has_exit_path and station_id not in factory.exit_station_ids:
                raise InvalidTopologyError(
                    f"Station '{station_id}' is disconnected: cannot reach any declared exit station {factory.exit_station_ids}."
                )
