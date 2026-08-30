"""Dynamic simulation state models for DigitalTwin.ai."""

from typing import List, Dict, Set, Optional, Any, Tuple
from pydantic import BaseModel, Field, ConfigDict

from domain.enums import StationOperationalState


class SubAssemblyItem(BaseModel):
    """VIN-matched sub-assembly feeder item model."""
    model_config = ConfigDict(frozen=False)

    subassembly_id: str
    feeder_type: str                     # "SIDE_FRAMING" or "POWERTRAIN"
    source_station_id: str               # "ST_BODY_06" or "ST_FINAL_23"
    target_convergence_station_id: str   # "ST_BODY_07" or "ST_FINAL_28"
    intended_vehicle_vin: str            # Target vehicle VIN
    creation_time_us: int
    status: str = "IN_BUFFER"            # "IN_BUFFER" or "CONSUMED"


class DynamicStationState(BaseModel):
    """Mutable dynamic state of an assembly line station."""
    model_config = ConfigDict(frozen=False)

    station_id: str
    operational_state: StationOperationalState = StationOperationalState.NORMAL
    current_vehicle_vin: Optional[str] = None
    active_process_execution_id: Optional[str] = None
    process_start_time_us: Optional[int] = None
    process_end_time_us: Optional[int] = None
    degradation_factor: float = 0.0
    cycle_time_multiplier: float = 1.0
    variance_multiplier: float = 1.0
    sensor_outage_active: bool = False
    waiting_vehicle_queue: List[str] = Field(default_factory=list)


class DynamicBufferState(BaseModel):
    """Mutable dynamic state of an inter-station buffer queue."""
    model_config = ConfigDict(frozen=False)

    buffer_id: str
    upstream_station_id: str
    downstream_station_id: str
    capacity: int = 5
    vehicle_queue: List[str] = Field(default_factory=list)               # List of VINs
    feeder_queue: List[SubAssemblyItem] = Field(default_factory=list)    # List of SubAssemblyItems

    def is_full(self) -> bool:
        """Return True if total vehicle + feeder items reach buffer capacity."""
        return (len(self.vehicle_queue) + len(self.feeder_queue)) >= self.capacity

    def is_empty(self) -> bool:
        """Return True if buffer has no vehicle or feeder items."""
        return len(self.vehicle_queue) == 0 and len(self.feeder_queue) == 0


class DynamicVehicleState(BaseModel):
    """Mutable dynamic state of a work-in-progress (WIP) vehicle chassis."""
    model_config = ConfigDict(frozen=False)

    vin: str
    variant_id: str
    current_station_id: Optional[str] = None
    current_step_index: int = 0
    entry_time_us: int = 0
    intended_target_vin: Optional[str] = None                             # Target VIN if vehicle is a feeder component
    completion_time_us: Optional[int] = None
    is_completed: bool = False
    passage_history: List[Dict[str, Any]] = Field(default_factory=list)
    latent_defects: List[Dict[str, Any]] = Field(default_factory=list)


class GroundTruthState(BaseModel):
    """Central container holding authoritative physical state for the synthetic factory."""
    model_config = ConfigDict(frozen=False)

    stations: Dict[str, DynamicStationState] = Field(default_factory=dict)
    buffers: Dict[str, DynamicBufferState] = Field(default_factory=dict)
    vehicles: Dict[str, DynamicVehicleState] = Field(default_factory=dict)
    subassemblies: Dict[str, SubAssemblyItem] = Field(default_factory=dict)
    event_log: List[Dict[str, Any]] = Field(default_factory=list)

    def create_immutable_snapshot(self) -> "GroundTruthSnapshot":
        """Create a 100% frozen, immutable snapshot DTO of current GroundTruthState."""
        return GroundTruthSnapshot(
            stations={k: v.model_dump() for k, v in self.stations.items()},
            buffers={k: v.model_dump() for k, v in self.buffers.items()},
            vehicles={k: v.model_dump() for k, v in self.vehicles.items()},
            subassemblies={k: v.model_dump() for k, v in self.subassemblies.items()},
            event_log=tuple(copy_dict for copy_dict in self.event_log),
        )


class GroundTruthSnapshot(BaseModel):
    """IMMUTABLE DTO snapshot of GroundTruthState.
    
    ENFORCES READ-ONLY BOUNDARY INVARIANT:
    ObservationGenerator receives GroundTruthSnapshot objects.
    Mutations on GroundTruthSnapshot are strictly forbidden and throw ValidationError/TypeError.
    """
    model_config = ConfigDict(frozen=True)

    stations: Dict[str, Dict[str, Any]]
    buffers: Dict[str, Dict[str, Any]]
    vehicles: Dict[str, Dict[str, Any]]
    subassemblies: Dict[str, Dict[str, Any]]
    event_log: Tuple[Dict[str, Any], ...]
