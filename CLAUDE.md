# 플로우 리더 (FlowReader)

FlowReader — 모바일 기술 PDF 리더 (NVIDIA AI Agent Bootcamp 개인 프로젝트). 요구사항은 1차 원본 v1.2를 옮긴 [PRD.md](PRD.md)와 2차 [docs/PRD-R2.md](docs/PRD-R2.md) §3(R2-001~012)을 기준으로 읽는다. 문구나 시안을 원문과 대조할 때는 보관본 `docs/PRD.pdf`를 확인한다. **PRD는 수정하지 않고, 요구사항을 임의로 줄이지 않는다.** 현재 작업과 구현 상태는 `docs/PROGRESS.md`를 기준으로 확인한다.

이 파일은 사용자와 Claude 사이의 일반 원칙과 문서 지도만 담는다. 절차·실행 명령·규칙 세부는 아래에서 import하는 `docs/HARNESS.md`가 정본이다.

## 개요

- 목적: 휴대폰을 세로로 든 채 두 단 기술 PDF의 문단과 그림을 한 열로 읽고, 그림 출처로 원본 쪽을 왕복한다.
- 핵심 가치: 읽은 만큼만 변환(첫 1–5쪽, 버튼 1회에 6–10쪽. 현재 구간을 70% 읽으면 바로 다음 한 구간까지만 서버가 미리 준비, R3-013·DEC-377), 같은 세션 되읽기는 재변환 0회.
- 대상: 대중교통에서 기술서·강의 PDF를 복습하는 학습자 (한 손, 세로, 짧게).
- 범위 (Must 9개 — 모두 작업·테스트와 연결되어 있음): FR-001 PDF 가져오기와 원본 확인 · FR-002 모바일 한 열 읽기 · FR-003 구간 변환과 세션 캐시 · FR-004 문단 북마크 · UI-001 테마 · UI-002 한국어/영어 UI · UI-003 글꼴 · UI-004 글자 크기(16–24px, 기본 18) · UI-005 줄 간격(1.4–2.0, 기본 1.6)
- 2차(R2, PRD-R2 §3): 본문 검색(R2-001)·이전 PDF 다시 열기(R2-002)·Railway 배포(R2-003)·DR-03~06 화면 개편·그림 라이트박스·순서 무관 구간·홈 화면 웹앱. 배포 예외(DEC-145·146): Railway 서비스 1개, 공유 비밀번호 1개, 읽는 동안만 서버 임시 보관(마지막 접근 30분 뒤 삭제). DB·큐·계정·영구 볼륨은 없음. 조건부: R2-009 음성 읽기, R2-010 DOCX·TXT·MD.
- 입력 형식: 텍스트층이 있는 PDF. 조건부(PDF·북마크 검증 후 시간이 남을 때만): TXT → Markdown.
- 범위 밖(1차 기준, 2차에서 R2-001·002·010으로 일부 바뀜): 영속 이어읽기, 오프라인, 자동 선처리(3차 예외: 바로 다음 한 구간 미리 준비 R3-013, DEC-377), 광고·크레딧, OCR, 고급 표·수식, 본문 검색, EPUB·DOCX·DOC, 계정·서버 저장, 다섯 UI 설정 외 개인 설정.
- 기술: React · TypeScript · Vite · PDF.js / Python 3.11 · FastAPI / 파서 Docling 2.157.0 / pytest · vitest · Playwright(시스템 Chrome) / 배포 Railway(`Dockerfile`, `docs/DEPLOY.md`). 세부와 실행 명령은 HARNESS §8.

## 핵심 규칙

- 보호 대상(어느 역할도 임의 변경 금지): `PRD.md` 요구사항 본문, `docs/PRD.pdf`, `flow_reader.pdf`, `samples/sample-11p.answer.json`, `samples/source/manuscript.json`, `spike/out/`, 검증된 Docling 설정(DEC-001·014·019~021). 바꾸려면 새 검증·DEC·사용자 확인이 먼저다.
- 작업은 Generator → Evaluator, **WIP=1**. Generator는 지시서 `docs/tasks/<ID>.md`(범위·완료 조건 정본)를 읽고, Planner는 새 작업·추가 설계 때 PLAN 목차 항목과 지시서를 만든다(HARNESS §2, DEC-255). 같은 작업에서 전체 판정이 3회 FAIL이면 멈추고 사용자에게 보고한다. 모든 완료 조건이 PASS일 때, PASS 이후에만 `done`.
- PRD와 충돌하거나 애매하면 임의로 판단하지 말고 `DECISION.md`에 기록하고, 가장 엄격한 해석을 따른다. 핵심 기능·보안·비용에 중대한 영향을 주는 사항은 임의로 확정하지 않는다(기록 규칙 세부는 HARNESS §10).
- 모든 Must는 `PLAN.md`의 작업과 `QUALITY.md`의 검증 ID에 연결되어 있어야 한다. 불필요한 기능·과도한 아키텍처 금지.
- **전체 PDF 선변환 금지.** 같은 세션 되읽기·북마크·설정 변경·원본 왕복은 추가 변환 0회.
- **Real과 Mock을 구분한다.** 제품 인수는 R만 인정한다. 정답표는 파서 출력으로 고치지 않는다.
- 외부 LLM API를 호출하지 않는다. 누락된 내용을 생성해 채우지 않는다.
- 테스트가 실패하거나 단계를 건너뛰었다면 그대로 보고한다.
- 작업 상태가 바뀌면 작업 지도(`docs/taskmap.html`)를 다시 만든다(HARNESS §7).

