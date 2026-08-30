"""Unit tests for SimulationRNGManager and component RNG stream isolation."""

import pytest
from simulator.engine.rng import SimulationRNGManager


def test_rng_stream_non_interference_isolation():
    """Verify that drawing samples from Station A's RNG does NOT alter Station B's RNG output sequence."""
    st_ids = ["ST_BODY_01", "ST_BODY_02", "ST_BODY_03"]
    
    # Instance 1: Draw 5 samples from ST_BODY_01, then 1 sample from ST_BODY_02
    rng1 = SimulationRNGManager(master_seed=12345, station_ids=st_ids)
    for _ in range(5):
        rng1.sample_lognormal_cycletime_us("ST_BODY_01", nominal_sec=50.0)
    st02_sample_run1 = rng1.sample_lognormal_cycletime_us("ST_BODY_02", nominal_sec=50.0)
    
    # Instance 2: Draw 100 samples from ST_BODY_01, then 1 sample from ST_BODY_02
    rng2 = SimulationRNGManager(master_seed=12345, station_ids=st_ids)
    for _ in range(100):
        rng2.sample_lognormal_cycletime_us("ST_BODY_01", nominal_sec=50.0)
    st02_sample_run2 = rng2.sample_lognormal_cycletime_us("ST_BODY_02", nominal_sec=50.0)
    
    # ST_BODY_02 sample MUST BE 100% IDENTICAL despite ST_BODY_01 activity differences!
    assert st02_sample_run1 == st02_sample_run2


def test_master_seed_reproducibility():
    """Verify identical master seeds produce identical sample sequences."""
    st_ids = ["ST_BODY_01"]
    rng1 = SimulationRNGManager(master_seed=42, station_ids=st_ids)
    rng2 = SimulationRNGManager(master_seed=42, station_ids=st_ids)
    
    seq1 = [rng1.sample_lognormal_cycletime_us("ST_BODY_01", nominal_sec=55.0) for _ in range(10)]
    seq2 = [rng2.sample_lognormal_cycletime_us("ST_BODY_01", nominal_sec=55.0) for _ in range(10)]
    
    assert seq1 == seq2
