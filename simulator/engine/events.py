"""Internal simulation event dataclasses for DigitalTwin.ai."""

from enum import IntEnum
from dataclasses import dataclass, field
from typing import Dict, Any, Optional


class EventPriorityTier(IntEnum):
    """Same-timestamp event priority hierarchy.
    
    Physical process completions resolve BEFORE station state transitions,
    which resolve BEFORE vehicle movements, which resolve BEFORE observation emissions.
    """
    TIER_1_SCENARIO = 1
    TIER_2_PROCESS_EXECUTION = 2
    TIER_3_STATION_STATE = 3
    TIER_4_VEHICLE_MOVEMENT = 4
    TIER_5_OBSERVATION_EMISSIONS = 5


@dataclass(order=False, frozen=True)
class SimulationEvent:
    """Base discrete event dataclass."""
    scheduled_timestamp_us: int
    priority_tier: EventPriorityTier
    sequence_number: int = field(default=0)
    event_id: str = field(default="")

    def get_sort_key(self) -> tuple:
        """3-tuple sorting key for min-heap priority queue: (timestamp, priority_tier, sequence_number)."""
        return (self.scheduled_timestamp_us, int(self.priority_tier), self.sequence_number)


@dataclass(order=False, frozen=True)
class ProcessStartedEvent(SimulationEvent):
    """Fired when a station begins processing a vehicle."""
    station_id: str = ""
    vehicle_vin: str = ""
    process_execution_id: str = ""
    nominal_duration_us: int = 0
    actual_duration_us: int = 0


@dataclass(order=False, frozen=True)
class ProcessCompletedEvent(SimulationEvent):
    """Fired when a station finishes processing a vehicle."""
    station_id: str = ""
    vehicle_vin: str = ""
    process_execution_id: str = ""


@dataclass(order=False, frozen=True)
class VehicleArrivalEvent(SimulationEvent):
    """Fired when a vehicle arrives at a station or queue."""
    station_id: str = ""
    vehicle_vin: str = ""
    step_index: int = 0


@dataclass(order=False, frozen=True)
class VehicleDepartureEvent(SimulationEvent):
    """Fired when a vehicle departs a station or buffer."""
    station_id: str = ""
    vehicle_vin: str = ""
    next_station_id: str = ""


@dataclass(order=False, frozen=True)
class FeederArrivalEvent(SimulationEvent):
    """Fired when a sub-assembly feeder component arrives at a convergence station buffer."""
    convergence_station_id: str = ""
    feeder_station_id: str = ""
    subassembly_id: str = ""
    intended_vehicle_vin: str = ""


@dataclass(order=False, frozen=True)
class StationStateChangedEvent(SimulationEvent):
    """Fired when a station state machine changes state (IDLE, PROCESSING, BLOCKED, STARVED, DOWN)."""
    station_id: str = ""
    old_state: str = ""
    new_state: str = ""
    reason: str = ""


@dataclass(order=False, frozen=True)
class ObservationEmittedEvent(SimulationEvent):
    """Fired to trigger telemetry sensor reading or passage event emission."""
    station_id: str = ""
    sensor_id: Optional[str] = None
    observation_type: str = ""
    payload_data: Dict[str, Any] = field(default_factory=dict)


@dataclass(order=False, frozen=True)
class ScenarioTriggerEvent(SimulationEvent):
    """Fired when a TIER_1 declarative scenario action triggers in the queue."""
    action: str = ""
    target_id: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)


@dataclass(order=False, frozen=True)
class DefectGeneratedEvent(SimulationEvent):
    """Fired when a latent defect is introduced into a vehicle at an origin station."""
    origin_station_id: str = ""
    vehicle_vin: str = ""
    defect_code: str = ""
    severity: float = 1.0
    description: str = ""


@dataclass(order=False, frozen=True)
class SensorOutageEvent(SimulationEvent):
    """Fired when a station or sensor outage state toggles (active or restored)."""
    station_id: str = ""
    sensor_id: Optional[str] = None
    is_active: bool = False

