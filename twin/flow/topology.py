"""Topology inspection boundary for Phase 4 Flow Engine.

Encapsulates SimulatorWorldModel and SimulatorTopologyAdapter.
NetworkX types are strictly isolated and never exposed across public interfaces.
"""

from typing import List
from simulator.world.factory import SimulatorWorldModel


class FlowTopologyAdapter:
    """Encapsulates station topology access for Flow Engine without leaking NetworkX objects."""

    def __init__(self, world_model: SimulatorWorldModel):
        self._world = world_model
        self._topology = world_model.topology

    def get_upstream_station_ids(self, station_id: str) -> List[str]:
        """Return deterministic sorted list of immediate upstream station IDs."""
        return sorted(self._topology.predecessor_ids(station_id))

    def get_downstream_station_ids(self, station_id: str) -> List[str]:
        """Return deterministic sorted list of immediate downstream station IDs."""
        return sorted(self._topology.successor_ids(station_id))

    def is_fan_in_station(self, station_id: str) -> bool:
        """Return True if station is a sub-assembly fan-in junction (>1 upstream station)."""
        return len(self.get_upstream_station_ids(station_id)) > 1

    def get_fan_in_feeder_ids(self, station_id: str) -> List[str]:
        """Return upstream sub-assembly feeder station IDs for a fan-in station."""
        if self.is_fan_in_station(station_id):
            return self.get_upstream_station_ids(station_id)
        return []

    def get_nominal_cycle_time(self, station_id: str) -> float:
        """Return nominal cycle time in seconds for target station."""
        st_def = self._world.get_station(station_id)
        return float(st_def.nominal_cycle_time_seconds)

    def get_buffer_capacity(self, station_id: str) -> int:
        """Return buffer capacity for target station (default = 5)."""
        st_def = self._world.get_station(station_id)
        return int(st_def.buffer_capacity)

    def get_all_station_ids(self) -> List[str]:
        """Return sorted list of all plant station IDs."""
        return sorted([st.station_id for st in self._world.get_all_stations()])
