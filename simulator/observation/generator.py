"""Observation payload generator for DigitalTwin.ai.

STRICT READ-ONLY BOUNDARY INVARIANT:
ObservationGenerator receives immutable GroundTruthSnapshot DTOs and emits Phase 1 contract-compliant
EventEnvelope payloads. It MUST NOT and CANNOT mutate GroundTruthState.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timezone, timedelta
import uuid

from domain.enums import (
    StageType,
    SensorTier,
    ProvenanceType,
    MetricType,
    StationOperationalState,
    EventType,
    DefectSeverity,
    OperatorObservationType,
)
from domain.events import (
    EventEnvelope,
    TelemetryEvent,
    VehicleStationPassage,
    QualityEvent,
    OperatorObservation,
)
from domain.invariants import assert_ground_truth_isolation
from simulator.world.factory import SimulatorWorldModel
from simulator.engine.state import GroundTruthSnapshot
from simulator.observation.policy import ObservationPolicy


class ObservationGenerator:
    """Converts physical simulation events into Phase 1 contract-compliant EventEnvelopes using immutable GroundTruthSnapshot DTOs."""

    def __init__(self, world_model: SimulatorWorldModel, default_rng: Optional[Any] = None):
        self._world = world_model
        self._default_rng = default_rng

    def _make_id(self, prefix: str, rng: Optional[Any], length: int = 12) -> str:
        """Generate deterministic ID using component RNG stream. Raises ValueError if rng is None."""
        target_rng = rng or self._default_rng
        if target_rng is None or not hasattr(target_rng, "bytes"):
            raise ValueError(f"Deterministic RNG stream is required for {prefix} ID generation; got None.")
        raw_bytes = target_rng.bytes(16)
        hex_str = uuid.UUID(bytes=bytes(raw_bytes)).hex
        return f"{prefix}_{hex_str[:length]}"

    def generate_passage_envelope(
        self,
        event_dict: Dict[str, Any],
        ground_truth: GroundTruthSnapshot,
        rng: Optional[Any] = None,
    ) -> Optional[EventEnvelope]:
        """Generate Phase 1 VehicleStationPassage EventEnvelope from physical arrival/departure event."""
        assert_ground_truth_isolation(ground_truth)
        station_id = event_dict["event_data"]["station_id"]
        vehicle_vin = event_dict["event_data"]["vehicle_vin"]
        st_def = self._world.get_station(station_id)
        st_snapshot = ground_truth.stations.get(station_id, {})
        is_outage = st_snapshot.get("sensor_outage_active", False)

        if not ObservationPolicy.is_sensor_coverage_allowed(st_def.sensor_coverage_tier, sensor_outage_active=is_outage):
            return None

        event_time_us = event_dict["timestamp_us"]
        ingest_time_us = ObservationPolicy.calculate_ingestion_timestamp_us(
            event_time_us, st_def.sensor_coverage_tier, rng=rng
        )

        v_snapshot = ground_truth.vehicles.get(vehicle_vin, {})
        history = v_snapshot.get("passage_history", [])

        actual_dur_sec = st_def.nominal_cycle_time_seconds
        entry_time_us = max(0, event_time_us - int(round(actual_dur_sec * 1_000_000)))

        if history:
            for item in reversed(history):
                if item.get("station_id") == station_id:
                    dur_us = item.get("duration_us")
                    if dur_us and dur_us > 0:
                        actual_dur_sec = float(dur_us) / 1_000_000.0
                        e_us = item.get("entry_time_us")
                        if e_us is not None:
                            entry_time_us = e_us
                    break

        passage_payload = VehicleStationPassage(
            passage_id=self._make_id("PSG", rng, 12),
            vin=vehicle_vin,
            station_id=station_id,
            entry_timestamp=self._world_time_to_iso(entry_time_us),
            exit_timestamp=self._world_time_to_iso(event_time_us),
            actual_cycle_time_seconds=float(actual_dur_sec),
        )

        envelope = EventEnvelope(
            event_id=self._make_id("EVT", rng, 12),
            correlation_id=f"CORR_{vehicle_vin}",
            event_type=EventType.VEHICLE_ENTERED_STATION,
            event_timestamp=self._world_time_to_iso(event_time_us),
            ingestion_timestamp=self._world_time_to_iso(ingest_time_us),
            source="SIMULATOR",
            entity_id=vehicle_vin,
            payload=passage_payload.model_dump(mode="json"),
        )
        assert_ground_truth_isolation(envelope)
        return envelope

    def generate_telemetry_envelope(
        self,
        station_id: str,
        sensor_id: str,
        metric_type: MetricType,
        metric_value: float,
        unit: str,
        event_time_us: int,
        ground_truth: Optional[GroundTruthSnapshot] = None,
        rng: Optional[Any] = None,
    ) -> Optional[EventEnvelope]:
        """Generate Phase 1 TelemetryEvent EventEnvelope with sensor noise and outage suppression."""
        if ground_truth is not None:
            assert_ground_truth_isolation(ground_truth)
            st_snapshot = ground_truth.stations.get(station_id, {})
            is_outage = st_snapshot.get("sensor_outage_active", False)
        else:
            is_outage = False

        st_def = self._world.get_station(station_id)
        if not ObservationPolicy.is_sensor_coverage_allowed(st_def.sensor_coverage_tier, sensor_outage_active=is_outage):
            return None

        ingest_time_us = ObservationPolicy.calculate_ingestion_timestamp_us(
            event_time_us, st_def.sensor_coverage_tier, rng=rng
        )
        noisy_val = ObservationPolicy.apply_sensor_noise(metric_value, std_dev_pct=0.01, rng=rng)

        telemetry_payload = TelemetryEvent(
            event_id=self._make_id("EVT", rng, 12),
            correlation_id=f"CORR_{station_id}",
            event_timestamp=self._world_time_to_iso(event_time_us),
            ingestion_timestamp=self._world_time_to_iso(ingest_time_us),
            station_id=station_id,
            sensor_id=sensor_id,
            metric_type=metric_type.value,
            value=noisy_val,
            unit=unit,
            provenance=ProvenanceType.DIRECT_SENSOR,
        )

        envelope = EventEnvelope(
            event_id=self._make_id("ENV", rng, 12),
            correlation_id=f"CORR_{station_id}",
            event_type=EventType.TELEMETRY_RECORDED,
            event_timestamp=self._world_time_to_iso(event_time_us),
            ingestion_timestamp=self._world_time_to_iso(ingest_time_us),
            source="SIMULATOR",
            entity_id=sensor_id,
            payload=telemetry_payload.model_dump(mode="json"),
        )
        assert_ground_truth_isolation(envelope)
        return envelope

    def generate_quality_envelope(
        self,
        detection_station_id: str,
        vehicle_vin: str,
        defect_dict: Dict[str, Any],
        event_time_us: int,
        ground_truth: GroundTruthSnapshot,
        rng: Optional[Any] = None,
    ) -> EventEnvelope:
        """Generate Phase 1 QualityEvent EventEnvelope.
        
        CRITICAL BOUNDARY INVARIANT:
        Sets detection_station_id to the Zone 4 inspection station where defect was detected.
        origin_station_id is NEVER exposed in the emitted observation payload.
        """
        assert_ground_truth_isolation(ground_truth)
        st_def = self._world.get_station(detection_station_id)
        ingest_time_us = ObservationPolicy.calculate_ingestion_timestamp_us(
            event_time_us, st_def.sensor_coverage_tier, rng=rng
        )

        sev_str = defect_dict.get("severity_enum", "MAJOR")
        if isinstance(defect_dict.get("severity"), float):
            s_val = defect_dict["severity"]
            sev_str = "CRITICAL" if s_val >= 0.8 else ("MAJOR" if s_val >= 0.4 else "MINOR")

        quality_payload = QualityEvent(
            quality_event_id=self._make_id("QEVT", rng, 12),
            vin=vehicle_vin,
            detection_station_id=detection_station_id,
            detection_timestamp=self._world_time_to_iso(event_time_us),
            defect_type=defect_dict.get("defect_code", "DEF_QUALITY_AUDIT_FAIL"),
            severity=DefectSeverity(sev_str),
            inspection_passed=False,
            evidence_ids=[self._make_id("EVID", rng, 8)],
        )

        envelope = EventEnvelope(
            event_id=self._make_id("ENV", rng, 12),
            correlation_id=f"CORR_QUAL_{vehicle_vin}",
            event_type=EventType.DEFECT_DETECTED,
            event_timestamp=self._world_time_to_iso(event_time_us),
            ingestion_timestamp=self._world_time_to_iso(ingest_time_us),
            source="SIMULATOR",
            entity_id=vehicle_vin,
            payload=quality_payload.model_dump(mode="json"),
        )
        assert_ground_truth_isolation(envelope)
        return envelope

    def generate_operator_envelope(
        self,
        station_id: str,
        observation_type: OperatorObservationType,
        content: str,
        operator_role: str,
        event_time_us: int,
        ground_truth: GroundTruthSnapshot,
        rng: Optional[Any] = None,
    ) -> EventEnvelope:
        """Generate Phase 1 OperatorObservation EventEnvelope."""
        assert_ground_truth_isolation(ground_truth)
        st_def = self._world.get_station(station_id)
        ingest_time_us = ObservationPolicy.calculate_ingestion_timestamp_us(
            event_time_us, st_def.sensor_coverage_tier, jitter_us=500_000, rng=rng
        )

        op_payload = OperatorObservation(
            observation_id=self._make_id("OP", rng, 12),
            correlation_id=f"CORR_OP_{station_id}",
            event_timestamp=self._world_time_to_iso(event_time_us),
            ingestion_timestamp=self._world_time_to_iso(ingest_time_us),
            station_id=station_id,
            observation_type=observation_type,
            content=content,
            operator_role=operator_role,
            provenance=ProvenanceType.OPERATOR,
        )

        envelope = EventEnvelope(
            event_id=self._make_id("ENV", rng, 12),
            correlation_id=f"CORR_OP_{station_id}",
            event_type=EventType.OPERATOR_OBSERVATION,
            event_timestamp=self._world_time_to_iso(event_time_us),
            ingestion_timestamp=self._world_time_to_iso(ingest_time_us),
            source="SIMULATOR",
            entity_id=station_id,
            payload=op_payload.model_dump(mode="json"),
        )
        assert_ground_truth_isolation(envelope)
        return envelope

    def _world_time_to_iso(self, timestamp_us: int) -> datetime:
        """Convert microsecond timestamp to UTC datetime object."""
        base_dt = datetime(2026, 1, 1, 8, 0, 0, tzinfo=timezone.utc)
        return base_dt + timedelta(microseconds=timestamp_us)
