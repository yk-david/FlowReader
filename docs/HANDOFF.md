# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-13 T26 라운드 1 PARTIAL. 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T26 (in_progress)
- 대기: T17 `blocked`(사람 확인 2건, T28 뒤 재개)
- 목표: 2026-12-14(월) 오후까지 PRD-R2 완료·배포. 남은 순서 T26(진행 중) → T32(홈 화면 웹앱) → T27 → T28 → T27 → T28 (PRD-R2 §3, SPEC §12)

## 마지막으로 한 일
- T26 구현 + 라운드 1 PARTIAL: FAIL 0, K1~K10·K12·K13 PASS(e2e 281, Vitest 241), K11 배포본(이 Mac에 비밀번호 파일 없음)·K14 PO 확인 남음. PR #24(미리보기 pr-24). DEC-220~225.
- T31 `done`(DR-06 구간 패널 한 줄 요약): 라운드 1 PASS(e2e 270, Vitest 221) + PO 디자인 검토 PASS(pr-23). DEC-213·215~217 확인 대기.
- T30 `done`(DR-05, R2-011 그림 라이트박스): 라운드 1 FAIL(K18 기록만) → 재작업 1 → 라운드 2 + PO 디자인 검토 PASS(pr-22). 누적 FAIL 1. DESIGN.md·DR-05·SPEC 갱신.
- T29 `done`(DR-04): 라운드 1 K1~K16 PASS(e2e 229, Vitest 187) + PO 디자인 검토 PASS(pr-20). DESIGN.md·DR-04(적용됨)·SPEC 갱신. DEC-198~203(확인 대기). 관찰: iPhone Safari 북마크 이동 1회 무반응(재현 안 됨).
- T24 `done`: 라운드 1 K1~K14 PASS(e2e 190, Vitest 182) + PO 디자인 검토 PASS(pr-18). 발견 4건은 외부 디자이너 DR-04(PR #19)로 해법 → 채택(DEC-197). PR #18·#19 사용자 병합. DEC-193~196(확인 대기).
- T23 `done`: 라운드 1 K1~K20 PASS(e2e 178, Vitest 175) + PO 디자인 검토 PASS(pr-17). DESIGN.md·DR-03·SPEC 갱신. DEC-188~192(확인 대기).
- T22 라운드 2 재검증(static·unit·e2e) 전체 PASS → `done`. e2e 161 passed, Vitest 153, pytest not real 80. DESIGN.md·DR-03 상태(1단계 적용됨)·SPEC §2·§5·§11.3·§12 갱신, COMPOUND C-06 재발 기록.
- T25 `done`: 라운드 4 FAIL(K12 DEC 누락 → DEC-187) → 라운드 5·6. K2(Deploy Logs 모델 다운로드 0)·K12·K9(b)(사용자 운영 화면 확인)·K9(a)(PR #16 미리보기 비밀번호 화면) PASS, 누적 FAIL 2.

## 바로 다음 할 일
1. PR #23 병합(사용자).
2. T26: 사용자가 `~/.flowreader_pw` 만들면 evaluator-e2e K11만 재검증(pr-24) + PO 화면 확인(K14) → `done`.
3. 그 뒤 T32(R2-012 홈 화면 웹앱, `docs/tasks/T32.md`, 아이콘 파란 바탕+흰 책, viewport-fit=cover 결정됨) → T27 → T28.

## 열린 PR·브랜치
- PR #24 `feat/t26-library`(T26 구현·R2-012/T32 정의 기록), 평가 중. PR #23까지 병합됨. PR #21까지 모두 병합됨. PR #19까지 모두 병합됨. 병합된 옛 브랜치는 지워도 된다.

## 사용자에게 받을 것
- `~/.flowreader_pw` 생성(K11), T26 PO 화면 확인, 확인 대기 DEC 목록(DECISION.md 부록 B: T25분 DEC-164~176, T22분 DEC-178~184, T23분 DEC-188~192, T24분 DEC-193~196, T29분 DEC-198~200)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600): 새 기기에서 `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P`
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
