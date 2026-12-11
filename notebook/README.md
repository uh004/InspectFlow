# Notebook 운영 규칙 (Thin Notebook, Thick `src/`)

- 핵심 로직(로더·분할·Rule·평가·게이트)은 `src/inspectflow/`에 구현하고, 노트북은 import 후 실행·시각화·오류 검토에만 사용한다.
- 모든 노트북은 `train`/`val` 분할만 사용하며 `locked_test` 접근을 금지한다 (`assert_agent_split_allowed()` 호출).
- 실행 커널은 `InspectFlow (.venv)`를 선택한다.
- 대용량 결과 이미지는 `outputs/`에 저장하고, Git 커밋 전 셀 출력(이미지 base64 등)을 정리한다.
