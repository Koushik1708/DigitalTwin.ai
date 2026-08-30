"""Discrete-event simulation engine core loop and state dispatcher for DigitalTwin.ai."""

from typing import List, Dict, Set, Optional, Tuple, Any
import uuid

from domain.enums import StationOperationalState, StageType, OperatorObservationType, MetricType
from simulator.world.factory import SimulatorWorldModel
from simulator.engine.clock import SimulationClock
from simulator.engine.event_queue import EventPriorityQueue
from simulator.engine.rng import SimulationRNGManager
from simulator.engine.exceptions import (
    SimulationEngineError,
    UnknownStationEventError,
    UnknownVehicleError,
    DuplicateVINError,
    InvalidQueueTransferError,
    BufferOverflowError,
    InvalidRouteIndexError,
    StationOccupiedError,
    StaleProcessCompletionError,
    FeederMismatchError,
)
from simulator.engine.events import (
    EventPriorityTier,
    SimulationEvent,
    ProcessStartedEvent,
    ProcessCompletedEvent,
    VehicleArrivalEvent,
    VehicleDepartureEvent,
    FeederArrivalEvent,
    StationStateChangedEvent,
    ObservationEmittedEvent,
    ScenarioTriggerEvent,
    DefectGeneratedEvent,
    SensorOutageEvent,
)
from simulator.engine.state import (
    GroundTruthState,
    GroundTruthSnapshot,
    DynamicStationState,
    DynamicBufferState,
    DynamicVehicleState,
    SubAssemblyItem,
)


