# DigitalTwin.ai — Synthetic Factory Simulator Architecture & Deterministic Time Model

**Phase**: Phase 2 — Synthetic Factory Simulator & Ground Truth Engine  
**Sub-Phase**: 02A — Simulator Architecture and Deterministic Time Model  
**Status**: APPROVED ARCHITECTURE SPECIFICATION (Implementation-Ready)

---

## 1. Executive Summary

**DigitalTwin.ai** requires a synthetic factory simulator to model a realistic, mixed-model vehicle assembly line comprising approximately 40 stations across 4 production zones (Body Construction, Paint Shop, Final Assembly, Quality Inspection).

The simulator's sole mandate is to construct a **controlled, reproducible synthetic production world** that generates:
1. **Ground Truth State**: The complete, un-redacted internal reality of physical equipment, cycle times, work-in-progress (WIP) locations, line disruptions, and true defect introduction origins. This is strictly isolated for downstream benchmark evaluation (Phase 7).
2. **Observation Stream**: Instrument-filtered telemetry, vehicle station passage events, quality inspection findings, and operator observation logs emitted through an `ObservationPolicy` conditioned by sensor coverage tiers (`HIGH`, `MEDIUM`, `LOW`, `NONE`).

The simulator is **NOT** the Digital Twin itself; it models *what actually happens* in the physical world, whereas the future Digital Twin reconstructs state from *incomplete observations*.

---

## 2. Recommended Simulation Paradigm

### Evaluation & Selection
Three simulation paradigms were evaluated against the requirements of vehicle assembly flow:
- **Fixed-Timestep Simulation ($dt = 1\text{s}$)**: Rejected. Fixed-timestep engines waste compute iterating over idle stations, introduce time quantization errors in cycle-time tracking, and complicate deterministic tie-breaking.
- **SimPy Generator-Based Engine**: Rejected. SimPy uses Python generator yields (`yield env.timeout()`). Generator state cannot be cleanly snapshot, serialized, or inspected without invasively coupling component logic to generator contexts.
- **Custom Discrete-Event Simulation (DES) Engine**: **SELECTED**. A custom, pure Python DES engine utilizing standard library min-heaps (`heapq`) provides explicit microsecond priority scheduling, 100% inspectable state, deterministic tie-breaking, zero generator serialization friction, and strict ground truth isolation.

---

## 3. Simulation Clock & Time Model

### Logical Clock Definition
- **Representation**: Unsigned 64-bit integer (`uint64`) tracking cumulative **logical microsecond ticks** since simulation epoch (`t_sim = 0`).
- **Factory Datetime Mapping**:
  $$\text{event\_datetime} = \text{start\_time\_iso} + \text{timedelta}(\text{microseconds} = t_{\text{sim}})$$
- **Precision Semantics**: Internal microsecond precision is an architectural implementation detail used for discrete event scheduling and deterministic tie-breaking. It does **NOT** imply physical sensor measurement accuracy at microsecond resolution.

### Execution Control
- **Monotonic Advancement**: Clock advances directly to the timestamp of the next scheduled event in the event priority queue.
- **Pause & Replay**: Simulation execution can be paused at any event boundary by snapshotting the engine state, queue, and RNG generators. Replay from `t_sim = 0` produces deterministic state trajectories.
- **Execution Speed**: Decoupled from wall-clock time; runs as fast as single-threaded CPU processing permits (>1000 events/sec target).

---

## 4. Event Queue & Authoritative State Transitions

### Single Authoritative State Transition Invariant
> **ARCHITECTURAL INVARIANT 13**: The simulator's world state has exactly one authoritative owner and all state mutations occur through the simulation engine's event-dispatch mechanism. Components may request or schedule state transitions but may not directly mutate shared world state.

```
┌─────────────────┐     Schedules Event      ┌──────────────────┐
│  State Machine  ├─────────────────────────►│   Event Queue    │
│  or Scenario    │                          └─────────┬────────┘
└─────────────────┘                                    │
                                                       │ Pop Next Event
                                                       ▼
┌─────────────────┐   Mutates Ground Truth   ┌──────────────────┐
│  Ground Truth   │◄─────────────────────────┤Simulation Engine │
│   World State   │                          └─────────┬────────┘
└─────────────────┘                                    │
                                                       │ Emits Event
                                                       ▼
                                             ┌──────────────────┐
                                             │Observation Policy│
                                             └──────────────────┘
```

