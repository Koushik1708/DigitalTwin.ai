"""Passage and arrival window tracking module for Flow Engine."""

from datetime import datetime, timedelta
from typing import List, Tuple, Dict
from collections import deque


class PassageWindowTracker:
    """Tracks passage arrival events in a sliding time window for deterministic arrival rate calculation."""

    def __init__(self, window_seconds: float = 180.0):
        self._window_sec = float(window_seconds)
        self._passages: Dict[str, deque] = {}

    @property
    def window_seconds(self) -> float:
        return self._window_sec

    def record_passage(self, station_id: str, timestamp: datetime, passage_id: str) -> None:
        """Record a vehicle passage or entry event at target station."""
        if station_id not in self._passages:
            self._passages[station_id] = deque()
        self._passages[station_id].append((timestamp, passage_id))

    def get_arrival_rate(
        self,
        station_id: str,
        current_time: datetime,
        nominal_cycle_time_sec: float,
    ) -> Tuple[float, float, List[str]]:
        """Calculate deterministic arrival rate (vps), data completeness [0..1], and evidence IDs."""
        nominal_vps = 1.0 / max(1.0, nominal_cycle_time_sec)

        if station_id not in self._passages or not self._passages[station_id]:
            # Cold start / no arrivals recorded in window
            return nominal_vps, 0.30, []

        cutoff = current_time - timedelta(seconds=self._window_sec)
        dq = self._passages[station_id]

        # Evict events outside rolling window
        while dq and dq[0][0] < cutoff:
            dq.popleft()

        count = len(dq)
        if count == 0:
            return nominal_vps, 0.30, []

        arrival_rate = float(count) / self._window_sec
        expected_count = self._window_sec / max(1.0, nominal_cycle_time_sec)
        completeness = max(0.0, min(1.0, float(count) / max(1.0, expected_count)))

        evidence_ids = [pid for _, pid in list(dq)[-5:]]
        return float(arrival_rate), float(completeness), evidence_ids

    def clear(self) -> None:
        """Clear all rolling window history."""
        self._passages.clear()
