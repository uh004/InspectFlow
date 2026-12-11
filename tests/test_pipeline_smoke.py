"""End-to-end synthetic smoke test verifying OpenCV + metrics + gate + manifest tracking."""

from pathlib import Path

import cv2
import numpy as np

from inspectflow.eval.metrics import (
    compute_metrics,
    evaluate_promotion_gate,
    match_predictions_to_gt,
)
from inspectflow.schemas import BBox, CandidateBox, DefectClass, GroundTruthDefect, SplitName
from inspectflow.tracking import create_run_manifest, save_run_manifest


def _detect_diff_candidates(
    template: np.ndarray,
    tested: np.ndarray,
    sample_id: str,
    min_area: int = 4,
) -> list[CandidateBox]:
    diff = cv2.absdiff(template, tested)
    _, thresh = cv2.threshold(diff, 127, 255, cv2.THRESH_BINARY)
    num_labels, _labels, stats, _centroids = cv2.connectedComponentsWithStats(thresh)

    candidates: list[CandidateBox] = []
    idx = 0
    for label in range(1, num_labels):
        x, y, w, h, area = stats[label]
        if area < min_area:
            continue
        idx += 1
        candidates.append(
            CandidateBox(
                candidate_id=f"{sample_id}_cand_{idx:03d}",
                sample_id=sample_id,
                bbox=BBox(x1=float(x), y1=float(y), x2=float(x + w), y2=float(y + h)),
                rule_score=float(area),
                is_final_alarm=True,
            )
        )
    return candidates


def test_end_to_end_synthetic_inspection_smoke(tmp_path: Path) -> None:
    # Synthetic 640x640 binary template & test image with 1 true defect + 2 small noise FPs
    template = np.zeros((640, 640), dtype=np.uint8)
    cv2.rectangle(template, (50, 50), (590, 80), 255, -1)

    tested = template.copy()
    # True defect (large spur: 20x20 = 400 px)
    cv2.rectangle(tested, (200, 80), (220, 100), 255, -1)
    # Two small harmless noise artifacts (3x3 = 9 px each)
    cv2.rectangle(tested, (400, 200), (402, 202), 255, -1)
    cv2.rectangle(tested, (450, 300), (452, 302), 255, -1)

    gts = [
        GroundTruthDefect(
            defect_id="syn_gt_001",
            sample_id="syn_001",
            bbox=BBox(x1=200, y1=80, x2=221, y2=101),
            class_id=4,
            class_name=DefectClass.SPUR,
        )
    ]

    # CV-01: Rule Only
    rule_candidates = _detect_diff_candidates(template, tested, sample_id="syn_001")
    cv01_match = match_predictions_to_gt(rule_candidates, gts, iou_threshold=0.33)
    cv01_metrics = compute_metrics(num_images=1, match_result=cv01_match, latencies_ms=[2.5])

    assert cv01_metrics.tp == 1
    assert cv01_metrics.fp == 2
    assert cv01_metrics.recall == 1.0

    # CV-03: Dummy Stage 2 AI filter removes tiny artifacts (rule_score < 50)
    filtered_candidates = [
        c.model_copy(
            update={
                "ai_score": 0.95 if c.rule_score >= 50 else 0.05,
                "is_final_alarm": c.rule_score >= 50,
            }
        )
        for c in rule_candidates
    ]
    cv03_match = match_predictions_to_gt(filtered_candidates, gts, iou_threshold=0.33)
    cv03_metrics = compute_metrics(
        num_images=1,
        match_result=cv03_match,
        baseline_matched_gt_ids=cv01_match.matched_gt_ids,
        baseline_fp=cv01_metrics.fp,
        latencies_ms=[5.0],
    )
    verdict = evaluate_promotion_gate(cv01_metrics, cv03_metrics, require_fp_target=True)

    assert cv03_metrics.tp == 1
    assert cv03_metrics.fp == 0
    assert cv03_metrics.new_fn_count == 0
    assert cv03_metrics.fp_reduction_pct == 100.0
    assert verdict.passed is True

    manifest = create_run_manifest(
        run_id="smoke_cv03_001",
        seed=42,
        split_name=SplitName.VAL,
        split_hash="synthetic_v1",
        config={"iou_threshold": 0.33},
        rule_version="rule_v0",
        model_version="dummy_filter_v0",
        metrics=cv03_metrics,
        gate_decision=verdict,
    )
    saved_path = save_run_manifest(manifest, tmp_path)
    assert saved_path.exists()
    assert "smoke_cv03_001" in saved_path.read_text(encoding="utf-8")
