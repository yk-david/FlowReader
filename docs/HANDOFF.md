# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-12 T23 라운드 1 PARTIAL. 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T23 (in_progress)
- 대기: T17 `blocked`(사람 확인 2건, T28 뒤 재개)
- 목표: 2026-12-14(월) 오후까지 PRD-R2 완료·배포. 남은 순서 T23(진행 중) → T24 → T26 → T27 → T28 (PRD-R2 §3, SPEC §12)

## 마지막으로 한 일
- T23 구현(커밋 fb996f0) + 라운드 1 PARTIAL: FAIL 0, K1~K20 PASS(e2e 178, Vitest 175), K21 PO 디자인 검토만 남음. DEC-188~192(확인 대기).
- T22 라운드 2 재검증(static·unit·e2e) 전체 PASS → `done`. e2e 161 passed, Vitest 153, pytest not real 80. DESIGN.md·DR-03 상태(1단계 적용됨)·SPEC §2·§5·§11.3·§12 갱신, COMPOUND C-06 재발 기록.
- T25 `done`: 라운드 4 FAIL(K12 DEC 누락 → DEC-187) → 라운드 5·6. K2(Deploy Logs 모델 다운로드 0)·K12·K9(b)(사용자 운영 화면 확인)·K9(a)(PR #16 미리보기 비밀번호 화면) PASS, 누적 FAIL 2.

## 바로 다음 할 일
1. PO 디자인 검토(K21): T23 PR 미리보기에서 DR-03 §10 4~8·10번. 볼 점: 미니 배지가 본문 일부를 가림, 토스트가 시트를 2.4초 덮음, 독 숨김 이동 +12px(DEC-189), 영어 독 칸 폭, `doc-info` 머리줄 유지 여부.
2. PASS면 T23 `done` → DESIGN.md·DR-03 상태·SPEC §11.2·§11.3 갱신 → T24.

## 열린 PR·브랜치
- T23 PR(`feat/t23-immersive-reader`), 디자인 검토 대기. PR #16까지 모두 병합됨. 병합된 옛 브랜치는 지워도 된다.

## 사용자에게 받을 것
- T23 PO 디자인 검토(K21, PR 미리보기), 확인 대기 DEC 목록(DECISION.md 부록 B: T25분 DEC-164~176, T22분 DEC-178~184)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600): 새 기기에서 `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P`
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
