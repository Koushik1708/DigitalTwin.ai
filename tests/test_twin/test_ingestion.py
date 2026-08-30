"""Unit tests for StreamIngestor and observations.jsonl ingestion."""

import pytest
import tempfile
import json
from pathlib import Path
from datetime import datetime, timezone

from domain.events import EventEnvelope, TelemetryEvent
from domain.enums import EventType, MetricType, ProvenanceType
from twin.ingestion import StreamIngestor


def test_stream_ingestor_enforces_event_envelope_validation():
    """Verify StreamIngestor parses and validates EventEnvelopes, tracking malformed count."""
    ingestor = StreamIngestor()

    received: list = []
    ingestor.subscribe(lambda env: received.append(env))

    valid_dict = {
        "event_id": "EVT_000000000001",
        "correlation_id": "CORR_ST_BODY_01",
        "event_type": "TELEMETRY_RECORDED",
        "event_timestamp": "2026-01-01T08:00:00Z",
        "ingestion_timestamp": "2026-01-01T08:00:00.050Z",
        "source": "SIMULATOR",
        "entity_id": "SNS_ST01_01",
        "payload": {
            "event_id": "EVT_000000000001",
            "correlation_id": "CORR_ST_BODY_01",
            "event_timestamp": "2026-01-01T08:00:00Z",
            "ingestion_timestamp": "2026-01-01T08:00:00.050Z",
            "station_id": "ST_BODY_01",
            "sensor_id": "SNS_ST01_01",
            "metric_type": "CYCLE_TIME",
            "value": 45.0,
            "unit": "seconds",
            "provenance": "DIRECT_SENSOR",
        },
    }

    ingestor.ingest_dict(valid_dict)
    ingestor.flush()

    assert len(received) == 1
    assert received[0].entity_id == "SNS_ST01_01"
    assert ingestor.malformed_count == 0


def test_stream_ingestor_rejects_malformed_dicts():
    """Verify invalid payloads increment malformed count and are rejected."""
    ingestor = StreamIngestor()
    invalid_dict = {"invalid": "payload_missing_required_fields"}

    res = ingestor.ingest_dict(invalid_dict)
    assert len(res) == 0
    assert ingestor.malformed_count == 1
