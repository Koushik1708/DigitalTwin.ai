"""Priority min-heap event queue with 3-tuple tie-breaking for DigitalTwin.ai."""

import heapq
from typing import List, Optional, Tuple
from dataclasses import replace

from simulator.engine.events import SimulationEvent
from simulator.engine.exceptions import PastTimestampSchedulingError, MalformedEventError


class EventPriorityQueue:
    """Deterministic min-heap priority queue sorted by 3-tuple key:
        (scheduled_timestamp_us, priority_tier, sequence_number)
    
    Guarantees deterministic event ordering even when events share identical timestamps
    and priority tiers.
    """

    def __init__(self):
        self._heap: List[Tuple[int, int, int, SimulationEvent]] = []
        self._sequence_counter: int = 0

    def __len__(self) -> int:
        return len(self._heap)

    def is_empty(self) -> bool:
        """Check if queue has no pending events."""
        return len(self._heap) == 0

    @property
    def sequence_counter(self) -> int:
        """Current global sequence counter value."""
        return self._sequence_counter

    def schedule(self, event: SimulationEvent, current_clock_us: int = 0) -> SimulationEvent:
        """Schedule a new event into the priority queue.
        
        Assigns the next monotonic sequence number to the event.
        Raises PastTimestampSchedulingError if event.scheduled_timestamp_us < current_clock_us.
        """
        if event.scheduled_timestamp_us < current_clock_us:
            raise PastTimestampSchedulingError(
                f"Cannot schedule event '{type(event).__name__}' at timestamp {event.scheduled_timestamp_us} us, "
                f"which is in the past relative to current clock {current_clock_us} us."
            )

        seq = self._sequence_counter
        self._sequence_counter += 1

        # Attach sequence number to event copy
        event_with_seq = replace(event, sequence_number=seq)
        
        # Tuple key for heapq: (timestamp, priority_tier_int, sequence_number, event_obj)
        sort_tuple = (
            event_with_seq.scheduled_timestamp_us,
            int(event_with_seq.priority_tier),
            seq,
            event_with_seq,
        )

        heapq.heappush(self._heap, sort_tuple)
        return event_with_seq

    def pop_next(self) -> SimulationEvent:
        """Remove and return the next highest priority event from the queue.
        
        Raises IndexError if queue is empty.
        """
        if self.is_empty():
            raise IndexError("Cannot pop from an empty EventPriorityQueue.")
        
        _, _, _, event = heapq.heappop(self._heap)
        return event

    def peek_next(self) -> Optional[SimulationEvent]:
        """Return the next highest priority event without removing it, or None if empty."""
        if self.is_empty():
            return None
        return self._heap[0][3]

    def clear(self) -> None:
        """Clear all pending events and reset sequence counter."""
        self._heap.clear()
        self._sequence_counter = 0
