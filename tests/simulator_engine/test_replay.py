"""Unit tests for deterministic simulation replay and seed variation."""

import pytest
from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine


def test_deterministic_replay_equivalence():
    """Verify Run A and Run B with identical master seed, topology, config, and vehicle inputs produce 100% identical event logs and final GroundTruthState."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    
    # Run A
    engine_a = SimulatorEngine(wm, master_seed=42)
    engine_a.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine_a.inject_vehicle("V001_FEEDER", "SEDAN_STD", "ST_BODY_04", intended_target_vin="V001")
    engine_a.run_until(300_000_000)
    log_a = engine_a.state.event_log
    
    # Run B (exact same inputs)
    engine_b = SimulatorEngine(wm, master_seed=42)
    engine_b.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine_b.inject_vehicle("V001_FEEDER", "SEDAN_STD", "ST_BODY_04", intended_target_vin="V001")
    engine_b.run_until(300_000_000)
    log_b = engine_b.state.event_log
    
    # 1. Compare Event Log count
    assert len(log_a) == len(log_b)
    
    # 2. Compare 5 explicit event attributes
    for entry_a, entry_b in zip(log_a, log_b):
        assert entry_a["event_type"] == entry_b["event_type"]
        assert entry_a["timestamp_us"] == entry_b["timestamp_us"]
        assert entry_a["priority_tier"] == entry_b["priority_tier"]
        assert entry_a["sequence_number"] == entry_b["sequence_number"]
        assert entry_a["event_data"] == entry_b["event_data"]
    
    # 3. Compare Final GroundTruthState
    state_a = engine_a.state.model_dump()
    state_b = engine_b.state.model_dump()
    
    # Assert station states, buffer queues, vehicle passage histories, subassemblies match
    assert state_a["stations"] == state_b["stations"]
    assert state_a["buffers"] == state_b["buffers"]
    assert state_a["vehicles"] == state_b["vehicles"]
    assert state_a["subassemblies"] == state_b["subassemblies"]


def test_master_seed_variation_changes_stochastic_outcomes():
    """Verify changing master seed changes stochastic process durations while maintaining valid topology execution."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    
    # Run Seed 42
    engine1 = SimulatorEngine(wm, master_seed=42)
    engine1.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine1.run_until(200_000_000)
    
    # Run Seed 999
    engine2 = SimulatorEngine(wm, master_seed=999)
    engine2.inject_vehicle("V001", "SEDAN_STD", "ST_BODY_01")
    engine2.run_until(200_000_000)
    
    v1_history1 = engine1.state.vehicles["V001"].passage_history
    v1_history2 = engine2.state.vehicles["V001"].passage_history
    
    assert len(v1_history1) > 0
    assert len(v1_history2) > 0
    # Stochastic process duration should differ due to seed change
    assert v1_history1[0]["duration_us"] != v1_history2[0]["duration_us"]
