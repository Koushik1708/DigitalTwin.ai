"""Tests for factory configuration loading and determinism."""

import pytest
from simulator.config import FactoryConfigLoader, FactoryConfigError


def test_canonical_factory_loading():
    """Verify canonical 40-station factory.json loads cleanly and passes all validations."""
    world_model = FactoryConfigLoader.load_canonical_world_model()
    
    assert world_model.plant.plant_id == "PLANT_DETROIT_01"
    assert world_model.line.line_id == "LINE_MAIN_01"
    assert world_model.topology_version == "1.0.0"
    assert len(world_model.get_all_stations()) == 40
    assert len(world_model.entry_station_ids) == 3
    assert world_model.exit_station_ids == ["ST_INSP_40"]


def test_deterministic_configuration_loading():
    """Verify loading the same factory configuration multiple times yields identical world models."""
    wm1 = FactoryConfigLoader.load_canonical_world_model()
    wm2 = FactoryConfigLoader.load_canonical_world_model()
    
    assert wm1.topology_version == wm2.topology_version
    assert len(wm1.get_all_stations()) == len(wm2.get_all_stations())
    assert [s.station_id for s in wm1.get_all_stations()] == [s.station_id for s in wm2.get_all_stations()]
    assert wm1.topology.edge_count == wm2.topology.edge_count


def test_invalid_json_schema_rejection():
    """Verify malformed payload missing required fields is rejected with FactoryConfigError."""
    invalid_data = {
        "plant": {"plant_id": "P1", "name": "Test Plant", "location": "Detroit"},
        # Missing line, stations, entry_station_ids, exit_station_ids, etc.
    }
    with pytest.raises(FactoryConfigError) as exc_info:
        FactoryConfigLoader.load_from_dict(invalid_data)
    assert "schema validation failed" in str(exc_info.value)
