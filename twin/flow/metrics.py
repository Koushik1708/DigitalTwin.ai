"""Pure deterministic metric calculation functions for Phase 4 Flow Engine."""

from typing import Optional


def calculate_effective_cycle_time(
    observed_ct: Optional[float],
    inferred_ct: Optional[float],
    nominal_ct: float,
) -> float:
    """Calculate effective cycle time CT_eff."""
    if observed_ct is not None and observed_ct > 0.0:
        return float(observed_ct)
    if inferred_ct is not None and inferred_ct > 0.0:
        return float(inferred_ct)
    return max(1.0, float(nominal_ct))


def calculate_service_rate(effective_ct: float) -> float:
    """Calculate service rate mu_i = 1 / CT_eff in vehicles per second."""
    bounded_ct = max(1.0, float(effective_ct))
    return round(1.0 / bounded_ct, 6)


def calculate_utilization(arrival_rate: float, effective_ct: float) -> float:
    """Calculate station utilization rho_i = lambda_i * CT_eff."""
    arr = max(0.0, float(arrival_rate))
    eff = max(0.0, float(effective_ct))
    return round(arr * eff, 6)


def calculate_queue_growth_rate(arrival_rate: float, service_rate: float) -> float:
    """Calculate queue accumulation rate dQ/dt = lambda_i - mu_i in vehicles per second."""
    return round(float(arrival_rate) - float(service_rate), 6)


def calculate_cycle_time_drift(effective_ct: float, nominal_ct: float) -> float:
    """Calculate normalized cycle-time drift (CT_eff - CT_nominal) / CT_nominal."""
    nom = max(1.0, float(nominal_ct))
    eff = float(effective_ct)
    return round((eff - nom) / nom, 6)
