"""Unit tests for ShiftOrchestrator full shift simulation execution, scenario integration, and replay determinism."""

import pytest
import tempfile
from pathlib import Path

from simulator.config import FactoryConfigLoader
from simulator.scenario import ScenarioConfig, ScenarioInjector
from simulator.production import ShiftOrchestrator, ShiftSummary


def test_8_hour_shift_execution_no_deadlock():
    """Verify ShiftOrchestrator executes an 8-hour shift cleanly without deadlocks or buffer overflows."""
    with tempfile.TemporaryDirectory() as tmpdir:
        out_dir = Path(tmpdir)
        orchestrator = ShiftOrchestrator(master_seed=42, output_dir=out_dir)

        summary = orchestrator.run_shift(shift_duration_hours=8.0, dataset_id="TEST_SHIFT_8H")

        assert isinstance(summary, ShiftSummary)
        assert summary.final_clock_us == 28_800_000_000
        assert summary.total_injected_main_vehicles > 0
        assert summary.total_completed_vehicles > 0
        assert summary.total_unfinished_wip >= 0
        assert summary.total_completed_vehicles + summary.total_unfinished_wip == summary.total_injected_main_vehicles


def test_shift_orchestrator_scenario_integration():
    """Verify ShiftOrchestrator executes shift with scenario degradation and outage triggers."""
    with tempfile.TemporaryDirectory() as tmpdir:
        out_dir = Path(tmpdir)
        orchestrator = ShiftOrchestrator(master_seed=42, output_dir=out_dir)

        scenario_dict = {
            "scenario_id": "SHIFT_SCENARIO_TEST",
            "events": [
                {
                    "trigger_time_us": 100_000,
                    "action": "DEGRADE_CYCLE_TIME",
                    "target_id": "ST_BODY_01",
                    "payload": {"cycle_time_multiplier": 1.5},
                }
            ],
        }
        scenario = ScenarioConfig.model_validate(scenario_dict)

        summary = orchestrator.run_shift(
            shift_duration_hours=0.5,
            scenario_config=scenario,
        )

        st_state = orchestrator.engine.state.stations["ST_BODY_01"]
        assert summary.final_clock_us == 1_800_000_000
        assert st_state.cycle_time_multiplier == 1.5


def test_deterministic_shift_replay_equivalence():
    """Verify two shift executions with identical master seed produce identical vehicle completion counts and replay hashes."""
    with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
        orch1 = ShiftOrchestrator(master_seed=42001, output_dir=Path(tmp1))
        summary1 = orch1.run_shift(shift_duration_hours=1.0, dataset_id="REPLAY_1")

        orch2 = ShiftOrchestrator(master_seed=42001, output_dir=Path(tmp2))
        summary2 = orch2.run_shift(shift_duration_hours=1.0, dataset_id="REPLAY_2")

        assert summary1.total_injected_main_vehicles == summary2.total_injected_main_vehicles
        assert summary1.total_completed_vehicles == summary2.total_completed_vehicles
        assert summary1.replay_context_hash == summary2.replay_context_hash


def test_changed_seed_replay_hash_and_output_difference():
    """Verify changing master seed changes replay_context_hash and produces different stochastic output."""
    with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
        orch1 = ShiftOrchestrator(master_seed=42001, output_dir=Path(tmp1))
        summary1 = orch1.run_shift(shift_duration_hours=1.0, dataset_id="SEED_1")

        orch2 = ShiftOrchestrator(master_seed=99999, output_dir=Path(tmp2))
        summary2 = orch2.run_shift(shift_duration_hours=1.0, dataset_id="SEED_2")

        assert summary1.replay_context_hash != summary2.replay_context_hash
        assert summary1.master_seed != summary2.master_seed


def test_backward_clock_advancement_rejected():
    """NEGATIVE TEST: Verify attempting to advance SimulationClock backward raises ValueError."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    orchestrator = ShiftOrchestrator(world_model=wm, master_seed=42)
    orchestrator.engine.clock.advance_to(1000)

    with pytest.raises(ValueError):
        orchestrator.engine.clock.advance_to(500)

