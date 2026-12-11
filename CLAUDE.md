# Project overview

FlowReader — 모바일 기술 PDF 리더 (NVIDIA AI Agent Bootcamp 개인 프로젝트). 요구사항은 원본 v1.2를 옮긴 [PRD.md](PRD.md)를 기준으로 읽는다. 문구나 시안을 원문과 대조할 때는 보관본 `docs/PRD.pdf`를 확인한다. **PRD는 수정하지 않고, 요구사항을 임의로 줄이지 않는다.**

- 목적: 휴대폰을 세로로 든 채 두 단 기술 PDF의 문단과 그림을 한 열로 읽고, 그림 출처로 원본 쪽을 왕복한다.
- 핵심 가치: 읽은 만큼만 변환(첫 1–5쪽, 버튼 1회에 6–10쪽), 같은 세션 되읽기는 재변환 0회.
- 대상: 대중교통에서 기술서·강의 PDF를 복습하는 학습자 (한 손, 세로, 짧게).
- 일정: 2026-12-09 14:00–17:30 KST. 14:35 파서 판단 · 15:30 실제 PDF 첫 통합 · 16:15 세 목표 점검 · 17:00 기능 동결 · 17:30 시연·인계.
- 현재 작업과 구현 상태는 `docs/PROGRESS.md`를 기준으로 확인한다.

범위 (Must 9개 — 모두 작업·테스트와 연결되어 있음)
- FR-001 PDF 가져오기와 원본 확인 · FR-002 모바일 한 열 읽기 · FR-003 구간 변환과 세션 캐시 · FR-004 문단 북마크
- UI-001 테마 · UI-002 한국어/영어 UI · UI-003 글꼴 · UI-004 글자 크기(16–24px, 기본 18) · UI-005 줄 간격(1.4–2.0, 기본 1.6)
- 입력 형식: 텍스트층이 있는 PDF. 조건부(PDF·북마크 검증 후 시간이 남을 때만): TXT → Markdown.
- 범위 밖: 영속 이어읽기, 오프라인, 자동 선처리, 광고·크레딧, OCR, 고급 표·수식, 본문 검색, EPUB·DOCX·DOC, 계정·서버 저장, 다섯 UI 설정 외 개인 설정.

# Tech stack

- 프런트엔드: React · TypeScript · Vite · PDF.js (원본 쪽 보기)
- 백엔드: Python 3.11 · FastAPI
- 파서: **Docling 2.157.0 채택**(T02 검증 통과, `backend/.venv`). PyMuPDF는 보류. 근거는 `docs/DECISION.md` DEC-001과 부록 A.
- 테스트: pytest · vitest · Playwright(시스템 Chrome, 390px). 이 PC에 pytest·playwright(Python)·fastapi·reportlab·pypdfium2는 설치됨, Docling은 `backend/.venv`에 설치됨, vitest는 `frontend/`에 설치(T03). Playwright는 번들 Chromium을 받지 않고 시스템 Chrome(`channel="chrome"`)을 쓴다(D-022), 러너는 Python playwright+pytest(D-024).
- 외부 LLM API 사용 금지. (파서 설치·모델 다운로드용 네트워크만 별도 의존성)
- 이 PC 확인값: Python 3.11.9, Node v26.14.0, npm 11.21.3.

# Architecture (docs)

