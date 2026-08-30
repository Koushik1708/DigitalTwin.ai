# DigitalTwin.ai — Phase 4 Specification: Flow & Bottleneck Intelligence Engine

**Document Status:** APPROVED TECHNICAL SPECIFICATION (Audited & Corrected)  
**Phase:** Phase 4 — Flow & Bottleneck Intelligence Engine  
**Authoritative References:** `ROADMAP.md`, `PROJECT_CONSTITUTION.md`, `INITIAL_ARCHITECTURE.md`, `ARCHITECTURAL_DECISIONS.md`, `ASSUMPTIONS.md`, `DOMAIN_GLOSSARY.md`, `DOMAIN_RELATIONSHIPS.md`, `domain/intelligence.py`, `schemas/json/v1/prediction.json`, `PHASE4_SPECIFICATION_AUDIT.md`

---

## A. Scope & Non-Goals

### 1. Scope
The **Flow & Bottleneck Intelligence Engine** (Phase 4) is responsible for providing predictive foresight regarding manufacturing flow disruptions across the vehicle assembly plant topology. Specifically, Phase 4 executes:
- Continuous calculation of station-level flow metrics (arrival rate $\lambda$, service rate $\mu$, utilization $\rho$, cycle-time drift $\Delta CT$).
- Queue accumulation modeling across inter-station buffers ($K_{\text{buffer}}$).
- Multi-hop queue accumulation propagation forecasting along the directed plant topology graph.
- Probabilistic prediction generation for emerging bottlenecks (`PredictionType.BOTTLENECK`) and queue propagation (`PredictionType.QUEUE_PROPAGATION`).
- Multi-factor confidence scoring and machine-referenceable evidence collection for all generated predictions.
- Schema-compliant export of `Prediction` domain objects validating against Phase 1 contracts.

### 2. Non-Goals & Architectural Boundaries
Phase 4 explicitly excludes the following capabilities (`[EXPLICIT REQUIREMENT]`):
- **Ground Truth Access:** Reading or referencing simulator internal reality (`GroundTruthStore`, `simulator.world`, latent degradation states, or hidden scenario states) is strictly prohibited (Constitution Principle 3, ADR-001).
- **Defect Origin Tracing:** Backward temporal graph tracing for quality defects is out of scope (deferred to Phase 5: Quality & Defect-Origin Intelligence Engine).
- **Recommendation & Intervention Generation:** Formulating human-in-the-loop interventions (`Recommendation`, `Intervention`) is out of scope (deferred to Phase 6: Confidence, Evidence & Recommendation Engine).
- **Historical Replay & What-If Simulation:** Historical scenario evaluation and intervention rebalancing are out of scope (deferred to Phase 7: Validation, Historical Replay & What-If Simulation).
- **Autonomous Line Control:** Phase 4 does not perform autonomous line speed adjustment or PLC actuation (Constitution Principle 6).
- **LLM Numerical Prediction:** LLMs are prohibited from performing numerical flow calculations or probability estimations (Constitution Principle 7).

---

## B. Phase 3 Capability & Integration Matrix

The Flow Engine consumes data strictly through public read-only interfaces of Phase 3 components and static topology models. The following capability matrix specifies exact sources, transformations, and integration prerequisites:

