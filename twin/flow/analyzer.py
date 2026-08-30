"""Flow Analyzer module for Phase 4 Flow & Bottleneck Intelligence Engine.

Performs deterministic calculation of station-level flow metrics, station utilization,
queue accumulation rates, cycle-time drift, and fan-in feeder synchronization.

Strictly READ-ONLY with respect to TwinGraphState and ground-truth isolated.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timezone

from domain.enums import EventType, SensorTier, StationOperationalState
from domain.events import EventEnvelope, VehicleStationPassage
from simulator.config import FactoryConfigLoader
from simulator.world.factory import SimulatorWorldModel
from twin.state.twin_graph import TwinGraphState
from twin.flow.exceptions import InvalidStationError
from twin.flow.models import FlowAnalyzerConfig, StationFlowMetrics
from twin.flow.windows import PassageWindowTracker
from twin.flow.topology import FlowTopologyAdapter
from twin.flow.metrics import (
    calculate_effective_cycle_time,
    calculate_service_rate,
    calculate_utilization,
    calculate_queue_growth_rate,
    calculate_cycle_time_drift,
)


class FlowAnalyzer:
    """Deterministic Flow Analyzer for vehicle assembly line digital twin state.
    
    Operates strictly from the Phase 3 TwinGraphState / Event boundary.
    Never mutates twin state objects or accesses simulator GroundTruthStore.
    """

    def __init__(
        self,
        config: Optional[FlowAnalyzerConfig] = None,
        world_model: Optional[SimulatorWorldModel] = None,
    ):
        self.config = config or FlowAnalyzerConfig()
        self._world = world_model or FactoryConfigLoader.load_canonical_world_model()
        self.topology_adapter = FlowTopologyAdapter(self._world)
        self.window_tracker = PassageWindowTracker(window_seconds=self.config.rolling_window_seconds)

    def record_event(self, envelope: EventEnvelope) -> None:
        """Observe stream event to update rolling window arrival passage history.
        
        Read-only observation method that does NOT mutate TwinGraphState.
        """
        evt_type = envelope.event_type
        if evt_type in (EventType.VEHICLE_ENTERED_STATION, EventType.VEHICLE_EXITED_STATION):
            payload = envelope.payload
            if "station_id" in payload:
                st_id = str(payload["station_id"])
                p_id = str(envelope.event_id)
                self.window_tracker.record_passage(st_id, envelope.event_timestamp, p_id)

    def analyze_station(
        self,
        station_id: str,
        twin_state: TwinGraphState,
    ) -> StationFlowMetrics:
        """Compute deterministic flow metrics for a target station from TwinGraphState snapshot."""
        st_state = twin_state.get_station_state(station_id)
        if st_state is None:
            raise InvalidStationError(f"Station ID '{station_id}' not found in TwinGraphState.")

        current_time = twin_state.current_time
        sensor_tier = twin_state.station_trackers[station_id].sensor_tier
        nominal_ct = self.topology_adapter.get_nominal_cycle_time(station_id)
        buffer_cap = self.topology_adapter.get_buffer_capacity(station_id)

        # 1. Observed & Inferred States
        obs = st_state.observed_state
        inf = st_state.inferred_state

        obs_ct = obs.current_cycle_time_seconds if obs.telemetry_count > 0 else None
        inf_ct = inf.estimated_cycle_time_seconds

        # 2. Derived Metrics Calculation
        eff_ct = calculate_effective_cycle_time(obs_ct, inf_ct, nominal_ct)
        service_rate = calculate_service_rate(eff_ct)

        # 3. Arrival Rate & Window Tracking
        arr_rate, completeness, evidence_ids = self.window_tracker.get_arrival_rate(
            station_id=station_id,
            current_time=current_time,
            nominal_cycle_time_sec=nominal_ct,
        )

        # Merge evidence IDs from station inferred state if available
        if inf.evidence_ids:
            for ev_id in inf.evidence_ids:
                if ev_id not in evidence_ids:
                    evidence_ids.append(ev_id)

        utilization = calculate_utilization(arr_rate, eff_ct)
        queue_growth = calculate_queue_growth_rate(arr_rate, service_rate)
        ct_drift = calculate_cycle_time_drift(eff_ct, nominal_ct)

        # 4. WIP & Option A Buffer Depth Estimation
        st_wip = twin_state.wip_tracker.get_station_wip_count(station_id)
        
        # Option A: Estimate upstream buffer depth from total active WIP vs station occupancy
        upstream_ids = self.topology_adapter.get_upstream_station_ids(station_id)
        if upstream_ids:
            # Buffer depth estimated as max(0, queue_growth * window) or WIP queue accumulation
            est_buffer_depth = max(0, int(round(max(0.0, queue_growth) * self.config.rolling_window_seconds)))
            est_buffer_depth = min(buffer_cap, est_buffer_depth)
        else:
            est_buffer_depth = 0  # Entry station has no upstream buffer

        # 5. Sub-Assembly Fan-In Inspection
        is_fan_in = self.topology_adapter.is_fan_in_station(station_id)
        feeder_ids = self.topology_adapter.get_fan_in_feeder_ids(station_id)

        # 6. Bottleneck Candidate Determination (Composite Calibration Criterion)
        # Evaluates three complementary metrics calculated by FlowAnalyzer:
        #   utilization >= utilization_critical_threshold (rho_critical = 0.90)
        #   AND cycle_time_drift >= degraded_cycle_time_threshold_pct (0.20)
        #   AND queue_growth_rate > queue_growth_threshold_vps (0.0)
        # Or explicit operational state degradation (DEGRADED with drift, or DOWN)
        is_composite_bottleneck = (
            utilization >= self.config.utilization_critical_threshold
            and ct_drift >= self.config.degraded_cycle_time_threshold_pct
            and queue_growth > self.config.queue_growth_threshold_vps
        )

        is_operational_degradation = (
            st_state.observed_state.operational_state == StationOperationalState.DEGRADED
            and ct_drift >= self.config.degraded_cycle_time_threshold_pct
        ) or (st_state.observed_state.operational_state == StationOperationalState.DOWN)

        is_feeder_degraded = False
        if is_fan_in and feeder_ids:
            for f_id in feeder_ids:
                f_state = twin_state.get_station_state(f_id)
                if f_state and f_state.observed_state.operational_state in (
                    StationOperationalState.DEGRADED,
                    StationOperationalState.DOWN,
                ):
                    is_feeder_degraded = True

        is_bottleneck = is_composite_bottleneck or is_operational_degradation or is_feeder_degraded

        provenance = (
            f"OBSERVED_TIER_{sensor_tier.value}"
            if sensor_tier in (SensorTier.HIGH, SensorTier.MEDIUM)
            else f"INFERRED_TIER_{sensor_tier.value}"
        )

        return StationFlowMetrics(
            station_id=station_id,
            timestamp=current_time,
            sensor_tier=sensor_tier,
            operational_state=st_state.observed_state.operational_state,
            observed_cycle_time_seconds=obs_ct,
            wip_count=st_wip,
            inferred_cycle_time_seconds=inf_ct,
            effective_cycle_time_seconds=eff_ct,
            nominal_cycle_time_seconds=nominal_ct,
            service_rate_vps=service_rate,
            arrival_rate_vps=arr_rate,
            utilization=utilization,
            queue_growth_rate_vps=queue_growth,
            cycle_time_drift=ct_drift,
            estimated_upstream_buffer_depth=est_buffer_depth,
            is_bottleneck_candidate=is_bottleneck,
            is_fan_in_junction=is_fan_in,
            fan_in_feeder_station_ids=feeder_ids,
            data_completeness=completeness,
            evidence_ids=evidence_ids,
            provenance_source=provenance,
        )

    def analyze_all_stations(
        self,
        twin_state: TwinGraphState,
    ) -> Dict[str, StationFlowMetrics]:
        """Compute flow metrics for all plant stations in deterministic station_id order."""
        station_ids = self.topology_adapter.get_all_station_ids()
        results: Dict[str, StationFlowMetrics] = {}
        for st_id in station_ids:
            results[st_id] = self.analyze_station(st_id, twin_state)
        return results
