# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-15 T18 `done`(WSL2 기기). 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: 없음 (직전 작업 2026-12-15 `done`, 누적 FAIL 0)
- 대기: 없음 (T17 `done` 2026-12-14, DEC-257)
- 목표: PRD-R2 필수 요구사항 완료·배포됨(2026-12-14), T18 완료(2026-12-15). 남은 것은 조건부 R2-009·010

## 마지막으로 한 일
- 2026-12-15(WSL2): T18 라운드 2 재검증 K11 PASS → `done`. 이 세션은 처음에 fetch를 하지 않아 T18을 중복 구현했다. 그 결과는 채택하지 않았고 로컬 `backup/t18-wsl2-dup`(push 안 함)과 `docs/evidence/T18/_dup-e09ae4c/`에 남겼다. 필요 없으면 지워도 된다.
- 2026-12-14 저녁(맥미니): T18 처음부터 구현(843c78c, DEC-262 확인 대기) → 라운드 1 PARTIAL: K1~K10·K12~K16 PASS(K12 macOS 실측은 이 맥미니에서 evaluator-e2e), K11 WSL2 NOT TESTED. WSL2 `wip/t18-init-sh`는 쓰지 않음(버려도 됨).
- 2026-12-14 오후: T28 `done`(운영 42 passed, 로컬 e2e 316/0, K5·K8 iPhone), T27(Mac 미수행 수용 DEC-253)·T30·T32 재개 수정 `done`, T34 PLAN 목차화 `done`(PR #34), T17 미수행 수용 `done`(DEC-257), T18 착수·Planner 지시서 갱신(DEC-258~261, DEC-260 승인)·HARNESS 대기 규칙 보완. 정리: T20 패치 삭제, 병합 브랜치 10개 삭제.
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

## 바로 다음 할 일
1. `docs/t17-close`(T17 종결 + T18)를 PR 하나로 올림 → 사용자 병합.
2. 그다음 조건부 R2-009·010(시간이 남으면).
3. 새 기기·세션은 먼저 `git fetch`로 원격과 비교한 뒤 이 파일을 믿는다.

## 열린 PR·브랜치
- 브랜치 `docs/t17-close`(T17 종결 + T18 `done`, push 전 커밋 있음·PR 전): PR 하나로 올린다(사용자 2026-12-14). PR #34까지 병합됨.

## 사용자에게 받을 것
- T18분 DEC-258·259·261·262, DEC-235(T33 헤더 값), DEC-226~230, 확인 대기 DEC 목록(DECISION.md 부록 B: T25분 DEC-164~176, T22분 DEC-178~184, T23분 DEC-188~192, T24분 DEC-193~196, T29분 DEC-198~200)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600, 이 Mac에 2026-12-13 생성): 새 기기에서는 별도 터미널에서 bash `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` / zsh `read -s "P?password: " && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` (Claude Code `!` 실행은 입력을 받지 못함)
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거, T18 라운드 1은 맥미니, K11은 WSL2에 있음). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