class SimulatorEngine:
    """Sole authoritative discrete-event simulation engine for DigitalTwin.ai.
    
    ENFORCES ARCHITECTURAL INVARIANT 13:
    All physical world state mutations route strictly through this engine's dispatch handlers.
    """

    def __init__(
        self,
        world_model: SimulatorWorldModel,
        master_seed: int = 42,
        start_time_iso: str = "2026-01-01T08:00:00Z",
    ):
        self._world = world_model
        self._clock = SimulationClock(start_time_iso)
        self._queue = EventPriorityQueue()
        
        station_ids = [s.station_id for s in world_model.get_all_stations()]
        sensor_ids = [s.sensor_id for s in world_model._factory_def.sensors]
        self._rng = SimulationRNGManager(master_seed, station_ids, sensor_ids)
        
        self._state = GroundTruthState()
        self._initialize_state()

        self._ground_truth_store: Optional[Any] = None
        self._observation_stream: Optional[Any] = None
        self._observation_generator: Optional[Any] = None

    def _initialize_state(self) -> None:
        """Initialize dynamic station and buffer states from static world model."""
        for st in self._world.get_all_stations():
            self._state.stations[st.station_id] = DynamicStationState(
                station_id=st.station_id,
                operational_state=StationOperationalState.NORMAL,
            )

        for st in self._world.get_all_stations():
            for down_st in self._world.get_downstream_stations(st.station_id):
                buf_id = f"Q_{st.station_id}_to_{down_st.station_id}"
                self._state.buffers[buf_id] = DynamicBufferState(
                    buffer_id=buf_id,
                    upstream_station_id=st.station_id,
                    downstream_station_id=down_st.station_id,
                    capacity=st.buffer_capacity,
                )

    def attach_ground_truth_store(self, store: Any) -> None:
        """Attach a GroundTruthStore evaluation sink."""
        self._ground_truth_store = store

    def attach_observation_stream(self, stream: Any, generator: Any) -> None:
        """Attach canonical ObservationStream and ObservationGenerator."""
        self._observation_stream = stream
        self._observation_generator = generator
        if generator and hasattr(generator, "_default_rng") and generator._default_rng is None:
            generator._default_rng = self._rng.scenario_rng

    @property
    def clock(self) -> SimulationClock:
        return self._clock

    @property
    def queue(self) -> EventPriorityQueue:
        return self._queue

    @property
    def state(self) -> GroundTruthState:
        return self._state

    def create_snapshot(self) -> GroundTruthSnapshot:
        """Return 100% frozen, read-only GroundTruthSnapshot DTO for observations."""
        return self._state.create_immutable_snapshot()

    @property
    def rng(self) -> SimulationRNGManager:
        return self._rng

    def inject_vehicle(self, vin: str, variant_id: str, entry_station_id: str, intended_target_vin: Optional[str] = None) -> None:
        """Inject a new WIP vehicle into the simulation at declared entry station."""
        if vin in self._state.vehicles:
            raise DuplicateVINError(f"Cannot inject vehicle: VIN '{vin}' already exists in simulation state.")
        
        st_def = self._world.get_station(entry_station_id)
        if not st_def.is_subassembly_feeder:
            route = self._world.get_route(variant_id)
            if route.entry_station_id != entry_station_id:
                raise InvalidRouteIndexError(
                    f"Entry station '{entry_station_id}' does not match route entry '{route.entry_station_id}' for variant '{variant_id}'"
                )

        v_state = DynamicVehicleState(
            vin=vin,
            variant_id=variant_id,
            current_station_id=entry_station_id,
            current_step_index=0,
            entry_time_us=self._clock.current_time_us,
            intended_target_vin=intended_target_vin,
        )
        self._state.vehicles[vin] = v_state

        self._queue.schedule(
            VehicleArrivalEvent(
                scheduled_timestamp_us=self._clock.current_time_us,
                priority_tier=EventPriorityTier.TIER_4_VEHICLE_MOVEMENT,
                station_id=entry_station_id,
                vehicle_vin=vin,
                step_index=0,
            ),
            self._clock.current_time_us,
        )

    def step(self) -> Optional[SimulationEvent]:
        """Execute single next event from priority queue."""
        if self._queue.is_empty():
            return None

        event = self._queue.pop_next()
        self._clock.advance_to(event.scheduled_timestamp_us)
        self._dispatch_event(event)

        self._state.event_log.append({
            "event_type": type(event).__name__,
            "timestamp_us": event.scheduled_timestamp_us,
            "iso_timestamp": self._clock.current_iso,
            "priority_tier": int(event.priority_tier),
            "sequence_number": event.sequence_number,
            "event_data": vars(event),
        })

        # Capture ground truth snapshot for attached store sink
        if self._ground_truth_store:
            self._ground_truth_store.record_snapshot(self.create_snapshot())

        return event

    def run_until(self, target_time_us: int) -> int:
        """Run simulation until clock reaches target_time_us or queue empties."""
        processed_count = 0
        while not self._queue.is_empty():
            next_event = self._queue.peek_next()
            if next_event and next_event.scheduled_timestamp_us > target_time_us:
                break
            self.step()
            processed_count += 1
        
        if self._clock.current_time_us < target_time_us:
            self._clock.advance_to(target_time_us)

        return processed_count

    def _dispatch_event(self, event: SimulationEvent) -> None:
        if isinstance(event, ScenarioTriggerEvent):
            self._handle_scenario_trigger(event)
        elif isinstance(event, DefectGeneratedEvent):
            self._handle_defect_generated(event)
        elif isinstance(event, SensorOutageEvent):
            self._handle_sensor_outage(event)
        elif isinstance(event, ProcessStartedEvent):
            self._handle_process_started(event)
        elif isinstance(event, ProcessCompletedEvent):
            self._handle_process_completed(event)
        elif isinstance(event, VehicleArrivalEvent):
            self._handle_vehicle_arrival(event)
        elif isinstance(event, VehicleDepartureEvent):
            self._handle_vehicle_departure(event)
        elif isinstance(event, FeederArrivalEvent):
            self._handle_feeder_arrival(event)
        elif isinstance(event, StationStateChangedEvent):
            self._handle_station_state_changed(event)
        elif isinstance(event, ObservationEmittedEvent):
            pass

    def _handle_scenario_trigger(self, event: ScenarioTriggerEvent) -> None:
        """Handle scheduled TIER_1_SCENARIO events."""
        action = event.action
        target_id = event.target_id
        payload = event.payload

        if action == "DEGRADE_CYCLE_TIME":
            if target_id in self._state.stations:
                st_state = self._state.stations[target_id]
                st_state.cycle_time_multiplier = float(payload.get("cycle_time_multiplier", 1.35))
                st_state.variance_multiplier = float(payload.get("variance_multiplier", 2.0))
                st_state.degradation_factor = float(payload.get("degradation_factor", 0.35))
                st_state.operational_state = StationOperationalState.DEGRADED

        elif action == "INJECT_DEFECT":
            target_vin = target_id
            origin_st_id = payload.get("origin_station_id", "")

            if target_id in self._state.stations:
                st_state = self._state.stations[target_id]
                if st_state.current_vehicle_vin:
                    target_vin = st_state.current_vehicle_vin
                    origin_st_id = target_id

            if target_vin in self._state.vehicles:
                v_state = self._state.vehicles[target_vin]
                if not origin_st_id:
                    origin_st_id = v_state.current_station_id or "ST_BODY_01"

                defect_bytes = bytes(self._rng.scenario_rng.bytes(16))
                defect_hex = uuid.UUID(bytes=defect_bytes).hex
                defect_record = {
                    "defect_id": f"DEF_{defect_hex[:10]}",
                    "origin_station_id": origin_st_id,
                    "vehicle_vin": target_vin,
                    "defect_code": payload.get("defect_code", "DEF_WELD_POROSITY"),
                    "severity": float(payload.get("severity", 0.85)),
                    "description": payload.get("description", "Declarative latent defect"),
                    "injection_time_us": self._clock.current_time_us,
                    "is_detected": False,
                }
                v_state.latent_defects.append(defect_record)

                defect_evt = DefectGeneratedEvent(
                    scheduled_timestamp_us=self._clock.current_time_us,
                    priority_tier=EventPriorityTier.TIER_2_PROCESS_EXECUTION,
                    origin_station_id=origin_st_id,
                    vehicle_vin=target_vin,
                    defect_code=defect_record["defect_code"],
                    severity=defect_record["severity"],
                    description=defect_record["description"],
                )
                self._state.event_log.append({
                    "event_type": "DefectGeneratedEvent",
                    "timestamp_us": self._clock.current_time_us,
                    "iso_timestamp": self._clock.current_iso,
                    "event_data": vars(defect_evt),
                })

        elif action == "START_SENSOR_OUTAGE":
            if target_id in self._state.stations:
                st_state = self._state.stations[target_id]
                st_state.sensor_outage_active = True
                outage_evt = SensorOutageEvent(
                    scheduled_timestamp_us=self._clock.current_time_us,
                    priority_tier=EventPriorityTier.TIER_2_PROCESS_EXECUTION,
                    station_id=target_id,
                    is_active=True,
                )
                self._state.event_log.append({
                    "event_type": "SensorOutageEvent",
                    "timestamp_us": self._clock.current_time_us,
                    "iso_timestamp": self._clock.current_iso,
                    "event_data": vars(outage_evt),
                })

        elif action == "END_SENSOR_OUTAGE":
            if target_id in self._state.stations:
                st_state = self._state.stations[target_id]
                st_state.sensor_outage_active = False
                outage_evt = SensorOutageEvent(
                    scheduled_timestamp_us=self._clock.current_time_us,
                    priority_tier=EventPriorityTier.TIER_2_PROCESS_EXECUTION,
                    station_id=target_id,
                    is_active=False,
                )
                self._state.event_log.append({
                    "event_type": "SensorOutageEvent",
                    "timestamp_us": self._clock.current_time_us,
                    "iso_timestamp": self._clock.current_iso,
                    "event_data": vars(outage_evt),
                })

        elif action == "OPERATOR_OBSERVATION":
            if self._observation_generator and self._observation_stream:
                obs_type_str = payload.get("observation_type", "CYCLE_DELAY")
                content = payload.get("content", "Operator reported operational delay")
                role = payload.get("operator_role", "FLOOR_SUPERVISOR")
                snapshot = self.create_snapshot()
                env = self._observation_generator.generate_operator_envelope(
                    station_id=target_id,
                    observation_type=OperatorObservationType(obs_type_str),
                    content=content,
                    operator_role=role,
                    event_time_us=self._clock.current_time_us,
                    ground_truth=snapshot,
                    rng=self._rng.scenario_rng,
                )
                if env:
                    self._observation_stream.emit(env)

    def _handle_defect_generated(self, event: DefectGeneratedEvent) -> None:
        pass

    def _handle_sensor_outage(self, event: SensorOutageEvent) -> None:
        pass

    def _handle_process_started(self, event: ProcessStartedEvent) -> None:
        """Handle process start event and schedule ProcessCompletedEvent."""
        st_state = self._state.stations[event.station_id]
        st_def = self._world.get_station(event.station_id)
        v_state = self._state.vehicles[event.vehicle_vin]

        st_state.operational_state = StationOperationalState.DEGRADED
        st_state.current_vehicle_vin = event.vehicle_vin
        st_state.active_process_execution_id = event.process_execution_id
        st_state.process_start_time_us = self._clock.current_time_us
        st_state.process_end_time_us = self._clock.current_time_us + event.actual_duration_us

        completion_event = ProcessCompletedEvent(
            scheduled_timestamp_us=st_state.process_end_time_us,
            priority_tier=EventPriorityTier.TIER_2_PROCESS_EXECUTION,
            station_id=event.station_id,
            vehicle_vin=event.vehicle_vin,
            process_execution_id=event.process_execution_id,
        )
        self._queue.schedule(completion_event, self._clock.current_time_us)

    def _handle_vehicle_arrival(self, event: VehicleArrivalEvent) -> None:
        """Handle vehicle arrival at station."""
        st_def = self._world.get_station(event.station_id)
        st_state = self._state.stations[event.station_id]
        v_state = self._state.vehicles[event.vehicle_vin]

        v_state.current_station_id = event.station_id

        if len(st_def.upstream_station_ids) > 1:
            self._evaluate_fan_in_arrival(st_def, st_state, v_state)
        else:
            if st_state.operational_state == StationOperationalState.NORMAL:
                self._start_station_processing(st_def, st_state, v_state)
            else:
                st_state.waiting_vehicle_queue.append(event.vehicle_vin)
                st_state.operational_state = StationOperationalState.STARVED

    def _evaluate_fan_in_arrival(self, st_def: Any, st_state: DynamicStationState, v_state: DynamicVehicleState) -> None:
        feeder_sub_assembly = self._find_matching_feeder_subassembly(st_def.station_id, v_state.vin)
        
        if feeder_sub_assembly:
            self._consume_feeder_subassembly(feeder_sub_assembly)
            self._start_station_processing(st_def, st_state, v_state)
        else:
            st_state.operational_state = StationOperationalState.STARVED

    def _find_matching_feeder_subassembly(self, convergence_station_id: str, target_vin: str) -> Optional[SubAssemblyItem]:
        for buf in self._state.buffers.values():
            if buf.downstream_station_id == convergence_station_id:
                for item in buf.feeder_queue:
                    if item.intended_vehicle_vin == target_vin and item.status == "IN_BUFFER":
                        return item
        return None

    def _consume_feeder_subassembly(self, item: SubAssemblyItem) -> None:
        item.status = "CONSUMED"
        for buf in self._state.buffers.values():
            if item in buf.feeder_queue:
                buf.feeder_queue.remove(item)
                break

    def _handle_feeder_arrival(self, event: FeederArrivalEvent) -> None:
        buf_id = f"Q_{event.feeder_station_id}_to_{event.convergence_station_id}"
        buf = self._state.buffers.get(buf_id)
        
        sub_item = SubAssemblyItem(
            subassembly_id=event.subassembly_id,
            feeder_type="SUBASSEMBLY",
            source_station_id=event.feeder_station_id,
            target_convergence_station_id=event.convergence_station_id,
            intended_vehicle_vin=event.intended_vehicle_vin,
            creation_time_us=self._clock.current_time_us,
        )
        self._state.subassemblies[event.subassembly_id] = sub_item
        if buf:
            buf.feeder_queue.append(sub_item)

        conv_st_state = self._state.stations[event.convergence_station_id]
        if conv_st_state.operational_state == StationOperationalState.STARVED:
            conv_st_def = self._world.get_station(event.convergence_station_id)
            for v in self._state.vehicles.values():
                if v.current_station_id == event.convergence_station_id:
                    if v.vin == event.intended_vehicle_vin:
                        self._consume_feeder_subassembly(sub_item)
                        self._start_station_processing(conv_st_def, conv_st_state, v)
                        break

    def _start_station_processing(self, st_def: Any, st_state: DynamicStationState, v_state: DynamicVehicleState) -> None:
        """Schedule ProcessStartedEvent."""
        proc_id = f"PROC_{st_def.station_id}_{v_state.vin}_{self._clock.current_time_us}"
        nominal_sec = st_def.nominal_cycle_time_seconds * st_state.cycle_time_multiplier
        sigma = 0.05 * st_state.variance_multiplier
        actual_us = self._rng.sample_lognormal_cycletime_us(st_def.station_id, nominal_sec, sigma=sigma)

        start_event = ProcessStartedEvent(
            scheduled_timestamp_us=self._clock.current_time_us,
            priority_tier=EventPriorityTier.TIER_2_PROCESS_EXECUTION,
            station_id=st_def.station_id,
            vehicle_vin=v_state.vin,
            process_execution_id=proc_id,
            nominal_duration_us=int(round(nominal_sec * 1_000_000)),
            actual_duration_us=actual_us,
        )
        self._queue.schedule(start_event, self._clock.current_time_us)

    def _handle_process_completed(self, event: ProcessCompletedEvent) -> None:
        """Handle process completion with stale completion detection, observation emission, and dynamic quality detection."""
        st_state = self._state.stations[event.station_id]
        
        if st_state.active_process_execution_id != event.process_execution_id:
            self._state.event_log.append({
                "event_type": "ProcessCompletionSuperseded",
                "timestamp_us": self._clock.current_time_us,
                "station_id": event.station_id,
                "event_proc_id": event.process_execution_id,
                "active_proc_id": st_state.active_process_execution_id,
            })
            return

        st_state.operational_state = StationOperationalState.NORMAL

        st_state.active_process_execution_id = None
        
        v_state = self._state.vehicles[event.vehicle_vin]
        v_state.passage_history.append({
            "station_id": event.station_id,
            "entry_time_us": st_state.process_start_time_us,
            "exit_time_us": self._clock.current_time_us,
            "duration_us": self._clock.current_time_us - (st_state.process_start_time_us or 0),
        })

        st_def = self._world.get_station(event.station_id)

        # Dynamic Quality Inspection Check (Zone 4 Inspection Gates ST_INSP_35 to ST_INSP_40 or stage INSPECTION)
        if st_def.stage == StageType.INSPECTION or event.station_id.startswith("ST_INSP_"):
            if v_state.latent_defects:
                snapshot = self.create_snapshot()
                for defect in v_state.latent_defects:
                    if not defect.get("is_detected", False):
                        defect["is_detected"] = True
                        if self._observation_generator and self._observation_stream:
                            q_env = self._observation_generator.generate_quality_envelope(
                                detection_station_id=event.station_id,
                                vehicle_vin=v_state.vin,
                                defect_dict=defect,
                                event_time_us=self._clock.current_time_us,
                                ground_truth=snapshot,
                                rng=self._rng.scenario_rng,
                            )
                            if q_env:
                                self._observation_stream.emit(q_env)

        # Observation Stream Emission (Passage Envelope & Telemetry Envelope)
        if self._observation_generator and self._observation_stream:
            snapshot = self.create_snapshot()
            event_dict = {
                "event_type": "VehicleStationPassage",
                "timestamp_us": self._clock.current_time_us,
                "event_data": {"station_id": event.station_id, "vehicle_vin": event.vehicle_vin},
            }
            psg_env = self._observation_generator.generate_passage_envelope(
                event_dict, ground_truth=snapshot, rng=self._rng.scenario_rng
            )
            if psg_env:
                self._observation_stream.emit(psg_env)

            # Telemetry Event emission for HIGH tier stations
            if st_def.sensor_coverage_tier.value == "HIGH" and not st_state.sensor_outage_active:
                for sensor in self._world._factory_def.sensors:
                    if sensor.station_id == event.station_id:
                        sensor_rng = self._rng.get_sensor_noise_rng(sensor.sensor_id)
                        tele_env = self._observation_generator.generate_telemetry_envelope(
                            station_id=event.station_id,
                            sensor_id=sensor.sensor_id,
                            metric_type=MetricType(sensor.metric_type),
                            metric_value=60.0,
                            unit=sensor.unit,
                            event_time_us=self._clock.current_time_us,
                            ground_truth=snapshot,
                            rng=sensor_rng,
                        )
                        if tele_env:
                            self._observation_stream.emit(tele_env)

        # Inter-station buffer handling for downstream progression
        if st_def.is_subassembly_feeder:
            down_ids = st_def.downstream_station_ids
            if down_ids and self._world.get_station(down_ids[0]).is_subassembly_feeder:
                next_st_id = down_ids[0]
                self._queue.schedule(
                    VehicleArrivalEvent(
                        scheduled_timestamp_us=self._clock.current_time_us,
                        priority_tier=EventPriorityTier.TIER_4_VEHICLE_MOVEMENT,
                        station_id=next_st_id,
                        vehicle_vin=v_state.vin,
                        step_index=v_state.current_step_index + 1,
                    ),
                    self._clock.current_time_us,
                )
            else:
                target_marriage_id = down_ids[0] if down_ids else ("ST_BODY_07" if "BODY" in event.station_id else "ST_FINAL_28")
                target_vin = v_state.intended_target_vin or v_state.vin
                feeder_event = FeederArrivalEvent(
                    scheduled_timestamp_us=self._clock.current_time_us,
                    priority_tier=EventPriorityTier.TIER_4_VEHICLE_MOVEMENT,
                    convergence_station_id=target_marriage_id,
                    feeder_station_id=event.station_id,
                    subassembly_id=f"SUB_{event.station_id}_{v_state.vin}_{self._clock.current_time_us}",
                    intended_vehicle_vin=target_vin,
                )
                self._queue.schedule(feeder_event, self._clock.current_time_us)
            
            st_state.current_vehicle_vin = None

            if len(st_state.waiting_vehicle_queue) > 0:
                next_vin = st_state.waiting_vehicle_queue.pop(0)
                self._start_station_processing(st_def, st_state, self._state.vehicles[next_vin])
            return

        # Main line vehicle progression through inter-station buffer
        route = self._world.get_route(v_state.variant_id)
        current_step = v_state.current_step_index
        
        if current_step < len(route.station_sequence) - 1:
            next_station_id = route.station_sequence[current_step + 1]
            buf_id = f"Q_{event.station_id}_to_{next_station_id}"
            buf = self._state.buffers.get(buf_id)

            next_st_state = self._state.stations[next_station_id]
            if next_st_state.operational_state in (StationOperationalState.NORMAL, StationOperationalState.DEGRADED) and (not buf or buf.is_empty()):
                v_state.current_step_index += 1
                st_state.current_vehicle_vin = None
                self._queue.schedule(
                    VehicleArrivalEvent(
                        scheduled_timestamp_us=self._clock.current_time_us,
                        priority_tier=EventPriorityTier.TIER_4_VEHICLE_MOVEMENT,
                        station_id=next_station_id,
                        vehicle_vin=v_state.vin,
                        step_index=v_state.current_step_index,
                    ),
                    self._clock.current_time_us,
                )
            else:
                if buf:
                    if buf.is_full():
                        raise BufferOverflowError(f"Buffer '{buf_id}' capacity {buf.capacity} exceeded!")
                    buf.vehicle_queue.append(v_state.vin)
                st_state.current_vehicle_vin = None
        else:
            v_state.is_completed = True
            v_state.completion_time_us = self._clock.current_time_us
            st_state.current_vehicle_vin = None

        if len(st_state.waiting_vehicle_queue) > 0:
            next_vin = st_state.waiting_vehicle_queue.pop(0)
            self._start_station_processing(st_def, st_state, self._state.vehicles[next_vin])

    def _handle_station_state_changed(self, event: StationStateChangedEvent) -> None:
        st_state = self._state.stations[event.station_id]
        new_op_state = StationOperationalState(event.new_state)
        
        if new_op_state == StationOperationalState.DOWN:
            st_state.active_process_execution_id = None
        
        st_state.operational_state = new_op_state
