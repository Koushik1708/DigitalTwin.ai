"""Tests for deterministic topology validation and failure rejection."""

import pytest
import copy
from simulator.config import FactoryConfigLoader, FactoryConfigError
from simulator.world.validation import (
    DuplicateStationError,
    UnknownStationError,
    InvalidTopologyError,
    InvalidZoneTransitionError,
)


def get_base_dict():
    raw = FactoryConfigLoader.load_canonical_world_model()._factory_def.model_dump()
    return raw


def test_reject_duplicate_station_ids():
    """Verify duplicate station IDs trigger DuplicateStationError."""
    data = get_base_dict()
    # Duplicate first station
    dup_st = copy.deepcopy(data["stations"][0])
    data["stations"].append(dup_st)
    
    with pytest.raises(FactoryConfigError) as exc_info:
        FactoryConfigLoader.load_from_dict(data)
    assert "Duplicate station ID" in str(exc_info.value)


def test_reject_unknown_upstream_reference():
    """Verify unknown upstream reference triggers UnknownStationError."""
    data = get_base_dict()
    data["stations"][1]["upstream_station_ids"] = ["ST_UNKNOWN_999"]
    
    with pytest.raises(FactoryConfigError) as exc_info:
        FactoryConfigLoader.load_from_dict(data)
    assert "references unknown upstream station" in str(exc_info.value)


def test_reject_backward_zone_transition():
    """Verify backward zone transition (PAINT -> BODY_CONSTRUCTION) triggers InvalidZoneTransitionError."""
    data = get_base_dict()
    # Add backward edge from PAINT station to BODY station
    for st in data["stations"]:
        if st["station_id"] == "ST_PAINT_11":
            st["downstream_station_ids"].append("ST_BODY_01")
            break
            
    with pytest.raises(FactoryConfigError) as exc_info:
        FactoryConfigLoader.load_from_dict(data)
    assert "Backward zone transition prohibited" in str(exc_info.value)


def test_reject_prohibited_cycle():
    """Verify cycles in assembly line DAG trigger InvalidTopologyError."""
    data = get_base_dict()
    # Introduce cycle: ST_BODY_02 -> ST_BODY_01 (ST_BODY_01 already leads to ST_BODY_02)
    for st in data["stations"]:
        if st["station_id"] == "ST_BODY_02":
            st["downstream_station_ids"].append("ST_BODY_01")
            break
            
    with pytest.raises(FactoryConfigError) as exc_info:
        FactoryConfigLoader.load_from_dict(data)
    assert "Prohibited cycle detected" in str(exc_info.value)
