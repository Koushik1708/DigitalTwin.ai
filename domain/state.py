"""Domain state representation for DigitalTwin.ai.

INVARIANT 2 & 8: Observed State must remain strictly separate from Inferred State.
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict

from domain.enums import StationOperationalState, ProvenanceType


class ObservedState(BaseModel):
    """Directly measured station state backed by telemetry observations."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    operational_state: StationOperationalState
    current_cycle_time_seconds: float = Field(ge=0.0)
    wip_count: int = Field(ge=0)
    telemetry_count: int = Field(ge=0)
    last_telemetry_timestamp: Optional[datetime] = None


class InferredState(BaseModel):
    """Algorithmically estimated station state derived from neighbor graph / historical patterns."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    operational_state: StationOperationalState
    estimated_cycle_time_seconds: Optional[float] = Field(default=None, ge=0.0)
    predicted_queue_buildup: Optional[int] = None
    confidence_score: float = Field(ge=0.0, le=1.0)
    provenance: ProvenanceType = Field(default=ProvenanceType.INFERRED)
    inference_method: str
    evidence_ids: List[str] = Field(default_factory=list)


class StationState(BaseModel):
    """Dynamic station state combining observed telemetry and algorithmic inference."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    station_id: str
    timestamp: datetime
    observed_state: ObservedState
    inferred_state: InferredState
