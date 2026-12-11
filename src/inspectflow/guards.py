"""Safety, leakage, split isolation, and budget guardrails."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence

from inspectflow.schemas import SampleRecord, SplitName


class SplitAccessError(PermissionError):
    """Raised when automated tuning or an agent attempts to access a restricted split."""


class LeakageError(ValueError):
    """Raised when dataset split invariants or exclusions are violated."""


class PolicyViolationError(ValueError):
    """Raised when an experiment violates strategy allowlist or budget constraints."""


def assert_agent_split_allowed(split_name: SplitName | str) -> None:
    """Block Agent or hyperparameter optimization from reading the locked test split."""
    resolved = SplitName(split_name)
    if resolved == SplitName.LOCKED_TEST:
        msg = "Access denied: locked_test split is strictly forbidden for Agent/Optuna tuning."
        raise SplitAccessError(msg)


def validate_split_manifest(
    records: Sequence[SampleRecord],
    excluded_sample_ids: Iterable[str] = ("90100034",),
    *,
    enforce_group_disjoint: bool = True,
) -> dict[str, int]:
    """Validate split integrity and return per-split sample counts.

    Checks:
    1. No excluded/incomplete sample IDs are present.
    2. No duplicate sample_id entries exist.
    3. If enforce_group_disjoint is True, no group_id appears in more than one split.
    """
    excluded = set(excluded_sample_ids)
    seen_samples: set[str] = set()
    group_splits: dict[str, set[SplitName]] = defaultdict(set)
    counts: dict[str, int] = defaultdict(int)

    for rec in records:
        if rec.sample_id in excluded:
            msg = f"Excluded sample found in split manifest: {rec.sample_id}"
            raise LeakageError(msg)
        if rec.sample_id in seen_samples:
            msg = f"Duplicate sample_id found in split manifest: {rec.sample_id}"
            raise LeakageError(msg)
        seen_samples.add(rec.sample_id)
        group_splits[rec.group_id].add(rec.split)
        counts[rec.split.value] += 1

    if enforce_group_disjoint:
        leaked_groups = {
            gid: sorted(s.value for s in splits)
            for gid, splits in group_splits.items()
            if len(splits) > 1
        }
        if leaked_groups:
            msg = f"Group leakage detected across splits: {leaked_groups}"
            raise LeakageError(msg)

    return dict(counts)


def assert_strategy_allowed(strategy_id: str, allowed_strategies: Iterable[str]) -> None:
    """Ensure an agent-selected strategy belongs to the approved allowlist."""
    allowlist = set(allowed_strategies)
    if strategy_id not in allowlist:
        msg = f"Strategy '{strategy_id}' is not in allowlist: {sorted(allowlist)}"
        raise PolicyViolationError(msg)


def assert_within_budget(
    *,
    iteration: int,
    max_iterations: int,
    spent_cost: float = 0.0,
    max_cost: float | None = None,
) -> None:
    """Enforce iteration and cost caps before running an experiment."""
    if iteration < 1 or iteration > max_iterations:
        msg = f"Iteration {iteration} exceeds allowed range [1, {max_iterations}]."
        raise PolicyViolationError(msg)
    if max_cost is not None and spent_cost > max_cost:
        msg = f"Spent cost {spent_cost:.4f} exceeds budget limit {max_cost:.4f}."
        raise PolicyViolationError(msg)
