# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-11 세션 종료. 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T22 (in_progress)
- 대기: T25 `blocked`(DEC-177, 남은 판정 K2 이미지 크기 미표시뿐), T17 `blocked`(사람 확인 2건, T28 뒤 재개)
- 목표: 2026-12-14(월) 오후까지 PRD-R2 완료·배포. 순서 T25 → T22 → T23 → T24 → T26 → T27 → T28 (PRD-R2 §3, SPEC §12)

## 마지막으로 한 일
- T25 Railway 배포 완료: 운영 `https://flowreader-production.up.railway.app`(공유 비밀번호, 30분 보관, 서버 재우기, 사용량 알림 $5·한도 $10). 라운드 3 PARTIAL(FAIL 0).
- T22(DR-03 1단계) 구현 + 라운드 1 FAIL(K11 기록 누락 → 보완 완료) + 재작업 2(영어 탭 `Open`·`1-column`·`Original`, DEC-185). PO 디자인 검토 PASS(재확인 포함).
- PR #12·#13·#14 모두 병합(사용자). `main` = 운영 배포.
- 다른 기기 이어 하기 셋업: 이 파일 자동 로드, init_check 경고(DEC-186).

## 바로 다음 할 일
1. T22 라운드 2 자동 재검증: evaluator-static(K11·K13 기록 보완) + evaluator-e2e(세그먼트 한 줄·회귀). PASS면 T22 `done`(디자인 검토는 이미 PASS).
2. T25: K2 이미지 크기는 Railway에 표시되지 않음 → "미표시"로 확정할지 사용자 확인 후 `done`.
3. T23(DR-03 2단계: 몰입형 읽기·하단 독·바텀시트) 착수 — 새 브랜치 + PR 미리보기로 디자인 검토.

## 열린 PR·브랜치
- 열린 PR: 이 세션 종료 기록 PR 하나(`chore/session-end-records`). 병합된 브랜치 `feat/t22-header-open`·`fix/t25-runner`·`chore/session-handoff`는 지워도 된다.

## 사용자에게 받을 것
- T25 K2 "미표시" 확정 여부, 확인 대기 DEC 목록(DECISION.md 부록 B)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600): 새 기기에서 `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P`
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- Linux에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173`
