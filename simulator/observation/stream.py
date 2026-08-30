"""Canonical ObservationStream bus and JSONL sink adapter for DigitalTwin.ai.

Operates as the single internal event-stream abstraction for Phase 1 EventEnvelope payloads.
Filesystem persistence (JSONLObservationSink) is an optional output adapter.
"""

from typing import List, Dict, Any, Optional, Callable, Union
import json
from pathlib import Path

from domain.events import EventEnvelope


class ObservationStream:
    """Canonical in-memory bus for Phase 1 EventEnvelope observation payloads."""

    def __init__(self):
        self._events: List[EventEnvelope] = []
        self._listeners: List[Callable[[EventEnvelope], None]] = []

    @property
    def events(self) -> List[EventEnvelope]:
        """Return all captured EventEnvelope payloads in stream order."""
        return self._events

    def subscribe(self, listener: Callable[[EventEnvelope], None]) -> None:
        """Attach a subscriber callback listener to the observation stream."""
        self._listeners.append(listener)

    def emit(self, envelope: EventEnvelope) -> None:
        """Emit a Phase 1 EventEnvelope to memory and all registered listeners."""
        self._events.append(envelope)
        for listener in self._listeners:
            listener(envelope)


class JSONLObservationSink:
    """Optional file persistence output adapter for writing ObservationStream events to JSONL."""

    def __init__(self, file_path: Union[str, Path]):
        self._file_path = Path(file_path)
        self._file_path.parent.mkdir(parents=True, exist_ok=True)
        # Clear or initialize file
        with open(self._file_path, "w", encoding="utf-8") as f:
            pass

    def attach_to_stream(self, stream: ObservationStream) -> None:
        """Subscribe sink to an ObservationStream."""
        stream.subscribe(self._on_event)

    def _on_event(self, envelope: EventEnvelope) -> None:
        """Write EventEnvelope payload to JSONL file."""
        envelope_dict = envelope.model_dump(mode="json")
        with open(self._file_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(envelope_dict) + "\n")
