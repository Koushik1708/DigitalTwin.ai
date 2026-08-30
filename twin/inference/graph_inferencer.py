"""Temporal graph inferencing for LOW/NONE sensor coverage stations.

ADR-TWIN-004: Uses upstream exit timestamps, plant topology DAG, and nominal transit times
to project vehicle locations and infer operational states for stations lacking direct telemetry.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

from domain.enums import StationOperationalState, ProvenanceType, SensorTier
from domain.state import InferredState
from twin.inference.confidence_model import ConfidenceModel


class GraphInferencer:
    """Algorithmically estimates operational states for LOW and NONE coverage stations."""

    def __init__(self, confidence_model: Optional[ConfidenceModel] = None):
        self._confidence_model = confidence_model or ConfidenceModel(lambda_decay=0.001)

    def infer_station_state(
        self,
        station_id: str,
        sensor_tier: SensorTier,
        current_time: datetime,
        upstream_passage_time: Optional[datetime] = None,
        nominal_cycle_time_sec: float = 45.0,
        active_sensor_outage: bool = False,
        evidence_ids: Optional[List[str]] = None,
    ) -> InferredState:
        """Infer operational state for a station lacking direct telemetry."""
        ev_ids = evidence_ids or []

        if active_sensor_outage:
            return InferredState(
                operational_state=StationOperationalState.UNKNOWN,
                estimated_cycle_time_seconds=None,
                predicted_queue_buildup=0,
                confidence_score=0.0,
                provenance=ProvenanceType.INFERRED,
                inference_method="SENSOR_OUTAGE_SUPPRESSION_FALLBACK",
                evidence_ids=ev_ids,
            )

        # Baseline weight for tier
        base_confidence = self._confidence_model.get_baseline_weight(sensor_tier)

        if upstream_passage_time is not None:
            # Transit time propagation
            elapsed_sec = (current_time - upstream_passage_time).total_seconds()
            method = "UPSTREAM_TRANSIT_PROPAGATION"

            if elapsed_sec > nominal_cycle_time_sec * 2.0:
                inferred_op = StationOperationalState.BLOCKED
                est_ct = elapsed_sec
            elif elapsed_sec < nominal_cycle_time_sec * 0.5:
                inferred_op = StationOperationalState.STARVED
                est_ct = nominal_cycle_time_sec
            else:
                inferred_op = StationOperationalState.NORMAL
                est_ct = nominal_cycle_time_sec

            conf_score = self._confidence_model.calculate_confidence(
                sensor_tier, upstream_passage_time, current_time
            )
        else:
            inferred_op = StationOperationalState.UNKNOWN
            est_ct = nominal_cycle_time_sec
            conf_score = base_confidence
            method = "TOPOLOGY_DEFAULT_ESTIMATE"

        return InferredState(
            operational_state=inferred_op,
            estimated_cycle_time_seconds=float(est_ct),
            predicted_queue_buildup=0,
            confidence_score=max(0.0, min(1.0, float(conf_score))),
            provenance=ProvenanceType.INFERRED,
            inference_method=method,
            evidence_ids=ev_ids,
        )