### Event Priority Queue & Tie-Breaking
Simultaneous events (matching `scheduled_timestamp_us`) are deterministically ordered using a 3-tuple min-heap sorting key:
$$\text{Priority Key} = \left(\text{scheduled\_timestamp\_us}, \text{priority\_tier}, \text{sequence\_number}\right)$$

Priority tiers are strictly enumerated:
1. `TIER_1_SCENARIO` (Scenario injection triggers & external state overrides)
2. `TIER_2_STATION_STATE` (Station failure, recovery, degradation state transitions)
3. `TIER_3_VEHICLE_MOVEMENT` (Queue departures, station entries, line indexing)
4. `TIER_4_PROCESS_EXECUTION` (Process completion, cycle time end triggers)
5. `TIER_5_OBSERVATION_EMISSIONS` (Telemetry generation, photoelectric sensor triggers)

`sequence_number` is a monotonically increasing `uint64` incremented whenever an event is scheduled into the queue, guaranteeing unique, stable ordering.

---

## 5. Deterministic Randomness Strategy

### Master Seed & Multi-Stream RNG Isolation
To ensure component-isolated randomness, the engine utilizes NumPy's `PCG64` bit generator initialized via `numpy.random.SeedSequence`.

```
                        Master Seed (uint32)
                                │
                       SeedSequence.spawn()
                                │
       ┌───────────┬────────────┼────────────┬───────────┐
       ▼           ▼            ▼            ▼           ▼
  Vehicle RNG  Station 01   Station 02   Noise RNG   Scenario RNG
   Arrivals    Cycle Time   Cycle Time   Per Tier    Fault Engine
```

### Isolation Invariant
Each station, vehicle generator, sensor noise module, and scenario engine owns an independent `numpy.random.Generator` instance derived from the master `SeedSequence`.

*Rule*: Adding or modifying random draws within one component (e.g., changing cycle time variance on Station 12) does **NOT** alter the random number sequence drawn by any other station or component. Uncontrolled global randomness (`random.*`, `np.random.*`) is strictly prohibited.

---

## 6. Factory World Model & Topology

### Topology Structure
The factory topology represents ~40 stations structured as a Directed Acyclic Graph (DAG) with fan-in sub-assembly branches across 4 major production zones:

```
  ZONE 1: BODY CONSTRUCTION (Stations 01–10)
  ├── Sub-assembly 1A: Underbody Sub-Line (St 01-03) ──┐
  ├── Sub-assembly 1B: Side Framing Sub-Line (St 04-06) ──┼──► Main Framing Marriage (St 07-10)
  
  ZONE 2: PAINT SHOP (Stations 11–20)
  └── E-Coat ──► Ovens ──► Sealer ──► Topcoat (St 11-20 linear with intermediate buffers)

  ZONE 3: FINAL ASSEMBLY (Stations 21–34)
  ├── Sub-assembly 3A: Engine/Drivetrain Decking ──────┐
  └── Trim & Wiring (St 21-27) ────────────────────────┴──► Chassis Marriage & Final Trim (St 28-34)

  ZONE 4: QUALITY & INSPECTION (Stations 35–40)
  └── Wheel Align ──► Shower Test ──► Electrical Diagnostics ──► Final Inspection Gate
```

### Encapsulated Graph Adapter (NetworkX Boundary)
NetworkX may be used internally by the simulator's graph adapter for topology validation, topological sorting, and upstream/downstream graph traversal.

*Boundary Rule*: NetworkX types (`nx.DiGraph`, `nx.Node`) must **NEVER** enter Phase 1 domain models, events, or public interfaces.
$$\text{Phase 1 Domain Entities} \longleftrightarrow \text{Simulator Topology Adapter} \longleftrightarrow \text{NetworkX Graph}$$

---

## 7. Station Process Model

### State Machine
Stations execute a formal finite state machine:
- `IDLE`: Station is healthy, unblocked, unstarved, waiting for WIP vehicle.
- `PROCESSING`: Vehicle is in station; process is actively executing.
- `BLOCKED`: Process completed, but downstream queue/buffer is at full capacity $K_{\text{buffer}}$. Vehicle cannot exit.
- `STARVED`: Station is ready to process, but upstream buffer is empty. No vehicle available.
- `DEGRADED`: Station is operating, but cycle time mean/variance is elevated due to mechanical wear or tooling degradation.
- `DOWN`: Station experienced an un-planned breakdown. Vehicle processing halted.
- `RECOVERING`: Repairs complete; executing flush/re-calibration cycle before returning to `IDLE`/`PROCESSING`.

