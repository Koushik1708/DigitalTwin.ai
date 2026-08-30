"""Unit tests for SimulationClock module."""

import pytest
from simulator.engine.clock import SimulationClock


def test_clock_initialization_and_advancement():
    """Verify initial time is zero and advances monotonically."""
    clock = SimulationClock("2026-01-01T08:00:00Z")
    assert clock.current_time_us == 0
    assert clock.current_iso == "2026-01-01T08:00:00.000Z"

    clock.advance_to(1_000_000)  # 1 second
    assert clock.current_time_us == 1_000_000
    assert clock.current_iso == "2026-01-01T08:00:01.000Z"


def test_reject_backward_time_movement():
    """Verify attempting to advance clock to a prior timestamp raises ValueError."""
    clock = SimulationClock()
    clock.advance_to(5_000_000)
    
    with pytest.raises(ValueError) as exc_info:
        clock.advance_to(4_999_999)
    assert "Clock backward movement prohibited" in str(exc_info.value)


def test_equal_timestamp_advancement_allowed():
    """Verify advancing to the exact same timestamp is permitted."""
    clock = SimulationClock()
    clock.advance_to(10_000)
    clock.advance_to(10_000)
    assert clock.current_time_us == 10_000


def test_8_hour_simulation_clock_representation():
    """Verify clock handles 8-hour simulation microsecond timestamps without precision loss."""
    clock = SimulationClock("2026-01-01T08:00:00Z")
    eight_hours_us = 8 * 3600 * 1_000_000  # 28,800,000,000 us
    clock.advance_to(eight_hours_us)
    
    assert clock.current_time_us == 28_800_000_000
    assert clock.current_iso == "2026-01-01T16:00:00.000Z"
