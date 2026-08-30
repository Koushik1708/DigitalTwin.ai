"""Tests for Invariant 3: Quality Event Detection Station vs Probable Origin Station distinction."""

from datetime import datetime, timezone
import pytest
from domain import (
    QualityEvent,
    CauseHypothesis,
    Confidence,
    ConfidenceLevel,
    DefectSeverity,
    assert_quality_detection_vs_origin,
    DomainInvariantError,
)


def test_quality_event_detection_and_origin_tracing():
    now = datetime.now(timezone.utc)
    
    # Defect detected downstream at Inspection station ST-38
    qe = QualityEvent(
        quality_event_id="QE-8801",
        vin="VIN-2026-X901",
        detection_station_id="ST-38",
        detection_timestamp=now,
        defect_type="TORQUE_UNDER_SPEC",
        severity=DefectSeverity.MAJOR,
        inspection_passed=False,
        evidence_ids=["EVD-401"],
    )
    
    conf = Confidence(
        score=0.85,
        level=ConfidenceLevel.HIGH,
        data_completeness=0.9,
        evidence_strength=0.88,
        sensor_coverage_weight=1.0,
        uncertainty_reasons=[],
    )
    
    # Hypothesis 1: Origin traced to upstream station ST-09
    hyp_upstream = CauseHypothesis(
        hypothesis_id="HYP-001",
        target_event_id="QE-8801",
        candidate_origin_station_id="ST-09",
        rank=1,
        probability=0.82,
        confidence=conf,
        evidence_ids=["EVD-401", "EVD-402"],
        reasoning_method="TEMPORAL_VEHICLE_PASSAGE_GRAPH_TRACE",
    )
    
    assert qe.detection_station_id == "ST-38"
    assert hyp_upstream.candidate_origin_station_id == "ST-09"
    assert_quality_detection_vs_origin(qe, hyp_upstream)


def test_quality_event_detection_same_as_origin_allowed_when_evidenced():
    now = datetime.now(timezone.utc)

    # Defect introduced AND detected at the same station (e.g. Paint Inspection ST-20)
    qe = QualityEvent(
        quality_event_id="QE-8802",
        vin="VIN-2026-X902",
        detection_station_id="ST-20",
        detection_timestamp=now,
        defect_type="PAINT_ORANGE_PEEL",
        severity=DefectSeverity.MINOR,
        inspection_passed=False,
        evidence_ids=["EVD-501"],
    )

    conf = Confidence(
        score=0.9,
        level=ConfidenceLevel.HIGH,
        data_completeness=0.95,
        evidence_strength=0.92,
        sensor_coverage_weight=1.0,
        uncertainty_reasons=[],
    )

    # Valid hypothesis where candidate origin IS the detection station
    hyp_same = CauseHypothesis(
        hypothesis_id="HYP-002",
        target_event_id="QE-8802",
        candidate_origin_station_id="ST-20",
        rank=1,
        probability=0.91,
        confidence=conf,
        evidence_ids=["EVD-501", "EVD-502"],
        reasoning_method="DIRECT_STATION_INSPECTION_ANOMALY",
    )

    # Detection and candidate origin are both ST-20, which is completely valid when backed by evidence
    assert qe.detection_station_id == hyp_same.candidate_origin_station_id
    assert_quality_detection_vs_origin(qe, hyp_same)
