"""Single source of truth Pydantic contracts for InspectFlow."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SplitName(StrEnum):
    """Dataset split identifiers."""

    TRAIN = "train"
    VAL = "val"
    LOCKED_TEST = "locked_test"


class DefectClass(StrEnum):
    """DeepPCB 6 defect classes."""

    OPEN = "open"
    SHORT = "short"
    MOUSEBITE = "mousebite"
    SPUR = "spur"
    COPPER = "copper"
    PIN_HOLE = "pin-hole"


DEEPPCB_CLASS_ID_MAP: dict[int, DefectClass] = {
    1: DefectClass.OPEN,
    2: DefectClass.SHORT,
    3: DefectClass.MOUSEBITE,
    4: DefectClass.SPUR,
    5: DefectClass.COPPER,
    6: DefectClass.PIN_HOLE,
}


class ErrorStage(StrEnum):
    """Stage where an inspection error originated."""

    STAGE1_MISSED = "stage1_missed"
    STAGE2_NEW_FN = "stage2_new_fn"
    STAGE2_RESIDUAL_FP = "stage2_residual_fp"
    DUPLICATE_FP = "duplicate_fp"
    MISALIGNED_FP = "misaligned_fp"


class ReviewStatus(StrEnum):
    """Human review status for a candidate or error case."""

    PENDING = "pending"
    NORMAL = "normal"
    DEFECT = "defect"
    HOLD = "hold"


class BBox(BaseModel):
    """Axis-aligned bounding box in original image coordinates (x1, y1, x2, y2)."""

    model_config = ConfigDict(frozen=True)

    x1: float
    y1: float
    x2: float
    y2: float

    @model_validator(mode="after")
    def _validate_bounds(self) -> BBox:
        if self.x2 <= self.x1 or self.y2 <= self.y1:
            msg = f"Invalid bbox bounds: ({self.x1}, {self.y1}, {self.x2}, {self.y2})"
            raise ValueError(msg)
        return self

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    @property
    def area(self) -> float:
        return self.width * self.height


class SampleRecord(BaseModel):
    """Normalized dataset sample entry with split and group provenance."""

    sample_id: str
    group_id: str
    template_path: str
    test_path: str
    label_path: str
    split: SplitName
    source: str = "deeppcb"


class GroundTruthDefect(BaseModel):
    """Ground-truth defect annotation."""

    defect_id: str
    sample_id: str
    bbox: BBox
    class_id: int
    class_name: DefectClass


class CandidateBox(BaseModel):
    """Stage 1 candidate box and optional Stage 2 Vision AI re-judgment."""

    candidate_id: str
    sample_id: str
    bbox: BBox
    rule_score: float = Field(ge=0.0)
    ai_score: float | None = Field(default=None, ge=0.0, le=1.0)
    is_final_alarm: bool = True
    matched_gt_id: str | None = None


class MatchResult(BaseModel):
    """1:1 matching summary for a set of samples."""

    tp_candidate_ids: list[str] = Field(default_factory=list)
    matched_gt_ids: list[str] = Field(default_factory=list)
    fp_candidate_ids: list[str] = Field(default_factory=list)
    duplicate_fp_candidate_ids: list[str] = Field(default_factory=list)
    fn_gt_ids: list[str] = Field(default_factory=list)


class EvalMetrics(BaseModel):
    """Deterministic evaluation metrics for an inspection run."""

    num_images: int = Field(ge=0)
    tp: int = Field(ge=0)
    fp: int = Field(ge=0)
    fn: int = Field(ge=0)
    duplicate_fp: int = Field(default=0, ge=0)
    precision: float | None = Field(default=None, ge=0.0, le=1.0)
    recall: float | None = Field(default=None, ge=0.0, le=1.0)
    fp_per_100_images: float | None = Field(default=None, ge=0.0)
    new_fn_count: int = Field(default=0, ge=0)
    new_fn_ids: list[str] = Field(default_factory=list)
    fp_reduction_pct: float | None = None
    median_ms: float | None = Field(default=None, ge=0.0)
    p95_ms: float | None = Field(default=None, ge=0.0)


class GateDecision(BaseModel):
    """Promotion gate verdict enforcing Recall preservation and zero new FN."""

    passed: bool
    recall_preserved: bool
    zero_new_fn: bool
    fp_target_met: bool
    reasons: list[str] = Field(default_factory=list)


class ErrorCase(BaseModel):
    """Structured error instance for Error Analysis and Agent evidence."""

    case_id: str
    run_id: str
    sample_id: str
    stage: ErrorStage
    bbox: BBox
    defect_id: str | None = None
    candidate_id: str | None = None
    ai_score: float | None = Field(default=None, ge=0.0, le=1.0)
    review_status: ReviewStatus = ReviewStatus.PENDING


class RunManifest(BaseModel):
    """Reproducible local experiment or inspection run manifest."""

    run_id: str
    timestamp_utc: datetime
    git_commit: str
    seed: int
    split_name: SplitName
    split_hash: str
    config_hash: str
    rule_version: str
    model_version: str | None = None
    metrics: EvalMetrics | None = None
    gate_decision: GateDecision | None = None
    extra: dict[str, Any] = Field(default_factory=dict)