| Required Phase 4 Input | Existing Phase 3 / System Source | Available? | Required Transformation / Path | Integration Status / Prerequisite |
| :--- | :--- | :--- | :--- | :--- |
| **Observed & Inferred Station Operational State** | `TwinGraphState.get_station_state(station_id)` | **YES** | Read `StationState.observed_state` and `StationState.inferred_state`. | Fully Available in Phase 3. |
| **Current Cycle Time ($CT_{\text{eff}}$)** | `StationState.observed_state.current_cycle_time_seconds` / `inferred_state.estimated_cycle_time_seconds` | **YES** | Use observed value for `HIGH`/`MEDIUM` tiers; inferred value for `LOW`/`NONE` tiers. | Fully Available in Phase 3. |
| **Station WIP Count** | `TwinGraphState.wip_tracker.get_station_wip_count(station_id)` | **YES** | Direct integer query of active vehicles present at station node. | Fully Available in Phase 3. |
| **Inter-Station Buffer Queue Depth** | `TwinGraphState.wip_tracker.get_estimated_buffer_depth(buffer_id)` | **PARTIAL (GAP)** | `WIPTracker` contains method, but `TwinGraphState.handle_envelope()` does not call `record_station_entry/exit`. `_buffer_counters` is unpopulated. | **PREREQUISITE:** Implement Option A (Flow Engine derives buffer WIP as $WIP_{\text{buffer}} = WIP_{\text{active}} - \sum WIP_{\text{station}}$) or Option B (Update `TwinGraphState` event handler to track buffer entry/exit). |
| **Station Topology Graph (`upstream`, `downstream`)** | `SimulatorWorldModel` / `SimulatorTopologyAdapter` (via `TwinGraphState._world`) | **YES** | Query `topology.get_predecessors(station_id)` and `topology.get_successors(station_id)`. `StationState` does NOT expose topology IDs. | **VERIFIED:** Query via `SimulatorWorldModel` boundary. NetworkX types strictly encapsulated. |
| **Nominal Station Cycle Time ($CT_{\text{nominal}}$)** | `StationDefinition.nominal_cycle_time_seconds` (via `SimulatorWorldModel`) | **YES** | Direct property access from `StationDefinition`. | Fully Available in Phase 3 world model. |
| **Buffer Capacity ($K_{\text{buffer}}$)** | `StationDefinition.buffer_capacity` (via `SimulatorWorldModel`) | **YES** | Direct property access (default = 5 in `StationDefinition`). | Fully Available in Phase 3 world model (`PROVEN FROM SOURCE`). |
| **Machine-Referenceable Evidence IDs** | `StationTracker._evidence_ids` / `EventEnvelope.event_id` | **YES** | Extract recent event/passage IDs from `inferred_state.evidence_ids`. | Fully Available in Phase 3. |

---

## C. Ground-Truth Isolation Boundary

- **Isolation Invariant:** The Flow Engine MUST NOT import modules from `simulator.world`, `simulator.engine`, or `simulator.model.ground_truth` (`[EXPLICIT REQUIREMENT]`, Constitution Principle 3).
- **Verification Rule:** All unit and integration tests for Phase 4 must invoke `domain.invariants.assert_ground_truth_isolation()` to enforce that no `GroundTruthStore` instance is present in the flow engine call stack.

---

## D. Station Flow Metrics Categorization & Formulas

Flow metrics are strictly categorized by provenance:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                             PROVENANCE CATEGORIZATION                       │
│                                                                             │
│  1. OBSERVED METRICS: Directly measured by HIGH/MEDIUM tier PLC/sensors    │
│     - CT_observed = StationState.observed_state.current_cycle_time_seconds  │
│     - WIP_station  = StationState.observed_state.wip_count                  │
│                                                                             │
│  2. INFERRED METRICS: Algorithmically estimated for LOW/NONE tier stations │
│     - CT_inferred  = StationState.inferred_state.estimated_cycle_time_sec   │
│                                                                             │
│  3. DERIVED METRICS: Deterministically computed mathematical combinations  │
│     - Effective CT:  CT_eff = CT_observed (HIGH/MED) or CT_inferred (LOW/NONE)│
│     - Service Rate:  μ_i = 1 / max(1.0, CT_eff)                             │
│     - Arrival Rate:  λ_i = N_arrivals([t - W, t]) / W                       │
│     - Utilization:   ρ_i = λ_i * CT_eff                                     │
│     - Queue Growth: dQ_i/dt = λ_i - μ_i                                     │
│     - CT Drift:     ΔCT_i = (CT_eff - CT_nominal) / CT_nominal              │
│                                                                             │
│  4. PREDICTIONS: Probabilistic forecasts targeting future horizons          │
│     - Prediction(BOTTLENECK, QUEUE_PROPAGATION) DTOs                        │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Mathematical Definitions

