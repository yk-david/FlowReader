# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-11 T22 done·T25 재개. 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T25 (in_progress)
- 대기: T17 `blocked`(사람 확인 2건, T28 뒤 재개)
- 목표: 2026-12-14(월) 오후까지 PRD-R2 완료·배포. 남은 순서 T25 마무리 → T23 → T24 → T26 → T27 → T28 (PRD-R2 §3, SPEC §12)

## 마지막으로 한 일
- T22 라운드 2 재검증(static·unit·e2e) 전체 PASS → `done`. e2e 161 passed, Vitest 153, pytest not real 80. DESIGN.md·DR-03 상태(1단계 적용됨)·SPEC §2·§5·§11.3·§12 갱신, COMPOUND C-06 재발 기록.
- T25 재개: 라운드 4 FAIL(K12 DEC 누락 → DEC-187) → 라운드 5 PARTIAL. K2·K12·K9(b) PASS, K9(a) PR 미리보기 비밀번호 화면만 남음(누적 FAIL 2).

## 바로 다음 할 일
1. T25 K9(a): `chore/t22-done` PR 미리보기에서 evaluator-e2e가 `/api/session` `authRequired:true`·비밀번호 화면 확인 → PASS면 `done`.
2. T23(DR-03 2단계: 몰입형 읽기·하단 독·바텀시트) 착수 — 새 브랜치 + PR 미리보기로 디자인 검토.

## 열린 PR·브랜치
- `chore/t22-done`(T22 done 기록) PR. 병합된 옛 브랜치(`feat/t22-header-open`·`fix/t25-runner`·`chore/session-handoff`·`chore/session-end-records`·`docs/prd-r2-handoff`)는 지워도 된다.

## 사용자에게 받을 것
- `chore/t22-done` push·PR 승인(K9(a) 미리보기용), 확인 대기 DEC 목록(DECISION.md 부록 B, T22분 DEC-178~184 포함)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600): 새 기기에서 `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P`
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