### Cycle Time Distribution
Actual cycle time $T_{\text{actual}}$ for a vehicle $V_k$ at station $S_i$ is generated via:
$$T_{\text{actual}} = T_{\text{nominal}}(S_i, \text{variant}_k) \cdot (1 + \delta_{\text{degradation}}) + \epsilon_{\text{stochastic}}$$
where $\epsilon_{\text{stochastic}} \sim \text{LogNormal}(\mu, \sigma)$ drawn from station $S_i$'s dedicated RNG stream.

---

## 8. Vehicle Model & WIP Tracking

### Vehicle Attributes
Vehicles represent Work-in-Progress (WIP) units identified by:
- `vin`: Unique Vehicle Identification Number (string UUID / structured VIN format).
- `model_variant`: Variant code (e.g. `SEDAN_STD`, `SUV_HYBRID`, `EV_CROSSOVER`).
- `variant_multipliers`: Dictionary of cycle-time scaling factors per process type.
- `passage_history`: Ordered list of `VehicleStationPassage` records accumulated as the vehicle traverses the plant graph.

### Routing & Privacy
Vehicles follow deterministic routes through the line graph based on variant type. Vehicles carry no PII or customer data.

---

## 9. Queue Model (WIP & Buffers)

### Finite Buffer Mechanics
Decoupling queues between stations have explicit maximum vehicle capacity $K_{\text{buffer}}$.
- **Arrival**: When a vehicle finishes processing at $S_i$, it attempts to enter buffer $Q_{i \to i+1}$.
- **Blocking Condition**: If $\text{len}(Q_{i \to i+1}) == K_{\text{buffer}}$, vehicle remains in $S_i$, setting station state to `BLOCKED`.
- **Starvation Condition**: When $S_{i+1}$ completes a vehicle and $Q_{i \to i+1}$ is empty, $S_{i+1}$ enters `STARVED`.

Queues log all arrival timestamps, departure timestamps, and instantaneous WIP depth into Ground Truth.

---

## 10. Ground Truth Architecture & Isolation Boundary

### Ground Truth Store
The simulator maintains an un-redacted `GroundTruthStore` containing:
- Exact machine health metrics and latent degradation parameters.
- True root-cause failure reasons (e.g. `STATION_08_WELD_GUN_PRESSURE_DROP`).
- Exact physical event execution timestamps $t_{\text{sim}}$.
- True defect introduction origin station IDs (e.g. defect introduced at St 08, detected at St 38).

### Boundary Enforcement
- Ground truth objects are written directly to isolated evaluation log files (`ground_truth.jsonl`).
- Ground truth objects are **NEVER** passed into the `ObservationPolicy`, telemetry serialization pipeline, or Digital Twin interface.
- Passing a `GroundTruthStore` or un-filtered internal state object to an observation handler triggers a `DomainInvariantError` via `domain.assert_ground_truth_isolation()`.

---

## 11. Observation Generation Architecture

### Ingestion Delay & Filtering Pipeline
Ground truth physical events pass through the `ObservationPolicy` to construct Phase 1 compliant observation streams:

```
  Ground Truth Event
          │
          ▼
  Observation Policy (Apply Sensor Coverage Rules)
          │
          ▼
  Sampling & Downsampling
          │
          ▼
  Measurement Noise Injection
          │
          ▼
  Missingness & Outage Masking
          │
          ▼
  Ingestion Delay Calculation (Baseline + Jitter)
          │
          ▼
  Observed Telemetry / Event (Emitted to Digital Twin Bus)
```

### Ingestion Timestamp Formula
$$\text{ingestion\_timestamp} = \text{event\_timestamp} + \text{delay}_{\text{tier}} + \text{jitter}$$
where $\text{delay}_{\text{tier}}$ is determined by station instrumentation tier (`HIGH`: 10ms, `MEDIUM`: 100ms, `LOW`: 500ms, `NONE`: N/A), and $\text{jitter} \sim \text{Uniform}(0, \text{delay}_{\text{tier}} \times 0.2)$.

---

## 12. Sensor Coverage Tiers

