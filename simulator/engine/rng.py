"""Component-isolated multi-stream RNG manager for DigitalTwin.ai."""

from typing import Dict, List, Optional
import numpy as np
from numpy.random import Generator, PCG64, SeedSequence


class SimulationRNGManager:
    """Manages independent, deterministic Random Number Generator (RNG) streams for simulation components.
    
    Uses NumPy SeedSequence to spawn isolated PCG64 bit generators for:
    - Vehicle arrival jitter
    - Per-station cycle time variability
    - Per-station equipment failure/degradation timing
    - Per-sensor measurement noise
    
    ISOLATION GUARANTEE:
    Drawing numbers from station A's RNG stream has zero effect on station B's RNG stream.
    """

    def __init__(self, master_seed: int = 42, station_ids: Optional[List[str]] = None, sensor_ids: Optional[List[str]] = None):
        self._master_seed = master_seed
        self._seed_seq = SeedSequence(master_seed)
        
        # Spawn top-level child seed sequences
        # 0: Vehicle arrivals, 1: Station cycletimes, 2: Station equipment, 3: Sensor noise, 4: Scenario events
        child_seeds = self._seed_seq.spawn(5)
        
        # 1. Vehicle Arrival Generator
        self.vehicle_arrival_rng: Generator = Generator(PCG64(child_seeds[0]))
        
        # 2. Per-Station Cycle Time Generators
        self._station_cycletime_rngs: Dict[str, Generator] = {}
        if station_ids:
            st_cycletime_seeds = child_seeds[1].spawn(len(station_ids))
            for st_id, seed in zip(station_ids, st_cycletime_seeds):
                self._station_cycletime_rngs[st_id] = Generator(PCG64(seed))

        # 3. Per-Station Equipment Failure Generators
        self._station_equipment_rngs: Dict[str, Generator] = {}
        if station_ids:
            st_equip_seeds = child_seeds[2].spawn(len(station_ids))
            for st_id, seed in zip(station_ids, st_equip_seeds):
                self._station_equipment_rngs[st_id] = Generator(PCG64(seed))

        # 4. Per-Sensor Noise Generators
        self._sensor_noise_rngs: Dict[str, Generator] = {}
        if sensor_ids:
            sensor_seeds = child_seeds[3].spawn(len(sensor_ids))
            for sns_id, seed in zip(sensor_ids, sensor_seeds):
                self._sensor_noise_rngs[sns_id] = Generator(PCG64(seed))

        # 5. Scenario Event Generator
        self.scenario_rng: Generator = Generator(PCG64(child_seeds[4]))

    @property
    def master_seed(self) -> int:
        """Return master seed integer."""
        return self._master_seed

    def get_station_cycletime_rng(self, station_id: str) -> Generator:
        """Get isolated cycle-time RNG generator for a station."""
        if station_id not in self._station_cycletime_rngs:
            raise KeyError(f"No cycle-time RNG initialized for station '{station_id}'.")
        return self._station_cycletime_rngs[station_id]

    def get_station_equipment_rng(self, station_id: str) -> Generator:
        """Get isolated equipment failure RNG generator for a station."""
        if station_id not in self._station_equipment_rngs:
            raise KeyError(f"No equipment RNG initialized for station '{station_id}'.")
        return self._station_equipment_rngs[station_id]

    def get_sensor_noise_rng(self, sensor_id: str) -> Generator:
        """Get isolated noise RNG generator for a sensor."""
        if sensor_id not in self._sensor_noise_rngs:
            raise KeyError(f"No noise RNG initialized for sensor '{sensor_id}'.")
        return self._sensor_noise_rngs[sensor_id]

    def sample_lognormal_cycletime_us(self, station_id: str, nominal_sec: float, sigma: float = 0.05) -> int:
        """Sample stochastic cycle time in microsecond integer units using LogNormal distribution.
        
        Mean of distribution is equal to nominal_sec.
        """
        rng = self.get_station_cycletime_rng(station_id)
        mu = np.log(nominal_sec) - (sigma**2 / 2.0)
        sample_sec = rng.lognormal(mean=mu, sigma=sigma)
        return int(round(sample_sec * 1_000_000))
