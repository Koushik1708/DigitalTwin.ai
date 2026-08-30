"""Phase 4 Flow & Bottleneck Intelligence Engine package for DigitalTwin.ai.

Provides deterministic calculation of station-level flow metrics, queue accumulation,
sub-assembly fan-in analysis, and rolling window tracking across the plant topology.
"""

from twin.flow.exceptions import FlowAnalyzerError, InvalidStationError, InsufficientDataError
from twin.flow.models import FlowAnalyzerConfig, StationFlowMetrics
from twin.flow.windows import PassageWindowTracker
from twin.flow.topology import FlowTopologyAdapter
from twin.flow.metrics import (
    calculate_effective_cycle_time,
    calculate_service_rate,
    calculate_utilization,
    calculate_queue_growth_rate,
    calculate_cycle_time_drift,
)
from twin.flow.analyzer import FlowAnalyzer

__all__ = [
    "FlowAnalyzerError",
    "InvalidStationError",
    "InsufficientDataError",
    "FlowAnalyzerConfig",
    "StationFlowMetrics",
    "PassageWindowTracker",
    "FlowTopologyAdapter",
    "calculate_effective_cycle_time",
    "calculate_service_rate",
    "calculate_utilization",
    "calculate_queue_growth_rate",
    "calculate_cycle_time_drift",
    "FlowAnalyzer",
]