| 문서 | 내용 |
|---|---|
| [PRD.md](PRD.md) | 요구사항 기준 문서 (v1.2 Markdown 전사본) |
| [docs/SPEC.md](docs/SPEC.md) | 사용자 흐름별 동작, 구현·검증 상태 및 시안과의 차이 |
| `docs/PRD.pdf`, `flow_reader.pdf` | 원본 대조용 보관본 (바이트 동일) |
| `docs/ARCHITECTURE.md` | 시스템 구조, 데이터 모델, API 계약, 구간 규칙 |
| `docs/PLAN.md` | 작업 T01~T13, 순서, 완료 조건, Must↔작업↔검증 추적 |
| `docs/QUALITY.md` | FR/UI/비기능 검증 기준, Real/Mock 구분, 결과 기록 |
| `docs/PROGRESS.md` | 작업 상태 (WIP=1) |
| `docs/COMPOUND.md` | 교훈 모음. **Generator는 모든 개발 시작 전 먼저 읽는다(필수).** 평가에서 확인한 문제·원인에 Generator가 해결·규칙을 채움. 15개 상한 |
| `docs/DECISION.md` | 의사결정 기록(DEC-nnn): PRD의 모호·누락·충돌, 임의 결정, PRD 작성자 확인 요청. 형식은 문서 0절 |
| `docs/harness/orchestrator.md`, `.claude/agents/`, `.claude/workflows/task-pipeline.js` | T20 전체 패치 적용 후: 메인 세션(Orchestrator) 작업 절차 정본, 전문 6역할 정의(본문 포함), Generator→Evaluator 루프 workflow |
| `docs/tasks/` | 작업별 지시서·구현 보고·평가 결과 (Planner가 생성) |
| `scripts/` | `init_check.py`·`init.ps1`(초기 상태 점검, 읽기 전용), `baseline.sha256`(보호 대상 해시 기준점), `parser_repro.py` |
| `samples/` | 검증 입력: 11쪽 2단 샘플 PDF(가상 본문), 독립 정답표, 보조·오류 입력. `samples/README.md` 참고 |

요약: 브라우저(React+PDF.js) ↔ FastAPI(`POST /api/documents`, `POST .../segments`, assets, log). 파서에는 **요청 구간만 담은 임시 PDF**를 넘긴다. 캐시 키는 `(documentId, parserVersion, start, end)`. 변환 로그(JSONL)가 검증 근거다.

# Run commands

저장소 루트에서 실행한다. macOS에서는 아래의 `backend/.venv/Scripts/python.exe`를 `backend/.venv/bin/python`으로 바꾼다. 로컬 설치와 실행은 `README.md` 참고.

- 초기 상태 점검(읽기 전용): `powershell -ExecutionPolicy Bypass -File scripts/init.ps1` 또는 `backend/.venv/Scripts/python.exe scripts/init_check.py`
- 파서 검증 재현 포함: 위 명령에 `-Parser` / `--parser` 추가 (모델이 있으면 약 30초)
- Evaluator가 작업마다 실행한다(빠른 회귀). Orchestrator는 Evaluator가 PASS를 준 뒤 이 점검이나 테스트를 다시 돌리지 않는다. 출력의 `NOT BUILT`는 아직 만들지 않은 T03 이후 환경이라 정상이다.

T03에서 확정한 명령 (PowerShell, 저장소 루트에서 실행. 백엔드 `127.0.0.1:8000`, 프런트 dev `127.0.0.1:5173`이며 `/api`는 8000으로 프록시):
- 백엔드 실행: `backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000`
- 프런트 실행(최초 1회 `npm --prefix frontend ci`): `npm --prefix frontend run dev`
- pytest: `backend/.venv/Scripts/python.exe -m pytest backend`
- vitest: `npm --prefix frontend test`
- Playwright(Python+pytest, 시스템 Chrome 390x844): `backend/.venv/Scripts/python.exe -m pytest e2e` — 백엔드와 프런트 dev 서버를 **자동 기동·종료**하므로 두 포트(8000, 5173)가 비어 있어야 한다(사전 기동 서버가 있으면 먼저 끈다).
- 의존성 고정: `backend/requirements.txt`, `backend/requirements-dev.txt`(문서화용. venv는 system-site-packages를 공유하며 재생성하지 않는다, D-023), `frontend/package-lock.json`.

# Harness (Orchestrator · Planner · Generator · Evaluator)

메인 에이전트 = **Orchestrator** (Claude Code 메인 세션). 사용자와 대화하고, 설계·구현·평가를 위임하고, 상태를 최종 확정한다. 코드를 직접 짜지 않는다(소규모 환경 확인 제외).

