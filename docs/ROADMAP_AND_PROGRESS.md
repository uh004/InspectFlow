# 개발 로드맵 및 진행 현황

> 8단계 기준: `[구축방안 p.15]`, `[기획안 p.3–4]`.  
> **원칙**: 실제 구현·검증되지 않은 항목은 절대 완료 표시하지 않으며, 측정 수치는 실측 후에만 기록한다.

## 1. 단계별 개발 계획 및 완료 조건

| 단계 | 개발 내용 | 완료 조건 | 상태 |
|---|---|---|---|
| **0** | **하네스 환경 구축** | `AGENTS.md`, `docs/`, 단일 스키마·가드·평가 엔진, 불변 테스트, `verify.ps1` 통과 | 진행 중 (검토 대기) |
| **1** | **데이터 확보 및 분석** | DeepPCB `90100034` 제외, 공통 그룹 7개 점검, `train/val/locked_test` 분할 매니페스트 확정 | 미시작 |
| **2** | **1차 규칙 기반 검사 (CV-01)** | OpenCV 후보 검출 구현, 개발 검증셋 기준 Recall·FP·FN 및 정상 후보 확보량 실측 | 미시작 |
| **3** | **2차 Vision AI 모델 개발** | 후보 라벨(불량/정상/보류) 확정, 3종 모델(`MobileNetV3-Small`, `ResNet18`, `EfficientNet-B0`) 비교 및 임계값 고정 | 미시작 |
| **4** | **검사 엔진 통합 (CV-01 vs CV-03)** | 동일 1차 후보 기준 전후 비교표, 신규 미검출 점검, 대표 FP·FN 오류 사례·처리시간 저장 | 미시작 |
| **5** | **오류 분석 및 수동 개선 (AG-01)** | 오류 단계별 집계 도구 구축, 대표 오류 1건에 대한 수동 개선 근거·결과 재현 | 미시작 |
| **6** | **AI Agent 개발 (AG-02 vs AG-04)** | LangGraph 11노드·예산/전략 가드 연동, 동일 예산에서 고정 규칙 vs Agent 비교 및 한도·실패 경로 검증 | 미시작 |
| **7** | **Frontend / Backend 연동** | FastAPI + React/TypeScript + PostgreSQL 연동(`Inspection → Error Analysis → Dashboard → Experiments → Model Management`), 승인·적용·복구 흐름 검증 | 미시작 |
| **8** | **최종 성능 검증** | 고정 후보 모델의 `locked_test` 단회 최종 평가 및 결과 보고서 작성 | 미시작 |

*(보조 Track B `PCB-IND` CV-05 및 선택 Track C `Amazon VisA`는 Stage 4 핵심 엔진 검증 이후 독립 과제로 진행)*

## 2. 검증 및 진행 이력

### 2026-12-11 — Step 0 하네스 초기 구축
- **환경 상태 확인**:
  - 저장소: `origin` → `https://github.com/uh004/InspectFlow.git` (`main` 브랜치, 초기 `README.md` 커밋 `f0e5a58`)
  - Python 환경: `.venv` (Python 3.11.9), `uv 0.13.7`, `pyproject.toml` + `uv.lock`
  - 데이터 경로: `data/DeepPCB-master`(압축 해제 완료), `data/PCB-IND_v4.zip`, `data/VisA_20220922.tar` (`.gitignore`로 `data/`, `.venv/`, `outputs/` 제외 완료)
  - 하드웨어: 로컬 PC `nvidia-smi` 미감지 (CPU 환경)
- **구축 산출물**:
  - 코드 하네스: `src/inspectflow/` (`schemas.py`, `guards.py`, `eval/metrics.py`, `tracking.py`), `configs/base.yaml`, `scripts/verify.ps1`
  - 불변 테스트 4종: `test_split_guard.py`, `test_matching_metrics.py`, `test_gate_policy.py`, `test_pipeline_smoke.py`
  - 문서 하네스: `AGENTS.md`, `docs/` 6종, `notebook/README.md`, `.env.example`
  - 라이브러리·커널: `numpy`, `opencv-python`, `pillow`, `pydantic`, `pyyaml`, `pandas`, `matplotlib`, `scikit-learn`, `tqdm`, `ipykernel`, `nbformat`, `pytest`, `ruff` 설치 및 Jupyter 커널 `InspectFlow (.venv)` 등록
- **실측 검증 결과**:
  - `.\scripts\verify.ps1`: Ruff Lint 통과 / Format 통과 / Pytest **13 passed** *(실제 DeepPCB 모델 성능은 아직 미측정)*
