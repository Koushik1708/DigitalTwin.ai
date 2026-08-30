"""WIP Vehicle Tracker & Buffer Queue Depth Estimator.

ADR-TWIN-006: Bounded WIP history retention (active vehicles + last 100 completed).
ADR-TWIN-007: Instantaneous buffer depth estimation = cumulative_entries - cumulative_exits (bounded >= 0).
"""

from typing import List, Dict, Any, Optional, Set
from collections import deque
from datetime import datetime

from domain.events import VehicleStationPassage, QualityEvent, OperatorObservation


class WIPTracker:
    """Tracks active WIP vehicles, passage histories, defect registries, and inter-station buffer depths."""

    def __init__(self, max_completed_history: int = 100):
        self._max_completed = max_completed_history
        self._active_vehicles: Dict[str, Dict[str, Any]] = {}
        self._completed_vehicles: deque = deque(maxlen=max_completed_history)
        
        # Buffer counters: buffer_id -> {"entries": int, "exits": int}
        self._buffer_counters: Dict[str, Dict[str, int]] = {}
        
        # Registries
        self._quality_defects: List[QualityEvent] = []
        self._operator_notes: List[OperatorObservation] = []

    def record_passage(self, passage: VehicleStationPassage, timestamp: datetime) -> None:
        """Record a vehicle passage event and update WIP location."""
        vin = passage.vin
        station_id = passage.station_id

        if vin not in self._active_vehicles:
            self._active_vehicles[vin] = {
                "vin": vin,
                "current_station_id": station_id,
                "first_seen": timestamp,
                "last_updated": timestamp,
                "passages": [],
            }

        v_data = self._active_vehicles[vin]
        v_data["current_station_id"] = station_id
        v_data["last_updated"] = timestamp
        v_data["passages"].append(passage)

        # Update buffer counters if station is a Zone 4 final acceptance gate (completion)
        if station_id == "ST_INSP_40":
            self._completed_vehicles.append(self._active_vehicles.pop(vin))

    def record_station_entry(self, station_id: str, buffer_id: Optional[str] = None) -> None:
        """Increment buffer exit / station entry counter."""
        if buffer_id:
            if buffer_id not in self._buffer_counters:
                self._buffer_counters[buffer_id] = {"entries": 0, "exits": 0}
            self._buffer_counters[buffer_id]["exits"] += 1

    def record_station_exit(self, station_id: str, buffer_id: Optional[str] = None) -> None:
        """Increment buffer entry / station exit counter."""
        if buffer_id:
            if buffer_id not in self._buffer_counters:
                self._buffer_counters[buffer_id] = {"entries": 0, "exits": 0}
            self._buffer_counters[buffer_id]["entries"] += 1

    def get_estimated_buffer_depth(self, buffer_id: str) -> int:
        """Return estimated buffer depth bounded >= 0 (ADR-TWIN-007)."""
        counts = self._buffer_counters.get(buffer_id, {"entries": 0, "exits": 0})
        depth = counts["entries"] - counts["exits"]
        return max(0, depth)

    def record_quality_defect(self, defect_event: QualityEvent) -> None:
        """Register a detected quality defect against vehicle VIN and detection station."""
        self._quality_defects.append(defect_event)

    def record_operator_observation(self, op_event: OperatorObservation) -> None:
        """Register an operator observation note."""
        self._operator_notes.append(op_event)

    def get_active_vehicle(self, vin: str) -> Optional[Dict[str, Any]]:
        """Return active vehicle record or None."""
        return self._active_vehicles.get(vin)

    def get_station_wip_count(self, station_id: str) -> int:
        """Return count of active vehicles currently at target station."""
        return sum(1 for v in self._active_vehicles.values() if v.get("current_station_id") == station_id)

    @property
    def active_vehicle_count(self) -> int:
        return len(self._active_vehicles)

    @property
    def completed_vehicle_count(self) -> int:
        return len(self._completed_vehicles)

    @property
    def quality_defects(self) -> List[QualityEvent]:
        return list(self._quality_defects)

    @property
    def operator_notes(self) -> List[OperatorObservation]:
        return list(self._operator_notes)
