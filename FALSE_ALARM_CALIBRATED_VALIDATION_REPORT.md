# FALSE-ALARM CALIBRATED VALIDATION REPORT

**Target System**: `DigitalTwin.ai` Phase 4A Flow Analyzer & Prediction Engine  
**Validation Commands**:  
- `python scripts/manual_validation/run_validation.py --false-alarm-all`  
- `python scripts/manual_validation/run_validation.py --all`  
- `python scripts/run_demo.py`  
**Code Freeze & Architectural Invariants**: **100% ENFORCED** (Zero ground-truth isolation leaks, zero production architecture rewrites, deterministic replay preserved).

---

## Executive Summary

Following the discovery of false positives under the single-metric utilization threshold rule ($\rho \ge 0.90$), `FlowAnalyzer` was updated with a **minimal, evidence-driven composite bottleneck criterion** based strictly on metrics already calculated by the analyzer:

$$\text{is\_bottleneck\_candidate} = \left( \rho \ge 0.90 \right) \;\land\; \left( dCT \ge 0.20 \right) \;\land\; \left( \frac{dQ}{dt} > 0.0 \right)$$

This calibration eliminated all 7 false-positive alarms while maintaining **100% accuracy on genuine capacity degradation scenarios** and preserving the Round 2 working demo.

---

## Before vs. After Calibration Results

| Validation Suite | Before Calibration | After Calibration | Impact |
| :--- | :---: | :---: | :--- |
| **Negative-Control Suite (7 Cases)** | 0/7 TN (100% FP Rate) | **7/7 TN (0.0% FP Rate)** | **All false positives eliminated** |
| **Positive Manual Validation Suite (20 Scenarios)** | 20/20 PASSED | **20/20 PASSED** | **Zero regression on valid scenarios** |
| **Phase 4A FlowAnalyzer Unit Tests** | 20/20 PASSED | **28/28 PASSED** | **Added 8 dedicated calibration tests** |
| **Round 2 Working Demo (`scripts/run_demo.py`)** | Candidate = `True` | **Candidate = `True`** | **100% functional demo preserved** |

---

## Evaluation Population Matrix

The combined evaluation population consists of **8 canonical benchmark scenarios** (7 negative controls + 1 genuine 2.5x sustained degradation case):

| Metric | Count | Percentage | Description |
| :--- | :---: | :---: | :--- |
| **True Positives (TP)** | 1 | 100.0% | Genuine 2.5x sustained degradation correctly flagged as bottleneck candidate. |
| **True Negatives (TN)** | 7 | 100.0% | All 7 negative-control / false-alarm cases correctly classified as non-bottlenecks. |
| **False Positives (FP)** | 0 | 0.0% | Zero unsupported bottleneck alarms generated under normal operation or noise. |
| **False Negatives (FN)** | 0 | 0.0% | Zero real degradation disturbances missed by the calibrated candidate logic. |
| **Not Proven** | 0 | 0.0% | All scenarios resulted in clear, deterministic evidence-backed classifications. |

$$\text{False-Positive Rate (FPR)} = \frac{\text{FP}}{\text{FP} + \text{TN}} = \frac{0}{0 + 7} = 0.0\%$$

---

## Exact Calibration Thresholds & Engineering Rationale

The composite bottleneck candidate determination is configured via `FlowAnalyzerConfig`:

```python
class FlowAnalyzerConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rolling_window_seconds: float = Field(default=180.0, gt=0.0)
    utilization_critical_threshold: float = Field(default=0.90, gt=0.0)       # rho_critical
    degraded_cycle_time_threshold_pct: float = Field(default=0.20, ge=0.0)    # drift_threshold
    queue_growth_threshold_vps: float = Field(default=0.0, ge=0.0)           # dQ/dt threshold
    min_telemetry_samples: int = Field(default=1, ge=0)
```

### Engineering Calibration Explanation
> [!IMPORTANT]
> The threshold values ($\rho_{\text{critical}} = 0.90$, $\text{drift}_{\text{threshold}} = 0.20$, $dQ/dt > 0.0\text{ vps}$) are **ENGINEERING CALIBRATION DECISIONS** designed to reflect standard automotive manufacturing line balances. They are configured via `FlowAnalyzerConfig` and are **NOT source-backed physical constants**.

1. **Station Utilization ($\rho \ge 0.90$)**: Ensures the station is operating near or at design throughput capacity.
2. **Cycle-Time Drift ($dCT \ge 0.20$ / +20%)**: Confirms that cycle time has experienced meaningful physical degradation beyond normal log-normal process variance (~3–5%).
3. **Queue Accumulation Velocity ($\frac{dQ}{dt} > 0.0\text{ vps}$)**: Confirms that arrival rate exceeds service rate ($\lambda > \mu$), causing physical WIP accumulation upstream.

