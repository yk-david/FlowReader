# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-17(WSL2, 세션 종료), T38 라운드 3 PARTIAL(FAIL 0, 누적 2): WSL2 자동 검증 끝, 실측(Railway·iPhone·맥) 대기. 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T38 `in_progress` (2026-12-17 WSL2 착수, 브랜치 `t38-measure`, 라운드 3 PARTIAL·FAIL 0, 누적 FAIL 2, 남은 것은 실측 몫)
- 대기: 없음 (T17 `done` 2026-12-14, DEC-257)
- 목표: 3차 PRD(`docs/product/PRD3.md`, R3-001~011) 구현. SPEC §13(PR #38), G0 DEC-263~271(PR #39), T35~T37·T52 `done`, T38 `in_progress`, T39~T51 `todo`

## 마지막으로 한 일
- 2026-12-17(WSL2): T38 라운드 3(평가만, wf_f9cad250-6c4) — C8 PASS, C5 FAIL 원인 해결(집계 몫 PASS, iPhone·맥 전송량 NOT TESTED), 회귀 모두 PASS. workflow CONFLICT는 범위 차이라 PARTIAL로 확정.
- 2026-12-17(WSL2): T38 평가만 재개(wf_e2c15eea-144) → 라운드 2 FAIL: C8 지속 실행 기록 전송량 누락, C5 실패 회차를 K8 충족·미달로 셈. C4는 WSL2 부분 고쳐졌으나 실제 숨김·iPhone·맥 NOT TESTED. 같은 실행에서 재작업 2 → STOPPED_DEC(DEC-359 첫 실전 동작) → DEC-360·361.
- 2026-12-17(WSL2): 하네스 변경 DEC-359 승인 — Generator 응답에 필수 `dec_drafts`, 있으면(또는 응답 무효면) 평가 전 `STOPPED_DEC`, 재개는 `verify_only`·매번 사용자 확인. task-pipeline.js·Generator 정의 2개·HARNESS §6·COMPOUND C-06 수정, 가짜 에이전트 7경로 모의 실행 확인.
- 2026-12-17(WSL2): T38 task-pipeline 구현 1 → 라운드 1 FAIL(C4 지속 실행 5분 미검사, C5 K8 모델 제외, C8 evidencePath 없음, 의사결정 기록) → 메인 세션 DEC-333~348 기록. WSL2 Chrome 기기 경로 일부 실측(int8 first 약 4초). Railway 호출 0. cloudflared `bench/r3/tools/`.
- 2026-12-17(WSL2): `git fetch`로 맥미니 작업(T37·T52 `done`, PR #43·#44) 확인 → 사용자 결정 DEC-331(Railway 계획 승인·깨운 직후 25회 전부)·DEC-332(cloudflared는 WSL2 `bench/r3/tools/`에 직접 받기, 맥 필요 항목 대기) → T38 착수.
- 2026-12-16 밤(맥미니): T52 `done` — 어댑터 캡션 수정 뒤 두 모델 경로 11쪽 76/76·캡션 3/3, T35 캡션 n/n·재현율 99.9~100%, 통과 INT8 1·FP32 2. 남은 미달(영어 순서쌍 93~96%, 그림 좌표 비율 1.0~1.6%, 생성 의심 3)은 엔진·미확정. 라운드 1 FAIL(C9 README 수치, C11 DEC → 324~330) → 재작업 1 → 라운드 2 PASS.
- 2026-12-16 저녁(맥미니): bench/r3 설치(Git 제외), Chrome 하드웨어 WebGPU(apple/metal-3) 확인 → T37 라운드 2 FAIL(C2 비교표 원본 쪽·미지원 누락, 누적 1) → 재작업 1(score.py `_cell_doc_extra`, DEC-319) → 라운드 3 CONFLICT(static 담당 밖 표기) → 전체 PASS → `done`. C5 하드웨어 FP32 17/17 webgpu·약 23초, 모델 경로 품질은 여전히 K1·K2 미달(11쪽 70/76·캡션 0/3). COMPOUND C-20(C-14 정리).
- 2026-12-16(WSL2): T37 승인 뒤 재개 1·2 → 라운드 1 PARTIAL. ORT 1.30.0·pdfjs-dist 6.5.438·Heron 모델(스냅샷 df257987d1fc) 설치. INT8 CPU 11쪽 68/76·캡션 0/3, T35 순서쌍 94~100%(완전 통과 0, 3개 판정 보류), FP32 SwiftShader 11쪽 INT8과 같은 블록(DEC-316). C2·C4·C5 NOT TESTED(맥미니). DEC-297~301·316 승인, 302~315·317·318 확인 대기. 커밋 3c72356.
- 2026-12-16(WSL2): T36 `done` — `bench/r3/`(서버 Docling 기준선·채점·docling.rs-wasm 2.100.1 벤치 페이지). WASM 모델 없는 경로 11쪽 1/76·그림 0/3(제목·그림 없음), 서버 en-a 94.8%. DEC-285·290 승인, DEC-286~289·291~296 확인 대기. RULES §3 동률 규칙 수정(DEC-290).
- 2026-12-16(WSL2): T35 `done` — `samples/r3/` 시험 PDF 6개·14구간·사전 정답·RULES.md(파서 실행 0, e8d2c6b). 라운드 1·2 FAIL(규칙 결정 DEC 미기록) → DEC-282·283 승인, DEC-284 확인 대기 → 라운드 3 PASS. DEC-272·275·281 승인.
- 2026-12-16(WSL2): PRD3를 SPEC §13으로 옮김(PR #38) → G0 해석 7건·시험 환경 사용자 결정 DEC-263~271(PR #39) → Planner가 T35~T51 지시서·PLAN·DEC-272~280 작성, 메인 세션이 PROGRESS 행·QUALITY §3b(Q-R3 24개)·SPEC 작업 열·작업 지도 갱신(브랜치 `docs/r3-plan`).
- 2026-12-14 오후: T28 `done`(운영 42 passed, 로컬 e2e 316/0, K5·K8 iPhone), T27(Mac 미수행 수용 DEC-253)·T30·T32 재개 수정 `done`, T34 PLAN 목차화 `done`(PR #34), T17 미수행 수용 `done`(DEC-257), T18 착수·Planner 지시서 갱신(DEC-258~261, DEC-260 승인)·HARNESS 대기 규칙 보완. 정리: T20 패치 삭제, 병합 브랜치 10개 삭제.
- T28 라운드 1 FAIL(누적 1): 운영 K1~K4·K6·K7 PASS, static·unit PASS, 로컬 e2e 20 failed(10은 T27 재작업 2 ab1ffbf 스크롤 잠금이 Linux Chrome에서 폭 1px 축소 추정, 9는 환경 추정, 1은 T15 증거 파일 없음). 이 기기에 uv Python 3.11 venv·npm ci 설치.

## 바로 다음 할 일
1. T38 실측: Railway 데스크톱(깨운 직후 25회, 절전 끄기, 사용자 확인)·iPhone 기기 경로(PO, 1~2시간 어림, 터널 하나로 끝내기, MEASURE.md §2·§4)·iPhone Railway 경로와 맥(DEC-332 대기) → 원자료로 평가만 재개. DEC-352 일반화 확인. 그 뒤 Railway(깨운 직후 25회, 절전 끄기)·iPhone(PO, 터널) 실측. 맥 항목 대기.
2. 그다음 T39 G1 판정(T52 품질 값 사용). 서브에이전트 모델·effort 고정 여부(사용자 검토 중, HARNESS §1 변경·DEC 필요).
3. 새 기기·세션은 먼저 `git fetch`로 원격과 비교한 뒤 이 파일을 믿는다.

## 열린 PR·브랜치
- `t38-measure`(T38 진행, `docs/t38-prep`에서 분기, **push 안 됨 — 로컬 WSL2에만 커밋 8개**, 다른 기기에서 이어 하려면 먼저 push). `docs/t38-prep`은 인계 커밋만(push됨·PR 전, 이 브랜치에 포함). PR #44까지 병합됨(main ed97367).

## 사용자에게 받을 것
- T18분 DEC-258·259·261·262, DEC-235(T33 헤더 값), DEC-226~230, 확인 대기 DEC 목록(DECISION.md 부록 B: T25분 DEC-164~176, T22분 DEC-178~184, T23분 DEC-188~192, T24분 DEC-193~196, T29분 DEC-198~200)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600, 이 Mac에 2026-12-13 생성): 새 기기에서는 별도 터미널에서 bash `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` / zsh `read -s "P?password: " && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` (Claude Code `!` 실행은 입력을 받지 못함)
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거, T18 라운드 1은 맥미니, K11은 WSL2에 있음). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- WSL2·맥미니 둘 다: `bench/r3/node_modules`·`web/vendor`·`models/`(Git 제외). `docs/evidence/T35~T36`·T37 라운드 1은 WSL2, T37 라운드 2·3·T52·`diag-captions`는 맥미니. 다른 기기는 위 1의 준비 명령으로 다시 만든다.
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
