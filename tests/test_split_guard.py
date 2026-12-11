"""Invariant tests for split isolation, leakage prevention, and agent guardrails."""

import pytest

from inspectflow.guards import (
    LeakageError,
    PolicyViolationError,
    SplitAccessError,
    assert_agent_split_allowed,
    assert_strategy_allowed,
    assert_within_budget,
    validate_split_manifest,
)
from inspectflow.schemas import SampleRecord, SplitName


def _make_sample(sample_id: str, group_id: str, split: SplitName) -> SampleRecord:
    return SampleRecord(
        sample_id=sample_id,
        group_id=group_id,
        template_path=f"data/{sample_id}_temp.jpg",
        test_path=f"data/{sample_id}_test.jpg",
        label_path=f"data/{sample_id}.txt",
        split=split,
    )


def test_agent_cannot_access_locked_test() -> None:
    assert_agent_split_allowed(SplitName.TRAIN)
    assert_agent_split_allowed(SplitName.VAL)
    with pytest.raises(SplitAccessError):
        assert_agent_split_allowed(SplitName.LOCKED_TEST)
    with pytest.raises(SplitAccessError):
        assert_agent_split_allowed("locked_test")


def test_split_manifest_blocks_excluded_deeppcb_sample() -> None:
    records = [
        _make_sample("00041000", "group00041", SplitName.TRAIN),
        _make_sample("90100034", "group90100", SplitName.VAL),
    ]
    with pytest.raises(LeakageError, match="90100034"):
        validate_split_manifest(records)


def test_split_manifest_blocks_group_leakage() -> None:
    records = [
        _make_sample("00041000", "group00041", SplitName.TRAIN),
        _make_sample("00041001", "group00041", SplitName.LOCKED_TEST),
    ]
    with pytest.raises(LeakageError, match="group00041"):
        validate_split_manifest(records, enforce_group_disjoint=True)


def test_split_manifest_blocks_duplicate_samples() -> None:
    records = [
        _make_sample("00041000", "group00041", SplitName.TRAIN),
        _make_sample("00041000", "group00041", SplitName.TRAIN),
    ]
    with pytest.raises(LeakageError, match="Duplicate"):
        validate_split_manifest(records)


def test_split_manifest_accepts_disjoint_groups() -> None:
    records = [
        _make_sample("00041000", "group00041", SplitName.TRAIN),
        _make_sample("12000001", "group12000", SplitName.VAL),
        _make_sample("20085001", "group20085", SplitName.LOCKED_TEST),
    ]
    counts = validate_split_manifest(records)
    assert counts == {"train": 1, "val": 1, "locked_test": 1}


def test_strategy_allowlist_and_budget_guardrails() -> None:
    allowed = ["threshold_tuning", "hard_negative_retrain"]
    assert_strategy_allowed("threshold_tuning", allowed)
    with pytest.raises(PolicyViolationError):
        assert_strategy_allowed("arbitrary_shell_command", allowed)

    assert_within_budget(iteration=1, max_iterations=3, spent_cost=1.5, max_cost=5.0)
    with pytest.raises(PolicyViolationError):
        assert_within_budget(iteration=4, max_iterations=3)
    with pytest.raises(PolicyViolationError):
        assert_within_budget(iteration=2, max_iterations=3, spent_cost=6.0, max_cost=5.0)