1. **Effective Cycle Time ($CT_{\text{eff}}$) `[DERIVED METRIC]`:**
   $$CT_{\text{eff}}(S_i, t) = 
   \begin{cases} 
   CT_{\text{observed}}(S_i, t) & \text{if } S_i \in \{\text{HIGH}, \text{MEDIUM}\} \\
   CT_{\text{inferred}}(S_i, t) & \text{if } S_i \in \{\text{LOW}, \text{NONE}\} 
   \end{cases}$$

2. **Service Rate ($\mu_i$) `[DERIVED METRIC]`:**
   $$\mu_i(t) = \frac{1}{\max(1.0, CT_{\text{eff}}(S_i, t))} \quad [\text{vehicles / second}]$$

3. **Arrival Rate ($\lambda_i$) `[DERIVED METRIC]`:**
   Calculated over rolling window $W$ (seconds):
   $$\lambda_i(t, W) = \frac{N_{\text{arrivals}}(S_i, [t - W, t])}{W} \quad [\text{vehicles / second}]$$
   *Cold-Start Rule:* For $t_{\text{sim}} < W$, fallback to nominal arrival rate $\lambda_i = \mu_{\text{nominal}}(S_i)$ with `data_completeness = 0.30` and `ConfidenceLevel.LOW`.

4. **Station Utilization ($\rho_i$) `[DERIVED METRIC]`:**
   $$\rho_i(t) = \frac{\lambda_i(t, W)}{\mu_i(t)} = \lambda_i(t, W) \cdot CT_{\text{eff}}(S_i, t)$$

5. **Cycle-Time Drift ($\Delta CT_i$) `[DERIVED METRIC]`:**
   $$\Delta CT_i(t) = \frac{CT_{\text{eff}}(S_i, t) - CT_{\text{nominal}}(S_i)}{CT_{\text{nominal}}(S_i)}$$

6. **Queue Growth Rate ($\frac{dQ_i}{dt}$) `[DERIVED METRIC]`:**
   $$\frac{dQ_i}{dt}(t) = \lambda_i(t, W) - \mu_i(t) \quad [\text{vehicles / second}]$$

7. **Linear Projected Queue Depth ($Q_{\text{proj}}$) `[PREDICTION METRIC]`:**
   For forecast horizon $H$ (seconds):
   $$Q_{\text{proj}}(S_i, t + H) = \max\left(0, Q_{\text{current}}(S_i, t) + H \cdot \left(\lambda_i(t, W) - \mu_i(t)\right)\right)$$

---

## E. Queueing Model Selection & Sub-Assembly Fan-In

### 1. Model Selection (`[ENGINEERING DECISION]`)
- **Selected Model:** Deterministic Discrete Time-Step Graph Flow Simulation (`[ENGINEERING DECISION]`).
- **Justification:** Vehicle assembly lines operate as tightly paced, deterministic discrete-event networks. Analytical $M/M/1/K$ queueing assumes Poisson arrivals and exponential service times, which introduce false variance tail risks on paced assembly operations. Discrete graph flow simulation accurately preserves finite buffer caps ($K_{\text{buffer}}$) and exact vehicle conservation across fan-in sub-assembly branches (`[DERIVED REQUIREMENT]`).

### 2. Fan-In Sub-Assembly Synchronization (`[DERIVED REQUIREMENT]`)
For a fan-in station $S_{\text{fan-in}}$ (e.g. Zone 1 Main Framing St 07) fed by sub-assembly branches $u_1, u_2, \dots, u_m$ (e.g. Underbody St 01–03 and Side Framing St 04–06):
- **Feeder Synchronization Constraint:**
  $$\mu_{\text{effective\_feeder}}(S_{\text{fan-in}}) = \min_{j \in \{1 \dots m\}} (\mu_{u_j})$$
