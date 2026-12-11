# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-11 T22·T25 done. 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: 없음
- 대기: T17 `blocked`(사람 확인 2건, T28 뒤 재개)
- 목표: 2026-12-14(월) 오후까지 PRD-R2 완료·배포. 남은 순서 T23 → T24 → T26 → T27 → T28 (PRD-R2 §3, SPEC §12)

## 마지막으로 한 일
- T22 라운드 2 재검증(static·unit·e2e) 전체 PASS → `done`. e2e 161 passed, Vitest 153, pytest not real 80. DESIGN.md·DR-03 상태(1단계 적용됨)·SPEC §2·§5·§11.3·§12 갱신, COMPOUND C-06 재발 기록.
- T25 `done`: 라운드 4 FAIL(K12 DEC 누락 → DEC-187) → 라운드 5·6. K2(Deploy Logs 모델 다운로드 0)·K12·K9(b)(사용자 운영 화면 확인)·K9(a)(PR #16 미리보기 비밀번호 화면) PASS, 누적 FAIL 2.

## 바로 다음 할 일
1. PR #16 병합(사용자). 미리보기 환경도 사용량이 드니 오래 열어 두지 않는다.
2. T23(DR-03 2단계: 몰입형 읽기·하단 독·바텀시트) 착수 — 새 브랜치 + PR 미리보기로 디자인 검토. 기존 `읽기 설정` 버튼과 `원본 N쪽 보기` 겹침(운영 관찰)을 함께 확인.

## 열린 PR·브랜치
- PR #16 `chore/t22-done`(T22·T25 done 기록), 병합 대기. 병합된 옛 브랜치(`feat/t22-header-open`·`fix/t25-runner`·`chore/session-handoff`·`chore/session-end-records`·`docs/prd-r2-handoff`)는 지워도 된다.

## 사용자에게 받을 것
- PR #16 병합, T23 착수 지시, 확인 대기 DEC 목록(DECISION.md 부록 B: T25분 DEC-164~176, T22분 DEC-178~184)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600): 새 기기에서 `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P`
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
