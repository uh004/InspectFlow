"""Deterministic 1:1 bounding-box matching, metrics, and promotion gate."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence

import numpy as np

from inspectflow.schemas import (
    BBox,
    CandidateBox,
    EvalMetrics,
    GateDecision,
    GroundTruthDefect,
    MatchResult,
)


def compute_iou(box_a: BBox, box_b: BBox) -> float:
    """Compute Intersection-over-Union (IoU) between two axis-aligned boxes."""
    inter_x1 = max(box_a.x1, box_b.x1)
    inter_y1 = max(box_a.y1, box_b.y1)
    inter_x2 = min(box_a.x2, box_b.x2)
    inter_y2 = min(box_a.y2, box_b.y2)

    inter_w = max(0.0, inter_x2 - inter_x1)
    inter_h = max(0.0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h
    if inter_area <= 0.0:
        return 0.0

    union_area = box_a.area + box_b.area - inter_area
    if union_area <= 0.0:
        return 0.0
    return inter_area / union_area


def match_predictions_to_gt(
    candidates: Sequence[CandidateBox],
    ground_truths: Sequence[GroundTruthDefect],
    *,
    iou_threshold: float = 0.33,
    only_final_alarms: bool = True,
) -> MatchResult:
    """Perform deterministic 1:1 location-based matching per sample.

    Matching priority:
    1. Higher IoU first (strictly >= iou_threshold)
    2. Higher score (ai_score if present else rule_score)
    3. Lexicographical tie-break on (candidate_id, defect_id)

    Unmatched candidates that still overlap an already-matched GT (>= iou_threshold)
    are counted in both fp_candidate_ids and duplicate_fp_candidate_ids.
    """
    active_candidates = [c for c in candidates if (c.is_final_alarm if only_final_alarms else True)]

    cands_by_sample: dict[str, list[CandidateBox]] = defaultdict(list)
    gts_by_sample: dict[str, list[GroundTruthDefect]] = defaultdict(list)

    for cand in active_candidates:
        cands_by_sample[cand.sample_id].append(cand)
    for gt in ground_truths:
        gts_by_sample[gt.sample_id].append(gt)

    all_sample_ids = sorted(set(cands_by_sample.keys()) | set(gts_by_sample.keys()))

    tp_candidate_ids: list[str] = []
    matched_gt_ids: list[str] = []
    fp_candidate_ids: list[str] = []
    duplicate_fp_candidate_ids: list[str] = []
    fn_gt_ids: list[str] = []

    for sample_id in all_sample_ids:
        sample_cands = cands_by_sample.get(sample_id, [])
        sample_gts = gts_by_sample.get(sample_id, [])

        pairs: list[tuple[float, float, str, str]] = []
        for cand in sample_cands:
            score = cand.ai_score if cand.ai_score is not None else cand.rule_score
            for gt in sample_gts:
                iou = compute_iou(cand.bbox, gt.bbox)
                if iou >= iou_threshold:
                    pairs.append((iou, score, cand.candidate_id, gt.defect_id))

        # Deterministic sort: highest IoU, highest score, lowest IDs
        pairs.sort(key=lambda item: (-item[0], -item[1], item[2], item[3]))

        used_cands: set[str] = set()
        used_gts: set[str] = set()

        for _iou, _score, cand_id, gt_id in pairs:
            if cand_id not in used_cands and gt_id not in used_gts:
                used_cands.add(cand_id)
                used_gts.add(gt_id)
                tp_candidate_ids.append(cand_id)
                matched_gt_ids.append(gt_id)

        gt_map = {gt.defect_id: gt for gt in sample_gts}
        for cand in sorted(sample_cands, key=lambda c: c.candidate_id):
            if cand.candidate_id in used_cands:
                continue
            fp_candidate_ids.append(cand.candidate_id)
            overlaps_matched_gt = any(
                compute_iou(cand.bbox, gt_map[gt_id].bbox) >= iou_threshold for gt_id in used_gts
            )
            if overlaps_matched_gt:
                duplicate_fp_candidate_ids.append(cand.candidate_id)

        for gt in sorted(sample_gts, key=lambda g: g.defect_id):
            if gt.defect_id not in used_gts:
                fn_gt_ids.append(gt.defect_id)

    return MatchResult(
        tp_candidate_ids=tp_candidate_ids,
        matched_gt_ids=matched_gt_ids,
        fp_candidate_ids=fp_candidate_ids,
        duplicate_fp_candidate_ids=duplicate_fp_candidate_ids,
        fn_gt_ids=fn_gt_ids,
    )


def compute_metrics(
    *,
    num_images: int,
    match_result: MatchResult,
    baseline_matched_gt_ids: Iterable[str] | None = None,
    baseline_fp: int | None = None,
    latencies_ms: Sequence[float] | None = None,
) -> EvalMetrics:
    """Compute InspectFlow standard metrics from a 1:1 MatchResult."""
    tp = len(match_result.tp_candidate_ids)
    fp = len(match_result.fp_candidate_ids)
    fn = len(match_result.fn_gt_ids)
    duplicate_fp = len(match_result.duplicate_fp_candidate_ids)

    precision = tp / (tp + fp) if (tp + fp) > 0 else None
    recall = tp / (tp + fn) if (tp + fn) > 0 else None
    fp_per_100 = (fp / num_images) * 100.0 if num_images > 0 else None

    new_fn_ids: list[str] = []
    if baseline_matched_gt_ids is not None:
        current_matched = set(match_result.matched_gt_ids)
        new_fn_ids = sorted(set(baseline_matched_gt_ids) - current_matched)

    fp_reduction_pct: float | None = None
    if baseline_fp is not None and baseline_fp > 0:
        fp_reduction_pct = ((baseline_fp - fp) / baseline_fp) * 100.0

    median_ms: float | None = None
    p95_ms: float | None = None
    if latencies_ms:
        arr = np.asarray(latencies_ms, dtype=np.float64)
        median_ms = float(np.median(arr))
        p95_ms = float(np.percentile(arr, 95))

    return EvalMetrics(
        num_images=num_images,
        tp=tp,
        fp=fp,
        fn=fn,
        duplicate_fp=duplicate_fp,
        precision=precision,
        recall=recall,
        fp_per_100_images=fp_per_100,
        new_fn_count=len(new_fn_ids),
        new_fn_ids=new_fn_ids,
        fp_reduction_pct=fp_reduction_pct,
        median_ms=median_ms,
        p95_ms=p95_ms,
    )


def evaluate_promotion_gate(
    baseline: EvalMetrics,
    candidate: EvalMetrics,
    *,
    max_new_fn: int = 0,
    target_fp_reduction_pct: float = 30.0,
    require_fp_target: bool = False,
) -> GateDecision:
    """Enforce InspectFlow promotion policy.

    Hard constraints:
    - Candidate recall MUST be computable and >= baseline recall.
    - Newly missed defects (new_fn_count) MUST be <= max_new_fn (default 0).

    Optional target:
    - FP reduction >= target_fp_reduction_pct (tracked always; enforced if require_fp_target=True).
    """
    reasons: list[str] = []

    if baseline.recall is None or candidate.recall is None:
        recall_preserved = False
        reasons.append("Recall could not be computed (zero positive denominator).")
    elif candidate.recall < baseline.recall:
        recall_preserved = False
        reasons.append(
            f"Recall dropped: candidate={candidate.recall:.4f} < baseline={baseline.recall:.4f}."
        )
    else:
        recall_preserved = True

    zero_new_fn = candidate.new_fn_count <= max_new_fn
    if not zero_new_fn:
        reasons.append(
            f"New false negatives detected: {candidate.new_fn_count} > allowed {max_new_fn}."
        )

    fp_target_met = (
        candidate.fp_reduction_pct is not None
        and candidate.fp_reduction_pct >= target_fp_reduction_pct
    )
    if require_fp_target and not fp_target_met:
        reasons.append(
            f"FP reduction {candidate.fp_reduction_pct} did not meet target "
            f"{target_fp_reduction_pct:.1f}%."
        )

    passed = recall_preserved and zero_new_fn and (fp_target_met if require_fp_target else True)
    return GateDecision(
        passed=passed,
        recall_preserved=recall_preserved,
        zero_new_fn=zero_new_fn,
        fp_target_met=fp_target_met,
        reasons=reasons,
    )
