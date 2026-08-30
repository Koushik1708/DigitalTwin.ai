"""Vehicle arrival stream generator and subassembly feeder pairing engine for DigitalTwin.ai."""

from typing import Dict, List, Optional
import numpy as np

from simulator.world.factory import SimulatorWorldModel
from simulator.engine.core import SimulatorEngine


# Default production mix ratios
DEFAULT_VARIANT_MIX: Dict[str, float] = {
    "SEDAN_STD": 0.60,
    "SUV_HYBRID": 0.30,
    "EV_CROSSOVER": 0.10,
}


class VehicleArrivalGenerator:
    """Generates stochastic vehicle production streams and automatically pairs feeder subassemblies.
    
    ENFORCES INVARIANT 4:
    Uses engine.rng.vehicle_arrival_rng exclusively for random number generation.
    """

    def __init__(
        self,
        engine: SimulatorEngine,
        variant_mix: Optional[Dict[str, float]] = None,
        mean_inter_arrival_sec: float = 100.0,
    ):
        self._engine = engine
        self._world = engine._world
        self._mean_inter_arrival_sec = max(1.0, float(mean_inter_arrival_sec))
        
        mix = variant_mix or DEFAULT_VARIANT_MIX
        total_prob = sum(mix.values())
        if abs(total_prob - 1.0) > 1e-4:
            raise ValueError(f"Variant mix probabilities must sum to 1.0 (got {total_prob}).")
        
        self._variants: List[str] = list(mix.keys())
        self._probs: List[float] = [mix[v] for v in self._variants]

    @property
    def rng(self):
        """Return dedicated vehicle_arrival_rng from engine."""
        return self._engine.rng.vehicle_arrival_rng

    def select_variant(self) -> str:
        """Select a vehicle variant according to configured probability mix."""
        idx = self.rng.choice(len(self._variants), p=self._probs)
        return self._variants[idx]

    def inject_single_vehicle_with_feeders(self, vin_index: int, variant_id: Optional[str] = None) -> str:
        """Inject a main line vehicle and automatically pair feeder subassemblies at ST_BODY_04 and ST_FINAL_21."""
        variant = variant_id or self.select_variant()
        main_vin = f"V_{vin_index:05d}"
        body_feeder_vin = f"{main_vin}_SUB_BODY"
        final_feeder_vin = f"{main_vin}_SUB_FINAL"

        # 1. Main vehicle at entry station ST_BODY_01
        self._engine.inject_vehicle(
            vin=main_vin,
            variant_id=variant,
            entry_station_id="ST_BODY_01",
        )

        # 2. Body construction feeder at ST_BODY_04
        self._engine.inject_vehicle(
            vin=body_feeder_vin,
            variant_id=variant,
            entry_station_id="ST_BODY_04",
            intended_target_vin=main_vin,
        )

        # 3. Final assembly feeder at ST_FINAL_21
        self._engine.inject_vehicle(
            vin=final_feeder_vin,
            variant_id=variant,
            entry_station_id="ST_FINAL_21",
            intended_target_vin=main_vin,
        )

        return main_vin

    def schedule_shift_arrivals(self, duration_us: int, vin_start_index: int = 1) -> List[str]:
        """Schedule main vehicles and feeder subassemblies over a simulation time window."""
        injected_vins: List[str] = []
        current_time_us = self._engine.clock.current_time_us
        target_time_us = current_time_us + duration_us
        vin_idx = vin_start_index

        while current_time_us < target_time_us:
            # Advance engine clock to next arrival timestamp if needed
            if current_time_us > self._engine.clock.current_time_us:
                self._engine.run_until(current_time_us)

            variant = self.select_variant()
            main_vin = f"V_{vin_idx:05d}"
            body_feeder_vin = f"{main_vin}_SUB_BODY"
            final_feeder_vin = f"{main_vin}_SUB_FINAL"

            # Inject main and feeder vehicles using existing engine mechanism
            self._engine.inject_vehicle(main_vin, variant, "ST_BODY_01")
            self._engine.inject_vehicle(body_feeder_vin, variant, "ST_BODY_04", intended_target_vin=main_vin)
            self._engine.inject_vehicle(final_feeder_vin, variant, "ST_FINAL_21", intended_target_vin=main_vin)

            injected_vins.append(main_vin)
            vin_idx += 1

            # Sample exponential inter-arrival interval
            interval_sec = self.rng.exponential(self._mean_inter_arrival_sec)
            interval_us = int(round(interval_sec * 1_000_000))
            current_time_us += max(1_000_000, interval_us)

        return injected_vins
