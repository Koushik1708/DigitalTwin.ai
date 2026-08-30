"""Static sensor metadata query helper for DigitalTwin.ai.

NOTE: This module manages strictly STATIC instrumentation metadata (tiers, metric types, units).
It does NOT generate telemetry, simulate sensor readings, inject noise, or apply ingestion delays.
"""

from typing import List, Dict, Optional
from domain.enums import SensorTier, MetricType
from simulator.world.models import SensorDefinition, StationDefinition


class SensorRegistry:
    """Read-only query helper for static sensor metadata."""

    def __init__(self, sensors: List[SensorDefinition]):
        self._sensors = sensors
        self._station_sensor_map: Dict[str, List[SensorDefinition]] = {}
        for sensor in sensors:
            if sensor.station_id not in self._station_sensor_map:
                self._station_sensor_map[sensor.station_id] = []
            self._station_sensor_map[sensor.station_id].append(sensor)

    def get_sensors_for_station(self, station_id: str) -> List[SensorDefinition]:
        """Return list of static sensor definitions attached to a station."""
        return self._station_sensor_map.get(station_id, [])

    def get_sensors_by_tier(self, tier: SensorTier) -> List[SensorDefinition]:
        """Return all static sensor definitions matching a coverage tier."""
        return [s for s in self._sensors if s.coverage_tier == tier]

    def get_sensors_by_metric(self, metric_type: MetricType) -> List[SensorDefinition]:
        """Return all static sensor definitions measuring a specific metric type."""
        return [s for s in self._sensors if s.metric_type == metric_type]