- **Starvation Propagation Rule:** If any feeder sub-assembly branch $u_j$ experiences cycle-time degradation or breakdown ($\mu_{u_j} < \mu_{\text{nominal}}$), downstream station $S_{\text{fan-in}}$ will become starved once intermediate buffer $Q_{u_j \to \text{fan-in}}$ is depleted.

---

## F. Downstream Propagation Model

When station $S_i$ experiences cycle-time degradation ($\Delta CT_i > \text{threshold}$):

1. **Upstream Blocking Propagation:**  
   WIP accumulates in buffer $Q_{i-1 \to i}$ at rate $\frac{dQ}{dt} = \mu_{i-1} - \mu_i$.  
   Estimated time to upstream blocking $T_{\text{block}}(S_{i-1})$:
   $$T_{\text{block}}(S_{i-1}) = \frac{K_{\text{buffer}} - Q_{\text{current}}(Q_{i-1 \to i})}{\max\left(10^{-6}, \mu_{i-1} - \mu_i\right)}$$

2. **Downstream Starvation Propagation:**  
   Downstream station $S_{i+1}$ receives reduced arrival rate $\lambda_{i+1} = \mu_i$.  
   Estimated time to downstream starvation $T_{\text{starve}}(S_{i+1})$:
   $$T_{\text{starve}}(S_{i+1}) = \frac{Q_{\text{current}}(Q_{i \to i+1})}{\max\left(10^{-6}, \mu_{i+1} - \mu_i\right)}$$

---

## G. Prediction Domain Contract & Lead Time Distinction

### 1. Distinction: Forecast Horizon vs. Empirical Lead Time (`[EXPLICIT REQUIREMENT]`)
- **`Prediction.horizon_minutes` (`[PREDICTION CONTRACT PARAMETER]`):**  
  Field on `Prediction` Pydantic model (`horizon_minutes: float = Field(gt=0.0)`). Represents the forward forecast window represented by the prediction (e.g., forecasting queue buildup $20.0$ minutes ahead).
- **`Outcome.lead_time_minutes` (`[EMPIRICAL EVALUATION METRIC]`):**  
  Field on `Outcome` Pydantic model (`domain/intelligence.py` Line 127). Represents the post-hoc empirical duration measured between prediction emission and physical disruption manifestation:
  $$\text{Lead Time} = t_{\text{disruption\_manifested}} - t_{\text{prediction\_emitted}}$$
  `ASSUMPTIONS.md` (ASM-003) target: Empirical lead time MUST exceed $15.0$ minutes on benchmark scenarios (`[EXPLICIT REQUIREMENT]`).

### 2. Prediction Domain Model Schema (`domain/intelligence.py`)
Phase 4 constructs `Prediction` domain objects validating against Phase 1 contracts:
```python
class Prediction(BaseModel):
    prediction_id: str
    prediction_type: PredictionType  # BOTTLENECK or QUEUE_PROPAGATION
    target_station_id: str
    created_at: datetime
    horizon_minutes: float = Field(gt=0.0)
    probability: float = Field(ge=0.0, le=1.0)
    confidence: Confidence
    projected_wip_impact: Optional[int] = None
    evidence_ids: List[str] = Field(min_length=1)
    algorithm_version: str
```

### 3. Projected WIP Impact Formula (`[DERIVED REQUIREMENT]`)
For `Prediction.projected_wip_impact` (`Optional[int]`):
$$\text{projected\_wip\_impact}(S_i, H) = \sum_{S_j \in \text{DownstreamPath}(S_i, H)} \left( \text{wip\_count}(S_j) + Q_{\text{proj}}(S_j, t + H) \right)$$

---

## H. Multi-Factor Confidence & Evidence Requirements

