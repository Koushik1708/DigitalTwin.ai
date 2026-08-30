"""Scenario specification models for DigitalTwin.ai simulator."""

from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class ScenarioActionType(str, Enum):
    """Enumeration of valid scenario action triggers."""
    DEGRADE_CYCLE_TIME = "DEGRADE_CYCLE_TIME"
    INJECT_DEFECT = "INJECT_DEFECT"
    START_SENSOR_OUTAGE = "START_SENSOR_OUTAGE"
    END_SENSOR_OUTAGE = "END_SENSOR_OUTAGE"
    OPERATOR_OBSERVATION = "OPERATOR_OBSERVATION"


class ScenarioEventSpec(BaseModel):
    """Declarative specification for a single scenario trigger event."""
    trigger_time_us: int = Field(ge=0, description="Scheduled simulation microsecond timestamp")
    action: ScenarioActionType = Field(description="Scenario action type")
    target_id: str = Field(description="Target Station ID, Vehicle VIN, or Sensor ID")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Action payload parameters")


class ScenarioConfig(BaseModel):
    """Complete hashable scenario configuration specification."""
    scenario_id: str = Field(description="Unique scenario identification string")
    scenario_version: str = Field(default="1.0.0", description="Semantic scenario version")
    master_seed: Optional[int] = Field(default=None, description="Optional master seed override")
    events: List[ScenarioEventSpec] = Field(default_factory=list, description="Ordered list of scenario events")
