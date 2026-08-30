"""Unit tests for TwinGraphState and 40-station topology graph state management."""

import pytest
from simulator.config import FactoryConfigLoader
from twin import TwinGraphState


def test_twin_graph_state_initializes_40_stations_from_canonical_topology():
    """Verify TwinGraphState initializes exact station trackers matching canonical topology."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    twin = TwinGraphState(world_model=wm)

    all_states = twin.get_all_station_states()
    assert len(all_states) == 40
    assert "ST_BODY_01" in all_states
    assert "ST_PAINT_11" in all_states
    assert "ST_FINAL_21" in all_states
    assert "ST_INSP_40" in all_states
