"""Stream ingestor for live memory streams and observations.jsonl dataset files.

Enforces Ground-Truth Isolation (ADR-001) and validates Phase 1 EventEnvelope payloads.
"""

from typing import List, Optional, Callable, Dict, Any
import json
from pathlib import Path

from domain.events import EventEnvelope
from domain.invariants import assert_ground_truth_isolation, DomainInvariantError
from twin.ingestion.order_reconciler import OrderReconciler


class StreamIngestor:
    """Ingests normalized observation event streams and feeds reconciled envelopes to subscribers."""

    def __init__(self, reconciler: Optional[OrderReconciler] = None):
        self._reconciler = reconciler or OrderReconciler(window_seconds=5.0)
        self._subscribers: List[Callable[[EventEnvelope], None]] = []
        self._processed_count: int = 0
        self._malformed_count: int = 0

    def subscribe(self, handler: Callable[[EventEnvelope], None]) -> None:
        """Register a handler callback for reconciled EventEnvelopes."""
        self._subscribers.append(handler)

    def ingest_envelope(self, envelope: EventEnvelope) -> List[EventEnvelope]:
        """Ingest a single EventEnvelope, enforcing Ground Truth isolation and ordering."""
        # STRICT BOUNDARY INVARIANT: Assert envelope is not a GroundTruth object
        if type(envelope).__name__ in ("GroundTruthSnapshot", "GroundTruthStore"):
            raise DomainInvariantError("INVARIANT VIOLATION: Ground truth state object leaked into predictive/twin state engine!")
        assert_ground_truth_isolation(envelope)

        ready_envelopes = self._reconciler.add_envelope(envelope)
        for env in ready_envelopes:
            self._dispatch(env)
        return ready_envelopes

    def ingest_dict(self, payload_dict: Dict[str, Any]) -> List[EventEnvelope]:
        """Parse raw dictionary into validated EventEnvelope and ingest."""
        try:
            envelope = EventEnvelope.model_validate(payload_dict)
            return self.ingest_envelope(envelope)
        except Exception:
            self._malformed_count += 1
            return []

    def ingest_jsonl_file(self, file_path: Path) -> List[EventEnvelope]:
        """Ingest an entire observations.jsonl file sequentially."""
        if not file_path.exists():
            raise FileNotFoundError(f"Observation JSONL file not found: {file_path}")

        processed: List[EventEnvelope] = []
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line_str = line.strip()
                if not line_str:
                    continue
                try:
                    raw_dict = json.loads(line_str)
                    ready = self.ingest_dict(raw_dict)
                    processed.extend(ready)
                except json.JSONDecodeError:
                    self._malformed_count += 1

        # Flush any remaining items in reconciler at EOF
        remaining = self._reconciler.flush_all()
        for env in remaining:
            self._dispatch(env)
        processed.extend(remaining)

        return processed

    def flush(self) -> List[EventEnvelope]:
        """Force flush all buffered envelopes in reconciler."""
        remaining = self._reconciler.flush_all()
        for env in remaining:
            self._dispatch(env)
        return remaining

    def _dispatch(self, envelope: EventEnvelope) -> None:
        """Dispatch single reconciled envelope to registered subscribers."""
        self._processed_count += 1
        for sub in self._subscribers:
            sub(envelope)

    @property
    def processed_count(self) -> int:
        return self._processed_count

    @property
    def malformed_count(self) -> int:
        return self._malformed_count
