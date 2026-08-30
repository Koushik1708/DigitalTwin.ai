"""Domain event models for DigitalTwin.ai."""

from datetime import datetime
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field, ConfigDict

from domain.enums import (
    ProvenanceType,
    OperatorObservationType,
    DefectSeverity,
    EventType,
)


class TelemetryEvent(BaseModel):
    """Raw un-manipulated sensor observation."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    correlation_id: str
    event_timestamp: datetime
    ingestion_timestamp: datetime
    station_id: str
    sensor_id: str
    metric_type: str
    value: float
    unit: str
    provenance: ProvenanceType = Field(default=ProvenanceType.DIRECT_SENSOR, frozen=True)
    data_quality_score: float = Field(ge=0.0, le=1.0, default=1.0)


class OperatorObservation(BaseModel):
    """Manual observation log from plant floor personnel."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str
    correlation_id: str
    event_timestamp: datetime
    ingestion_timestamp: datetime
    station_id: str
    observation_type: OperatorObservationType
    content: str
    operator_role: str
    provenance: ProvenanceType = Field(default=ProvenanceType.OPERATOR, frozen=True)


class VehicleStationPassage(BaseModel):
    """Vehicle interaction with a specific station (Passage History)."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    passage_id: str
    vin: str
    station_id: str
    entry_timestamp: datetime
    exit_timestamp: datetime
    actual_cycle_time_seconds: float = Field(ge=0.0)
    process_measurements: Dict[str, float] = Field(default_factory=dict)
    operator_observation_ids: List[str] = Field(default_factory=list)
    has_anomaly: bool = False
    anomaly_type: Optional[str] = None


class QualityEvent(BaseModel):
    """Defect detected during or after production inspection.
    
    INVARIANT 3: detection_station_id is where defect was physically observed.
    It DOES NOT automatically imply origin station (origin is inferred separately via CauseHypothesis).
    Detection and origin station MAY technically be the same station if evidence supports it.
    """
    model_config = ConfigDict(frozen=True, extra="forbid")

    quality_event_id: str
    vin: str
    detection_station_id: str
    detection_timestamp: datetime
    defect_type: str
    severity: DefectSeverity
    inspection_passed: bool
    evidence_ids: List[str] = Field(default_factory=list)


class EventEnvelope(BaseModel):
    """Common messaging envelope for ingested/emitted events."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    correlation_id: str
    event_type: EventType
    event_timestamp: datetime
    ingestion_timestamp: datetime
    source: str
    entity_id: str
    schema_version: str = "1.0.0"
    payload: Dict[str, Any]
