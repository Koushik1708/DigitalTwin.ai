"""Tests for station definition model and static vs. dynamic separation."""

import pytest
from domain.enums import StageType, SensorTier
from simulator.config import FactoryConfigLoader


def test_station_count_and_zone_distribution():
    """Verify exact station count of 40 and 4 production zones."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    stations = wm.get_all_stations()
    
    assert len(stations) == 40
    
    body_stations = wm.get_stations_by_zone(StageType.BODY_CONSTRUCTION)
    paint_stations = wm.get_stations_by_zone(StageType.PAINT)
    final_stations = wm.get_stations_by_zone(StageType.FINAL_ASSEMBLY)
    insp_stations = wm.get_stations_by_zone(StageType.INSPECTION)
    
    assert len(body_stations) == 10
    assert len(paint_stations) == 10
    assert len(final_stations) == 14
    assert len(insp_stations) == 6
    assert len(body_stations) + len(paint_stations) + len(final_stations) + len(insp_stations) == 40


def test_static_dynamic_separation():
    """Verify station definition contains ONLY static metadata and zero dynamic simulation state."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    st = wm.get_station("ST_BODY_07")
    
    # Assert static attributes exist
    assert st.nominal_cycle_time_seconds > 0
    assert st.capacity >= 1
    assert st.buffer_capacity >= 0
    assert isinstance(st.sensor_coverage_tier, SensorTier)
    
    # Assert dynamic simulation attributes DO NOT exist on static model
    dynamic_attributes = ["current_state", "wip_list", "queue", "elapsed_time", "is_blocked", "is_starved"]
    for attr in dynamic_attributes:
        assert not hasattr(st, attr), f"Static station model must not contain dynamic attribute '{attr}'"
