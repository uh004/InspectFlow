# InspectFlow 개발 하네스 및 불변 규칙

이 저장소는 **InspectFlow**(PCB 검사 과검출 분석 및 모델 개선 실험)를 구현한다.  
모든 개발자와 AI 코딩 에이전트는 작업 전 아래 규칙과 `docs/` 기준 문서를 반드시 따른다.

## 1. 작업 흐름 (필수)

```text
관련 문서 확인 → 작업 계획 → 구현 → 실행 → 테스트 → 결과 검증 → 기록(PROGRESS/DECISIONS) → 사용자 검토
```

## 2. 문서 참조 지도 (`docs/`)

중복을 피하기 위해 상세 스펙은 아래 전담 문서에만 기록한다. 작업 대상에 맞는 문서를 먼저 확인한다.

- [docs/PROJECT_AND_REQUIREMENTS.md](docs/PROJECT_AND_REQUIREMENTS.md) — 과제 배경, 개발·제외 범위, 기능 요구사항(F01~F09)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Part 01~03 시스템 구조, Agent 11노드·Tool·제약, API 12종, DB, UI 5개 화면
- [docs/DATA_AND_MODEL.md](docs/DATA_AND_MODEL.md) — DeepPCB·PCB-IND·VisA EDA·한계·분할 기준, 후보 모델 3종 비교 설계
- [docs/EVALUATION.md](docs/EVALUATION.md) — CV-01~05 / AG-01~04 실험 매트릭스, 1:1 매칭, KPI, 승격 게이트
- [docs/DECISIONS.md](docs/DECISIONS.md) — 원본 문서 간 불일치 목록 및 확정된 설계 결정(ADR)
- [docs/ROADMAP_AND_PROGRESS.md](docs/ROADMAP_AND_PROGRESS.md) — 8단계 개발 계획, 완료 조건, 실제 검증 이력

*(원본 기획·설계 PDF 5종은 `docs/references/`에 보관한다. 최신 데이터·모델·시스템 기준은 `과제 정의서.pdf`를 우선하며, 문서 간 불일치는 임의로 해결하지 않고 `docs/DECISIONS.md`에 기록 후 사용자 승인을 받는다.)*

## 3. 절대 불변 규칙 (도메인·코드)

1. **최종 테스트셋(`locked_test`) 격리**
   - `locked_test`는 후보 모델 고정 후 최종 평가 1회에만 사용한다.
   - `Agent`, `Optuna`, 임계값 탐색, 개발 반복은 절대 `locked_test`에 접근할 수 없다.
   - 자동 탐색·Agent 진입 전 `inspectflow.guards.assert_agent_split_allowed()`를 반드시 호출한다.
2. **데이터 누수 차단**
   - 후보 패치 크롭·증강 전에 원본·템플릿 `group_id` 기준으로 분할을 먼저 확정한다.
   - DeepPCB 불완전 샘플 `90100034`는 반드시 제외한다.
   - 모든 분할 매니페스트는 `inspectflow.guards.validate_split_manifest()`를 통과해야 한다.
3. **Recall 유지 & 신규 미검출 0건 승격 게이트**
   - 과검출(FP)이 아무리 줄어도 `new_fn_count > 0`(기준 CV-01이 찾은 결함을 새로 놓침)이거나 `recall < baseline_recall`이면 승인·적용할 수 없다.
   - 모든 승격 판정은 `inspectflow.eval.metrics.evaluate_promotion_gate()`를 거친다.
4. **역할 분리 (Agent vs 코드 vs 사람)**
   - LLM/Agent는 오류 근거 요약, 가설 제안, 허용 전략 ID 선택만 담당한다.
   - 학습·평가·지표 산출·예산 검증은 결정적 Python 코드가 수행한다.
   - **승인과 적용은 별개**이며 이전 검증 버전 복구 경로를 항상 유지한다. LLM/Agent는 승인·적용·임의 명령 실행 권한을 갖지 않는다.
5. **단일 계약 (`src/inspectflow/schemas.py`)**
   - 모든 샘플, 후보, 지표, 오류 사례, 게이트 판정, 실행 매니페스트는 `schemas.py`의 Pydantic 스키마를 따른다.
6. **CLI 우선 · 점진적 확장**
   - DeepPCB를 핵심 데이터로 Part 01(검사 엔진)을 CLI·로컬 파일로 먼저 검증한다.
   - 수동 개선 실험(AG-01) 1건 이상 재현 후 Part 02(LangGraph Agent)를 연결하고, 이후 웹(FastAPI·React·PostgreSQL)으로 확장한다.

## 4. 운영·안전 수칙 (AI 에이전트 금지사항)

- 실제 측정하지 않은 성능·테스트 수치를 사실처럼 작성하지 않는다.
- 구현·검증되지 않은 기능을 완료 상태로 표시하지 않는다.
- 기존 기획·구축방안의 목적을 임의로 변경하지 않는다.
- `data/`, `.git/`, `.venv/`를 임의로 삭제하거나 초기화하지 않는다.
- **사용자 승인 없이** 다음 행동을 수행하지 않는다:
  - `git commit` 및 `git push`
  - 유료 API(LLM 등) 호출 및 장시간 모델 학습 실행
  - 새로운 기술 스택·패키지 추가 및 주요 설계 변경 (근거 제시 후 승인)

## 5. 저장소 구조 및 검증 명령

- `configs/` — 기준 설정 (`base.yaml`)
- `src/inspectflow/` — `schemas.py`, `guards.py`, `tracking.py`, `eval/`, `data/`, `rule/`, `vision/`, `agent/`, `registry/`
- `scripts/` — CLI 진입점 및 [verify.ps1](scripts/verify.ps1)
- `tests/` — 불변 규칙·계약·스모크 테스트
- `outputs/` — 로컬 실행 매니페스트 및 실험 산출물 (`gitignored`)

코드 변경 후에는 반드시 아래 검증 스크립트를 실행해 통과를 확인한다:

```powershell
.\scripts\verify.ps1
```

개별 실행:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest
```
