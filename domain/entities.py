"""Core domain entities for DigitalTwin.ai."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict

from domain.enums import (
    OperatingStatus,
    LineStatus,
    StageType,
    SensorTier,
    StationCriticality,
    VehicleStatus,
    MetricType,
)


class Plant(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    plant_id: str
    name: str
    location: str
    timezone: str = "UTC"
    operating_status: OperatingStatus = OperatingStatus.ACTIVE
    created_at: datetime


class ProductionLine(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    line_id: str
    plant_id: str
    name: str
    topology_version: str
    status: LineStatus = LineStatus.RUNNING
    created_at: datetime


class Station(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    station_id: str
    line_id: str
    name: str
    stage: StageType
    process_type: str
    nominal_cycle_time_seconds: float = Field(gt=0)
    target_throughput_per_hour: float = Field(gt=0)
    upstream_station_ids: List[str]
    downstream_station_ids: List[str]
    sensor_coverage_tier: SensorTier
    criticality: StationCriticality
    is_active: bool = True


class Sensor(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sensor_id: str
    station_id: str
    metric_type: MetricType
    unit: str
    is_healthy: bool = True
    coverage_tier: SensorTier


class Vehicle(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    vin: str
    model_id: str
    variant: str
    production_start_timestamp: datetime
    current_station_id: Optional[str] = None
    status: VehicleStatus = VehicleStatus.IN_PRODUCTION
