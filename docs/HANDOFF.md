# 인수인계 (세션 이어 하기)

마지막 갱신: 2027-01-01(맥미니), T42 라운드 1 PARTIAL(FAIL 0, 사람 확인·미리보기 몫만 남음). 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T42 `in_progress`
- 대기: 없음 (T17 `done` 2026-12-14, DEC-257)
- 목표: 3차 재조정 범위([PRD3 §11](product/PRD3.md#rescope)) 구현 — R3-012 미리 깨우기(T53) → R3-013 다음 구간 서버 미리 준비(T54) → R3-003(T40) → R3-004(T42) → R3-007(T44) → DR-08(T55) → G2(T45) → G5(T51), T39는 G1 마감 기록. 기기 내 변환·전송 동의·구간 전송은 보류(T41·T43·T46·T47)

## 마지막으로 한 일
- 2027-01-01(맥미니): T42 구현 1 재개·완료 — 초안 결함 8건 수정, 새 e2e 24건·Vitest 34건, 전체 e2e 379 통과·6 실패(T53 알림 단언, 고친 뒤 그 파일 10 통과), DEC-456~467 확인 대기. 라운드 1 PARTIAL: FAIL 0, 전체 e2e 385 통과, C3·C13(PO)·C10 배포본 몫만 NOT TESTED.
- 2026-12-31(WSL2): T42 착수(DEC-279·455 승인) → 서버 몫 끝남(제품 코드 변경 0, 테스트 4개) → 화면 몫 작성 도중 세션 종료. 서비스 워커·안내 화면은 작성됨, 타입 검사와 기존 Vitest 390 통과, 새 e2e는 1건(C1·C4)만 통과 확인. 새 Vitest·DEC 초안·나머지 e2e 없음. **미완성이라 병합 금지.**
- 2026-12-31(WSL2): 라운드 2(C6 PASS) → P5를 서버까지 고치기로 함(DEC-449~453 승인) → 구현 2(wf_55336a15-090) 완료: C15 수정 전 실패·수정 뒤 추가 변환 0(Generator 확인), DEC-454 확인 대기. 라운드 3에서 C1~C13·C15~C20 PASS, 라운드 4 C14 FAIL(문장 4곳) → 라운드 5 PASS → T40 `done`(누적 FAIL 2) → PR #51 병합(8fb131e), 운영 배포 확인(새 화면 파일·서버 200·잠금 유지, 운영에서 읽기 시험은 안 함). 메모리 부족으로 workflow를 멈추고 파일별·상한 3GB로 마무리(HARNESS §8).
- 2026-12-31(WSL2): DEC-381·388·445 승인 → T40 착수 → 구현 1(wf_b1ad8596-210) → 라운드 1(wf_35cfb21f-ff8) FAIL: C6만, C1~C5·C7~C13 PASS(전체 e2e 359 통과), C14 대기. 다시 연 문서의 칩 재변환은 고쳐짐(C13 PASS). P5는 남음(실측).
- 2026-12-31(WSL2): PO가 PR #50 미리보기 환경에서 iPhone Safari로 읽음(12분 54초, 한 구간 11분 52초) → 준비 3/3, 재업로드 0, 서버 시간 17~26ms, Railway $0.22 → $0.24 → 라운드 9 C7 PASS → T54 `done` → PR #50 병합(415697a), 운영 배포 확인(서버 200·잠금 유지, 운영에서 읽기 시험은 안 함).
- 2026-12-29(WSL2): T54 재작업 1(C14 PASS) → 라운드 2 FAIL(C12) → 라운드 3(wf_0b1d9b36-ff9) FAIL: C12 `QUALITY.md` 46행이 옛 규칙 → 사용자 승인으로 문장 정리 → 라운드 4(static 단독) FAIL: 어긋나는 문장 0건, 고친 `QUALITY.md` 106·109행이 기준을 약하게 만듦 → DEC-443(판정 범위, 승인) → 라운드 5 FAIL: 108단위 중 3건 → 7문장 수정 → 라운드 6 FAIL: H1·H2 2건 → DEC-074·444 승인, 문장 8개 추가 → 라운드 7 FAIL: 조건 누락(I1·I2) → 누적 7회 → 라운드 8 C12·C13 PASS. 전체 e2e 351 통과, C6 PASS(60·120초 준비 10/10, 표시 대기 중앙값 13.4·18.0ms), `real`·`--parser` PASS.
- 2026-12-28(WSL2): T54 착수 → 구현 1(wf_54866621-695) 완료, DEC-433~442(확인 대기) → 라운드 1(wf_ba22c5eb-b09) FAIL: C14(깨워 두기 조회 중복, 코드)·C12(문서 문장, 고침·재검증 전). 사용자가 세션을 끝내 e2e 평가는 보고 전에 중단. 전체 e2e 350 통과·1 실패(T25 보관 만료, 기준선과 같은 실패·단독 통과, 메모리 부족 의심).
- 2026-12-25~26(맥미니): T53 C8 Railway 실측 2.351배로 미달 → 단계별 시간 측정(A단계)·원인 측정 3회(계산만 33.2초 > 한도 26.2초) → 사용자가 미달을 기록하고 진행하기로 결정(DEC-430) → 라운드 5(C7 1.170배, 로컬 e2e 90 PASS) → `done`. DEC-418~430 승인. PR #47·#49 병합(main 9a7278b), 운영 배포 성공. DEC-431(읽는 동안 서버 깨워 두기) 승인.
- 2026-12-23(맥미니): PR #46 병합, T53 착수(DEC-383·384·391 승인) → 구현 1 STOPPED_PLANNER(C7 배율 MPS 1.90) → DEC-404(C7은 CPU·스레드 4로 판정, 승인) → 재개(wf_9e237b5a-55a) 구현·통합 확인 완료(전체 e2e 326 통과, Generator 확인) → STOPPED_DEC → 라운드 1(wf_d2607b5f-511) PARTIAL, C8만 남음(C7 1.162배 PASS) → PR #47. DEC-392~403·405~408 확인 대기. 2026-12-24: DEC-385·386·387·389 승인, 디자이너 답변 PR #48 → DR-07(보완 포함, DEC-409)·DR-08(DEC-410) 채택, Planner가 T42·T44 갱신·T55 신규·DEC-411~417(승인).
- 2026-12-23(클라우드 세션): 사용자 결정 — 기기 내 변환 보류·round-03 3차 채택(DEC-376), 미리 준비 기본 켜짐(DEC-377), T38 미수행 수용 `done`(DEC-379), 남은 범위 R3-012·013·003·004·007(DEC-380). PRD3 §11(K42~K47)·SPEC §13.7 추가, Planner가 T39~T51 재정의·T53·T54 신규·DEC-381~389(확인 대기). 코드 변경 0. 구현은 Claude Code task-pipeline으로(사용자).
- 2026-12-18(맥미니): 사용자 결정으로 T38 실측을 iPhone Safari·홈 화면 웹앱(int8·fp32)만으로 줄임 — 15분 회차·여러 날(DEC-362, Railway 깨운 직후 3·준비됨 5), iPhone nomodel·맥·WSL2·웹앱 Railway 미수행(DEC-363·364·365·367), Safari Railway 계측은 북마클릿(DEC-368, 맥 불필요), C7 운영 규칙 DEC-366 승인, 가져오기 DEC-369 승인. Planner가 T38 지시서 갱신 절(G1~G9, C2~C12, 15회차)·PLAN 연결 갱신.
- 그 이전 이력은 `docs/PROGRESS.md` 변경 기록 참고.

## 바로 다음 할 일
1. T42 커밋·푸시·PR 승인을 받고, 미리보기에서 C10 배포본 몫과 PO의 iPhone 확인(C3·C13)을 한다. 운영 배포 전에 PDF.js 글꼴 라이선스를 확인한다(DEC-457).
2. 휴대폰에서 T40 다시 열기를 확인하면 기록한다(필수 아님). T53 원자료 `docs/evidence/T53/deployed/`는 맥미니에만 있다.
3. 새 기기·세션은 먼저 `git fetch`로 원격과 비교한 뒤 이 파일을 믿는다.

## 열린 PR·브랜치
- 열린 PR 없음. PR #51까지 병합됨(main 8fb131e). `feat/t42-offline`(T42 라운드 1 PARTIAL·FAIL 0, PR 없음). `docs/t38-prep`은 main에 포함됨.

## 사용자에게 받을 것
- T18분 DEC-258·259·261·262, DEC-235(T33 헤더 값), DEC-226~230, 확인 대기 DEC 목록(DECISION.md 부록 B: T25분 DEC-164~176, T22분 DEC-178~184, T23분 DEC-188~192, T24분 DEC-193~196, T29분 DEC-198~200, T54분 DEC-433~442, T40분 DEC-446~448·454, T42분 DEC-456~467)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600, 이 Mac에 2026-12-13 생성): 새 기기에서는 별도 터미널에서 bash `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` / zsh `read -s "P?password: " && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` (Claude Code `!` 실행은 입력을 받지 못함)
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거, T18 라운드 1은 맥미니, K11은 WSL2에 있음). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- WSL2·맥미니 둘 다: `bench/r3/node_modules`·`web/vendor`·`models/`(Git 제외). `docs/evidence/T35~T36`·T37 라운드 1은 WSL2, T37 라운드 2·3·T52·`diag-captions`는 맥미니. 다른 기기는 위 1의 준비 명령으로 다시 만든다.
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