### 1. Multi-Factor Confidence Assessment (`[EXPLICIT REQUIREMENT]`)
Every prediction MUST attach an explicit multi-factor `Confidence` object (`domain/intelligence.py` Lines 36–50):
$$C_{\text{score}} = w_1 \cdot \text{data\_completeness} + w_2 \cdot \text{evidence\_strength} + w_3 \cdot \text{sensor\_coverage\_weight}$$

- `sensor_coverage_weight`: 1.0 for `HIGH`, 0.75 for `MEDIUM`, 0.50 for `LOW`, 0.25 for `NONE` (`INITIAL_ARCHITECTURE.md` Section 4).
- `data_completeness`: Ratio of observed telemetry events to expected events in rolling window $W$.
- `evidence_strength`: Normalized magnitude of metric deviation ($\min(1.0, \Delta CT_i / 0.50)$).
- `uncertainty_reasons`: Explicit text explanations appended when factors drop below 0.70 (e.g., `"Station ST_PAINT_14 relies on LOW sensor tier inferred state"`).

### 2. Evidence Attachment Path (`[EXPLICIT REQUIREMENT]`)
- `Prediction.evidence_ids` MUST contain $\ge 1$ machine-referenceable ID string (`min_length=1`).
- Evidence IDs are extracted directly from Phase 3 `StationTracker._evidence_ids` (which stores recent `EventEnvelope.event_id` or `VehicleStationPassage.passage_id` strings).

---

## I. Open Specification Decisions (OSD Classifications)

The following candidate parameter values are classified as **ENGINEERING DECISIONS / OPEN SPECIFICATION DECISIONS** (`[ENGINEERING DECISION]`) and are NOT source-backed mandatory requirements:

| Decision ID | Parameter | Candidate Value / Options | Classification | Status |
| :--- | :--- | :--- | :--- | :--- |
| **OSD-F4-01** | Rolling Calculation Window ($W$) | $60\text{s}$ vs $180\text{s}$ vs $300\text{s}$ | `[ENGINEERING DECISION]` | Candidate default: $180\text{s}$ (3 mins) |
| **OSD-F4-02** | Critical Utilization Threshold ($\rho_{\text{critical}}$) | $0.85$ vs $0.90$ vs $0.95$ | `[ENGINEERING DECISION]` | Candidate default: $0.90$ |
| **OSD-F4-03** | Default Buffer Capacity ($K_{\text{buffer}}$) | $5$ vehicles | `[PROVEN FROM SOURCE]` | Fixed in `StationDefinition.buffer_capacity = 5` (`simulator/world/models.py` L62) |
| **OSD-F4-04** | Evaluation Cadence ($\Delta t_{\text{eval}}$) | Per event vs Periodic $10\text{s}$ tick | `[ENGINEERING DECISION]` | Candidate default: Periodic $10\text{s}$ tick |
| **OSD-F4-05** | Prediction Cooldown Window ($T_{\text{cooldown}}$) | $180\text{s}$ vs $300\text{s}$ vs $600\text{s}$ | `[ENGINEERING DECISION]` | Candidate default: $300\text{s}$ (5 mins) |
| **OSD-F4-06** | Minimum Confidence Threshold ($C_{\text{min}}$) | $0.40$ vs $0.50$ | `[ENGINEERING DECISION]` | Candidate default: $0.40$ |
| **OSD-F4-07** | Precision Protocol Evaluation Protocol | $\text{Precision} = \frac{TP}{TP + FP}$ | `[UNRESOLVED PROTOCOL]` | Deferred to Phase 7 Evaluator Specification |

---

## J. Categorized Acceptance Criteria