Claude Code만 쓴다(OpenCode 퇴역, DEC-121). **T20 전체 패치 적용 후** 저장소 루트에서 평범한 `claude` 메인 세션을 연다. 메인 세션이 곧 Orchestrator다(별도 orchestrator 에이전트·`--agent` 시작 없음). 평소에는 제약 없이 일하고, 작업(T-ID)을 진행할 때만 먼저 `docs/harness/orchestrator.md`와 이 절을 읽고 따른다. Generator→Evaluator→재작업 루프는 `.claude/workflows/task-pipeline.js`를 Workflow로 실행한다. 실행은 사용자가 그 작업의 task-pipeline 실행·재개를 명시 지시하거나 확인 질문에 동의했을 때만 한다(DEC-119). workflow는 공용 기록을 쓰지 않고 구조화된 결과만 반환한다. 승인 필요·Planner 필요·전체 FAIL 3회면 멈춰 반환하고, 메인 세션이 사용자에게 묻거나 Planner를 부른 뒤 기록을 한 번 남긴다. Planner는 workflow 밖에서 호출 조건에 해당할 때만 부른다. 전문 역할 6개에는 모델을 지정하지 않고 `Agent` 도구를 주지 않는다(재위임 금지). 역할별 쓰기 경로·민감 읽기·Bash 범위는 지시문 수준 경계이며 실행기가 강제하지 않는다(DEC-118). 일부만 적용한 상태에서 새 하네스를 사용하지 않는다.

| 역할 | 파일 | 호출 시점 | 하는 일 | 하지 않는 일 |
|---|---|---|---|---|
| Planner | `planner.md` | **추가 설계가 필요할 때만** | 작업 정의·분할, `docs/tasks/<ID>.md` 지시서, 새 DEC | 구현 코드 수정, 완료 조건 완화, `done` 처리 |
| Generator | `generator-frontend.md`·`generator-backend.md` | 모든 작업 | `PLAN.md`의 작업 정의대로 구현 + 테스트, 구현 보고 | 범위 확장, 검증된 파서 변경, 합격 선언 |
| Evaluator | `evaluator-static.md`·`evaluator-unit.md`·`evaluator-e2e.md` | 모든 작업 | **해당 작업 관련** 검증, PASS/FAIL/NOT TESTED 판정 | 구현 코드 수정, 실행 안 한 것을 PASS 처리 |

워크플로우: Planner → Generator → Evaluator (작업 1개씩, WIP=1. Planner는 아래 조건일 때만 호출)
0. **정본**: `PLAN.md`의 작업 순서와 완료 조건. 비용 절감을 이유로 줄이거나 바꾸지 않는다.
1. **착수**: Orchestrator가 `PROGRESS.md`에서 선행 작업이 `done`인 다음 `todo` 하나를 고른다. 아래 "Planner 호출 조건"에 해당할 때만 Planner를 부른다. 호출 전에 `PLAN.md`의 해당 작업을 보고, 설치·네트워크·미확정 핵심 결정처럼 사용자 승인이 필요한 것이 분명하면 Orchestrator가 먼저 묻는다. 작업이 정의되고 착수할 수 있으면 **Orchestrator가** `in_progress`와 "현재 작업" 칸을 갱신한 뒤 Generator를 부른다. 이미 `in_progress`인 작업의 재설계·재작업은 그 상태를 유지한다.
2. **Generator**: 가장 먼저 `docs/COMPOUND.md`를 읽는다(필수). 그다음 `PLAN.md`의 해당 작업(내용·완료 조건·연결 검증 ID), `QUALITY.md`의 해당 ID, `ARCHITECTURE.md`의 해당 절, 관련 `DEC`만 직접 읽고 구현한다. Planner 지시서(`docs/tasks/<ID>.md`)가 있으면 그 범위를 따른다. 착수 후 승인 필요 항목을 발견하면 멈추고 보고한다. 아래 병렬 구현 절을 따른다.
3. **Evaluator**: Generator가 구현을 완료하면 독립 검증을 시작한다. 최초 호출에는 Generator의 보고 없이 작업 ID만 준다. 아래 검증 범위와 병렬 평가 절을 따른다. 실행기에 관계없이 공용 평가 기록은 Orchestrator만 작성한다.
4. **FAIL이면 수정·재검증 루프** (같은 작업, 상태는 `in_progress` 유지):
   - Orchestrator가 Evaluator의 FAIL 항목과 수정 요구사항을 Generator에게 그대로 전달한다.
   - Generator는 FAIL 항목만 고친다(범위 확장 금지). Orchestrator가 담당 Generator의 보고를 취합해 재작업 라운드를 기록한다.
   - Evaluator가 FAIL이었던 항목과 영향받는 회귀 검사를 다시 실행해 판정을 갱신한다.
   - 같은 작업에서 **전체 판정이 FAIL인 평가 라운드가 3회**면 멈추고 원인·선택지를 사용자에게 보고한다. 설계가 틀렸을 가능성이 있으면 Planner를 부른다.
