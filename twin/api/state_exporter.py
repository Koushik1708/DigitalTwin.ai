"""State Exporter and Deterministic Snapshot Serializer.

ADR-TWIN-005: Canonical sorted-key JSON serialization for deterministic snapshot hashing.
Guarantees byte-for-byte SHA-256 replay equality across identical observation event streams.
"""

from typing import Dict, Any
import json
import hashlib

from domain.state import StationState
from twin.state.twin_graph import TwinGraphState


class StateExporter:
    """Exports TwinGraphState snapshots into canonical JSON DTOs and SHA-256 hashes."""

    @staticmethod
    def export_snapshot_dict(twin_state: TwinGraphState) -> Dict[str, Any]:
        """Export all station states into a structured dictionary."""
        all_states = twin_state.get_all_station_states()
        serialized_stations = {}
        for st_id, st_state in sorted(all_states.items()):
            serialized_stations[st_id] = json.loads(st_state.model_dump_json())

        return {
            "timestamp": twin_state.current_time.isoformat(),
            "event_count": twin_state.event_count,
            "active_wip_count": twin_state.wip_tracker.active_vehicle_count,
            "completed_wip_count": twin_state.wip_tracker.completed_vehicle_count,
            "stations": serialized_stations,
        }

    @staticmethod
    def serialize_canonical_json(twin_state: TwinGraphState) -> str:
        """Serialize snapshot to canonical JSON string with sorted keys (ADR-TWIN-005)."""
        snapshot_dict = StateExporter.export_snapshot_dict(twin_state)
        return json.dumps(snapshot_dict, sort_keys=True, indent=2)

    @staticmethod
    def compute_snapshot_hash(twin_state: TwinGraphState) -> str:
        """Compute SHA-256 checksum of canonical JSON snapshot representation."""
        canonical_json = StateExporter.serialize_canonical_json(twin_state)
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()
