"""Static world model dataclasses and Pydantic v2 schemas for DigitalTwin.ai."""

from typing import List, Dict, Optional, Set
from pydantic import BaseModel, Field, ConfigDict

from domain.enums import (
    StageType,
    SensorTier,
    StationCriticality,
    MetricType,
)


class PlantDefinition(BaseModel):
    """Static plant metadata."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    plant_id: str
    name: str
    location: str
    timezone: str = "UTC"


class ProductionLineDefinition(BaseModel):
    """Static production line metadata."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    line_id: str
    plant_id: str
    name: str
    topology_version: str = "1.0.0"


class SensorDefinition(BaseModel):
    """Static sensor instrumentation metadata."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    sensor_id: str
    station_id: str
    metric_type: MetricType
    unit: str
    coverage_tier: SensorTier
    sampling_interval_ms: int = Field(gt=0, default=1000)


class StationDefinition(BaseModel):
    """Static station configuration model.
    
    Contains strictly structural, physical, and instrumentation parameters.
    Does NOT contain dynamic state variables (e.g. current_state, queue depth, WIP).
    """
    model_config = ConfigDict(frozen=True, extra="forbid")

    station_id: str
    line_id: str
    name: str
    stage: StageType
    process_type: str
    nominal_cycle_time_seconds: float = Field(gt=0.0)
    target_throughput_per_hour: float = Field(gt=0.0)
    capacity: int = Field(default=1, ge=1)
    buffer_capacity: int = Field(default=5, ge=0)
    sensor_coverage_tier: SensorTier
    criticality: StationCriticality
    upstream_station_ids: List[str] = Field(default_factory=list)
    downstream_station_ids: List[str] = Field(default_factory=list)
    allowed_vehicle_variants: List[str] = Field(default_factory=list)
    is_subassembly_feeder: bool = False
    is_active: bool = True


class RouteDefinition(BaseModel):
    """Static vehicle variant routing path specification."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    route_id: str
    variant_id: str
    description: str
    entry_station_id: str
    exit_station_id: str
    station_sequence: List[str] = Field(min_length=2)


class FactoryDefinition(BaseModel):
    """Root container for static factory configuration."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    plant: PlantDefinition
    line: ProductionLineDefinition
    topology_version: str = "1.0.0"
    entry_station_ids: List[str] = Field(min_length=1)
    exit_station_ids: List[str] = Field(min_length=1)
    stations: List[StationDefinition] = Field(min_length=1)
    sensors: List[SensorDefinition] = Field(default_factory=list)
    routes: List[RouteDefinition] = Field(min_length=1)