### 1. SOURCE-BACKED ACCEPTANCE CRITERIA
- **AC-F4-S01 (Ground Truth Isolation):** Zero imports or calls to `simulator.world` or `GroundTruthStore`, verified by `test_phase4_ground_truth_isolation.py` (`[EXPLICIT REQUIREMENT]`, Constitution Principle 3).
- **AC-F4-S02 (Lead-Time Threshold):** Bottleneck predictions emitted with empirical lead time $> 15.0$ minutes prior to physical disruption (`[EXPLICIT REQUIREMENT]`, `ASSUMPTIONS.md` ASM-003).
- **AC-F4-S03 (Schema Compliance):** 100% of emitted `Prediction` objects validate against `domain.intelligence.Prediction` and `schemas/json/v1/prediction.json` (`[EXPLICIT REQUIREMENT]`).
- **AC-F4-S04 (Evidence Linkage):** 100% of generated `Prediction` instances contain $\ge 1$ machine-referenceable evidence ID (`[EXPLICIT REQUIREMENT]`, `domain/intelligence.py` L66).
- **AC-F4-S05 (Multi-Factor Confidence):** 100% of generated predictions attach multi-factor `Confidence` objects with explicit uncertainty reasons for low-tier stations (`[EXPLICIT REQUIREMENT]`, Constitution Principle 4).

### 2. DERIVED ACCEPTANCE CRITERIA
- **AC-F4-D01 (Topology Traversal):** Queue propagation correctly traverses upstream/downstream DAG edges queried via `SimulatorWorldModel` / `SimulatorTopologyAdapter` without exposing NetworkX types (`[DERIVED REQUIREMENT]`).
- **AC-F4-D02 (Sub-Assembly Synchronization):** Fan-in stations correctly model feeder branch starvation when any upstream sub-assembly branch degrades (`[DERIVED REQUIREMENT]`).
- **AC-F4-D03 (Projected WIP Calculation):** `Prediction.projected_wip_impact` correctly calculates cumulative downstream WIP along propagation paths (`[DERIVED REQUIREMENT]`).

### 3. ENGINEERING ACCEPTANCE CRITERIA
- **AC-F4-E01 (Debouncing):** Flow Engine debounces duplicate predictions for the same station within $T_{\text{cooldown}} = 300\text{s}$ (`[ENGINEERING DECISION]`).
- **AC-F4-E02 (Performance):** Flow evaluation tick completes in $< 5.0\text{ms}$ CPU time, preserving event ingestion throughput $> 1000$ events/sec (`[ENGINEERING DECISION]`).

### 4. PHASE 7 EVALUATION CRITERIA
- **AC-F4-P01 (Precision Target > 80%):** Post-hoc prediction evaluation protocol against Ground Truth Evaluator achieves $> 80\%$ precision on benchmark scenarios (`[UNRESOLVED — DEFERRED TO PHASE 7]`).

---

## K. Proposed Implementation Missions

When Phase 4 implementation is authorized:

- **Mission 04A: Flow Metrics Engine (`twin/flow/flow_analyzer.py`)**  
  Implement station flow metrics ($\lambda, \mu, \rho, \Delta CT, \frac{dQ}{dt}$) and rolling window tracking.
- **Mission 04B: Queue Accumulation & Graph Propagation Engine (`twin/flow/propagation_engine.py`)**  
  Implement graph-based WIP queue propagation forecasting along plant DAG topology.
- **Mission 04C: Prediction Generator & Confidence Packager (`twin/flow/prediction_generator.py`)**  
  Implement `Prediction` DTO construction, evidence linking, and debouncing.
- **Mission 04D: Phase 4 Regression & Evaluation Suite (`tests/test_flow_engine.py`)**  
  End-to-end integration tests and benchmark scenario verification.

---

## L. Evidence Ledger

