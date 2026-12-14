# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-14 T28 평가 라운드 1 FAIL(K9 로컬 e2e 회귀), 운영 배포본 PASS. 기기 WSL2. 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T32 (in_progress, 재개 1: Vitest t32_k1 시간 초과, DEC-250, 브랜치 `fix/t27-scroll-lock`)
- 대기: T27 `blocked`(Mac 확인), T28 `blocked`(K9 재검증 대기), T17 `blocked`(사람 확인 2건)
- 목표: 2026-12-14(월) 오후까지 PRD-R2 완료·배포. 남은 순서 T28 (PRD-R2 §3, SPEC §12)

## 마지막으로 한 일
- T28 라운드 1 FAIL(누적 1): 운영 K1~K4·K6·K7 PASS, static·unit PASS, 로컬 e2e 20 failed(10은 T27 재작업 2 ab1ffbf 스크롤 잠금이 Linux Chrome에서 폭 1px 축소 추정, 9는 환경 추정, 1은 T15 증거 파일 없음). 이 기기에 uv Python 3.11 venv·npm ci 설치.
- T28: PR #29·#30 병합(main 716b852) 뒤 착수. generator-backend가 `e2e_deployed` 확장(e5c66af), 운영 42 passed·K6 30분 삭제 관찰. DEC-244~246 확인 대기. 평가: unit PASS, static·e2e는 세션 종료로 중단.
- T27 `done`: 라운드 2 FAIL(iOS 입력 확대) → 재작업 1(16px) → 라운드 4 FAIL(시트 스크롤 번짐) → 재작업 2(본문 스크롤 잠금) → 라운드 6 PO 실기기 PASS. 누적 FAIL 2. DEC-159·237 승인, DEC-242·243 확인 대기.
- T33(R2-012 보완, 정적 캐시 헤더): 구현(e2e 310) → 라운드 1 PASS(pr-30 헤더 확인) → `done`. DEC-241 확인 대기.
- T32(R2-012 홈 화면 웹앱): DEC-231·233 승인(안내 상자 밖 아래, T25 단언 최소 수정). 라운드 1 FAIL(새 체크아웃 수집·K2 간헐 RST·배포본 `.dockerignore` 누락·DEC 본문) → 재작업 1(DEC-234 승인) → 라운드 2 FAIL 0(e2e 298, pr-27 배포본 PASS) → 라운드 3 K14 PO 실기기 PASS → `done`. 누적 FAIL 1.
- T26 `done`(R2-002 이전 PDF 다시 열기): 라운드 1(e2e 281) + 라운드 2(K11 운영 주소 PASS, PO 확인 PASS). PR #24 병합됨. DEC-220~225 확인 대기.
- T31 `done`(DR-06 구간 패널 한 줄 요약): 라운드 1 PASS(e2e 270, Vitest 221) + PO 디자인 검토 PASS(pr-23). DEC-213·215~217 확인 대기.
- T30 `done`(DR-05, R2-011 그림 라이트박스): 라운드 1 FAIL(K18 기록만) → 재작업 1 → 라운드 2 + PO 디자인 검토 PASS(pr-22). 누적 FAIL 1. DESIGN.md·DR-05·SPEC 갱신.
- T29 `done`(DR-04): 라운드 1 K1~K16 PASS(e2e 229, Vitest 187) + PO 디자인 검토 PASS(pr-20). DESIGN.md·DR-04(적용됨)·SPEC 갱신. DEC-198~203(확인 대기). 관찰: iPhone Safari 북마크 이동 1회 무반응(재현 안 됨).
- T24 `done`: 라운드 1 K1~K14 PASS(e2e 190, Vitest 182) + PO 디자인 검토 PASS(pr-18). 발견 4건은 외부 디자이너 DR-04(PR #19)로 해법 → 채택(DEC-197). PR #18·#19 사용자 병합. DEC-193~196(확인 대기).
- T23 `done`: 라운드 1 K1~K20 PASS(e2e 178, Vitest 175) + PO 디자인 검토 PASS(pr-17). DESIGN.md·DR-03·SPEC 갱신. DEC-188~192(확인 대기).
- T22 라운드 2 재검증(static·unit·e2e) 전체 PASS → `done`. e2e 161 passed, Vitest 153, pytest not real 80. DESIGN.md·DR-03 상태(1단계 적용됨)·SPEC §2·§5·§11.3·§12 갱신, COMPOUND C-06 재발 기록.
- T25 `done`: 라운드 4 FAIL(K12 DEC 누락 → DEC-187) → 라운드 5·6. K2(Deploy Logs 모델 다운로드 0)·K12·K9(b)(사용자 운영 화면 확인)·K9(a)(PR #16 미리보기 비밀번호 화면) PASS, 누적 FAIL 2.

## 바로 다음 할 일
1. T32 재개 1(Vitest `t32_k1` 시간 초과) → T28 `in_progress`로 K9 재검증(DEC-250). T30 `done`(라운드 3 PASS, 로컬 e2e 316 passed). T15 증거는 이 기기에 복구됨. T27 Mac 확인(또는 미수행 수용 결정)은 T28 `done` 전 필요.
2. 남은 확인: K5 깨운 직후 측정(서버 잠든 뒤 `test_t28_k5_timing.py` 먼저)·누적 비용, K8 iPhone Safari(Android 미수행).
3. 전체 PASS면 T28 `done`(QUALITY 배포본 칸 기록) → T17 재개.
4. T28 `done` 뒤 정리(사용자 승인 2026-12-14): `scripts/T20-claude.patch`·`T20-common.patch`·`T20-apply.md` 삭제(DEC 한 줄), 병합된 원격 브랜치 8개 삭제(chore/t17-workflow-followup, docs/dr03-adopt, docs/product-round-01, docs/round-02-opinion, feat/t27-search-segments, feat/t28-acceptance, feat/t32-webapp, feat/t33-cache-headers). 미병합 `claude/project-thread-pol9qi`는 내용 확인 뒤 판단. PLAN·지시서 중복 정리(사용자 2026-12-14): PLAN 작업 절과 `docs/tasks/<ID>.md` 완료 조건이 두 벌 → ① 원래 의도 복원(지시서는 필요할 때만, 완료 조건은 PLAN) 또는 ② PLAN은 목차·지시서가 정본 중 그때 결정, DEC와 HARNESS·CLAUDE.md·init_check 함께 고침.

## 열린 PR·브랜치
- PR #31(`feat/t28-acceptance`)까지 병합됨. 지금은 `main`에서 작업. PR #24까지 병합됨. PR #21까지 모두 병합됨. PR #19까지 모두 병합됨. 병합된 옛 브랜치는 지워도 된다.

## 사용자에게 받을 것
- DEC-235(T33 헤더 값), DEC-226~230, 확인 대기 DEC 목록(DECISION.md 부록 B: T25분 DEC-164~176, T22분 DEC-178~184, T23분 DEC-188~192, T24분 DEC-193~196, T29분 DEC-198~200)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600, 이 Mac에 2026-12-13 생성): 새 기기에서는 별도 터미널에서 bash `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` / zsh `read -s "P?password: " && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` (Claude Code `!` 실행은 입력을 받지 못함)
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
