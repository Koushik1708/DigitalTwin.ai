# DigitalTwin.ai — Domain Relationships & Data Flow

This document details entity cardinalities, lifecycles, provenance flow, and structural relationships across **DigitalTwin.ai**.

---

## 1. Domain Entity Relationship Diagram

```
                             ┌──────────────┐
                             │    Plant     │
                             └──────┬───────┘
                                    │ 1
                                    ▼ *
                             ┌──────────────┐
                             │ProductionLine│
                             └──────┬───────┘
                                    │ 1
                                    ▼ * (Directed Graph Topological Edges)
                             ┌──────────────┐
                             │   Station    │◄─────────────────┐
                             └──────┬───────┘                  │
                                    │ 1                        │
                                    ▼ *                        │ Origin / Detection
                             ┌──────────────┐                  │
                             │    Sensor    │                  │
                             └──────┬───────┘                  │
                                    │ 1                        │
                                    ▼ *                        │
┌──────────────┐   1      *  ┌──────────────┐    *        1 ┌──┴───────────┐
│   Vehicle    ├────────────►│VehiclePassage├──────────────►│ QualityEvent │
└──────┬───────┘             └──────────────┘               └───▲──────────┘
       │ 1                                                      │
       ▼ *                                                      │ References
┌──────────────┐             ┌──────────────┐              ┌────┴──────────┐
│TelemetryEvent│             │StationState  │              │CauseHypothesis│
└──────┬───────┘             └──────┬───────┘              └────▲──────────┘
       │ 1                          │ 1                         │
       ▼ *                          ▼ *                         │ Traces To
┌──────────────┐             ┌──────────────┐                   │
│   Evidence   ├────────────►│  Prediction  ├───────────────────┘
└──────────────┘             └──────┬───────┘
                                    │ 1
                                    ▼ *
                             ┌──────────────┐
                             │Recommendation│
                             └──────┬───────┘
                                    │ 1
                                    ▼ 0..1
                             ┌──────────────┐
                             │ Intervention │
                             └──────┬───────┘
                                    │ 1
                                    ▼ 1
                             ┌──────────────┐
                             │   Outcome    │
                             └──────────────┘
```

---

## 2. Relationships & Provenance Rules

### A. Topology Relationships
- **Plant → ProductionLine**: 1-to-many. A plant contains multiple assembly lines.
- **ProductionLine → Station**: 1-to-many directed graph. Stations maintain `upstream_station_ids` and `downstream_station_ids` representing physical flow and sub-assembly fan-in.

### B. Tracking & Passage Relationships
- **Vehicle → VehicleStationPassage → Station**: A vehicle accumulates an ordered sequence of passage events across stations as it travels down the line.
- **Station → Sensor → TelemetryEvent**: Station sensors record discrete telemetry streams.

### C. Quality & Tracing Relationships
- **QualityEvent**: References `vehicle_id` and `detection_station_id`.
- **CauseHypothesis**: Connects a `quality_event_id` or `prediction_id` to candidate `origin_station_ids`, assigning candidate probabilities, confidence scores, and machine-referenceable `evidence_ids`.

### D. Intelligence & Recommendation Loop
- **StationState → Prediction**: Computed state changes trigger bottleneck or degradation predictions.
- **Prediction → Evidence**: Every prediction references explicit `evidence_ids`.
- **Prediction → Recommendation**: Probabilistic predictions generate human-in-the-loop recommendations.
- **Recommendation → Intervention → Outcome**: Human actions are linked to recommendations, producing measured outcomes evaluated by the Ground Truth Evaluator.

---

## 3. The Provenance Hierarchy

All data elements carry explicit provenance metadata:

```
  DIRECT_SENSOR        (Level 1: Un-manipulated instrumentation readings)
       │
       ▼
  OPERATOR             (Level 2: Manual human input logs)
       │
       ▼
  DERIVED              (Level 3: Deterministic physical/mathematical formulas)
       │
       ▼
  INFERRED             (Level 4: Graph propagation, statistical estimation)
       │
       ▼
  SIMULATION_GROUND    (Level 5: Simulator hidden internal truth — Evaluation only)
```
