"""Observation policy and sensor coverage rules for DigitalTwin.ai."""

from typing import Dict, Any, Optional
from domain.enums import SensorTier


# Base ingestion delays in microseconds by sensor coverage tier
INGESTION_BASE_DELAY_US: Dict[SensorTier, int] = {
    SensorTier.HIGH: 50_000,       # 50 ms
    SensorTier.MEDIUM: 200_000,    # 200 ms
    SensorTier.LOW: 1_000_000,     # 1 second
    SensorTier.NONE: 0,
}


class ObservationPolicy:
    """Calculates ingestion delays and applies sensor coverage filters to physical simulation events."""

    @staticmethod
    def calculate_ingestion_timestamp_us(
        event_time_us: int,
        tier: SensorTier,
        jitter_us: int = 0,
        rng: Optional[Any] = None,
    ) -> int:
        """Calculate event ingestion timestamp ($t_{\text{ingest}} = t_{\text{event}} + \text{delay}_{\text{tier}} + \text{jitter}$)."""
        base_delay = INGESTION_BASE_DELAY_US.get(tier, 50_000)
        
        if rng is not None and base_delay > 0:
            # Jitter drawn uniformly from [0, 0.2 * base_delay]
            jitter_us = int(round(rng.uniform(0.0, 0.2 * base_delay)))

        ingest_time = event_time_us + base_delay + jitter_us
        return max(event_time_us, ingest_time)

    @staticmethod
    def is_sensor_coverage_allowed(tier: SensorTier, sensor_outage_active: bool = False) -> bool:
        """Return False if station tier is NONE or if active sensor outage is in effect."""
        if sensor_outage_active:
            return False
        return tier != SensorTier.NONE

    @staticmethod
    def apply_sensor_noise(nominal_value: float, std_dev_pct: float = 0.01, rng: Optional[Any] = None) -> float:
        """Apply Gaussian noise $\mathcal{N}(0, \sigma^2)$ to nominal sensor measurement value."""
        if rng is None or std_dev_pct <= 0.0:
            return nominal_value
        std_dev = abs(nominal_value) * std_dev_pct
        noise = rng.normal(0.0, std_dev)
        return float(nominal_value + noise)
