"""Unit tests for Ground-Truth Isolation enforcement in Digital Twin State Engine."""

import pytest

from domain.invariants import DomainInvariantError, assert_ground_truth_isolation
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from twin.ingestion import StreamIngestor


def test_ground_truth_isolation_assertion_rejects_ground_truth_snapshots():
    """Verify assert_ground_truth_isolation raises DomainInvariantError if GroundTruth enters Twin State logic."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)

    gt_snapshot = engine.create_snapshot()

    # Twin StreamIngestor must reject GroundTruth objects
    ingestor = StreamIngestor()
    with pytest.raises(DomainInvariantError, match="Ground truth state object leaked"):
        ingestor.ingest_envelope(gt_snapshot)  # Passing GT object directly to Twin!
