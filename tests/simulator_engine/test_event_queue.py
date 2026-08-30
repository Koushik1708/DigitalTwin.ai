"""Unit tests for EventPriorityQueue min-heap and priority tier tie-breaking."""

import pytest
from simulator.engine.event_queue import EventPriorityQueue
from simulator.engine.events import (
    EventPriorityTier,
    SimulationEvent,
    ProcessCompletedEvent,
    VehicleArrivalEvent,
    ObservationEmittedEvent,
)
from simulator.engine.exceptions import PastTimestampSchedulingError


def test_priority_queue_3tuple_sorting():
    """Verify queue sorts primarily by timestamp, secondarily by priority tier, tertiarily by sequence number."""
    pq = EventPriorityQueue()
    
    # Schedule events in reverse/mixed order for timestamp 100
    e_obs = ObservationEmittedEvent(scheduled_timestamp_us=100, priority_tier=EventPriorityTier.TIER_5_OBSERVATION_EMISSIONS)
    e_veh = VehicleArrivalEvent(scheduled_timestamp_us=100, priority_tier=EventPriorityTier.TIER_4_VEHICLE_MOVEMENT)
    e_proc = ProcessCompletedEvent(scheduled_timestamp_us=100, priority_tier=EventPriorityTier.TIER_2_PROCESS_EXECUTION)
    
    pq.schedule(e_obs, current_clock_us=0)
    pq.schedule(e_veh, current_clock_us=0)
    pq.schedule(e_proc, current_clock_us=0)
    
    # Process execution (TIER 2) must pop first at t=100
    p1 = pq.pop_next()
    assert isinstance(p1, ProcessCompletedEvent)
    
    # Vehicle movement (TIER 4) must pop second at t=100
    p2 = pq.pop_next()
    assert isinstance(p2, VehicleArrivalEvent)
    
    # Observation emission (TIER 5) must pop third at t=100
    p3 = pq.pop_next()
    assert isinstance(p3, ObservationEmittedEvent)


def test_same_timestamp_event_generation_sequence_ordering():
    """Verify that scheduling a new event at the same timestamp assigns next sequence number deterministically."""
    pq = EventPriorityQueue()
    
    # Event 1 at t=100, TIER 4
    e1 = VehicleArrivalEvent(scheduled_timestamp_us=100, priority_tier=EventPriorityTier.TIER_4_VEHICLE_MOVEMENT)
    e1_seq = pq.schedule(e1, current_clock_us=0)
    
    # Event 2 generated during t=100, also at t=100, TIER 4
    e2 = VehicleArrivalEvent(scheduled_timestamp_us=100, priority_tier=EventPriorityTier.TIER_4_VEHICLE_MOVEMENT)
    e2_seq = pq.schedule(e2, current_clock_us=100)
    
    assert e1_seq.sequence_number == 0
    assert e2_seq.sequence_number == 1
    
    p1 = pq.pop_next()
    p2 = pq.pop_next()
    assert p1.sequence_number == 0
    assert p2.sequence_number == 1


def test_reject_past_timestamp_scheduling():
    """Verify scheduling an event before current clock raises PastTimestampSchedulingError."""
    pq = EventPriorityQueue()
    e = VehicleArrivalEvent(scheduled_timestamp_us=50, priority_tier=EventPriorityTier.TIER_4_VEHICLE_MOVEMENT)
    
    with pytest.raises(PastTimestampSchedulingError) as exc_info:
        pq.schedule(e, current_clock_us=100)
    assert "in the past relative to current clock" in str(exc_info.value)
