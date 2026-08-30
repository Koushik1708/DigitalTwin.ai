"""Data models and configuration DTOs for Phase 4 Flow Engine."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict

from domain.enums import SensorTier, StationOperationalState


class FlowAnalyzerConfig(BaseModel):
    """Configurable candidate parameters for FlowAnalyzer.
    
    NOTE: Parameters such as rolling_window_seconds, utilization_critical_threshold,
    degraded_cycle_time_threshold_pct, and queue_growth_threshold_vps are
    ENGINEERING CALIBRATION DECISIONS and are configured via this model.
    They are NOT source-backed mandatory specifications.
    """
    model_config = ConfigDict(frozen=True, extra="forbid")

    rolling_window_seconds: float = Field(default=180.0, gt=0.0)
    utilization_critical_threshold: float = Field(default=0.90, gt=0.0)
    degraded_cycle_time_threshold_pct: float = Field(default=0.20, ge=0.0)
    queue_growth_threshold_vps: float = Field(default=0.0, ge=0.0)
    min_telemetry_samples: int = Field(default=1, ge=0)


class StationFlowMetrics(BaseModel):
    """Deterministic station-level flow and bottleneck metrics."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    station_id: str
    timestamp: datetime
    sensor_tier: SensorTier
    operational_state: StationOperationalState

    # Observed Metrics
    observed_cycle_time_seconds: Optional[float] = None
    wip_count: int = Field(ge=0)

    # Inferred Metrics
    inferred_cycle_time_seconds: Optional[float] = None

    # Derived Metrics
    effective_cycle_time_seconds: float = Field(gt=0.0)
    nominal_cycle_time_seconds: float = Field(gt=0.0)
    service_rate_vps: float = Field(ge=0.0)  # vehicles per second
    arrival_rate_vps: float = Field(ge=0.0)  # vehicles per second
    utilization: float = Field(ge=0.0)
    queue_growth_rate_vps: float  # arrival_rate - service_rate
    cycle_time_drift: float  # (effective - nominal) / nominal
    estimated_upstream_buffer_depth: int = Field(ge=0)

    # Classification & Provenance
    is_bottleneck_candidate: bool
    is_fan_in_junction: bool = False
    fan_in_feeder_station_ids: List[str] = Field(default_factory=list)
    data_completeness: float = Field(ge=0.0, le=1.0)
    evidence_ids: List[str] = Field(default_factory=list)
    provenance_source: str
