"""Unit tests for deterministic snapshot replay and canonical JSON SHA-256 hash equality."""

import pytest
import tempfile
from pathlib import Path

from simulator.production import ShiftOrchestrator
from twin import StreamIngestor, TwinGraphState
from twin.api.state_exporter import StateExporter


def test_deterministic_twin_replay_sha256_hash_equality():
    """Verify two independent ingestions of identical observation streams produce byte-identical SHA-256 snapshot hashes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        orch = ShiftOrchestrator(master_seed=42, output_dir=output_dir)
        summary = orch.run_shift(shift_duration_hours=0.2, dataset_id="DS_REPLAY_TEST")
        manifest = orch.export_dataset(summary, export_dir=output_dir / "ds")

        obs_file = output_dir / "ds" / "observations.jsonl"

        # Replay 1
        ingestor1 = StreamIngestor()
        twin1 = TwinGraphState()
        ingestor1.subscribe(twin1.handle_envelope)
        ingestor1.ingest_jsonl_file(obs_file)
        hash1 = StateExporter.compute_snapshot_hash(twin1)

        # Replay 2
        ingestor2 = StreamIngestor()
        twin2 = TwinGraphState()
        ingestor2.subscribe(twin2.handle_envelope)
        ingestor2.ingest_jsonl_file(obs_file)
        hash2 = StateExporter.compute_snapshot_hash(twin2)

        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex string length
