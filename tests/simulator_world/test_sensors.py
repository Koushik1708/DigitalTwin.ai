"""Tests for static sensor configuration metadata."""

import pytest
from domain.enums import SensorTier, MetricType
from simulator.config import FactoryConfigLoader


def test_sensor_metadata_queries():
    """Verify static sensor definitions can be queried by station, tier, and metric type."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    
    st07_sensors = wm.get_sensors_for_station("ST_BODY_07")
    assert len(st07_sensors) == 1
    assert st07_sensors[0].metric_type == MetricType.TORQUE
    assert st07_sensors[0].coverage_tier == SensorTier.HIGH
    
    high_sensors = wm._sensor_registry.get_sensors_by_tier(SensorTier.HIGH)
    assert len(high_sensors) == 16
    
    torque_sensors = wm._sensor_registry.get_sensors_by_metric(MetricType.TORQUE)
    assert len(torque_sensors) >= 3
