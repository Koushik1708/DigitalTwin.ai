"""Tests for Invariants 6 & 7: ISO-8601 UTC timestamps, correlation_id, and passage event chronology."""

from datetime import datetime, timezone, timedelta
import pytest

from domain import (
    VehicleStationPassage,
    EventEnvelope,
    EventType,
    TelemetryEvent,
)


def test_vehicle_station_passage_chronology():
    now = datetime.now(timezone.utc)
    entry_time = now
    exit_time = now + timedelta(seconds=62.5)

    passage = VehicleStationPassage(
        passage_id="PAS-7701",
        vin="VIN-2026-001",
        station_id="ST-05",
        entry_timestamp=entry_time,
        exit_timestamp=exit_time,
        actual_cycle_time_seconds=62.5,
        has_anomaly=False,
    )

    assert passage.entry_timestamp < passage.exit_timestamp
    assert (passage.exit_timestamp - passage.entry_timestamp).total_seconds() == 62.5


def test_event_envelope_dual_timestamps_and_correlation_id():
    now = datetime.now(timezone.utc)
    ingest_time = now + timedelta(milliseconds=15)

    envelope = EventEnvelope(
        event_id="EVT-001",
        correlation_id="CORR-FLOW-900",
        event_type=EventType.VEHICLE_ENTERED_STATION,
        event_timestamp=now,
        ingestion_timestamp=ingest_time,
        source="SIMULATOR_BUS",
        entity_id="VIN-2026-001",
        schema_version="1.0.0",
        payload={"station_id": "ST-01"},
    )

    assert envelope.event_id == "EVT-001"
    assert envelope.correlation_id == "CORR-FLOW-900"
    assert envelope.event_timestamp <= envelope.ingestion_timestamp
    assert envelope.schema_version == "1.0.0"


def test_telemetry_event_dual_timestamps():
    now = datetime.now(timezone.utc)
    ingest = now + timedelta(milliseconds=5)

    te = TelemetryEvent(
        event_id="TE-501",
        correlation_id="CORR-FLOW-900",
        event_timestamp=now,
        ingestion_timestamp=ingest,
        station_id="ST-12",
        sensor_id="SNS-CT-12",
        metric_type="CYCLE_TIME",
        value=67.0,
        unit="seconds",
        data_quality_score=1.0,
    )

    assert te.event_timestamp == now
    assert te.ingestion_timestamp == ingest
    assert te.correlation_id == "CORR-FLOW-900"
