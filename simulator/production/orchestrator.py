"""ShiftOrchestrator for full shift simulation lifecycle execution and dataset export."""

import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, ConfigDict

from simulator.world.factory import SimulatorWorldModel
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.engine.ground_truth import GroundTruthStore
from simulator.scenario import ScenarioConfig, ScenarioInjector
from simulator.observation import ObservationStream, ObservationGenerator, JSONLObservationSink
from simulator.production.generator import VehicleArrivalGenerator
from simulator.production.manifest import BenchmarkDatasetGenerator, DatasetManifest


class ShiftSummary(BaseModel):
    """Summary metrics returned after shift execution."""
    model_config = ConfigDict(frozen=True, extra="allow")

    dataset_id: str
    master_seed: int
    replay_context_hash: str
    final_clock_us: int
    total_injected_main_vehicles: int
    total_completed_vehicles: int
    total_unfinished_wip: int
    blocked_stations_count: int
    starved_stations_count: int
    ground_truth_file: str
    observations_file: str


class ShiftOrchestrator:
    """Manages high-level shift simulation execution lifecycle and benchmark dataset export."""

    def __init__(
        self,
        world_model: Optional[SimulatorWorldModel] = None,
        master_seed: int = 42,
        output_dir: Optional[Path] = None,
        variant_mix: Optional[Dict[str, float]] = None,
        mean_inter_arrival_sec: float = 120.0,
    ):
        self._world = world_model or FactoryConfigLoader.load_canonical_world_model()
        self._master_seed = master_seed
        self._output_dir = output_dir or Path("output_shift")
        self._output_dir.mkdir(parents=True, exist_ok=True)

        self._engine = SimulatorEngine(self._world, master_seed=self._master_seed)
        
        self._gt_file = self._output_dir / "raw_ground_truth.jsonl"
        self._obs_file = self._output_dir / "raw_observations.jsonl"
        
        self._gt_store = GroundTruthStore(self._gt_file)
        self._engine.attach_ground_truth_store(self._gt_store)

        self._obs_stream = ObservationStream()
        self._obs_sink = JSONLObservationSink(self._obs_file)
        self._obs_sink.attach_to_stream(self._obs_stream)
        self._engine.attach_observation_stream(self._obs_stream, ObservationGenerator(self._world))

        self._generator = VehicleArrivalGenerator(
            self._engine,
            variant_mix=variant_mix,
            mean_inter_arrival_sec=mean_inter_arrival_sec,
        )
        self._injected_main_vins: List[str] = []

    @property
    def engine(self) -> SimulatorEngine:
        return self._engine

    @property
    def observation_stream(self) -> ObservationStream:
        return self._obs_stream

    @property
    def ground_truth_store(self) -> GroundTruthStore:
        return self._gt_store

    def compute_replay_context_hash(
        self,
        shift_duration_us: int = 28_800_000_000,
        scenario_config: Optional[ScenarioConfig] = None,
    ) -> str:
        """Compute SHA-256 hash of 6-tuple Replay Context:
        1. Simulator Version
        2. Environment
        3. Topology Hash
        4. Scenario Hash
        5. Shift Config Hash
        6. Master Seed
        """
        sim_version = "2.0.0-alpha"
        env = "factory_canonical"
        topo_hash = hashlib.sha256(str(self._world._factory_def.line.topology_version).encode("utf-8")).hexdigest()
        
        scenario_id = scenario_config.scenario_id if scenario_config else "NONE"
        scenario_hash = hashlib.sha256(scenario_id.encode("utf-8")).hexdigest()
        
        shift_config_str = f"duration={shift_duration_us}_mix={self._generator._probs}_mean={self._generator._mean_inter_arrival_sec}"
        shift_config_hash = hashlib.sha256(shift_config_str.encode("utf-8")).hexdigest()
        
        context_tuple_str = f"{sim_version}|{env}|{topo_hash}|{scenario_hash}|{shift_config_hash}|{self._master_seed}"
        return hashlib.sha256(context_tuple_str.encode("utf-8")).hexdigest()

    def run_shift(
        self,
        shift_duration_hours: float = 8.0,
        scenario_config: Optional[ScenarioConfig] = None,
        dataset_id: str = "SHIFT_DS_01",
    ) -> ShiftSummary:
        """Run full simulation shift and return ShiftSummary."""
        shift_duration_us = int(round(shift_duration_hours * 3_600_000_000))

        # Inject scenario events if provided
        if scenario_config:
            injector = ScenarioInjector(scenario_config)
            injector.inject_into_engine(self._engine)

        # Schedule vehicle production stream
        self._injected_main_vins = self._generator.schedule_shift_arrivals(shift_duration_us)

        # Run simulation engine until shift end
        self._engine.run_until(shift_duration_us)

        # Collect shift summary metrics
        total_injected = len(self._injected_main_vins)
        completed = sum(
            1 for v in self._engine.state.vehicles.values()
            if v.is_completed and v.intended_target_vin is None
        )
        unfinished = max(0, total_injected - completed)

        blocked_count = sum(
            1 for st in self._engine.state.stations.values()
            if st.operational_state.value == "BLOCKED"
        )
        starved_count = sum(
            1 for st in self._engine.state.stations.values()
            if st.operational_state.value == "STARVED"
        )

        replay_hash = self.compute_replay_context_hash(shift_duration_us=shift_duration_us, scenario_config=scenario_config)

        return ShiftSummary(
            dataset_id=dataset_id,
            master_seed=self._master_seed,
            replay_context_hash=replay_hash,
            final_clock_us=self._engine.clock.current_time_us,
            total_injected_main_vehicles=total_injected,
            total_completed_vehicles=completed,
            total_unfinished_wip=unfinished,
            blocked_stations_count=blocked_count,
            starved_stations_count=starved_count,
            ground_truth_file=str(self._gt_file),
            observations_file=str(self._obs_file),
        )

    def export_dataset(self, summary: ShiftSummary, export_dir: Optional[Path] = None) -> DatasetManifest:
        """Export standardized benchmark dataset bundle (ground_truth.jsonl, observations.jsonl, dataset_manifest.json)."""
        target_dir = export_dir or (self._output_dir / "dataset")
        return BenchmarkDatasetGenerator.export_dataset(
            output_dir=target_dir,
            dataset_id=summary.dataset_id,
            master_seed=self._master_seed,
            replay_context_hash=summary.replay_context_hash,
            shift_duration_us=summary.final_clock_us,
            total_injected=summary.total_injected_main_vehicles,
            total_completed=summary.total_completed_vehicles,
            gt_file=Path(summary.ground_truth_file),
            obs_file=Path(summary.observations_file),
        )
