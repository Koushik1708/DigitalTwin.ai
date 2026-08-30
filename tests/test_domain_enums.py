"""Tests for domain enumerations and constraints."""

import pytest
from domain.enums import (
    StageType,
    StationOperationalState,
    SensorTier,
    ProvenanceType,
    PredictionType,
)


def test_stage_types():
    stages = [stage.value for stage in StageType]
    assert "BODY_CONSTRUCTION" in stages
    assert "PAINT" in stages
    assert "FINAL_ASSEMBLY" in stages
    assert "INSPECTION" in stages
    assert len(stages) == 4


def test_operational_states():
    states = [state.value for state in StationOperationalState]
    assert "NORMAL" in states
    assert "DEGRADED" in states
    assert "BLOCKED" in states
    assert "STARVED" in states
    assert "DOWN" in states
    assert "UNKNOWN" in states


def test_sensor_tiers():
    tiers = [tier.value for tier in SensorTier]
    assert set(tiers) == {"HIGH", "MEDIUM", "LOW", "NONE"}


def test_provenance_types():
    prov = [p.value for p in ProvenanceType]
    assert "DIRECT_SENSOR" in prov
    assert "OPERATOR" in prov
    assert "DERIVED" in prov
    assert "INFERRED" in prov
    assert "SIMULATION" in prov
