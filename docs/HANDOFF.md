# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-14 T27 라운드 5 PARTIAL(FAIL 0), PO 실기기 확인 대기. 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T27 (in_progress)
- 대기: T17 `blocked`(사람 확인 2건, T28 뒤 재개)
- 목표: 2026-12-14(월) 오후까지 PRD-R2 완료·배포. 남은 순서 T27 재개(PO 확인) → T28 (PRD-R2 §3, SPEC §12)

## 마지막으로 한 일
- T33(R2-012 보완, 정적 캐시 헤더): 구현(e2e 310) → 라운드 1 PASS(pr-30 헤더 확인) → `done`. DEC-241 확인 대기.
- T27(R2-001·008): 구현(e2e 310) → 라운드 1 FAIL 0(pr-29 배포본 재현 PASS) → `blocked`(PO 확인 대기). DEC-236~240 확인 대기.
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
1. PO가 pr-29 실기기에서 K14(시트 스크롤 번짐 없음·남은 화면 항목)·DEC-159·237 답 → T27 `done`(누적 FAIL 2, 한 번 더 FAIL이면 멈춤).
2. PR #29(T27) → #30(T33) 순서로 병합 → T28(목표 2026-12-14 오후).

## 열린 PR·브랜치
- PR #27까지 병합됨. PR #29(`feat/t27-search-segments`, T27 blocked), PR #30(`feat/t33-cache-headers`, #29 위, T33 done). PR #24까지 병합됨. PR #21까지 모두 병합됨. PR #19까지 모두 병합됨. 병합된 옛 브랜치는 지워도 된다.

## 사용자에게 받을 것
- DEC-235(T33 헤더 값), DEC-226~230, 확인 대기 DEC 목록(DECISION.md 부록 B: T25분 DEC-164~176, T22분 DEC-178~184, T23분 DEC-188~192, T24분 DEC-193~196, T29분 DEC-198~200)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600, 이 Mac에 2026-12-13 생성): 새 기기에서는 별도 터미널에서 bash `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` / zsh `read -s "P?password: " && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` (Claude Code `!` 실행은 입력을 받지 못함)
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