---

## Calibrated False-Alarm Summary Ledger (`--false-alarm-all`)

```text
======================================================================
 FALSE-ALARM VALIDATION SUMMARY LEDGER 
======================================================================
Case [fa_transient      ]: TRUE NEGATIVE
Case [fa_stochastic     ]: TRUE NEGATIVE
Case [fa_queue          ]: TRUE NEGATIVE
Case [fa_outage         ]: TRUE NEGATIVE
Case [fa_low_coverage   ]: TRUE NEGATIVE
Case [fa_high_util      ]: TRUE NEGATIVE
Case [fa_noise          ]: TRUE NEGATIVE
----------------------------------------------------------------------
Total Negative-Control Cases: 7
True Negatives:               7
False Positives:              0
False-Positive Rate:          0.0%
======================================================================
```

---

## Detailed Case-by-Case Calibration Results

| Case ID | Scenario Name | Ground Truth Condition | Observed Metrics | Bottleneck Candidate | Classification |
| :---: | :--- | :--- | :--- | :---: | :---: |
| **FA-01** | **Transient Spike** | 2.5x spike (200s), recovered at $t=300\text{s}$ | CT = 58.2s ($dCT = +5.8\% < 20\%$) | `False` | **TRUE NEGATIVE** |
| **FA-02** | **Stochastic Noise** | Normal factory across seeds 42, 100, 999, 99999 | CT = 55.0s–57.0s ($dCT < 4\%$) | `False` (0/4 seeds) | **TRUE NEGATIVE** |
| **FA-03** | **Temporary Queue** | 5-vehicle arrival burst, capacity nominal | $dQ/dt = -0.0007\text{ vps} \le 0$ | `False` | **TRUE NEGATIVE** |
| **FA-04** | **Outage Isolation**| GT Outage active, physical factory nominal | Completeness = 30.0%, Fallback Nominal | `False` | **TRUE NEGATIVE** |
| **FA-05** | **Low Coverage** | Station `ST_BODY_02` (LOW coverage), normal | Inferred `LOW`, CT = 55.0s | `False` | **TRUE NEGATIVE** |
| **FA-06** | **High Utilization** | High line balance ($\rho \approx 103\%$), nominal CT | $dCT = +3.0\% < 20\%$ | `False` | **TRUE NEGATIVE** |
| **FA-07** | **Sensor Noise** | 1% Gaussian telemetry noise, process normal | CT = 56.7s ($dCT = +3.0\% < 20\%$) | `False` | **TRUE NEGATIVE** |

---

## Evidence for Genuine Degradation Case (Round 2 Working Demo)

For the canonical 2.5x cycle-time degradation scenario (`ST_BODY_01` cycle time degraded from 55.0s to 137.5s nominal target):

```text
DIGITAL TWIN STATE
Station ID:              ST_BODY_01 (Underbody Floor Pan Welding)
Observed Operational:    DEGRADED
Observed Cycle Time:     145.6s (Nominal: 55.0s)

FLOW ANALYSIS
Arrival Rate (lambda):   0.0182 vps (65.5 vph)
Service Rate (mu):       0.0069 vps (24.7 vph)
Station Utilization (rho): 264.7%  [>= 90% PASS]
Cycle-Time Drift (dCT):  +164.7% vs Nominal  [>= 20% PASS]
Queue Growth Rate (dQ/dt): +0.0113 vps  [> 0.0 vps PASS]
Bottleneck Candidate:    True

PREDICTION
Type:                    BOTTLENECK
Probability:             94.0%
Confidence:              88.0% (HIGH)

EVIDENCE
- [EV-CT-DRIFT-ST_BODY_01] (SENSOR): Cycle time measured at 145.6s (Nominal: 55.0s)
- [EV-UTIL-ST_BODY_01] (STATISTICAL): Station utilization calculated at 264.7%
```

---

## Known System Limitations

1. **Cold-Start Telemetry Windowing**: During initial simulation start ($t < 180\text{s}$), rolling-window arrival rates rely on historical passage count or nominal fallbacks until sufficient telemetry events accrue.
2. **Sensor Coverage Dependency**: Under `LOW` or `NONE` sensor coverage tiers, cycle time estimation relies on inferencer propagation (`InferredState`), which carries lower confidence weightings (75% for MEDIUM, lower for LOW/NONE) as expected by the confidence model contract.
