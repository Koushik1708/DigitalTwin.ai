"""Unit tests for GroundTruthStore evaluation logger and boundary isolation invariants."""

import pytest
import json
import tempfile
from pathlib import Path

from domain.invariants import assert_ground_truth_isolation, DomainInvariantError
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.engine.ground_truth import GroundTruthStore
from simulator.engine.state import GroundTruthSnapshot


def test_ground_truth_store_jsonl_output():
    """Verify GroundTruthStore records snapshots and writes un-redacted JSONL lines to file."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)

    with tempfile.TemporaryDirectory() as tmpdir:
        jsonl_file = Path(tmpdir) / "ground_truth.jsonl"
        store = GroundTruthStore(jsonl_file)
        engine.attach_ground_truth_store(store)

        engine.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
        engine.step()
        engine.step()

        assert len(store.snapshots) >= 2
        assert jsonl_file.exists()

        with open(jsonl_file, "r", encoding="utf-8") as f:
            lines = [json.loads(line) for line in f if line.strip()]

        assert len(lines) >= 2
        assert "stations" in lines[0]
        assert "vehicles" in lines[0]
        assert "ST_BODY_01" in lines[0]["stations"]


def test_ground_truth_snapshot_boundary_isolation():
    """Verify assert_ground_truth_isolation raises DomainInvariantError if ground truth leaks."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    snapshot = engine.create_snapshot()

    # Valid snapshot passes isolation check
    assert isinstance(snapshot, GroundTruthSnapshot)
    assert_ground_truth_isolation(snapshot)

    # Object with is_ground_truth attribute raises error
    class LeakyObject:
        is_ground_truth = True

    with pytest.raises(DomainInvariantError):
        assert_ground_truth_isolation(LeakyObject())

    # Object with SIMULATION_GROUND provenance raises error
    class LeakyProvenance:
        provenance = "SIMULATION_GROUND"

    with pytest.raises(DomainInvariantError):
        assert_ground_truth_isolation(LeakyProvenance())
