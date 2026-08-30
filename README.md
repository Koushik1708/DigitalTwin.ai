# DigitalTwin.ai

> **Evidence-Backed Real-Time Digital Twin Intelligence for Complex Manufacturing**

DigitalTwin.ai is a deterministic, evidence-backed digital twin platform designed for complex discrete assembly lines (such as automotive manufacturing plants). By pairing a real-time graph state store (`TwinGraphState`) with a physics-based flow and bottleneck analyzer (`FlowAnalyzer`), DigitalTwin.ai reconstructs plant-wide operational state, isolates line bottlenecks, traces sub-assembly feeder starvation, and delivers confidence-rated decision support to plant personnel.

---

## 1. Problem

Modern automotive assembly lines consist of 35+ sequential and sub-assembly stations operating under tight cycle times (e.g., 55 seconds per vehicle). Line supervisors face critical operational challenges:
- **Invisible Micro-Stoppages**: A 15-second cycle-time drift at an upstream body construction station silently starves downstream painting and assembly stations minutes later.
- **Sub-Assembly Fan-In Misalignment**: Feeder lines (e.g., Underbody, Door Assembly) fail to synchronize component delivery with main vehicle arrival.
- **Alert Fatigue**: Existing alarm systems produce noisy threshold alerts without evidence showing *why* a delay occurred or *which* station caused it.

---

## 2. Solution

DigitalTwin.ai replaces threshold alerts and unexplainable black-box models with a **deterministic graph state twin**:
1. **Real-Time Digital Twin State**: Reconstructs station operational states, active WIP locations, and buffer depths from normalized observation event streams (`EventEnvelope`).
2. **Deterministic Flow Analysis**: Computes station-level arrival rates ($\lambda$), service rates ($\mu$), utilization ($\rho$), queue growth velocity ($\frac{dQ}{dt}$), and cycle-time drift ($\Delta CT$).
3. **Evidence-Backed Intelligence**: Every prediction and operator recommendation is explicitly bound to machine-referenceable `evidence_ids` tracing back to raw telemetry observations.
4. **Deterministic Replay Guarantee**: 100% byte-for-byte state snapshot reproducibility verified via SHA-256 context hashing (`ReplayContextHash`).

---

## 3. Why It Matters

- **Zero Alert Fatigue**: Only actionable, evidence-supported recommendations are escalated.
- **Full Operational Auditability**: Plant engineers can verify every metric calculation back to exact event timestamps.
- **Strict Ground-Truth Isolation**: The twin engine consumes observable telemetry streams only, guaranteeing zero leakage of simulator hidden ground-truth.

---

## 4. Persona-Based Prototype Demonstration

DigitalTwin.ai supports multi-persona decision views consuming the **exact same underlying twin state and intelligence engine**:

```bash
# 1. Floor Supervisor View (Default) - Station metrics, telemetry evidence & immediate rebalance action
python scripts/run_demo.py --view supervisor

# 2. Plant Manager View - Shift production summary, throughput, WIP & constraint frequency
python scripts/run_demo.py --view manager

# 3. Executive Leadership View - Concise business impact, financial risk & strategic deployment value
python scripts/run_demo.py --view leadership
```

### Expected Output Example:

