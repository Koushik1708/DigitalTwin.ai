"""Order reconciler for delayed and out-of-order observation event streams.

ADR-TWIN-001: Bounded 5-second ingestion window reconciliation.
Ensures deterministic ordering when observations carry variable ingestion delays and jitter.
"""

from typing import List, Optional
import heapq
from datetime import datetime

from domain.events import EventEnvelope


class OrderReconciler:
    """Reconciles out-of-order observation envelopes using a bounded ingestion window."""

    def __init__(self, window_seconds: float = 5.0):
        self._window_us = int(window_seconds * 1_000_000)
        self._buffer: List[tuple] = []
        self._sequence: int = 0
        self._max_ingestion_time_us: int = 0

    def add_envelope(self, envelope: EventEnvelope) -> List[EventEnvelope]:
        """Add an envelope to the reconciliation buffer and return ready (flushed) envelopes."""
        evt_time_us = self._datetime_to_us(envelope.event_timestamp)
        ingest_time_us = self._datetime_to_us(envelope.ingestion_timestamp)

        if ingest_time_us > self._max_ingestion_time_us:
            self._max_ingestion_time_us = ingest_time_us

        # Heap entry: (event_time_us, ingest_time_us, sequence, envelope)
        heapq.heappush(self._buffer, (evt_time_us, ingest_time_us, self._sequence, envelope))
        self._sequence += 1

        return self.flush_ready()

    def flush_ready(self) -> List[EventEnvelope]:
        """Flush envelopes whose event timestamp is older than (max_ingestion_time - window)."""
        watermark_us = self._max_ingestion_time_us - self._window_us
        flushed: List[EventEnvelope] = []

        while self._buffer and self._buffer[0][0] <= watermark_us:
            _, _, _, env = heapq.heappop(self._buffer)
            flushed.append(env)

        return flushed

    def flush_all(self) -> List[EventEnvelope]:
        """Force flush all buffered envelopes in deterministic event_timestamp order."""
        flushed: List[EventEnvelope] = []
        while self._buffer:
            _, _, _, env = heapq.heappop(self._buffer)
            flushed.append(env)
        return flushed

    def _datetime_to_us(self, dt: datetime) -> int:
        """Convert UTC datetime to microsecond timestamp relative to fixed epoch 2026-01-01."""
        base_epoch = datetime(2026, 1, 1, 8, 0, 0, tzinfo=dt.tzinfo)
        return int((dt - base_epoch).total_seconds() * 1_000_000)
