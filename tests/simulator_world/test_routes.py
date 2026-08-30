"""Tests for vehicle route validation and multi-variant routing."""

import pytest
import copy
from simulator.config import FactoryConfigLoader, FactoryConfigError


def test_canonical_routes_valid():
    """Verify standard routes for SEDAN_STD, SUV_HYBRID, and EV_CROSSOVER validate cleanly."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    routes = wm.get_all_routes()
    
    assert len(routes) == 3
    route_variants = {r.variant_id for r in routes}
    assert route_variants == {"SEDAN_STD", "SUV_HYBRID", "EV_CROSSOVER"}
    
    for route in routes:
        assert route.entry_station_id == "ST_BODY_01"
        assert route.exit_station_id == "ST_INSP_40"
        assert route.station_sequence[0] == "ST_BODY_01"
        assert route.station_sequence[-1] == "ST_INSP_40"


def test_reject_route_with_disconnected_step():
    """Verify route specifying non-adjacent station jump is rejected."""
    raw = FactoryConfigLoader.load_canonical_world_model()._factory_def.model_dump()
    # Jump from ST_BODY_01 directly to ST_PAINT_11 (skipping intermediate stations)
    raw["routes"][0]["station_sequence"] = ["ST_BODY_01", "ST_PAINT_11", "ST_INSP_40"]
    raw["routes"][0]["entry_station_id"] = "ST_BODY_01"
    raw["routes"][0]["exit_station_id"] = "ST_INSP_40"
    
    with pytest.raises(FactoryConfigError) as exc_info:
        FactoryConfigLoader.load_from_dict(raw)
    assert "specifies invalid route step" in str(exc_info.value)


def test_reject_route_traversing_pure_subassembly_feeder():
    """Verify main chassis vehicle route is rejected if it includes a sub-assembly feeder station."""
    raw = FactoryConfigLoader.load_canonical_world_model()._factory_def.model_dump()
    # Mark ST_BODY_02 (which is already in main route sequence after ST_BODY_01) as feeder station
    for st in raw["stations"]:
        if st["station_id"] == "ST_BODY_02":
            st["is_subassembly_feeder"] = True
            break
    
    with pytest.raises(FactoryConfigError) as exc_info:
        FactoryConfigLoader.load_from_dict(raw)
    assert "marked as a feeder sub-assembly station" in str(exc_info.value)

