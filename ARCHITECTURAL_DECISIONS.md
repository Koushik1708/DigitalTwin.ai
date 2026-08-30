# DigitalTwin.ai — Architectural Decision Records (ADR)

This file records key technical and architectural decisions for DigitalTwin.ai.

---

## ADR Template

```markdown
### ADR-XXX: [Short Title]
- **Status**: [Proposed | Accepted | Superseded]
- **Date**: YYYY-MM-DD
- **Decision Door**: [One-Way Door | Two-Way Door]
- **Context & Problem Statement**: 
- **Options Evaluated**:
  1. Option A
  2. Option B
- **Decision & Rationale**:
- **Consequences**:
```

---

## Recorded Decisions

### ADR-001: Strict Architectural Isolation of Ground Truth from Predictive State Engine
- **Status**: Accepted
- **Date**: 2026-08-29
- **Decision Door**: One-Way Door
- **Context & Problem Statement**: 
  To validate predictive lead time and root-cause accuracy objectively, the predictive engine must never have access to ground-truth future states or hidden simulator degradation variables. Leaking ground truth invalidates model evaluation for Round 2.
- **Options Evaluated**:
  1. Shared State Object: Single shared in-memory object for simulator and twin state. (High risk of silent leakage)
  2. Strict Event Boundary: Simulator emits telemetry events to an ingestion bus; Twin State reconstructs operational state purely from emitted events. Ground truth is sent directly to an isolated Evaluation module.
- **Decision & Rationale**: 
  Option 2 selected. Ensures empirical validity of prediction lead-time metrics and ground-truth validation.
- **Consequences**: 
  Requires explicit event schemas and serialization interfaces between the simulator, twin state, and evaluator.

---

### ADR-002: Graph-Based Directed Topology for Assembly Flow Representation
- **Status**: Accepted
- **Date**: 2026-08-29
- **Decision Door**: One-Way Door
- **Context & Problem Statement**: 
  Vehicle assembly lines involve branching sub-assemblies (e.g. body framing, doors, instrument panel sub-lines) feeding into main assembly lines. A simple array or linked list cannot model upstream/downstream bottleneck propagation or part flow accurately.
- **Options Evaluated**:
  1. Linear Array of Stations: Simple list of stations. (Cannot represent sub-assembly fan-in or complex routing)
  2. Directed Acyclic Graph (DAG) with Temporal Traversal: Graph modeling explicit feeder lines, main lines, and quality gates.
- **Decision & Rationale**: 
  Option 2 selected. A directed graph natively supports graph-based bottleneck propagation, WIP queue tracking, and backward defect-origin tracing across sub-assembly branches.
- **Consequences**: 
  Requires graph data structures (e.g. NetworkX or custom adjacency model) and graph traversal algorithms in the Flow Engine.

---

### ADR-003: Explicit Distinction Between Observed vs. Inferred State
- **Status**: Accepted
- **Date**: 2026-08-29
- **Decision Door**: One-Way Door
- **Context & Problem Statement**: 
  Uneven sensor coverage means some stations lack direct telemetry. If inferred state is presented as direct observation, plant operators will lose trust in system reliability.
- **Options Evaluated**:
  1. Unified State Model: Blend observed and inferred values into single station state fields.
  2. Dual-Layer State Representation: Explicitly separate `observed_state` (telemetry-backed) and `inferred_state` (algorithm-backed), attaching explicit confidence levels to inferred states.
- **Decision & Rationale**: 
  Option 2 selected. Enforces transparency, aligns with project constitution, and prevents false certainty on sensor-poor stations.
- **Consequences**: 
  Domain models and API contracts must explicitly differentiate observed values from inferred outputs.

---

### ADR-004: Language-Agnostic JSON Schema v1.0 + Python Pydantic v2 Contract Layer
- **Status**: Accepted
- **Date**: 2026-08-29
- **Decision Door**: Two-Way Door (Contracts language-agnostic; Python adapter interchangeable)
- **Context & Problem Statement**: 
  DigitalTwin.ai requires strict, versioned, machine-readable contracts to decouple future discrete-event simulation, graph prediction engines, evaluation tools, and web UI.
