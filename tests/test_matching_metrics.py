"""Invariant tests for deterministic 1:1 matching and metric calculation."""

import pytest

from inspectflow.eval.metrics import compute_iou, compute_metrics, match_predictions_to_gt
from inspectflow.schemas import BBox, CandidateBox, DefectClass, GroundTruthDefect


def test_compute_iou_exact_and_disjoint() -> None:
    box_a = BBox(x1=0, y1=0, x2=10, y2=10)
    box_b = BBox(x1=0, y1=0, x2=10, y2=10)
    box_c = BBox(x1=20, y1=20, x2=30, y2=30)
    box_d = BBox(x1=5, y1=0, x2=15, y2=10)

    assert compute_iou(box_a, box_b) == pytest.approx(1.0)
    assert compute_iou(box_a, box_c) == pytest.approx(0.0)
    # Intersection = 50, Union = 100 + 100 - 50 = 150 -> 1/3
    assert compute_iou(box_a, box_d) == pytest.approx(1.0 / 3.0)


def test_one_to_one_matching_flags_duplicate_fp() -> None:
    gts = [
        GroundTruthDefect(
            defect_id="gt1",
            sample_id="s1",
            bbox=BBox(x1=10, y1=10, x2=30, y2=30),
            class_id=1,
            class_name=DefectClass.OPEN,
        ),
        GroundTruthDefect(
            defect_id="gt2",
            sample_id="s1",
            bbox=BBox(x1=100, y1=100, x2=120, y2=120),
            class_id=2,
            class_name=DefectClass.SHORT,
        ),
    ]
    cands = [
        # High-IoU match for gt1
        CandidateBox(
            candidate_id="c1",
            sample_id="s1",
            bbox=BBox(x1=10, y1=10, x2=30, y2=30),
            rule_score=0.9,
            ai_score=0.95,
            is_final_alarm=True,
        ),
        # Duplicate alarm on gt1
        CandidateBox(
            candidate_id="c2",
            sample_id="s1",
            bbox=BBox(x1=11, y1=11, x2=29, y2=29),
            rule_score=0.8,
            ai_score=0.80,
            is_final_alarm=True,
        ),
        # Unrelated FP
        CandidateBox(
            candidate_id="c3",
            sample_id="s1",
            bbox=BBox(x1=200, y1=200, x2=220, y2=220),
            rule_score=0.7,
            ai_score=0.60,
            is_final_alarm=True,
        ),
        # Filtered out by Stage 2 AI -> should be ignored when only_final_alarms=True
        CandidateBox(
            candidate_id="c4",
            sample_id="s1",
            bbox=BBox(x1=300, y1=300, x2=320, y2=320),
            rule_score=0.5,
            ai_score=0.05,
            is_final_alarm=False,
        ),
    ]

    result = match_predictions_to_gt(cands, gts, iou_threshold=0.33)
    assert result.tp_candidate_ids == ["c1"]
    assert result.matched_gt_ids == ["gt1"]
    assert result.fp_candidate_ids == ["c2", "c3"]
    assert result.duplicate_fp_candidate_ids == ["c2"]
    assert result.fn_gt_ids == ["gt2"]


def test_compute_metrics_new_fn_and_zero_denominators() -> None:
    gts = [
        GroundTruthDefect(
            defect_id="gt1",
            sample_id="s1",
            bbox=BBox(x1=10, y1=10, x2=30, y2=30),
            class_id=1,
            class_name=DefectClass.OPEN,
        ),
        GroundTruthDefect(
            defect_id="gt2",
            sample_id="s1",
            bbox=BBox(x1=50, y1=50, x2=70, y2=70),
            class_id=3,
            class_name=DefectClass.MOUSEBITE,
        ),
    ]
    # Stage 2 kept gt1, mistakenly filtered out gt2 (which CV-01 had found)
    cands = [
        CandidateBox(
            candidate_id="c1",
            sample_id="s1",
            bbox=BBox(x1=10, y1=10, x2=30, y2=30),
            rule_score=0.9,
            ai_score=0.95,
            is_final_alarm=True,
        ),
    ]
    match = match_predictions_to_gt(cands, gts, iou_threshold=0.33)
    metrics = compute_metrics(
        num_images=1,
        match_result=match,
        baseline_matched_gt_ids=["gt1", "gt2"],
        baseline_fp=10,
        latencies_ms=[10.0, 20.0, 30.0],
    )

    assert metrics.tp == 1
    assert metrics.fp == 0
    assert metrics.fn == 1
    assert metrics.precision == pytest.approx(1.0)
    assert metrics.recall == pytest.approx(0.5)
    assert metrics.new_fn_count == 1
    assert metrics.new_fn_ids == ["gt2"]
    assert metrics.fp_reduction_pct == pytest.approx(100.0)
    assert metrics.median_ms == pytest.approx(20.0)

    # Zero-denominator safety
    empty_match = match_predictions_to_gt([], [], iou_threshold=0.33)
    empty_metrics = compute_metrics(num_images=0, match_result=empty_match, baseline_fp=0)
    assert empty_metrics.precision is None
    assert empty_metrics.recall is None
    assert empty_metrics.fp_per_100_images is None
    assert empty_metrics.fp_reduction_pct is None