5. **PASS 이후에만** Orchestrator가 `PROGRESS.md`에서 해당 작업을 `done`으로 바꾼다. 전체 PASS는 모든 완료 조건이 PASS일 때만이며, FAIL이나 NOT TESTED가 하나라도 있으면 `done`이 아니다(NOT TESTED는 사용자에게 알린다). `done` 직전에 Orchestrator는 Evaluator의 평가 기록을 **읽어서** ① 전체 PASS인지, ② 의사결정 기록 점검이 통과했는지 확인하고 ③ 새 `확인 대기` 항목을 사용자에게 알린다. **테스트·`init_check`·e2e를 다시 돌리지 않는다**(Evaluator가 이미 돌렸다). 다시 돌려야 할 구체적 의심이 있을 때만 예외로 하고 사용자에게 이유를 말한다.
6. `done` 직후 Orchestrator가 1로 돌아가 다음 작업으로 이동한다. 원칙적으로 완료 전에는 다음 작업을 시작하지 않는다. 유일한 예외는 아래의 **사람 확인 대기 전환**이다.

**사람 확인 대기 전환:** 필수 자동 검증이 모두 PASS이고 미해결 FAIL 없이 지정된 사람 확인만 남았을 때, 사용자가 해당 전환을 명시적으로 승인하면 Orchestrator가 이전 작업을 `blocked`로 옮기고 독립 작업 하나를 진행할 수 있다. `PROGRESS.md`에 마지막 평가·근거 위치·누적 FAIL·남은 항목·확인 주체·재개 조건을 남긴다. `blocked`는 PASS도 선행 조건 충족도 아니다. 활성 작업 중 들어온 사람 확인은 증거만 보관한다. WIP가 비면 같은 ID로 재개해 기존 PASS의 적용 범위와 새 증거를 대조하고, 변경 영향이 있는 항목만 재검증한다. 모든 필수 조건 PASS 후에만 `done` 처리한다.

**Planner 호출 조건** (아래에 해당하지 않으면 부르지 않는다)
- `PLAN.md`에 없는 새 작업, 작업 분할·추가 (예: T04a처럼 사용자가 새 작업을 지시한 경우)
- `PLAN.md` 완료 조건만으로는 구현할 수 없는 새 설계: `ARCHITECTURE.md`와 어긋나는 API·데이터 모델·UI 동작
- PRD 모호·충돌이 구현을 막는데 `PLAN.md`·`DECISION.md`에 합리적 임시안이 없을 때
- 같은 작업이 3회 FAIL이거나 지시서·설계가 틀렸다고 의심될 때
- 사용자가 새 방향을 지시했을 때

**검증 범위** (Evaluator)
- **반드시 수행(축소 금지)**: 해당 작업의 완료 조건 전부, 연결된 `QUALITY.md` ID 중 이 작업에서 판정 가능한 부분, 금지 사항(보호 대상·범위·외부 LLM), 의사결정 기록 점검.
- **빠른 회귀**: `scripts/init_check.py`(파서 재현 없이)와 이미 있는 빠른 단위 테스트(pytest 중 `real` 아닌 것, vitest).
- **조건부**: 느린 검증(실제 Docling 전수 재변환, 전체 e2e, `init_check --parser`)은 이 작업이 그 코드를 바꿨을 때만 다시 돌린다.
- **하지 않음**: 작업과 무관한 `QUALITY.md` 항목. 전체 통합(`QUALITY.md` 전 항목, §14.3 인수 절차, 360px 기록)은 **T12**에서 한다. 그때까지 판정하지 못한 것은 NOT TESTED로 남기며, 비용 절감이 판정 기준을 낮추지 않는다. 판정하지 않은 것은 PASS가 아니다.