- **Options Evaluated**:
  1. Pure Python Data Classes: Fast to write, but locks contract specs to Python.
  2. JSON Schema Draft-07 / 2020-12 as Source of Truth + Pydantic v2 Python Domain Layer: Language-agnostic contracts exportable/compilable for TypeScript UI while providing high-performance Python validation.
- **Decision & Rationale**: 
  Option 2 selected. Ensures full technology independence for the frontend/API while empowering Python for high-performance simulation and analytics.
- **Consequences**: 
  Versioned schemas stored in `schemas/json/v1/` and mirrored in `domain/`.

---

### ADR-005: Explicit 8-Stage Domain Distinction Framework
- **Status**: Accepted
- **Date**: 2026-08-29
- **Decision Door**: One-Way Door
- **Context & Problem Statement**: 
  In predictive manufacturing twins, confusing observations with derived states, predictions, hypotheses, or human interventions leads to architectural drift and invalid ground truth evaluation.
- **Options Evaluated**:
  1. Loose Event Payload / Generic Dictionary: Flexible, but prone to mixing raw observations with predictions.
  2. Explicit 8-Stage Domain Separation: Enforce distinct classes/schemas for Observation, Derived State, Inference, Prediction, Hypothesis, Recommendation, Intervention, and Outcome.
- **Decision & Rationale**: 
  Option 2 selected. Strictly enforced by domain model invariants and automated tests.
- **Consequences**: 
  Every entity and event payload carries unambiguous type tags, timestamps, and provenance headers.

---

### ADR-006: Custom Integer Microsecond Discrete-Event Engine with Authoritative State Transitions
- **Status**: Accepted
- **Date**: 2026-08-29
- **Decision Door**: One-Way Door
- **Context & Problem Statement**: 
  The synthetic factory simulator requires a deterministic time and scheduling engine for ~40 stations with variable sensor coverage, vehicle flow, queues, and scenario fault injection. Generator-based frameworks (SimPy) introduce snapshot/serialization friction, while fixed-timestep engines ($dt=1\text{s}$) introduce CPU waste and cycle-time quantization errors.
- **Options Evaluated**:
  1. Fixed-Timestep ($dt=1\text{s}$): Loop over all stations every tick.
  2. SimPy Generator Engine: Python generator yield syntax (`yield env.timeout()`).
  3. Custom Integer Microsecond DES Engine: Pure Python priority queue (`heapq`) with 3-tuple tie-breaking `(timestamp_us, priority_tier, sequence_number)` and single authoritative state transition loop.
- **Decision & Rationale**: 
  Option 3 selected. Provides 100% state transparency, microsecond scheduling precision, zero generator snapshotting friction, deterministic event tie-breaking, and enforces Architectural Invariant 13 (single authoritative state transition owner).
- **Consequences**: 
  Requires custom event queue implementation in `simulator/engine/`. Microsecond time is an internal scheduling representation, not a physical measurement accuracy claim.

---

### ADR-007: Deterministic Component-Isolated RNG Stream Architecture
- **Status**: Accepted
- **Date**: 2026-08-29
- **Decision Door**: Two-Way Door
- **Context & Problem Statement**: 
  A manufacturing simulator requires stochastic cycle-time variations, equipment failures, sensor noise, and scenario fault triggers. Global random seeds (`random.seed()`) create cascading random sequence drift when individual components alter their draw consumption.
- **Options Evaluated**:
  1. Global Random Seed: Shared global RNG across all simulation entities.
  2. Component-Isolated RNG Streams: Master `SeedSequence` using NumPy `PCG64` to spawn independent `numpy.random.Generator` instances for each station, vehicle generator, sensor noise module, and scenario engine.
- **Decision & Rationale**: 
  Option 2 selected. Guarantees that modifying random consumption inside one station does not alter the random number sequence of unrelated stations.
- **Consequences**: 
  All stochastic components must accept an explicitly passed `numpy.random.Generator` instance owned by `RNGManager`.

