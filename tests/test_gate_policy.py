"""Invariant tests for InspectFlow model promotion gate."""

from inspectflow.eval.metrics import evaluate_promotion_gate
from inspectflow.schemas import EvalMetrics


def test_gate_rejects_even_with_large_fp_reduction_if_new_fn_occurs() -> None:
    baseline = EvalMetrics(num_images=100, tp=95, fp=50, fn=5, precision=0.655, recall=0.95)
    # FP dropped by 50%, Recall stayed 0.95 via swap, but 1 previously-found defect was newly missed
    candidate = EvalMetrics(
        num_images=100,
        tp=95,
        fp=25,
        fn=5,
        precision=0.791,
        recall=0.95,
        new_fn_count=1,
        new_fn_ids=["gt_001"],
        fp_reduction_pct=50.0,
    )

    verdict = evaluate_promotion_gate(baseline, candidate)
    assert verdict.passed is False
    assert verdict.recall_preserved is True
    assert verdict.zero_new_fn is False
    assert verdict.fp_target_met is True


def test_gate_rejects_when_recall_drops() -> None:
    baseline = EvalMetrics(num_images=100, tp=95, fp=50, fn=5, precision=0.655, recall=0.95)
    candidate = EvalMetrics(
        num_images=100,
        tp=94,
        fp=20,
        fn=6,
        precision=0.824,
        recall=0.94,
        new_fn_count=1,
        new_fn_ids=["gt_002"],
        fp_reduction_pct=60.0,
    )

    verdict = evaluate_promotion_gate(baseline, candidate)
    assert verdict.passed is False
    assert verdict.recall_preserved is False
    assert verdict.zero_new_fn is False


def test_gate_passes_when_recall_preserved_and_zero_new_fn() -> None:
    baseline = EvalMetrics(num_images=100, tp=95, fp=50, fn=5, precision=0.655, recall=0.95)
    candidate = EvalMetrics(
        num_images=100,
        tp=95,
        fp=30,
        fn=5,
        precision=0.76,
        recall=0.95,
        new_fn_count=0,
        new_fn_ids=[],
        fp_reduction_pct=40.0,
    )

    verdict = evaluate_promotion_gate(baseline, candidate, require_fp_target=True)
    assert verdict.passed is True
    assert verdict.recall_preserved is True
    assert verdict.zero_new_fn is True
    assert verdict.fp_target_met is True
    assert verdict.reasons == []
