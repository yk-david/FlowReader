# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-16 세션 종료, T37 라운드 1 PARTIAL(WSL2 기기). 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T37 `in_progress` (라운드 1 PARTIAL, FAIL 0, 누적 FAIL 0 — 맥미니 하드웨어 GPU 확인 대기)
- 대기: 없음 (T17 `done` 2026-12-14, DEC-257)
- 목표: 3차 PRD(`docs/product/PRD3.md`, R3-001~011) 구현. SPEC §13(PR #38), G0 DEC-263~271(PR #39), T35·T36 `done`, T37 진행 중, T38~T51 `todo`

## 마지막으로 한 일
- 2026-12-16(WSL2): T37 승인 뒤 재개 1·2 → 라운드 1 PARTIAL. ORT 1.30.0·pdfjs-dist 6.5.438·Heron 모델(스냅샷 df257987d1fc) 설치. INT8 CPU 11쪽 68/76·캡션 0/3, T35 순서쌍 94~100%(완전 통과 0, 3개 판정 보류), FP32 SwiftShader 11쪽 INT8과 같은 블록(DEC-316). C2·C4·C5 NOT TESTED(맥미니). DEC-297~301·316 승인, 302~315·317·318 확인 대기. 커밋 3c72356.
- 2026-12-16(WSL2): T36 `done` — `bench/r3/`(서버 Docling 기준선·채점·docling.rs-wasm 2.100.1 벤치 페이지). WASM 모델 없는 경로 11쪽 1/76·그림 0/3(제목·그림 없음), 서버 en-a 94.8%. DEC-285·290 승인, DEC-286~289·291~296 확인 대기. RULES §3 동률 규칙 수정(DEC-290).
- 2026-12-16(WSL2): T35 `done` — `samples/r3/` 시험 PDF 6개·14구간·사전 정답·RULES.md(파서 실행 0, e8d2c6b). 라운드 1·2 FAIL(규칙 결정 DEC 미기록) → DEC-282·283 승인, DEC-284 확인 대기 → 라운드 3 PASS. DEC-272·275·281 승인.
- 2026-12-16(WSL2): PRD3를 SPEC §13으로 옮김(PR #38) → G0 해석 7건·시험 환경 사용자 결정 DEC-263~271(PR #39) → Planner가 T35~T51 지시서·PLAN·DEC-272~280 작성, 메인 세션이 PROGRESS 행·QUALITY §3b(Q-R3 24개)·SPEC 작업 열·작업 지도 갱신(브랜치 `docs/r3-plan`).
- 2026-12-15(WSL2): T18 라운드 2 재검증 K11 PASS → `done`. 이 세션은 처음에 fetch를 하지 않아 T18을 중복 구현했다. 그 결과는 채택하지 않았고 로컬 백업 브랜치와 증거 폴더도 사용자 지시로 지웠다(2026-12-15).
- 2026-12-14 저녁(맥미니): T18 처음부터 구현(843c78c, DEC-262 확인 대기) → 라운드 1 PARTIAL: K1~K10·K12~K16 PASS(K12 macOS 실측은 이 맥미니에서 evaluator-e2e), K11 WSL2 NOT TESTED. WSL2 `wip/t18-init-sh`는 쓰지 않음(버려도 됨).
- 2026-12-14 오후: T28 `done`(운영 42 passed, 로컬 e2e 316/0, K5·K8 iPhone), T27(Mac 미수행 수용 DEC-253)·T30·T32 재개 수정 `done`, T34 PLAN 목차화 `done`(PR #34), T17 미수행 수용 `done`(DEC-257), T18 착수·Planner 지시서 갱신(DEC-258~261, DEC-260 승인)·HARNESS 대기 규칙 보완. 정리: T20 패치 삭제, 병합 브랜치 10개 삭제.
- T28 라운드 1 FAIL(누적 1): 운영 K1~K4·K6·K7 PASS, static·unit PASS, 로컬 e2e 20 failed(10은 T27 재작업 2 ab1ffbf 스크롤 잠금이 Linux Chrome에서 폭 1px 축소 추정, 9는 환경 추정, 1은 T15 증거 파일 없음). 이 기기에 uv Python 3.11 venv·npm ci 설치.
- T28: PR #29·#30 병합(main 716b852) 뒤 착수. generator-backend가 `e2e_deployed` 확장(e5c66af), 운영 42 passed·K6 30분 삭제 관찰. DEC-244~246 확인 대기. 평가: unit PASS, static·e2e는 세션 종료로 중단.
- T27 `done`: 라운드 2 FAIL(iOS 입력 확대) → 재작업 1(16px) → 라운드 4 FAIL(시트 스크롤 번짐) → 재작업 2(본문 스크롤 잠금) → 라운드 6 PO 실기기 PASS. 누적 FAIL 2. DEC-159·237 승인, DEC-242·243 확인 대기.
- T33(R2-012 보완, 정적 캐시 헤더): 구현(e2e 310) → 라운드 1 PASS(pr-30 헤더 확인) → `done`. DEC-241 확인 대기.
- T32(R2-012 홈 화면 웹앱): DEC-231·233 승인(안내 상자 밖 아래, T25 단언 최소 수정). 라운드 1 FAIL(새 체크아웃 수집·K2 간헐 RST·배포본 `.dockerignore` 누락·DEC 본문) → 재작업 1(DEC-234 승인) → 라운드 2 FAIL 0(e2e 298, pr-27 배포본 PASS) → 라운드 3 K14 PO 실기기 PASS → `done`. 누적 FAIL 1.
- T26 `done`(R2-002 이전 PDF 다시 열기): 라운드 1(e2e 281) + 라운드 2(K11 운영 주소 PASS, PO 확인 PASS). PR #24 병합됨. DEC-220~225 확인 대기.

## 바로 다음 할 일
1. T37 남은 항목 결정(사용자): ① 맥미니에서 FP32 하드웨어 WebGPU(C5)·T35 FP32(C2·C4) 실행 후 재평가(기본) ② 미수행 수용 DEC 후 `done`. 맥미니 준비: `git fetch` → `t37-models` → `npm --prefix bench/r3 ci --ignore-scripts --omit=optional && npm --prefix bench/r3 run vendor && node bench/r3/web/tools/fetch-models.mjs` → `run_quality.py --path fp32-webgpu` → score(PROGRESS T37 절).
2. 그다음 T38(실기기·Railway 실측, DEC-269 비용 사전 보고). G1 판정(T39)은 기기 경로 미달 가능성이 커 축소안 검토 예상. T41·T42 전 DEC-278·279, DR-07 디자인 라운드 요청.
3. 새 기기·세션은 먼저 `git fetch`로 원격과 비교한 뒤 이 파일을 믿는다.

## 열린 PR·브랜치
- `t37-models`(T37 진행 중, 커밋 3c72356까지). PR #38~#42 병합됨(main 63df6cc).

## 사용자에게 받을 것
- T18분 DEC-258·259·261·262, DEC-235(T33 헤더 값), DEC-226~230, 확인 대기 DEC 목록(DECISION.md 부록 B: T25분 DEC-164~176, T22분 DEC-178~184, T23분 DEC-188~192, T24분 DEC-193~196, T29분 DEC-198~200)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600, 이 Mac에 2026-12-13 생성): 새 기기에서는 별도 터미널에서 bash `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` / zsh `read -s "P?password: " && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` (Claude Code `!` 실행은 입력을 받지 못함)
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거, T18 라운드 1은 맥미니, K11은 WSL2에 있음). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- WSL2에만: `bench/r3/node_modules`·`web/vendor`·`models/`(약 241 MB, Git 제외), `docs/evidence/T35~T37/`. 다른 기기는 위 1의 준비 명령으로 다시 만든다.
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
