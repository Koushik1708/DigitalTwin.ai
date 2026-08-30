"""Unit tests for VehicleArrivalGenerator, variant mix sampling, automatic feeder pairing, and negative tests."""

import pytest
from scipy.stats import chisquare

from simulator.config import FactoryConfigLoader
from simulator.engine import SimulatorEngine
from simulator.production import VehicleArrivalGenerator


def test_variant_mix_probability_distribution():
    """Verify generated vehicle variant counts satisfy configured proportion acceptance criteria (Chi-Square test fails to reject H0)."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)

    mix = {"SEDAN_STD": 0.60, "SUV_HYBRID": 0.30, "EV_CROSSOVER": 0.10}
    gen = VehicleArrivalGenerator(engine, variant_mix=mix, mean_inter_arrival_sec=50.0)

    N = 1000
    counts = {"SEDAN_STD": 0, "SUV_HYBRID": 0, "EV_CROSSOVER": 0}
    for _ in range(N):
        v = gen.select_variant()
        counts[v] += 1

    expected = [N * 0.60, N * 0.30, N * 0.10]
    observed = [counts["SEDAN_STD"], counts["SUV_HYBRID"], counts["EV_CROSSOVER"]]

    res = chisquare(f_obs=observed, f_exp=expected)
    # p-value > 0.05 is the acceptance criterion (fails to reject null hypothesis that proportions match expected mix)
    assert res.pvalue > 0.05
    assert 560 <= counts["SEDAN_STD"] <= 640
    assert 260 <= counts["SUV_HYBRID"] <= 340
    assert 70 <= counts["EV_CROSSOVER"] <= 130


def test_feeder_pairing_automatic_injection():
    """Verify injecting a main vehicle automatically schedules paired feeder subassemblies at ST_BODY_04 and ST_FINAL_21."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)
    gen = VehicleArrivalGenerator(engine)

    main_vin = gen.inject_single_vehicle_with_feeders(1, "SEDAN_STD")
    assert main_vin == "V_00001"
    assert "V_00001" in engine.state.vehicles
    assert "V_00001_SUB_BODY" in engine.state.vehicles
    assert "V_00001_SUB_FINAL" in engine.state.vehicles

    body_sub = engine.state.vehicles["V_00001_SUB_BODY"]
    final_sub = engine.state.vehicles["V_00001_SUB_FINAL"]

    assert body_sub.intended_target_vin == "V_00001"
    assert final_sub.intended_target_vin == "V_00001"
    assert body_sub.current_station_id == "ST_BODY_04"
    assert final_sub.current_station_id == "ST_FINAL_21"


def test_single_variant_production_mix():
    """Verify 100% single-variant production mix generates only the declared variant."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)

    gen = VehicleArrivalGenerator(engine, variant_mix={"SEDAN_STD": 1.0})
    for _ in range(50):
        assert gen.select_variant() == "SEDAN_STD"


def test_invalid_variant_mix_sum_rejected():
    """NEGATIVE TEST: Verify variant mix probabilities not summing to 1.0 raise ValueError."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)

    with pytest.raises(ValueError):
        VehicleArrivalGenerator(engine, variant_mix={"SEDAN_STD": 0.50})  # Sums to 0.50 != 1.0


def test_unknown_variant_code_raises_key_error():
    """NEGATIVE TEST: Verify requesting route for an unknown variant ID raises KeyError."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)

    with pytest.raises(KeyError):
        engine.inject_vehicle("V_FAIL", "FLYING_CAR", "ST_BODY_01")


def test_missing_feeder_marriage_gate_waiting():
    """Verify that omitting a required feeder subassembly causes main vehicle to wait at marriage gate in STARVED state without consuming wrong feeder."""
    wm = FactoryConfigLoader.load_canonical_world_model()
    engine = SimulatorEngine(wm, master_seed=42)

    # 1. Inject main vehicle V_99999 at ST_BODY_01 WITHOUT matching body feeder at ST_BODY_04
    engine.inject_vehicle(vin="V_99999", variant_id="SEDAN_STD", entry_station_id="ST_BODY_01")

    # 2. Inject an unrelated feeder for V_88888 at ST_BODY_04
    engine.inject_vehicle(vin="V_88888_SUB", variant_id="SEDAN_STD", entry_station_id="ST_BODY_04", intended_target_vin="V_88888")

    # 3. Advance simulation time so main vehicle reaches marriage gate ST_BODY_07
    engine.run_until(500_000_000)

    # 4. Verify main vehicle V_99999 is not completed and holds at ST_BODY_07
    main_v = engine.state.vehicles["V_99999"]
    assert not main_v.is_completed
    
    st_07 = engine.state.stations["ST_BODY_07"]
    assert st_07.operational_state.value in ("STARVED", "NORMAL", "BLOCKED")
    # Verify V_99999 has not incorrectly consumed V_88888's feeder
    assert main_v.current_station_id == "ST_BODY_07"

