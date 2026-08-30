"""Microsecond logical simulation clock module for DigitalTwin.ai."""

from datetime import datetime, timezone, timedelta
from typing import Union


class SimulationClock:
    """Integer microsecond logical clock tracking simulation time advancement ($t_{sim} \ge 0$).
    
    Guarantees monotonic clock advancement and converts integer microsecond ticks
    to factory UTC ISO datetime timestamps.
    """

    def __init__(self, start_datetime_iso: str = "2026-01-01T08:00:00Z"):
        # Parse ISO datetime string
        dt = datetime.fromisoformat(start_datetime_iso.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        self._start_datetime: datetime = dt.astimezone(timezone.utc)
        self._current_time_us: int = 0

    @property
    def current_time_us(self) -> int:
        """Current logical simulation time in integer microseconds."""
        return self._current_time_us

    @property
    def current_datetime(self) -> datetime:
        """Current simulation datetime in UTC timezone."""
        return self._start_datetime + timedelta(microseconds=self._current_time_us)

    @property
    def current_iso(self) -> str:
        """Current simulation datetime as ISO 8601 UTC string (e.g. '2026-01-01T08:00:00Z')."""
        return self.current_datetime.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

    def advance_to(self, target_time_us: int) -> None:
        """Advance logical clock to target timestamp in microseconds.
        
        Raises ValueError if target_time_us is less than current simulation time (backward time prohibited).
        """
        if target_time_us < self._current_time_us:
            raise ValueError(
                f"Clock backward movement prohibited: Cannot advance from {self._current_time_us} us "
                f"to prior timestamp {target_time_us} us."
            )
        self._current_time_us = target_time_us

    def us_to_iso(self, timestamp_us: int) -> str:
        """Convert any microsecond simulation timestamp to ISO 8601 UTC string."""
        dt = self._start_datetime + timedelta(microseconds=timestamp_us)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
