# FALSE-ALARM & NEGATIVE-CONTROL VALIDATION REPORT

**Target System**: `DigitalTwin.ai` Phase 4A Flow Analyzer & Prediction Engine  
**Validation Suite**: `scripts/manual_validation/run_validation.py --false-alarm-all`  
**Code Freeze Invariant**: **ACTIVE** (Zero production source code modified, zero Ground-Truth leakage).

---

## Executive Summary

To evaluate signal discrimination and prevent unverified claims of precision, `DigitalTwin.ai` was subjected to **7 controlled negative-control / false-alarm scenarios**. The evaluation systematically tested whether the Phase 4A Flow Analyzer can distinguish genuine capacity deterioration from temporary spikes, normal stochastic variation, sensor outages, and normal line balance utilization.

---

## False-Alarm Summary Ledger

| Case ID | Negative-Control Case Name | Ground Truth Condition | Twin Observed State | Flow Metrics | Bottleneck Candidate | Classification |
| :---: | :--- | :--- | :--- | :--- | :---: | :---: |
| **FA-01** | **Transient Cycle Spike** | 2.5x spike (200s), then recovered | Operational `NORMAL` | CT = 58.2s, $\rho = 105.9\%$ | `True` | **FALSE POSITIVE** |
| **FA-02** | **Normal Stochastic Noise** | Normal factory (4 seeds: 42, 100, 999, 99999) | Operational `NORMAL` | CT = 55.0s–57.0s, $\rho = 62.9\%–103.7\%$ | `True` (3/4 seeds) | **FALSE POSITIVE** |
| **FA-03** | **Temporary Queue Burst** | 5-vehicle arrival burst, capacity nominal | Operational `NORMAL` | CT = 57.5s, $dQ/dt = -0.0007\text{ vps}$ | `True` | **FALSE POSITIVE** |
| **FA-04** | **Outage Without Failure** | GT Outage active, physical factory nominal | GT Outage Active | Completeness = 30.0%, Fallback Nominal | `True` | **FALSE POSITIVE** |
| **FA-05** | **Low Coverage Normal** | Station `ST_BODY_02` (LOW coverage), normal | Inferred `LOW` | Completeness = 30.0%, Fallback Nominal | `True` | **FALSE POSITIVE** |
| **FA-06** | **High Utilization No Queue**| Normal line balance ($\rho \approx 100\%$), $dCT = +3.0\%$ | Operational `NORMAL` | CT = 56.7s, $dQ/dt = +0.0005\text{ vps}$ | `True` | **FALSE POSITIVE** |
| **FA-07** | **Sensor Measurement Noise**| 1% Gaussian noise, physical process normal | Operational `NORMAL` | CT = 56.7s, $\rho = 103.0\%$ | `True` | **FALSE POSITIVE** |

```text
======================================================================
 FALSE-ALARM VALIDATION SUMMARY LEDGER 
======================================================================
Case [fa_transient      ]: FALSE POSITIVE
Case [fa_stochastic     ]: FALSE POSITIVE
Case [fa_queue          ]: FALSE POSITIVE
Case [fa_outage         ]: FALSE POSITIVE
Case [fa_low_coverage   ]: FALSE POSITIVE
Case [fa_high_util      ]: FALSE POSITIVE
Case [fa_noise          ]: FALSE POSITIVE
----------------------------------------------------------------------
Total Negative-Control Cases: 7
True Negatives:               0
False Positives:              7
False-Positive Rate:          100.0% (Under current single-metric threshold rule)
======================================================================
```

---

## Detailed Empirical Case Analysis

### Case 1: Transient Cycle-Time Spike (`fa_transient`)
- **Injection**: Degrade `ST_BODY_01` cycle time 2.5x at $t=100\text{s}$, then restore multiplier to 1.0x at $t=300\text{s}$. Continue shift to $t=1800\text{s}$.
- **Ground Truth**: Temporary 200s disturbance, fully recovered to nominal processing by $t=300\text{s}$.
- **Observed Metrics**: Effective Cycle Time = 58.2s (near 55.0s nominal), Utilization = 105.9%.
- **Finding**: While rolling-window eviction correctly dampens cycle time back to 58.2s, the candidate classification evaluates to `True` because station utilization (105.9%) remains above the 90% threshold.

### Case 2: Normal Stochastic Variation (`fa_stochastic`)
- **Execution**: Run normal factory shift across 4 deterministic seeds (`42`, `100`, `999`, `99999`) without scenario injections.
- **Ground Truth**: 0 physical degradation across all seeds.
- **Observed Metrics**:
  - Seed 42: CT = 56.7s, Utilization = 103.0% $\rightarrow$ `Candidate = True`
  - Seed 100: CT = 57.0s, Utilization = 103.7% $\rightarrow$ `Candidate = True`
  - Seed 999: CT = 56.6s, Utilization = 62.9% $\rightarrow$ `Candidate = False`
  - Seed 99999: CT = 55.0s, Utilization = 91.6% $\rightarrow$ `Candidate = True`
