"""Static SimulatorWorldModel facade for DigitalTwin.ai."""

from typing import List, Dict, Optional
from domain.enums import StageType, SensorTier
from simulator.world.models import (
    FactoryDefinition,
    StationDefinition,
    RouteDefinition,
    SensorDefinition,
    PlantDefinition,
    ProductionLineDefinition,
)
from simulator.world.topology import SimulatorTopologyAdapter
from simulator.world.sensors import SensorRegistry


class SimulatorWorldModel:
    """Read-oriented facade representing the static structural world model of the synthetic factory.
    
    Provides access to topology, station metadata, vehicle route definitions, and sensor coverage tiers.
    Contains strictly STATIC structural definitions; zero dynamic simulation state.
    """

    def __init__(self, factory_def: FactoryDefinition, topology: SimulatorTopologyAdapter):
        self._factory_def = factory_def
        self._topology = topology
        self._sensor_registry = SensorRegistry(factory_def.sensors)
        self._route_map: Dict[str, RouteDefinition] = {
            r.variant_id: r for r in factory_def.routes
        }

    @property
    def plant(self) -> PlantDefinition:
        """Return static plant metadata."""
        return self._factory_def.plant

    @property
    def line(self) -> ProductionLineDefinition:
        """Return static production line metadata."""
        return self._factory_def.line

    @property
    def topology_version(self) -> str:
        """Return topology version string (e.g. '1.0.0')."""
        return self._factory_def.topology_version

    @property
    def entry_station_ids(self) -> List[str]:
        """Return declared factory entry station IDs."""
        return list(self._factory_def.entry_station_ids)

    @property
    def exit_station_ids(self) -> List[str]:
        """Return declared factory exit station IDs."""
        return list(self._factory_def.exit_station_ids)

    @property
    def topology(self) -> SimulatorTopologyAdapter:
        """Return topology adapter instance."""
        return self._topology

    def get_station(self, station_id: str) -> StationDefinition:
        """Retrieve static station definition by station ID."""
        return self._topology.get_station(station_id)

    def get_all_stations(self) -> List[StationDefinition]:
        """Return list of all static station definitions in plant topology."""
        return self._topology.get_all_stations()

    def get_stations_by_zone(self, stage: StageType) -> List[StationDefinition]:
        """Return all static station definitions in a specific production zone."""
        return [s for s in self._topology.get_all_stations() if s.stage == stage]

    def get_upstream_stations(self, station_id: str) -> List[StationDefinition]:
        """Return static station definitions for all direct upstream predecessors."""
        return self._topology.upstream_stations(station_id)

    def get_downstream_stations(self, station_id: str) -> List[StationDefinition]:
        """Return static station definitions for all direct downstream successors."""
        return self._topology.downstream_stations(station_id)

    def get_route(self, variant_id: str) -> RouteDefinition:
        """Retrieve static vehicle route definition for a specific vehicle variant."""
        if variant_id not in self._route_map:
            raise KeyError(f"No route definition configured for vehicle variant '{variant_id}'.")
        return self._route_map[variant_id]

    def get_all_routes(self) -> List[RouteDefinition]:
        """Return list of all vehicle variant route definitions."""
        return list(self._factory_def.routes)

    def get_sensors_for_station(self, station_id: str) -> List[SensorDefinition]:
        """Return static sensor definitions attached to a station."""
        return self._sensor_registry.get_sensors_for_station(station_id)