| Requirement / Item | Source Reference | Exact Evidence | Classification | Status |
| :--- | :--- | :--- | :--- | :--- |
| Ground Truth Isolation Boundary | `PROJECT_CONSTITUTION.md` Principle 3, `ARCHITECTURAL_DECISIONS.md` ADR-001 | "Ground truth state must remain completely isolated from inference, prediction..." | **PROVEN FROM SOURCE** | Verified |
| Observed vs Inferred State Separation | `PROJECT_CONSTITUTION.md` Principle 2, `ARCHITECTURAL_DECISIONS.md` ADR-003 | "Observed data must NEVER be mixed with or presented as inferred state..." | **PROVEN FROM SOURCE** | Verified |
| Multi-Factor Confidence Model | `PROJECT_CONSTITUTION.md` Principle 4, `domain/intelligence.py` Line 36 | `Confidence(score, level, data_completeness, evidence_strength, sensor_coverage_weight, uncertainty_reasons)` | **PROVEN FROM SOURCE** | Verified |
| Machine Evidence Attachment (`evidence_ids`) | `PROJECT_CONSTITUTION.md` Principle 5, `domain/intelligence.py` Line 66 | `evidence_ids: List[str] = Field(min_length=1)` | **PROVEN FROM SOURCE** | Verified |
| Deterministic Numerical Logic (No LLM) | `PROJECT_CONSTITUTION.md` Principle 7 | "Use deterministic, queueing, graph-theoretic, and statistical methods... LLMs must only be used for contextual summary" | **PROVEN FROM SOURCE** | Verified |
| Human-in-the-Loop (No Autonomous Control) | `PROJECT_CONSTITUTION.md` Principle 6 | "DigitalTwin.ai provides decision support... It does not act as an autonomous factory controller." | **PROVEN FROM SOURCE** | Verified |
| Lead Time Target $> 15$ minutes | `ASSUMPTIONS.md` ASM-003 | "Bottleneck prediction lead time > 15 minutes with precision > 80% on scenario benchmarks." | **PROVEN FROM SOURCE** | Verified |
| Precision Target $> 80\%$ | `ASSUMPTIONS.md` ASM-003 | "precision > 80% on scenario benchmarks." | **PROVEN FROM SOURCE** | Unresolved Protocol (Deferred to Phase 7) |
| Sensor Tier Baseline Weights | `INITIAL_ARCHITECTURE.md` Section 4 | `HIGH`: 1.0, `MEDIUM`: 0.75, `LOW`: 0.50, `NONE`: 0.25 | **PROVEN FROM SOURCE** | Verified |
| `Prediction` Pydantic Contract & JSON Schema | `domain/intelligence.py`, `schemas/json/v1/prediction.json` | Pydantic v2 `Prediction` model & JSON Schema v1.0 | **PROVEN FROM SOURCE** | Verified |
| Station Buffer Default Capacity $K=5$ | `simulator/world/models.py` Line 62 | `buffer_capacity: int = Field(default=5, ge=0)` | **PROVEN FROM SOURCE** | Verified |
| Read-Only `TwinGraphState` Integration Boundary | System Architecture | Read `StationState` via `get_station_state()` without mutating twin state | **DERIVED** | Verified |
| Topology Access via `SimulatorWorldModel` | `domain/state.py` inspection | `StationState` lacks topology fields; query `SimulatorWorldModel` boundary | **DERIVED** | Verified |
| WIP Buffer Depth Calculation (Option A vs B) | `twin/state/wip_tracker.py` inspection | `WIPTracker` buffer counters unpopulated in Phase 3; derive buffer depth in Flow Engine | **DERIVED / PREREQUISITE** | Resolved as Prerequisite |
| Sub-Assembly Fan-In Min-Service Rule | Plant Topology Graph | Feeder branch synchronization rule | **DERIVED** | Verified |
| Discrete Graph Simulation vs $M/M/1/K$ | Architectural Selection | Selected for deterministic assembly flow modeling without exponential assumptions | **ENGINEERING DECISION** | Verified |
| Candidate Parameters ($W, \rho_{\text{critical}}, \Delta t_{\text{eval}}, T_{\text{cooldown}}, C_{\text{min}}$) | Calibration Candidates | Candidate defaults ($W=180\text{s}, \rho=0.90, \Delta t=10\text{s}, T=300\text{s}, C=0.40$) | **ENGINEERING DECISION** | Verified |

---

**FINAL STATUS:**  
**PHASE 4 SPECIFICATION VERIFIED — IMPLEMENTATION AUTHORIZED**
