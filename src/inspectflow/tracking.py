"""Lightweight reproducible run manifest and artifact tracking."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from inspectflow.schemas import EvalMetrics, GateDecision, RunManifest, SplitName


def compute_dict_hash(payload: dict[str, Any]) -> str:
    """Compute a stable SHA-256 hex digest for a JSON-serializable dict."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def compute_file_sha256(path: Path) -> str:
    """Compute a SHA-256 hex digest for a file."""
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def get_git_commit_short(cwd: Path | None = None) -> str:
    """Return short git commit hash or 'unknown' if unavailable."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(cwd) if cwd else None,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip() or "unknown"
    except Exception:
        return "unknown"


def create_run_manifest(
    *,
    run_id: str,
    seed: int,
    split_name: SplitName,
    split_hash: str,
    config: dict[str, Any],
    rule_version: str,
    model_version: str | None = None,
    metrics: EvalMetrics | None = None,
    gate_decision: GateDecision | None = None,
    extra: dict[str, Any] | None = None,
) -> RunManifest:
    """Construct a structured RunManifest with git and config provenance."""
    return RunManifest(
        run_id=run_id,
        timestamp_utc=datetime.now(UTC),
        git_commit=get_git_commit_short(),
        seed=seed,
        split_name=split_name,
        split_hash=split_hash,
        config_hash=compute_dict_hash(config),
        rule_version=rule_version,
        model_version=model_version,
        metrics=metrics,
        gate_decision=gate_decision,
        extra=extra or {},
    )


def save_run_manifest(manifest: RunManifest, output_dir: Path) -> Path:
    """Persist RunManifest JSON to `<output_dir>/<run_id>/manifest.json`."""
    run_dir = output_dir / manifest.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    target = run_dir / "manifest.json"
    target.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    return target
