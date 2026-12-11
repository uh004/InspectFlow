# 시스템 아키텍처, Agent 및 UI/API 설계

> 최신 서비스·시스템 설계(`[과제 정의서 p.1–9]`)와 구축 상세(`[구축방안 p.1–2, p.5–11]`) 기준.

## 1. 전체 계층 구조 `[과제 정의서 p.3]`, `[구축방안 p.1–2]`
```text
Frontend (React · TypeScript) / CLI
        │
Backend (FastAPI · Python) — 입력 검증 · 요청 관리 · 상태/결과 조회 · 승인/활성 버전 관리
        ├── PART 01: AI 검사 엔진 (OpenCV · PyTorch) — 후보 검출 · AI 재판정 · 오류 기록
        ├── PART 02: AI 연구개발 Agent (LangGraph · LLM · Python · Optuna) — 가설/전략 선택 · 실험/비교
        └── PART 03: 모델 관리 (Python) — 후보 등록 · 최종 평가 · 승인/반려 · 적용/복구
        │
공통 데이터 계층 — 초기: 로컬 파일(JSON/CSV) → 웹 연동 시: PostgreSQL + Local File Storage
```
- **선택 확장 스택**(`[과제 정의서 p.3]`, `[구축방안 p.2, p.11]`): `Optuna`(허용 범위 탐색), `Redis + Celery`(웹 장시간 비동기 작업 큐), `MLflow`(실험 추적), `Docker Compose`(서비스 배포 고정)는 필요 시 단계적으로 연결.

## 2. PART 01 검사 엔진 로직 `[구축방안 p.4]`
1. **1단계 규칙 기반 후보 검출 (OpenCV)**: 정렬 상태 확인(불량 시 오류·보류 처리) → 필요 시 정렬 → 차이 계산 → 임계값·노이즈 처리 → 연결 영역 추출 → 후보 원본 좌표·규칙 점수·소요시간 반환.
2. **2단계 Vision AI 정밀 판정 (PyTorch)**: 1단계 후보 패치 정규화 → 분류 점수 산출 → 개발 검증셋에서 고정한 임계값 적용 → 정상/불량 판정·최종 경보·소요시간 반환.

## 3. PART 02 AI 연구개발 Agent 규약 `[구축방안 p.5–8]`

### 역할 분리 (필수)
- **LLM**: 오류 사례 ID와 단계별 집계를 근거로 **가설**과 **허용 전략 ID**만 제안.
- **LangGraph**: 현재 단계, 시도 횟수, 변경 사항, 종료 사유, 검토 상태 관리.
- **Python 도구 / Optuna**: 데이터 조회, 학습·평가 실행, 지표·기준 충족 판단, 허용 범위 파라미터 탐색.
- **엔지니어**: 목표·예산 설정, 후보 모델 최종 승인/반려/적용 결정.

### 11개 Node 흐름
`ContextLoader` → `ErrorAnalyzer` → `HypothesisGenerator` → `StrategySelector` → `PlanValidator` → `ExperimentExecutor` → `ModelEvaluator` → `ResultComparator` → `DecisionRouter`(충족/반복/종료/실패) → `ReportGenerator` → `HumanApproval`

### State 6개 그룹 & 실행 제약
- **State**: 요청 정보 / 데이터·오류 정보 / 목표·계획 / 실행·예산 / 평가·결정 / 검토 이력.
- **7개 Tool**: 오류 분석, 데이터 구성, 모델 학습, Optuna 최적화, 모델 평가, 결과 비교, 모델 등록.
- **제약**:
  - 등록된 허용 전략·도구만 사용 (`configs/base.yaml` allowlist, `inspectflow.guards`).
  - 초기 최대 개선 반복 **3회**, 예산·시간 초과 시 기록 후 종료, 다중 요청 시 실행 ID 재사용(중복 등록 방지).
  - **최종 테스트셋(`locked_test`) 접근 전면 차단**, 승인·임의 명령 접근 차단.

## 4. API 및 DB 설계 (웹 연동 단계) `[구축방안 p.10–11]`
- **API 12종**:
  - 검사·검토: `POST /inspection-runs`, `GET /inspection-runs/{id}`, `POST /reviews`, `GET /metrics/models/{id}`
  - 실험·Agent: `POST /agent-runs`, `GET /agent-runs/{id}`, `POST /experiments`, `GET /experiments/{id}`
  - 모델 관리: `POST /models/{id}/approve`, `POST /models/{id}/reject`, `POST /models/{id}/activate`, `POST /models/{id}/rollback`
- **DB 주요 테이블**: `datasets`, `inspection_samples`, `defect_labels`, `reviews`, `inspection_runs`, `candidates`, `error_cases`, `agent_runs`, `experiments`, `experiment_metrics`, `models`, `approvals`.

## 5. UI 5개 화면 및 개발 우선순위 `[과제 정의서 p.4–9]`
- **레이아웃**: 좌측 사이드바 + 우측 수치·이미지·비교표 중심 데스크톱 B2B 화면 (네이비·청록 톤).
- **개발 우선순위**:
  1. `Inspection` (기준·1차 후보·2차 최종 경보 3분할 비교 + 정상/불량/보류 검토 기록)
  2. `Error Analysis` (잔여 FP·1차 누락·2차 신규 FN·위치 불일치/중복 필터 및 개선 요청)
  3. `Dashboard` (활성 버전, Recall·FP 감소율·신규 미검출·처리시간, 최근 실행 이력)
  4. `Experiments` (기준 버전·목표·예산 설정, 수동/고정 규칙/Agent 실행 및 전후 비교)
  5. `Model Management` (최종 평가 결과 확인, 반려·승인·적용(승인 후)·이전 버전 복구)
