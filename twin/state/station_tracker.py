"""Station State Tracker and Operational FSM Reconstructor.

ADR-TWIN-003: Deterministic FSM precedence hierarchy:
DOWN > BLOCKED / STARVED > DEGRADED > NORMAL.

Maintains dual-layer ObservedState and InferredState definitions.
"""

from typing import Dict, Any, Optional, List
from datetime import datetime, timezone

from domain.enums import StationOperationalState, SensorTier, ProvenanceType
from domain.state import StationState, ObservedState, InferredState
from twin.inference.graph_inferencer import GraphInferencer
from twin.inference.confidence_model import ConfidenceModel


class StationTracker:
    """Tracks observed and inferred station states across all plant stations."""

    def __init__(
        self,
        station_id: str,
        sensor_tier: SensorTier,
        nominal_cycle_time_sec: float = 45.0,
        degraded_threshold_pct: float = 0.25,
        inferencer: Optional[GraphInferencer] = None,
    ):
        self.station_id = station_id
        self.sensor_tier = sensor_tier
        self.nominal_cycle_time_sec = nominal_cycle_time_sec
        self.degraded_threshold_pct = degraded_threshold_pct
        self._inferencer = inferencer or GraphInferencer()

        # Internal state metrics
        self._operational_state: StationOperationalState = StationOperationalState.NORMAL
        self._current_cycle_time_sec: float = nominal_cycle_time_sec
        self._wip_count: int = 0
        self._telemetry_count: int = 0
        self._last_telemetry_time: Optional[datetime] = None
        self._active_outage: bool = False
        self._evidence_ids: List[str] = []

    def update_telemetry(
        self,
        metric_value: float,
        timestamp: datetime,
        evidence_id: str,
        is_cycle_time: bool = True,
    ) -> None:
        """Update observed state from direct telemetry measurement."""
        self._telemetry_count += 1
        self._last_telemetry_time = timestamp
        self._evidence_ids.append(evidence_id)

        if is_cycle_time:
            self._current_cycle_time_sec = float(metric_value)

        self._reevaluate_fsm()

    def update_passage(self, cycle_time_sec: float, timestamp: datetime, passage_id: str) -> None:
        """Update observed state from vehicle passage event."""
        self._telemetry_count += 1
        self._last_telemetry_time = timestamp
        self._current_cycle_time_sec = float(cycle_time_sec)
        self._evidence_ids.append(passage_id)

        self._reevaluate_fsm()

    def set_sensor_outage(self, active: bool) -> None:
        """Set active sensor outage flag."""
        self._active_outage = active
        self._reevaluate_fsm()

    def set_wip_count(self, count: int) -> None:
        """Update current WIP count at station."""
        self._wip_count = max(0, count)

    def set_forced_down(self, is_down: bool) -> None:
        """Set forced equipment failure state (DOWN)."""
        if is_down:
            self._operational_state = StationOperationalState.DOWN
        else:
            self._reevaluate_fsm()

    def build_station_state(self, current_time: datetime) -> StationState:
        """Construct immutable StationState DTO containing observed_state and inferred_state."""
        last_t = self._last_telemetry_time or current_time

        # Observed State
        obs_state = ObservedState(
            operational_state=self._operational_state if not self._active_outage else StationOperationalState.UNKNOWN,
            current_cycle_time_seconds=self._current_cycle_time_sec,
            wip_count=self._wip_count,
            telemetry_count=self._telemetry_count,
            last_telemetry_timestamp=last_t,
        )

        # Inferred State (via GraphInferencer)
        inf_state = self._inferencer.infer_station_state(
            station_id=self.station_id,
            sensor_tier=self.sensor_tier,
            current_time=current_time,
            upstream_passage_time=self._last_telemetry_time,
            nominal_cycle_time_sec=self.nominal_cycle_time_sec,
            active_sensor_outage=self._active_outage,
            evidence_ids=list(self._evidence_ids[-5:]),
        )

        return StationState(
            station_id=self.station_id,
            timestamp=current_time,
            observed_state=obs_state,
            inferred_state=inf_state,
        )

    def _reevaluate_fsm(self) -> None:
        """Evaluate deterministic FSM precedence: DOWN > BLOCKED/STARVED > DEGRADED > NORMAL."""
        if self._operational_state == StationOperationalState.DOWN:
            return  # Highest precedence

        if self._active_outage:
            self._operational_state = StationOperationalState.UNKNOWN
            return

        # Check cycle time degradation threshold (nominal * (1 + threshold_pct))
        deg_threshold = self.nominal_cycle_time_sec * (1.0 + self.degraded_threshold_pct)
        if self._current_cycle_time_sec >= deg_threshold:
            self._operational_state = StationOperationalState.DEGRADED
        else:
            self._operational_state = StationOperationalState.NORMAL