## 문서 지도

| 문서 | 내용 |
|---|---|
| [PRD.md](PRD.md) | 요구사항 기준 문서 (v1.2 Markdown 전사본) |
| `docs/PRD.pdf`, `flow_reader.pdf` | 원본 대조용 보관본 (바이트 동일) |
| [docs/SPEC.md](docs/SPEC.md) | 사용자 흐름별 동작, 구현·검증 상태 및 시안과의 차이 |
| `docs/ARCHITECTURE.md` | 시스템 구조, 데이터 모델, API 계약, 구간 규칙 |
| `docs/PLAN.md` | 작업 목차: 순서·선행·연결 ID·지시서 링크, Must↔작업↔검증 추적 |
| `docs/QUALITY.md` | FR/UI/비기능 검증 기준, Real/Mock 구분, 결과 기록 |
| `docs/PROGRESS.md` | 작업 상태 (WIP=1) |
| `docs/COMPOUND.md` | 교훈 모음. **Generator는 모든 개발 시작 전 먼저 읽는다(필수).** 평가에서 확인한 문제·원인에 Generator가 해결·규칙을 채움. 15개 상한 |
| `docs/DECISION.md` | 의사결정 기록(DEC-nnn): PRD의 모호·누락·충돌, 임의 결정, PRD 작성자 확인 요청. 형식은 문서 0절 |
| `docs/design/` | 디자인 기준과 라운드. [`DESIGN.md`](docs/design/DESIGN.md)는 `main`에 구현된 디자인의 단일 기준, `rounds/DR-NN-*.md`는 디자이너가 넘긴 라운드 명세. 외부 디자이너 진입점은 [`docs/design/README.md`](docs/design/README.md) |
| `docs/product/` | 제품(PO) 문서: 차수별 PRD 정본(`PRD3.md`부터)과 PRD 작성용 라운드(`rounds/round-NN-*.md`). 진입점 [`docs/product/README.md`](docs/product/README.md). 1차 `PRD.md`·2차 `docs/PRD-R2.md`는 현재 위치 유지 |
| `docs/HARNESS.md`, `.claude/agents/`, `.claude/workflows/task-pipeline.js` | 하네스 절차(CLAUDE.md가 import), 전문 6역할 정의, Generator→Evaluator 루프 workflow |
| `docs/tasks/` | 작업별 지시서(범위·완료 조건 정본)·구현 보고·평가 결과 (Planner가 생성) |
| `docs/PRD-R2.md` | 2차 요구사항 정본(R2-nnn). SPEC §12·PLAN·지시서와 같은 ID로 맞춘다 |
| `docs/DEPLOY.md`, `e2e_deployed/` | Railway 배포·운영 절차, 배포본 확인 테스트(`FLOWREADER_BASE_URL`·`FLOWREADER_PASSWORD`) |
| `docs/DEMO.md` | 1차 로컬 시연·터널 체험 행사 절차(배포본 시연은 DEPLOY.md) |
| `docs/HANDOFF.md` | 세션 인수인계 요약(이 파일이 import, 정본은 PROGRESS) |
| `docs/DECISION_SUMMARY.md` | 1차 제출용 DECISION 요약, 2026-12-10·DEC-109까지 고정 |
| `docs/taskmap.html` | PLAN·PROGRESS에서 생성한 작업·상태·선행·검증 연결 지도 (`scripts/build_taskmap.py`) |
| `scripts/` | 루트 `init.sh --check`(macOS·WSL2 시작 점검, 읽기 전용), `init_check.py`·`init.ps1`(초기 상태 점검, 읽기 전용), `baseline.sha256`(보호 대상 해시 기준점), `parser_repro.py` |
| `samples/` | 검증 입력: 11쪽 2단 샘플 PDF(가상 본문), 독립 정답표, 보조·오류 입력. `samples/README.md` 참고 |

## Harness

메인 Claude Code 세션이 곧 **Orchestrator**다(별도 orchestrator 에이전트·`--agent` 시작 없음, OpenCode 퇴역 DEC-121). 사용자와 대화하고, 설계·구현·평가를 위임하고, 상태를 최종 확정한다. 코드를 직접 짜지 않는다(소규모 환경 확인 제외). 평소에는 제약 없이 일하고, 작업(T-ID)을 진행할 때는 아래 import된 절차를 따른다. 전문 6역할과 task-pipeline 실행 동의(DEC-119·127)는 HARNESS §1·§6.

@docs/HARNESS.md

## 세션 이어 하기

어느 기기에서든 세션의 **첫 응답**에서 아래 인수인계(`docs/HANDOFF.md`) 기준으로 현재 작업·마지막으로 한 일·바로 다음 할 일·사용자에게 받을 것을 한 단락으로 먼저 말한다. 세부는 `docs/PROGRESS.md`를 정본으로 확인한다.

@docs/HANDOFF.md
