# DigitalTwin.ai — Initial Conceptual Architecture

## 1. System Layers Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           11. USER INTERFACE                            │
│           (Floor Supervisor View | Plant Manager | Leadership)          │
└────────────────────────────────────▲────────────────────────────────────┘
                                     │ REST / WebSocket API
┌────────────────────────────────────┴────────────────────────────────────┐
│                             10. API LAYER                               │
└────────────────────────────────────▲────────────────────────────────────┘
                                     │ Structured DTOs
┌────────────────────────────────────┴────────────────────────────────────┐
│                    9. VALIDATION & FEEDBACK ENGINE                      │
│            (Evaluates predictions against simulator Ground Truth)        │
└────────────────────────────────────▲────────────────────────────────────┘
                                     │
┌────────────────────────────────────┴────────────────────────────────────┐
│                      8. RECOMMENDATION ENGINE                           │
│       (Inspect | Rebalance | Escalate | Monitor + Action Impact)        │
└────────────────────────────────────▲────────────────────────────────────┘
                                     │
┌────────────────────────────────────┴────────────────────────────────────┐
│                   7. EVIDENCE & CONFIDENCE ENGINE                       │
│    (Exposes evidence chain, data completeness, confidence factors)      │
└────────────────────────────────────▲────────────────────────────────────┘
                                     │
┌────────────────────────────────────┴────────────────────────────────────┐
│                6. ROOT-CAUSE / DEFECT-ORIGIN ENGINE                     │
│    (Traces late detected defects backward through temporal graph)       │
└────────────────────────────────────▲────────────────────────────────────┘
                                     │
┌────────────────────────────────────┴────────────────────────────────────┐
│                     5. PROPAGATION ENGINE                               │
│  (Simulates queue growth, starvation/blocking across station graph)     │
└────────────────────────────────────▲────────────────────────────────────┘
                                     │
┌────────────────────────────────────┴────────────────────────────────────┐
│                 4. FLOW & QUALITY ANALYZER ENGINES                      │
│     (Cycle time deviation, queue buildup, torque/vibration risk)        │
└────────────────────────────────────▲────────────────────────────────────┘
                                     │
┌────────────────────────────────────┴────────────────────────────────────┐
│                       3. DIGITAL TWIN STATE                             │
│     (Station-and-Flow Directed Graph, Vehicle Tracking, State Store)    │
└────────────────────────────────────▲────────────────────────────────────┘
                                     │
┌────────────────────────────────────┴────────────────────────────────────┐
│                    2. DATA INGESTION & NORMALIZER                       │
│       (Normalizes high, medium, low, and manual telemetry feeds)        │
└────────────────────────────────────▲────────────────────────────────────┘
                                     │ Telemetry / Event Stream
┌────────────────────────────────────┴────────────────────────────────────┐
│                     1. SYNTHETIC FACTORY SIMULATOR                      │
│  (40 Stations across Body, Paint, Final, Inspection + Ground Truth)     │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Factory Station-and-Flow Topology Model

The target prototype model simulates a ~40-station mixed-model vehicle assembly line across four major production zones:

```
  ZONE 1: BODY CONSTRUCTION (Stations 01–10)
  ├── Sub-assembly sub-graphs (Left/Right Side Framing fan-in)
  └── Main Underbody Joining & Respot Welding

  ZONE 2: PAINT SHOP (Stations 11–20)
  ├── E-Coat & Oven Drying
  ├── Sealer & Primer Application
  └── Topcoat & Clearcoat Application

  ZONE 3: FINAL ASSEMBLY (Stations 21–34)
  ├── Chassis Marriage (Engine/Transmission/Axle Dropping)
  ├── Electrical Harness & Instrument Panel Installation
  └── Trim, Glass, Doors & Interior Fitment

  ZONE 4: QUALITY & INSPECTION (Stations 35–40)
  ├── Wheel Alignment & Calibration
  ├── Water Shower / Leak Testing
  ├── Dynamic Roll Test & Electrical Diagnostics
  └── Final Acceptance & Defect Gate
```

---

## 3. Data & State Separation Architecture

### A. Ground Truth vs. Observations
- **Ground Truth**: Kept internal to the Simulator. Contains true machine degradation states, latent defect causes, and exact future event times. NEVER leaked to twin state or inference logic.
- **Observations**: Telemetry, events, and operator notes emitted by the simulator and ingested by the Digital Twin.

### B. Observed State vs. Inferred State
- **Observed State**: Direct metrics from instruments (e.g., actual measured cycle time = 62.4s, recorded bolt torque = 45.2 Nm).
- **Inferred State**: Computed assessments (e.g., station operational status = `DEGRADED` with confidence `0.78`, predicted downstream queue buildup = `+6 vehicles` in 15 mins).

---

## 4. Observability & Sensor Coverage Tiers

| Tier | Sensor Instrumentation | Direct Capabilities | Confidence Weight Factor |
| :--- | :--- | :--- | :--- |
| **High** | Full PLC telemetry, cycle timer, torque sensors, vibration, vision | Direct cycle time, anomaly detection, exact part timestamps | 1.0 (High Baseline) |
| **Medium** | Entry/exit photo-eyes, status beacon | RFID tracking, stage cycle calculation | 0.75 |
| **Low** | Downstream RFID reader only | Arrival/departure interval inferencing | 0.50 |
| **None** | Zero direct sensors (manual station) | Neighboring station arrival/departure inference, manual operator input | 0.25 (Low Baseline) |

---

## 5. Domain Entities & Event Schema

### Core Domain Entities
- `Plant`: Top-level facility entity.
- `ProductionLine`: Sequence and branching graph of stations.
- `Station`: Nodes in the graph (ID, zone, process type, nominal cycle time, sensor tier).
- `StationState`: Current observed vs inferred state (`NORMAL`, `DEGRADED`, `BLOCKED`, `STARVED`, `DOWN`).
- `Vehicle`: Work-in-Progress (WIP) entity with VIN, model variant, and passage history.
- `TelemetryEvent`: Structured payload from station sensors.
- `QualityEvent`: Inspection defect log (detected station, defect code, severity).
- `Prediction`: Bottleneck or quality risk prediction with horizon, magnitude, and confidence.
- `CauseHypothesis`: Ranked origin hypothesis with supporting evidence scores.
- `Recommendation`: Actionable intervention suggestion with projected impact.

### Core Event Vocabulary
- `VEHICLE_ENTERED_STATION`, `VEHICLE_EXITED_STATION`
- `TELEMETRY_RECORDED`, `OPERATOR_OBSERVATION_LOGGED`
- `STATION_STATE_CHANGED`
- `DEFECT_DETECTED`
- `PREDICTION_GENERATED`, `PREDICTION_EVALUATED`
- `INTERVENTION_EXECUTED`
