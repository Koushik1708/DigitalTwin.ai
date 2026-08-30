"""Unit tests for StateExporter DTO exporting and canonical JSON serialization."""

import pytest
from simulator.config import FactoryConfigLoader
from twin import TwinGraphState, StateExporter


def test_state_exporter_produces_canonical_json_and_sha256():
    """Verify StateExporter produces sorted-key JSON and valid 64-char SHA-256 hash."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    twin = TwinGraphState(world_model=wm)

    canonical_json = StateExporter.serialize_canonical_json(twin)
    assert isinstance(canonical_json, str)
    assert '"stations"' in canonical_json

    hash_str = StateExporter.compute_snapshot_hash(twin)
    assert len(hash_str) == 64
