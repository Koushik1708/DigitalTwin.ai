"""Discrete-event simulation engine package for DigitalTwin.ai."""

from simulator.engine.clock import SimulationClock
from simulator.engine.exceptions import (
    SimulationEngineError,
    UnknownStationEventError,
    UnknownVehicleError,
    DuplicateVINError,
    InvalidQueueTransferError,
    BufferOverflowError,
    InvalidRouteIndexError,
    StationOccupiedError,
    StaleProcessCompletionError,
    FeederMismatchError,
    PastTimestampSchedulingError,
    MalformedEventError,
)
from simulator.engine.events import (
    EventPriorityTier,
    SimulationEvent,
    ProcessStartedEvent,
    ProcessCompletedEvent,
    VehicleArrivalEvent,
    VehicleDepartureEvent,
    FeederArrivalEvent,
    StationStateChangedEvent,
    ObservationEmittedEvent,
)
from simulator.engine.event_queue import EventPriorityQueue
from simulator.engine.rng import SimulationRNGManager
from simulator.engine.state import (
    DynamicStationState,
    DynamicBufferState,
    DynamicVehicleState,
    SubAssemblyItem,
    GroundTruthState,
)
from simulator.engine.core import SimulatorEngine

__all__ = [
    "SimulationClock",
    "SimulationEngineError",
    "UnknownStationEventError",
    "UnknownVehicleError",
    "DuplicateVINError",
    "InvalidQueueTransferError",
    "BufferOverflowError",
    "InvalidRouteIndexError",
    "StationOccupiedError",
    "StaleProcessCompletionError",
    "FeederMismatchError",
    "PastTimestampSchedulingError",
    "MalformedEventError",
    "EventPriorityTier",
    "SimulationEvent",
    "ProcessStartedEvent",
    "ProcessCompletedEvent",
    "VehicleArrivalEvent",
    "VehicleDepartureEvent",
    "FeederArrivalEvent",
    "StationStateChangedEvent",
    "ObservationEmittedEvent",
    "EventPriorityQueue",
    "SimulationRNGManager",
    "DynamicStationState",
    "DynamicBufferState",
    "DynamicVehicleState",
    "SubAssemblyItem",
    "GroundTruthState",
    "SimulatorEngine",
]
