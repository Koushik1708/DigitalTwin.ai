"""Tests for Phase 1 contract compatibility with static simulator world model."""

import pytest
from domain.entities import Station as Phase1Station, Plant as Phase1Plant
from simulator.config import FactoryConfigLoader


def test_station_definition_maps_to_phase1_station_contract():
    """Verify that StationDefinition fields map cleanly to Phase 1 Station domain entity."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    st_def = wm.get_station("ST_BODY_07")
    
    # Map static definition to Phase 1 Station domain model
    phase1_st = Phase1Station(
        station_id=st_def.station_id,
        line_id=st_def.line_id,
        name=st_def.name,
        stage=st_def.stage,
        process_type=st_def.process_type,
        nominal_cycle_time_seconds=st_def.nominal_cycle_time_seconds,
        target_throughput_per_hour=st_def.target_throughput_per_hour,
        upstream_station_ids=st_def.upstream_station_ids,
        downstream_station_ids=st_def.downstream_station_ids,
        sensor_coverage_tier=st_def.sensor_coverage_tier,
        criticality=st_def.criticality,
        is_active=st_def.is_active,
    )
    
    assert phase1_st.station_id == "ST_BODY_07"
    assert phase1_st.stage.value == "BODY_CONSTRUCTION"
    assert phase1_st.sensor_coverage_tier.value == "HIGH"
