"""Real-Time Twin Graph State Store.

Constructs and updates the station-and-flow directed graph twin state
by consuming normalized EventEnvelope streams from StreamIngestor.
"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timezone

from domain.enums import EventType, SensorTier
from domain.events import EventEnvelope, VehicleStationPassage, TelemetryEvent, QualityEvent, OperatorObservation
from domain.state import StationState
from simulator.config import FactoryConfigLoader
from twin.state.station_tracker import StationTracker
from twin.state.wip_tracker import WIPTracker


class TwinGraphState:
    """Real-time station-and-flow graph digital twin state store."""

    def __init__(self, world_model: Optional[Any] = None):
        self._world = world_model or FactoryConfigLoader.load_canonical_world_model()
        self._wip_tracker = WIPTracker()
        self._station_trackers: Dict[str, StationTracker] = {}
        self._current_time: datetime = datetime(2026, 1, 1, 8, 0, 0, tzinfo=timezone.utc)
        self._event_count: int = 0

        # Initialize station trackers for all plant stations from world model
        for st in self._world.get_all_stations():
            self._station_trackers[st.station_id] = StationTracker(
                station_id=st.station_id,
                sensor_tier=st.sensor_coverage_tier,
                nominal_cycle_time_sec=st.nominal_cycle_time_seconds,
            )

    def handle_envelope(self, envelope: EventEnvelope) -> None:
        """Process a single reconciled EventEnvelope and update twin graph state."""
        self._event_count += 1
        self._current_time = envelope.event_timestamp
        evt_type = envelope.event_type

        payload = envelope.payload

        if evt_type == EventType.VEHICLE_ENTERED_STATION or evt_type == EventType.VEHICLE_EXITED_STATION:
            if "vin" in payload and "station_id" in payload:
                passage = VehicleStationPassage.model_validate(payload)
                self._wip_tracker.record_passage(passage, envelope.event_timestamp)
                st_id = passage.station_id
                if st_id in self._station_trackers:
                    self._station_trackers[st_id].update_passage(
                        cycle_time_sec=passage.actual_cycle_time_seconds,
                        timestamp=envelope.event_timestamp,
                        passage_id=passage.passage_id,
                    )
                    wip_cnt = self._wip_tracker.get_station_wip_count(st_id)
                    self._station_trackers[st_id].set_wip_count(wip_cnt)

        elif evt_type == EventType.TELEMETRY_RECORDED:
            if "station_id" in payload and "value" in payload:
                st_id = payload["station_id"]
                val = float(payload["value"])
                metric = payload.get("metric_type", "")
                if st_id in self._station_trackers:
                    is_ct = metric in ("CYCLE_TIME", "PROCESS_TIME")
                    self._station_trackers[st_id].update_telemetry(
                        metric_value=val,
                        timestamp=envelope.event_timestamp,
                        evidence_id=envelope.event_id,
                        is_cycle_time=is_ct,
                    )

        elif evt_type == EventType.DEFECT_DETECTED:
            try:
                q_evt = QualityEvent.model_validate(payload)
                self._wip_tracker.record_quality_defect(q_evt)
            except Exception:
                pass

        elif evt_type == EventType.OPERATOR_OBSERVATION:
            try:
                op_evt = OperatorObservation.model_validate(payload)
                self._wip_tracker.record_operator_observation(op_evt)
            except Exception:
                pass

    def get_station_state(self, station_id: str) -> Optional[StationState]:
        """Return StationState DTO for a target station."""
        tracker = self._station_trackers.get(station_id)
        if tracker:
            return tracker.build_station_state(self._current_time)
        return None

    def get_all_station_states(self) -> Dict[str, StationState]:
        """Return dictionary mapping station_id -> StationState DTO for all stations."""
        return {st_id: tracker.build_station_state(self._current_time) for st_id, tracker in self._station_trackers.items()}

    @property
    def wip_tracker(self) -> WIPTracker:
        return self._wip_tracker

    @property
    def station_trackers(self) -> Dict[str, StationTracker]:
        return self._station_trackers

    @property
    def current_time(self) -> datetime:
        return self._current_time

    @property
    def event_count(self) -> int:
        return self._event_count
