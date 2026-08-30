"""Custom exception classes for Phase 4 Flow Engine."""


class FlowAnalyzerError(Exception):
    """Base exception for Flow Engine analysis errors."""
    pass


class InvalidStationError(FlowAnalyzerError):
    """Raised when an unrecognized station_id is queried."""
    pass


class InsufficientDataError(FlowAnalyzerError):
    """Raised when data is insufficient for metric calculation."""
    pass
