# DigitalTwin.ai — Project Constitution

## 1. Core Engineering Principles

1. **Truth Over Speed**: Prioritize correctness, precision, and empirical evidence over hasty implementations.
2. **Observed vs. Inferred Strict Separation**: Observed data (direct sensors, manual logs, explicit quality checks) must NEVER be mixed with or presented as inferred state (propagated bottlenecks, predicted defect origins, estimated station degradation).
3. **Ground Truth Isolation**: The synthetic simulator's ground truth state must remain completely isolated from inference, prediction, and digital twin state calculations. Predictive engines must only consume explicit observations.
4. **Confidence as a First-Class Citizen**: Every prediction, anomaly score, and root-cause hypothesis must expose an explicit, non-arbitrary confidence score backed by quantifiable factors (data completeness, sensor coverage, evidence strength, historical alignment).
5. **Evidence-First Architecture**: Every prediction or recommendation must provide a clear, inspectable chain of evidence (source telemetry, timing, station graph path, analytical method).
6. **Human-in-the-Loop Decision Support**: DigitalTwin.ai provides decision support and ranked recommendations for plant personnel. It does not act as an autonomous factory controller.
7. **Deterministic Logic First**: Use deterministic, queueing, graph-theoretic, and statistical methods for core numerical reasoning. LLMs must only be used for contextual summary, narrative explanations, and natural operator interaction—never as the primary source of numerical truth or inference.
8. **Minimal Surgical Complexity**: Avoid premature microservices, heavy frameworks, or unnecessary technology layers. System architecture must remain lean, reproducible, and verifiable.

---

## 2. Non-Goals & Anti-Patterns

DigitalTwin.ai explicitly rejects the following patterns:
- **NOT** a generic 3D factory model or visual animation tool.
- **NOT** a generic AI chatbot or passive LLM wrapper.
- **NOT** an isolated predictive maintenance tool for single machines.
- **NOT** a static monitoring dashboard that only shows historical telemetry ("Hindsight").
- **NOT** an autonomous PLC / line shutdown controller.
- **NOT** a system that fabricates synthetic telemetry or high confidence when data is missing.

---

## 3. Mission Execution Protocol

1. **Controlled Engineering Missions**: Implementation proceeds strictly through structured, incremental missions.
2. **Explicit Verification**: No feature or phase is considered complete without passing verified test cases and demonstrating reproducible metrics.
3. **Architectural Traceability**: All major decisions must be documented in `ARCHITECTURAL_DECISIONS.md`.
