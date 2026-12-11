# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-11 세션 종료. 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T22 (in_progress)
- 대기: T25 `blocked`(DEC-177, 남은 판정 K2 이미지 크기 미표시뿐), T17 `blocked`(사람 확인 2건, T28 뒤 재개)
- 목표: 2026-12-14(월) 오후까지 PRD-R2 완료·배포. 순서 T25 → T22 → T23 → T24 → T26 → T27 → T28 (PRD-R2 §3, SPEC §12)

## 마지막으로 한 일
- T25 Railway 배포 완료: 운영 `https://flowreader-production.up.railway.app`(공유 비밀번호, 30분 보관, 서버 재우기, 사용량 알림 $5·한도 $10). 라운드 3 PARTIAL(FAIL 0).
- T22(DR-03 1단계) 구현 + 라운드 1 FAIL(K11 기록 누락 → 보완 완료) + PO 디자인 검토: 1·2·3 PASS, 영어 탭 한 줄 요청 → 재작업 2로 `Open`·`1-column`·`Original`(DEC-185) 반영.
- 다른 기기 이어 하기 셋업: 이 파일 자동 로드, init_check 경고(DEC-186).

## 바로 다음 할 일
1. T22 라운드 2 재검증: evaluator-static(K11·K13 기록 보완 확인) + evaluator-e2e(세그먼트 한 줄·회귀). 그 뒤 사용자에게 PR #13 미리보기(`https://flowreader-flowreader-pr-13.up.railway.app`)에서 영어 탭 한 줄 확인 요청 → 디자인 검토 PASS 기록 → T22 `done`.
2. PR 병합 순서 안내: #12(T25 러너) → #13(T22) → #14(이 인수인계). 병합은 사용자.
3. T25: K2 이미지 크기는 "미표시"로 확정할지 사용자 확인 후 `done`.
4. T23(DR-03 2단계) 착수.

## 열린 PR·브랜치
- #12 `fix/t25-runner`(T25 재작업 1, 러너만) · #13 `feat/t22-header-open`(T22 + T25 기록) · #14 `chore/session-handoff`(base #13)

## 사용자에게 받을 것
- T22 영어 탭 재확인(디자인 검토 4), PR 병합, 확인 대기 DEC 목록(DECISION.md 부록 B)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600): 새 기기에서 `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P`
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- Linux에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173`
