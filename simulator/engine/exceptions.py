"""Simulation engine exception hierarchy for DigitalTwin.ai."""


class SimulationEngineError(Exception):
    """Base exception for all simulation engine failures."""
    pass


class UnknownStationEventError(SimulationEngineError):
    """Raised when an event targets an unmapped station ID."""
    pass


class UnknownVehicleError(SimulationEngineError):
    """Raised when an event references an un-registered vehicle VIN."""
    pass


class DuplicateVINError(SimulationEngineError):
    """Raised when attempting to introduce a vehicle with an existing VIN."""
    pass


class InvalidQueueTransferError(SimulationEngineError):
    """Raised when an illegal buffer push or pop occurs."""
    pass


class BufferOverflowError(SimulationEngineError):
    """Raised when pushing to a full buffer without BLOCKED state handling."""
    pass


class InvalidRouteIndexError(SimulationEngineError):
    """Raised when a vehicle step exceeds its route bounds."""
    pass


class StationOccupiedError(SimulationEngineError):
    """Raised when pushing a vehicle to an occupied station."""
    pass


class StaleProcessCompletionError(SimulationEngineError):
    """Raised when a process completion event violates active process invariants unexpectedly."""
    pass


class FeederMismatchError(SimulationEngineError):
    """Raised when attempting to consume a mismatched sub-assembly component."""
    pass


class PastTimestampSchedulingError(SimulationEngineError):
    """Raised when attempting to schedule an event prior to the current logical clock."""
    pass


class MalformedEventError(SimulationEngineError):
    """Raised when an event payload is missing required attributes or malformed."""
    pass