**테스트 계층** (실행 시간 관리이며 인수 기준 축소가 아니다)
- **unit**: Docling을 쓰지 않는다. 파서 자리에 가짜 파서를 주입한다(M). 캐시·동시 요청·실패 비캐시·문서 격리·구간 규칙·오류 코드·로그 키 같은 배관 로직을 검증한다.
- **real**(마커 `real`): 실제 샘플 PDF + 실제 Docling. 정답표 대조처럼 R이 요구된 항목만 둔다. unit으로 충분한 것을 real에서 반복하지 않는다.
- **e2e**: 실제 서버 + 브라우저.
- 변환기(`DocumentConverter`)는 테스트 세션당 1회만 만든다. 같은 구간의 실제 변환 결과는 세션당 1회만 계산해 공유한다(읽기 전용). 캐시·세션 폴더·로그는 테스트마다 새로 만들어 상태 독립성을 지킨다.
- 명령: 빠른 `backend/.venv/Scripts/python.exe -m pytest backend -m "not real"`, 실제 파서 `... -m real`. 작업 중에는 바꾼 테스트·관련 테스트만 돌린다. 전체 실행은 T12.
- `QUALITY.md`가 R을 요구한 항목은 M으로 바꾸지 않는다. M으로 검증한 것은 M으로 표기한다.

**문서 규칙**: 변경 없는 문서를 다시 쓰지 않는다(부분 편집만). 에이전트 보고는 변경 사항·경로·ID 중심으로 짧게 쓰고 지시서·보고 전문을 다시 붙이지 않는다. 평가 정본은 `PROGRESS.md`이고 `docs/tasks/<ID>.md`에는 `구현 보고`와 평가 위치 한 줄만 둔다. `init_check --parser`는 파서·변환 코드가 바뀐 작업 직후와 T12에서만 돌린다.

보호 대상(어느 역할도 임의 변경 금지): `PRD.md`의 요구사항 본문, `docs/PRD.pdf`, `flow_reader.pdf`, `samples/sample-11p.answer.json`, `samples/source/manuscript.json`, `spike/out/`, 검증된 Docling 설정(DEC-001·014·019~021). 바꾸려면 새 검증과 `docs/DECISION.md` 기록, 사용자 확인이 먼저다.

## 병렬 구현

| 서브에이전트 | 담당 |
|---|---|
| `generator-frontend` | `frontend/` 코드와 관련 프런트엔드 테스트 |
| `generator-backend` | `backend/` 코드와 관련 백엔드 테스트 |

- **배정:** 현재 `in_progress` 작업 하나에서 변경이 필요한 역할만 호출한다. 두 영역이 맞닿으면 호출 전에 기존 설계나 Planner 지시서로 API 요청·응답과 오류 계약을 확인한다. 공용 E2E 파일과 스크립트는 파일별 담당을 한 명으로 정한다. 각 요청에 같은 작업 ID, 담당 파일·완료 조건, 공유 계약과 필요한 선행 작업을 전달한다.
- **실행:** 서로 독립적인 구현은 결과를 기다리지 않고 두 자식 세션을 시작한다. 선행 결과가 필요한 부분은 보류하고 해당 결과를 받은 뒤 이어 간다. 양쪽이 합쳐져야 하는 실제 서버·브라우저 확인은 구현이 모두 끝난 뒤 지정한 Generator 하나가 수행한다.
- **취합:** Orchestrator는 모든 담당 결과와 통합 확인을 받은 뒤 `docs/tasks/<ID>.md`에 `## 구현 보고`를 한 번 기록한다. 결정·교훈·변경이 필요한 실행 명령도 공용 문서에 직접 반영한다. 구현에 앞서 기록·승인이 필요한 결정은 먼저 처리한다. 구현이 완료되면 Generator 보고를 전달하지 않고 Evaluator를 호출한다. FAIL 재작업은 영향받는 Generator만 다시 부르고 같은 작업 ID를 유지한다. task-pipeline 사용 시 구현 보고와 평가 라운드는 workflow 반환 후 메인 세션이 한 번에 기록한다(DEC-120).