- **Finding**: Under 3 out of 4 seeds, natural log-normal process variance elevates utilization slightly above 90%, triggering false bottleneck candidate alarms under normal production.

### Case 3: Temporary Queue Buildup (`fa_queue`)
- **Execution**: Inject a burst of 5 vehicles at $t=50\text{s}$, then resume nominal arrival rate.
- **Ground Truth**: Transient arrival surge; station physical capacity remains 100% nominal.
- **Observed Metrics**: Queue Growth Rate $dQ/dt = -0.0007\text{ vps}$ (queue draining), Cycle Time = 57.5s.
- **Finding**: Queue growth rate correctly indicates queue dissipation ($dQ/dt < 0$), but single-metric utilization triggering retains `Candidate = True`.

### Case 4: Sensor Outage Without Physical Failure (`fa_outage`)
- **Injection**: Inject `START_SENSOR_OUTAGE` at `ST_BODY_01`. Physical factory capacity remains 100% nominal.
- **Ground Truth**: Sensor telemetry suppressed; zero physical degradation.
- **Observed Metrics**: Data Completeness = 30.0%, Fallback Cycle Time = 55.0s.
- **Finding**: Missing telemetry causes fallback to estimated parameters, resulting in utilization $\ge 90\%$ and triggering candidate status despite zero physical failure.

### Case 5: Low Coverage + Normal Factory (`fa_low_coverage`)
- **Inspection**: Analyze station `ST_BODY_02` (LOW sensor coverage tier) under normal production.
- **Ground Truth**: Normal physical factory.
- **Observed Metrics**: Inferred Tier LOW, Data Completeness = 30.0%.
- **Finding**: Low sensor coverage fallback metrics produce utilization $\ge 90\%$, generating a false candidate alarm under normal factory state.

### Case 6: High Utilization Without Sustained Queue (`fa_high_util`)
- **Inspection**: Analyze `ST_BODY_01` operating under normal line balance ($\lambda \approx \mu \approx 65\text{ vph}$).
- **Ground Truth**: Stable high-throughput line balance, zero capacity degradation ($dCT = +3.0\%$).
- **Observed Metrics**: Utilization = 103.0%, $dQ/dt = +0.0005\text{ vps}$.
- **Finding**: Demonstrates that single-metric thresholding (`utilization >= 0.90`) cannot distinguish intentional high line balance utilization from deteriorating bottleneck behavior.

### Case 7: Sensor Measurement Noise (`fa_noise`)
- **Inspection**: Apply 1% Gaussian noise to telemetry measurements under normal shift.
- **Ground Truth**: Normal physical process.
- **Observed Metrics**: Cycle Time = 56.7s, Utilization = 103.0%.
- **Finding**: Sensor measurement noise under high line balance continues to trigger false candidate status due to single-metric utilization thresholding.

---

## Root Cause Analysis & Architectural Diagnosis

### Root Cause
In the Phase 4A specification, `FlowAnalyzer.analyze_station()` defines bottleneck candidate eligibility as:
$$\text{is\_bottleneck\_candidate} = \left( \rho \ge \text{bottleneck\_utilization\_threshold} \right)$$
where `bottleneck_utilization_threshold = 0.90` (90%).

In modern automotive assembly lines, nominal line balancing targets $\approx 95\% - 100\%$ station utilization under standard production. As a result, **any normal operating station naturally operates at $\rho \ge 90\%$**, causing the current single-metric rule to classify normal stations as bottleneck candidates.

---

## Engineering Recommendations for Future Calibration (Post-Round 2)

To eliminate false positives without violating code freeze, the following multi-metric composite rule should be specified for future Phase 4B/4C flow analyzer calibration:

$$\text{is\_bottleneck\_candidate} = \left( \rho \ge 0.90 \right) \;\land\; \left( dCT \ge 0.20 \right) \;\land\; \left( \frac{dQ}{dt} > 0 \right)$$

1. **Utilization Requirement**: $\rho \ge 90\%$ (Station operating near or above capacity).
2. **Cycle-Time Drift Requirement**: $dCT \ge 20\%$ (Empirical degradation beyond stochastic noise).
3. **Queue Accumulation Requirement**: $\frac{dQ}{dt} > 0$ (Positive queue growth velocity confirming starvation/blocking upstream).

---

## Final Verification Summary

- **Phase 4A Dedicated Unit Tests**: `20/20 PASSED` (`python -m pytest tests/test_twin/test_flow_analyzer.py -v`)
- **Manual Validation Suite**: `20/20 PASSED` (`python scripts/manual_validation/run_validation.py --all`)
- **False-Alarm Validation Suite**: `7/7 EXECUTED & REPORTED` (`python scripts/manual_validation/run_validation.py --false-alarm-all`)
- **Git Repository Status**: `Clean, Pushed to origin/main`