```text
====================================================
 DigitalTwin.ai - Round 2 Working Prototype 
====================================================

SCENARIO
Station cycle-time degradation injected at station [ST_BODY_01]
Multiplier: 2.5x nominal cycle time (55.0s -> 137.5s)

SIMULATION
Duration:                0.5 hours (1,800s / 1,800,000,000 us)
Master Seed:             42
Replay Context Hash:     918f8432850f7550... (Deterministic SHA-256)
Vehicles Injected:       7
Vehicles Completed:      0
Active WIP Count:        7
Total Envelopes Handled: 210

DIGITAL TWIN STATE
Station ID:              ST_BODY_01 (Underbody Floor Pan Welding)
Observed Operational:    DEGRADED
Sensor Coverage Tier:    MEDIUM
Observed Cycle Time:     145.6s (Nominal: 55.0s)
Station Active WIP:      1 units
Digital Twin Hash:       8c7f4a276bf1d57f...

FLOW ANALYSIS
Arrival Rate (lambda):   0.0182 vps (65.5 vph)
Service Rate (mu):       0.0069 vps (24.7 vph)
Station Utilization (rho): 264.7%
Cycle-Time Drift (dCT):  +164.7% vs Nominal
Queue Growth Rate (dQ/dt): +0.0113 vps
Est. Buffer Depth:       0 units
Bottleneck Candidate:    True
Data Completeness:       30.0%

QUALITY
Quality Events Logged:   0
Quality Status:          CLEAN (0 active defects detected)

PREDICTION
ID:                      PRED-BOTTLENECK-ST_BODY_01-001
Type:                    BOTTLENECK
Target Station:          ST_BODY_01
Probability:             94.0%
Forecast Horizon:        30 minutes
Algorithm Version:       1.0.0-flow-engine

CONFIDENCE
Overall Score:           88.0% (HIGH)
Data Completeness:       30.0%
Evidence Strength:       92.0%
Sensor Coverage Weight:  75.0%

EVIDENCE
- [EV-CT-DRIFT-ST_BODY_01] (SENSOR): Cycle time measured at 145.6s (Nominal: 55.0s)
- [EV-UTIL-ST_BODY_01] (STATISTICAL): Station utilization calculated at 264.7%

RECOMMENDATION
ID:                      REC-REBALANCE-ST_BODY_01-001
Recommended Action:      REBALANCE
Urgency Level:           HIGH
Reasoning:               Station [ST_BODY_01] cycle-time degraded to 145.6s (+164.7%), driving utilization to 264.7%.
Expected Impact:         Prevents downstream main line starvation; restores target line balance.

====================================================
 DEMO COMPLETE - DigitalTwin.ai Working Prototype Verified 
====================================================
```

---

## 5. Technical Architecture

```mermaid
graph TD
    A["Synthetic Assembly Plant"] -->|"Vehicle Passages & Telemetry"| B["Discrete-Event Simulator Engine"]
    B -->|"Observation Envelopes"| C["Stream Ingestor & Order Reconciler"]
    C -->|"Ground-Truth Isolated"| D["Digital Twin State (TwinGraphState)"]
    D -->|"Read-Only Graph Snapshot"| E["Flow & Bottleneck Analyzer"]
    E -->|"Deterministic Flow Metrics"| F["Domain Intelligence Engine"]
    F -->|"Evidence & Confidence Scoring"| G["Prediction & Recommendation"]
    G -->|"Human-in-the-Loop Review"| H["Plant Operator Action"]
```

---

## 6. Core Workflow Chain

```text
Synthetic Factory
       ↓
Production / Events
       ↓
Observation Stream
       ↓
Digital Twin State
       ↓
Flow Analysis
       ↓
Quality Analysis
       ↓
Prediction / Intelligence
       ↓
Confidence
       ↓
Evidence
       ↓
Recommendation
```

---

## 7. Repository Structure

```text
Digitaltwin/
├── domain/                      # Domain entities, invariants, intelligence schemas
│   ├── entities.py              # Station, Vehicle, Buffer entities
│   ├── enums.py                 # Domain enumerations (SensorTier, EventType, etc.)
│   ├── events.py                # Phase 1 EventEnvelope & payload schemas
│   ├── intelligence.py          # Evidence, Confidence, Prediction, Recommendation DTOs
│   ├── invariants.py            # Ground-Truth Isolation assertions
│   └── state.py                 # StationState, ObservedState, InferredState
├── simulator/                   # Discrete-event factory simulator
│   ├── config/                  # Canonical plant config (factory.json) & loader
│   ├── engine/                  # Simulation clock, event queue, ground truth store
│   ├── observation/             # ObservationStream, ObservationGenerator, JSONL sink
│   ├── production/              # ShiftOrchestrator, VehicleArrivalGenerator, manifest
│   ├── scenario/                # ScenarioConfig, ScenarioInjector
│   └── world/                   # SimulatorWorldModel & plant topology graph
├── twin/                        # Digital Twin state & intelligence engine
│   ├── api/                     # StateExporter & SHA-256 snapshot serializer
│   ├── flow/                    # FlowAnalyzer, StationFlowMetrics, metrics math
│   ├── inference/               # GraphInferencer & ConfidenceModel
│   ├── ingestion/               # StreamIngestor & OrderReconciler
│   └── state/                   # TwinGraphState, StationTracker, WIPTracker
├── scripts/                     # Executable scripts & demonstration runners
│   └── run_demo.py              # End-to-end prototype demo entry point
├── tests/                       # Unit & integration test suites
│   ├── test_twin/               # Flow Analyzer & Digital Twin tests (20/20 PASSED)
│   └── simulator_engine/        # Simulator engine & replay tests
├── BUSINESS_PROPOSAL.md         # Round 2 Business Proposal & Technical Strategy
├── FLOW_ENGINE_SPECIFICATION.md # Authoritative Phase 4 Flow Engine Specification
├── README.md                    # Project documentation & sitemap
└── pyproject.toml               # Python package configuration & dependencies
```

