"""Simulation Master Configuration Pydantic schema for DigitalTwin.ai."""

from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, ConfigDict


class SimulationMasterConfig(BaseModel):
    """Configuration container for running discrete-event simulation sessions."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    master_seed: int = Field(default=42, description="Master seed for SeedSequence PCG64 multi-stream RNG")
    start_datetime_iso: str = Field(default="2026-01-01T08:00:00Z", description="Start datetime in ISO 8601 UTC format")
    duration_hours: float = Field(default=8.0, gt=0.0, description="Simulation run duration in hours")
    vehicle_injection_interval_seconds: float = Field(default=60.0, gt=0.0, description="Mean vehicle injection interval")
    vehicle_variant_mix: Dict[str, float] = Field(
        default_factory=lambda: {"SEDAN_STD": 0.5, "SUV_HYBRID": 0.3, "EV_CROSSOVER": 0.2},
        description="Variant distribution mix for generated vehicles",
    )
    cycletime_stochastic_sigma: float = Field(default=0.05, ge=0.0, le=0.5, description="LogNormal cycle time variability sigma")