| Coverage Tier | Station Instrumentation | Emitted Observations | Primary Ingested Events |
| :--- | :--- | :--- | :--- |
| **HIGH** | PLC telemetry, photoelectric eyes, torque/vibration/vision sensors | Full telemetry streams, entrance/exit timestamps, torque/vibration metrics | `TELEMETRY_RECORDED`, `VEHICLE_ENTERED_STATION`, `VEHICLE_EXITED_STATION` |
| **MEDIUM** | Photoelectric eyes, status beacons | Entrance/exit timestamps, stage cycle time | `VEHICLE_ENTERED_STATION`, `VEHICLE_EXITED_STATION` |
| **LOW** | Downstream RFID scanners only | Downstream arrival timestamps only | `VEHICLE_EXITED_STATION` |
| **NONE** | Zero sensors (manual process) | No automated events; optional manual operator observations | `OPERATOR_OBSERVATION_LOGGED` (infrequent) |

Stations with `NONE` or `LOW` coverage force the future Digital Twin state engine to perform temporal graph inferencing rather than relying on direct telemetry.

---

## 13. Scenario Injection Architecture

### Declarative Fault Specification
Scenarios are defined declaratively in YAML/JSON specifications (`ScenarioConfig`):
```yaml
scenario_id: "SCENARIO_02_DEGRADATION_PROPAGATION"
master_seed: 42001
events:
  - trigger_time_us: 3600000000 # 1 hour in simulation time
    target_station_id: "ST_BODY_08"
    action: "SCHEDULE_FAULT"
    payload:
      fault_type: "DEGRADE_CYCLE_TIME"
      cycle_time_multiplier: 1.35
      variance_multiplier: 2.0
      latent_defect_probability: 0.12
```

### Controlled Event Scheduling
Scenarios do **NOT** directly mutate station objects. The `ScenarioInjector` parses scenario configs and schedules `TIER_1_SCENARIO` events into the Simulation Engine priority queue. When executed, the engine processes the scenario command through the authoritative state transition mechanism.

---

## 14. Replay Architecture & Reproducibility Boundaries

### Reproducibility Boundary Definition
Simulation replay equivalence (producing identical event sequences and state trajectories) is guaranteed **if and only if** the following tuple is identical:
$$\text{Replay Context} = \left(\text{Simulator Version}, \text{Runtime Environment}, \text{Topology Config}, \text{Scenario Config}, \text{Master Seed}\right)$$

- **Runtime Environment**: Python minor version (e.g. Python 3.11.x) and NumPy version (e.g. NumPy 1.26.x).
- **Deterministic Event Reproducibility**: Defined as *deterministic event-stream reproducibility within the supported runtime environment, with stable event ordering and equivalent event/state content*.

---

## 15. Versioning Strategy

All simulation components and outputs carry explicit semantic versions:
- `simulator_version`: `2.0.0-alpha` (Simulator engine architecture version).
- `schema_version`: `1.0.0` (Phase 1 JSON Schema contract version).
- `topology_version`: `1.0.0` (Plant topology graph definition).
- `scenario_version`: `1.0.0` (Scenario specification format).

---

## 16. Phase 1 Domain Contract Integration

The simulator outputs will validate against existing Phase 1 contracts (`schemas/json/v1/` and `domain/`):

1. **`EventEnvelope`**: Common wrapper for all emitted events, containing `event_id`, `correlation_id`, `event_type`, `event_timestamp`, `ingestion_timestamp`, `source = "SYNTHETIC_SIMULATOR"`, `entity_id`, and `payload`.
2. **`TelemetryEvent`**: Sensor readings emitted by `HIGH` tier stations. `provenance = ProvenanceType.DIRECT_SENSOR`.
3. **`VehicleStationPassage`**: Vehicle entry/exit metrics. Emitted upon vehicle exit from `HIGH` or `MEDIUM` stations.
4. **`QualityEvent`**: Defect detection findings logged at Zone 4 inspection stations. `detection_station_id` captures where the defect was physically found (preserving Invariant 6: Detection Station $\neq$ Origin Station).
5. **`OperatorObservation`**: Manual floor notes. `provenance = ProvenanceType.OPERATOR`.

---

## 17. Testing Strategy

The future Phase 2 test suite will enforce:
- **Test A: Microsecond Clock Determinism**: Verify monotonic advancing and exact datetime conversion.
- **Test B: Priority Queue Ordering**: Verify 3-tuple sorting tie-breaking across simultaneous events.
- **Test C: Multi-Stream RNG Isolation**: Verify modifying one station's seed draw leaves all other station draw streams 100% identical.
- **Test D: Authoritative State Transition Invariant**: Verify all state mutations route strictly through the engine event queue.
- **Test E: Ground Truth Boundary Isolation**: Verify `assert_ground_truth_isolation()` raises errors if ground truth leaks to observations.
- **Test F: Ingestion Delay & Sensor Coverage**: Verify correct delay offset and missingness filtering per tier.
- **Test G: Scenario Event Execution**: Verify scenarios trigger faults strictly via scheduled events.
- **Test H: Contract Compliance**: Validate all emitted payloads against Phase 1 JSON Schemas via `jsonschema.validate()`.
- **Test I: Replay Equivalence**: Verify identical runs produce identical event logs.

