"""Unit tests for OrderReconciler and out-of-order event stream handling."""

import pytest
from datetime import datetime, timezone

from domain.events import EventEnvelope
from domain.enums import EventType
from twin.ingestion import OrderReconciler


def _make_env(evt_time_str: str, ingest_time_str: str, entity_id: str) -> EventEnvelope:
    return EventEnvelope(
        event_id=f"EVT_{entity_id}",
        correlation_id=f"CORR_{entity_id}",
        event_type=EventType.TELEMETRY_RECORDED,
        event_timestamp=datetime.fromisoformat(evt_time_str),
        ingestion_timestamp=datetime.fromisoformat(ingest_time_str),
        source="SIMULATOR",
        entity_id=entity_id,
        payload={},
    )


def test_order_reconciler_reorders_out_of_order_events():
    """Verify OrderReconciler flushes events in strict event_timestamp order despite out-of-order arrival."""
    reconciler = OrderReconciler(window_seconds=2.0)

    env1 = _make_env("2026-01-01T08:00:01Z", "2026-01-01T08:00:01.100Z", "ENV1")
    env2 = _make_env("2026-01-01T08:00:00Z", "2026-01-01T08:00:01.200Z", "ENV2")  # Earlier event arrived second!

    reconciler.add_envelope(env1)
    reconciler.add_envelope(env2)

    flushed = reconciler.flush_all()
    assert len(flushed) == 2
    assert flushed[0].entity_id == "ENV2"  # Earlier event_timestamp comes first
    assert flushed[1].entity_id == "ENV1"
