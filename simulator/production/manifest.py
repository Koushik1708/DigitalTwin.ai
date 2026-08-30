"""DatasetManifest schema model and BenchmarkDatasetGenerator export pipeline."""

import hashlib
import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from pydantic import BaseModel, Field, ConfigDict

from tests.test_json_schema_compliance import validate_json_schema


class DatasetManifest(BaseModel):
    """Metadata manifest describing a Phase 2 synthetic factory benchmark dataset."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    dataset_id: str
    simulator_version: str = "2.0.0-alpha"
    master_seed: int
    replay_context_hash: str
    shift_duration_hours: float = Field(ge=0.0)
    shift_duration_us: int = Field(ge=0)
    total_vehicles_injected: int = Field(ge=0)
    total_vehicles_completed: int = Field(ge=0)
    total_vehicles_unfinished: int = Field(ge=0)
    ground_truth_sha256: str
    observations_sha256: str
    ground_truth_record_count: int = Field(ge=0)
    observation_record_count: int = Field(ge=0)
    created_at_iso: Optional[str] = None


class BenchmarkDatasetGenerator:
    """Exports synchronized Phase 2 synthetic datasets (ground_truth.jsonl, observations.jsonl, dataset_manifest.json)."""

    @staticmethod
    def compute_file_sha256(file_path: Path) -> str:
        """Compute SHA-256 checksum of a file with normalized byte content."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    @staticmethod
    def count_lines(file_path: Path) -> int:
        """Count non-empty lines in a JSONL file."""
        if not file_path.exists():
            return 0
        with open(file_path, "r", encoding="utf-8") as f:
            return sum(1 for line in f if line.strip())

    @classmethod
    def export_dataset(
        cls,
        output_dir: Path,
        dataset_id: str,
        master_seed: int,
        replay_context_hash: str,
        shift_duration_us: int,
        total_injected: int,
        total_completed: int,
        gt_file: Path,
        obs_file: Path,
    ) -> DatasetManifest:
        """Package shift execution outputs into standardized benchmark dataset folder."""
        output_dir.mkdir(parents=True, exist_ok=True)

        target_gt = output_dir / "ground_truth.jsonl"
        target_obs = output_dir / "observations.jsonl"
        target_manifest = output_dir / "dataset_manifest.json"

        # 1. Normalize line endings and copy files to target directory if needed
        cls._copy_normalized_jsonl(gt_file, target_gt)
        cls._copy_normalized_jsonl(obs_file, target_obs)

        # 2. Compute SHA-256 checksums from finalized disk files
        gt_hash = cls.compute_file_sha256(target_gt)
        obs_hash = cls.compute_file_sha256(target_obs)

        gt_count = cls.count_lines(target_gt)
        obs_count = cls.count_lines(target_obs)

        # 3. Create DatasetManifest instance
        manifest = DatasetManifest(
            dataset_id=dataset_id,
            simulator_version="2.0.0-alpha",
            master_seed=master_seed,
            replay_context_hash=replay_context_hash,
            shift_duration_hours=round(shift_duration_us / 3_600_000_000.0, 4),
            shift_duration_us=shift_duration_us,
            total_vehicles_injected=total_injected,
            total_vehicles_completed=total_completed,
            total_vehicles_unfinished=max(0, total_injected - total_completed),
            ground_truth_sha256=gt_hash,
            observations_sha256=obs_hash,
            ground_truth_record_count=gt_count,
            observation_record_count=obs_count,
            created_at_iso=datetime.now(timezone.utc).isoformat(),
        )

        # 4. Serialize manifest with deterministic key sorting and validate against schema
        serialized_manifest = json.loads(manifest.model_dump_json())
        validate_json_schema(serialized_manifest, "dataset_manifest.json")

        with open(target_manifest, "w", encoding="utf-8") as f:
            json.dump(serialized_manifest, f, indent=2, sort_keys=True)
            f.write("\n")

        return manifest

    @staticmethod
    def _copy_normalized_jsonl(src: Path, dst: Path) -> None:
        """Copy JSONL file ensuring deterministic UTF-8 encoding and '\\n' line endings."""
        if not src.exists():
            with open(dst, "w", encoding="utf-8") as f:
                pass
            return

        with open(src, "r", encoding="utf-8") as f_in, open(dst, "w", encoding="utf-8", newline="\n") as f_out:
            for line in f_in:
                stripped = line.strip()
                if stripped:
                    # Re-parse and dump with sort_keys=True to guarantee byte determinism
                    data = json.loads(stripped)
                    f_out.write(json.dumps(data, sort_keys=True) + "\n")
