"""Unit tests for WIPTracker vehicle location tracking and buffer depth estimation."""

import pytest
from datetime import datetime, timezone

from domain.events import VehicleStationPassage
from twin.state.wip_tracker import WIPTracker


def test_wip_tracker_tracks_active_vehicles_and_estimated_buffer_depth():
    """Verify WIPTracker tracks vehicle locations and buffer depth = entries - exits >= 0."""
    tracker = WIPTracker(max_completed_history=100)

    p1 = VehicleStationPassage(
        passage_id="PSG_001",
        vin="V001",
        station_id="ST_BODY_01",
        entry_timestamp=datetime(2026, 1, 1, 8, 0, 0, tzinfo=timezone.utc),
        exit_timestamp=datetime(2026, 1, 1, 8, 0, 45, tzinfo=timezone.utc),
        actual_cycle_time_seconds=45.0,
    )

    t0 = datetime(2026, 1, 1, 8, 0, 45, tzinfo=timezone.utc)
    tracker.record_passage(p1, t0)

    assert tracker.active_vehicle_count == 1
    assert tracker.get_station_wip_count("ST_BODY_01") == 1

    # Record buffer passage
    buf_id = "Q_ST_BODY_01_to_ST_BODY_02"
    tracker.record_station_exit("ST_BODY_01", buffer_id=buf_id)  # Vehicle exits ST1 -> enters buffer
    assert tracker.get_estimated_buffer_depth(buf_id) == 1

    tracker.record_station_entry("ST_BODY_02", buffer_id=buf_id)  # Vehicle exits buffer -> enters ST2
    assert tracker.get_estimated_buffer_depth(buf_id) == 0
