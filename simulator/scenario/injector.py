"""Scenario injector for DigitalTwin.ai.

Parses declarative ScenarioConfig instances and schedules TIER_1_SCENARIO events
into the SimulatorEngine priority queue without directly mutating engine world state.
"""

from typing import Dict, Any, Union
import json
from pathlib import Path

from simulator.scenario.spec import ScenarioConfig, ScenarioEventSpec
from simulator.engine.events import ScenarioTriggerEvent, EventPriorityTier


class ScenarioInjector:
    """Parses scenario configs and injects scheduled TIER_1_SCENARIO events into SimulatorEngine."""

    def __init__(self, config: ScenarioConfig):
        self._config = config

    @property
    def config(self) -> ScenarioConfig:
        return self._config

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScenarioInjector":
        """Construct ScenarioInjector from raw dictionary payload."""
        config = ScenarioConfig.model_validate(data)
        return cls(config)

    @classmethod
    def from_json_file(cls, file_path: Union[str, Path]) -> "ScenarioInjector":
        """Construct ScenarioInjector from JSON file."""
        path = Path(file_path)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)

    def inject_into_engine(self, engine: Any) -> int:
        """Schedule all scenario events into the engine queue under TIER_1_SCENARIO.
        
        Returns count of scheduled events.
        """
        scheduled_count = 0
        for event_spec in self._config.events:
            scenario_event = ScenarioTriggerEvent(
                scheduled_timestamp_us=event_spec.trigger_time_us,
                priority_tier=EventPriorityTier.TIER_1_SCENARIO,
                action=event_spec.action.value,
                target_id=event_spec.target_id,
                payload=event_spec.payload,
            )
            engine.queue.schedule(scenario_event, engine.clock.current_time_us)
            scheduled_count += 1

        return scheduled_count
