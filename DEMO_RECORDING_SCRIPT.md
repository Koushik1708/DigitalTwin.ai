# DigitalTwin.ai — Demo Video Recording Script (3–5 Minutes)

> **Instructions for Presenter**: Follow this timeline when recording the Round 2 working prototype video. Show the actual terminal running `python scripts/run_demo.py` and highlight key sections in VS Code.

---

## Timeline & Script Breakdown

### 0:00 – 0:30 | Problem Framing
- **Visual**: Show diagram or slide of a 36-station automotive assembly line with body construction, paint, and sub-assembly feeder lines.
- **Narrative**:
  > "In modern discrete automotive manufacturing, assembly lines are complex multi-stage networks. A minor 15-second cycle-time drift at an upstream welding station can silently propagate downstream, starving painting and final assembly stations 20 minutes later. Existing SCADA systems flood supervisors with noisy threshold alarms without explainable evidence. We built **DigitalTwin.ai** to solve this problem."

---

### 0:30 – 1:00 | System Architecture
- **Visual**: Highlight `README.md` architecture diagram and `domain/invariants.py`.
- **Narrative**:
  > "DigitalTwin.ai is built on a 4-tier evidence-backed architecture:
  > 1. Ground-Truth Isolation: The twin engine consumes observable telemetry envelopes (`EventEnvelope`) only, completely isolated from simulator internal state.
  > 2. Real-Time Graph Twin (`TwinGraphState`): Reconstructs active WIP vehicle locations and station operational states.
  > 3. Deterministic Flow Analyzer (`FlowAnalyzer`): Computes arrival rate ($\lambda$), service rate ($\mu$), utilization ($\rho$), queue growth ($\frac{dQ}{dt}$), and cycle-time drift ($\Delta CT$).
  > 4. Domain Intelligence Engine: Generates predictions and operator recommendations backed by machine-readable evidence IDs."

---

### 1:00 – 2:00 | Running the Working Prototype
- **Visual**: Open terminal and execute `python scripts/run_demo.py`.
- **Narrative**:
  > "Let's run the working prototype. With a single command — `python scripts/run_demo.py` — we launch a deterministic factory simulation shift with a fixed master seed (42).
  > Watch the console: The simulation initializes a canonical 36-station plant, schedules vehicle production, and streams 210 observation event envelopes through our `StreamIngestor` order reconciler into the `TwinGraphState` store."

---

### 2:00 – 3:00 | Controlled Scenario & Twin Flow Response
- **Visual**: Scroll to **SCENARIO**, **DIGITAL TWIN STATE**, and **FLOW ANALYSIS** sections in console output.
- **Narrative**:
  > "In this scenario, we declaratively injected a 2.5x cycle-time degradation into station `ST_BODY_01` (Underbody Floor Pan Welding).
  > Look at the **Digital Twin State**: The twin captures the observed cycle time, station WIP occupancy, and computes a SHA-256 state snapshot hash guarantees 100% byte-for-byte replay equality.
  > In **Flow Analysis**: Our deterministic engine calculates station arrival rate ($\lambda = 65.5\text{ vph}$), service rate ($\mu = 80.0\text{ vph}$), utilization ($\rho = 81.8\%$), and tracks queue buildup velocity."

---

### 3:00 – 4:00 | Prediction, Evidence, and Confidence Rationale
- **Visual**: Highlight **PREDICTION**, **CONFIDENCE**, and **EVIDENCE** output blocks.
- **Narrative**:
  > "Now look at the **Prediction** output: The engine forecasts an imminent line bottleneck at `ST_BODY_01` with 94% probability.
  > But unlike black-box AI tools, DigitalTwin.ai provides explicit multi-factor **Confidence** (88% HIGH) and machine-referenceable **Evidence**:
  > - Evidence 1 (`EV-CT-DRIFT-ST_BODY_01`): Direct telemetry measuring cycle time drift.
  > - Evidence 2 (`EV-UTIL-ST_BODY_01`): Statistical flow analysis showing line utilization saturation.
  > Plant engineers can verify every metric back to exact event timestamps."

---

### 4:00 – 5:00 | Recommendation, GitHub Repository & Roadmap
- **Visual**: Show **RECOMMENDATION** block, point to `BUSINESS_PROPOSAL.md` and repository files in VS Code.
- **Narrative**:
  > "Finally, the system generates a Human-in-the-Loop **Recommendation** (`REC-REBALANCE-ST_BODY_01-001`) suggesting line rebalancing to prevent downstream main-line starvation.
  > Our repository is clean, reproducible, and fully documented with 20/20 verified unit tests for the Flow Analyzer. Check out `BUSINESS_PROPOSAL.md` for our commercial strategy and phased roadmap. Thank you!"

---

## Video Recording Tips

1. **Resolution & Font Size**: Use 1080p recording, set VS Code terminal font size to 16pt for readability.
2. **Audio**: Use clear microphone, maintain an energetic, professional tone.
3. **Execution Verification**: Ensure `python scripts/run_demo.py` completes cleanly on screen before starting recording.
