"""Ground Truth Store and Evaluation Logger for DigitalTwin.ai.

Receives immutable GroundTruthSnapshot DTOs and provides a controlled evaluation sink
(writing un-redacted snapshots to ground_truth.jsonl).
"""

from typing import List, Dict, Any, Optional, Union
import json
from pathlib import Path

from simulator.engine.state import GroundTruthSnapshot


class GroundTruthStore:
    """Authoritative evaluation sink for un-redacted simulation ground truth."""

    def __init__(self, jsonl_path: Optional[Union[str, Path]] = None):
        self._snapshots: List[GroundTruthSnapshot] = []
        self._jsonl_path: Optional[Path] = Path(jsonl_path) if jsonl_path else None
        if self._jsonl_path:
            self._jsonl_path.parent.mkdir(parents=True, exist_ok=True)
            # Clear or initialize file
            with open(self._jsonl_path, "w", encoding="utf-8") as f:
                pass

    @property
    def snapshots(self) -> List[GroundTruthSnapshot]:
        """Return captured snapshot history."""
        return self._snapshots

    def record_snapshot(self, snapshot: GroundTruthSnapshot) -> None:
        """Record immutable GroundTruthSnapshot to memory and optional JSONL file sink."""
        self._snapshots.append(snapshot)
        if self._jsonl_path:
            snapshot_dict = snapshot.model_dump(mode="json")
            with open(self._jsonl_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(snapshot_dict) + "\n")
