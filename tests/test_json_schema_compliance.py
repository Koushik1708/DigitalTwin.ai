"""Tests for bi-directional compliance between Pydantic domain models and JSON Schema Draft 2020-12 schemas."""

import json
from pathlib import Path
from datetime import datetime, timezone
import pytest
import jsonschema
from pydantic import ValidationError

from domain import (
    Plant,
    ProductionLine,
    Station,
    OperatingStatus,
    LineStatus,
    StageType,
    SensorTier,
    StationCriticality,
    StationOperationalState,
    ObservedState,
    InferredState,
    StationState,
    ProvenanceType,
    TelemetryEvent,
)

SCHEMA_DIR = Path(__file__).parent.parent / "schemas" / "json" / "v1"


def get_schema_store() -> dict:
    """Build a schema store dictionary for resolving relative $ref pointers."""
    store = {}
    for json_file in SCHEMA_DIR.glob("**/*.json"):
        with open(json_file, "r", encoding="utf-8") as f:
            schema_data = json.load(f)
            if "$id" in schema_data:
                store[schema_data["$id"]] = schema_data
            rel_path = str(json_file.relative_to(SCHEMA_DIR)).replace("\\", "/")
            store[rel_path] = schema_data
    return store


SCHEMA_STORE = get_schema_store()


def validate_json_schema(instance: dict, schema_filename: str) -> None:
    """Validate a python dict payload against a Draft 2020-12 schema."""
    schema_path = SCHEMA_DIR / schema_filename
    with open(schema_path, "r", encoding="utf-8") as f:
        schema_data = json.load(f)
    
    resolver = jsonschema.validators.RefResolver(
        base_uri=SCHEMA_DIR.as_uri() + "/",
        referrer=schema_data,
        store=SCHEMA_STORE,
    )
    validator = jsonschema.Draft202012Validator(schema_data, resolver=resolver)
    validator.validate(instance)


def test_plant_bidirectional_validation():
    # PATH A: Valid Raw JSON -> Pydantic Validation
    raw_json_payload = {
        "plant_id": "PLANT-01",
        "name": "Detroit Assembly Plant Alpha",
        "location": "Detroit, MI",
        "timezone": "UTC",
        "operating_status": "ACTIVE",
        "created_at": "2026-08-29T12:00:00Z"
    }
    plant_obj = Plant.model_validate(raw_json_payload)
    assert plant_obj.plant_id == "PLANT-01"

    # PATH B: Pydantic Model Dump -> JSON Schema 2020-12 Validation
    serialized_dict = json.loads(plant_obj.model_dump_json())
    validate_json_schema(serialized_dict, "plant.json")


def test_invalid_plant_payload_rejected():
    # Invalid operating status in raw JSON fails Pydantic validation
    invalid_raw_json = {
        "plant_id": "PLANT-01",
        "name": "Detroit Plant",
        "location": "Detroit",
        "timezone": "UTC",
        "operating_status": "INVALID_STATUS",
        "created_at": "2026-08-29T12:00:00Z"
    }
    with pytest.raises(ValidationError):
        Plant.model_validate(invalid_raw_json)

    # Invalid operating status in dict fails JSON schema validation
    with pytest.raises(jsonschema.ValidationError):
        validate_json_schema(invalid_raw_json, "plant.json")


def test_station_bidirectional_validation():
    station_payload = {
        "station_id": "ST-12",
        "line_id": "LINE-01",
        "name": "Main Chassis Marriage Station",
        "stage": "FINAL_ASSEMBLY",
        "process_type": "AUTOMATED_MARRIAGE",
        "nominal_cycle_time_seconds": 58.0,
        "target_throughput_per_hour": 62.0,
        "upstream_station_ids": ["ST-11"],
        "downstream_station_ids": ["ST-13"],
        "sensor_coverage_tier": "HIGH",
        "criticality": "CRITICAL",
        "is_active": True
    }
    
    # Path A
    st_obj = Station.model_validate(station_payload)
    assert st_obj.station_id == "ST-12"

    # Path B
    serialized = json.loads(st_obj.model_dump_json())
    validate_json_schema(serialized, "station.json")


def test_telemetry_event_bidirectional_validation():
    now = datetime.now(timezone.utc)
    te = TelemetryEvent(
        event_id="TE-101",
        correlation_id="CORR-FLOW-100",
        event_timestamp=now,
        ingestion_timestamp=now,
        station_id="ST-05",
        sensor_id="SNS-CT-05",
        metric_type="CYCLE_TIME",
        value=62.4,
        unit="seconds",
        provenance=ProvenanceType.DIRECT_SENSOR,
        data_quality_score=0.99,
    )

    serialized = json.loads(te.model_dump_json())
    validate_json_schema(serialized, "telemetry_event.json")