---

## 8. Installation & Setup

### Prerequisites
- Python 3.10+ (Tested on Python 3.13)
- `pip` package manager

### Environment Setup

```bash
# Clone the repository
git clone https://github.com/[YOUR-ORG]/Digitaltwin.git
cd Digitaltwin

# Install dependencies (Pydantic v2, NetworkX, Pytest)
pip install -e .
```

---

## 9. Testing & Verification

### Unit & Integration Tests
Run dedicated Phase 4A Flow Analyzer test suite (28 unit tests):

```bash
python -m pytest tests/test_twin/test_flow_analyzer.py -v
```

### Manual Validation Suite (20 Scenarios)
Execute the complete positive manual validation command pack across 20 factory scenarios:

```bash
python scripts/manual_validation/run_validation.py --all
```

### Calibrated False-Alarm / Negative-Control Suite (7 Cases)
Execute the negative-control validation pack evaluating false-positive signal discrimination:

```bash
python scripts/manual_validation/run_validation.py --false-alarm-all
```

👉 Detailed Results Report: [FALSE_ALARM_CALIBRATED_VALIDATION_REPORT.md](FALSE_ALARM_CALIBRATED_VALIDATION_REPORT.md)

### Important Case Validation Pack (9 Cases)
Execute the 9 high-value important factory scenario validators (Downtime, Blocking, Starvation, Defect Propagation, Multiple Defects, Severity Mapping, Combined E2E, Recovery):

```bash
python scripts/manual_validation/run_important_cases.py --all
```

👉 Detailed Results Report: [IMPORTANT_CASE_VALIDATION_REPORT.md](IMPORTANT_CASE_VALIDATION_REPORT.md)

### Full Project Regression Suite

```bash
python -m pytest tests/ -v --deselect tests/simulator_engine/test_shift_orchestrator.py::test_8_hour_shift_execution_no_deadlock
```

*(Note: The 8-hour shift execution test simulates a full 28,800-second discrete event shift and can be run separately when desired).*

---

## 10. Evidence & Ground-Truth Isolation

In compliance with project design principles (ADR-001):
- The Digital Twin engine (`twin/`) is strictly **read-only** with respect to the simulator internal ground truth.
- `StreamIngestor` asserts at runtime that no `GroundTruthStore` or `GroundTruthSnapshot` objects pass through the ingestion boundary.
- All inferences for LOW / NONE sensor tier stations are marked with explicit provenance (`ProvenanceType.INFERRED`).

---

## 11. Business Proposal

For the detailed Round 2 business case, problem framing, target user personas, competitive analysis, and commercialization roadmap, please see:

👉 [BUSINESS_PROPOSAL.md](BUSINESS_PROPOSAL.md)

---

## 12. Current Prototype Limitations & Deployment Strategy

### Explicit Prototype Limitations
- **Synthetic Event Stream**: Uses discrete-event simulation data (`ShiftOrchestrator`); physical OPC-UA / MQTT industrial connectors are planned for Phase 7.
- **Analytical Intelligence**: Flow metrics use exact deterministic queueing physics ($\lambda, \mu, \rho$), not trained deep neural networks or black-box ML models.
- **Console Demonstration Interface**: Demonstration output is CLI-based; a web dashboard UI is planned for Phase 8.

### Maintenance-Window Deployment Strategy
DigitalTwin.ai operates under a **Human-in-the-Loop Supervisory Protocol**:
1. **Real-Time Detection**: FlowAnalyzer detects bottlenecks ($\rho \ge 0.90 \land dCT \ge 0.20 \land dQ/dt > 0.0$) and emits evidence-backed recommendations.
2. **Supervisory Review**: Line supervisors review recommendations alongside attached `evidence_ids`.
3. **Scheduled Execution**: Non-emergency rebalancing actions are scheduled for execution during planned maintenance windows (e.g., end-of-shift or shift-change breaks) to eliminate unintended main-line stoppage costs.
