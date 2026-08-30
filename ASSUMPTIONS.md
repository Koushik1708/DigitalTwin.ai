# DigitalTwin.ai — Project Assumptions Ledger

This document tracks all active technical, domain, and operational assumptions. Each assumption must be explicitly classified and assigned a validation criteria.

---

## 1. Active Assumptions Ledger

| ID | Category | Assumption Summary | Basis | Validation Criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **ASM-001** | Simulator | Synthetic simulation with ~40 stations across 4 zones provides sufficient complexity to demonstrate graph-based flow and defect propagation. | `[ENGINEERING JUDGMENT]` | Graph includes fan-in branching, mixed-model cycle time variations, and multi-station queue propagation. | *Unvalidated* |
| **ASM-002** | Telemetry | Discrete event simulation with simulated wall-clock or accelerated tick rate is sufficient to mimic real-time factory streaming. | `[DOCUMENTED PATTERN]` | Event bus streams events to twin state engine without timing distortion or race conditions. | *Unvalidated* |
| **ASM-003** | Inference | Graph traversal + statistical queueing models (e.g. M/M/1/K approximations or discrete queue tracking) provide robust lead-time bottleneck predictions. | `[ENGINEERING JUDGMENT]` | Bottleneck prediction lead time > 15 minutes with precision > 80% on scenario benchmarks. | *Unvalidated* |
| **ASM-004** | Defect Origin | Temporal vehicle passage history combined with station process anomaly history can isolate defect origin to top-3 candidates in > 85% of cases. | `[ENGINEERING JUDGMENT]` | Validation engine confirms true ground-truth origin is within top-3 ranked hypotheses. | *Unvalidated* |
| **ASM-005** | Tech Stack | A lightweight Python backend (FastAPI/Pydantic/NetworkX) paired with a modern web UI provides maximum execution velocity and clarity. | `[ENGINEERING JUDGMENT]` | Benchmark backend tick throughput > 1000 events/sec and UI render latency < 100ms. | *Unvalidated* |

---

## 2. Risk Matrix & Mitigation Strategies

### Risk 1: Simulator Complexity vs. Over-Simplification
- **Risk**: A simplistic simulator might produce trivial linear outputs that fail to prove graph-based propagation value.
- **Mitigation**: Implement stochastic cycle times, station dependency blocking/starvation, mixed-model vehicle routing, and configurable scenario injection (degradation, sensor dropouts).

### Risk 2: Ground Truth Leakage
- **Risk**: Predictive engine accidentally reading simulator ground truth state, rendering accuracy metrics invalid.
- **Mitigation**: Strict interface segregation. Simulator and Inference Engine communicate exclusively through explicit Telemetry/Event payloads. Ground truth is passed directly to the independent Evaluator module.