---

## 18. Performance Considerations

- **Scale Budget**: ~40 stations, ~100 vehicles in flight, 8-hour simulated shift ($\approx 2.88 \times 10^7$ ms), generating $\sim 50,000$ events.
- **Target Throughput**: $> 1,000$ simulation events processed per wall-clock second.
- **Memory Footprint**: Memory usage strictly bounded ($< 250\text{MB}$) by processing events in stream order and persisting ground truth / observation events asynchronously to disk.

---

## 19. Failure Handling & Defensive Validation

- **Invalid Configuration**: Invalid station topologies (cycles in main flow, missing upstream references) fail fast at startup with `SimulationConfigError`.
- **Impossible Vehicle Route**: Unroutable vehicle targets trigger explicit routing exceptions before event scheduling.
- **Queue Overflow Handling**: If a station attempts to push to a full queue when state machine is not marked `BLOCKED`, engine raises `StationStateError`.
- **No Silent Failure**: All simulation exceptions report exact microsecond timestamp $t_{\text{sim}}$, active station ID, and event context.

---

## 20. Technology Stack Recommendation

- **Language**: Python 3.11+
- **Data Structures**: Standard library `@dataclass(frozen=True)` for immutability, `heapq` for priority min-heap.
- **Randomness**: `numpy.random.Generator` with `PCG64` bit generator.
- **Graph Adapter**: `networkx` wrapped behind `SimulatorTopologyAdapter`.
- **Validation**: `pydantic` v2 and `jsonschema` for contract compliance.

---

## 21. Alternatives Rejected & Rationale

1. **SimPy**: Rejected due to generator state complexity, lack of simple snapshot/serialization, and invasive yield patterns.
2. **Fixed-Timestep ($dt=1\text{s}$)**: Rejected due to high CPU waste during idle periods and quantization errors in cycle-time precision.
3. **ROS 2 / Distributed Simulation**: Rejected for Phase 2 prototype. Adds massive IPC overhead, process synchronization complexity, and non-deterministic network race conditions without adding modeling value for a single plant twin.

---

## 22. Required Decision Analysis (Answers to 20 Questions)

1. **Why discrete-event vs fixed timestep?** Discrete-event simulation only processes actual state transitions, preventing CPU waste on idle stations and avoiding cycle-time time-quantization errors.
2. **Why custom event engine vs SimPy?** Custom engine provides 100% state transparency, explicit microsecond priority key tie-breaking, clean serialization/snapshotting, and zero generator magic.
3. **What is the simulation clock?** Unsigned 64-bit integer (`uint64`) tracking logical microseconds since simulation epoch (`t_sim = 0`).
4. **How are simultaneous events ordered?** By 3-tuple sorting key: `(scheduled_timestamp_us, priority_tier, sequence_number)`.
5. **How is randomness isolated?** Independent `numpy.random.Generator` streams per component derived from a master `SeedSequence`.
6. **How is replay guaranteed?** By matching the Replay Context tuple `(Simulator Version, Runtime Environment, Topology Config, Scenario Config, Master Seed)`.
7. **How are station processes represented?** By explicit finite state machines (`IDLE`, `PROCESSING`, `BLOCKED`, `STARVED`, `DEGRADED`, `DOWN`, `RECOVERING`) with LogNormal cycle-time distributions.
8. **How are queues represented?** Finite capacity buffers ($K_{\text{buffer}}$) between stations tracking vehicle queues, arrival times, departure times, and explicit blocking/starvation states.
9. **How are vehicles represented?** Lightweight WIP entities carrying `vin`, `model_variant`, variant multipliers, and accumulated `passage_history`.
10. **How is topology represented?** Directed graph of ~40 stations with sub-assembly fan-in branches, managed by an encapsulated graph adapter over NetworkX.
11. **How is ground truth isolated?** Kept in a dedicated `GroundTruthStore` logged only to evaluation files; blocked from entering the observation pipeline by invariant assertion functions.
12. **How are observations generated?** Ground truth events pass through an `ObservationPolicy` applying sampling, measurement noise, missingness masking, and per-tier ingestion delay.
13. **How are sensor gaps represented?** Via sensor coverage tiers (`HIGH`, `MEDIUM`, `LOW`, `NONE`), where low/none tiers omit telemetry and force downstream graph inferencing.
14. **How are scenarios injected?** Declarative YAML/JSON scenario specs parse into `TIER_1_SCENARIO` events scheduled into the simulation event queue.
15. **How are interventions eventually applied?** Via scheduled intervention events processed through the authoritative state transition mechanism, modifying station health parameters at runtime.
16. **How will simulation events conform to Phase 1 schemas?** `ObservationGenerator` serializes events directly into Pydantic v2 domain models (`EventEnvelope`, `TelemetryEvent`, `QualityEvent`, `VehicleStationPassage`) validating against Phase 1 JSON Schemas.
17. **What happens when the simulator encounters invalid configuration?** Fast-fail initialization with explicit diagnostic exceptions (`SimulationConfigError`).
18. **What is the minimal viable architecture for the competition?** A single-threaded Python DES engine simulating ~40 stations across 4 zones with multi-stream RNG, isolated ground truth, and 4-tier observation output.
19. **What should deliberately NOT be built yet?** 3D visualizers, distributed IPC, ML models, API/UI, real-time database integrations, or prediction logic.
20. **What architectural risks remain?** Potential CPU bottleneck if event volume exceeds $10^6$ events per run (mitigated by stream-logging and efficient heap operations).

