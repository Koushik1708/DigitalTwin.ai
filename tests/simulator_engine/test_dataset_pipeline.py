"""Unit tests for BenchmarkDatasetGenerator, SHA-256 checksum calculation, DatasetManifest schema compliance, and tamper detection."""

import pytest
import json
import tempfile
from pathlib import Path

from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.observation import ObservationGenerator
from simulator.engine.state import GroundTruthSnapshot
from simulator.production import ShiftOrchestrator, BenchmarkDatasetGenerator, DatasetManifest
from tests.test_json_schema_compliance import validate_json_schema


def test_dataset_export_and_sha256_hash_verification():
    """Verify export_dataset creates ground_truth.jsonl, observations.jsonl, and dataset_manifest.json with matching SHA-256 hashes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        base_dir = Path(tmpdir)
        orchestrator = ShiftOrchestrator(master_seed=42, output_dir=base_dir)
        summary = orchestrator.run_shift(shift_duration_hours=0.5, dataset_id="DS_VERIFY_01")

        export_dir = base_dir / "final_dataset"
        manifest = orchestrator.export_dataset(summary, export_dir=export_dir)

        assert isinstance(manifest, DatasetManifest)
        assert (export_dir / "ground_truth.jsonl").exists()
        assert (export_dir / "observations.jsonl").exists()
        assert (export_dir / "dataset_manifest.json").exists()

        computed_gt_hash = BenchmarkDatasetGenerator.compute_file_sha256(export_dir / "ground_truth.jsonl")
        computed_obs_hash = BenchmarkDatasetGenerator.compute_file_sha256(export_dir / "observations.jsonl")

        assert manifest.ground_truth_sha256 == computed_gt_hash
        assert manifest.observations_sha256 == computed_obs_hash


def test_dataset_manifest_schema_compliance():
    """Validate generated dataset_manifest.json against Phase 1 JSON Schema Draft 2020-12."""
    with tempfile.TemporaryDirectory() as tmpdir:
        base_dir = Path(tmpdir)
        orchestrator = ShiftOrchestrator(master_seed=42, output_dir=base_dir)
        summary = orchestrator.run_shift(shift_duration_hours=0.2, dataset_id="DS_SCHEMA_TEST")

        export_dir = base_dir / "exported_dataset"
        orchestrator.export_dataset(summary, export_dir=export_dir)

        manifest_file = export_dir / "dataset_manifest.json"
        with open(manifest_file, "r", encoding="utf-8") as f:
            manifest_dict = json.load(f)

        validate_json_schema(manifest_dict, "dataset_manifest.json")


def test_tamper_detection_sha256_mismatch():
    """NEGATIVE TEST: Verify modifying a byte in observations.jsonl causes computed SHA-256 hash mismatch."""
    with tempfile.TemporaryDirectory() as tmpdir:
        base_dir = Path(tmpdir)
        orchestrator = ShiftOrchestrator(master_seed=42, output_dir=base_dir)
        summary = orchestrator.run_shift(shift_duration_hours=0.1, dataset_id="DS_TAMPER_TEST")

        export_dir = base_dir / "tampered_dataset"
        manifest = orchestrator.export_dataset(summary, export_dir=export_dir)

        obs_file = export_dir / "observations.jsonl"
        
        # Tamper with file on disk
        with open(obs_file, "a", encoding="utf-8") as f:
            f.write("\n# TAMPERED LINE\n")

        new_computed_hash = BenchmarkDatasetGenerator.compute_file_sha256(obs_file)
        assert new_computed_hash != manifest.observations_sha256


def test_deterministic_sha256_equality_across_identical_runs():
    """Verify two independent runs with identical replay context produce byte-for-byte identical ground_truth.jsonl and observations.jsonl files."""
    with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
        dir1 = Path(tmp1)
        dir2 = Path(tmp2)

        orch1 = ShiftOrchestrator(master_seed=12345, output_dir=dir1)
        sum1 = orch1.run_shift(shift_duration_hours=0.2, dataset_id="RUN_1")
        manifest1 = orch1.export_dataset(sum1, export_dir=dir1 / "ds")

        orch2 = ShiftOrchestrator(master_seed=12345, output_dir=dir2)
        sum2 = orch2.run_shift(shift_duration_hours=0.2, dataset_id="RUN_2")
        manifest2 = orch2.export_dataset(sum2, export_dir=dir2 / "ds")

        # Compare ground_truth.jsonl and observations.jsonl byte-for-byte
        gt1_bytes = (dir1 / "ds" / "ground_truth.jsonl").read_bytes()
        gt2_bytes = (dir2 / "ds" / "ground_truth.jsonl").read_bytes()
        assert gt1_bytes == gt2_bytes

        obs1_bytes = (dir1 / "ds" / "observations.jsonl").read_bytes()
        obs2_bytes = (dir2 / "ds" / "observations.jsonl").read_bytes()
        assert obs1_bytes == obs2_bytes

        assert manifest1.ground_truth_sha256 == manifest2.ground_truth_sha256
        assert manifest1.observations_sha256 == manifest2.observations_sha256


def test_observation_generator_fails_fast_on_missing_rng():
    """Verify ObservationGenerator raises ValueError when called without a deterministic RNG, proving no silent uuid4 fallback."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    gen = ObservationGenerator(wm, default_rng=None)

    event_dict = {
        "event_data": {"station_id": "ST_BODY_01", "vehicle_vin": "V001"},
        "timestamp_us": 100_000,
    }
    snapshot = engine.create_snapshot()

    with pytest.raises(ValueError, match="Deterministic RNG stream is required"):
        gen.generate_passage_envelope(event_dict, snapshot, rng=None)