## 병렬 평가

| 서브에이전트 | 담당 |
|---|---|
| `evaluator-static` | 변경 범위·보호 파일·DEC, `init_check`, 구성된 타입 검사·린트·빌드. 파서 재현을 포함한 `init_check --parser`는 기존 조건에 해당할 때만 실행 |
| `evaluator-unit` | pytest 빠른 회귀와 Vitest. 필요한 백엔드 `real` 테스트 |
| `evaluator-e2e` | 관련 실제 서버·브라우저 검증, 정답표·변환 로그, 해당 실행·운영 검증 |

- **실행:** Generator가 끝난 뒤 검증 세 역할을 각각 새 자식 세션으로 시작한다. 앞선 평가가 끝날 때까지 기다리지 말고 나머지도 시작한다. 모든 담당 결과를 받은 뒤에만 취합한다. 승인 대기 등으로 멈춘 자식은 같은 단계에서 이어 간다. task-pipeline이 세 역할을 병렬 시작·합류·취합하며 최초 호출에는 작업 ID만 넣는다.
- **격리:** 실제 앱 서버와 포트 8000·5173(필요한 시연 검증의 4173 포함)은 E2E만 사용한다. 새 증거 파일은 `docs/evidence/<작업ID>/<static|unit|e2e>/`에 나눠 둔다. 기존 테스트가 정한 증거 위치는 해당 테스트를 맡은 역할만 사용한다.
- **단독 실행:** 동시 실행의 영향을 받는 성능 측정은 병렬 작업이 끝난 뒤 해당 역할에 단독으로 맡긴다. 다른 역할의 빌드 산출물이 필요한 검증도 선행 결과가 확보된 뒤 실행한다. 첫 보고에는 보류한 항목과 이유를 명시한다.
- **취합·기록:** Orchestrator만 `docs/PROGRESS.md`의 "평가 기록 (Evaluator)"에 세 보고를 한 라운드로 합쳐 기록한다. 각 완료 조건과 필요한 R 증거를 대조해 하나라도 FAIL이면 전체 FAIL, FAIL 없이 의무 항목이 미실행·누락(자식 오류 포함)이면 해당 항목을 NOT TESTED로 기록하고 전체 PARTIAL로 판정한다. 모든 완료 조건이 PASS일 때만 전체 PASS다. 같은 검증의 판정이 서로 다르면 PASS로 확정하지 말고 해당 역할에 재확인을 요청한다. 필요한 `docs/tasks/<작업ID>.md` 평가 포인터, `docs/QUALITY.md` 결과, `docs/COMPOUND.md` FAIL 기록도 Orchestrator가 보고 내용을 바탕으로 남긴다.
- **재검증:** FAIL 항목과 영향받을 수 있는 회귀 검증만 담당 역할에 다시 맡긴다. 실행하지 않은 이전 PASS는 변경 영향이 없다는 근거와 이전 라운드 증거가 있을 때만 유지한다. 부분 보완 실행은 같은 라운드에 합치며, 실패 횟수는 역할 수가 아니라 전체 FAIL 라운드 수로 센다.

# Rules

개발 규칙
- **WIP=1**: `docs/PROGRESS.md`에서 `in_progress`는 한 번에 하나. 완료 전 다른 작업 착수는 Harness의 ‘사람 확인 대기 전환’ 조건에서만 허용한다.
- 작업 시작·종료 시 `PROGRESS.md`를 갱신한다.
- 모든 Must는 `PLAN.md`의 작업과 `QUALITY.md`의 검증 ID에 연결되어 있어야 한다. 연결 없는 기능 추가 금지.
- 불필요한 기능·과도한 아키텍처 금지 (DB, 큐, 인증, 배포 구성 등 없음). PRD의 후속 구상은 구현하지 않는다.
- PRD와 충돌하거나 애매하면 임의로 판단하지 말고 `DECISION.md`에 기록하고, 가장 엄격한 해석을 따른다.