---

## 23. Simulator Architectural Invariants Summary

The simulator design strictly satisfies all 13 core invariants:

1. **Ground Truth Isolation**: Ground truth state never enters prediction or twin state inputs.
2. **Controlled Observation Policy**: All observations pass through explicit coverage, noise, and delay filters.
3. **Deterministic Simulation Time**: Microsecond logical clock advances deterministically.
4. **Reproducible Randomness**: Master `SeedSequence` + independent `PCG64` generators per component.
5. **Deterministic Event Ordering**: Priority tuple `(timestamp_us, priority_tier, sequence_number)` breaks ties.
6. **Defect Origin Separation**: Quality events capture `detection_station_id`, not origin station.
7. **Incomplete Sensor Coverage**: Tiered instrumentation (`HIGH` to `NONE`) models realistic sensor gaps.
8. **Explicit Event Provenance**: Payload metadata maintains unambiguous provenance source tags.
9. **Meaningful Timestamps**: Explicit separation between event occurrence time and ingestion receipt time.
10. **Reproducible Configuration**: Simulation runs fully specified by hashable config models.
11. **Reproducible Scenarios**: Fault injection rules execute deterministically via scheduled events.
12. **Domain Contract Integrity**: Phase 1 JSON Schemas remain the un-altered interface boundary.
13. **Authoritative State Mutation Owner**: The simulator's world state has exactly one authoritative owner and all state mutations occur through the simulation engine's event-dispatch mechanism. Components may request or schedule state transitions but may not directly mutate shared world state.

---

## 24. Proposed File & Module Structure for Phase 2 Implementation

```
simulator/
├── __init__.py
├── engine/
│   ├── __init__.py
│   ├── clock.py            # Integer microsecond clock & ISO converter
│   ├── event_queue.py      # Min-heap priority queue with 3-tuple tie-breaking
│   ├── rng.py              # SeedSequence & per-component RNG stream manager
│   └── core.py             # SimulatorEngine & authoritative state dispatcher
├── model/
│   ├── __init__.py
│   ├── topology.py         # Graph topology builder & NetworkX adapter
│   ├── station.py          # Station FSM & cycle-time distribution model
│   ├── vehicle.py          # Vehicle WIP entity & model variant specs
│   ├── queue.py            # Finite buffer queue (blocking & starvation logic)
│   └── ground_truth.py     # Isolated GroundTruthStore & ground_truth.jsonl logger
├── observation/
│   ├── __init__.py
│   ├── policy.py           # Sensor coverage rules & ingestion delay calculator
│   └── generator.py        # Converts internal events to Phase 1 Pydantic/JSON payloads
├── scenario/
│   ├── __init__.py
│   ├── spec.py             # Scenario specification models
│   └── injector.py         # Scenario event dispatcher
└── config/
    ├── __init__.py
    └── schema.py           # Simulation Master Configuration Schema
```
