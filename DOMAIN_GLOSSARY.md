# DigitalTwin.ai — Domain Glossary

This document provides definitive, canonical definitions for all core domain terms used in **DigitalTwin.ai**. No module, schema, API, or model may use these terms with conflicting meanings.

---

## 1. Physical & Topology Entities

- **Plant**: The physical manufacturing facility housing one or more vehicle assembly lines.
- **Production Line**: An ordered, directed graph of stations representing a complete vehicle assembly sequence (e.g. Body Construction → Paint → Final Assembly → Inspection).
- **Station**: A discrete manufacturing operation node in the production line topology characterized by a nominal cycle time, target throughput, process type, and sensor coverage tier.
- **Sensor**: A physical or virtual instrumentation device attached to a station measuring process parameters (e.g. photoelectric eyes, torque transducers, thermal sensors, vibration monitors).
- **Sensor Coverage Tier**: The level of instrumentation at a station (`HIGH`, `MEDIUM`, `LOW`, `NONE`), determining baseline evidence weight and confidence scoring.
- **Vehicle**: An individual work-in-progress (WIP) unit tracked by a unique Vehicle Identification Number (VIN), model variant, and configuration attributes.

---

## 2. Temporal & Passage Events

- **Vehicle Station Passage**: A discrete record capturing a vehicle's entry timestamp, process execution duration, exit timestamp, process measurements, and anomaly flags at a specific station.
- **Telemetry Event**: An un-manipulated direct sensor reading emitted at a specific timestamp by a physical instrument.
- **Operator Observation**: A qualitative or quantitative log entry submitted manually by plant floor personnel.

---

## 3. Operational State & Information Categorization

- **Observation**: Direct, un-manipulated data captured from sensors, operator logs, or inspection checks.
- **Derived State**: Computed metrics derived deterministically from observations (e.g., station utilization = average cycle time / nominal cycle time).
- **Inference**: An estimated current or past station condition derived using neighboring station behavior, historical patterns, or graph topological reasoning (e.g., estimating cycle time for a `NONE` tier station).
- **Observed State**: Station operational state backed strictly by direct sensor readings.
- **Inferred State**: Station operational state estimated algorithmically when direct telemetry is partial or unavailable.
- **Ground Truth**: The true, un-corrupted state of the physical world maintained by the simulator. Strictly isolated from predictive engines.

---

## 4. Quality & Defect Tracking

- **Quality Event**: An inspection finding recorded during or after production (e.g., paint flaw, loose fastener, electrical defect).
- **Detection Station**: The specific inspection gate or assembly station where a defect was physically observed.
- **Origin Station**: The upstream station where the process anomaly or defect was actually introduced. (Crucially, Detection Station $\neq$ Origin Station in general).
- **Defect**: A non-conformance condition exceeding acceptable quality thresholds.

---

## 5. Intelligence & Reasoning Concepts

- **Anomaly**: A statistical deviation from baseline operational telemetry or cycle-time distributions.
- **Bottleneck**: A station experiencing cycle-time degradation or starvation/blocking that restricts overall line throughput.
- **Prediction**: A probabilistic forecast of a future or not-yet-observed event or state (e.g., bottleneck probability over a 20-minute horizon).
- **Probability**: The estimated mathematical likelihood of an event occurring (value between $0.0$ and $1.0$).
- **Confidence**: A meta-assessment of uncertainty evaluating the reliability of a prediction, hypothesis, or inference based on data completeness, evidence strength, and sensor coverage tiers.
- **Evidence**: Machine-referenceable, verifiable data artifacts (telemetry IDs, timestamps, cycle-time deltas, graph paths) supporting a prediction or hypothesis.
- **Cause Hypothesis**: A ranked candidate explanation isolating the probable origin station, equipment cause, or process variation behind a bottleneck or defect.

---

## 6. Action & Feedback Loop

- **Recommendation**: An actionable decision support suggestion (e.g., `INSPECT`, `REBALANCE`, `ESCALATE`, `MONITOR`) targeted at plant personnel.
- **Intervention**: The actual manual action executed by human operators in response to a recommendation or operational alert.
- **Outcome**: The post-intervention production state evaluated against earlier predictions to validate accuracy, lead time, and ROI.
