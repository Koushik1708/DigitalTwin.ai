"""Confidence scoring model and freshness decay math for state inferences.

ADR-TWIN-002: Exponential confidence freshness decay formula:
confidence(t) = tier_baseline * exp(-lambda * delta_t_seconds)

Baseline tier weights (INITIAL_ARCHITECTURE.md Section 4):
- HIGH: 1.0
- MEDIUM: 0.75
- LOW: 0.50
- NONE: 0.25
"""

import math
from datetime import datetime
from domain.enums import SensorTier


class ConfidenceModel:
    """Calculates confidence scores for station state inferences based on coverage tier and freshness decay."""

    BASELINE_WEIGHTS = {
        SensorTier.HIGH: 1.0,
        SensorTier.MEDIUM: 0.75,
        SensorTier.LOW: 0.50,
        SensorTier.NONE: 0.25,
    }

    def __init__(self, lambda_decay: float = 0.001):
        """Initialize confidence model with configurable decay parameter lambda (per second)."""
        self._lambda = max(0.0, lambda_decay)

    def calculate_confidence(
        self,
        sensor_tier: SensorTier,
        last_telemetry_timestamp: datetime,
        current_timestamp: datetime,
    ) -> float:
        """Calculate score bounded strictly in [0.0, 1.0] with exponential freshness decay."""
        base_weight = self.BASELINE_WEIGHTS.get(sensor_tier, 0.25)
        
        delta_seconds = (current_timestamp - last_telemetry_timestamp).total_seconds()
        if delta_seconds < 0:
            delta_seconds = 0.0

        decay_factor = math.exp(-self._lambda * delta_seconds)
        score = base_weight * decay_factor
        return max(0.0, min(1.0, float(score)))

    def get_baseline_weight(self, sensor_tier: SensorTier) -> float:
        """Return baseline tier weight without decay."""
        return self.BASELINE_WEIGHTS.get(sensor_tier, 0.25)