의사결정 기록 규칙 (PRD 작성자는 다른 교육생이다. 이 문서가 PRD 보완 요청서가 된다)
- 이 프로젝트는 다른 교육생이 쓴 PRD를 기반으로 한다. **PRD를 수정하지 않는다.** 모호·누락·충돌은 임의로 정하고 끝내지 말고 `docs/DECISION.md`에 기록한다.
- **기록 대상**: PRD에 없는 기능·요구사항 / 여러 가지로 해석되는 요구사항 / 서로 충돌하는 요구사항 / 누락된 예외 처리·사용자 행동 / 개발자·Claude Code가 임의로 정한 기능·구현 방식 / 기술적 제약으로 바꾼 요구사항 / PRD 작성자 확인이 필요한 사항. 단순 코드 오류·일반 디버깅은 기록하지 않는다.
- **형식**: `DEC-nnn`(다음 번호를 이어서) 항목마다 Related Requirement · Issue · Options · Decision · Reason · Impact · Status 7개를 모두 쓴다. Status는 `확인 대기` / `승인` / `수정 필요`. `승인`은 사람이 명시적으로 승인한 것만(괄호에 승인자·일자). 목록 표와 부록 B(PRD 작성자 답변표)도 함께 갱신한다.
- **진행**: 진행에 필요하면 합리적 가정으로 **임시 구현**하고 기록한다. **핵심 기능·보안·비용에 중대한 영향을 주는 사항은 임의로 확정하지 않는다** — 임시안과 위험을 적고 사용자에게 올린다.
- **시점**: 결정을 내린 작업 안에서. 작업을 `done`으로 바꾸기 전에 그 작업에서 생긴 결정이 모두 기록되어 있어야 한다 (Orchestrator가 확인). Claude Code가 임의로 판단한 사항도 기록한다.
- **보고**: 작업 완료 보고에 이번에 새로 생긴 `확인 대기` 항목을 ID와 한 줄로 알린다.
- `scripts/init_check.py`가 DECISION.md의 형식(필드 누락·Status 값·목록과 본문 일치·ID 중복)을 점검한다.
- 외부 LLM API를 호출하지 않는다. 누락된 내용을 생성해 채우지 않는다.

변환 규칙
- **전체 PDF 선변환 금지.** 첫 구간은 1–5쪽만 실제 변환한다. 다음은 사용자가 "다음 구간 읽기"를 눌렀을 때만 6–10쪽, 마지막은 11쪽.
- 파일 열기·총 쪽수 조회(`open`)는 변환이 아니다. 별도 이벤트로 센다.
- 같은 세션 되읽기·북마크 저장·목록 열기·설정 변경·원본 왕복은 추가 변환 0회.

검증 규칙
- **Real과 Mock을 구분한다.** 제품 인수는 실제 샘플 PDF + 실제 파서 + 실제 브라우저(R)만 인정. Mock(M)은 통과해도 인수 증거가 아니며, `done` 조건이 아니다.
- 11쪽 예제 PDF(`samples/sample-11p.pdf`)와 독립 정답표(`samples/sample-11p.answer.json`)가 있다(T01 완료). 정답표는 **파서 실행 전에 작성**하고, 파서 출력으로 정답표를 고치지 않는다.
- 합격 판정은 정답표 대조와 파서 로그(요청 범위·실제 처리 쪽·캐시 적중)로 한다. 화면이 맞아 보이는 것은 증거가 아니다.
- 390px 세로 화면 본문 가로 넘침 0px. 24px·2.0배 등 모든 글꼴·크기·줄 간격 조합에서 잘림·겹침 없음. 360px·실기기는 별도 기록, 수행하지 않았으면 "미수행"으로 쓴다.
- 시연·검증에는 자체 제작했거나 사용 권한이 있는 PDF만 쓴다. 로그에는 문서 ID와 처리 쪽수만 남기고 PDF 원문은 담지 않는다.
- 상태(준비 중·완료·실패)는 색이 아닌 글자로 표시하고 선택한 언어로 보조기기에 알린다. 언어 전환은 UI 문구에만 적용하고 PDF 본문은 원문 그대로.
- 테스트가 실패하거나 단계를 건너뛰었다면 그대로 보고한다.
