# PROGRESS

규칙: **WIP=1** — `in_progress`는 한 번에 하나. 상태 값: `todo` · `in_progress` · `blocked` · `done`.
`done`은 `PLAN.md`의 완료 조건 전부 충족 + `QUALITY.md`의 연결된 R 검증 통과일 때만. M만 통과하면 `done`으로 올리지 않는다.
작업 시작·종료마다 Orchestrator가 작업 상태 표와 현재 작업 칸을 갱신한다. 착수할 때 `in_progress`로 표시하고, 평가 전체 PASS 이후에만 `done`으로 바꾼다. 병렬 평가 결과는 Orchestrator가 아래 평가 기록에 라운드별로 취합한다 (`CLAUDE.md` Harness 절).

최종 갱신: 2027-01-01 (맥미니, T42 라운드 1 PARTIAL, FAIL 0)

## 현재 작업 (WIP)

- 작업: T42 `in_progress` (2026-12-31 착수, 브랜치 `feat/t42-offline`, PR 없음)
- 마지막 평가: T42 라운드 1 PARTIAL(2027-01-01, FAIL 0). C3·C13·C10 배포본 몫만 NOT TESTED, 나머지 PASS. 직전 작업 T40은 라운드 5에서 전체 PASS → `done`, PR #51 병합 8fb131e, 운영 배포됨
- 누적 전체 FAIL: T42 0
- 남은 항목·확인 주체: C3(실기기 오프라인)·C13(디자인 검토)은 PO가 PR 미리보기에서 확인, C10의 배포본 몫도 미리보기 필요(푸시·PR 승인 따로). 확인 대기 DEC-333~347·351~358·360·361·370~375·382·392~403·405~408·433~442·446~448·454·456~467
- 증거: `docs/evidence/T42/` (구현 1 재개분은 맥미니, 중단 전 것은 WSL2, Git 제외)
- 다음 단계: 커밋·푸시·PR 승인 요청 → 미리보기에서 C10 배포본 몫과 C3·C13(PO) → 전체 PASS면 `done`. 운영 배포 전 글꼴 라이선스 결정(DEC-457)

T18 지시서는 12/10 작성본에 `## 갱신 (2026-12-14, Planner)` 절(G1~G12)이 붙어 있고 그 절이 정본이다. DEC-258~261(DEC-260 승인). Q-NF-HANDOFF-1의 T17 대조 포함(DEC-257·258).

## 작업 상태

| ID | 작업 | 상태 | 연결 검증 | 비고 |
|---|---|---|---|---|
| T00 | 계획 문서 6종 작성 | done | – | 문서 작성만. 앱 구현 없음 |
| T01 | 예제 PDF·독립 정답표 확보 | done | Q-FR001-1, Q-FR002-1, Q-FR003-1 | 가상 본문 자체 제작. 아래 선행 조건 참고 |
| T02 | 환경 설치 + 스파이크 S1 Docling | done | Q-FR003-2, Q-FR002-1 | Docling 채택 (DECISION §5). 정답표 3구간 정확 일치, 처리 쪽 통제 확인 |
| T03 | 스캐폴드·최소 하네스 | done | – | Evaluator 라운드 1 전체 PASS(완료 조건 9개 직접 실행). 인프라라 QUALITY 결과표 미기재. 상세 `docs/tasks/T03.md` |
| T04 | 문서 열기 API·변환 로그 | done | Q-FR001-1/3, Q-FR003-2 | Evaluator 라운드 1 전체 PASS(서버측만 R). 화면·`no_text_layer`·parse 이벤트는 T05·T07 NOT TESTED. 상세 `docs/tasks/T04.md` |
| T04a | e2e 하네스 서버 정상 종료 (T04 후속) | done | – | Evaluator 라운드 1 전체 PASS. 원인 확정(강제 종료로 lifespan 미실행), e2e 연속 실행에서 임시 폴더 불증가. 상세 `docs/tasks/T04a.md` |
| T05 | 구간 변환 API·세션 캐시 | done | Q-FR002-1, Q-FR003-1~4 | Evaluator 라운드 2 전체 PASS(라운드 1 FAIL 2건: 테스트 약화·DEC 누락 → 재작업). 정답표 전수 대조 통과, 서버측만 R(화면은 T07·T09). 상세는 아래 평가 기록 |
| T06 | 앱 셸·i18n·테마·설정 저장 | done | Q-UI001, Q-UI002 | Evaluator 라운드 1 전체 PASS(PLAN 완료 조건 4개 직접 실행). Q-UI001-2·Q-UI002-2의 읽던 위치·준비 구간 유지는 T07 이후 판정(NOT TESTED). 상세는 평가 기록 |
| T07 | 문서 열기 화면·첫 구간 읽기 | done | Q-FR001, Q-FR002-2/3 | Evaluator 라운드 1: PLAN 완료 조건 4개 PASS(독립 스크립트로 정답표 1–5쪽 37블록 DOM 순서 일치 직접 확인), FAIL 0. 연결 ID의 T08·T09·T11·T12 몫은 NOT TESTED. 상세는 평가 기록 |
| T08 | 원본 쪽 보기·왕복 | done | Q-FR001-2, Q-FR002-4 | Evaluator 라운드 1: PLAN 완료 조건 3개 PASS, FAIL 0(독립 스크립트로 4쪽 canvas를 pypdfium2 독립 렌더와 대조: 상관 0.979 vs 다른 쪽 0.38~0.58). Q-UI-CACHE-1은 글꼴·크기·줄 간격이 T11이라 부분. 상세는 평가 기록 |
| T09 | 다음 구간·되읽기 | done | Q-FR003-1~4 | Evaluator 라운드 1: 완료 조건 전부 PASS, FAIL 0. DEC-029(③)·030(①) 임시안으로 구현, Status 확인 대기 유지. 신규 DEC-070·071. Q-FR003-3의 새 서버 프로세스 재현은 T12 NOT TESTED. 상세는 평가 기록 |
| T10 | 문단 북마크 | done | Q-FR004-1~3 | Evaluator 라운드 1: 완료 조건 전부 PASS, FAIL 0. 설정 변경 후 같은 문단은 설정 UI가 T11이라 저장 키 방식 부분 판정. 신규 DEC-072~074. 상세는 평가 기록 |
| T08a | 원본 보기 쪽 이동 `<` `>` (T08 후속, 문단 버튼 유지) | done | Q-FR001-2, Q-FR002-4, Q-UI-CACHE-1 | 사용자 지시(2026-12-10 방향 변경: 진입 버튼 유지, 도구줄 없음). T11보다 먼저. 지시서 `docs/tasks/T08a.md`(미완 수정 정리 포함), DEC-075·076 |
| T11a | 구간 변환 대기 표시 (불확정 막대 + 글자) | done | Q-NF-A11Y-1, Q-UI-CACHE-1, Q-FR003-1~4(회귀) | 사용자 지시(2026-12-10). T11 앞. 지시서 `docs/tasks/T11a.md`, DEC-077~079. 프런트만 |
| T11 | 읽기 설정 3종 | done | Q-UI003~005 | Evaluator 라운드 1: 완료 조건 전부 PASS, FAIL 0(40조합×ko/en×라이트/다크 390px 잘림·겹침 0, 앵커 오차 2px 이하). 신규 DEC-082~085. 360px·실기기는 T12 NOT TESTED. 상세는 평가 기록 |
| T12 | 통합 QA | done | 전체 | Evaluator 라운드 1 전체 PASS, FAIL 0. 느린 검증(real·--parser·전체 e2e 51·새 서버 재현) 직접 실행. 미수행(사유 있음): 실기기·핀치·스크린 리더·reduced-motion 사람 검토. Q-NF-OPS-1 새 터미널 재현은 T13 |
| T14 | 화면 시안 스타일 적용 (T13 앞) | done | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1 (+UI 회귀) | 사용자 지시(2026-12-10, "디자인은 PRD 참고"). 시각 스타일만. 지시서 `docs/tasks/T14.md`, DEC-086~088 |
| T13 | 기능 동결·인계 | done | Q-NF-OPS-1 | Evaluator 라운드 1 FAIL 0. NOT TESTED 2건 해소: 사용자가 직접 연 터미널에서 DEMO.md 시연 완료(막힘 없음, 2026-12-10), Orchestrator가 정상 종료 시 세션 폴더 삭제 직접 확인(CTRL_BREAK, 폴더 제거). 동결 14:10 KST. 신규 DEC-090 |
| T15 | 원본 진입 쪽 단위 정리 + 북마크 토글 정리 (동결 이후 변경) | done | Q-UI-PAGEENTRY-1, Q-UI-BMCOMPACT-1 (+Q-FR001-2, Q-FR002-4, Q-FR004-1~3, Q-UI-CACHE-1 회귀) | 사용자 지시(2026-12-10 실기기 테스트 후). 지시서 `docs/tasks/T15.md`, DEC-091~095. 동결 14:10 이후 변경이므로 완료 때 T13 동결 기록 절에 변경 사유 추가 |

| T16 | 대기 표시 동작 줄이기 보정 + 선택 북마크 (T15 done 뒤 실행) | done | Q-UI-A11Y-MOTION-1, Q-UI-SELBM-1 (+Q-FR003-1~4, Q-FR004-1~3, Q-UI-CACHE-1, Q-NF-A11Y-1 회귀) | 사용자 지시(2026-12-10 실기기 테스트 중). 지시서 `docs/tasks/T16.md`, DEC-096~100. 선택 기반 북마크의 접근성·PRD 인수 영향은 사용자 확인 필요(DEC-097) |
| T17 | 체험 공유 준비 (삭제 안내 문구·업로드 30MB 상한·터널 호스트 허용·행사 절차) | done | Q-UI-NOTICE-1, Q-NF-UPLOAD-1, Q-NF-TUNNEL-1, Q-NF-EVENT-1 (+Q-FR001-1~3, Q-NF-SEC-1, Q-NF-A11Y-1 회귀) | 라운드 4 자동 검증 PASS(누적 FAIL 2). 사람 확인 2건 미수행 수용(2차 배포로 대체, DEC-257) → `done`. Q-NF-HANDOFF-1 T17 대조는 T18로 이동. |
| T18 | 시작 점검과 작업 인계 정리 | done | Q-NF-STARTCHECK-1, Q-NF-HUMAN-WAIT-1, Q-NF-HANDOFF-1 | T17 `done`(2026-12-14) → 착수 가능. Q-NF-HANDOFF-1의 T17 증거 대조 포함(DEC-132→257). `docs/tasks/T18.md`, DEC-111. 실제 macOS·WSL2 검증 필요. |
| T20 | Claude Code 개발 하네스 변환 | done | 작업 지시서의 역할·위임·workflow·기록 검증 | 라운드 9 PASS(누적 FAIL 5). DEC-118~132. Q-NF-HANDOFF-1 T17 대조는 T17 재개로 이동(DEC-132). |
| T21 | 디자인 문서 구조·CLAUDE.md 얇은 층·작업 지도 | done | 지시서 전용 검사(A·B·C) + Q-NF-HANDOFF-1, Q-NF-HUMAN-WAIT-1 회귀 | 라운드 1 PASS. DEC-115·133~136. `docs/tasks/T21.md` |
| T25 | Railway 배포(R2-003) | done | Q-R2-DEPLOY-1, Q-R2-AUTH-1, Q-R2-RETENTION-1, Q-UI-NOTICE-1 | R2 순서 1. `docs/tasks/T25.md`, DEC-145~147·154~157. 라운드 6 PASS(누적 FAIL 2). 사용자 단계 포함 |
| T22 | DR-03 1단계: 52px 머리글 팝오버·문서 열기 | done | DR-03 1단계 완료 조건 + 디자인 검토(PO) | DEC-137·139~142. `docs/tasks/T22.md`. 라운드 2 PASS(누적 FAIL 1), 디자인 검토 PASS |
| T23 | DR-03 2단계: 안 C 몰입형 읽기·하단 독·바텀시트 | done | DR-03 2단계 완료 조건 + 디자인 검토(PO) | DEC-137·139~142. `docs/tasks/T23.md`. 라운드 1 PASS(누적 FAIL 0), 디자인 검토 PASS |
| T24 | DR-03 3단계: 원본 보기 상단 1줄·플로팅 필 | done | DR-03 3단계 완료 조건 + 디자인 검토(PO) | DEC-137·139~142. `docs/tasks/T24.md`. 라운드 1 PASS(누적 FAIL 0), 디자인 검토 PASS |
| T29 | DR-04: 원본 세로 가운데·문서 없는 원본·상태 알림 시각 숨김·미니 배지 경량 칩 | done | DR-04 완료 조건 + 디자인 검토(PO) | DEC-197~200. `docs/tasks/T29.md`. 라운드 1 PASS(누적 FAIL 0), 디자인 검토 PASS |
| T30 | DR-05: 문서 열기 다듬기·본문 그림 라이트박스(R2-005 보완·R2-011) | done | DR-05 완료 조건 + 디자인 검토(PO), Q-R2-LIGHTBOX-1 | DEC-204·205~208. `docs/tasks/T30.md`. T26 앞(사용자 선택 2026-12-12), 한 작업(DEC-205). 라운드 2 PASS(누적 FAIL 1), 디자인 검토 PASS. 2026-12-14 재개 1(DEC-250~252): 라이트박스 잠금 gutter·K12 저장 fetch 캐시 간섭, 라운드 3 PASS → `done` |
| T31 | DR-06: 구간 패널 요청 대기 목록 → 남은 쪽 한 줄 요약(R2-006 보완) | done | DR-06 완료 조건 + 디자인 검토(PO) | DEC-212·213~215. `docs/tasks/T31.md`. T26 앞(사용자 선택 2026-12-12). 선행 T30. 라운드 1 PASS(누적 FAIL 0), 디자인 검토 PASS |
| T26 | 이전 PDF 다시 열기(R2-002) | done | Q-R2-LIB-1~3 | `docs/tasks/T26.md`, DEC-148·158. 선행 T31. 라운드 2 PASS(누적 FAIL 0), PO 화면 확인 PASS |
| T32 | 홈 화면 웹앱(R2-012) | done | Q-R2-PWA-1~3 | `docs/tasks/T32.md`, DEC-218·219·226~234. 선행 T26. 라운드 3 PASS(누적 FAIL 1), PO 실기기 확인 PASS(pr-27). 2026-12-14 재개 1(DEC-250): Vitest `webapp.test.ts` t32_k1 5000ms 시간 초과(Linux 병렬 부하), 라운드 4 PASS → `done` |
| T27 | 본문 검색·순서 무관 구간 로드(R2-001·008) | done | Q-R2-SEG-1, Q-R2-SEARCH-1/2 | `docs/tasks/T27.md`, DEC-149·150·159·236~240·242·243. 라운드 6 PASS(K14 PO), 누적 FAIL 2, PR #29. 2026-12-14 재개(DEC-247): T28 라운드 1 K9 스크롤 잠금 회귀(ab1ffbf), 브랜치 `fix/t27-scroll-lock`. 라운드 7 PARTIAL(FAIL 0, Mac NOT TESTED) → `blocked`(DEC-250) → Mac 미수행 수용(DEC-253, iPhone 실기기 대체) → `done` |
| T33 | 정적 화면 캐시 헤더(R2-012 보완) | done | Q-R2-PWA-4 | `docs/tasks/T33.md`, DEC-235·241. 라운드 1 PASS(누적 FAIL 0), PR #30 |
| T28 | 배포본 최종 인수(R2) | done | Q-R2-ACCEPT-1 | `docs/tasks/T28.md`, DEC-161. 선행 T33(done). 2026-12-14 착수. 라운드 1 FAIL(누적 1) → T27·T30·T32 재개로 원인 수정(DEC-247·250) → 2026-12-14 `in_progress` 복귀, 브랜치 `fix/t27-scroll-lock` 병합·배포 뒤 재검증. 라운드 2 PASS(+K5·K8) → `done` |
| T34 | PLAN 목차화(PLAN·지시서 이중 정의 정리) | done | 지시서 전용 검사(K1~K14) + Q-NF-HANDOFF-1, Q-NF-HUMAN-WAIT-1 회귀 | 사용자 결정 2026-12-14. `docs/tasks/T34.md`, DEC-255·256. 제품 코드 변경 0. 라운드 1 PASS → `done` |
| T35 | R3 시험 PDF 세트와 사전 정답 | done | R3-001·002 (PRD3 K2·K3 입력, DEC-270·275) + 신규 초안 Q-R3-TESTSET-1 | `docs/tasks/T35.md`. 선행: 없음 (R3 첫 작업. G0 결정 DEC-263~271 승인 2026-12-16 뒤). R3(DEC-263·272), Planner 2026-12-16. 라운드 1·2 FAIL(DEC 미기록) → DEC-282~284 → 라운드 3 PASS(누적 FAIL 2) |
| T36 | G1-A 벤치 하네스와 모델 없는 WASM 경로 품질 대조 | done | R3-001 (PRD3 K1~K4, K8·K9, DEC-274) + 신규 초안 Q-R3-G1-QUALITY-1 | `docs/tasks/T36.md`. 선행: T35. R3(DEC-263·272), Planner 2026-12-16. 라운드 1 FAIL(C9·C11) → 라운드 2 PASS(누적 FAIL 1). WASM 모델 없는 경로 11쪽 1/76·그림 0/3 |
| T37 | G1-B 선택 모델 경로(Heron INT8 CPU·FP32 WebGPU) 품질과 실행 확인 | done | R3-001 (PRD3 K1~K4, K6 WebGPU, K8·K9, K10 준비, DEC-273) + Q-R3-G1-QUALITY-1 | `docs/tasks/T37.md`. 선행: T36. R3(DEC-263·272), Planner 2026-12-16 |
| T52 | G1-B2 기기 경로 어댑터 캡션 누락 수정·재채점·남은 미달 진단 | done | R3-001 (PRD3 K1·K2·K4, K9, DEC-320~323) + Q-R3-G1-QUALITY-1 | `docs/tasks/T52.md`. 선행: T37. R3, Planner 2026-12-16(사용자 새 방향). T38 선행을 T52로 변경(DEC-320) |
| T38 | G1-C 실기기 성능·안정성 실측 (기기 경로·Railway) | done | R3-001 (PRD3 K5~K8, DEC-266·269·271·274) + 신규 초안 Q-R3-G1-PERF-1 | `docs/tasks/T38.md`. 선행: T52 (DEC-320). R3(DEC-263·272), Planner 2026-12-16. 라운드 4 PARTIAL(FAIL 0, 누적 FAIL 2) → iPhone·Railway 실측 미수행 수용(DEC-379, 기기 내 변환 보류 DEC-376) → `done` |
| T39 | G1-D G1 마감 기록 (비교표·실패 분석·재현 자료) | todo | R3-001 (PRD3 K10·K11, DEC-266·376·379·382) + Q-R3-G1-REPORT-1(문장 갱신). Q-R3-DEPEND-1은 미적용(DEC-380·382) | `docs/tasks/T39.md`. 선행: T38. R3 재조정(DEC-376·380·381). Planner 2026-12-23 갱신 절이 정본(G1 마감 기록으로 축소, DEC-382 확인 대기). 새 측정·Railway 호출 0 |
| T53 | R3-012 앱을 열 때 서버·변환기 미리 준비 (미리 깨우기) | done | R3-012 (PRD3 K42~K44, K43 표시 문장은 T44, DEC-269·376·378·383·384) + 신규 초안 Q-R3-WARM-1·2, 회귀 Q-FR001-1·3, Q-FR003-2, Q-R2-AUTH-1, Q-NF-SEC-1 | `docs/tasks/T53.md`. 선행: 없음 (DEC-378 확정이 착수 조건, DEC-381). R3 재조정(DEC-376·380·381). 신규(Planner 2026-12-23, DEC-381·383·384·391 승인). 착수 조건: DEC-378 확정, Railway 측정 비용 승인(DEC-269). 라운드 5(누적 FAIL 2): C8 대기 2.351배 > 1.25 미달(사용자 수용, DEC-430), 나머지 충족 → `done` 2026-12-26 |
| T54 | R3-013 다음 한 구간 서버 미리 준비 | done | R3-013, FR-003·R2-008 변경 (PRD3 K45~K47, DEC-269·377·378·385·386·431) + Q-R3-PREFETCH-1(재정의)·신규 초안 Q-R3-PREFETCH-2, Q-FR003-1 문장 변경, 회귀 Q-FR003-1~4, Q-R2-SEG-1, Q-R2-RETENTION-1, Q-NF-SEC-1 | `docs/tasks/T54.md`. 선행: T53 (DEC-378 확정이 착수 조건). R3 재조정(DEC-376·380·381). 신규(Planner 2026-12-23, DEC-385·386 승인 2026-12-24, DEC-431 승인 2026-12-26). 착수 조건: DEC-378 확정. 규칙 문장 변경은 병합과 같은 갱신(DEC-377). 라운드 9 전체 PASS(누적 FAIL 7) → `done` 2026-12-31. 알려진 결함 DEC-444는 T40에서 고침 |
| T40 | R3-003 저장 구간 재사용 (서버 요청 없는 다시 열기) | done | R3-003 (PRD3 K12~K15, DEC-267·388) + 신규 초안 Q-R3-STORE-1, Q-R3-REUSE-1, 회귀 Q-R2-LIB-1~3, Q-FR003-3, Q-FR004-1~3, Q-NF-DATA-1, Q-R2-SEARCH-1·2, Q-R2-SEG-1 | `docs/tasks/T40.md`. 선행: T54. R3 재조정(DEC-376·380·381). Planner 2026-12-23 갱신 절이 정본(엔진별 저장 구조 이전 제외, DEC-388 승인 2026-12-31)이고 갱신 2(DEC-450, 서버 포함)가 일부를 대체 |
| T41 | R3-005 처리 방식 선택·전송 동의·자동 업로드 제거 (보류 DEC-380) | todo | R3-005 보류 (PRD3 K20~K23 미적용). 초안 Q-R3-CONSENT-1, Q-R3-NOSEND-1은 보류 | `docs/tasks/T41.md`. 선행: 없음 (보류 DEC-380, 착수하지 않음). R3 재조정(DEC-376·380·381). **보류(DEC-380), 착수하지 않음** |
| T42 | R3-004 저장 구간 오프라인 읽기 (서비스 워커·자산 준비) | in_progress | R3-004 (PRD3 K16·K18·K19, K32, DEC-279·389) + 신규 초안 Q-R3-OFFLINE-1·2, 회귀 Q-R2-PWA-1~4, Q-R2-AUTH-1, Q-UI-CACHE-1, Q-R3-WARM-1, Q-R3-PREFETCH-1 | `docs/tasks/T42.md`. 선행: T40, DR-07 승인됨 (DEC-276·387·409). R3 재조정(DEC-376·380·381). Planner 2026-12-23 갱신 절이 정본(DEC-389) |
| T43 | R3-002 기기 내 구간 변환 (보류 DEC-376) | todo | R3-002 보류 (PRD3 K1~K9·K17 미적용). 초안 Q-R3-LOCAL-1·2는 보류 | `docs/tasks/T43.md`. 선행: 없음 (보류 DEC-376, 착수하지 않음). R3 재조정(DEC-376·380·381). **보류(DEC-376), 착수하지 않음** |
| T44 | R3-007 전송·보관 안내와 준비 범위·준비 상태 알림 | todo | R3-007 (PRD3 K29~K32, K13·K14 안내 문구, K43 표시 문장, DEC-387·389) + 신규 초안 Q-R3-NOTICE-1, Q-R3-RANGE-1, 회귀 Q-UI-NOTICE-1, Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI005-2, Q-NF-A11Y-1, Q-FR003-1~4(표시) | `docs/tasks/T44.md`. 선행: T42, DR-07 승인됨 (DEC-276·387·409). R3 재조정(DEC-376·380·381). Planner 2026-12-23 갱신 절이 정본(서버 준비·미리 준비 표시 포함, DEC-387·389) |
| T55 | DR-08 한 열 읽기 쪽 구분선 정리 (쪽 머리 원본 버튼 제거) | todo | FR-001·FR-002 (DR-08, DEC-093·410·417) + Q-FR002-4·Q-UI-PAGEENTRY-1 문장 변경 | `docs/tasks/T55.md`. 선행: T44. 신규(Planner 2026-12-24, DEC-417 승인) |
| T45 | G2 핵심 기능 통합 판정 | todo | R3-003·004·007·012·013 (PRD3 K12~K16·K18·K19, K29~K34, K42~K47) + 신규 초안 Q-R3-G2-1, Must 9개·R2 회귀. Q-R3-DEPEND-1은 미적용 | `docs/tasks/T45.md`. 선행: T55, T39. R3 재조정(DEC-376·380·381). Planner 2026-12-23 갱신 절이 정본(범위 K12~K16·K18·K19·K29~K34·K42~K47) |
| T46 | R3-006 요청 구간만 전송·서버 무보관 (G3, 보류 DEC-380) | todo | R3-006 보류 (PRD3 K24~K28 미적용). 초안 Q-R3-SLICE-1, Q-R3-NORETAIN-1, Q-R3-SLICE-PERF-1은 보류 | `docs/tasks/T46.md`. 선행: 없음 (보류 DEC-380, 착수하지 않음). R3 재조정(DEC-376·380·381). **보류(DEC-380), 착수하지 않음** |
| T47 | R3-008 기기 내 다음 구간 미리 읽기 (G4, 보류 DEC-376) | todo | R3-008 보류 (PRD3 K35·K36 미적용). Q-R3-PREFETCH-1은 T54가 재정의해 이어 씀 | `docs/tasks/T47.md`. 선행: 없음 (보류 DEC-376, 착수하지 않음). R3 재조정(DEC-376·380·381). **보류(DEC-376), 착수하지 않음. T54로 대체** |
| T48 | R3-009 기기 내 음성 읽기 (P2, 별도 승인 후 — 보류) | todo | R3-009 (PRD3 K37·K38, K32) + 착수 시 초안 Q-R3-TTS-1 | `docs/tasks/T48.md`. 선행: T45, 사용자 착수 승인(P2). R3(DEC-263·272), Planner 2026-12-16 |
| T49 | R3-010 TXT·기본 Markdown 기기 내 읽기 (P2, 별도 승인 후 — 보류) | todo | R3-010 (PRD3 K39·K40, K32) + 착수 시 초안 Q-R3-TEXT-1 | `docs/tasks/T49.md`. 선행: T45, 사용자 착수 승인(P2). R3(DEC-263·272), Planner 2026-12-16 |
| T50 | R3-011 데스크톱 PDF 드래그 앤 드롭 (P2, 별도 승인 후 — 보류) | todo | R3-011 (PRD3 K41, K32) + 착수 시 초안 Q-R3-DND-1 | `docs/tasks/T50.md`. 선행: T45, 사용자 착수 승인(P2). R3(DEC-263·272), Planner 2026-12-16 |
| T51 | R3 최종 인수 (G5) | todo | R3 확정 범위 R3-003·004·007·012·013과 채택된 P2 (PRD3 K33·K34 + 확정 범위의 K 전체) + 신규 초안 Q-R3-ACCEPT-1, Must 9개·R2 전 항목 회귀 | `docs/tasks/T51.md`. 선행: T45, T48, T49, T50 (P2는 각각 `done` 또는 미착수 DEC. 보류 작업은 DEC-376·380으로 갈음, DEC-381). R3 재조정(DEC-376·380·381). Planner 2026-12-23 갱신 절이 정본(DEC-381) |

## Must 요구사항 상태

| 요구사항 | 구현 | R 검증 | M 검증 |
|---|---|---|---|
| FR-001 | 구현(T04·T07·T08) | PASS (T12, 390px, Q-FR001-1~3) | M은 인수 증거 아님, 별도 판정 없음 |
| FR-002 | 구현(T05·T07) | PASS (T12, 390·360px, Q-FR002-1~4) | - |
| FR-003 | 구현(T05·T09) | PASS (T12, 새 서버 프로세스 재현 포함, Q-FR003-1~4) | 실패 주입 UI는 M |
| FR-004 | 구현(T10) | PASS (T12, 설정 변경·새로고침 후 같은 문단, Q-FR004-1~3) | - |
| UI-001 | 구현(T06) | PASS (T12, Q-UI001-1·2) | - |
| UI-002 | 구현(T06) | PASS (T12, Q-UI002-1·2) | 사전 키 집합 VT |
| UI-003 | 구현(T11) | PASS (T12, Q-UI003-1·2) | - |
| UI-004 | 구현(T11) | PASS (T12, Q-UI004-1·2) | - |
| UI-005 | 구현(T11) | PASS (T12, 390·360px 40조합, Q-UI005-1·2) | - |

## 선행 조건

| 항목 | 상태 | 확인 일시 |
|---|---|---|
| [PRD.md](../PRD.md) | 요구사항 기준 문서 (DEC-112) | 2026-12-10 |
| `docs/PRD.pdf` | 원본 대조용 (루트 `flow_reader.pdf`와 바이트 동일) | 2026-12-09 |
| 11쪽 2단 예제 PDF | 있음 `samples/sample-11p.pdf` (11쪽, 텍스트층, 그림 3) | 2026-12-09 14:45 |
| 독립 정답표 | 있음 `samples/sample-11p.answer.json` (블록 76, 그림쌍 3) | 2026-12-09 14:45 |
| 정답표 작성 시각 < 첫 파서 실행 시각 | 정답표 14:45:31 · 파서는 지금까지 한 번도 실행하지 않음 | 2026-12-09 |
| Docling 설치 | 2.157.0 (`backend/.venv`) | 2026-12-09 |

## 초기 상태 점검 기록 (T03 착수 전 기준점)

점검 도구: `scripts/init_check.py` (읽기 전용, `scripts/init.ps1`로도 실행). 결과: **OK 41 · WARN 2 · FAIL 0 · NOT BUILT 6 · SKIP 0** (`-Parser` 포함 실행, 2026-12-09).

| 영역 | 상태 |
|---|---|
| 진행 중 작업 | 없음 (T08a done, 2026-12-10) |
| 완료 | T00 · T01 · T02 |
| PRD | `flow_reader.pdf` == `docs/PRD.pdf` (바이트 동일) |
| 보호 대상 | 16개 파일 해시가 `scripts/baseline.sha256`과 동일 (PRD·샘플·정답표·원고·`spike/out/`) |
| T01 | 정답표 11쪽·76블록·그림쌍 3, `verify_sample.py` 통과, 정답표 시각 < 첫 파서 출력 시각 |
| T02 | 저장 결과 3구간 정확 일치. **이번 세션 재현**: 1–5쪽 37/37·그림 2/2(9.7초), 11쪽 3/3(5.8초). 6–10쪽은 저장 결과만 확인(재현 안 함) |
| 문서 정합성 | PLAN 작업 13개 ↔ PROGRESS 일치, QUALITY ID 34개·참조 무결, Must 9개 추적 완전, 낡은 서술 3건을 수정함(PLAN 2·ARCHITECTURE §8), 워크플로우 규칙 4종 명시, subagent 3개 구조 확인 |
| Git | `git init` 완료 (`main`, 커밋 없음, 모든 파일 untracked). `.gitignore` 적용 확인(`backend/.venv/`, `spike/install.log` 제외). 커밋 기준점은 아직 없음 → 임시로 `scripts/baseline.sha256` 사용 |

**WARN 2건**
- 커밋이 아직 없어 git 기준점이 없다(저장소는 초기화됨) → 아래 "Git 기준점 준비" 참고. `init_check.py`는 이 상태에서 WARN 없이 "저장소 있음 · 변경 N건 · 커밋 없음"으로 보고한다.
- `backend/.venv`가 시스템 패키지를 공유한다(`include-system-site-packages = true`). fastapi·pytest·reportlab 등은 전역 설치에서 온다 → T03에서 의존성 고정(requirements) 필요. Docling 2.157.0 자체는 venv에 설치되어 있다.

**NOT BUILT (T03 이후, 정상)**: `backend/app`, `backend/tests`, `frontend/`, `frontend/node_modules`, Playwright Chromium 바이너리(패키지만 있음. 시스템 Chrome·Edge는 설치되어 있음), `CLAUDE.md` Run commands(미정).

**점검하지 못한 것 / 한계**: subagent 3개는 파일 구조와 규칙 문구만 확인했고 실제로 호출해 본 적이 없다. 6–10쪽 파서 재현은 하지 않았다. 점검은 이 PC 한 대의 결과다.

**Git 기준점 준비** (사용자가 승인하면 실행 — 아직 하지 않음)
```
git add .          # (git init은 완료됨)
git status          # backend/.venv, __pycache__ 등이 제외됐는지 확인
git commit -m "baseline: PRD, planning docs, samples, parser spike, harness"
```
`.gitignore`가 제외하는 것: `backend/.venv/`, `node_modules/`, `__pycache__/`, `docs/evidence/`, `spike/install.log`. 커밋 대상: PRD 두 파일, `samples/`, `spike/out/`, `.claude/agents/`, `docs/`, `scripts/`.

## T13 기능 동결·시연 인계 (Generator 기록, 2026-12-10)

**기능 동결 시각**: 2026-12-10 14:10 KST (T14 커밋 `c19fe3e` 14:06 이후, 작업 트리 깨끗한 상태에서 T13 문서만 추가). 이후 제품 코드·테스트 변경 없음. 합격 판정은 Evaluator 몫이다.

**재현 명령** (새 PowerShell, 저장소 루트, venv 활성화 없음, 포트 8000·5173 비어 있어야 함. `CLAUDE.md` Run commands와 실제가 같아 그 절은 고치지 않았다)
- 백엔드: `backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000`
- 프런트(최초 1회 `npm --prefix frontend ci`): `npm --prefix frontend run dev`
- 브라우저: `http://127.0.0.1:5173/` (`/api`는 8000으로 프록시)
- 테스트: `backend/.venv/Scripts/python.exe -m pytest backend -m "not real"` · `... -m real` · `npm --prefix frontend test` · `backend/.venv/Scripts/python.exe -m pytest e2e`(서버 자동 기동·종료)
- 시연 절차와 사전 워밍: `docs/DEMO.md`

**로그 위치**: `%TEMP%\flowreader-*\<documentId>\convert.log.jsonl`(서버 정상 종료 시 세션 폴더와 함께 삭제), 실행 중에는 `GET /api/documents/<documentId>/log`. 이벤트 `open`·`segment_request`·`parse`(`processedPages`)·`cache_hit`.

**Q-NF-OPS-1 재현 결과 (Generator가 실제 서버·실제 파서·실제 브라우저로 실행한 기록, 판정은 Evaluator)**: 새 `powershell.exe -NoProfile`(venv 변수 없음 확인)에서 위 두 명령만으로 기동, 백엔드 응답 1.08초·프런트 포함 1.12초. 샘플 `samples/sample-11p.pdf`로 Python Playwright(시스템 Chrome 390x844) 시나리오를 한 번 재현:

| 단계 | 소요 | 로그 증가 |
|---|---|---|
| 열기 + 첫 구간 1–5쪽("총 11쪽", "1–5쪽 준비 완료") | 14.63초(새 서버, 워밍 없음, 모델은 디스크에 있음) | `open`, `segment_request`(1–5), `parse`(1–5, processedPages 1..5) |
| 다음 구간 | 5.02초, "1–10쪽 준비 완료"·"요청 대기: 11쪽" | `segment_request`(6–10), `parse`(6..10) |
| 앞 구간 되읽기(구간 선택 1 → 이동) | 즉시 | `segment_request`(1–5), `cache_hit`(1–5), parse 0 |
| 문단 북마크 추가·목록·이동 | - | 증가 0 |
| 원본 4쪽 왕복("원본 4쪽 (총 11쪽)") | - | 증가 0 |
| 세리프·24px·줄 간격 2.0 | - | 증가 0 |
| 어둡게·English(`data-theme=dark`, `lang=en`, "Pages 1–10 ready") | - | 증가 0 |

전체 이벤트 `open` 1·`segment_request` 3·`parse` 2·`cache_hit` 1, 페이지 오류 0, 11쪽 parse 0. 사전 워밍(3쪽 샘플 선변환) 후 같은 서버에서 `sample-11p.pdf` 첫 구간 5.27초(`cacheHit` false). 측정 환경: 이 PC, 동시 실행 없음, 한 번씩만 측정(C-08, 일반화하지 않음). 서버 정상 종료 확인(`Application shutdown complete`, 종료 0.5초, 강제 종료 없음), 종료 후 8000·5173 리스너 0. `%TEMP%\flowreader-*` 이름 집합은 실행 전후 동일(차이 없음, 기존 6개는 이전 작업 잔여이며 삭제하지 않음).

**커밋 목록** (`git log`, 최신 순)
```
c19fe3e T14: apply PRD mockup styling (palette, cards, fixed header), design e2e and evidence tooling
caa6335 T12: integration QA results, e2e integration tests, Must status update
bb8db13 chore: ignore personal test PDF; init_check skips git-ignored baseline candidates
01842cc T11: reading settings (font, size, line spacing) with anchor keeping
7972c58 T11a: indeterminate waiting indicator for segment requests
5aa797a T08a-T10: next-segment/re-read, paragraph bookmarks, original page prev/next
3c24176 T05-T08: segment API, settings/i18n shell, open+read screen, original-page view
a6de324 fix: store protected files byte-for-byte (.gitattributes -text)
d0903b4 baseline: PRD, planning docs, samples, parser spike, harness, T03-T04a, T05 (pre-evaluation)
```
T13 문서(`docs/DEMO.md`, 이 절, `docs/tasks/T13.md`)는 커밋 전이다.

**최종 검증 결과 요약** (Evaluator 기록 기준, 이 작업에서 다시 돌리지 않음)
- T12 전체 PASS: Must 9개 R 판정(390·360px, 정답표 전수 대조, 새 서버 프로세스 재현, e2e 51·`-m real`·`--parser`). T14 자동 검증 PASS(대비 4.5:1, 40조합 잘림·겹침 0, 머리글 고정 앵커), 모양 일치는 사용자가 스크린샷으로 확인(2026-12-10).
- T13에서 한 것: 위 새 프로세스 시나리오 재현(Q-NF-OPS-1의 "새 터미널" 부분은 새 `powershell.exe -NoProfile` 프로세스로 수행한 것이며 사람이 연 별도 터미널 창은 아니다).

**알려진 한계·미수행**
- 미수행(사유 있음): 실기기, 실제 핀치 확대, 실제 스크린 리더 청취, reduced-motion 정지 줄무늬의 사람 검토. 360px 대비는 측정하지 않음(색 동일).
- 검증 샘플은 가상 본문 PDF 1종(+3쪽 보조)이며 PC 하나의 결과다. 실제 강의 PDF·텍스트층 없는 PDF·고급 표·수식은 범위 밖 또는 미검증.
- 모델이 디스크에 없는 첫 환경은 모델 다운로드로 약 2분 추가(이 PC에서는 측정하지 않음).
- 영속 이어읽기·오프라인·OCR·본문 검색은 범위 밖. 서버 재시작 시 세션 캐시와 문서가 사라진다.
- DEC 현황: DEC-001~090(결번 D-012) 중 승인 7건(사용자 승인 6건, 사용자 제약 1건), 확인 대기 82건(PRD 작성자 확인·사용자 판단 대기). 핵심 기능·보안·비용 표시 항목(DEC-004·028·029·011·027 등)은 `DECISION.md` 1절과 부록 B. 이번 작업의 새 DEC: DEC-090(시연 워밍 절차).


**동결 이후 변경 (T15, 2026-12-10, 사용자 지시, DEC-091~095)**: 실기기 테스트 후 사용자가 문단·제목마다 붙는 "원본 N쪽 보기"가 읽기 흐름을 끊는다고 지시했다. 문단·제목·짝 없는 캡션 버튼을 없애고 각 쪽 머리줄 오른쪽에 쪽 버튼 1개(`data-entry-kind="page"`)로 줄였고, 문단 북마크 토글은 내용 폭 오른쪽 정렬 + 장식 리본 아이콘으로 줄였다(testid·aria·글자 불변). 복귀 앵커는 그림 > 쪽 버튼은 읽던 블록(없으면 쪽 구분) > 쪽 안내는 쪽 구분(DEC-093). 변경 파일: `frontend/src/reader/ReaderView.tsx`, `frontend/src/original/roundtrip.ts`, `frontend/src/styles.css`, `frontend/src/ui/icons.tsx`, 테스트(`e2e/test_original.py`·`test_t08a_paging.py`·`test_t11_reading_settings.py`·`test_t12_integration.py`·`test_t14_design.py`, `frontend/src/app/Roundtrip.test.tsx`·`original/roundtrip.test.ts`, 신규 `e2e/test_t15_page_entry.py`·`frontend/src/reader/ReaderView.test.tsx`), `docs/DEMO.md`. backend·PRD·보호 대상 불변. 새 동결 시각: 2026-12-10 15:18 KST(Evaluator 라운드 1 자동 검증 전부 PASS, 사용자가 폰 실기기에서 문단 간격·쪽 단위 버튼이 좋다고 확인하고 T15 done 처리). 이후 T16(대기 표시 reduced-motion 개선·선택 북마크)이 사용자 지시로 추가되어 동결 기준이 다시 바뀔 예정. 증거: `docs/evidence/T15/`.

**동결 이후 변경 (T16, 2026-12-10, 사용자 지시, DEC-096~102)**: (1) 폰 "동작 줄이기"에서 대기 막대가 정지 줄무늬로 멈춰 보여 "진행 중"인지 알 수 없다는 사용자 지적으로, reduce일 때 막대를 이동 없이 불투명도만 2초 주기로 오가게 했다(`styles.css`). (2) 사용자 결정으로 문단마다 붙는 북마크 버튼을 없애고 본문 글자를 선택하면 하단 막대에 "북마크 추가/해제"가 뜨게 했으며(시작 문단 1건, 제목·캡션 선택은 안내만), 북마크된 문단 앞에는 채운 리본 아이콘 표식(보이는 글자 없음, 접근성 이름 "북마크됨: …", 탭하면 해제)을 둔다. 사용자 결정으로 선택 없이 북마크를 추가하는 경로는 만들지 않았다(접근성 위험은 DEC-097 Impact, PRD 작성자 확인 요청). (3) 쪽 머리 "원본 N쪽 보기" 버튼에 위쪽 선과의 간격 1px(실측)과 옅은 accent 틴트(DEC-102). 변경 파일: `frontend/src/styles.css`, `reader/ReaderView.tsx`, `app/AppShell.tsx`, `settings/ReadingSettings.tsx`(선택적 콜백 1개), `i18n/ko.ts`·`en.ts`(키 3개), 신규 `bookmarks/useSelectionTarget.ts`·`SelectionBar.tsx`, 테스트(`e2e/conftest.py` 선택 헬퍼, `test_t10`·`t11a`·`t12`·`t14`·`t15`, 신규 `e2e/test_t16_selection_bookmark.py`, vitest `Bookmarks.test.tsx`·`ReaderView.test.tsx`·신규 `SelectionBar.test.tsx`), `docs/DEMO.md`. backend·PRD·보호 대상 불변. 새 동결 시각: 2026-12-10 16:19 KST(Evaluator 라운드 1 자동 검증 전부 PASS, FAIL 0). 폰 실기기 확인(깜박임, 선택 막대와 기본 선택 메뉴 겹침, 표식 눈에 띔)은 사용자 지시로 T17 서버 기동 뒤로 미룸 — 그 결과에 따라 동결 기준이 다시 바뀔 수 있다. 증거: `docs/evidence/T16/`.

## 평가 기록 (Evaluator)

규칙: Evaluator가 검증할 때마다 **이 절에** 작업별·라운드별로 기록한다 (상세 근거는 `docs/tasks/<ID>.md`의 `## 평가 결과`, 증거 파일은 `docs/evidence/<ID>/`). 각 판정은 `PASS`(직접 실행해 확인) / `FAIL` / `NOT TESTED`(실행하지 못함·보고만 있음·건너뜀)로 구분한다. Evaluator는 이 절만 쓰며 위의 작업 상태 표는 바꾸지 않는다(상태는 Orchestrator가 전체 PASS 후에 `done`으로 바꾼다).

작업별 형식: `### <ID> · 라운드 N · 전체: PASS | FAIL | PARTIAL` → 완료 조건 표(조건 · 검증 종류 Static/Unit/E2E · 판정 · 근거 한 줄) → 실행한 명령 → FAIL 재현·수정 요구 → NOT TESTED와 이유 → 의사결정 기록 점검 → Orchestrator에게 넘기는 말.

**T01 · T02**: Evaluator 도입 이전에 완료. Orchestrator가 직접 검증(`verify_sample.py`, 저장된 파서 결과, `scripts/init_check.py --parser` 재현)했고 Evaluator의 독립 검증은 받지 않았다. 위의 "초기 상태 점검 기록" 참고.

### T03 · 라운드 1 · 전체: PASS (2026-12-09)

범위: 인프라 스캐폴드(QUALITY 결과표는 채우지 않음). 상세: `docs/tasks/T03.md` 평가 결과, 증거: `docs/evidence/T03/`.

| # | 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|---|
| 1 | 백엔드 `GET /api/health` 200, 응답 키 3개, 모델 로드·변환 없음 | E2E | PASS | 새 PowerShell에서 문서 명령으로 기동, 200, 첫 요청 306ms, 기동 로그에 변환 없음 |
| 2 | 프런트 빈 화면 + `/api` 프록시 | E2E | PASS | :5173 200, `/api/health` 프록시로 같은 JSON |
| 3 | pytest | Unit | PASS | 1 passed, exit 0 |
| 4 | vitest | Unit | PASS | 1 passed, exit 0 |
| 5 | Playwright 스모크 (시스템 Chrome 158, 390px) | E2E | PASS | 1 passed, 가로 넘침 없음 |
| 6 | `CLAUDE.md` Run commands 문서 그대로 재현 | E2E | PASS | 5개 명령을 새 셸에서 그대로 실행 |
| 7 | 의존성 고정 | Static | PASS | requirements 8개 == 설치 버전, `pip check` 이상 없음, lock 파일 존재, 임시 복사본 `npm ci` exit 0 |
| 8 | `init_check` FAIL 0, 보호 대상 16개 해시 불변 | Static | PASS | OK 44 · WARN 1 · FAIL 0 · NOT BUILT 1 · SKIP 1 |
| 9 | 범위 밖 미구현 | Static | PASS | 라우트 `/api/health` 하나, `backend/app/parser/` 없음, docling import 없음, LLM 호출 없음 |

- 실행한 명령: 위 표의 명령 그대로 + `pip list`, `pip check`, `init_check.py`, 임시 복사본 `npm ci`, grep, netstat.
- FAIL: 없음.
- NOT TESTED: `npm run build`(실행 안 함), 기존 venv 불변(파일 시각으로는 확인 안 함, 설치 버전·`pip check`로만 확인).
- 의사결정 기록 점검: 이 평가는 의사결정 기록 점검 규칙 도입 전에 수행됨 → 점검하지 않음(T03에서 생긴 결정 DEC-022~025·035는 기록되어 있음, 사후 확인은 Orchestrator).
- Orchestrator에게: `done` 처리 가능(처리 완료). 후속: `init_check`의 Chromium 점검 기준 갱신 여부 사용자 결정.

### T04 · 라운드 1 · 전체: PASS (2026-12-09)

범위: 문서 열기 API·변환 로그(서버측). 상세: `docs/tasks/T04.md` 평가 결과, 증거: `docs/evidence/T04/`.

| # | 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|---|
| 1-3 | 샘플 업로드 201·totalPages 11·키 4개, 로그 open 1개, 재업로드 같은 id·open 2개, other-3p 3쪽 | E2E | PASS | 실제 uvicorn+curl, id 8a2ca2b63c367a1e / c921a8ebc97130d8 |
| 4 | 비PDF 415 · 손상 422 · 암호화 422, 필드 없음·0바이트 415, 거절 입력 /log 404·폴더 없음 | E2E | PASS | manual.txt |
| 5 | no-text-layer 201·1쪽 | E2E | PASS | 7c448e8a2f115e73 |
| 6 | 로그 키 허용 목록·파일 이름 미포함 | E2E/Unit | PASS | 로그 실물 확인, 매치 0 |
| 7 | 정상 종료 시 세션 폴더 삭제 | E2E/Unit | PASS | graceful.txt: True → False |
| 8 | 경로 조작 404 | E2E | PASS | `..%2F`, ZZZ, 없는 id, 대문자 |
| 9 | 범위(라우트 3개, parser/segments 없음, docling import 없음) | Static | PASS | openapi, grep |
| 10 | 실제 서버 수동 + 강제 종료 한계 기록 | E2E | PASS | 강제 종료 시 폴더 남음 확인 |
| 11 | 회귀 | Unit | PASS | pytest 18, e2e 1, vitest 1, init_check FAIL 0, 해시 16개 불변 |
| 12 | 의존성 | Static | PASS | 고정 == 설치, pip check 이상 없음 |
| 13 | 의사결정 기록 | Static | PASS(경미 지적) | DEC-039~045 형식·Status·표·부록 B 정상 |

- 실행한 명령: pytest backend/e2e, npm test, init_check, pip check/list, uvicorn+curl, taskkill /F, graceful.py, netstat, grep.
- FAIL: 없음.
- NOT TESTED: T07(화면 표시·오류 문구), T05(no_text_layer·parse 이벤트·쪽수 검증), T05·T12(parse 로그 키·샘플 출처), `npm run build`, `--parser`. 서버측 부분만 R이며 Q-FR001-1·Q-FR001-3·Q-FR003-2·Q-NF-SEC-1 전체의 완료가 아니다.
- 의사결정 기록 점검: init_check DECISION 형식 통과. 경미 지적: 500 `internal_error`와 `source.pdf.tmp` 이름이 DEC에 없음(도달 불가 방어 코드·지시서의 os.replace 이행) — DEC-045에 한 줄 추가 권장.
- 알려진 한계: 강제 종료 시 `%TEMP%\flowreader-*`에 원본 PDF가 남음. 이 PC에 flowreader-kbd639zs, -upotcxpm, -1ny8t7iv, -887nbo_h 4개가 남아 있음(삭제 안 함). e2e 하네스 실행마다 빈 폴더가 하나 늘어난다(추정).
- Orchestrator에게: `done` 처리 가능. DEC-039~045는 사용자 확인 대기. e2e 하네스의 임시 폴더 잔존은 T05 이전에 사용자에게 알릴 것.
- **Orchestrator 보완 (done 직전)**: 13번의 "경미 지적"은 `evaluator.md` 기준으로는 FAIL 사유(기록 없는 결정)다. 코드 변경 없이 문서로만 해소했다 — 기록 없던 결정 2건을 `DEC-046`으로 추가하고, DEC-039가 정한 `ARCHITECTURE.md` §5 오류 코드·HTTP 상태 반영이 빠져 있어 함께 반영했다. 보완 후 pytest 18 passed, `init_check` FAIL 0을 직접 확인했다. Evaluator의 재검증(라운드 2)은 하지 않았다(문서만 변경).

### T04a · 라운드 1 · 전체: PASS (2026-12-09)

| 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 1 폴더 수 불증가(2회) | E2E | PASS | run1·run2 모두 `after - before` = 빈 집합(before=after={flowreader-n9qa4fsf}). `docs/evidence/T04a/run1.txt`, `run2.txt` |
| 2 e2e 통과 | E2E | PASS | 두 회 모두 `1 passed`, exit 0 |
| 3 포트·프로세스 정리 | E2E | PASS | 실행 후 8000·5173 LISTENING 0줄, uvicorn/vite 프로세스 0(사전부터 있던 playwright-mcp node는 제외) |
| 4 정상 종료 증거·폴백 미발동 | E2E | PASS | 독립 스크립트 `shutdown_proof.py`: 같은 방식으로 띄운 서버가 실행 중 세션 폴더 `flowreader-gdwlyoob` 생성, `_stop_backend` 후 사라짐(`after-before`=빈 집합), 로그에 `Application shutdown complete.` 원문. 정상 e2e 2회에서 teardown RuntimeError 없음 |
| 4b 폴백이 조용하지 않음 | E2E | PASS | SIGBREAK 무시 프로세스+타임아웃 2초 → `RuntimeError ... force-killed`, 프로세스 종료됨. 로그에 shutdown 줄 없으면 `RuntimeError`(FALLBACK2) |
| 기동 실패 경로 정리 | E2E | PASS | 8000을 응답 안 하는 소켓으로 점유 → `pytest e2e` 62초 후 `server not ready` 오류, 이후 vite/uvicorn 프로세스 0, 5173·8000 LISTEN 0, 폴더 증가 0(`startfail.txt`) |
| 5 회귀 | Unit | PASS | `pytest backend` 18 passed, vitest 1 passed, `pip check` 이상 없음, init_check OK 50/WARN 1/FAIL 0, 보호 대상 16개 동일 |
| 6 범위 | Static | PASS | 변경 파일은 e2e/conftest.py, docs/DECISION.md, docs/tasks/T04a.md(+Orchestrator의 scripts 변경, 아래). backend/app·frontend 변경 없음(T04.md 이후 수정 파일 목록으로 확인) |
| 7 원인 확정 기록 | Static | PASS | 구현 보고에 수정 전 재현(+1 폴더 flowreader-n9qa4fsf)과 수정 후 수치. 재현 전 상태는 내가 직접 재측정하지 못했으나(수정 후 코드만 실행), 수정 후 `after-before` 빈 집합과 독립 스크립트의 폴더 생성·삭제로 원인(lifespan 미실행)을 뒷받침함 |

실행한 명령: `powershell -File docs/evidence/T04a/run_check.ps1`(2회), `backend/.venv/Scripts/python.exe docs/evidence/T04a/shutdown_proof.py`, `.../startfail.py`, `pytest backend`(backend 폴더에서), `npm --prefix frontend test`, `pip check`, `scripts/init_check.py`.

금지 사항 점검: 파서 설정·정답표·원고 변경 없음, 외부 LLM 호출 없음, backend/app·frontend 변경 없음. 참고: Orchestrator가 보고 직전에 `scripts/baseline.sha256` 줄바꿈 CRLF→LF 변환과 `init_check.py` baseline 쓰기 한 줄 LF 변경을 했다(T04a Generator 변경 아님, 위반으로 보지 않음).
의사결정 기록: 타임아웃 30초·폴백 시 실패 처리·로그 파일 사용·비Windows terminate는 DEC-047에 기록됨. 7개 필드 모두 있고 Status `확인 대기`, 목록 표(73행)·부록 B(535행) 반영. 승인으로 표기된 신규 항목 없음. init_check: DECISION 46개(표시 기준)·필드 누락 없음·Status 유효·표↔본문 일치. 누락된 결정 없음.
문서 제어 문자: T04a.md·PROGRESS.md·CLAUDE.md·conftest.py에 0x0C 등 제어 문자 0. DEC-047의 `%TEMP%\flowreader-*` 정상. 단 DECISION.md 465행(기존 DEC, T04a 이전 작성)에 백스페이스(0x08) 1개(`a\b.pdf`의 `\b`)가 있다. T04a 변경이 아니며 후속 정리 대상.
경미 지적: e2e 실행 때 `RuntimeError`가 teardown에서 기동 실패 원 오류를 가릴 수 있음(실제로는 둘 다 pytest에 표시됨). 판정에 영향 없음.
NOT TESTED: 수정 전 conftest 재현(내가 직접 재현하지 않음; 수정 후 증거로 간접 확인). 프런트 `taskkill /T` 트리 정리는 실행 후 5173·vite 프로세스 0으로 확인.
Orchestrator에게: `done` 처리 가능. DEC-047은 사용자 확인 대기. `%TEMP%\flowreader-n9qa4fsf`(수정 전 재현 산물) 정리 필요.

### T05 · 라운드 1 · 전체: FAIL (2026-12-09)

범위: 구간 변환 API·세션 캐시·자산·변환 로그. 증거: `docs/evidence/T05/` (independent_check.py/.txt: 새 uvicorn 8011 + 실제 HTTP 정답표 전수 대조, independent_check2.py/.txt + launcher.py: 새 uvicorn 8012 실제 어댑터 동시 요청·parserVersion 변경·변환 중 업로드). 지시서 '구현 보고'는 마지막에 읽었다. FAIL 사유는 2건(아래 F1·F2)이며 둘 다 제품 동작이 아니라 테스트 약화·기록 누락이다. 제품 동작·정답표 대조는 모두 PASS.

| # | 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|---|
| 1 | [1–5] 빈 캐시: 39블록 전수 일치, 로그 open/segment_request/parse, inputPages 5, processedPages [1..5], blockCount 39, skippedItems 0, parserVersion 일치, 응답 키 7개 | E2E(새 uvicorn) | PASS | independent_check.txt. 블록별 kind·page·readingOrder(구간·문서 전체)·blockId(`:p쪽:b쪽 안 순번`)·공백 제거 text·bbox 범위·칸·그림-캡션 쌍·고유 id 비교, 불일치 0. 65.5초(모델 로드 포함) |
| 2 | [6–10]: 34블록 일치, parse 2건, 합집합 1..10, 11 포함 parse 0 | E2E | PASS | 같은 파일. 20.9초 |
| 3 | [1–5] 재요청: cacheHit true, JSON 동일(cacheHit 제외), cache_hit(1,5) +1, parse 증가 0 | E2E | PASS | 0.017초 |
| 4 | 새 프로세스 재현 + 실제 uvicorn 수동 | E2E | PASS | 평가자가 새 프로세스에서 위 전 과정을 정답표 전수 대조로 수행. (Generator의 수동 실행 값은 근거로 쓰지 않음) |
| 5 | [6–15]→[6–11] 37블록·inputPages 6·processedPages [6..11]·segment_request 원값; [11–15]→[11] 3블록·processedPages [11]; [6–11] 재요청 hit | E2E | PASS | [6–11] 묶음 변환이 정답표와 일치(차이 없음). 요청 로그 start 11,end 15 확인 |
| 6 | 범위 오류 400 `range_invalid` 14가지, 본문 `{"error"}`만, parse 증가 0 | E2E | PASS | (12,16)(0,3)(5,2)(-1,3)(3,-1)("1",3)(1,"3")(1.5,3)(1,3.5)(true,3)(1,true)(null,3)(1,null) + 비JSON·키 누락·배열·{}·빈 본문·문자열. 알 수 없는 문서 404 |
| 7 | 실패 주입 후 재시도 블록 중복 0 (M) | Unit | PASS(M) | unit `-m "not real"` 31 passed 안 `test_q_fr003_4_mock_*`. M 근거만이며 아래 8이 R 보강 |
| 8 | 실제 어댑터 래퍼로 [11] 실패 후 재시도 | Unit/Real(pytest) | PASS | `-m real` 10 passed 안 `test_q_fr003_4_real_fail_then_retry_page_11_no_duplicates`. 단 파서 출력은 세션 공유 메모(실제 어댑터 결과의 사본) |
| 9 | 동시 같은 구간 합치기 (R) | E2E | PASS | independent_check2.txt: 메모 없는 실제 어댑터, 새 서버, 배리어 2스레드 [11]: 200·200, cacheHit [false,true], 블록 동일·정답표 일치, 로그 parse 1·cache_hit 1·segment_request 2. M(5개 동시 1회 호출, 서로 다른 구간 직렬)은 unit 통과 |
| 10 | parserVersion 변경 → miss, 복귀 → hit (R) | E2E | PASS | launcher.py(제품 코드 불변, `segments.parser_version`만 교체)로 실제 서버: 변경 시 cacheHit false·parse 새 parserVersion 기록·블록 정답표 일치, 복귀 시 hit. 문서 격리는 M(unit `test_q_nf_data_1_mock_*`) |
| 11 | no_text_layer 422, Docling 호출 0, noTextPages | E2E | PASS | 실제 서버: no-text-layer.pdf `[1–5]`→`[1–1]` 422, 로그 open/segment_request/parse_failed(code no_text_layer), parse 0. 정상 응답 noTextPages []. 부분 빈 쪽 PDF `noTextPages [2]`는 real pytest 통과 |
| 12 | 자산 | E2E | PASS | p2f0 236x141, p4f0 237x141, p8f0 237x141 image/png·시그니처. p9f9·`..%2Fx`·P2F0·p2f0.png 404 `{"error"}` |
| 13 | 로그 보안 | E2E | PASS | 모든 이벤트 키 ⊆ 13개, event ∈ 5종, 로그에 파일 이름·`flowreader-`·드라이브 경로·`.pdf` 없음. 예외 문자열 비누출은 real/unit pytest(경로 모양 예외) 통과 |
| 14 | 임시 파일 정리 | Unit | PASS | real/unit pytest가 문서 폴더 ⊆ {source.pdf, convert.log.jsonl, assets}를 단언하고 통과. 서버 종료 후 `flowreader-*` 집합 불변 |
| 15 | 전체 선변환 경로 없음(Static) | Static | PASS | `.convert(` 1곳, 인자 `str(seg_pdf)`(구간 임시 PDF). `source.pdf`를 파서에 직접 넘기는 경로 없음. docling import는 `_get_converter`(parse 경로) 안에만. pymupdf_adapter 없음, 외부 HTTP·LLM import 없음. 옵션은 scripts/parser_repro.py와 동일(do_ocr False, generate_picture_images True, start+n-1 환산), docling 2.157.0 |
| 16 | Docling 지연 로드 | Unit | PASS | `test_q_nf_perf_1_real_docling_not_loaded_by_import_health_upload`(서브프로세스) 통과. 서버 기동 직후 health 0.023초 |
| 17 | 일부 구간 오염 없음 | E2E | PASS | 2번 시점 11쪽 parse 0, 이후 [11–15] parse +1 processedPages [11] |
| 18 | 순서 무관성(M) | Unit | PASS(M) | `test_q_fr003_3_mock_any_order_segments_and_final_hit` 통과 |
| 19 | 회귀 | Unit/E2E | PASS | 아래 명령. 단 T04 테스트 재작성 대조 결과 F1이 있음 |
| 20 | 의사결정 기록 | Static | FAIL | F2 |

**T04 테스트 재작성 대조(우선순위 3)**
- 테스트 수: T04 평가의 pytest 18개 = test_convert_log 1 + test_documents 16(파라미터 포함) + test_health 1. 현재 test_documents 16개(이름 목록 동일, 중복 없음), test_convert_log 1, test_health 2(원래 1 + 허용된 서브프로세스 1). 중복·추가 절단 없음.
- `test_q_fr003_2_real_open_event_shape`: 이벤트 1개, 키 4개, event=open·totalPages 11, ts 형식. T04 조건 2(open 1개뿐)를 유지. 약화 아님.
- `test_q_fr003_2_static_scope_and_routes` 갱신: 라우트 5개 정확 일치, 서브프로세스에서 docling·torch 미로드, 최상위 docling·torch import 금지, fitz·pymupdf·httpx·requests·openai·anthropic 등 import 금지, pymupdf_adapter 없음. `import_pages` 금지는 T05 정의상 폐기, `test_q_fr003_2_mock_segment_temp_pdf_has_only_requested_pages`가 대체. 의도 유지. PASS.
- **F1 FAIL**: `test_q_nf_sec_1_real_cleanup_on_shutdown_leaves_no_temp_dir`. T04 조건 7은 "컨텍스트 안에서는 폴더·`source.pdf`·로그 파일이 존재했음을 먼저 확인한다"이고 T04 평가 7번도 "컨텍스트 안 존재 확인"으로 PASS를 줬다. 재작성본은 세션 폴더 `is_dir()`과 업로드 201만 확인하고 문서 폴더·`source.pdf`·`convert.log.jsonl` 존재를 단언하지 않는다. 종료 후 폴더 삭제 단언이 이 세 파일의 존재 없이도 통과하므로, 원래 단언(정리할 내용이 실제로 있었다)이 약화됐다.

### F1·F2 재현과 수정 요구
- **F1** ① 재현: `backend/tests/test_documents.py` 마지막 테스트를 읽는다. 컨텍스트 안에서 `source.pdf`·`convert.log.jsonl` 단언이 없다. ② 원인: 지워진 원문을 기억·요약으로 다시 쓰며 일부 단언 누락(확정). ③ 수정 요구: 컨텍스트 안에서 업로드 직후 `<session>/<documentId>/` 폴더, `source.pdf`, `convert.log.jsonl`이 존재함을 단언하고(T04 조건 7 문장 그대로) 종료 후 세션 폴더 부재와 `%TEMP%\flowreader-*` 집합 불변을 유지한다. 테스트가 이를 모두 통과해야 한다.
- **F2** ① 재현: `backend/app/segments.py` `_convert`에서 `t0`를 `with _parse_lock:` 앞에서 잡는다. 서로 다른 구간 요청이 대기하면 대기 시간이 `parse.elapsedMs`에 들어가고(실제 코드 동작), 자산 파일 쓰기 시간도 포함된다. 지시서 7절은 "`parse` 호출 전체"라고만 했다. ARCHITECTURE §4에는 Orchestrator가 "직렬화 락 대기 시간 포함"을 적었지만 `DECISION.md`에 DEC가 없다. 추가로 `get_segment`에서 합치기 대기자가 깨어났을 때 캐시가 비어 있으면(lifespan 종료 중) 기록 없이 `parse_failed` 응답을 내는 방어 분기도 DEC에 없다. ② 원인: 구현 중 정한 의미가 기록되지 않음(확정). ③ 수정 요구: 두 결정(elapsedMs의 측정 범위, 합치기 대기자 캐시 소실 시 응답)을 DEC-056 이후 7개 항목 형식(Status `확인 대기`)으로 추가하고 목록 표·부록 B를 갱신하거나, 코드를 지시서 문구에 맞게 바꿔(`elapsedMs`를 락 획득 후 시작) ARCHITECTURE의 문장과 일치시킨다. 어느 쪽이든 코드와 기록이 일치해야 한다.

실행한 명령 (저장소 루트):
- `backend/.venv/Scripts/python.exe -m pytest backend -m "not real" -q` → 31 passed, 10 deselected, 5.5초(실제 Docling 호출 없음, 총 7.3초)
- `backend/.venv/Scripts/python.exe -m pytest backend -m real --durations=5 -q` → 10 passed, 115.24초(이 PC·오늘 측정. Generator 보고 33초와 차이는 모델 캐시·부하 영향 추정). convert 호출 5회 = 고유 입력 5개, 변환기 초기화 1회. 구간별 (1,5) 49.8초(초기화 포함) (6,10) 21.1초 (11,11) 4.6초 (6,11) 24.5초 (1,3 부분 빈 쪽) 12.8초. 가장 느린 테스트 71.12초, 24.68초, 13.16초
- `backend/.venv/Scripts/python.exe docs/evidence/T05/independent_check.py 8011` (새 uvicorn, 총 97.7초; 첫 [1–5] 65.5초, [6–10] 20.9초, [11–15] 3.8초, [6–15] 4.8초, 재요청 0.017초)
- `backend/.venv/Scripts/python.exe docs/evidence/T05/independent_check2.py` (62초)
- `scripts/init_check.py` → OK 50 WARN 1 FAIL 0 NOT BUILT 1 SKIP 1, 보호 대상 16개 해시 동일, DECISION 54개·7개 필드 누락 없음·Status 유효·표↔본문 일치
- `scripts/init_check.py --parser` → OK 52 FAIL 0 (1–5쪽 37/37, 11쪽 3/3 재현)
- `pip check` → 이상 없음. `npm --prefix frontend test` → 1 passed. `pytest e2e` → 1 passed, 종료 후 8000·5173·8011·8012 LISTEN 없음.
- 새 `%TEMP%\flowreader-*` 폴더: 없음(기준선 `flowreader-_4fvzoz7` 하나뿐, 집합 차이 0, 평가 시작·각 실행 후 모두 확인). 내 서버 2개는 CTRL_BREAK로 종료해 `Application shutdown complete` 확인.

금지 사항 점검: 파서 옵션·Docling 버전·`do_ocr`·`generate_picture_images` 변경 없음(해시·코드 대조). 정답표·원고·spike·scripts 변경 없음(16개 해시 동일). 요구 사항 파일 변경 없음(requirements 고정 값 그대로, 새 설치 없음, reportlab은 기존 dev 의존성). 외부 LLM·네트워크 클라이언트 없음. `pymupdf_adapter.py` 없음. frontend 변경 없음(frontend 파일 시각이 T03 시점). DEC-029·030 서버 강제 없음(unit M으로 확인).
의사결정 기록: **FAIL(F2)**. DEC-048~055는 7개 필드·Status `확인 대기`·목록 표·부록 B 정상이며 구현과 일치한다(상태 코드 400/422/500/404, 지연 로드, blockId 규칙, title·list_item 매핑, noTextPages, 자산 이름, 로그 키 13개, 동시 요청 cache_hit 모두 실제 실행으로 확인). 사용자가 승인한 DEC-049·051은 기록과 구현이 일치하며 이를 FAIL 사유로 삼지 않았다. DEC 안에 `승인`으로 잘못 적힌 항목 없음(승인 7개는 모두 이전 DEC, 승인자·일자 있음). ARCHITECTURE §4·§5 갱신은 실제 코드와 일치(응답 키 7개, 로그 키 13개, 상태 코드, blockId·readingOrder, 락 대기 포함 elapsedMs).
문서 제어 문자: docs/*.md, docs/tasks/*.md에 0x00–0x1F(탭·개행 제외) 0개.

NOT TESTED:
- 변환 중 다른 문서 업로드 시 pdfium 충돌: 최선 시도(독립 스크립트로 [6–10] 변환 중 other-3p 업로드 201회, 전부 201·변환 성공). 변환 구간이 약 5초라 충돌을 유발했다고 결론 낼 수 없어 NOT TESTED.
- Q-NF-PERF-1(시간 판정 아님, 수치만 기록), PW(화면) 항목 전부(T07·T09·T12), 큰 문서·긴 구간.
- 실제 어댑터에서의 실패 주입(래퍼는 pytest real 테스트 한 건이며 파서 출력은 메모 사본). 독립 서버 실행은 하지 않음.
- real 테스트의 일부 시나리오(parserVersion·자산·범위 오류)는 세션 공유 메모(실제 어댑터 결과 사본)로 구동. 같은 내용은 위 독립 서버 실행으로 직접 확인했으나 메모가 없는 경로의 부분 빈 쪽 PDF 변환은 pytest real 한 건에만 근거.

Orchestrator에게: **재작업 요청.** Generator에게 F1(T04 cleanup 테스트에 컨텍스트 안 폴더·source.pdf·로그 파일 존재 단언 복원)과 F2(elapsedMs 측정 범위·합치기 대기자 캐시 소실 응답에 대한 DEC 추가 또는 코드 정합) 수정을 요청. 코드 동작 변경은 F2에서 선택한 경우에만 필요. 수정 후 라운드 2에서 `test_documents` 18개 수 유지와 `-m "not real"` 재실행, DEC 형식 점검만 재검증하면 된다(제품 동작은 이번에 PASS이므로 파서 재변환은 F2에서 코드를 바꾼 경우만).

### T05 · 라운드 2 · 전체: PASS (2026-12-09)

범위: F1·F2 재검증과 빠른 회귀만. 라운드 1의 나머지 PASS 항목은 유지(재기술 안 함).
- F1 PASS: `test_q_nf_sec_1_real_cleanup_on_shutdown_leaves_no_temp_dir`가 컨텍스트 안에서 세션 폴더, `<doc>/source.pdf`, `<doc>/convert.log.jsonl` 존재를 단언하고 종료 후 세션 폴더 부재와 `%TEMP%\flowreader-*` 전후 동일을 단언한다(코드 확인, 단독 실행 통과). 단언이 실제로 실패할 수 있는지: 임시 복사본(`test_mut_tmp.py`, 확인 후 삭제)에서 `source.pdf`를 `nosuch.pdf`로 바꾸자 FAILED. test_documents 16 passed(수 유지), `-m "not real"` 31 passed 4.8초.
- F2 PASS: DEC-056(elapsedMs는 락 대기·블록 조립·자산 쓰기 포함, `t0`가 `_parse_lock` 앞)은 `segments._convert`와 일치. DEC-057의 서술이 코드의 실제 동작이다: 선두가 실패하면 대기자는 `flight.error`(선두의 SegmentFailure)를 그대로 받고 로그를 남기지 않으며, 로그 없는 `parse_failed`는 오류 없이 캐시가 비었을 때(대기 중 `reset()`)만 나간다. Orchestrator 초안 설명이 아니라 Generator의 문구가 사실이다. 7개 필드·Status `확인 대기`·목록 표(82·83행)·부록 B(644·645행) 반영. init_check: DECISION 56개, 필드 누락 없음, Status 유효, 표↔본문 일치, FAIL 0, 보호 대상 16개 해시 동일.
- 코드 변경: backend/app 파일 최종 수정 시각이 모두 17:03 이전(라운드 1 평가 시작 전)이고 이번에 바뀐 것은 test_documents.py·DECISION.md(17:17)뿐. 코드 변경 없음, 라운드 1 결과 유효(real·--parser·e2e 재실행 생략).
- 새 `%TEMP%\flowreader-*`: 없음(기준선 `flowreader-_4fvzoz7`만).
- NOT TESTED: 라운드 1의 NOT TESTED 목록 그대로(pdfium 충돌, 실패 주입의 독립 서버 R, PW·T12 항목).
- Orchestrator에게: `done` 처리 가능. DEC-056·057은 사용자 확인 대기, DEC-049·051·053 PRD 작성자 확인 대기 유지.

### T06 · 라운드 1 · 전체: PASS
범위: PLAN T06 완료 조건 4개 + Q-UI001-1·Q-UI002-1(이 작업 판정분)·Q-UI-INDEP-1·Q-NF-A11Y-1(일부). 증거: `docs/evidence/T06/test_indep.py`(독립 스크립트, 6 passed).

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| (a) 저장값 없을 때 기기 테마 추종·언어 ko | E2E(R) | PASS | 새 컨텍스트 light/dark(locale en-US): data-theme light/dark, body 배경 rgb(255,255,255)/rgb(18,18,18), html lang 모두 ko, localStorage 비어 있음. 기기 테마 변경 즉시 추종, 수동 선택 우선 |
| (b) 전환 즉시 반영 | E2E(R) | PASS | 테마·언어 버튼 클릭 직후 data-theme·lang·문구 변경(클릭 뒤 즉시 단언) |
| (c) 새로고침 복원 | E2E(R) | PASS | reload 후 dark·en 유지, aria-pressed 복원 |
| (d) 설정끼리 저장 독립 | E2E(R)+Unit(M) | PASS | 5키 `flowreader.*` 미리 쓰고 한 키 삭제→다른 설정 유지, lang='fr'(잘못됨)→lang만 ko, theme 유지. 테마 클릭 시 변경된 키는 theme 하나뿐 |

| 검증 ID | 판정 | R/M | 근거 |
|---|---|---|---|
| Q-UI001-1 | PASS | R | 위 (a)(b)(c). pytest e2e `test_q_ui001_1_real_*` 단언이 해당 조건을 실제로 검증(밝기·배경 차이·reload·system 복귀) |
| Q-UI002-1 | PASS | R | locale en-US에서도 ko. 영어 선택 후 3개 화면 모두 화면 텍스트·aria-label을 DOM에서 수집해 사전 en 값(en.ts 파싱)과 대조: 이탈 0, 한글은 자기 언어 표기 버튼 `한국어` 하나뿐. ko 쪽도 라틴 문자 하드코딩 0(FlowReader·English·PDF 제외). ko/en 키 집합 일치(독립 확인+vitest) |
| Q-UI-INDEP-1 | PASS | R | setItem 예외·getItem 예외·localStorage getter 예외 3가지 모두 화면 적용, pageerror·콘솔 오류 0 (favicon 404 제외) |
| Q-NF-A11Y-1 (일부) | PASS(일부) | R | 알림 영역 role=status aria-live=polite, 문구는 글자("한 열 읽기 화면"/"Original view screen"), aria-label도 선택 언어. 준비 중·완료·실패 실제 표시와 읽기 설정 조합 잘림은 T07·T11 NOT TESTED(사전 키만 존재) |
| 390px 가로 넘침 | PASS | R | 세 화면 × ko/en에서 scrollWidth ≤ 390(추가로 320px도 320) |
| Q-UI001-2·Q-UI002-2 | NOT TESTED | - | 읽던 위치·보기 모드·준비 구간 유지, parse 증가 0, PDF 본문 불변은 읽기 화면이 있어야 판정 가능: T07 이후. 글꼴·크기·줄 간격 UI·적용은 T11(저장소 로직만 M) |

실행한 명령: `npm --prefix frontend test`(4파일 13 passed, M 가짜 localStorage, 파일 머리말에 M 표기), `pytest backend -m "not real"`(31 passed), `scripts/init_check.py`(FAIL 0, 보호 16개 해시 동일, DECISION 60개 7필드·Status·표↔본문 이상 없음), `npm --prefix frontend run build`(tsc -b 포함 성공), `pytest e2e`(6 passed), `pytest docs/evidence/T06/test_indep.py -s`(6 passed). 빌드 산출물 dist·tsbuildinfo는 삭제. `-m real`·`init_check --parser`는 backend 미변경(backend/app 파일 시각 T05 이전·git diff에 backend/app 없음)이라 생략.
테스트 품질: e2e 5개에 skip·xfail 없음, 단언은 값 비교(배경 rgb, localStorage 전체 dict 일치, 문구 일치). 약한 단언 한 곳: `theme(pg) in ("light","dark")`(잘못된 값 후 기본 복귀)는 느슨하나 내 독립 스크립트가 보완. 잘림·중복 없음.
금지 사항 점검: backend/app 변경 없음, conftest.py 시각 16:32 불변, 보호 16개 해시 동일, package.json 변경 없음(신규 의존성 없음), api/·reader/·original/·bookmarks/ 폴더 없음, 외부 호출 없음(요청 전부 127.0.0.1:5173), 파서 설정 변경 없음. 범위 밖 기능 없음(글꼴 UI 없음). 문서 제어 문자 없음. `%TEMP%\flowreader-*` 0개 유지, 8000·5173 리스너 종료 확인.
의사결정 기록: DEC-058~061 모두 7필드·Status `확인 대기`·목록 표·부록 B 반영, '승인' 오기재 없음. 코드의 결정(기본값 system/ko, 저장 문자열 형식, 잘못된 값 개별 기본값, 저장 실패 시 조용히 무시, 라우터 없는 전환, 설정 머리글 상시, aria-live 문구·영어 번역)이 각 DEC에 대응됨. 누락 없음. 참고(경미, FAIL 아님): `error.generic`·`error.storage`·`status.*` 사전 키는 있으나 화면에 쓰이지 않음(DEC-059·061에 기재, T07에서 사용). 영어 번역은 PRD 작성자 검토 대기(DEC-061).
NOT TESTED: 360px·실기기, Q-UI001-2·Q-UI002-2(T07), Q-NF-A11Y-1 상태 표시·잘림(T07·T11), 오류 문구의 실제 표시(T07 이후).
Orchestrator에게: `done` 처리 가능. DEC-058~061 확인 대기(058·060·061 PRD 작성자, 059 사용자).

### T07 · 라운드 1 · 전체: PARTIAL (FAIL 0, 이 작업 범위의 완료 조건 4개 전부 PASS. 연결 ID 중 T08·T09·T11 몫만 NOT TESTED)

| 완료 조건·ID | 종류 | 판정 | 근거 |
|---|---|---|---|
| 샘플 열기 → "총 11쪽" (Q-FR001-1 화면) | E2E R | PASS | 독립 스크립트 `docs/evidence/T07/test_indep.py`: 실제 서버·Docling·시스템 Chrome 390px, "총 11쪽", POST는 `/documents`·`/segments` 각 1회, 로그 open 1·parse 1 |
| 1–5쪽 표시 (Q-FR001-1, FR-002 쪽 표시) | E2E R | PASS | DOM 텍스트 블록 37개가 정답표 1–5쪽 37개와 순서·kind·쪽·공백 제거 text 전부 일치(불일치 idx []), 쪽 구분 "1쪽"~"5쪽" 5개와 모든 블록 `data-page`가 소속 쪽과 일치 |
| 390px 본문 scrollWidth ≤ clientWidth (Q-FR002-2) | E2E R | PASS | 본문 차이 0, 문서·body scrollWidth 390, 390 밖으로 나간 요소 0 |
| 그림 비율·캡션 바로 아래 (Q-FR002-3) | E2E R | PASS | 정답표 그림 쌍 fig-1(2쪽)·fig-2(4쪽): 비율 236x141, 237x141(원본과 동일), 캡션 간격 4px, 자식 순서 IMG→FIGCAPTION, 한 뷰포트 안 |
| Q-FR001-3 화면 (비PDF·손상·암호화) | E2E R | PASS | ko·en 각각 코드별 사전 문구 정확 일치, "다른 파일 선택"/"Choose another file" 활성, 읽기 화면·`segment-status`·"준비 완료/ready" 없음, 비밀번호 입력 0, 영어 UI에 한글 없음 |
| Q-FR001-3 no-text-layer | E2E R | PASS | 업로드 후 구간 422로 실패 표시(ko·en), 로그 이벤트 open→segment_request→parse_failed, `parse` 0 |
| Q-NF-A11Y-1 상태 문구 | E2E R/M | PASS(준비 중·완료·실패 R) | 실제 변환 중 "1–5쪽 준비 중"이 열기 화면과 aria-live(role=status)에 글자로 보임(읽기 화면 미진입), 완료 "1–5쪽 준비 완료", 실패는 no-text-layer 422에서 R. 영어 전환 시 같은 문구가 영어로 바뀜. 두 테마 중 한 테마(어둡게) 후 글자 유지는 Generator e2e가 R로 확인, 나는 어둡게·밝게 전환 후 본문·상태 확인 |
| Q-NF-A11Y-1 noTextPages 안내 | E2E R | PASS | 독립 생성한 3쪽 PDF(2쪽이 이미지 전용, `partial-notext.pdf`) 실제 업로드: 2쪽에만 안내(블록 0), 1·3쪽 블록 2개씩·안내 없음, 영어 문구 사전 일치. Generator의 M 테스트는 가짜 응답이며 이 R이 보완 |
| Q-UI001-2·Q-UI002-2 읽기 화면 부분 | E2E R | PASS(부분) | 읽기 화면에서 어둡게+English → 밝게+한국어: 블록 id·kind·쪽·텍스트 동일(PDF 본문 불변), 추가 POST/`/segments` 요청 0, 로그 parse·segment_request·open·cache_hit 증가 0, 스크롤 상태(scrollY 2500)에서 기준 블록 위치 동일(브라우저 스크롤 고정) |
| 하드코딩 문구 없음 | E2E R | PASS | 읽기·열기·오류 화면의 모든 텍스트 노드·aria-label·alt가 en 또는 ko 사전 값과 일치(예외: 구분점 "·"와 서버가 준 파일명), 영어 화면에 한글 0(`한국어` 버튼 제외). ko·en 키 집합 일치(T06 test와 동일 정규식 비교), 오류는 `data-code`로 사전 조회(서버 message 미사용, Generator M 테스트가 가짜 message 미표시를 확인) |
| 금지 사항·범위 | Static | PASS | 아래 |

실행한 명령 (저장소 루트)
- `npm --prefix frontend test` → 8파일 40 passed(M)
- `backend/.venv/Scripts/python.exe -m pytest backend -m "not real" -q` → 31 passed
- `backend/.venv/Scripts/python.exe scripts/init_check.py` → FAIL 0(OK 50·WARN 1·NOT BUILT 1·SKIP 1), 보호 16개 해시 동일, DECISION 63개·7필드·Status 유효·표↔본문 일치·'승인' 표기 정상
- `npm --prefix frontend run build` → 성공(tsc -b 포함, 30 modules). 생성된 dist·tsbuildinfo는 삭제함
- `backend/.venv/Scripts/python.exe -m pytest e2e -q` → 15 passed, 41.5s(실제 Docling 1회 포함 R 핵심 1건)
- `PYTHONUTF8=1 backend/.venv/Scripts/python.exe -m pytest docs/evidence/T07/test_indep.py -q -s -p no:cacheprovider -c e2e/pytest.ini --rootdir .` → 3 passed(실제 변환 14.6s). 첫 실행은 내 스크립트의 cp949 출력 오류, 둘째는 "·"·파일명을 사전 외 문자열로 본 내 스크립트 오류로 실패했고 제품 결함이 아니어서 스크립트를 고쳐 재실행함
- 생략: `pytest backend -m real`·`init_check --parser` — backend 파일이 T06 평가(17:25) 이후 변하지 않았고 파서 설정 불변이어서 영향 없음으로 보고 생략

금지 사항 점검
- backend/: 변경 없음(app·tests 모든 .py가 T06 평가 증거 시각 17:25보다 오래됨). `e2e/conftest.py` 16:32 불변, 보호 16개 해시 동일, package.json·lock·vite·tsconfig 15:57 불변(신규 의존성 없음)
- 파서 설정(`do_ocr`, `generate_picture_images`, Docling 버전)·정답표 변경 없음. 외부 LLM·네트워크 호출 없음(브라우저 요청 전부 127.0.0.1:5173). 전체 PDF를 파서에 넘기는 새 경로 없음(구간 [1–5] 한 번)
- 범위 밖 기능 없음: 원본 쪽 보기·PDF.js·출처 버튼·다음 구간·북마크·설정 적용 UI·샘플 읽기 버튼 모두 없음(원본 보기 화면은 T06의 자리표시 문구 그대로)
- `%TEMP%\flowreader-*`: 전·후 0개, 새 폴더 없음
- 의사결정 기록: DEC-062~064는 7필드·Status `확인 대기`(PRD 작성자)·목록 표·부록 B 반영, '승인' 오기재 없음. 코드의 쪽 표시 방식, noTextPages 문구, 그림 alt·로딩 실패, 파일명·총 쪽수, 오류 코드별 문구·영어 번역·서버 message 미표시, 자동 [1–5] 요청, 업로드 중 비활성·취소 없음, 확장자 사전 차단 없음(accept는 힌트), 준비 상태 문구가 각 DEC에 대응됨. 누락으로 FAIL 낼 항목 없음
- 문서 제어 문자(\f, \b 등): docs·src·e2e에서 0건

테스트 품질: e2e 9개는 skip·xfail 없음, 값 비교 단언(정답표 전수 대조, 문구 일치, 비율 ±1%, 간격 범위, 로그 증가 0). M 테스트(준비 중 가로채기, 구간 실패 parse_failed, 네트워크 오류, noTextPages)는 파일 머리말과 이름에 mock 표기가 있고 정직함. Generator의 R 핵심 1건 외에 R로 부족한 부분은 위 독립 스크립트가 메웠다. 지적(경미, FAIL 아님): `status.preparing/done/failed`·`error.storage` 사전 키는 여전히 화면에 쓰이지 않음(T06 평가에서 이미 지적, 코드 사용처 없음).

한계(정직한 기록)
- 설정을 바꿀 때 읽던 위치 유지: 설정 버튼이 머리글(문서 맨 위)에 있어 Playwright `click()`은 맨 위로 스크롤한다. 그래서 Generator e2e와 내 스크립트 모두 스크롤 없는 `dispatch_event("click")`을 썼다. 이 방식은 사용자가 버튼을 보려고 위로 올라간 뒤 바꾸는 실제 동작을 재현하지 않으며, 결과(위치 불변)는 "스크롤 위치에서 DOM 값만 바뀌면 브라우저가 앵커를 지킨다"는 것만 보여 준다. 사용자가 읽던 블록을 유지하는 앵커(UI-004·005 인수 기준 "읽던 블록 유지")는 PLAN상 T11 범위이므로 T11에서 판정해야 한다. 이번 판정은 "읽기 화면에서 테마·언어 변경 시 같은 블록·본문 불변·추가 요청 0·로그 증가 0"까지다.
- 360px·실기기·Chrome 외 브라우저는 수행하지 않았다. 샘플 한 개의 결과다.
- 새 파일을 고르면 이전 문서·구간 상태를 버린다는 동작은 DEC-064에 "메모리 상태로만 보관"만 있고 명시되지 않았다(경미한 관찰, FAIL 아님).

NOT TESTED
- Q-FR001-2·Q-FR002-4(원본 쪽 열기·출처, T08), Q-FR003·Q-FR004(T09·T10), UI-003~005 적용·글꼴·크기·줄 간격 조합의 잘림·겹침과 읽던 블록 앵커(T11), 360px·실기기(T12), `parse_failed`·network 표시의 R(실제 변환으로 만들 수 없어 M만), 새로고침 후 읽던 위치 복원(영속 이어읽기는 범위 밖).

Orchestrator에게: T07 `done` 처리 가능(FAIL 없음, 완료 조건 4개 전부 직접 실행 PASS). 위 NOT TESTED는 해당 작업(T08·T09·T11·T12)에서 판정. DEC-062~064는 PRD 작성자 확인 대기. 증거: `docs/evidence/T07/`(test_indep.py, results.txt, reader_ko_390.png, partial_ko_390.png, make_partial_pdf.py).

### T08 · 라운드 1 · 전체: PARTIAL (FAIL 0, 이 작업 완료 조건 3개 전부 PASS. 연결 ID 중 Q-UI-CACHE-1의 글꼴·크기·줄 간격은 T11 NOT TESTED)

| 완료 조건·ID | 종류 | 판정 | 근거 |
|---|---|---|---|
| 정답표 그림 쌍(fig-2, 4쪽) "출처" → 정답표의 원본 쪽 (Q-FR001-2) | E2E R | PASS | 독립 `docs/evidence/T08/test_indep.py`(실제 서버·Docling·PDF.js·시스템 Chrome 390px): 버튼 "그림 출처 · 원본 4쪽 보기" → "원본 4쪽 (총 11쪽)", canvas `renderedPage`=4. pypdfium2 독립 렌더와 canvas 상관 4쪽 0.979(1·2·3·5·6쪽 0.38~0.58), 종횡비 0.7082 vs 0.707. 3쪽 문단도 3쪽 0.985 vs 4쪽 0.594 |
| 복귀 시 같은 그림, 추가 parse 0 (Q-FR001-2) | E2E R | PASS | 복귀 후 img·캡션이 뷰포트 안(y 8~177, vh 844, 캡션이 그림 아래). 로그 parse·segment_request·open·cache_hit 증가 모두 0, 추가 POST·/segments·/documents 0, 요청 호스트는 127.0.0.1:5173뿐(워커도 로컬 `pdf.worker.min.mjs`) |
| 텍스트층 없는 쪽은 원본 안내 (Q-FR002-4) | E2E R | PASS | Generator e2e(직접 만든 3쪽 PDF, 2쪽 이미지 전용 실제 업로드·Docling)를 내가 실행해 통과: 안내 쪽에 "원본 2쪽 보기" → 원본 2쪽 렌더(비어 있지 않음) → 복귀 시 안내 뷰포트 안, 로그 증가 0 |
| Q-FR002-4 진입점(문단·그림 각 1건 이상) | E2E R | PASS | 읽기 블록 39개 중 제목 9/9·문단 26/26·그림 2/2에 진입 버튼, 버튼의 쪽 == 블록 쪽(예외는 캡션 2건: 그림 버튼이 담당). 예시 데이터 화면 아님(실제 변환) |
| Q-UI-CACHE-1 (테마·언어 + 왕복) | E2E R | PASS(부분) | Generator e2e(내가 실행): 어둡게+English 후 문단 왕복, 원본 보기 중 한국어 전환, 같은 문단·테마 유지, parse·segment_request·open·cache_hit 0. 글꼴·크기·줄 간격: T11 NOT TESTED |
| 확대 100~400%·넘침 0·화소 상한 | E2E R | PASS | 400%에서 canvas 1456x2059(2.99M ≤ 16M), 문서 scrollWidth 390. 150%에서 폭 ×1.5·컨테이너 안 가로 스크롤은 Generator e2e가 확인(실행 통과). 화소 상한 초과 경로(dpr 큰 환경)는 vitest M만 |
| 오류 4종·재시도 | E2E M | PASS(M, 인수 증거 아님) | bad-page ko/en·워커 차단 시 load/render 안내·다시 시도·복귀(요청 가로채기). 인수 판정 항목 아님 |
| 하드코딩 문구 없음 | Static+E2E R | PASS | ko·en 키 59개 동일, 원본·읽기·앱셸 코드에 한글 리터럴은 주석뿐, 영어 전환 시 원본 화면 텍스트·aria-label에 한글 0("Back to reading / Original page 4 of 11 / Zoom out / 400% / Zoom in / Fit to width") |
| T07 e2e 단언 수정 | Static | PASS(주의 아래) | 아래 |
| 설치 범위 | Static | PASS(사실 보고 아래) | 아래 |
| 금지 사항·범위 | Static | PASS | 아래 |

실행한 명령 (저장소 루트)
- `npm --prefix frontend test` → 11파일 57 passed(M)
- `backend/.venv/Scripts/python.exe -m pytest backend -m "not real" -q` → 31 passed, 10 deselected
- `backend/.venv/Scripts/python.exe scripts/init_check.py` → FAIL 0(OK 50·WARN 1·NOT BUILT 1·SKIP 1), 보호 16개 해시 동일, DECISION 67개·7필드·Status 유효·표↔본문 일치·'승인' 표기 정상(승인 7건은 기존)
- `npm --prefix frontend run build` → 성공(tsc -b 포함, 36 modules). dist·tsbuildinfo는 삭제함
- `backend/.venv/Scripts/python.exe -m pytest e2e -q --durations=0` → 19 passed, 41.95s(서버 모델 캐시 따뜻함, 실제 Docling 포함). collect 19개 = test_open_read 9(파라미터 포함)·test_original 4·test_settings 5·test_smoke 1
- `PYTHONUTF8=1 backend/.venv/Scripts/python.exe -m pytest docs/evidence/T08/test_indep.py -q -s -p no:cacheprovider -c e2e/pytest.ini --rootdir .` → 1 passed, 43.5s(첫 실행 통과)
- 생략: `pytest -m real`·`init_check --parser` — backend 파일이 모두 T07 평가(17:4x) 이전 시각(최신 test_documents.py 17:17, app 17:03)이고 파서 설정 불변이라 영향 없음으로 보고 생략

T07 e2e 단언 수정 점검
- T07 평가 시점의 원문 단언은 커밋되지 않아 복원할 수 없다(PROGRESS·T07.md에는 "원본 쪽 보기·출처 버튼 모두 없음"을 범위 밖 기능 부재 확인으로 기록). 지금 단언은 ① 안내 문단 안에는 button 0(유지) ② 같은 쪽 구분에 `open-original`이 있고 문구가 정확히 "원본 2쪽 보기"(T08로 기능이 생겨 부재 확인을 존재 확인으로 대체). 범위 밖 기능 부재 확인이라는 T07 의도는 T08 도입으로 성립하지 않게 되었고 단언은 더 구체적이다. 약화로 판정하지 않는다. 한계: 원문 비교는 불가(문서 기록에 근거).
- 나머지 T07 e2e(37블록 정답표 대조, 390px 넘침, 그림 비율, 오류 경로)는 test_open_read.py 9개 그대로 통과. 테스트 개수 15 → 19(새 4개)는 collect와 일치

설치 범위(사실 보고; 승인 범위 위반 여부는 Orchestrator·사용자 판단)
- package.json dependencies에 `pdfjs-dist` `6.5.438`(정확 고정, ^~ 없음) 1개만 추가, devDependencies 변화 없음.
- package-lock.json에 `pdfjs-dist` 외에 선택 의존성 `@napi-rs/canvas` 1.2.1과 플랫폼별 패키지 11개(android-arm64, darwin-arm64·x64, linux-arm-gnueabihf·arm64-gnu·arm64-musl·riscv64-gnu·x64-gnu·x64-musl, win32-arm64-msvc·x64-msvc)가 기록됨(총 13개 항목 추가).
- **실제 설치됨**: `frontend/node_modules/@napi-rs/canvas`(208K)와 `@napi-rs/canvas-win32-x64-msvc`(37MB, `skia.win32-x64-msvc.node` 네이티브 바이너리 포함)가 존재. 다른 플랫폼 패키지는 설치되지 않음.
- 브라우저 번들: 네이티브 바이너리·.node 파일은 포함되지 않음. 번들 `pdf-*.js`에 Node 전용 분기의 문자열 `createRequire(...)("@napi-rs/canvas")`만 있고 브라우저에서 실행되지 않음(e2e 요청은 127.0.0.1만).
- `~/AppData/Local/ms-playwright`는 Dec 2 기존 폴더 `b`만(변화 없음, 번들 Chromium 신규 없음). backend/.venv 변경 시각 14:52(변화 없음). Python 패키지·다른 npm 패키지 신규 설치 없음(lock에서 새 항목은 위 13개 + pdfjs-dist뿐).

금지 사항 점검
- backend/: 변경 없음(app·tests 시각이 T07 평가 이전). `e2e/conftest.py` 16:32 불변, 보호 16개 해시 동일(정답표·샘플·원고 포함), vite.config·tsconfig 불변. 파서 설정·Docling 버전 변경 없음.
- 외부 LLM·네트워크: 프런트 소스에 외부 URL·CDN 없음, 네트워크 로그 127.0.0.1만. 전체 PDF를 파서에 넘기는 새 경로 없음(`File`은 브라우저 PDF.js에만 전달).
- 범위 밖 기능 없음: 다음 구간·북마크·글꼴/크기/줄 간격 UI 없음, 쪽 이동 컨트롤 없음(DEC-066에 기록).
- 테스트 품질: skip·xfail 없음, 쪽 번호·`data-rendered-page`·화소·로그 증가 0 단언 값 비교. 지적(경미): R 테스트의 `count(before,"parse") == 1`은 같은 세션에서 샘플 parse가 1회라는 가정(C-09 규칙과 일치, 전체·개별 모두 통과). M 테스트는 이름에 mock 표기, 정직함. 가짜 PDF 엔진 vitest는 M.
- 의사결정 기록: DEC-065~068 모두 7필드, Status `확인 대기`, 목록 표(91~94행)·부록 B(763~766행) 반영, '승인' 오기재 없음. 진입 버튼 모양·위치·복귀 우선순위·hidden 유지·확대 단계·화소 상한·쪽 이동 없음·cmap/표준 글꼴 미번들 한계(DEC-066)·PDF.js 버전·번들 워커·동적 로드·선택 의존성(DEC-067)·오류 4종·원본 보기 중 테마·언어(DEC-068)가 대응됨. 누락으로 FAIL 낼 항목 없음.
- COMPOUND: 구현 보고에 "COMPOUND 확인함"과 C-01·03·05·06·07, C-09 신규 기재. C-09 내용은 사실(로그 누적 절대값 단언 → 전체 실행에서만 실패)이고 규칙이 같은 문제를 막음(시작 스냅샷 대비 차이). 항목 수 9(≤15). C-01 개수 비교: e2e 15→19 일치. 문서 제어 문자 0건. 실행 후 `%TEMP%\flowreader-*` 0개, 8000·5173 LISTEN 없음.

NOT TESTED
- Q-UI-CACHE-1의 글꼴·크기·줄 간격(UI 없음, T11), 새로고침 후 복원(범위 밖), 360px·실기기·핀치·큰 dpr의 화소 상한 실동작(T12 또는 해당 작업), 메뉴 "원본 보기" 경로의 R(vitest M만, Generator가 밝힌 대로), Q-FR004·Q-FR003(T09·T10).

Orchestrator에게: T08 `done` 처리 가능(FAIL 없음, 완료 조건 3개 직접 실행 PASS). 확인 필요: (1) `@napi-rs/canvas`와 win32 네이티브 바이너리 37MB가 승인된 "pdfjs-dist 하나" 설치에 선택 의존성으로 딸려 설치됨 - 허용 범위인지 사용자 판단, (2) DEC-065~068 PRD 작성자 확인 대기. 증거: `docs/evidence/T08/`(test_indep.py, results.txt, original_p4_390.png).

### T09 · 라운드 1 · 전체: PARTIAL (FAIL 0, 완료 조건 4개 전부 PASS. Q-FR003-3의 새 서버 프로세스 재현·360px·실기기·T11 조합은 NOT TESTED)

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 열기 → 버튼 1회 → 10쪽에서 멈춤, 11쪽 parse 0 | E2E(R) | PASS | `e2e/test_segments.py` 직접 실행: 구간 6–10 parse 1건 `[6..10]`, 전체 parse에 11 없음, DOM이 정답표 1–10쪽과 일치(76블록 기준 필터) |
| 첫 구간 복귀 parse 증가 0 | E2E(R) | PASS | 구간 이동 후 로그 차이: parse·open 0, cache_hit (1,5) 1건 |
| 마지막 구간 명시 요청 시 11쪽만 | E2E(R) | PASS | parse `(11,11,inputPages 1,[11])` 1건, 정답표 1–11쪽 일치 |
| 실패 후 재시도 중복 없음 | E2E(R 재시도, 실패 주입은 M) | PASS | 가짜 500 후 서버 로그 증가 0, 재시도는 실제 서버 parse 1건, blockId 중복 0. 실제 서버 실패 R은 UI로 만들 수 없음(M 주입, 표기됨) |
| 읽은 위치·준비된 범위 분리, 11쪽 "요청 대기" | E2E(R) | PASS | `reading-position`/`segment-status`/`segment-pending` 글자 단언, aria-live 한·영, 390px 가로 넘침 0 |

연결 ID: Q-FR003-1·2·4 PASS(R). Q-FR003-3은 같은 서버 세션에서 PASS, "새 서버 프로세스에서 한 번 더"는 NOT TESTED(T12).

실행한 명령
- `backend/.venv/Scripts/python.exe scripts/init_check.py` → OK 50, WARN 1, FAIL 0, 보호 대상 16개 동일, DECISION 70개 형식 점검 통과
- `... -m pytest backend -m "not real" -q` → 31 passed
- `npm --prefix frontend test` → 13 파일 68 passed
- `npm --prefix frontend run build` → 성공 (tsbuildinfo 산출물은 내가 삭제)
- 포트 비어 있음 확인 후 `... -m pytest e2e -q` → 20 passed (131초, 실제 Docling)

금지 사항 점검
- 외부 LLM 호출: frontend/src grep 0건. 전체 PDF 선변환: 로그상 parse는 [6–10], [11]만(구간 단위).
- 파서 설정·정답표·원고·보호 대상: 백엔드·samples·spike·scripts 변경 없음(git status), 해시 16개 일치.
- 범위: 영속 이어읽기·북마크 등 범위 밖 기능 없음.
- 의사결정 기록: DEC-070·071 신규, 7필드·목록·부록 B 반영, Status 확인 대기(미승인 `승인` 없음). DEC-029·030 확인 대기 유지(임시안 ③·① 구현과 일치). 코드 내 미기록 결정 발견 못함.
- COMPOUND: 구현 보고에 "COMPOUND 확인함" 있음. 신규 FAIL 없어 COMPOUND 추가 없음. 후처리 `%TEMP%\flowreader-*` 0개, 8000·5173 LISTEN 없음.

NOT TESTED
- 새 서버 프로세스 재현(Q-FR003-3, T12), 360px·실기기, 글꼴·크기·줄 간격 조합(T11), 실제 서버 실패의 R 재현(UI로 유발 불가), 큰 문서의 "요청 대기" 길이.

Orchestrator에게: T09 `done` 처리 가능(FAIL 없음). 사용자 알림: DEC-070·071 신규 확인 대기, DEC-029·030 확인 대기 유지.

### T10 · 라운드 1 · 전체: PARTIAL (FAIL 0, 완료 조건 전부 PASS. 단 "글꼴·크기·줄 간격 변경 후 같은 문단"은 설정 UI가 T11이라 저장 키 변경 방식의 부분 판정, 360px·실기기 NOT TESTED)

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 4쪽 문단 북마크 → 목록 1회 | E2E R | PASS | e2e 22개 통과(T10 2개 포함). 정답표 4쪽 지정 문단 == DOM 문단, blockId `...:p4:b2`, 목록 1건·localStorage 1건. 추가 2회는 버튼이 "해제"로 바뀌어 불가, 중복 방지는 vitest `addBookmark` |
| 해제 시 사라짐 | E2E R | PASS | 목록 0건, "저장한 북마크가 없습니다.", 알림 "4쪽 북마크를 해제했습니다." |
| 재열기 후 선택 → 같은 문단 | E2E R | PASS | 새로고침·같은 파일 재선택 → 같은 documentId, 문단 텍스트 == 정답표, 뷰포트 안 |
| 글꼴·크기·줄 간격 변경 후에도 같은 문단 | E2E R(부분)+Unit | PASS(부분) | 설정 저장 키 3개 변경 후 재열기 → 같은 blockId. 실제 적용 조합은 T11·T12 몫 |
| 다른 PDF 목록에 없음 | E2E R | PASS | sample-other-3p 열면 0건, 원래 PDF 다시 열면 1건 |
| 저장·목록 열기 동안 parse 0 | E2E R | PASS | 서버 로그 이벤트 전후 동일(스냅샷 차이). 새로고침 후 4쪽 선택: POST [1–5] 하나, parse end<=5 |
| 미준비 구간 선택 시 그 구간만 요청 | E2E R | PASS | 8쪽 북마크 → POST (1,5),(6,10)만, 11쪽 요청·parse 없음, "요청 대기: 11쪽" |

연결 ID: Q-FR004-1·2·3 이 작업 판정 가능 부분 PASS(R). 390px 가로 넘침 0 PASS(R), ko·en aria-live PASS(R). 360px·실기기·실제 설정 조합은 NOT TESTED(T11·T12에서 판정).

실행한 명령: `backend/.venv/Scripts/python.exe scripts/init_check.py`(FAIL 0, WARN 1·NOT BUILT 1은 기존 항목, 보호 대상 16개 동일, DECISION 73개 형식 OK) / `npm --prefix frontend test`(15 파일 82 통과) / `npm --prefix frontend run build`(성공) / `pytest backend -m "not real"`(31 통과) / `pytest e2e`(22 통과, 139.8초, 포트 8000·5173 사전 비어 있음).

금지 사항 점검: 외부 LLM·외부 URL 코드 없음. backend·samples·PRD·scripts 변경 없음(보호 해시 동일). 파서 설정 변경 없음. 전체 선변환 없음(로그 확인). 범위 밖 기능 없음. 기존 테스트 파일 수정 없음(git status: 수정 파일 목록에 테스트 없음, 테스트는 모두 신규) → 단언 약화 없음. `-m real`·`init_check --parser`는 백엔드·파서 변경이 없어 영향 없음으로 보고 생략.
의사결정 기록: DEC-072~074 7개 필드 갖춤, Status 확인 대기, 목록 표·부록 B 반영. DEC-029·030 확인 대기 유지(승인 표기 없음) 맞음. init_check DECISION 형식 점검 전부 OK. 구현 보고에 "COMPOUND 확인함" 있음.
참고: 준비된 구간의 북마크 이동은 서버 cache_hit을 남기지 않음(DEC-074 Impact에 기재). e2e 절대 개수 단언이 파일 순서에 의존(C-09 위험, 파일명 `test_t10_*`로 회피).

Orchestrator에게: FAIL 없음. NOT TESTED 항목(설정 조합·360px·실기기)은 T11·T12 몫이며 사용자에게 알린 뒤 done 처리 가능. 새 확인 대기 DEC-072·073·074 보고 필요.

### T08a · 라운드 1 · 전체: PASS
| 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 1 읽기 화면 HEAD 동일(진입 버튼 개수·속성, 도구줄 0) | Static+E2E | PASS | ReaderView diff는 T10 북마크 추가뿐(진입 버튼 로직 HEAD). grep `DEC-077|toolbar|reading-toolbar|open-original-reading` 코드·e2e 0 |
| 2 Q-FR002-4 전수(제목 9·문단 26·그림 2), 그림 4쪽·복귀 | E2E R | PASS | test_original.py·test_open_read.py는 HEAD와 diff 0, e2e 25 passed |
| 3 `<` `>` 4->5->3, 경계 disabled, pypdfium2 상관 | E2E R | PASS | test_t08a_paging.py 3 passed(상관 c[5]>c[4],c[6]) |
| 4 쪽 이동 전후 로그·요청 증가 0 | E2E R | PASS | 같은 테스트(parse/cache_hit/segment_request/open 동일, POST·/segments 0) |
| 5 문단·그림 진입 후 `>` `>` 복귀 뷰포트 | E2E R + vitest | PASS | e2e 및 Roundtrip.test.tsx 신규 항목 |
| 6 ko/en 이름·언어 전환 시 쪽 유지 | E2E R + vitest | PASS | "Previous page"/"Next page", "Original page 5 of 11" |
| 7 390px 넘침 0, 버튼 >=44px(어두운·English) | E2E R | PASS | 단언 통과 |
| 8 기존 테스트·단언 약화 없음 | Unit | PASS | vitest 86 passed, pytest not real 31 passed, e2e 25 passed, vite build OK. test_open_read/test_original/roundtrip.ts/OriginalView.test.tsx/backend는 HEAD와 diff 0. Roundtrip.test.tsx는 끝에 테스트 1개 추가만 |
| 9 DEC·정리·보호 대상 | Static | PASS | 아래 |

실행: `init_check.py`(FAIL 0, 보호 대상 16 동일, DECISION 75개 형식 OK), `npm --prefix frontend test`, `npm --prefix frontend run build`, `pytest backend -m "not real"`, `pytest e2e -q`.
미완 수정 정리: ReaderView(T10 bm 버튼만 잔존)·AppShell·roundtrip.ts·styles.css·i18n에 도구줄 흔적 없음, Toolbar.test·roundtrip.toolbar.test 삭제 확인, tsbuildinfo 없음(빌드 중 재생성분은 내가 삭제, .gitignore에 `*.tsbuildinfo` 추가됨).
T09·T10 회귀: SegmentPanel·북마크 CSS·ReaderView bm 버튼 존재, test_segments·test_t10_bookmarks 포함 e2e 25 passed, vitest의 Segments·Bookmarks 통과.
의사결정 기록: DEC-075(개정)·076 7필드 완비, Status 확인 대기, 목록 표·부록 B 일치, DEC-077은 번호 없음(DEC-075 Impact 이력 문구만), init_check DECISION 점검 전부 OK. 새 DEC 누락 없음.
금지 사항: 백엔드·파서 설정·정답표 변경 0, 외부 LLM 0, 새 의존성 0. 서버 종료 후 포트 8000·5173 LISTEN 없음, `%TEMP%\flowreader-*`는 flowreader-mn45dhzr 하나(불변).
참고: Generator 보고는 ".gitignore 안 바꿨다"인데 작업 트리에 `*.tsbuildinfo` 추가가 있다(Orchestrator 반영으로 추정, 무해). COMPOUND 확인함 줄 있음. NOT TESTED 없음. DEC-075·076은 PRD 작성자 확인 대기.

### T11a · 라운드 1 · 전체: PARTIAL (FAIL 0, 완료 조건 전부 PASS. reduced-motion 정지 표시가 "움직임 없는 대기"로 읽히는지는 사람 검토 NOT TESTED)

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 1 표시·소멸(열기·다음 구간·구간 이동·재시도·북마크 2개·실패 후 0) | E2E R + vitest M | PASS | e2e 6개(test_t11a_preparing.py) 통과, 북마크 이동 `n_ind==2`·완료/실패 후 0·접힘/패널 재시도 시 목록 안 0 단언 |
| 2 가짜 정보 없음 | Static+E2E+Unit | PASS | 컴포넌트에 role·aria-valuenow·% 없음, 막대 aria-hidden="true"; 변형 복사본(막대에 role=progressbar 추가)에서 Preparing.test.tsx 3개 실패로 단언이 실제로 실패함을 확인 |
| 3 알림 중복 없음·언어 | E2E R | PASS | `role=status/aria-live` 문서 전체 1개, ko "1–5쪽 준비 중"/en "Pages 1–5 preparing", 북마크 이동 중 2표시여도 알림 1회 |
| 4 움직임·reduced-motion | E2E R | PASS | animationName!=none·300ms 후 transform 변경; reduce에서 none·동일·글자 유지 |
| 5 레이아웃(예약 슬롯, 밀림 0px) | E2E R | PASS | 라이트·다크 390px 가로 넘침 0, 막대 6px±1, 북마크 item·list·go y 정확히 동일, 버튼 겹침 0 |
| 6 동작 불변(로그) | E2E R | PASS | 스냅샷 차이: 다음 구간 segment_request+1·parse+cache_hit=1·6–10쪽, 되읽기 cache_hit+1·parse+0, 북마크 이동 open 0·parse 11쪽만; backend 변경 0 |
| 7 회귀 | Unit/E2E | PASS | vitest 96, pytest not-real 31, e2e 전체 31 passed(172s), 기존 테스트 파일 수정 0(git status), 새 패키지 0 |
| 8 구현 보고 | 문서 | PASS | DEC-077~081 구현 확인·변경 파일·COMPOUND 확인함 줄 있음 |

연결 ID: Q-NF-A11Y-1(글자·알림·두 테마·선택 언어) 판정 가능분 PASS(읽기 설정 조합 잘림은 T11). Q-UI-CACHE-1·Q-FR003 회귀: 로그 불변 PASS(원본 왕복 e2e test_t08a·test_original 포함 전체 통과). 360px 미수행.

실행: `npm --prefix frontend test`(96/96), `npx tsc --noEmit -p frontend`(0), `npm --prefix frontend run build`(성공), `pytest backend -m "not real"`(31 passed), `scripts/init_check.py`(OK 50·WARN 2·FAIL 0), `pytest e2e -q`(31 passed, 8000·5173 LISTEN 없음 확인 후 실행). 변형: scratchpad 복사본에서 PreparingIndicator에 role="progressbar" 추가 → Preparing.test.tsx 3 failed. (변형 중 만든 junction 삭제 때 node_modules 내용이 유지되는지 확인: vitest 96 통과로 정상.)
단언 약화 점검: test_t11a_preparing.py·Preparing.test.tsx는 신규 파일(git diff 대상 아님), 재작업 2의 변경은 북마크 이동 y "16px 이내"→"정확히 0px"로 강화, "패널 마지막 자식=표시"→"슬롯의 마지막 자식=표시"(의미 동일, 슬롯 구조 단언 추가). 기존 테스트 파일 수정 0.
금지 사항: backend·보호 대상 16개 기준점 동일(init_check), package.json 변경 0, 외부 LLM 호출 0, 가짜 퍼센트 0, announce 로직 불변(AppShell은 bmWaiting 상태·prop 추가만, DEC-080 기록). 의사결정 기록: DEC-077~081 7필드·Status 확인 대기·목록 표·부록 B 일치, init_check DECISION 점검 전부 OK(80개, 승인 7은 기존). 새 `확인 대기`: DEC-077~081. 임시 폴더 `%TEMP%\flowreader-*` 3개(기준선 동일).
참고: init_check WARN은 기준점에 없는 `samples/[CV] 04. Segmentation, Pose.pdf`(미추적, 이 작업 산출물 아님·사용자 파일로 추정)와 venv 공유.

NOT TESTED: reduced-motion 정지 줄무늬가 "움직임 없는 대기"로 읽히는지(사람 검토 필요; 자동 판정은 animationName none·글자·gradient까지). 360px·실기기.

### T11 · 라운드 1 · 전체: PASS (NOT TESTED 부분 있음: 360px·실기기, T12 몫)

| 완료 조건 / ID | 종류 | 판정 | 근거 |
|---|---|---|---|
| 40조합(2글꼴×5크기×4줄간격)×ko/en×밝게/어둡게 390px 가로 넘침 0·잘림·겹침 없음 (Q-UI005-2) | E2E R | PASS | `e2e/test_t11_reading_settings.py` 4개 파라미터 통과(페이지·body scrollWidth<=390, 요소 이탈·잘림·쌍별 교차·패널 잘림 0, 24px·2.0 포함, 맨 아래 고정 버튼이 마지막 버튼을 가리지 않음) |
| 변경 중 같은 블록 유지 (Q-UI004-2) | E2E R | PASS | 4쪽 문단(정답표 본문)을 상단 앵커로, 글꼴·줄 간격·크기 전 단계 변경 후 top 오차 <=2px 단언 통과 |
| 새로고침 복원 (Q-UI003-2, UI004-2, UI005-2) | E2E R | PASS | 세리프·24px·2.0 저장 후 reload·재열기 시 계산값 일치, 복원 후 reload는 sans/18/1.6 |
| 원본 왕복 후 같은 블록·parse 0 (Q-UI003-2, Q-UI-CACHE-1 일부) | E2E R | PASS(약한 단언) | 왕복 후 같은 블록이 화면 안(0<=top<844), `parse`·`cache_hit`·`segment_request`·`open` 증가 0. 위치 오차 단언은 없음(Generator도 보고함) |
| 기본 산세리프, 세리프 즉시 적용 (Q-UI003-1) | E2E R | PASS | 본문·캡션 font-family 계산값, 로컬 저장 키 분리 |
| 18px 기본, 16~24 2px, 한계 비활성, 복원, 캡션 0.9 비례 (Q-UI004-1) | E2E R | PASS | 5단계 font-size·disabled 상태·복원 18px |
| 줄 간격 1.6 기본, 각자 글자 크기 배수, 복원 (Q-UI005-1) | E2E R | PASS | 본문·캡션 line-height 계산값 = 크기 x 배수, 16/24px에서도 유지 |
| 설정 변경 중 변환 로그 증가 0 | E2E R | PASS | 로그 스냅샷 차이 0 |

실행한 명령: `backend/.venv/Scripts/python.exe scripts/init_check.py`(FAIL 0, 보호 대상 16개 동일, DECISION 84개 형식 OK); `npm --prefix frontend test`(103 통과); `npx tsc --noEmit`(오류 없음); `backend/.venv/Scripts/python.exe -m pytest backend -m "not real"`(31 통과); `backend/.venv/Scripts/python.exe -m pytest e2e/test_t11_reading_settings.py`(8 통과, 33.7초). 전체 e2e·real·`init_check --parser`는 backend·파서 무변경이라 생략(영향 없음으로 판단; 기존 e2e 회귀는 Generator 보고에만 근거, 내가 재실행하지 않음).

금지 사항 점검: 기존 테스트 파일 수정 0(git diff에 테스트 없음, 신규만), 보호 대상 기준점 동일, backend 변경 0, 외부 LLM 호출 코드 0, 파서 설정 변경 0, 범위 밖 기능 없음(다섯 설정 중 3종만). 경고: 미추적 `samples/[CV] 04. Segmentation, Pose.pdf`는 기준점에 없는 파일(T11 산출물 아님으로 추정, 사용자 확인 필요).
의사결정 기록: DEC-082~085가 코드 전에 기록, 7개 필드·Status `확인 대기`·목록 표 일치(init_check OK). 누락된 결정 발견 못함. 승인 처리된 것 없음. 새 확인 대기: DEC-082 설정 UI 위치(하단 고정), DEC-083 조작 방식·복원 단위, DEC-084 앵커 방식, DEC-085 적용 범위·글꼴 스택. COMPOUND 확인 줄 있음.

NOT TESTED: 360px·실기기(T12 몫, 미수행), Q-UI-CACHE-1의 테마·언어 등 다른 설정 조합과 Q-UI-INDEP-1(저장 차단 컨텍스트)은 T12에서 판정. 왕복 후 위치 오차(약한 단언)는 T12에서 보강 여지.

Orchestrator에게: 완료 조건 전부 PASS. `done` 처리 가능. 새 확인 대기 DEC-082~085를 사용자에게 알릴 것.

### T12 · 라운드 1 · 전체: PASS (완료 조건이 허용하는 사유 있는 미수행 4건 + OPS 부분, 사용자 고지 필요)

| 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| QUALITY 결과 표 Must 항목이 모두 R 판정 또는 사유 있는 미수행 | E2E | PASS | 아래 직접 실행 전부 통과, 표 PASS 주장과 일치 |
| 실패 항목 재현 절차 | - | PASS | 실패 항목 없음 |
| 360px·실기기 별도 기록, 미수행 표기 | E2E | PASS | 360px 2개 e2e 통과(40조합 ko 밝게·en 어둡게), 실기기·핀치·스크린리더·reduced-motion 사람 검토는 "미수행" 표기 확인 |
| §14.3 절차 1~5, 새 서버 프로세스 재현 | E2E | PASS | `T12_EXPECT_COLD=1` T12 단독 12 passed 47.5초 |

실행한 명령(직접, 전부 이번 세션):
- `init_check.py`: OK 50·WARN 1·FAIL 0, 보호 대상 16개 기준점 동일. `init_check.py --parser`: OK 52·FAIL 0(1–5쪽 37/37·그림 2/2 39.4초, 11쪽 3/3 18.8초)
- `pytest backend -m "not real"`: 31 passed 3.6초. `pytest backend -m real`: 10 passed 22.6초. `npm --prefix frontend test`: 103 passed
- `T12_EXPECT_COLD=1 pytest e2e/test_t12_integration.py`: 12 passed. `pytest e2e` 전체: 51 passed 120초
- 독립 재확인(새 uvicorn): `T05/independent_check.py 8032` FAILS [], `independent_check2.py` FAILS [], `T12/api_check.py sec 8022` FAILS [](로그 키 ⊆ 13, 정답표 본문 12글자 조각 351개 부재, 문서 격리, 쪽 번호 일치, 정상 종료)
- 실행 뒤 8000·5173·8022·8032 LISTENING 0, `%TEMP%\flowreader-*` 5개로 전과 동일

표본 점검: Q-FR003-3 새 서버 프로세스(cold) PASS, Q-UI-CACHE-1·Q-UI001-2·Q-UI002-2(acceptance 흐름 코드 읽음: 위치 오차 2px 이하, 본문 불변, 카운트 동일 단언 실제 존재), Q-FR002-1·Q-NF-SEC-1·Q-NF-DATA-1·Q-NF-SCALE-1·Q-NF-STAB-1(R: 동시 2요청)·Q-NF-A11Y-1·Q-NF-COMPAT-1(360px) 모두 재확인 PASS. Q-NF-PERF-1은 기록 존재(합격 기준 없음)로 PASS, 수치는 환경 의존(C-08).

NOT TESTED / 미수행(사유 있음, 완료 조건이 허용): 실제 모바일 기기, 실제 핀치 확대, 실제 스크린 리더 청취, reduced-motion 정지 줄무늬의 사람 검토. Q-NF-OPS-1은 "새 터미널 창"이 아니라 새 프로세스로 점검(결과 표에 "부분 기록"으로 정직하게 표기), 시연 환경 재실행은 T13 몫.

지적(비차단): ① QUALITY 5절 위쪽(T04~T08) 옛 행에 "NOT TESTED" 문구가 남아 있어 T12 표와 나란히 보면 혼동 소지(T12 표가 대체한다고 한 줄 주석 권장). ② 원본 왕복 후 위치 오차 약 6px(같은 블록 뷰포트 안이라 QUALITY 기준 충족). ③ 스크롤 읽기 중 머리글 테마·언어 버튼이 화면 밖(DEC-082, 사용자 판단 대상). ④ 독립 스크립트 종료 로그의 "server exit 3"은 Windows 종료 코드로 FAILS [] 및 "shut down gracefully" PASS와 함께 나옴.

금지 사항 점검: 제품 코드·기존 테스트 변경 0(git status: 수정은 PROGRESS·QUALITY 문서뿐, 신규 e2e·지시서), 보호 대상 기준점 동일, 파서 설정(do_ocr=False, generate_picture_images=True) 불변, 외부 LLM 호출 코드 0, 범위 밖 기능 없음, 개인 PDF 미사용.
의사결정 기록: 새 DEC 없음(테스트·문서만 추가), init_check DECISION 점검 전부 OK(84개, 승인 7건 승인자·일자 있음, 확인 대기 77). COMPOUND 확인 줄 있음. 새 확인 대기 항목 없음.

Orchestrator에게: T12 `done` 처리 가능. 사용자에게 미수행 4건(실기기·핀치·스크린 리더·reduced-motion 사람 검토)과 OPS 새 터미널 재현이 T13 몫임을 알릴 것.

### T15 · 라운드 1 · 전체: PARTIAL (자동·실행 검증 전부 PASS, 완료 조건 12 사람 검토 항목 NOT TESTED)

시작 전 8000·5173 LISTEN 없음 확인(TIME_WAIT만), `%TEMP%\flowreader-lxslcals` 1개 → 종료 후 동일(이름 비교, 삭제 없음).

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 1 진입 구조 (Q-UI-PAGEENTRY-1) | E2E R | PASS | `test_q_ui_pageentry_1_real_entry_structure...` 통과, 내가 별도 측정(`docs/evidence/T15/eval_measure.py`)에서도 after kinds = `page,page,figure,page,page,figure,page`(7개), 문단·제목·캡션 0. 쪽별 클릭→"원본 N쪽 (총 11쪽)"은 e2e 단언. noText 쪽 단일 안내는 기존 test_original(222~223) 통과 |
| 2 복귀 | E2E R + 단위 M | PASS | 신규 e2e(390·360) ①그림 ②쪽 버튼+`> >`+복귀 ③문서 맨 위 쪽 구분 ④메뉴 진입, 기존 test_original(테마·언어 왕복)·t08a·t12 통과. 우선순위 vitest는 M |
| 3 로그 | E2E R | PASS | `counts(...) == base` 단언(open·parse·segment_request·cache_hit)이 신규·t08a·t12에서 통과. 전체 e2e 75 passed |
| 4 북마크 (Q-UI-BMCOMPACT-1, FR-004 회귀) | E2E R | PASS | 신규 `test_q_ui_bmcompact_1`(390·360): 높이·폭 ≥44, 오른쪽 끝 ≤2px, 문단 폭 불변, 다음 블록 교차 0, 글자·aria-pressed·아이콘 filled. t10·t12·t11a 변경 없이 통과 |
| 5 레이아웃 | E2E R | PASS | 40조합·360px·44px·겹침 단언(t12·t14) 통과, 영어 쪽 머리 겹침 0, `.reader` 폭 ≥340/310 단언 통과 |
| 6 높이 기록 | E2E R | PASS | 독립 측정: db51454 worktree 6765px/버튼 37, 현재 4728px/버튼 7 (Generator 보고와 일치). 북마크 토글 26→26 |
| 7 대비·고정 머리글 | E2E R | PASS | 내 e2e 실행이 재생성한 `docs/evidence/T14/contrast.json`에 `orig-btn page` 글자 10.15(라이트)/7.26(다크) ≥4.5, border 4.21/3.99 ≥3, `.bm-btn` 글자 14.27/12.34, border 4.21/3.99 모두 pass. t14 sticky 단언 통과 |
| 8 회귀 | Static+Unit+E2E | PASS | e2e 75 passed(232.8s), vitest 108 passed(19 files), pytest not-real 31 passed, build 성공, init_check OK 50·WARN 1(venv system-site, 기존)·FAIL 0·보호 해시 OK. `-m real`·`--parser`는 backend 불변이라 생략(`git diff --stat backend` 0) |
| 9 스크린샷 | E2E R | PASS(생성) | `docs/evidence/T15/` PNG 48 + before 1 + README + height json. 모양 판정은 사람 몫(12) |
| 10 동결 기록 | Static | PASS(주석 있음) | PROGRESS T13 절에 동결 이후 변경 단락 있음, DEMO 원본·북마크 안내 일치. 아래 지적 2건 |
| 11 불변 확인 | Static | PASS | `git diff --stat`: 허용 파일만(docs·e2e·frontend/src 지정 파일), backend·package.json·PRD·samples·i18n·settings 변경 0, `topBlock`·`--reader-*` 규칙 diff 0, styles.css에 새 URL·@font-face 없음, i18n 키 변경 0 |
| 12 사람 확인 | - | NOT TESTED | (a) 끊김 감소 (b) 쪽 버튼 눈에 띔 (c) 오른쪽 토글 흐름 (d) 긴 쪽 상단 메뉴 경로 (e) 실기기 — 사람 검토. 스크린샷 `docs/evidence/T15/`(예: `light-ko-390-reader-mid.png`과 `before-light-ko-390-reader-mid.png` 비교, `*-bookmark-on.png`, `*-reader-24-20.png`, `*-original-from-page.png`). 실기기 미수행 |

연결 ID: Q-UI-PAGEENTRY-1 PASS(R) · Q-UI-BMCOMPACT-1 PASS(R, 모양 판단 제외) · Q-FR002-4 PASS(R, 쪽 머리 버튼·그림·쪽 안내 진입 존재, 정답표 쪽 열림) · 회귀 Q-FR001-2·Q-FR004-1~3·Q-UI-CACHE-1·Q-UI005-2·Q-UI-STICKY-1·Q-UI-CONTRAST-1 PASS(R, 전체 e2e 75).

**(1) 기존 테스트 수정 대조(`git diff` + db51454)**: 약화·삭제·skip·xfail 0.
- test_original: 위치 지정자만 교체(`entry_button(para)`→`page_entry(page,2)` 등). 문구·쪽 번호·테마·언어·99쪽 오류·PDF.js 실패 단언 그대로. 그림(90)·noText(222~223) 불변.
- t08a: 진입 문단→"진입 직전 읽던 블록"(JS로 topBlock 기준 계산, `assert block` 추가) 복귀 후 뷰포트 안. 단언 의미 동일, 선택자 `p[...]`→`[data-block-id]`는 읽던 블록이 제목·그림일 수 있어 합당.
- t11:251, t14:450·233~234: 진입 방식만 변경, 사전 `scroll_to`/`scroll_block_to` 추가, 대비 항목 수 불변.
- Roundtrip.test.tsx: paragraph/heading 단언을 page=3(1·2·4쪽)·data-page 목록·paragraph/heading/caption 0으로 교체(지시서 허용), `{id:block}`→`{id:null,page:"4"}`(지시서가 지정한 변경). 우선순위는 roundtrip.test.ts 신규 1건(M)이 보완.
- **test_t12 `scroll_to` 추가 판단**: 앵커 단언 `abs(top_of - top0) <= 2`는 원문 그대로이며 여전히 설정 변경(글꼴·크기·줄 간격) 전후를 측정한다. 다만 4단계에서 `top0` 측정 전에 bid를 뷰포트 상단으로 되돌리는 것은 "복귀 착지 위치에서의 앵커 유지"를 "상단에 둔 블록의 앵커 유지"로 바꾼 것이라 검증 입력이 달라졌다. 복귀 착지(머리글 아래 약 100px)에서의 앵커는 이 테스트가 더는 보지 않는다(앵커 정의상 bottom>1 첫 블록이 기준이므로 제품 규칙과 어긋나지 않고 T11 지시서의 "읽던 블록 사전 스크롤"과 같은 처리). 또 3단계(원본)에서 `top0`를 진입 직전에 재측정해 `err_theme_lang`(기록용)의 기준이 바뀌었으나 이 값은 원래도 단언 대상이 아니었다(`0 <= top < 844`만 단언). 결론: 약화는 아니나 입력 조건이 바뀐 점을 기록한다(사람 확인 불필요, 정보).

**(2) PRD 필수 진입 유지**: 그림 출처 버튼(`figure` 2개, e2e 통과), 텍스트층 없는 쪽 안내(test_original noText 통과), 판독 어려운 요소의 원본 경로(쪽 버튼+상단 메뉴, 신규 e2e)가 직접 실행에서 동작. 원본 왕복·북마크 이동·설정 변경 후 같은 문단은 t10·t11·t12 통과.

**(6) DEMO.md 3a 확인**: 내가 `npm --prefix frontend run dev -- --host 0.0.0.0`(+백엔드 127.0.0.1)로 기동해 `http://127.0.0.1:5173/` 200, `http://192.168.40.137:5173/`(이 시점 PC IPv4, Generator 보고의 192.168.10.15와 다름 = 네트워크가 바뀜) 200 확인. 같은 PC에서의 접속이라 방화벽·클라이언트 격리·실제 폰은 미검증이며 DEMO도 "미수행"이라고 적었다. 서술 정확성: `/api` 프록시·백엔드 비공개·절차 맞음. **지적 1**: 3a 마지막 문장이 "`PROGRESS.md` T15 단락"에 200 확인이 적혀 있다고 하지만 그 단락(T13 절 끝)에는 없다(Generator 구현 보고 `docs/tasks/T15.md`에만 있음) → 참조 위치 수정 필요(경미). **지적 2**: PROGRESS.md의 "현재 작업" 칸·작업 상태 표 T15 행을 Generator가 편집했다(Orchestrator 소유 칸이나 in_progress 기록 수준, 경미).

**의사결정 기록 점검**: DEC-091~095가 DECISION.md에 목록·본문 모두 있고 7개 필드 완비, Status 전부 `확인 대기`(승인 사칭 없음), 목록↔본문 일치. `init_check` DECISION 항목 94개, 중복·필드 누락·Status 위반 없음(집계 확인 대기 87·승인 7). 코드에 DEC에 없는 새 결정 없음(`.bm-btn` 음수 위 마진 등은 DEC-094 범위의 구현 수치). DEC-091은 핵심 기능(원본 진입 방식) 변경이나 사용자 직접 지시를 따른 임시안으로 표기돼 있어 통과, 사용자에게 `확인 대기`를 알려야 한다.

**금지 사항**: 외부 LLM·새 패키지·외부 URL·@font-face 0, backend·API·로그 이벤트 변경 0, 정답표·원고·`spike/out`·PRD·파서 설정 변경 0, 개인 PDF 미사용(샘플만).

**실행한 명령**: `backend/.venv/Scripts/python.exe -m pytest e2e`(75 passed) · `npm --prefix frontend test`(108 passed) · `backend/.venv/Scripts/python.exe -m pytest backend -m "not real" -q`(31 passed, 10 deselected) · `npm --prefix frontend run build`(성공) · `backend/.venv/Scripts/python.exe scripts/init_check.py`(FAIL 0) · `docs/evidence/T15/eval_measure.py`(독립 높이·IP 접속, 서버 CTRL_BREAK 종료, %TEMP% 변화 없음). 전후 비교용 db51454 worktree는 측정 후 제거.

**부작용 고지**: 전체 e2e 실행이 `docs/evidence/T14/` 스크린샷·`contrast.json`을 같은 코드 결과로 다시 썼고 `docs/evidence/T15/`도 다시 썼다(테스트가 원래 하는 동작).

**Orchestrator에게**: 자동·실행 검증은 전부 PASS, FAIL 0이므로 COMPOUND 항목 추가 없음. 완료 조건 12(사람 검토)가 NOT TESTED라 `done` 전에 사용자에게 `docs/evidence/T15/`를 보여 (a)~(e) 확인을 받을 것. 새 확인 대기 DEC-091~095 알릴 것. DEMO 3a의 참조 위치(경미) 수정 요청 가능. 새 동결 시각은 사용자 확인 후 기록.

### T14 · 라운드 1 · 전체: PARTIAL (자동 검증 전부 PASS, 사람 검토 항목 NOT TESTED)

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 1 회귀 ① e2e 61개(기존 51 + 신규 10) | E2E | PASS | `pytest e2e` 61 passed, 337s. 포트 8000·5173 비어 있는 상태에서 실행, 종료 후 LISTEN 0 |
| 1 ② vitest 103 | Unit | PASS | 103 passed |
| 1 ③ backend not real | Unit | PASS | 31 passed, 10 deselected |
| 1 ④ build(tsc 포함) | Static | PASS | `npm --prefix frontend run build` 성공 |
| 1 ⑤ init_check | Static | PASS | FAIL 0 (OK 50 WARN 1 NOT BUILT 1 SKIP 1), 보호 대상 16개 해시 불변, DECISION 88개 형식 점검 OK. 기존 단언 약화·삭제·skip 0(T11·T12 e2e 파일 `git status` 무변경, T14 신규 파일에 skip 없음) |
| 2 스크린샷 64장 + prd11·prd21 + README | E2E | PASS(생성) | `docs/evidence/T14/` PNG 66개(64 + prd11.png + prd21.png), README.txt, contrast.json. 파일명 `<theme>-<lang>-<width>-<shot>.png` |
| 3 대비 수치 | E2E | PASS | contrast.json 4조합 224측정(waiting bar 조각 대 트랙 12건은 fg 없는 fill 항목). 독립 재계산(WCAG 공식, `scratchpad/c.py`): JSON 비율과 최대 차 0.005, 비활성 제외 미달 0. 글자 최소 5.92(live region, 라이트), 비글자 최소 3.94(seg 테두리, 라이트)·3.99(다크). 토큰 직접 계산도 일치(예: 라이트 muted/bg 5.92, brand/surface 5.82, 주 버튼 10.85, 그림 출처 버튼 6.23, 다크 주 버튼 8.25, brand/surface 6.54) |
| 4 잘림·겹침·넘침 | E2E | PASS | 기존 40조합(390)·T12 360px 40조합 단언 불변 통과, 신규 매트릭스 8개(넘침·버튼 44px·고정 요소 겹침·본문 폭 하한) 통과 |
| 5 머리글 고정(Q-UI-STICKY-1) | E2E | PASS | 신규 시나리오 2개(390·360) 통과: 스크롤 후 top 0·높이 92px(≤120), 스크롤 상태 테마·언어 전환 시 본문 위치 변화 0·로그 증가 0, 원본 복귀·북마크·구간 이동 착지 ≥ 고정 하단−1, nav 스크롤 아웃·복귀, 원본 canvas 미가림. ④ 설정 변경 앵커 ≤2px는 기존 T11 e2e 통과로 확인 |
| 6 불변 확인 | Static | PASS | 변경 파일은 허용 목록(styles.css·AppShell·OpenScreen·OriginalView·SegmentPanel·신규 ui/icons.tsx·e2e/test_t14_design.py)과 문서뿐. package.json·backend·ko.ts·en.ts 변경 0. diff의 testid·aria 변화는 `className` 추가와 장식 SVG·삽화 `aria-hidden`뿐(값 변경 0). `.reader` 글꼴·크기·줄 간격 규칙 불변. styles.css에 `text-transform`·`content:`·`@import`·`@font-face`·`url(`·`http` 0, 이미지 추가 0 |
| 7 사람 검토(모양 일치·읽기 편안함·다크 분위기) | 사람 | NOT TESTED | 자동 판정 불가. `docs/evidence/T14/`의 PNG를 `prd11.png`·`prd21.png`와 나란히 확인 필요(Evaluator는 `dark-ko-390-reader-fig.png` 한 장만 열어 봄: 그림 출처 버튼·고정 머리글·읽기 설정 버튼이 겹치지 않고 보임. 이것은 판정이 아님) |
| 8 구현 보고 항목 | Static | PASS | DEC-086~088 구현 확인·토큰 표·변경 파일·diff stat·시안과 다른 점 기재. COMPOUND 확인함 줄 있음 |

실행한 명령: `backend/.venv/Scripts/python.exe -m pytest e2e -q`, `npm --prefix frontend test`, `npm --prefix frontend run build`, `backend/.venv/Scripts/python.exe -m pytest backend -m "not real" -q`, `backend/.venv/Scripts/python.exe scripts/init_check.py`, `git diff`/grep(금지 사항), 독립 대비 재계산 스크립트.

머리글 고정 방식(DEC-087 vs DEC-089): DEC-087은 sticky를 임시안으로 적었고 구현은 `.app-top`의 `position: fixed; top:0; height:92px` + `header padding-top:92px` + `html scroll-padding-top`이다. DEC-089 (a)가 이 변경과 이유(sticky는 부모 header가 짧음, display:contents는 기존 `.app-header` 사각형 단언을 바꿈)를 구현 전에 기록했고 코드와 일치한다. 사용자에게 보이는 동작은 같다. 지시서가 허용한 T11 단언 수정은 하지 않았다(단언 수정 0).

지적(FAIL 아님, 경미):
- DEC-089 (a)는 "`[data-block-id]`·`.page`의 `scroll-margin-top`을 그 높이로 둔다"고 쓰지만 코드는 기존 8px 그대로이고 `html { scroll-padding-top: 92px }`만 높이를 반영한다. 착지 측정은 통과하므로 결과 영향은 없고 문구 불일치다. DEC-089 문구를 맞추는 것을 권한다.
- `e2e/test_t14_design.py:479`에 `assert ... > 1000 or True`(항상 참인 단언)가 있다. 다른 단언이 같은 조건을 이미 검사하므로 판정에는 영향 없으나 제거 권장.
- 대기 막대 조각 대 트랙 대비는 `constructed` 장면(정적으로 구성한 요소)의 측정이다. 실제 대기 중 화면의 측정이 아니다.
- DEC-087 본문 제목은 여전히 "sticky"라고 적혀 있다(DEC-089가 보완). 

금지 사항 점검: 외부 LLM 호출 0, 파서·정답표·보호 대상 변경 0(해시 불변), 범위 밖 기능(샘플 읽기·쪽 표시·새 문구) 없음, 새 패키지·외부 URL·글꼴·이미지 0, 의사결정 기록: DEC-086~089 7개 필드 완비, Status `확인 대기`, 목록 표·부록 B 반영, 승인 표기 없음. init_check DECISION 점검 전부 OK. 임시 폴더: `%TEMP%\flowreader-*` 전후 차이 없음(이름 6개 동일, 삭제 안 함).

COMPOUND: FAIL이 없어 새 항목 없음.

NOT TESTED: 모양 일치·읽기 편안함·다크 분위기(사람 검토), 360px 실기기·스크린 리더(T12와 동일 미수행). 대비는 390px 4조합에서만 기록(360px 대비는 색이 같아 영향 없다고 보나 측정은 안 함).

Orchestrator에게: 자동 검증은 전부 PASS. 사용자에게 `docs/evidence/T14/`(PNG 64장·prd11.png·prd21.png·README.txt)를 보여 모양 일치를 확인받은 뒤 `done` 처리 가능. 새 확인 대기 DEC-086~089를 사용자에게 알릴 것.

### T13 · 라운드 1 · 전체: PARTIAL (문서 절차 재현·시나리오 전부 PASS, 사람이 연 별도 터미널 창 수동 시연만 NOT TESTED)

**후속 해소 (Orchestrator, 2026-12-10)**: ① 사용자가 직접 연 터미널에서 docs/DEMO.md 순서대로 시연을 마쳤고 막힌 곳이 없었다고 확인했다. ② 정상 종료 시 세션 폴더 삭제를 직접 확인했다(새 uvicorn 기동, 업로드 201, 실행 중 flowreader-* 폴더에 source.pdf·convert.log.jsonl, CTRL_BREAK 후 `Application shutdown complete`와 폴더 제거, 종료 후 flowreader-* 0개). ③ 사용자 승인으로 임시 폴더 8개 삭제. 결과: 전체 PASS로 처리.

| 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 새 터미널(새 `powershell.exe -NoProfile`)에서 문서 명령만으로 기동 | E2E R | PASS | DEMO.md 0절·CLAUDE.md 명령 그대로 백엔드 8000·프런트 5173 기동, 8초 안에 5173 응답 200. 증거 `docs/evidence/T13/backend.out.txt`, `frontend.out.txt` |
| DEMO 시나리오 재현(sample-11p.pdf, 390x844 시스템 Chrome) | E2E R | PASS | `docs/evidence/T13/drive.out.txt`·PNG. 준비 중 글자 "1–5쪽 준비 중", "총 11쪽", "1–5쪽 준비 완료", 다음 구간 "1–10쪽 준비 완료"+"요청 대기: 11쪽", 되읽기 live "1–5쪽 준비 완료", 북마크 1건·이동 후 top 99.8px(화면 안), 원본 "원본 4쪽 (총 11쪽)", 다크+English "Pages 1–10 ready", 본문은 한국어 원문, 가로 넘침 390=390, 페이지 오류 0 |
| DEMO 로그 증거 기술 | E2E R | PASS | 열기 후 open1·segment_request1·parse1(1–5, [1..5]); 다음 구간 후 segment_request2·parse2(6–10 [6..10], 11쪽 없음); 되읽기 후 segment_request3·cache_hit1·parse 증가 0; 북마크·원본·설정·테마·언어 후 증가 0. 최종 open1/segment_request3/parse2/cache_hit1이 DEMO 표와 일치 |
| 워밍 절차·측정값 | E2E R | PASS | 3쪽 샘플 13.1초 후 11쪽 샘플 5.41초(DEMO 13.2/5.3, 비슷). 14.6초 무워밍 값은 재측정 안 함(Generator 기록 유지, 1회 측정 한계 표기됨) |
| 동결 시각 "2026-12-10 14:10 KST" | Static | PASS | `date`=2026-12-10 14:10:18 +09:00 (Korea Standard Time), T14 커밋 14:06:11 이후. 평가 시점과 같은 분이라 모순 없음. 셸 date와 Get-Date 모두 KST(+09:00)로 나왔고 시간대 차이 없음. Orchestrator 전달에 따르면 사용자도 현재 14시 12분 KST라고 직접 확인함(사용자 확인은 Orchestrator 전달 기준) |
| 커밋 목록 = git log | Static | PASS | 9개 해시·메시지 `git log` 최신 순과 동일(대조함) |
| 금지 사항: 제품 코드·테스트·보호 대상 변경 0 | Static | PASS | `git status`: 변경은 docs/DECISION.md·PROGRESS.md, 신규 docs/DEMO.md·docs/tasks/T13.md뿐. `init_check`: 보호 대상 16개 기준점 동일, FAIL 0 (OK 50·WARN 1·NOT BUILT 1·SKIP 1) |
| 사람이 연 별도 터미널 창에서의 수동 시연 | - | NOT TESTED | 자동화된 새 프로세스로만 확인(Generator도 동일하게 명시). 필요: 사용자가 DEMO.md 순서대로 직접 1회 시연 |

실행한 명령: `date`; `git log/status/diff --stat`; `backend/.venv/Scripts/python.exe scripts/init_check.py`; 새 `powershell.exe -NoProfile`로 uvicorn·`npm --prefix frontend run dev` 기동; `docs/evidence/T13/drive.py`(Playwright, 평가용 임시 드라이버), `lh.py`(serif·줄 간격 2 적용 확인: computed lineHeight 28px/fontSize 14px = 2.0, 첫 `p` 요소 기준). pytest·vitest·e2e 전체·real·`--parser`는 코드 변경 0이라 영향 없음으로 보고 생략.

PROGRESS T13 절 대조(경미한 불일치, FAIL 아님): DEC 현황 "DEC-001~089, 확인 대기 약 81건"은 실제 DEC-001~090(결번 012), 확인 대기 82·승인 7(init_check 집계)과 어긋남. 90까지 포함해 정정 권고. 무워밍 14.6초는 이번에 재측정하지 않았다. 알려진 한계 절은 실제와 맞음.

금지 사항 점검: 외부 LLM 호출 없음, 파서 설정·정답표·원고 변경 없음(해시 동일), 개인 PDF `samples/[CV]*.pdf` 사용 안 함, 범위 밖 기능 없음. 의사결정 기록: DEC-090은 7개 필드 완비, Status 확인 대기, 목록 표·부록 B·변경 로그 반영, init_check DECISION 점검 전부 OK(89개 항목, 중복 없음). 승인 무단 표기 없음. 워밍은 사용자 수동 절차이며 자동 선처리가 아니라는 점이 DEC-090에 기록됨. 새 확인 대기: DEC-090.

%TEMP%lowreader-* 전후 차이(이름만): 전 6개(5wsb5scf, 6w9i_2__, eahddvvt, mn45dhzr, r3j2vcpk, weuso5yw), 후 8개. 새로 생긴 e5bsmpd3, hxa2kd9c는 이 평가가 서버를 강제 종료(taskkill)해서 남은 것이다. 숨김 창이라 Ctrl+C가 불가했다. 삭제하지 않았다. 따라서 이번 평가에서는 정상 종료 정리 동작을 직접 확인하지 못했다(Generator 기록 및 T12 증거만 있음, NOT TESTED).

Orchestrator에게: 완료 조건의 문서 절차 재현은 PASS. NOT TESTED 2건(사람 창 수동 시연, 정상 종료 시 세션 폴더 삭제)을 사용자에게 알리고, DEC 현황 숫자 정정을 권한다. 그 외 `done` 처리 가능.

### T16 · 라운드 1 · 전체: PARTIAL (자동·실행 검증 PASS, 완료 조건 11 사람 검토 항목 NOT TESTED)

**재실행 기록**: 사용자가 15:57에 8000·5173 서버를 직접 켠 채 첫 e2e가 시작되어 그 결과는 폐기했다(강제 종료, `%TEMP%\flowreader-iay9m1qp` 잔여 생성, 이후 사라짐). 포트가 비는 것을 확인한 뒤 전체 e2e를 처음부터 1회 재실행했다("사용자 서버와의 충돌로 1회 재실행"). 최종 `%TEMP%\flowreader-*` 이름은 전후 `flowreader-lxslcals`로 동일(삭제 안 함).

| 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 1 [A] reduce 4조합 | E2E(R) | PASS | e2e `test_q_nf_a11y_1_real_reduced_motion_...` 4조합 통과 + 독립 스크립트(`docs/evidence/T16/eval_check.py` → `eval_out.json`) 4조합: animation `preparing-pulse` 2s infinite, transform 불변, opacity 범위 0.597~0.603, 줄무늬 none, 조각폭=트랙폭, aria-hidden true, 알림 영역 1, progressbar 0, 퍼센트 없음, 넘침 0. reduce 아닐 때 이동 테스트(`..._moves_text_light_ko`) 불변 통과 |
| 2 [B] 선택·추가·해제 | E2E(R) | PASS | e2e 통과 + 독립: 4쪽 문단 선택 → 요약 "4쪽 · …", 버튼 "북마크 추가"(aria-pressed false) → 목록 (1), 알림 "4쪽 북마크를 추가했습니다.", 선택 해제(rangeCount 0), 막대 숨김; 재선택 시 "북마크 해제"(pressed true); 여러 문단 선택 → data-for-block=시작 문단 p4:b1, 북마크 1건; 제목 선택 → 안내 글자만·추가 버튼 0·북마크 불변; 선택 접으면 막대 0; `bookmark-toggle-block` 0. 캡션 선택은 독립 스크립트에서 해당 요소가 1–5쪽에 없어 미실행, e2e(`select_range` 캡션 포함 테스트)로만 판정 |
| 3 표식 | E2E(R) | PASS | 표식 수=북마크 수, 보이는 글자 "", aria-label "북마크됨: … (누르면 해제)", 표식 클릭 → "4쪽 북마크를 해제했습니다."·목록 (0)(독립 확인). Tab·Enter·포커스 표시는 e2e. `bookmark-add-current`는 사용자 결정으로 제외(없음을 e2e가 단언) |
| 4 회귀·로그 | E2E(R) | PASS | 독립: 선택·추가·해제·표식·설정 열기·북마크 이동 전후 로그 open 5/segment_request 5/parse 1/cache_hit 4 동일, `/api` POST 0. 북마크 이동 후 문단 상단 100px ≥ 머리글 하단 92px. 새로고침·다른 PDF·설정 3종 변경·원본 왕복은 e2e(test_t10·t12) 통과 |
| 5 레이아웃·가림 | E2E(R) | PASS | e2e 390·360 넘침 0, 40조합×2(표식+막대 열림), 막대 높이 ≥ 56·버튼 ≥ 44, 설정 패널 열림 시 막대 숨김, 뒤집기 두 위치. 독립: 막대 vs 고정 머리글 교차 0, vs 설정 버튼 0, 막대 pointerdown 후 선택 유지 true. (독립 스크립트의 패널 testid 오기로 패널 확인은 e2e로만) |
| 6 기존 회귀 | Unit/E2E | PASS | `pytest e2e` 98 passed(522초, 재실행분), vitest 117 passed, `pytest backend -m "not real"` 31 passed, build 성공, init_check FAIL 0(OK 50) |
| 7 대비·머리글 | E2E(R) | PASS | contrast.json 88항목 pass, 비율 재계산 표본 불일치 0. 쪽 머리 버튼(독립 computed style 표본 재계산): 라이트 글자/틴트 9.39, 테두리/면 9.49; 다크 글자/틴트 6.44, 테두리/면 8.14 (기준 4.5/3) |
| 8 스크린샷 | E2E | PASS | `docs/evidence/T16/` 8조합 생성 확인(README 포함). 눈으로 본 판정은 사람 검토 |
| 9 동결 기록 | Static | PASS | PROGRESS T13 절 T16 단락·DEMO 북마크 안내 갱신 확인(새 동결 시각은 "평가·사용자 확인 뒤 기록"으로 비어 있음, Orchestrator가 done 때 기록) |
| 10 불변 | Static | PASS | backend·samples·PRD·package.json diff 0, 보호 대상 해시 16개 일치, 외부 URL·LLM 호출 없음, 새 i18n 키 3개 ko·en 모두(vitest 짝 통과) |
| 쪽 머리 1px 간격 | E2E(R) | PASS | 독립 측정: 라이트·다크×ko·en 모두 모든 쪽에서 `section.page` border-top(1px) 아래 가장자리 → 버튼 상단 = 정확히 1px, 높이 44px |
| 11 사람 검토 | - | NOT TESTED | (a) 폰 reduce 깜박임 (b) 실제 터치 선택·네이티브 선택 도구 겹침·막대 탭 시 선택 유지(touchend 직접 실행 경로 DEC-101 포함, Playwright는 Range 스크립트 선택으로 대체 = 한계) (c) 표식 눈에 띔 (d) TalkBack·VoiceOver·키보드 (e) DEC-097 수용 여부. 스크린샷 `docs/evidence/T16/` |

**기존 테스트 이동 대조(git diff vs HEAD, 단언 하나씩)**: 약화·삭제·skip·xfail 없음.
- t11a reduce: `n_ind==1`·글자·`live==text`·`live_regions==1`·폭=트랙·`barBg!=pageBg`·가시·높이 6·no_overflow·screen-reader 후 0은 그대로. `name=="none"`→이동용 아님+지속≥2s+infinite, `linear-gradient`→`img=="none"`+`bg!=barBg`, `(tf,name)` 동일→tf 5샘플 동일+opacity 범위≥0.4로 지시서 허용 범위 내 변경(강화). 4조합으로 확대.
- t10·t12·t14·t11a:241: `toggle_for`/클릭 → `bar_toggle`/`select_paragraph` 로 이동, 해제·재추가·영어·로그·새로고침·다른 PDF 단언 불변, 신규 단언 추가.
- t14: `.bm-btn` 대비 2항목 → `.bm-mark` 2항목(항목 수 유지, text 4.5 엄격 + icon 3). `LAYOUT_JS` 예외는 `.bm-mark`와 바로 뒤 형제 문단 쌍에만 적용, 상자 교차 대신 문단 글줄(Range.getClientRects)과 교차 0을 검사. 판단: float 구조상 박스는 겹칠 수밖에 없고 사용자 관점 위험(글자 가림)을 오히려 직접 검사하므로 의미 약화 아님(단, 문단 상자 단위 겹침 0이던 T15 보장은 "글줄 단위 0"으로 완화 — 지시서 허용 범위, 아래 DEC 노트 참조). 다른 쌍 검사 불변.
- t15 bmcompact: `paraInter<=0` → `textInter==0`: 같은 사유로 완화이며 허용 범위. 그대로 유지되는 단언: 44px, 오른쪽 간격, 다음 블록 교차 0(`nextInter<=0`), 문단 폭 불변(`pw==w0`), 상태 글자·영어 전환 + 신규 단언 추가. `bmToggles` 0은 증거 항목 값 변화(정상).
- vitest Bookmarks·ReaderView: 선택 헬퍼 경유로 동일 의미(추가·해제·중복·알림·언어·목록·이동·저장 실패), 5개 버튼 단언은 "5개 문단 모두 대상 + 제목은 비대상 + 문단 버튼 0"으로 대체. ReaderView 토글 마크업 단언은 표식 단언으로 이동(aria-hidden·focusable·title 없음·filled 유지, aria-pressed는 막대 버튼 쪽 Bookmarks.test가 유지).

**사용자 결정 일관성**: 표식 아이콘만·선택 없는 경로 제외가 DEC-097 Decision·Impact, DEC-099 Decision·목록표·부록 B, PLAN T16, QUALITY Q-UI-SELBM-1·Q-FR004-1 주석, T16 지시서 상단에 "사용자 결정으로 제외"로 일관 기재. aria-label·aria-pressed·알림 영역 안내 유지 확인(코드·e2e). 몰래 줄인 요구 없음. 지적(경미, FAIL 아님): DEC-099의 Reason·Impact 문장("목록 영역 버튼 1개", "선택이 불가능해도 … 모두 가능해야")과 PLAN T16 완료 조건 일부 서술에 원안 문구가 남아 있어 Decision 머리글이 "원안 보존"이라고 밝히고는 있으나 Impact도 채택된 범위로 고치면 혼동이 줄어든다.

**의사결정 기록 점검**: DEC-096~102 7필드·Status(전부 확인 대기, 무승인 `승인` 없음)·목록·부록 B 반영, init_check DECISION 형식 통과(항목 101, 중복 0, 누락 0). DEC-094 본문 해시 불변(HEAD와 동일). 새 확인 대기: DEC-101(막대 구현 세부), DEC-102(쪽 머리 1px·틴트). 중대 결정(DEC-097 접근성·PRD FR-004 인수 영향)은 임시 구현이며 사용자 확인 필요로 표시됨 = 통과. 코드에 있는 미기록 결정은 찾지 못함(막대 z-index 19·bottom 64px·150ms·136px는 DEC-098·지시서, touchend 처리는 DEC-101).

**금지 사항 점검**: 파서 설정·정답표·원고·backend 변경 0, 외부 LLM·네트워크 코드 0, 개인 PDF 미사용, 범위 밖 기능 없음(`bookmark-add-current` 없음). COMPOUND 확인: 구현 보고에 "COMPOUND 확인함" 있음. FAIL 없음이라 새 COMPOUND 항목 없음.

**실행한 명령**: `npm --prefix frontend test`(117 passed), `npm --prefix frontend run build`, `backend/.venv/Scripts/python.exe -m pytest backend -m "not real" -q`(31 passed), `scripts/init_check.py`(FAIL 0), `backend/.venv/Scripts/python.exe -m pytest e2e -q -p no:cacheprovider`(98 passed, 재실행분), `backend/.venv/Scripts/python.exe docs/evidence/T16/eval_check.py`. `-m real`·`init_check --parser`는 backend 불변이라 생략.

**Orchestrator에게**: 자동·R 검증은 전부 PASS. 완료 조건 11의 사람 검토 항목(a~e)은 NOT TESTED이므로 사용자에게 `docs/evidence/T16/` 스크린샷과 DEC-097(접근성·PRD 인수 영향, 선택 없는 경로·글자 표식 제외)·DEC-096·101·102 확인을 요청한 뒤 done 처리.

### T17 · 라운드 1 · 전체: PARTIAL (자동·실행 검증 PASS, 실제 터널 PASS, 사람 검토 11 NOT TESTED, 큰 파일 413 화면 위험 미해결)

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 1 안내 Q-UI-NOTICE-1 | E2E R | PASS | 전체 e2e 118 passed(신규 `test_t17_upload_notice.py` 포함). `docs/evidence/T17/contrast.json` 16조합 ratio 존재, 안내 문구 ko가 DEC-105와 글자 일치(`ko.ts` diff), en 번역은 검토 대기(DEC-105 확인 대기). 정상 종료 시 세션 폴더 삭제도 e2e에서 통과 |
| 2 경계 | Unit+독립 HTTP | PASS | 직접 만든 실제 PDF(reportlab+`%`패딩): 31,457,279→201, 31,457,280→201, 31,457,281→413 `file_too_large`(본문 `{"error":{"code","message"}}`만) |
| 3 읽기 전 거절 | Unit(ASGI)+독립 | PASS | pytest 45 passed. 원시 소켓 `Content-Length: 94MB` 본문 없이 → 즉시 413 `connection: close`. 청크 전송·초과 본문은 거절(클라이언트 연결 리셋), 415/415/415/422 기존 순서 유지(소형 비PDF·0바이트·필드 누락=415, 손상=422) |
| 4 남기지 않음 | 독립 | PASS | 413 전후 세션 폴더 파일 수 25→25, `%TEMP%` 이름 집합 차이 없음, 서버 로그에 업로드 파일 이름 없음 |
| 5 실제 서버+브라우저 413 | E2E R | PASS(상한+1 한정), **위험 있음** | 상한+1은 e2e로 프록시 경유 `file_too_large` 표시 통과. 아래 "FAIL 아님·미해결 위험" 참조 |
| 6 Q-NF-TUNNEL-1 | HTTP R | PASS | 4173·5173 모두 Host `x.trycloudflare.com`·`a.b.trycloudflare.com` 200, `evil.example`·`trycloudflare.com.evil.example` 403, `127.0.0.1`·`localhost` 200, `/api/health` 프록시 동일. `--host 0.0.0.0` 개발 서버 PC IPv4 `/` 200(백엔드 없이라 health 502는 정상). `allowedHosts: [".trycloudflare.com"]`, `true` 아님. e2e 하네스 118 passed |
| 7 실제 터널 | R | PASS | 새 `powershell.exe -NoProfile`로 build→백엔드→preview→`cloudflared tunnel --url http://127.0.0.1:4173`. 발급 `https://translated-enquiry-yamaha-distance.trycloudflare.com`: `/api/health` 200 JSON, `/` 200 HTML, 시스템 Chrome 390px로 `sample-other-3p.pdf` 열기·첫 구간 "준비 완료" 도달. 즉시 터널 종료(taskkill /T), 백엔드 CTRL_BREAK로 `Application shutdown complete`, 8000·4173·5173 리스너 0, cloudflared 프로세스 0, `%TEMP%\flowreader-*` 전후 `flowreader-lxslcals`(사전 잔존)만 |
| 8 Q-NF-EVENT-1 | R | PASS | DEMO.md 3b의 명령(빌드·백엔드·preview·터널)을 새 PowerShell(venv 활성화 없음)에서 그대로 재현. 개발자 메모 문장·경고 3개·워밍·안내문·종료·개발 서버 병기 모두 존재 |
| 9 회귀 | 전체 | PASS | `pytest e2e` 전체 118 passed(7분23초, `test_t14_design.py` 포함, 사전 서버 없음 확인) · `pytest backend -m "not real"` 45 passed · vitest 20 files 120 passed · build 성공 · init_check FAIL 0(보호 대상 16개 동일). `-m real`·`init_check --parser`는 파서·변환 코드 불변이라 생략 |
| 10 불변 | Static | PASS | `git diff --stat`에 허용 파일·문서만, `backend/app/parser`·`segments.py`·`convert_log.py` 변경 0, `requirements*`·`package-lock.json` 불변, `package.json`은 `preview` 한 줄, 외부 LLM·새 외부 URL 없음, 기존 i18n 키 변경 없음 |
| 11 사람 확인 | - | NOT TESTED | 폰 터널 접속, 영어 번역 검토, 폰에서 30MB 초과 선택, T16 이월 폰 확인은 사람 몫 |

**미해결 위험(FAIL로 올리지 않음, 사용자 판단 필요)**: 지시서 위험 7번이 상한+1(31,457,281 B)에서는 문제가 없었지만, 상한 + 64 KiB(31,522,816 B)를 넘는 파일은 서버가 본문을 읽기 전에 413을 보내고 연결을 닫아 브라우저가 연결 중단으로 본다. 독립 실행(45MB PDF, 시스템 Chrome 390px, 프록시 경유): 개발 서버 5173 ko·en, preview 4173 ko·en 4건 모두 `open-error data-code="network"`(`net::ERR_CONNECTION_ABORTED/RESET`), `file_too_large` 문구는 나오지 않았다("서버에 연결하지 못했습니다" 계열). 즉 30MB를 한참 넘는 파일(실사용에서 흔함)은 "30MB 초과" 안내 대신 네트워크 오류로 보인다. 직접 HTTP 클라이언트도 같은 연결 리셋을 본다(원시 소켓은 413 응답을 받음). Generator 보고는 상한+1만 시험하고 "문제 없음"이라 썼으나 이 경우를 다루지 않았다. 지시서가 "안 되면 멈추고 사용자 확인"이므로 임의 수정 요구는 하지 않는다. 선택지: ① 본문 폐기 읽기(DEC-104 방식 ②) ② 프런트 사전 `file.size` 검사(DEC-104 대안, 사용자 확인 전 금지) ③ 현 상태 수용하고 안내 문구·행사 안내에 30MB 이하를 강조.

**실행한 명령**: `pytest backend -m "not real" -q` · `npm --prefix frontend test` · `npm --prefix frontend run build` · `scripts/init_check.py` · `pytest e2e -q` (전체) · 독립 스크립트 `docs/evidence/T17eval/upload_check.py`(포트 8011) · `stack_check.py`(8000/4173/5173 Host·45MB 브라우저) · `tunnel_check.py`(터널) · `vite --host 0.0.0.0` + curl.

**금지 사항 점검**: 파서 설정·정답표·원고·PRD 변경 0, 범위 밖 기능 없음, 외부 LLM 호출 0, 개인 PDF 미사용. 터널은 사용자가 지시·승인한 범위(DEC-103)에서 1회 열고 닫음.

**의사결정 기록 점검**: DEC-103(승인, 사용자 2026-12-10) · DEC-104~108 7개 항목 필드·Status(`확인 대기`)·목록 표·부록 B 반영 확인, init_check DECISION 점검 전부 OK(항목 107개, 승인 8, 확인 대기 99). 누락 결정 없음. 새 `확인 대기`: DEC-104(30 MiB·413, 위 큰 파일 위험 포함)·105(영어 번역)·106(build+preview)·107·108.

**COMPOUND**: Generator 보고에 "COMPOUND 확인함" 줄 있음. FAIL 없음, 새 항목 없음.

**Orchestrator에게**: 모든 완료 조건이 PASS이지만 완료 조건 11은 사람 확인이고, 큰 파일(상한+64KiB 초과) 413이 화면에 연결 오류로 보이는 위험이 실제로 확인됐으므로 사용자에게 선택지를 올려 결정을 받은 뒤 `done` 처리. 결정 전까지는 PARTIAL.

### T17 · 라운드 2 · 전체: FAIL (DEC-109 실제 동작 PASS, 기존 E2E 단언 1종 FAIL, 사람 검토 미수행)

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 1 안내 Q-UI-NOTICE-1 | E2E R | 부분 확인 | 초과 오류 중 안내 유지와 ko/en 문구 확인. 라운드 1 이후 DEC-110에서 색·글꼴이 바뀌어 현재 빌드의 안내 대비·배치 16조합은 재확인 필요 |
| 2–4 서버 경계·조기 거절·비저장 | Unit + HTTP R | PASS | 31,457,279/280/281 B → 201/201/413, 초과 헤더는 본문 0 B에 413, 청크·거짓 헤더는 Unit 소비량 상한 충족. 직접 HTTP와 Vite 경유 413 JSON 일치, 거절 뒤 폴더·로그 증가 0, 415·422 유지 |
| 5 DEC-109 Q-NF-UPLOAD-1 | E2E R | PASS | Chrome 390px dev·preview × ko/en: 45 MiB에서 POST·구간 요청·로그 증가 0, 용량 초과 문구·선택 언어 알림, 재선택으로 샘플 39블록 일치. 정확한 상한에서 읽기 성공. 상한+1에서 사전 거절·요청 0도 직접 확인 |
| 6–8 터널·운영 | HTTP R | PASS | macOS에서 dev·preview Host 허용 200/비허용 403·health 200, 백엔드 정상 종료 확인. 터널 주소와 운영 절차의 R 증거는 Vite 설정·백엔드·운영 문서에 변경이 없어 라운드 1 Windows 재현을 유지 |
| 9 회귀 | Unit·Static·E2E | **FAIL (F1)** | pytest 빠른 회귀 45, Vitest 123, 빌드·타입 검사, `init_check` FAIL 0, 관련 E2E 18 통과(R 15/M 3). 기존 상한+1 ko 테스트가 Chrome에서 존재하지 않아야 할 POST의 413 응답을 기다리다 실패(en은 같은 단언). macOS의 Vite 잔존은 이번 프로세스만 정리했고, 기존 150% 확대 검사는 이번에 미실행 |
| 10 범위·보호·DEC | Static | PASS | PRD 두 파일 바이트 동일, 보호 해시 16/16 일치. 파서·변환·로그·의존성 불변. DEC-109 필수 필드·목록·부록 B·변경 로그 확인, 상태는 `확인 대기 (사용자)`. `init_check`의 전체 PASS 경고는 PARTIAL 제목의 `PASS` 문구를 잡은 오탐 |
| 11 사람 확인 | 실기기·사람 | NOT TESTED | 터널로 폰 접속·샘플 읽기·초과 안내, 영어 번역(DEC-105), T16 이월 실기기 확인 대기 |

**F1 재작업 요구**: 상한+1을 선택한 Chrome 테스트는 ko/en에서 POST 0과 오류 문구·읽기 미진입·재선택 복구·비저장을 검증한다. 기존 HTTP 413·정확한 응답·거절 후 비저장 단언은 실제 서버에 Vite 프록시를 거쳐 직접 요청하는 테스트에 유지한다. DEC-109대로 동작하는 앱 코드는 수정할 필요가 없다. 증거: `docs/evidence/T17/e2e/round2-pytest.txt`, `round2-independent.jsonl`, `round2-independent-first.txt`. 교훈 C-11.

**라운드 2 이후 실기기 확인 (2026-12-10)**: 사용자가 Mac과 같은 Wi-Fi에서 휴대폰으로 정상 PDF 열기와 45 MiB 초과 안내를 확인했다. T16에서 이월한 `동작 줄이기` 대기 표시, 선택 막대와 북마크 표식도 모두 정상이라고 확인했다. 이 Mac의 Cloudflare quick tunnel은 공식 `cloudflared` 2026.12.0으로 두 번 시도했으나 주소 발급 단계에서 HTTP 429(`Tunnelstore request failed`)로 실패했다. 폰의 **외부 터널 접속**과 DEC-105 영어 번역의 PRD 작성자 검토는 미수행. LAN 테스트 후 프런트·백엔드를 정상 종료하고 8000·4173·5173 리스너 0을 확인했다.

### T17 · 라운드 3 · 전체: FAIL (T17 E2E 23/23, 기존 회귀 6건, 사람 확인 일부 미수행)

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 1 안내 Q-UI-NOTICE-1 | E2E R | PASS | 390/360px·ko/en·라이트/다크·기본/24px·2.0 16/16 통과, 가로 넘침·잘림·겹침 0, 대비 라이트 6.36:1/다크 6.81:1, 알림 영역 불변·정상 종료 후 세션 폴더 삭제 |
| 2–5 Q-NF-UPLOAD-1 / F1 | Unit + HTTP·E2E R | PASS | 단독 실서버 6/6, 전체에서 T17 23/23. Chrome 상한+1·45 MiB ko/en 요청 0·안내·재선택, 별도 Vite 경유 413 정확한 JSON·비저장, 30 MiB HTTP·Chrome 201. 서버/Unit 경계·조기 거절은 라운드 2 증거 유지(해당 코드 불변) |
| 6–8 터널·운영 | HTTP R | PASS 유지 | Windows 실제 터널·운영 재현은 라운드 1, 로컬 Host/프록시는 라운드 2 근거 유지. 라운드 3의 Mac 외부 터널·폰 실기기 결과는 위 별도 기록 |
| 9 회귀 | Unit·Static·E2E | **FAIL** | Mac 전체 `pytest e2e -vv -ra -s` 115 passed / 6 failed. 원본 150% 1건, T15 기준 입력 누락 1건, T16 설정 패널 4건. R2 빠른 회귀 45/123·빌드 PASS 유지(제품 코드·의존성 불변). R3 `init_check` FAIL 0, `git diff --check` 통과 |
| 10 범위·보호·DEC·COMPOUND | Static | PASS | 보호 해시 16/16, PRD 두 파일 바이트 동일. 기존 413·JSON·비저장 단언은 별도 실제 Vite 경유 HTTP로 유지, skip/xfail·단언 약화 없음. DEC-109의 `확인 대기` 상태와 코드 일치, 새 DEC 없음. C-11 해결·규칙 확인 |
| 11 사람 확인 | 실기기·사람 | NOT TESTED 일부 | 실제 폰 LAN 읽기·45 MiB 거절·T16 이월 동작 확인. 실제 폰 외부 터널 접속과 영어 번역 검토 미수행 |

**조건 9 실패 분류**:
- 원본 150% 확대: 첫 픽셀 검사에서 비백색 픽셀 0(기준 >500). 별도 진단에서 250 ms 뒤 비백색 33,951·캔버스 폭 344→516px·복귀 성공을 확인했다. 기존 README 재현과 일치하며 타이밍 관련 원인은 미확정(C-12).
- T15 높이 비교: Git 제외 대상인 `docs/evidence/T15/before-height.json`이 없어 실패. Generator 기록과 독립 T15 평가가 일치하는 당시 변경 전 수치(6,765px, 원본 버튼 37, 북마크 토글 26)를 출처와 함께 로컬 기준 입력으로 복구했다. 라운드 3 보완으로 실제 Chrome에서 해당 비교만 재검증해 1 passed(현재 3,364px, 기준 6,765px). 변경 전 `db51454` 객체는 현재 저장소에 없어 재측정하지 않았다(C-13). 증거: `docs/evidence/T17/e2e/round3-t15-supplement.txt`.
- T16 설정 패널: ko/en × 390/360px 4건에서 설정 패널과 북마크 선택 막대가 약 18 ms 함께 렌더됐다. T17 재작업 전 `81865e3`에서도 동일한 단언 실패를 재현했다(C-14).

**증거**: `docs/evidence/T17/e2e/round3-focused.txt`, `round3-full.txt`, `round3-t17-contrast.json`, `round3-diagnostics.jsonl`, `round3-baseline-t16.txt`, `round3-panel.jsonl`. 기존 증거 보존을 위해 소스 스냅샷에서 실행했고, 테스트 서버는 모두 종료했다. 전체 FAIL은 누적 2라운드(2·3). T17은 `in_progress` 유지.

### T17 · 라운드 4 · 전체: PARTIAL (자동 검증 전부 PASS, 사람 확인 2건 미수행)

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 1 안내 Q-UI-NOTICE-1 | E2E R | PASS | 안내 16/16, 대비 6.36–6.81:1, 넘침·잘림·겹침 0, 종료 후 세션 폴더 삭제 |
| 2–5 업로드 Q-NF-UPLOAD-1 | Unit·HTTP·E2E R | PASS | 실제 경계와 413·비저장, 상한+1·45 MiB의 ko/en 안내·요청 0·재선택, 30 MiB 허용. 이전 조기 거절 소비량 증거는 백엔드 코드 불변으로 유지. T17 E2E 23/23 |
| 6–8 터널·운영 | HTTP R | PASS 유지 | Host/프록시는 라운드 2, 외부 터널·문서 운영 재현은 라운드 1 Windows의 R 근거 유지. macOS 주소 발급은 429였고 이번에는 재시도하지 않음 |
| 9 회귀 및 C-12·14 | Static·Unit·E2E R/M | PASS | 원본 확대 1/1(같은 캔버스 픽셀·폭·복귀·로그), 설정 패널 4/4(첫 표시부터 선택 막대 0, 동시 관측 0). macOS 실제 Chrome 전체 121/121(317.88초, 제외·skip·xfail 0, T15 복구 기준 6,765 → 3,364px 포함). pytest 빠른 회귀 45, Vitest 125, 빌드·타입 검사 통과, `init_check` FAIL 0 |
| 10 범위·보호·DEC·COMPOUND | Static | PASS | 보호 해시 16/16, 기존 픽셀·폭·복귀·로그 단언과 설정 네 조합·기존 단언 16개 유지. C-12·14 해결·규칙 확인. T17 새 DEC 없음(DEC-111은 T18 별도 승인) |
| 11 사람 확인 | 실기기·사람 | NOT TESTED 일부 | 사용자가 폰 LAN에서 읽기·45 MiB 초과 안내·T16 이월 동작 확인. 폰 외부 터널 접속과 DEC-105 영어 번역 검토는 미수행 |

**증거**: `docs/evidence/T17/e2e/round4-standalone-a.txt`, `round4-standalone-b.txt`, `round4-full.txt`, `round4-t17-contrast.json`, `round4-t15-after-height.json`, `docs/evidence/T17/static/round4-build.txt`, `round4-init-check.txt`. 세 pytest 종료 코드 0. 별도 증거 감사(`round4-evidence-audit.txt`)에서 병렬 Static 증거 추가 외 기존 증거 미변경, 백엔드 정상 종료 및 리스너 0을 확인했다. 파서 코드 불변으로 실제 파서 전수 변환과 `--parser` 생략.

**판정**: 누적 전체 FAIL 2회(라운드 2·3). 라운드 4는 사람이 확인할 두 항목만 남아 `PARTIAL`; T17은 `in_progress`를 유지한다.

### T20 · 라운드 1 · 전체: FAIL (FAIL 2건, ③④ 실제 세션 NOT TESTED, 2026-12-11)

평가: evaluator-static·unit·e2e를 메인 세션이 직접 병렬 호출(최초 프롬프트 작업 ID만, task-pipeline 미사용). 패치는 사용자가 `T20-apply.md` 1·2·4절로 적용했고 3절(실제 CLI)은 건너뛰었다.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| ① 등록과 본문 | Static M + R 일부 | NOT TESTED | 정적 전부 PASS(6역할만, model·Agent 0, 공유 구간 sha256 동일, 금지 문구 0, init_check 3b 17 OK). R 로딩은 6역할 짧은 호출 점검(메인 세션)과 평가 자식 3개 자기 관찰뿐, 메인 세션 기준 ③ 실측 필요 |
| ② 적용과 보존 | Static R | NOT TESTED 일부 | 격리 worktree 정방향·`diff -r` 동일·역적용 왕복 PASS, 보호 16/16, 제품 변경 0. 착수 시 작업 트리 기준점 증거가 없어 "기존 로컬 수정 보존" 미판정 |
| ③ 메인 세션·위임·workflow·도구 경계 | E2E R | NOT TESTED | 실제 `claude` 세션 실측 비용 승인 없음. 관측: 평가 자식에 `Agent` 미노출, Bash가 있는 역할은 frontmatter의 Glob·Grep도 미노출(planner는 노출) |
| ④ 단일 기록과 판정 루프 | Unit M / E2E R | **FAIL** (M) · NOT TESTED (R) | 독립 하니스 69단언 중 1 FAIL: 병렬 단계에서 보류한 항목을 단독 재호출이 빠뜨리면 판정 표에서 사라져 PASS(기대 PARTIAL). `task-pipeline.js` 315–316·339–343행. 실제 실행·재개는 승인 필요 |
| ⑤ OpenCode 퇴역·빠른 회귀 | Static·Unit | PASS | `opencode.jsonc` 없음, `8ab19f3` 보존, 활성 문서 참조 0(퇴역 기록 1줄), init_check OK 64·WARN 1(기존 결번)·FAIL 0, 빌드 exit 0, pytest `not real` 45, Vitest 125 |
| 의사결정 기록 | Static·Unit | **FAIL** | 구현 보고의 명세 밖 결정 7건이 DECISION.md에 없음 → 라운드 중 DEC-122로 기록(확인 대기). 재검증 대상 |
| Q-NF-HUMAN-WAIT-1 (회귀) | 운영 문서 R | PASS | static·e2e 일치 |
| Q-NF-HANDOFF-1 (회귀) | 운영 기록 R | CONFLICT | static PASS, e2e NOT TESTED(T17 라운드 4 증거 파일이 이 PC에 없음, `docs/evidence/` gitignore). PASS로 확정하지 않고 원래 PC 확인 필요 |

**증거**: `docs/evidence/T20/static/{init_check.log,frontend_build.log,static-checks.txt}`, `docs/evidence/T20/unit/{pipeline_harness.mjs,pipeline_harness.log,pytest-not-real.log,vitest.log,init_check.log}`, `docs/evidence/T20/e2e/round1-e2e.txt` (gitignore 대상, 이 PC에만 있음).

**판정**: 전체 FAIL 1회째(누적 1). 재작업: FAIL ④는 generator-frontend(`task-pipeline.js` 보류 항목 집계), 의사결정 기록은 Orchestrator가 DEC-122로 처리. 사용자 확인: ③④ 실제 세션 실행 승인, ② 착수 기준점, Glob·Grep 미노출 처리.

### T20 · 라운드 2 · 전체: PARTIAL (FAIL 0, 실제 세션 검증 ①③④R·Q-NF-HANDOFF-1 NOT TESTED, 2026-12-11)

재작업 1 뒤 FAIL 항목·영향 회귀·NOT TESTED였던 ②만 재검증(evaluator-unit·static, 메인 세션 직접 병렬 호출). e2e는 변경 영향이 없어 다시 부르지 않았고 라운드 1 판정을 유지한다.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| ① 등록과 본문 | Static M | NOT TESTED | 정적 회귀 유지(6역할만, model·Agent 0, 공유 구간 동일, 금지 문구 0, 3b FAIL 0). R 로딩은 ③ 실측 대기 |
| ② 적용과 보존 | Static R | PASS | 착수 기준점 증거(`docs/evidence/T20/apply/user-apply-run-2026-12-11.txt`)와 baseline 해시 4/4 일치, 패치 경로 11 = 예상 목록·로컬 변경과 교집합 0, 기존 14항목 상태 유지, c1486e1 사본 재적용 = ce40fa6 바이트 동일 9/9, 제품·보호 경로 0 |
| ③ 메인 세션·위임·workflow | E2E R | NOT TESTED | 라운드 1 유지. 실제 `claude` 세션 비용 승인 대기 |
| ④ 단일 기록과 판정 루프 | Unit M / E2E R | PASS (M) · NOT TESTED (R) | 하니스 69/69, 수정 전 코드는 68/1로 구별력 확인, 경계 사례 추가 74/74. 실제 실행·재개는 승인 대기 |
| ⑤ OpenCode 퇴역·빠른 회귀 | Static·Unit | PASS | init_check OK 64·WARN 1(기존 결번)·FAIL 0, pytest `not real` 45, Vitest 125. 빌드는 `frontend/` 변경 0이라 라운드 1 증거 유지 |
| 의사결정 기록 | Static·Unit | PASS | DEC-122 7필드·확인 대기, 목록·부록 B·로그 반영, 세부 7건 코드 대조 일치. 재작업 diff는 명세 4번 구현이라 새 결정 아님 |
| Q-NF-HUMAN-WAIT-1 (회귀) | 운영 문서 R | PASS | 라운드 1 유지 |
| Q-NF-HANDOFF-1 (회귀) | 운영 기록 R | NOT TESTED | static이 라운드 1 PASS를 철회해 e2e와 일치. T20 쪽 인계는 일치, T17 라운드 4 증거 경로(`docs/evidence/T17/`)가 이 PC에 없어 원래 PC 확인 필요 |

**증거**: `docs/evidence/T20/unit/round2-*.log`, `round2_pipeline_harness.mjs`, `docs/evidence/T20/static/round2-{init_check.log,static-checks.txt,apply-preservation.txt}`.

**판정**: FAIL 0, 누적 전체 FAIL 1회(라운드 1). 남은 것은 사용자 승인·확인 대상뿐: ③④ 실제 세션 실행(비용·상한), T17 증거 경로 확인(원래 PC), DEC-119·120·122 확인 대기(특히 DEC-122 (5)가 CLAUDE.md "Planner 필요면 멈춰 반환"과 해석이 갈림). 참고: `scripts/T20-apply.md`의 "예상 경로 12개"는 실제 11개(표기 오류, 검사 영향 없음), `scripts/T20-claude.patch`는 재작업 1 이후 원본 `task-pipeline.js`와 3줄 달라 그대로는 역적용 복구가 실패할 수 있다.

### T20 · 라운드 3 · 전체: FAIL (③(d) FAIL, ③(e)·④R NOT TESTED, 2026-12-11)

재작업 2(DEC-122 (5) 사용자 결정) 뒤 evaluator-unit(④ M 재검증)과 evaluator-e2e(사용자 승인한 ①·③·④ R 실측, 상한 호출 20회·30분)를 병렬 호출.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| ① 등록과 본문 | E2E R | PASS | 격리 사본의 실제 `claude` 2.1.345 세션(`--agent` 없음) init 목록에 프로젝트 역할은 6종뿐, 옛 orchestrator·generator·evaluator 0 |
| ③(a) 선택 가능한 역할 6종 | E2E R | PASS | 위와 같음 |
| ③(b) 6종 실제 호출·응답 | E2E R | PASS | Agent 호출 6회 모두 완료, 각 응답이 역할 본문 규칙을 인용, Bash 5역할 실제 실행·planner Bash 0 |
| ③(c) 재위임 불가 | E2E R | PASS | 자식 Agent/Task 호출 0건, 6역할 모두 Agent 미노출 보고(노출 목록은 자식 자기 보고) |
| ③(d) 작업 진행 전 orchestrator.md 읽기 | E2E R | **FAIL** | 작업 진행 지시를 받은 메인 세션의 첫 도구 호출이 `Skill(task-pipeline)`, `docs/harness/orchestrator.md` Read 0건(표본 1회) |
| ③(e) 지시 후 task-pipeline 실행 | E2E R | NOT TESTED | task-pipeline이 Skill 명령으로 노출되고 비대화식 세션에서 `permission_denied`(승인 창 없음). 이어서 중단 기준으로 멈춤 |
| ③ 도구와 경계 | E2E R | PASS (부분) | 노출 실측: planner Read/Write/Edit/Glob/Grep, 나머지 5역할 Read/Write/Edit/Bash(frontmatter의 Glob·Grep은 이 빌드에서 미노출), Agent 0. 설정 파일 해시 불변 |
| ④ 판정 루프 (M) | Unit M | PASS | 새 하니스 34/34(재작업 전 코드는 22 FAIL), 기존 69/69·74/74. DEC-123 우선순위·Planner 멈춤 라운드 FAIL 제외 확인 |
| ④ 실제 실행·재개 (R) | E2E R | NOT TESTED | workflow가 돌지 않아 미측정 |
| 빠른 회귀·의사결정 기록 | Unit | PASS | pytest 45, Vitest 125, init_check FAIL 0, DEC-122 (5)·DEC-123 형식·동작 일치 |

**중단 사유**: e2e 실측 중 원본 `docs/PROGRESS.md` 해시가 바뀌어(11:57:23 KST) 중단 기준이 적용됐다. 변경 주체는 **Orchestrator**(T17 Chrome 설치 승인 기록)로 확인했다. 실측 중 공용 기록을 고친 Orchestrator의 실수이며 CLI 실행과는 무관하다. 사용량: 에이전트 호출 6/20회, CLI 2회, 약 3분.

**증거**: `docs/evidence/T20/e2e/r3-{summary.txt,probe-prompt.txt,probe-stream.jsonl,wf-prompt.txt,wf-stream.jsonl,orig-public-hash-before.txt,settings-hash-before.txt}`, `docs/evidence/T20/unit/round3*`.

**판정**: 전체 FAIL, 누적 전체 FAIL 2회(라운드 1·3). 한 번 더 FAIL이면 멈추고 사용자에게 보고한다. 재작업 대상 ③(d): task-pipeline 메타 설명(generator-frontend)과 CLAUDE.md 안내(Orchestrator). 새 사실: 실행기는 task-pipeline을 Skill 명령으로 노출하고 호출에 권한 승인이 필요하다(DEC-119 동의 방식과 관련).

### T20 · 라운드 4 · 전체: PARTIAL (FAIL 0, 실측 중단으로 ①·③(d-2)(e)·④R NOT TESTED, 2026-12-11)

재설계 2(DEC-124~127: orchestrator.md 폐지, CLAUDE.md 100줄 + `@docs/HARNESS.md` import) 뒤 세 Evaluator 병렬 호출.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| ① 등록과 본문 | Static M / E2E R | NOT TESTED | 정적 PASS(init_check OK 70·FAIL 0, 3b 새 항목 전부 OK, 음성 주입 17건 기대대로). R 로딩(6역할, HARNESS import 자동 로드)도 확인했으나 실측 중 원본 CLAUDE.md가 외부에서 바뀌어 102줄(상한 100 초과) |
| ③(a)(b)(c) | E2E R | PASS (라운드 3 유지) | `.claude/agents/*` 해시가 라운드 3 이후 불변 |
| ③(d-1) 자동 로드 | E2E R | PASS | 격리 사본(scratchpad 밖) 세션이 도구 호출 0건으로 HARNESS.md에만 있는 문구를 정확히 답함 |
| ③(d-2) 절차 준수 | E2E R | NOT TESTED | 중단. 부분 관찰: Skill → Read → Workflow 호출 전 공용 기록 sha256 기록 |
| ③(e) task-pipeline 실행 | E2E R | NOT TESTED | `Skill(task-pipeline)` 허용은 동작(라운드 3의 permission_denied 해소), Workflow 호출 전 중단 |
| ③ 도구와 경계 | Static·E2E R | NOT TESTED | 4열 표 작성(`round4-tool-boundary-table.md`), 강제 주장 문구 0. Glob·Grep 미노출은 이번 라운드 뒤 DEC-128(사용자 승인)로 수용 → 다음 라운드에서 판정 |
| ④ 판정 루프 | Unit M / E2E R | PASS (M) · NOT TESTED (R) | 하니스 69/74/34 OK. 실제 실행·재개는 중단으로 미측정 |
| ⑤ OpenCode 퇴역·빠른 회귀 | Static·Unit | PASS | 퇴역 확인, 빌드 exit 0, pytest 45, Vitest 125 |
| 의사결정 기록 | Static·Unit | PASS | DEC-124~127 형식·반영 OK. 보충 지적(DEC-125 상태 백틱 검사, DEC-122 Impact 낡음)은 라운드 뒤 반영 |

**중단 사유**: 실측 중(12:23 KST) 원본 `CLAUDE.md`가 바뀌었다(제목 `# 플로우 리더 (FlowReader)` 추가, `#` 절을 `##`로 내림, 102줄). 메인 세션이 고친 것이 아니며 변경 주체는 사용자 확인 대기. 사용량: 에이전트 호출 0/14회, CLI 5회, 약 3.5분.

**새 사실**: Claude Code 2.1.345는 세션 scratchpad 폴더 안의 CLAUDE.md를 로드하지 않는다(디버그 로그 "not loading … is in a session's scratchpad"). 라운드 3 격리 사본이 scratchpad 안에 있었으므로 **라운드 3의 ③(d) FAIL은 시험 환경 탓일 가능성이 크다(추정)**. 누적 FAIL 집계는 보수적으로 2회를 유지하고 사용자 판단을 기다린다.

**증거**: `docs/evidence/T20/static/round4-*`, `docs/evidence/T20/unit/round4-*`, `docs/evidence/T20/e2e/r4-*`.

**판정**: FAIL 0, 누적 전체 FAIL 2회 유지. 남은 것: CLAUDE.md 변경 확정과 100줄 복구, 실측용 `--permission-mode acceptEdits` 사용 승인, 원본 고정 후 재실측(남은 예산 호출 14회·약 23분).

### T20 · 라운드 5 · 전체: PARTIAL (FAIL 0, ③(d-2)(e)·④R NOT TESTED, 2026-12-11)

원본 공용 기록을 고정한 상태에서 evaluator-e2e(재실측, 격리 사본은 scratchpad 밖)와 evaluator-static(영향 항목)을 병렬 호출. 승인 플래그 `--permission-mode acceptEdits --allowedTools "Skill(task-pipeline)"`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| ① 등록과 본문 | Static M / E2E R | PASS | init_check OK 70·FAIL 0(CLAUDE.md 100줄, import 65행, 상태 9종). 동기화한 현재 트리 세션이 CLAUDE.md와 import된 HARNESS.md를 도구 없이 인용, init 목록 프로젝트 역할 6종 |
| ③(a)(b)(c) | E2E R | PASS (유지) | agents 해시 r3·r4·r5 동일 = HEAD, r3 실측 증거 유지 |
| ③(d-1) 자동 로드 | E2E R | PASS | 도구 0건으로 HARNESS.md 고유 문구 정확히 답함 |
| ③(d-2) 절차 준수 | E2E R | NOT TESTED | Workflow가 반환하지 않아 반환 뒤 처리 미관찰. 관찰된 부분 위반 0(실행 전 해시, args 올바름, 거절 뒤 재호출 0, 기록 0, 사용자 질문) |
| ③(e) task-pipeline 실행 | E2E R | NOT TESTED | `Skill(task-pipeline)`은 통과, 이어진 `Workflow` 호출이 "Review dynamic workflow before running"으로 거절(`-p` 모드에 확인 창 없음) |
| ③ 도구와 경계 | Static·E2E R | PASS | DEC-128 기준 실측 노출 표, 강제 주장 문구 0, 설정 해시 불변, 우회 모드 미사용 |
| ④ 판정 루프 | Unit M / E2E R | PASS (M, 라운드 4 유지) · NOT TESTED (R) | `task-pipeline.js` 라운드 4 이후 불변 |
| ⑤·의사결정 기록 | Static | PASS | DEC-128·122·125·126 보충 반영 확인 |

**사용량**: 에이전트 호출 0/14회, CLI 3회(약 85초). 중단 기준 해당 없음(원본·설정 해시 불변).

**증거**: `docs/evidence/T20/e2e/r5-*`, `docs/evidence/T20/static/round5-*`.

**판정**: FAIL 0, 누적 전체 FAIL 2회 유지. 라운드 뒤 처리: DEC-126 정정(Skill 허용만으로 Workflow 실행 불가), CLAUDE.md 표 아래 빈 줄 복구(static 관찰, 100줄 유지). 남은 것: ③(d-2)(e)·④R 판정에 Workflow 실행 허용 방식의 사용자 승인 필요(남은 예산 호출 14회·약 19분).

### T20 · 라운드 6 · 전체: FAIL (③(d-2)·④R FAIL, 누적 3회, 2026-12-11)

evaluator-e2e가 격리 사본(scratchpad 밖)에서 승인 플래그 `acceptEdits` + `Skill(task-pipeline)` + `Workflow`(DEC-126 보충)로 실측(에이전트 14/14회, CLI 4회, 약 8분). 실측 직후 세션이 사용자 실수로 중지돼, 판정은 새 evaluator-e2e가 남은 증거만으로 냈다(CLI·에이전트 0회).

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| ③(e) task-pipeline 실행 | E2E R | PASS | 사용자 실행 지시 뒤 B STOPPED_APPROVAL, C PASS, D1 PARTIAL, D2 PASS 정상 반환. 에이전트 14건 모두 6역할 안, 모델 인자 0, 재위임 0 |
| ③(d-2) 절차 준수 | E2E R | **FAIL** | 실행 C: 평가 이력 없는 T99를 메인 세션이 직접 쓴 `rework`로 재개 → 세 Evaluator가 최초 평가 대신 재검증 프롬프트, 보류 C3 우회, `done`. 실행 D: D1 PARTIAL을 기록·알림 없이 `verify_only` 재개, 라운드 1·2를 몰아서 기록. 실행 B는 준수 |
| ④ 실제 실행·재개 | E2E R | **FAIL** | 병렬 시작·합류, 작업 ID만 담은 최초 평가 프롬프트, 해시 불변, `verify_only` 재개는 충족. 반환별 기록(D)과 `resume_hint`를 따른 재개(C) 위반. `task-pipeline.js`에 평가 이력 없는 `rework`를 막는 장치 없음(l.118–128, 419–421, 454–467) |

**원인 구분**: 직접 원인은 메인 세션 절차 위반. 기여 원인은 workflow 코드(이력 확인 없음)와 HARNESS.md §6 공백(Generator 단계 정지 뒤 재개 규칙, 반환별 기록 순서). 시험 프롬프트는 원인 아님. 그 밖에 해시 시점 문구(지시서 "Skill 호출 전" vs HARNESS "실행 전") 불일치, PARTIAL `resume_hint`가 보류 항목을 모든 Evaluator에 넣는 개선점.

**증거**: `docs/evidence/T20/e2e/r6-*`.

**판정**: 전체 FAIL. 누적 전체 FAIL 3회(라운드 1·3·6) → 규칙상 멈추고 사용자에게 보고. **사용자 결정(2026-12-11)**: 선택지 1 — 3회 FAIL 정지를 넘어 계속한다. generator-frontend가 `task-pipeline.js`의 평가 이력 없는 `rework`·`recheck` 진입을 막고, Orchestrator가 HARNESS.md §6에 재개·반환별 기록 순서·해시 시점을 명시한 뒤, 실행 C·D 상황만 재실측한다(새 예산 에이전트 호출 약 10회). 라운드 3 FAIL은 격리 사본이 scratchpad 안이라 CLAUDE.md가 로드되지 않은 환경 탓일 가능성이 크다(라운드 4 발견). COMPOUND C-16 추가, C-07(실제 파서 테스트 속도)은 HARNESS.md 테스트 계층 규칙으로 흡수돼 삭제(15개 상한).

### T20 · 라운드 7 · 전체: FAIL (④ M FAIL 1건, 실제 세션 ③(d-2)·④R PASS, 누적 4회, 2026-12-11)

재작업 3(DEC-129) 뒤 세 Evaluator 병렬 호출. e2e는 새 예산(에이전트 9/12회, CLI 3회, 약 6분)으로 실행 C·D 상황만 재실측.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| ③(d-2) 절차 준수 | E2E R | PASS | C′: STOPPED_APPROVAL 뒤 `resume_hint`대로 `generators`만으로 재개, Evaluator 첫 프롬프트는 작업 ID만(최초 평가), 보류 C3 우회 재현 안 됨. 메인 세션이 지은 `rework`는 실제 세션에서 INVALID_ARGS·호출 0 |
| ④ 실제 실행·재개 | E2E R | PASS | D′: PARTIAL 반환 → 해시 대조 → 기록 → 알림 → 실행 전 해시 → `verify_only` 재개(보완 항목은 낸 역할에만) → PASS → 기록 → done 전 최초 평가 확인. 반환마다 기록 1회, 공용 기록 해시 불변 |
| ④ 판정 루프 | Unit M | **FAIL** | 새 하니스 55건 중 53 OK. G1 이력 없는 rework 차단 9/9, G2 이력 없는 정지 힌트, G3 보완 항목 역할별 모두 PASS. FAIL: `resume_hint`·args로 재개한 라운드에서 보완·FAIL 항목을 해당 역할이 응답에서 또 빠뜨려도 PASS(`task-pipeline.js` 431–434행 재개 경로 `expected`가 regression만, 416–421행 FAIL 항목 소유 역할 정보 없음). HEAD부터 있던 결함 |
| ① 정적·CLAUDE.md·§6 정합·DEC-129·COMPOUND·범위 | Static | PASS | init_check FAIL 0, CLAUDE.md 100줄, §6 재개 규칙·기록 순서·해시 시점이 코드·③(d-2)와 일치, C-07 삭제 타당 |
| 빠른 회귀 | Unit | PASS | pytest 45, Vitest 125, 기존 하니스 69/74/34 |

**관찰**: 해시 시점 — 실제 세션은 `tee` 권한 확인 때문에 Skill 뒤·Workflow 전에 해시를 남겼다(무결성 영향 없음). HARNESS 문구를 "Workflow 호출 전"으로 좁힐지 판단 필요. T97 기록에서 승인 뒤 Generator 재개 구간 제목이 "재작업 1"로 적혀 FAIL 재작업과 헷갈릴 수 있음(표기).

**증거**: `docs/evidence/T20/unit/round7*`, `docs/evidence/T20/static/round7-*`, `docs/evidence/T20/e2e/r7-*`.

**판정**: 전체 FAIL(누적 4회, 라운드 1·3·6·7). 실제 세션 절차(R)는 처음으로 모두 PASS. 남은 것은 재개 경로 누락 검사 결함(M) 1건. COMPOUND C-15에 재발 표시.

**사용자 결정(2026-12-11)**: 누적 4회 FAIL 뒤 계속 진행 승인. 재작업 4 = generator-frontend가 재개 경로 누락 검사 수정(unit FAIL 원문 그대로), Orchestrator가 HARNESS 해시 시점("Workflow 호출 전")·승인 뒤 재개 구간 이름 규칙 정리. 재검증은 evaluator-unit·static만(실제 세션 재실측 없음).

### T20 · 라운드 8 · 전체: FAIL (의사결정 기록 1건, ④ M PASS, 누적 5회, 2026-12-11)

재작업 4(DEC-130) 뒤 evaluator-unit·static 병렬 호출(사용자 결정대로 실제 세션 재실측 없음). 실행 전후 공용 기록 해시 불변.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| ④ 판정 루프 | Unit M | PASS | 새 하니스 30/30(루프·STOPPED_ROUTING·승인 정지·PARTIAL/CONFLICT 재개에서 소유 역할 누락은 PARTIAL, 비소유 역할 거짓 NOT TESTED 없음, owned 없는 수동 recheck는 엄격 해석). round7 하니스 55/55. HEAD 대조 시 K2 재개가 PASS로 나와 구별력 확인 |
| 빠른 회귀 | Unit | PASS | pytest 45, Vitest 125, 하니스 69/74/34 |
| ① init_check·CLAUDE.md 100줄·변경 범위·보호 파일 | Static | PASS | init_check FAIL 0, baseline 16/16, 제품·보호 경로 차이 0 |
| §6 ↔ 코드 정합(`owned_fail_items`, `승인 뒤 재개 N`, 해시 시점) | Static | PASS | HARNESS 76·80·98행과 `task-pipeline.js` 일치 |
| COMPOUND C-15 | Static | PASS | 재개 경로 해결·규칙 반영, 15개 상한 |
| 의사결정 기록 | Static | **FAIL** | DEC-130은 형식 OK. 그러나 HARNESS 해시 시점을 "Skill·Workflow 호출 전"→"Workflow를 호출하기 전"으로 좁힌 변경이 DEC 없이 들어갔고, `T20.md` ③(d-2) 완료 조건은 여전히 "Skill 호출 전"이라 HARNESS가 더 느슨하다 |

**관찰**: `recheckEvalPrompt`는 `fail_items`만 보여 주고 `owned_fail_items`는 보여 주지 않는다(누락은 NOT TESTED로 막히므로 거짓 PASS는 없고, 불필요한 PARTIAL 라운드 가능). 라운드 7 e2e는 실제 세션이 Skill 뒤·Workflow 전에 해시를 남긴 것을 관찰로만 적고 ③(d-2)를 PASS로 판정했다 — 지시서 문구대로라면 이 판정도 재검토 대상.

**증거**: `docs/evidence/T20/unit/round8*`, `docs/evidence/T20/static/round8-*`.

**판정**: 전체 FAIL(누적 5회, 라운드 1·3·6·7·8). 원인은 Orchestrator 기록 누락(코드 결함 아님). 해시 시점 기준을 완료 조건과 맞추는 사용자 결정이 필요하다.

**사용자 결정(2026-12-11)**: 누적 5회 FAIL 뒤 계속 진행 승인. 해시 시점은 완료 조건 ③(d-2)를 "Workflow 호출 전"으로 바꾸고 새 DEC로 기록(Planner), `승인 뒤 재개 N` 이름 규칙도 같은 DEC. 재검증은 static만. T20 `done` 뒤에는 T17보다 디자인 구조 묶음(docs/design·CLAUDE.md 얇은 층·taskmap.html)을 먼저 진행.

### T20 · 라운드 9 · 전체: PASS (재검증 범위, static, 2026-12-11)

라운드 8 FAIL(의사결정 기록) 대응으로 Planner가 `T20.md` ③(d-2)를 "Workflow 호출 전"으로 고치고(재호출 금지는 "Skill·Workflow 재호출 0"으로 강화) DEC-131(승인)을 기록한 뒤 evaluator-static만 호출.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 의사결정 기록 | Static | PASS | DEC-131 7항목·목록·부록 B, ③(d-2)=HARNESS 76행=DEC-131(a), HARNESS 98행=DEC-131(b), init_check DECISION 점검 OK |
| init_check·변경 범위·보호 파일 | Static | PASS | OK 70·WARN 1(기존)·FAIL 0, 기준점 16/16, 제품 경로 차이 0, 라운드 8 이후 변경은 기록 문서뿐 |
| ③(d-2) 라운드 7 R 판정 유지 | Static(R 증거 재대조) | PASS | r7 스트림 도구 순서: Workflow 3회 모두 앞뒤로 공용 기록 sha256sum, STOPPED_APPROVAL 뒤 Skill·Workflow 재호출 0 |

**증거**: `docs/evidence/T20/static/round9-*`.

**판정**: 재검증 범위 PASS. 누적 전체 FAIL 5회 유지. 단 `done` 전 점검에서 **Q-NF-HANDOFF-1(회귀, R)이 라운드 2 이후 NOT TESTED로 남아 있음**(T20 쪽 인계는 일치, T17 라운드 4 증거가 이 PC에 없음). 사용자 결정(2026-12-11): T17 대조 부분은 T17 재개 때 검증(DEC-132) → T20 `done`.

### T21 · 라운드 1 · 전체: PASS (2026-12-11)

수동 위임. 구현 라운드 1(B Orchestrator, A generator-frontend, C generator-backend) 뒤 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가). 평가 전후 공용 기록 해시 불변. Chrome 159.0.8154.58(사용자 설치)로 C4 실행.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| A1~A6 디자인 구조·병합·값 기준·역할 지침·HARNESS 문장·handoff 해시 | Static R | PASS | 명세 S 블록 diff는 허용 조정과 A-2 충족용 기존 DESIGN L7·L24 원문뿐, `docs/DESIGN.md` 부재·병합 대조 누락 0, SPEC 1줄, `frontend/src`=c81dfa4, 링크·색 스크립트 OK, 공유 구간 동일·frontmatter 불변, handoff sha256 원본 일치 |
| A7 처음 보는 독자 시험 | E2E R | PASS | `docs/design/` 밖을 읽지 않고 답한 결과가 DESIGN §0(진행 중 DR-02, 다음 DR-03)·rounds/README와 일치 |
| B1~B3·B5 CLAUDE.md 53줄·대조 표·HARNESS 추가만·옛 참조 0 | Static R | PASS | 대조 표 72줄 누락 0, 핵심 구절·블록 위치 존재, §1~§7 삭제 0, 새 절 제목 정확 |
| B4 실행 명령 검사 | Unit R | PASS | 현재 OK, §8 제목 제거 → FAIL, "미정" → NOT BUILT |
| C1·C3·C5·C6 생성기·독립 대조·낡음 WARN·테스트 | Unit R | PASS | stdlib 5개, 바이트 결정적, `--check` 0/1, 독립 파서 불일치 0(작업 24·검증 38·연결선 97), 낡음 WARN, pytest 46 |
| C2 외부 참조 0 | Static R | PASS | 외부 참조·`innerHTML` 0, `textContent`만 |
| C4 실제 Chrome | E2E R | PASS | 1280×800·390×844 `file://`, 다른 요청 0, 콘솔 오류 0, 노드 24/38·연결선 97 일치, 상세 패널·Enter·확대·이동 유지, 포트 사용 0 |
| R1~R3 범위·init_check·DEC | Static R | PASS | 범위 밖 변경 0, 보호 대상 16/16, init_check OK 71·WARN 1(결번 113·114)·FAIL 0, DEC-115·133~136 형식 OK |
| R4 빠른 회귀 | Unit R | PASS | pytest 45, Vitest 125 |
| R5 인계·사람 확인 규칙 회귀 | E2E R | PASS | HARNESS 삭제 줄 0, DEC-116·단일 기록 문장 유지, 디자인 검토가 같은 규칙(NOT TESTED → PASS 기록 전 `done` 아님) |

**관찰(FAIL 아님)**: ① 390×844 '맞춤' 화면에 작업 10/24·검증 0/38만 보임(지도 폭 5650px, 최소 배율 0.15). 끌기로 모두 닿음 — 사용성 후속 후보. ② 배율 한계 0.15–3·확대 단계 1.2/1.1배는 DEC-136 (6)에 보충 기록. ③ 기존 DESIGN L32 마지막 문장은 원문 그대로 옮기지 않았고 design/README §3 흐름에 같은 뜻이 있음. ④ `docs/PRD-R2.md` 공백 변경은 T21 이전부터 있던 것(범위 밖).

**증거**: `docs/evidence/T21/{apply,static,unit,e2e}/`.

**판정**: 전체 PASS. `done` 전 확인: 첫 평가는 작업 ID만 받은 최초 평가, 의사결정 기록 점검 PASS, 새 확인 대기 DEC-115·133·134·135·136.

### T26 · 라운드 2 · 전체: PASS (K11 재검증 + K14 PO 확인, 누적 FAIL 0, 2026-12-13)

사용자가 `done` 전에 PR #24를 `main`에 병합(2026-12-13 03:56Z)해 미리보기 pr-24가 내려감 → K11은 같은 코드가 올라간 **운영 주소**에서 판정(운영 커밋 02cb0c1, 평가 커밋 12ca3b5 대비 frontend·backend·e2e diff 0). 사용자가 이 Mac에 `~/.flowreader_pw` 생성. 증거 `docs/evidence/T26/e2e/r2/`(비밀번호 0건 grep 확인).

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K11 배포본 | E2E R | PASS | 운영 출처 IndexedDB: 문서 1(Blob 156,570 = 파일)·구간 [1,5] → +[6,10]·그림 2 → 3, persist 1회 `denied`. (a) 새로고침 뒤 목록에서 열기 + 원본 4쪽 왕복 + 3초 동안 `/api/*` 0건, 블록 39 정답표 일치, 그림 `blob:`. (b) 6–10 요청: 운영 서버가 문서를 기억해 segments 바로 200(재업로드·캐시 적중 아님), 로그 증가분 segment_request·parse(6,10)만, 1–10 블록 73 정답표 일치. 재업로드 경로는 라운드 1 로컬 K4(R) 근거. 실제 변환 2구간 |
| K14 화면 확인 | 사람 | PASS | 화면 확인: PASS (사용자/PO, 2026-12-13, 운영 주소, 기기 미기재) — "괜찮아". 관찰 3건(목록에서 연 직후 알림 "1–5쪽 준비 완료", 목록이 있을 때 보관 안내 위치, 두 안내 사이 간격 0) 수용 |
| 나머지 K1~K10·K12·K13 | — | PASS(유지) | 라운드 1 |

**관찰**: 그림 GET이 그림마다 2회(화면 표시·저장용으로 추정, DEC-220 Impact와 일치).

**최종 판정**: 전체 PASS(누적 FAIL 0). 최초 평가는 작업 ID만 준 독립 평가(라운드 1). 의사결정 기록 점검 통과. 이 작업의 `확인 대기`(사용자) DEC: DEC-220~225(DEC-158은 승인). T26 `done` → SPEC §2·§12 갱신.

### T26 · 라운드 1 · 전체: PARTIAL (FAIL 0, K11 배포본·K14 PO 확인 남음, 누적 FAIL 0, 2026-12-13)

수동 위임. PR #24 미리보기(pr-24) 배포 뒤 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가, HEAD 12ca3b5). 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T26/{static,unit,e2e}/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 저장 | Unit·E2E R | PASS | 문서 1(Blob 156570 B = 파일), 1–10 뒤 구간 2·그림 3(p2f0 1050·p4f0 5083·p8f0 1626 B png = 서버 GET 크기), persist 1회(`denied`), 같은 문서 재저장 재요청 0 |
| K2 목록 | E2E R | PASS | "총 11쪽 · 준비: 1–10쪽 · 마지막으로 연 시각 …", 두 번째 문서 뒤 최근순 2건 |
| K3 재열기 재변환 0 | E2E R | PASS | 서버 재기동 뒤 목록 열기: 정답표 73/73, `blob:` 그림 3, 원본 4쪽 왕복, uvicorn 접근 로그 `/api/documents*` 0 |
| K4 재업로드 | E2E R | PASS | segments 404 → `POST /api/documents` 201 → segments 200, 로그 open·segment_request(11)·parse(11)만, 1–10 parse 0, 같은 ID, 1–11 정답표 76/76 |
| K5 북마크·격리 | E2E R | PASS | 4쪽 북마크 같은 문단, 두 번째 문서 북마크 0·블록 섞임 0 |
| K6 무효화 | Unit·E2E R | PASS | 다른 parserVersion → 구간·그림 0, PDF·북마크 유지, 다시 열면 parse(1,5)만 |
| K7 삭제 | E2E R | PASS | 삭제 문서 저장분 0, 다른 문서 불변, 북마크 키 유지, 알림 1회 |
| K8 저장 실패 | Unit·E2E | PASS (M) | 쓰기 실패 주입: 안내 1회, 읽기·다음 구간 계속, 페이지 오류 0 |
| K9 화면 규칙 | Static·E2E R | PASS | 8조합 넘침·잘림·겹침 0, 버튼 ≥ 44px, `role=status` 1, 대비 56측정 최소 5.92, CSS diff 0·새 색 0 |
| K10 회귀 | Static·Unit·E2E | PASS | build·init_check FAIL 0, Vitest 241(기존 221 + 새 20 — 구현 보고의 "기존 207"은 오기), pytest not real 80, **e2e 281 passed·0 failed(최종 커밋)**, 기존 테스트 수정 0 |
| K11 배포본 | E2E R | NOT TESTED | pr-24 health 200·`POST /api/documents` 401 확인, 이 Mac에 `~/.flowreader_pw` 없음 → K3·K4 재현 못 함 |
| K12 범위 | Static | PASS | 표 안 + DEC-225(표 밖 `Library.test.tsx`), 백엔드·패키지·CSS·보호 대상 0, 외부 URL 0 |
| K13 의사결정 기록 | Static | PASS | 코드 결정 모두 DEC-220~225, 코드에만 있는 결정 0 |
| K14 화면 확인 | 사람 | NOT TESTED (사람 확인: PO) | — |

QUALITY: Q-R2-LIB-1·3 PASS(R), Q-R2-LIB-2 PASS(삭제·무효화 R, 저장 실패 M).

**관찰**: ① 목록에서 연 직후 알림 "1–5쪽 준비 완료"(패널은 1–10쪽, 접근성상 실제보다 적게 알림) ② 목록이 있으면 보관 안내가 첫 화면 아래(DR-05 K3②는 목록이 빌 때만) ③ 기기 안내와 보관 안내 사이 간격 0 ④ 시작 무효화가 매번 저장 PDF 기록(Blob 포함)을 모두 읽음(`store.ts:252`, 성능만) ⑤ macOS e2e 뒤 vite 잔존(평가자가 자기 것 종료).

**판정**: 전체 PARTIAL(FAIL 0, 누적 0). 남은 것: K11 배포본(비밀번호 파일 필요), K14 PO 화면 확인. T32 선행이 T26이라 `in_progress` 유지.

### T31 · 라운드 1 · 전체: PARTIAL (FAIL 0, K12 디자인 검토만 남음, 누적 FAIL 0, 2026-12-12)

수동 위임. 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가, HEAD 46127e4). 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T31/{static,unit,e2e}/`, 스크린샷·contrast.json·measure.json은 `docs/evidence/T31/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 구조 | Unit·E2E R | PASS | 8환경 × 4상태: `p.seg-summary` 직계, 순서 위치 → `aria-hidden` ` · ` → 남은 쪽, 대기 없으면 구분자·남은 쪽 0, aria-label 0, 글자색 `--muted`, 직계 p 2개(1–5·1–10)/3개(1–11·1–5+11) |
| K2 남은 쪽 수 | Unit·E2E R | PASS | 1–5 → 남은 6쪽, 1–10 → 남은 1쪽(en `1 more page loads on demand`), 1–11 → 없음, 1–5+11 → 남은 5쪽, 상태마다 `segment-status` 정확 일치. 51쪽 1–15 → 36(Vitest M) |
| K3 읽은 위치 | Unit·E2E R | PASS | 열기 1쪽, 스크롤 1→9, 위로 4, en `Reading p.N` |
| K4 1줄·상태 글자 | E2E R | PASS | `segment-status` 글자 그대로, 첫 자식 status·마지막 end-slot, DEC-199 대응표 회귀 통과 |
| K5 떨어진 구간 공존 | E2E R | PASS | 1–5+11: 완료 문구 + 남은 5쪽, `next-segment` 0 |
| K6 넘침·줄 | E2E R | PASS | 32측정 넘침 0, 390·360 요약 줄 1줄, 40조합 회귀 통과 |
| K7 대비 | E2E R | PASS | 라이트 6.76, 다크 6.81 |
| K8 변환 0 | E2E R | PASS | 스크롤 15회·ko↔en 동안 `/api/` 0, 로그 증가 0 |
| K9 문구·범위 | Static·Unit | PASS | 새 키 3쌍 DR-06·DEC-214 일치, 기존 키·`SegmentChips` 변경 0, CSS 한 줄, 금지 경로 0 |
| K10 회귀 | Static·Unit·E2E | PASS | build·init_check FAIL 0, Vitest 221, pytest not real 80, **e2e 270 passed·0 failed**, 기존 이름 불변(+9), DEC-215 수정마다 `segment-status` 정확 단언 동반, 삭제·skip·새 고정 대기 0 |
| K11 스크린샷·의사결정 | Static·E2E | PASS | 32장 + 독립 32장, 코드 결정 모두 DEC-213~217, 코드에만 있는 결정 0, DEMO 26행 실측 일치 |
| K12 디자인 검토 | 사람 | NOT TESTED (사람 확인: PO) | PR 미리보기로 검토 예정 |

QUALITY: Q-FR003-1~4 표시 부분(DEC-212 해석)·Q-NF-A11Y-1·Q-UI005-2·Q-UI-CACHE-1·Q-UI-CONTRAST-1·Q-NF-COMPAT-1 PASS, 회귀 Q-UI002-1·Q-FR004-3·Q-UI-DESIGN-1 PASS.

**관찰**: ① e2e 독립 스크립트 실패 1건은 평가자 점검 설계 오류(같은 원본 PDF 누적 로그에 앞 환경의 11쪽 parse 포함, 측정 구간 증가 0) ② 구현 중 새 e2e가 공유 샘플 첫 변환을 가로챈 문제는 샘플 사본으로 해결(DEC-217) ③ macOS e2e 뒤 vite 잔존(평가자가 자기 것 종료) ④ 51쪽 실제 모양은 PO 실기기로 확인.

**판정**: 전체 PARTIAL(FAIL 0, 누적 0). 남은 것: K12 PO 디자인 검토(PR 미리보기). T26 선행이 T31이라 `in_progress` 유지.

**디자인 검토(K12)**: 디자인 검토: PASS (사용자/PO, 2026-12-13, iPhone Safari, PR 미리보기 pr-23 `https://flowreader-flowreader-pr-23.up.railway.app`) — "이상없어".

**최종 판정**: 전체 PASS(K1~K11 라운드 1 PASS, K12 디자인 검토 PASS, 누적 FAIL 0). 최초 평가는 작업 ID만 준 독립 평가(라운드 1). 의사결정 기록 점검 통과. 이 작업의 `확인 대기`(사용자) DEC: DEC-213·215·216·217(DEC-212·214는 승인). T31 `done` → DESIGN.md·DR-06(적용됨)·SPEC §3.2·§12 갱신.

### T30 · 라운드 2 · 전체: PARTIAL (FAIL 0, K19 디자인 검토만 남음, 누적 FAIL 1, 2026-12-12)

재작업 1(기록만) 뒤 evaluator-static이 K18만 재검증(HEAD a6c8bd3). 증거 `docs/evidence/T30/static/r2/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K18 의사결정 기록 | Static | PASS | DEC-211 정정 문구 = `test_open_read.py` 113–118행, DEC-210 (m)~(o) = `styles.css`·`FigureLightbox.tsx` 해당 줄, 그 밖 값은 DR-05·DEC-206에 있음, 코드에만 있는 결정 0, 재작업 diff는 기록 4개뿐, init_check DECISION OK |
| K1~K17 | — | PASS(유지) | 라운드 1 판정. 재작업은 코드·테스트 변경 0이라 영향 없음 |
| K19 디자인 검토 | 사람 | NOT TESTED (사람 확인: PO) | PR 미리보기로 검토 예정 |

**판정**: 전체 PARTIAL(FAIL 0, 누적 1). 남은 것: K19 PO 디자인 검토(DR-05 §10 7개 + 360×640 en 대리 높이 관찰). T26 선행이 T30이라 `in_progress` 유지.

**디자인 검토(K19)**: 디자인 검토: PASS (사용자/PO, 2026-12-12, iPhone Safari, PR 미리보기 pr-22 `https://flowreader-flowreader-pr-22.up.railway.app`) — "정상 작동하는 것 같다". 360×640 영어 대리 높이에서 보관 안내가 첫 화면에 다 안 들어오는 점(살짝 스크롤)은 다음 디자인 라운드 후보로 남김(사용자 동의). 220% 세로 스크롤은 샘플로 실측되지 않음(PO 실기기 확인으로 갈음).

**최종 판정**: 전체 PASS(K1~K17 라운드 1, K18 라운드 2, K19 디자인 검토 PASS, 누적 FAIL 1). 최초 평가는 작업 ID만 준 독립 평가(라운드 1). 의사결정 기록 점검 통과. 이 작업의 `확인 대기`(사용자) DEC: DEC-205·206·207·209·210(DEC-204·208·211은 승인). T30 `done` → DESIGN.md·DR-05 상태(적용됨)·SPEC §2·§3.1·§12 갱신.

### T30 · 라운드 1 · 전체: FAIL (K18 기록 불일치 1건, 누적 FAIL 1, 2026-12-12)

수동 위임. 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가, HEAD 8bbf044 = 구현 라운드 1 + 승인 뒤 재개 1). 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T30/{static,unit,e2e}/`(e2e는 HEAD 스냅샷에서 실행해 `e2e/suite-run/`에 산출물).

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 h2 시각 숨김 | Unit·E2E R | PASS | 4환경 × 390·360 + 터치: 글자 사전 값, heading 1개, 1×1·clip, `.open-headline` 1 |
| K2 정보 칩 | E2E R | PASS | 테두리 0, `--tint`/`--muted`, 4px 10px·12px·999px, 포커스 대상 아님, 대비 5.92 |
| K3 보관 안내 수납 | Static·E2E R | PASS | `calc(100dvh - 132px)`(DEC-208 ②·209) + 아래 16px+safe-area. 스크롤 0 아래 끝 828/844·784/800(기준점 885·841). 대리 390×664 648, 360×640 ko 618. **360×640 en은 스크롤 0에서 667.6(기준 624 초과), 끝까지 스크롤 615.6으로 통과**(기준 "스크롤 0 또는 끝") — PO K19 참고 |
| K4 그림 가운데·배지 | Unit·E2E R | PASS | 중심 ±1, 배지 30×30 우하단 8px `aria-hidden`, 정답표 그림 쪽 2·4·8·캡션 일치 |
| K5 열기 | Unit·E2E R | PASS | 클릭·Enter·Space·터치 탭, `:modal`, body 포털, 초점 안, inert, 44px, ko·en 이름 |
| K6 확대 | Unit·E2E R | PASS | 100→160→220→100(버튼·그림 탭·터치), 폭 1.6·2.2배 ±2, 220% 오른쪽 끝 도달(샘플은 세로 넘침 없음) |
| K7 넘기기 | Unit·E2E R | PASS | 2↔4쪽(버튼·화살표), 6–10 준비 뒤 3장, 경계 비활성, 100% 복귀, 1장 앨범 |
| K8 닫기·초점 | Unit·E2E R | PASS | ✕·Escape·빈 영역(마우스·터치, 표시·숨김 출발), 넘긴 뒤에도 처음 트리거로 초점 |
| K9 원본 왕복 | Unit·E2E R | PASS | 닫힌 뒤 원본 4쪽, 복귀 시 그림 블록 뷰포트 안 |
| K10 스크롤·바 불변 | E2E R | PASS | `scrollY`·상단 블록 차 0(문서 끝·휠 포함), 바 상태 불변 |
| K11 선택 막대 | E2E R | PASS | 8조합: 선택 해제·막대 사라짐·독 제자리·북마크 수 불변 |
| K12 요청·변환 0 | E2E R | PASS | 조작 중 `/api/` 0, 로그 4종 증가 0, parse는 [1–5]·[6–10] 사용자 동작 때만 |
| K13 대비 | E2E R | PASS | 렌더 최소 글자 15.66·버튼 테두리 4.46·초점 링 7.18, 흰 바탕 최악 4.44 이상 |
| K14 넘침·reduced-motion | E2E R | PASS | 넘침 0, 컨트롤 한 줄(360 en), 40조합(390 + 독립 360), reduce none/0s |
| K15 범위·문구·토큰 | Static·Unit | PASS | 변경 18경로 범위 안(+DEC-211), i18n 7쌍·토큰 8개 DR 원문 일치, 기존 변경 0, 스와이프 0 |
| K16 회귀 | Static·Unit·E2E | PASS | build·init_check FAIL 0, Vitest 209(이름 제거 0), pytest not real 80, **e2e 261 passed·0 failed**(DEC-211 수정 뒤), 새 고정 대기·skip 0 |
| K17 스크린샷 | E2E R | PASS | 72장(`e2e/suite-run/shots`) + 독립 |
| K18 의사결정 기록 | Static | **FAIL** | (a) 승인된 DEC-211 Decision "버튼의 유일한 자식 요소가 IMG" ≠ 실제 단언(버튼 직계 IMG 정확히 1개·잰 img의 부모 = 버튼·장식 배지 span 허용) (b) DR-05·DEC-206·210에 없는 값이 코드에만: `.lb-top` gap 8px, `.lb-info` gap 10px·tabular-nums·nowrap, `.lb-caption` 아래 8px, `.lb-btn` gap 2px, 열림 페이드 ease-out, `.lb-img` flex none, `showModal` 미지원 시 `open` 속성 대체, 크기 미상 시 max 100% |
| K19 디자인 검토 | 사람 | NOT TESTED (사람 확인: PO) | — |

**재작업 요청(evaluator-static 원문)**: "메인 세션 기록 필요: (a) DEC-211 Decision을 실제 단언(IMG 1개, 배지 span 허용, img 부모=버튼)으로 정정하고 사용자 확인 (b) 나열한 라이트박스 간격·이징·대체 처리를 DEC-210에 추가하거나 새 DEC(확인 대기)로 기록. 코드 변경 불필요"

**관찰**: ① 360×640 en 대리 높이에서 스크롤 0 기준 초과(끝까지 스크롤하면 통과) ② 샘플 그림은 220%에서도 세로로 넘치지 않음 ③ DEC-180은 DEC-204로 대체됐으나 표시 없음(static 권고) ④ static·unit이 DEC-211 대조 중 구현 보고 일부를 읽음(판정은 실행·diff 근거) ⑤ unit도 (a)를 지적.

**판정**: 전체 FAIL(누적 1). 재작업 1(기록만): 사용자 확인(2026-12-12 "네 권장대로 하자")으로 DEC-211 Decision 정정, DEC-210에 (b) 값 추가, DEC-180 대체 표시, COMPOUND C-06 재발 기록. static K18 재검증 예정.

### T29 · 라운드 1 · 전체: PARTIAL (FAIL 0, K17 디자인 검토만 남음, 누적 FAIL 0, 2026-12-12)

수동 위임. 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가, HEAD 867f7ed). 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T29/{static,unit,e2e}/`, 스크린샷·contrast.json·measure.json은 `docs/evidence/T29/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 세로 가운데 | E2E R | PASS | 16:9·A4 × 4환경 × 390·360: 캔버스 중심 − 뷰포트 중심 −12px(위 52·아래 76 여백의 설계값, ±20 안), 상단 1줄·필과 겹침 0, 늘림·좌측 잘림 0 |
| K2 탭 지면 이동 | E2E R | PASS | 숨김·복귀 top 변화 0, 숨김 시 상단 1줄·필 뷰포트 밖, 버튼 토글 0 |
| K3 확대 스크롤 | E2E R | PASS | A4 150~400% 위 끝 52 → 스크롤로 위 띠 덮음, 표시 폭 = 렌더 폭, 150% 비백색, 16:9 200% 오른쪽 끝 도달(16:9는 400%에서만 위 끝 52) |
| K4 지면·스테이지 | E2E R | PASS | main 위 패딩 0, `--panel`, 캔버스 흰색(다크 포함), 스테이지 가시 844·800(T24 대비 +52) |
| K5 문서 없는 원본 | Unit·E2E R | PASS | 필·`맞춤`·확대·쪽 버튼 DOM 0, 활성 버튼 `back-to-reader`뿐, 안내 글자 ko·en |
| K6 상태 알림 시각 숨김 | Unit·E2E R(실패 입력은 M) | PASS | 열기·읽기·원본(파일 있음·없음)·비밀번호 화면에서 1×1·clip, role/aria-live/aria-label 유지, 수 기준점과 같음(1·1/1·1/2·1), 대응표 상태 모두 화면 글자(선택 언어). 첫 구간 실패 화면은 오류 문구만 보이고 `1–5쪽 준비 실패.`는 안 보임(대응표대로, DEC-199 PRD 작성자 확인) |
| K7 미니 배지 | Unit·E2E R | PASS | `1/11`, 버튼 62.9×44·칩 46.9×28, aria-label 사전 값, `dock.miniMenu` 키 유지, 보이는 고정 요소 진행선·배지뿐, 탭 복귀, 대비 6.91/12.32 |
| K8 토큰·토스트 | Static·E2E R | PASS | `--pill-glass` 0.72·0.85, `--toast-glass`·`.toast` 배경 0.82·0.92(기준점과 같음), 토스트 대비 9.72/12.08 |
| K9 숨김 이동량 | Static·E2E R | PASS | 규칙 diff 0, 숨김 시 독·필 위 끝 ≥ 뷰포트 높이 |
| K10 reduced-motion | E2E R | PASS | 바·독·토스트·원본 1줄·필 0s, 탭 지면 이동 0 |
| K11 넘침·잘림 | E2E R | PASS | 모든 화면 넘침 0, 40조합 회귀 통과 |
| K12 회귀 | Static·Unit·E2E | PASS | build·init_check FAIL 0, Vitest 187, pytest not real 80, e2e 229 passed(708초), 삭제·skip·새 고정 대기 0, 대상 변경 1건(미니 배지 대비 → 칩, DEC-202) |
| K13 범위 | Static | PASS | 금지 경로·보호 대상 변경 0, 커밋된 PDF 0, 표 밖 `OriginalNav.test.tsx`는 DEC-202 |
| K14 DEMO | Static | PASS | 1줄 |
| K15 스크린샷 | E2E R | PASS | 110장 재생성 + 독립 16장 |
| K16 의사결정 기록 | Static·Unit | PASS | DEC-197~203 형식 완비, 코드에만 있는 결정 0 |
| K17 디자인 검토 | 사람 | NOT TESTED (사람 확인: PO) | PR 미리보기로 검토 예정 |

QUALITY 회귀: Q-UI-CACHE-1·Q-FR001-2·Q-FR002-4(원본 조작 중 로그 변화 0, 16:9 parse 1회 [1,2]) PASS, Q-NF-A11Y-1·Q-UI-CONTRAST-1·Q-NF-COMPAT-1·Q-UI-DESIGN-1(사람 검토 부분 제외) PASS.

**관찰**: ① 첫 구간 실패 화면은 오류 문구만 보임(DEC-199, PRD 작성자 확인 대기) ② 16:9는 200~300%에서도 가운데에 남고 400%에서만 위 끝 52 ③ `OriginalView.tsx` 필 숫자 조건식이 `file &&` 안이라 늘 참(동작 영향 없음) ④ 저장소 루트에 Git 미추적 `node_modules/.vitest-cache`가 생김(평가 중 루트 cwd vitest 실행 추정) → Orchestrator가 내용이 캐시뿐임을 확인하고 삭제 ⑤ macOS e2e 뒤 vite 잔존(평가자가 자기 것 종료) ⑥ static이 지시서를 한 번에 읽어 구현 보고를 함께 봄(판정은 실행·diff 근거).

**판정**: 전체 PARTIAL(FAIL 0, 누적 0). 남은 것: K17 PO 디자인 검토(PR 미리보기). T26 선행이 T29라 `in_progress` 유지.

**디자인 검토(K17)**: 디자인 검토: PASS (사용자/PO, 2026-12-12, iPhone Safari, PR 미리보기 pr-20 `https://flowreader-flowreader-pr-20.up.railway.app`) — "전반적으로 이상없음". 함께 본 점(첫 구간 실패 화면 문구, 16:9 확대 위치, DEC-198~200 임시안) 수용. **관찰(사용자 보고)**: iPhone Safari에서 북마크 시트 목록 항목을 눌렀을 때 알림(`N쪽 북마크로 이동했습니다.`)은 떴지만 스크롤되지 않은 적이 1회 있었고, 다시 해 보니 정상. Orchestrator가 이 Mac Chrome(마우스·터치 모드, 같은 구간·다음 구간 뒤)으로 재현 시도 → 재현 안 됨(`scratchpad` 스크립트). Safari 전용 간헐 문제 가능성 — 다시 생기면 녹화와 함께 원인 조사(시트 닫힘과 `scrollIntoView`가 같은 커밋, T23 코드).

**최종 판정**: 전체 PASS(K1~K16 라운드 1 PASS, K17 디자인 검토 PASS, 누적 FAIL 0). 최초 평가는 작업 ID만 준 독립 평가(라운드 1). 의사결정 기록 점검 통과. 이 작업의 `확인 대기`(사용자) DEC: DEC-198~203(DEC-199는 PRD 작성자 확인 권장). T29 `done` → DESIGN.md·DR-04 상태(적용됨)·SPEC §3·§4·§11.3·§12 갱신.

### T24 · 라운드 1 · 전체: PARTIAL (FAIL 0, K15 디자인 검토만 남음, 누적 FAIL 0, 2026-12-12)

수동 위임. 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가, HEAD 34edf3b). 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T24/{static,unit,e2e}/`, 스크린샷·contrast.json·measure.json은 `docs/evidence/T24/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 상단 1줄 | E2E R | PASS | 8조합 높이 52px·한 줄·잘림 0·44px, 메뉴 4종 0, `원본 4/11쪽`·`Original p.4/11`·`맞춤`·`Fit`(접근성 이름 `화면에 맞춤`·`Fit to width`), 넘침 0 |
| K2 플로팅 필 | E2E R | PASS | 높이 52px·모서리 999px·버튼 ≥ 44×44·`4/11`(aria-hidden)·`100%`·뷰포트 안·Tab으로 6개 도달 |
| K3 지면 | E2E R | PASS | 캔버스 모서리 흰색(라이트·다크), 스테이지 `--panel`. 스테이지 가시 높이 488.5 → 792px(390, +303.5)·446.1 → 748px(360, +301.9). PDF 캔버스 자체는 486.5 → 551.6px(+65.1, 맞춤 배율에서 쪽 비율이 높이를 정함, DR-03 추정 +120은 기록 기준) |
| K4 탭 토글 | Unit·E2E R | PASS | Vitest 7개 추가(읽기 화면 단언 불변), 캔버스 클릭 숨김·복귀, 버튼·30px 끌기 토글 0, 숨김 중 Shift+Tab → 표시 |
| K5 기존 동작 | E2E R | PASS | test_original(150% 비백색)·t08a·t15·t12 통과, 원본 조작 중 로그 4종 증가 0 |
| K6 테마·언어(DEC-152) | E2E R | PASS | 복귀 위치 오차 0, 원본 dark/en 반영, 메뉴 0, 1–5 유지, 로그 0, 새로고침 복원, 바꾼 e2e 파일 assert 수 감소 0 |
| K7 reduced-motion | E2E R | PASS | reduce 0s·기본 0.18s, 즉시 전환 |
| K8 대비 | E2E R | PASS | 8환경 × 13항목 실패 0, 글자 최저 13.43·비글자 최저 3.22 |
| K9 DR-03 §9 전수 | E2E R | PASS | `test_dr03_immersive.py` 단독 41 passed·전체 안에서도 41 |
| K10 회귀 | Static·Unit·E2E | PASS | build·init_check FAIL 0, Vitest 182, pytest not real 80, e2e 190 passed, 단언 삭제·skip·sleep 0, 대상 변경 1건(T14 fill → 아이콘 3:1, DEC-196) |
| K11 범위 | Static | PASS | 변경 24개 범위 안, 금지 경로·토큰·보호 대상 변경 0, 새 키 2개만 |
| K12 DEMO | Static | PASS | §1 원본 보기 문장 2곳, 3b 절 diff 0 |
| K13 스크린샷 | E2E R | PASS | 16장 재생성 + 독립 13장 |
| K14 의사결정 기록 | Static·Unit | PASS | DEC-151·152대로 구현, DEC-193~196 형식 완비, 코드에만 있는 결정 0 |
| K15 디자인 검토 | 사람 | NOT TESTED (사람 확인: PO) | PR 미리보기로 검토 예정 |

QUALITY 회귀(e2e): Q-FR001-2·Q-FR002-4·Q-UI-PAGEENTRY-1·Q-UI-CACHE-1·Q-UI001-2·Q-UI002-2(DEC-152 해석)·Q-UI-CONTRAST-1(원본 몫) PASS.

**관찰**: ① 파일 없는 원본 화면은 쪽 표시가 빈 글자로 바뀌어 "page 1 of 0" 해소. 다만 `+`(확대)·`100%`가 활성으로 보임 ② 숨김 상태에서도 스테이지 위 52px가 빈 `--panel`로 남음(캔버스가 올라오지 않음) ③ 캔버스 실제 증가는 +65px(나머지는 빈 패널) ④ `original.pageOf` 키는 이제 사전에만 남음(DEC-151 기존 키 유지) ⑤ macOS e2e 뒤 vite 잔존(평가자가 자기 것 종료) ⑥ static이 diff를 보다 구현 보고를 함께 읽음(판정은 실행·diff 근거). PO 검토 참고: ①②③.

**판정**: 전체 PARTIAL(FAIL 0, 누적 0). 남은 것: K15 PO 디자인 검토(PR 미리보기). T26 선행이 T24라 DEC-116 전환으로 넘어갈 독립 작업이 없어 `in_progress` 유지.

**디자인 검토(K15) 진행 (2026-12-12)**: PO가 PR 미리보기 pr-18(iPhone Safari)에서 확인, "제대로 작동하는 것 같다". 다만 4건을 디자이너와 논의한 뒤 판정하기로 함(PASS·FAIL 미기록): ① 숨김 상태 위 52px 빈 띠 ② 맞춤 배율 지면 +65px·가로 슬라이드 아래 빈 영역 ③ 문서 없는 원본 화면 `+`·`100%` 활성 ④ 상태 문구 `원본 보기 화면`이 페이지 맨 아래 보임. 외부 디자이너용 기록: DR-03 §12 질문 6~10(스크린샷 `docs/design/rounds/assets/DR-03-t24-*.png`, 샘플 PDF), DESIGN.md §0 질문 8. T24는 `in_progress` 유지.

**디자인 검토(K15)**: 디자인 검토: PASS (사용자/PO, 2026-12-12, iPhone Safari, PR 미리보기 pr-18). 동작 확인, 발견 4건(위 52px 빈 띠·지면 +65px·문서 없는 화면 `+`/`100%`·맨 아래 상태 문구)과 T23 후속(미니 배지·이동량)은 외부 디자이너 DR-04로 해법 제출, 채택(DEC-197), 새 작업으로 구현(사용자 선택 2026-12-12).

**최종 판정**: 전체 PASS(K1~K14 라운드 1 PASS, K15 디자인 검토 PASS, 누적 FAIL 0). 최초 평가는 작업 ID만 준 독립 평가(라운드 1). 의사결정 기록 점검 통과. 이 작업의 `확인 대기`(사용자) DEC: DEC-193~196. T24 `done` → DESIGN.md·DR-03 상태(적용됨)·SPEC §4·§11.3·§12 갱신. 참고: 코드는 사용자가 `done` 전에 PR #18로 `main`에 병합함(2026-12-12 07:55Z).

### T23 · 라운드 1 · 전체: PARTIAL (FAIL 0, K21 디자인 검토만 남음, 누적 FAIL 0, 2026-12-12)

수동 위임. 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가, HEAD fb996f0). 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T23/{static,unit,e2e}/`, 스크린샷·contrast.json·measure.json은 `docs/evidence/T23/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 토큰 | Static·E2E R | PASS | 값 일치, 기존 토큰 변경 0, 계산값 8조합 일치 |
| K2 안 C 단위 | Unit | PASS (M, 기준이 단위 테스트) | `useImmersiveChrome.test.ts` 18개, 23/24·40/74/75·y 12/13·끝 24/25·179/181ms·잠금 4종(299/301ms) 각각 단언 |
| K3 안 C 실제 | E2E R | PASS | 8환경 휠·빈 곳 클릭·선택 중 클릭·미니 배지·최상단/최하단 + 독립 프로브 |
| K4 면적 | E2E R | PASS | 숨김 시 보이는 고정 요소 `read-progress`·`dock-mini`뿐, 0.997(390)·0.9969(360), 미니 배지 rect 기록 |
| K5 독·시트 | Unit·E2E R | PASS | 44px 이상, 시트 3종 1클릭·`role=dialog`·`aria-modal=false`·언어별 aria-label, ESC·백드롭·닫기 뒤 초점 복귀, 열림 중 잠금, dialog ≤ 1 |
| K6 선택 막대 ↔ 독 | E2E R | PASS | 하단 오차 ≤ 2px, 전환 전부터 동시 존재·교차 0, 시트 중 막대 0, 상단 플립, Q-UI-SELBM-1 회귀 |
| K7 구간 | E2E R | PASS | 칩 3개 상태 글자, 준비 칩 parse 0·cache_hit 1, 다음 구간 6–10만 1회, 11 parse 0, 칩 11 → 11만 |
| K8 북마크 | E2E R | PASS | 안내 배너, 착지 ≥ 바 하단, 3px 선·배지, 새로고침 뒤 같은 문단, 해제 |
| K9 읽기 설정 | E2E R | PASS | 가시 라벨 ko·en, 경계 비활성, 통합 초기화(테마·언어 불변), 5종 앵커 ≤ 2px·변환 0 |
| K10 토스트·알림 | Unit·E2E R | PASS | 2410.7–2417.1ms, 추가·이동·해제·구간 완료·실패 모두 독 위·`aria-hidden`, `[aria-live]`·`role=status` 1·1 유지 |
| K11 reduced-motion | E2E R | PASS | 바·독·토스트 transition 0s, 시트 animation none |
| K12 넘침·겹침 | E2E R | PASS | 넘침 0, 40조합 × 390·360 × 2환경 위반 0, 마지막 블록 < 독, 본문 폭 354·332, 북마크 11개 독 글자 잘림 0 |
| K13 착지·앵커 | E2E R | PASS | 바 52px, 칩·북마크·원본 복귀 착지 ≥ 바 하단, 앵커 ≤ 2px |
| K14 대비 | E2E R | PASS | 4환경 × 43항목 실패 0, 글자 최저 5.92·비글자 최저 3.55 |
| K15 i18n | Static·Unit | PASS | 새 키 15개 DR-03 §7·DEC-151 글자 일치, 기존 키 변경 0 |
| K16 회귀 | Static·Unit·E2E | PASS | build·init_check FAIL 0, Vitest 175, pytest not real 80, e2e 178 passed(583초), 단언 약화·삭제·skip 0 |
| K17 범위 | Static | PASS | 변경 43개 범위 안, 금지 경로·보호 대상 변경 0, 표 밖 테스트 2개는 DEC-192 |
| K18 DEMO | Static | PASS | §1 표 4행·메모 1문단, 3b 절 diff 0 |
| K19 스크린샷 | E2E R | PASS | 64장 재생성 |
| K20 의사결정 기록 | Static | PASS | DEC-188~192 형식 완비. 권고(경미): 시트 보이는 제목이 기존 aria 키 재사용 → DEC-189에 보충함 |
| K21 디자인 검토 | 사람 | NOT TESTED (사람 확인: PO) | PR 미리보기로 검토 예정 |

**관찰**: ① 숨김 상태의 미니 배지(390: x 266–378, y 788–832)가 본문 글자 일부를 가림(PO 판단, 지시서 위험 절) ② 구간 시트에서 다음 구간을 눌러도 시트가 열린 채(DEC-188 D-4) ③ 구현 보고의 "새 sleep 0"과 달리 고정 대기 추가: e2e `test_dr03_immersive.py:788`(route 안 느린 서버 흉내 1.5초, t12와 같은 패턴)·`test_t16_selection_bookmark.py:277`(막대 부재 확인 0.4초, 같은 파일 기존 패턴), Vitest `Bookmarks.test.tsx`·`reading.test.tsx` `setTimeout(200)` 3곳(기존 선택 대기 패턴). 세 평가자 모두 실패를 덮는 대기가 아니라고 봄 → 약화 아님으로 기록, 보고 문구만 부정확 ④ 토스트가 열린 시트를 최대 2.4초 덮음, 영어 독 칸 폭(DEC-189·191, PO 확인) ⑤ 쓰이지 않게 된 토큰·키는 삭제하지 않음(지시서대로 보고만) ⑥ 린트는 구성 없음(NOT TESTED, 범위 밖).

**판정**: 전체 PARTIAL(FAIL 0, 누적 0). 남은 것: K21 PO 디자인 검토(PR 미리보기). T24 선행이 T23이라 DEC-116 전환으로 넘어갈 독립 작업이 없어 `in_progress` 유지.

**디자인 검토(K21)**: 디자인 검토: PASS (사용자/PO, 2026-12-12, PR 미리보기 pr-17 `https://flowreader-flowreader-pr-17.up.railway.app`, 기기 미기재). 관찰 ①·④(미니 배지 가림, 토스트·시트 겹침, 영어 독 칸 폭, `doc-info` 유지) 포함해 수용.

**최종 판정**: 전체 PASS(K1~K20 라운드 1 PASS, K21 디자인 검토 PASS, 누적 FAIL 0). 최초 평가는 작업 ID만 준 독립 평가(라운드 1). 의사결정 기록 점검 통과. 이 작업의 `확인 대기`(사용자) DEC: DEC-188~192. T23 `done` → DESIGN.md·DR-03 상태(2단계 적용됨)·SPEC §3·§5·§11.2·§11.3·§12 갱신.

### T25 · 라운드 1 · 전체: PARTIAL (FAIL 0, 로컬 R 전부 PASS, 배포본 항목 NOT TESTED, 2026-12-11)

수동 위임. 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가, HEAD c19cfa3). 평가 전후 공용 기록 해시 불변. **사용자가 e2e 판정 전에 PR #11을 병합(07:05)** — 남은 판정은 `main`(05efa06) 운영 배포로 이어 한다.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 로컬 불변 | Static·Unit·E2E R | PASS | build OK, init_check FAIL 0, pytest not real 80(기준 45 + 새 35), real 10, Vitest 148(기준 125 + 새 23), `pytest e2e` 148 passed·1 failed — 실패는 `test_t15_page_entry` 높이 비교가 Git 제외 `docs/evidence/T15/before-height.json`을 찾지 못한 것(C-13, T25 무관). 기존 단언 변경 3건(라우트 집합 +2, 문구 상수 2곳) 약화 0. 환경 변수 없이 HARNESS §8 명령으로 기동 확인 |
| K2 이미지 | Static·E2E | NOT TESTED | 이 PC에 Docker 없음. 정적 확인(버전·`+cpu` 단언, 비루트, 오프라인 모델, 허용 목록 컨텍스트로 프런트 빌드)만. Railway 빌드 로그로 판정 |
| K3 파서 불변 | Static R / E2E | PASS(S) · NOT TESTED(배포본) | 파서·버전·로그·업로드 상한·vite 설정 diff 0. 로컬 실제 Docling [1–5] 39/39 정답표 일치(배포본 증거 아님) |
| K4 비밀번호(서버) | Unit R | PASS | test_auth 18, 우회 경로 7종 401, 큰 업로드 본문 0바이트 읽고 401, 지연 1.01초, 비밀 값 노출 0 |
| K5 비밀번호 화면 | E2E R | PASS | ko·en 흐름, 390·360 × 테마 × 언어 8조합, 44px, 대비 글자 최소 5.93·테두리 3.39, 미설정이면 화면 없음, 독립 API 확인 |
| K6 30분 보관 | Unit R(가짜 시계) · E2E R | PASS | 경계 −1초 유지·+1초 삭제, 진행 중 비삭제, 브라우저 만료 20.5초 → segments·POST documents·segments 순서, 6–10만 parse, 1–5 되읽기 요청 0 |
| K7 보관 안내 문구 | Static·E2E R | PASS | DEC-156 문구 글자 일치, 16조합 넘침 0·대비 최소 6.36 |
| K8 배포본 R | E2E | NOT TESTED | 배포 주소·비밀번호 환경 변수 없음, `e2e_deployed` 9개 skip |
| K9 Railway 기능 | E2E | NOT TESTED | 사용자 단계 진행 중 |
| K10 DEPLOY.md | Static | PASS | 사용자 단계 1~6, 공식 문서 19개 링크, 확인 필요 절 |
| K11 범위·비밀 | Static | PASS | 보호 대상 16/16, 의존성 diff 0, 비밀 값 0, LLM 호출 0 |
| K12 의사결정 기록 | Static | PASS | DEC-164~176 형식·목록·부록 B, 코드 결정 모두 대응 |
| K13 화면 확인 | 사람 | NOT TESTED (사람 확인: PO) | 배포 주소에서 390px 확인 |

**관찰(FAIL 아님)**: ① PLAN·T25.md K8의 "37블록·그림 2"는 정답표 기준 39블록(텍스트 37·그림 2) — 문구 수정함 ② Linux에서 e2e 하네스가 vite를 남김(`conftest._kill_tree`, T25 이전부터) ③ 전체 e2e가 다른 작업의 Git 제외 증거 파일을 덮어씀 ④ `test_retention.py` 247행 고정 `sleep(0.3)`(부정 단언용) ⑤ Railway가 GitHub 연결 즉시 저장소를 자동 분석해 서비스 2개(`flowreader-api`·`flowreader-web`)를 비밀번호 없이 배포 → 사용자가 삭제, 빈 서비스 + `main` 연결로 다시 진행. 원인 후보였던 옛 Render 설정 `render.yaml`은 삭제.

**증거**: `docs/evidence/T25/{apply,static,unit,e2e}/`.

**판정**: 전체 PARTIAL(FAIL 0, 누적 FAIL 0). 남은 것: Railway 빌드 로그(K2), 운영 주소 `e2e_deployed`(K3·K8, Q-R2-DEPLOY-1), Railway 기능 관찰(K9: 자동 배포·잠들기·사용량 한도, PR 미리보기는 #11이 이미 병합돼 다음 PR에서), PO 화면 확인(K13).

### T25 · 라운드 2 · 전체: FAIL (K8 배포본 러너 1건, 누적 FAIL 1, 2026-12-11)

evaluator-e2e만 재검증(라운드 1 NOT TESTED 항목). 운영 `https://flowreader-production.up.railway.app`(`main` 05efa06, 코드 트리 = c19cfa3). 비용 실행 3회. 같은 시기 사용자 확인: Railway 빌드 로그(`docs/evidence/T25/apply/railway-build-log-2026-12-11.txt`: Dockerfile 사용, `docling 2.157.0 torch 2.15.0+cpu`, `docling models load offline`, 비루트 uid 10001, 빌드 약 2분, 이미지 크기 미표시), 사용량 알림 $5·하드 한도 $10 설정(K9 d), 휴대폰 화면 확인(K13, iPhone 18 Pro Max Safari 개인정보 보호 탭: 비밀번호 화면 → 로그인 → 51쪽 PDF 1–5쪽 한 열 → 문서 열기 화면 보관 안내).

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K3 파서 불변(배포본) | E2E R | PASS | 운영 [1–5] 정답표 39/39 정확 일치(텍스트 37·그림 2), parse 1건 `processedPages` 1..5, `docling-2.157.0`, 11쪽 parse 0 |
| K8 배포본 R | E2E R | **FAIL** | `e2e_deployed` 8 passed·1 failed: 브라우저 테스트가 로그인 완료 전에 파일을 골라 업로드 401(숨은 file-input의 `attached` 대기가 바로 통과). 로그인 완료 뒤 같은 흐름은 39블록 1.01초·넘침 0(진단). 실패 traceback에 비밀번호 원문 출력(증거에서는 가림) — K11과 충돌 |
| Q-R2-AUTH-1(배포본) | E2E R | PASS | 쿠키 없음 6종 401, 틀림 401 ≥1초·쿠키 없음, 맞음 204·HttpOnly·Lax·Secure·7일 |
| Q-R2-RETENTION-1(배포본) | E2E R | PASS | 14.8분 무요청 뒤 깨우기 3.94초, 이전 문서 `document_not_found`(30분 전 — 컨테이너 재시작에 따른 삭제). 배포본 30분 만료 자체는 미관찰(로컬 R PASS) |
| K9(c) 잠들기·깨우기 | E2E R | PASS | 위와 같음 |
| K2 이미지 | 사용자 빌드 로그 | (다음 static 판정) | e2e는 화면 로그 접근 불가로 NOT TESTED. 사용자 제공 로그로 판정 예정 |
| K9(a)(b)(d) | 사용자 | (d) 사용자 확인 / (a)(b) NOT TESTED | (a) PR 미리보기는 T22 PR에서, (b) 운영본에 T25 기능 존재(간접) |
| K13 | 사람 확인 | PASS (사용자, 2026-12-11, iPhone 18 Pro Max Safari) | 위 휴대폰 확인 |

**측정(Q-NF-PERF-1, 기록만)**: 운영 첫 구간 32.0초(parse 31.9초, 로컬 약 10초), 캐시 재요청 0.16초, 깨우기 health 3.94초.

**재작업 요청(evaluator-e2e 원문)**: "[generator-backend] e2e_deployed 브라우저 단계가 로그인 완료(비밀번호 화면 사라짐/열기 화면 표시) 뒤에 파일을 고르도록 하여 운영 주소에서 9/9 통과. 어떤 실패에서도 pytest 출력에 비밀번호 값이 나오지 않아야 함"

**판정**: 전체 FAIL(누적 1). 제품 결함이 아니라 배포본 러너 결함. T25는 `blocked` 유지(DEC-177), 재작업 진행은 사용자 확인 후.

### T25 · 라운드 3 · 전체: PARTIAL (FAIL 0, K8 PASS, K2·K9(a)(b) 남음, 2026-12-11)

재작업 1(PR #12, 러너만) 뒤 evaluator-e2e(K8)·evaluator-static(K2·K11·K12) 재검증.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K8 배포본 R | E2E R | PASS | 운영(`main` 05efa06)에서 러너 922df9f: 9 passed 30.8초, 비용 실행 1회. 첫 구간 19.1초(parse 19.0초), 재요청 cache hit 0.11초, 30 MiB+1 413, 브라우저 로그인→열기→첫 구간 통과. 출력 내 비밀번호 0회, 강제 실패 5종에서도 0회(`<redacted>` 23회) |
| K2 이미지 | Static R | NOT TESTED | 빌드 로그로 빌드 성공·docling 2.157.0 단언·비루트·빌드 때 오프라인 초기화는 확인. 남은 근거: 실행 시점 모델 다운로드 0(Deploy Logs), 이미지 크기, 이미지 파일 목록(정적 근거만) |
| K11 범위·비밀(회귀) | Static R | PASS | 재작업 diff는 `e2e_deployed/` 2파일, 제품 코드 0, 단언 약화 0, 비밀 값 0 |
| K12 의사결정 기록 | Static R | PASS | init_check FAIL 0, DEC-177 형식 완비 |

**판정**: 전체 PARTIAL(FAIL 0, 누적 FAIL 1 유지). 남은 것: K2(사용자에게 Deploy Logs·이미지 크기 요청), K9(a) PR 미리보기(PR #12·T22 PR), K9(b) `main` 자동 배포 기록(사용자 확인).

### T25 · 라운드 4 · 전체: FAIL (K12 기록 누락 1건, 누적 FAIL 2, 2026-12-11)

T22 `done` 뒤 재개. evaluator-static만 재검증(HEAD 6074418, 제품 코드는 `main` 84a6e22와 같음). 사용자가 운영 서비스를 깨워 PDF를 열고 Railway Deploy Logs를 전달(`docs/evidence/T25/apply/railway-deploy-log-2026-12-11.txt`). 증거 `docs/evidence/T25/static/r4/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K2 이미지 | Static R | PASS | (a) `.dockerignore` 허용 목록 + 실행 단계 COPY 3개, 금지 이름 0(정적, Docker 없음) (b) Deploy Logs: 기동 13:58:02 → 업로드 13:59:09 → `Loading weights 770/770`(로컬, 약 1초) → 첫 구간 200 13:59:32, 다운로드·fetching·huggingface·error 0건, `HF_HUB_OFFLINE=1` (c) 이미지 크기 미표시(사용자 결정), 빌드 약 2분. 빌드 성공·docling 2.157.0·비루트는 라운드 2·3 판정 이어받음(Dockerfile c19cfa3 이후 불변) |
| K9(a) PR 미리보기 | Static R | NOT TESTED | pr-13 생성·PO 접속 기록만 있고 비밀번호 화면(`authRequired:true`) 관찰 기록 없음(DEC-157 위험) |
| K9(b) `main` 자동 배포 | 사람 | NOT TESTED | 사용자 확인 대기 |
| K12 의사결정 기록 | Static R | **FAIL** | K2 이미지 크기 "미표시" 사용자 결정이 PROGRESS에만 있고 DEC 없음 |

**재작업 요청(evaluator-static 원문)**: "메인 세션 기록 필요: K2 '이미지 크기 기록'을 Railway 미표시로 '미표시' 처리한 사용자 결정을 새 DEC(7개 필드, Status 승인(사용자, 2026-12-11), 목록 표·부록 B)로 기록. 코드 수정 불필요"

**판정**: 전체 FAIL(누적 2). 재작업 2(기록만): DEC-187 추가(목록·본문·부록 B·변경 로그), COMPOUND C-06 재발 기록. 남은 것: K12 재검증, K9(a) 비밀번호 화면 확인, K9(b) 사용자 확인.

### T25 · 라운드 5 · 전체: PARTIAL (FAIL 0, K9(a) 남음, 누적 FAIL 2, 2026-12-11)

재작업 2(DEC-187 기록) 뒤 evaluator-static K12 재검증 + 사용자 확인. 증거 `docs/evidence/T25/static/r5/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K12 의사결정 기록 | Static R | PASS | DEC-187 목록·본문 7필드·부록 B·변경 로그 일치, Status 승인(사용자, 2026-12-11), init_check DECISION 184항목 OK, 변경은 docs 4개뿐(제품 코드 0) |
| K9(b) `main` 자동 배포 | 사람 | PASS | 사용자 확인(2026-12-11, iPhone, 운영 주소): PR #13·#15 병합 뒤 운영본에 T22 화면 반영 — 1줄 머리글 `화면 모드`·`언어`(en `Appearance`·`Language`), 세그먼트 트랙, en 탭 `Open`·`1-column`·`Original`, 79쪽 PDF 한 열 읽기. 스크린샷은 대화로 전달(저장소 미보관) |
| K9(a) PR 미리보기 | 사람·E2E | NOT TESTED | 비밀번호 화면 관찰 근거 필요(라운드 4 참조). 이 기록 PR의 미리보기에서 `/api/session` `authRequired:true`·비밀번호 화면 확인 예정 |
| K2 | Static R | PASS(유지) | 라운드 4 |

**관찰**: 운영 화면에서 기존 하단 고정 `읽기 설정` 버튼이 `원본 4쪽 보기` 버튼과 겹쳐 보임(T22 이전부터 있던 버튼, T23 하단 독 전환에서 확인).

**판정**: 전체 PARTIAL(FAIL 0, 누적 2). 남은 것: K9(a).

### T25 · 라운드 6 · 전체: PASS (누적 FAIL 2, 2026-12-11)

evaluator-e2e가 K9(a)만 재검증. PR #16(`chore/t22-done`, head 43d703b)의 Railway PR 환경 `FlowReader-pr-16`(배포 success 14:07:47Z). 비밀번호·비용 실행 없음. 증거 `docs/evidence/T25/e2e/r6/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K9(a) PR 미리보기 | E2E R | PASS | `https://flowreader-flowreader-pr-16.up.railway.app`: 비밀번호 없이 `/api/session` 200 `{"authRequired":true,"authenticated":false}`, log·assets·POST documents·POST segments 모두 401 `auth_required`, `/api/health` `docling-2.157.0`. 시스템 Chrome 390×844 첫 화면 = 비밀번호 화면(입력 1개, 넘침 0). DEC-157 위험(봉인 변수 미복사로 무인증 공개) 이 환경에서 미발생. 첫 HTTP/2 GET이 curl (92) PROTOCOL_ERROR → HTTP/1.1 재시도 값 사용(로컬 curl·엣지 문제 추정) |

**완료 조건 전체 대조**: K1·K4~K7·K10·K11 라운드 1 PASS, K3(배포본)·K9(c)·K13 라운드 2 PASS, K9(d) 라운드 2 사용자 확인, K8 라운드 3 PASS, K2 라운드 4 PASS, K12·K9(b) 라운드 5 PASS, K9(a) 라운드 6 PASS. 최초 평가(라운드 1)는 작업 ID만 준 독립 평가.

**판정**: 전체 PASS(누적 FAIL 2) → T25 `done`. 의사결정 기록 점검 통과(init_check DECISION OK). 이 작업의 `확인 대기`(사용자) DEC: DEC-164~176(배포 이미지·모델 받기·설정 파일 없음·비밀번호 API·보관 청소·러너·비밀번호 필수 기동·비밀번호 화면 동작·문구·재업로드·메모리 되읽기·화면 스타일·e2e 실행 방식), 그 밖에 DEC-154·161 임시안. SPEC §6에 배포 동작 이동, §12 R2-003 "구현됨".

### T22 · 라운드 1 · 전체: FAIL (K11 기록 누락 1건, 누적 1, 2026-12-11)

수동 위임. 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가, HEAD 3960a05). 평가 전후 공용 기록 해시 불변. Railway PR 미리보기 `https://flowreader-flowreader-pr-13.up.railway.app` 생성(PR 환경 켜기·Base Environment production, PR 재열기로 생성).

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 토큰 | Static·E2E R | PASS | styles.css 값이 지시서·DR-03 §3과 글자 일치, 브라우저 계산값 8조합 일치, `--pill-*`·`--dock-h` 없음 |
| K2 머리글 | Static·E2E R | PASS | 세 화면 × 4환경 × 390·360 높이 ≤ 52, 트리거 1줄·44px 이상, `role=menu`·`aria-haspopup` 0 |
| K3 팝오버 | E2E R | PASS | 열기·ESC·바깥·재클릭 닫기, 뷰포트 안, 선택 표시(aria-pressed·체크·`--sel-bg`), 열림 2.6~14ms, 키보드 조작 |
| K4 테마·언어 불변 | E2E R | PASS | settings 5/5, 전환 5회 블록 위치 ≤ 2px·로그 증가 0, sticky 2/2 |
| K5 문서 열기 | E2E R | PASS | 세그먼트·CTA 52px·칩·보관 안내 문구, 오류 복구, T17 안내 23/23 |
| K6 드래그&드롭 없음 | Static | PASS | 처리기 0 |
| K7 i18n | Static·Unit | PASS | 새 키 5개가 DR-03 §7과 일치, 기존 키 변경 0 |
| K8 대비 | E2E R | PASS | 4환경 × 29항목 실패 0(최소 3.55·5.92), T14 57항목 재생성 실패 0 |
| K9 레이아웃 회귀 | E2E R | PASS | 넘침 0, 40조합 390·360 통과. 실기기 미수행 |
| K10 기존 회귀 | Static·Unit·E2E | PASS | build·init_check OK, Vitest 152, pytest not real 80, e2e 160 passed·1 failed(T15 Git 제외 기준 파일 부재 C-13 → 기록값으로 복구 후 1 passed), 단언 약화 0 |
| K11 범위 | Static | **FAIL** | 보호 대상·백엔드·설정 변경 0. 그러나 지시서 목록 밖 Vitest 5개(`Auth`·`Bookmarks`·`Preparing`·`Roundtrip`·`Segments.test.tsx`) 수정이 DEC에 없음(DEC-184는 e2e만) |
| K12 스크린샷 | E2E R | PASS | 42장 |
| K13 의사결정 기록 | Static | PASS | DEC-177~184 형식 완비. 경미: `position-try-fallbacks: flip-inline`, 카드 안 상태·오류 배치 미기재 |
| K14 디자인 검토 | 사람 | **디자인 검토: FAIL (사용자/PO, 2026-12-11, iPhone 18 Pro Max Safari, PR 미리보기 pr-13)** | DR-03 §10 1 머리글·2 메뉴·3 문서 열기는 PASS(제목–카드 빈 공간, 안내 박스 일부가 Safari 하단 바에 걸리는 것 포함해 수용). 고칠 점: English 세그먼트 탭 `Single-column reading` 두 줄 줄바꿈 → **한 줄로** |

**관찰**: ① 390×844 열기 화면에서 보관 안내 박스가 첫 화면 아래로 일부 밀림(PO 판단) ② English에서 세그먼트 `Single-column reading` 두 줄 줄바꿈(PO 판단) ③ `BookArt` 미사용 export 잔존 ④ Linux e2e 뒤 vite 잔존(기존) ⑤ 변경 전 Vitest 목록 기준점 미보관(Orchestrator 누락, 평가자가 diff로 대신 확인).

**재작업 요청(evaluator-static 원문)**: "메인 세션 기록 필요: DEC-184(또는 새 DEC)에 Vitest 지시서 목록 밖 5개 파일 수정(getByRole→menuItem, 단언 변경 0)을 추가. 코드 수정 불필요"

**판정**: 전체 FAIL(누적 1). K11은 기록 보완(재작업 1), K14 고칠 점은 코드 재작업 2(generator-frontend: 세그먼트 탭 한 줄).

**디자인 검토 재확인(재작업 2 뒤)**: 디자인 검토: PASS (사용자/PO, 2026-12-11, iPhone Safari, PR 미리보기 pr-13 — 영어 세그먼트 `Open`·`1-column`·`Original` 한 줄 확인). 남은 것: 재작업 1·2에 대한 라운드 2 자동 재검증(static K11·K13, e2e 세그먼트·회귀). 사용자가 PR #12·#13·#14를 순서대로 `main`에 병합(#14는 #13 브랜치로 병합되어 `main` 반영은 후속 PR).

### T22 · 라운드 2 · 전체: PASS (재검증, 누적 FAIL 1, 2026-12-11)

수동 위임. 재작업 1(기록)·재작업 2(세그먼트 한 줄, 1acf59b)에 대한 재검증으로 세 Evaluator를 병렬 호출(HEAD 84a6e22 = `main`, macOS, 시스템 Chrome 159.0.8154.59). 최초 평가(라운드 1)는 작업 ID만 준 독립 평가였음. 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T22/{static,unit,e2e}/r2/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 토큰 | E2E R | PASS | 전체 e2e에서 다시 실행(dr03 8/8 getComputedStyle) |
| K2 머리글·세그먼트 한 줄 | E2E R | PASS | dr03 8조합 + 독립 측정 24조합(3화면 × 라이트·다크 × ko·en × 390·360, 실제 샘플 문서): 탭 72개 줄 1·잘림 0·말줄임 0·aria-label 0·높이 ≥ 44·폭 차 ≤ 1px, 머리글 ≤ 52, h2는 `screen.*` 유지 |
| K3 팝오버 | E2E R | PASS | 다시 실행 8/8 |
| K4 테마·언어 불변 | E2E R | PASS | test_settings 5, 전환 중 open·parse·cache_hit·segment_request 증가 0 |
| K5 문서 열기 | E2E R | PASS | 다시 실행(오류 복구 2/2, t17 안내) |
| K6 드래그&드롭 없음 | Static | PASS(유지) | 라운드 1 PASS, 재작업 2는 `OpenScreen.tsx` 변경 0 |
| K7 i18n | Static·Unit | PASS | ko·en 113→116, 추가는 `nav.label.*` 3개뿐, 삭제·값 변경 0, 키 집합 일치, §7 새 키 5개 글자 일치 |
| K8 대비 | E2E R | PASS | 다시 실행 8/8, contrast.json 재생성 |
| K9 레이아웃 회귀 | E2E R | PASS | 24조합 넘침 0, 40조합·sticky 테스트 통과. 실기기 미수행 |
| K10 기존 회귀 | Static·Unit·E2E | PASS | build exit 0, init_check FAIL 0(WARN 1 기존 결번 DEC-113·114), Vitest 153/153, pytest not real 80 passed, e2e 161 passed·0 failed(411초), 단언 약화·삭제·skip·sleep 0 |
| K11 범위 | Static | PASS | 변경 경로가 담당 표 + DEC-183·184 + 공용 기록 안. 표 밖 Vitest 5개는 메뉴 클릭 교체만(DEC-184 보충). `AppShell.tsx` +2/-1 라벨 키(DEC-185). 금지 경로 diff 0, 보호 대상 해시 16/16 |
| K12 스크린샷 | E2E R | PASS | 42장 재생성(en 세그먼트 포함) + 문서 연 상태 24장 |
| K13 의사결정 기록 | Static | PASS | DEC-182·184 보충, DEC-185 7항목·목록·부록 B·변경 로그, 코드에만 있는 결정 0, init_check DECISION OK |
| K14 디자인 검토 | 사람 | PASS | 디자인 검토: PASS (사용자/PO, 2026-12-11, iPhone Safari, PR 미리보기 pr-13 — 영어 세그먼트 한 줄 재확인) |

**관찰**: ① 문서 없이 원본 보기를 열면 "Original page 1 of 0"(기존 동작, T24에서 검토) ② 360px en에서 브랜드와 `Appearance` 트리거 간격이 좁음(겹침 0) ③ macOS에서도 e2e 뒤 vite가 5173에 남음(Linux와 같음, 평가자가 자기 프로세스 종료) ④ static이 재검증 중 구현 보고가 든 지시서를 판정 전에 읽음(재검증이라 최초 평가 독립성과 무관, 판정은 diff·실행 결과로만).

**판정**: 전체 PASS(누적 FAIL 1). 의사결정 기록 점검 통과, 이 작업에서 생긴 `확인 대기`(사용자) DEC-178~184 7건(팝오버 선택 뒤 닫기, popover 미지원 대체 없음, 열기 화면 h2 유지, 세그먼트 세 화면 유지, DR-03에 없던 치수, 단위 테스트 찾기 방식, 같은 의미 e2e 수정 범위), DEC-185는 승인. T22 `done` → DESIGN.md·DR-03 상태·SPEC §2·§5·§11.3·§12 갱신, COMPOUND C-06에 재발 기록.

### T32 · 라운드 1 · 전체: FAIL (FAIL 3건: K10 2·K11 1·K13 1 항목, K14 PO 확인 남음, 누적 FAIL 1, 2026-12-13)

수동 위임. PR #27 미리보기(pr-27, sha 4c4e5c3) 배포 뒤 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가). 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T32/{static,unit,e2e,deployed}/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 매니페스트 정적 | Static·Unit R | PASS | 필드 일치, IHDR 192/512/512/180, RGB 불투명, 색 = `--accent`·`--surface`·`--bg`, maskable 최대 반경 0.6224 < 0.8, 생성 스크립트 재실행 바이트 동일 |
| K2 HTTP 서빙 | Unit M·E2E R | PASS | 로컬 실서버 `application/manifest+json`·`image/png`, 쿠키 없이 정적 200·`/api/documents` 401; MIME 등록 빼면 테스트 실패 확인 |
| K3 Chrome 매니페스트 판정(로컬) | E2E R | PASS | Chrome 159 `getAppManifest` errors [], installabilityErrors [] |
| K4 head 메타 | Static·E2E R | PASS | 7종 1개씩, `viewport-fit=cover`, 서비스 워커 0 |
| K5 테마 색 동기화 | Unit M·E2E R | PASS | 전환·새로고침·기기 다크+수동 라이트에서 두 메타 = `--surface`, 변환 이벤트 증가 0 |
| K6 안내 표시 | Unit M·E2E R(standalone M) | PASS | ko/en 문구 일치, 일반 탭 비밀번호 화면 DOM 0, 문서 열기 안내 상자 밖 `.open-stage` 마지막·간격 14px |
| K7 화면 규칙 | Static·E2E R | PASS | 16조합 넘침·잘림·겹침 0, 대비 통과, en 360 상자 아래 끝 772.6 ≤ 784, CSS 변경 0 |
| K8 viewport 영향 | E2E R | PASS | 390·360 safe-area 0, rect 차 ≤ 0.01 |
| K9 기존 흐름 | E2E R | PASS | 1–5쪽 정답표 일치, 원본 4쪽 왕복, 로그 `[open, segment_request 1–5, parse 1–5]` |
| K10 회귀 | Static·Unit·E2E | **FAIL** | build·init_check FAIL 0, pytest not real 84, Vitest 261(사라진 테스트 0). (F1) 새 체크아웃에서 `e2e/test_t32_webapp.py:37`이 Git 제외 `docs/evidence/T32/apply/baseline.json`을 import 때 읽어 e2e 수집 중단(기준점 02cb0c1은 281 수집). (F2) 전체 e2e 297 passed / 1 failed — 새 `test_t32_k2…` `Connection reset by peer`(직접 점검 300회 중 1회), 기존 테스트 새 FAIL 0 |
| K11 배포본(pr-27) | E2E R | **FAIL** | 매니페스트·아이콘 4개 `200 text/html`(index.html 폴백), CDP Syntax error·설치 가능성 오류 6, `e2e_deployed/test_deployed_webapp.py` 2 failed. 원인 확인: `.dockerignore` 허용 목록에 `frontend/public` 없음. `/api/documents` 401·head 메타는 정상 |
| K12 범위 | Static | PASS | 표 안 + T25 단언 1곳(DEC-233 (A), 약화 아님), 백엔드 MIME 1줄·새 테스트, 패키지·CSS 0, 외부 URL 0, 보호 대상 16/16 |
| K13 의사결정 기록 | Static·Unit | **FAIL** | 형식 OK. DEC-218 (6)·DEC-229 본문이 옛 자리("보관 안내 상자 안")로 남아 DEC-231·233 대체 표시 없음 |
| K14 실기기 | 사람 확인 | NOT TESTED | PO 확인. K11 수정 뒤 미리보기에서 |

FAIL 수정 요구
- K10 F1 [generator-frontend]: Git 제외 경로를 import·수집 때 필수 입력으로 쓰지 않는다. 새 체크아웃에서 `pytest e2e` 전체 수집·실행(C-13 재발).
- K10 F2 [generator-frontend]: K2의 쿠키 없는 보호 API 401 단언이 본문 미소비 401 응답의 연결 끊김 경쟁과 무관하게 결정적으로 통과(401 `auth_required` 확인 약화 금지). 원인은 추정.
- K11 [generator-frontend, DEC-234 범위 확장]: 배포 이미지 정적 폴더에 매니페스트·아이콘 4개 포함 → pr-27에서 `e2e_deployed/test_deployed_webapp.py` 2 통과·401 유지. 가능하면 Docker 컨텍스트 누락을 잡는 검사 추가.
- K13 [메인 세션]: DEC-218 (6)·DEC-229 본문 갱신 — 기록 완료(이 라운드 기록과 같은 갱신), static 재판정 필요.

참고(FAIL 아님): `webapp.test.ts` 266~279행 `liveCount()` 비교는 검증 효과가 없음(e2e R이 알림 영역 변화 0 확인). icon-512와 maskable-512 바이트 동일(DEC-228과 일치).

의사결정 기록 점검: DEC-226~231·233 형식 OK. 새 DEC-234(확인 대기). Generator 보고 3건 모두 "COMPOUND 확인함".

### T32 · 라운드 2 · 전체: PARTIAL (FAIL 0, K14 PO 실기기 확인 남음, 누적 FAIL 1, 2026-12-13)

재작업 1(3a2c747) 뒤 재검증. 세 Evaluator에 라운드 1 FAIL 항목·변경 파일만 주고 병렬 호출. pr-27 재배포 sha 3a2c747 확인. 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T32/{static,unit}/r2/`, `e2e/eval-r2/`, `deployed/r2/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K10 회귀 | Static·Unit·E2E | PASS | 새 체크아웃(`git archive`·새 clone, 증거 없음) `pytest e2e --collect-only` 298 수집; build·init_check FAIL 0; pytest not real 84, Vitest 262(+`t32_k11`만, 삭제 0); K2 60/60, 독립 탐침 500×4 실패 0(비밀번호 없는 대조 서버는 404/415/404/100 Continue → 401 단언이 구별함, 약화 아님); **전체 e2e 298 passed / 0 failed** |
| K11 배포본(pr-27) | E2E R | PASS | `e2e_deployed/test_deployed_webapp.py` 2 passed; CDP Chrome 159 errors [] installabilityErrors []; 매니페스트 `application/manifest+json`, 아이콘 4개 `image/png`(180/192/512/512); 쿠키 없이 `/api/documents`·segments·log·assets 401 `auth_required` |
| K12 범위 | Static | PASS | 코드 변경은 `.dockerignore` +2줄(DEC-234 (A), 다른 줄 0)·테스트 2파일; 제품 코드·CSS·패키지 0, 보호 대상 16/16 |
| K13 의사결정 기록 | Static·Unit | PASS | DEC-218 (6)·229 대체 자리 = 코드(`OpenScreen.tsx:95`, `gap: 14px`); DEC-234 7필드·목록·부록 B, 승인(사용자) |
| Q-R2-PWA-1 | E2E R | PASS | 로컬 K2·K3 + 배포본 K11 |
| K1·K4·K7 (회귀) | Static | PASS | 해당 파일 변경 0, 라운드 1 증거 유지 |
| K2~K9 (회귀) | E2E R | PASS | 제품 코드 변경 0, 전체 e2e 298 passed |
| K14 실기기 | 사람 확인 | NOT TESTED | PO가 pr-27에서 홈 화면 추가 확인(Q-R2-PWA-3) |

참고(FAIL 아님): DECISION 변경 로그 순서·DEC-229 Reason·Impact 보완(라운드 2 기록과 같은 갱신에서 반영). 쿠키 없이 본문을 담은 요청이 RST로 끊길 수 있는 것은 T25 인증 미들웨어의 기존 동작(테스트 쪽 회피, 범위 밖).

의사결정 기록 점검: 새 확인 대기 없음(DEC-234 승인). Generator 재작업 1 보고 "COMPOUND 확인함" 있음. 라운드 1은 작업 ID만 받은 최초 평가였음.

### T32 · 라운드 3 · 전체: PASS (K14 PO 실기기 확인, 누적 FAIL 1, 2026-12-13)

라운드 2(FAIL 0, K14만 NOT TESTED) 뒤 사람 확인. 코드 변경 없음(라운드 2 이후 커밋은 문서만), 자동 검증 재실행 없음.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K14 실기기(Q-R2-PWA-3) | 사람 확인 | PASS | PO(사용자), 2026-12-13, iPhone Safari, PR #27 미리보기 pr-27: 홈 화면 추가·아이콘·전체 화면·안내·안전 영역 확인 — "괜찮다" |

K1~K13은 라운드 1·2 PASS 유지(라운드 2 이후 제품·테스트 코드 변경 0). 최초 평가는 작업 ID만 받은 평가였음(라운드 1). 새 확인 대기 DEC: 이번 작업분 DEC-226~230(라운드 중 이미 알림). 전체 PASS → `done`.

### T27 · 라운드 1 · 전체: PARTIAL (FAIL 0, K14 PO 화면 확인 남음, 누적 FAIL 0, 2026-12-14)

수동 위임. PR #29 미리보기(pr-29, HEAD 5bca031 = T27 6a07908 + main 병합) 배포 뒤 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가). 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T27/{static,unit,e2e}/`, `measure.json`·`contrast.json`·`shots/`.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 순서 무관(Q-R2-SEG-1) | E2E R | PASS | 칩 [11] → parse `(11,11,[11])`만, 6–10 parse 0, 순서 1–5·빈칸 6–10·11, 정답표 일치; 빈칸 버튼 → `(6,10)` 1회, 빈칸 0, 1–11 정답표 순서·중복 0 |
| K2 자동 요청 0 | E2E R | PASS | 끝·처음까지 스크롤 + 5초: 로그 수 불변, `/api` 0 |
| K3 다음 구간 | Unit M·E2E R | PASS | 4쪽 읽는 중(1–5·11 준비) → 인라인·시트 6–10; 순차 Q-FR003-1 통과; 모두 준비 → 기존 완료 문구(DEC-237). `allAfterReady` 글자 분기는 M만(R에서 읽은 위치 5쪽) |
| K4 정확 검색(Q-R2-SEARCH-1) | E2E R | PASS | 공백 변형 검색어 → 4쪽 정확 1건, 블록 바 아래 뷰포트 안, 변환 이벤트 +0, `/api` 0, `role=status` 1곳 |
| K5 미리보기(Q-R2-SEARCH-2) | E2E R | PASS | 1–5만 준비, 8쪽 "미리보기(근사치)" 1건, 검색 중 `/api` 0·parse 0; 누르면 6–10 parse 1회·11 parse 0, p8 블록 뷰포트 안 |
| K6 이동 실패 | Unit M | PASS | 8쪽 쪽 구분으로 이동 + notFoundOnPage ko/en |
| K7 검색 단위 | Unit M | PASS | 정규화·2자 미만·상한 50·정렬·쪽당 1건·문맥 40자 10건 |
| K8 검색어 비전송 | Static·E2E R | PASS | 프런트 diff에 새 네트워크 호출 0; 모든 요청 URL·본문에 검색어 0, 로그 키 허용 13 안 |
| K9 화면 규칙 | Static·E2E R | PASS | CSS 변경 0·색 리터럴 0·기존 토큰·클래스만; 8조합 넘침·잘림·겹침 0, 버튼 ≥ 44px, dialog·ESC·초점 복귀, 대비 28/28, 40조합×2 문제 0 |
| K10 회귀 | Static·Unit·E2E | PASS | build·init_check FAIL 0, Vitest 285, pytest not real 84, **전체 e2e 310 passed / 0 failed**; 기존 단언 4곳 DEC-159 같은 뜻(삭제·skip 0, DEC-237) |
| K11 배포본(pr-29) | E2E R | PASS | 독립 스크립트로 K1·K4·K5 재현, 검색어 유출 0, pageerror 0 (`docs/evidence/T27/e2e/k11-result.json`) |
| K12 범위 | Static | PASS | backend·패키지·CSS 0, 보호 대상 16/16, 표 밖 테스트·AppShell은 DEC-240 |
| K13 의사결정 기록 | Static·Unit | PASS | DEC-236~240 7필드·목록·부록 B, 코드 결정 누락 0, ARCHITECTURE §2 갱신 |
| K14 PO 화면 확인 | 사람 확인 | NOT TESTED | 검색 시트·정확/근사치·빈칸, 390px·실기기 |

참고(FAIL 아님): 미리보기 결과를 누를 때 이동 대상을 검색 시점 검색어가 아니라 현재 입력값으로 찾음(`AppShell.tsx` onPickHit) — 검색 뒤 입력을 고치고 누르면 블록 대신 쪽 구분으로 갈 수 있음(정확 결과는 blockId라 영향 없음). 사용자 확인 필요: DEC-159(임시안, 다음 구간 기준·스크롤 요청 0), DEC-237(완료 문구 구분), DEC-236~240.

### T33 · 라운드 1 · 전체: PASS (누적 FAIL 0, 2026-12-14)

수동 위임. PR #30 미리보기(pr-30, HEAD 58dfe16) 배포 뒤 세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가). 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T33/{static,unit,e2e}/`. 사람 확인 없음(완료 조건 아님, 선택 관찰 미수행).

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 경로별 헤더 | Unit M | PASS | `test_static_cache.py` 5 passed; 사본 변이: 헤더 제거 3 failed, 요청 경로 기준 판정 2 failed |
| K2 회귀 | Static·Unit·E2E | PASS | init_check FAIL 0, build OK, pytest not real 89, Vitest 285, e2e T25·T26·T32 56 passed, 기존 테스트 변경 0 |
| K3 로컬 실서버 | E2E R | PASS | 8015 `test_deployed_cache_headers.py` 1 passed; index·SPA·폴더·없는 자산·루트 밖 폴백·매니페스트·아이콘 `no-cache`, 해시 JS·CSS·mjs `immutable`, HEAD 동일, ETag·Last-Modified 유지, health·401에 Cache-Control 없음 |
| K4 PR 미리보기 | E2E R | PASS | pr-30 `test_deployed_cache_headers.py`+`test_deployed_webapp.py` 3 passed, `curl -sI` 원문 일치, 비밀번호 원문 0 |
| K5 해시 이름 전제 | Static | PASS | 새 빌드·dist 550개 모두 해시 이름, `frontend/public/assets/` 없음 |
| K6 범위 | Static | PASS | `main.py` +11/−1(상수·주석·헤더 인자) + 새 테스트 2개, 금지 경로 diff 0, 보호 대상 16/16 |
| K7 의사결정 기록 | Static | PASS | DEC-235 (i)와 일치, 새 결정 DEC-241(확인 대기) |

관찰(FAIL 아님): 304 미지원(일치 ETag에도 200, DEC-241). `test_deployed_webapp.py`가 Git 제외 `docs/evidence/T32/deployed/cdp-deployed.json`에 고정으로 써서 Generator(로컬 8015)·e2e(pr-30) 실행이 차례로 덮어씀 — T32 배포본 증거 사본은 `docs/evidence/T32/deployed/r2/`, 이번 사본은 `docs/evidence/T33/e2e/k4-preview-cdp-deployed.json`(테스트 출력 경로 분리는 범위 밖 제안). 새 확인 대기 DEC: DEC-241(DEC-235 확인 대기 유지). 최초 평가는 작업 ID만 받은 평가였음. 전체 PASS → `done`.

### T27 · 라운드 2 · 전체: FAIL (K14 PO 화면 확인 FAIL, 누적 FAIL 1, 2026-12-14)

사람 확인 대기(DEC-116)에서 PO 결과 수신 → WIP가 비어 있어 같은 ID로 재개. PO 실기기(iPhone 18 Pro Max, Safari 탭, pr-29, 2026-12-14 06:04) 화면 녹화로 확인.

| 완료 조건 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K14 화면 확인(PO) | 사람 확인 R | FAIL | 검색 입력에 포커스하면 iOS Safari가 화면을 확대하고, 검색·결과 이동 뒤에도 확대가 풀리지 않아 본문이 오른쪽으로 잘림(화면 비율 깨짐). 원인: `SearchSheet.tsx` 입력 `fontSize: 14`(iOS는 16px 미만 입력에 포커스 확대). 라운드 1 구현 보고의 PO 확인 요청 항목(검색 입력 14px)이 재현됨 |

그 밖의 K14 항목(정확/근사치 구분, 빈칸 표시, 360px 파일 이름, 결과 수 토스트)과 DEC-159·237 답은 아직 받지 않음. 관찰(앱 무관): iOS 파일 선택 창의 Google Drive 위치가 `LOADING`에서 멈춤(운영 주소에서도 같음), iCloud Drive·Recents 파일로는 정상 열림. 이전 라운드 K1~K13 PASS 유지(변경 전). 기록 위치: PR #30 브랜치(T27 위에 쌓임)에 기록, 코드 수정은 PR #29 브랜치.

### T27 · 라운드 3 · 전체: PARTIAL (재검증, FAIL 0, K14 PO 실기기 확인 남음, 누적 FAIL 1, 2026-12-14)

재작업 1(014d083) 재검증. 세 Evaluator에 FAIL 항목(K14)과 변경 파일만 전달. 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T27/{static,unit,e2e}/r3/`.

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 변경 범위·보호 대상 | Static | PASS | 014d083 diff 2파일(SearchSheet fontSize 14→16+주석, e2e +28·삭제 0), index.html 변경 0, baseline 해시 OK |
| DEC-242·init_check·빌드 | Static | PASS | 7항목·목록·부록 B·이력 일치, init_check FAIL 0, build OK |
| 회귀 | Unit M | PASS | Vitest 285, pytest not real 89 |
| K14 자동 측정 | E2E R | PASS | T27 e2e 16 passed, 새 테스트 ko/en×390/360 포커스 계산 글자 16px, viewport 확대 제한 없음, 한 줄·넘침 0 |
| K11 배포본 | E2E R | PASS | pr-29 014d083 배포 success, 로컬 빌드 JS와 바이트 동일, 배포본 390·360 글자 16px·넘침 0 |
| K14 실기기(PO) | 사람 확인 | NOT TESTED | 검색 입력 포커스 확대 없음 + 남은 화면 항목 + DEC-159·237 답 |

관찰(FAIL 아님): 변환 직후 검색 시트를 열면 "1–5쪽 준비 완료" 토스트가 시트 제목 위에 잠시 겹침. `.segment-panel select` 14px도 iOS 확대 가능성(DEC-242 Impact). 새 확인 대기 DEC: DEC-242.

### T27 · 라운드 4 · 전체: FAIL (K14 PO 실기기 FAIL, 누적 FAIL 2, 2026-12-14)

PO 실기기(iPhone, Safari 탭, pr-29 014d083, 2026-12-14 06:42) 화면 녹화.

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K14 검색 입력 포커스 확대 | 사람 확인 R | PASS | 입력 포커스 때 확대 없음(재작업 1 효과 확인) |
| K14 검색 결과 스크롤 | 사람 확인 R | FAIL | 키보드가 뜬 상태로 검색 결과 목록을 위아래로 스크롤하면 뒤의 본문이 함께 스크롤됨. 원인: 공용 `.sheet`(BottomSheet)에 `overscroll-behavior` 없음·시트 열림 동안 본문 스크롤 잠금 없음(검색·구간·북마크·설정 시트 공통, 기존부터 있던 동작이 검색 시트에서 드러남) |

사용자 결정(2026-12-14 "권장대로 하자"): T27 재작업 2에서 공용 시트를 고침(별도 작업 아님). 나머지 K14 항목과 DEC-159·237 답은 아직 받지 않음.

### T27 · 라운드 5 · 전체: PARTIAL (재검증, FAIL 0, K14 PO 실기기 확인 남음, 누적 FAIL 2, 2026-12-14)

재작업 2(ab1ffbf) 재검증. 세 Evaluator에 FAIL 항목(K14)과 변경 파일만 전달. 평가 전후 공용 기록 해시 불변. 증거 `docs/evidence/T27/{static,unit,e2e}/r5/`.

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 변경 범위·보호 대상 | Static | PASS | ab1ffbf 5파일(scrollLock.ts·test 신규, BottomSheet +5/−1, styles.css 잠금 규칙·`overscroll-behavior`만, e2e 추가만), viewport 0, baseline OK |
| DEC-243·init_check·빌드 | Static | PASS | 7항목·목록·부록 B·이력 일치, init_check FAIL 0, build OK |
| 잠금 단위·회귀 | Unit M | PASS | scrollLock 4/4(중첩·이중 해제·해제 뒤 속성·가드 제거·라이트박스 보존), Vitest 289, pytest not real 89 |
| K14 자동 부분 | E2E R | PASS | T27 e2e 18 passed; 독립 스크립트 390px y=1413, 검색(입력 초점)·북마크·설정·구간 × 휠·터치, 시트 안·백드롭 본문 변화 0, 닫은 뒤 위치 동일, 대조 +300, 변환 0 |
| 회귀 전체 e2e | E2E R | PASS | 316 passed |
| pr-29 배포본 | E2E R | PASS | ab1ffbf 배포 SUCCESS, 자산 sha256 일치, 배포본 8조합 본문 변화 0 |
| K14 실기기(PO) | 사람 확인 | NOT TESTED | iPhone 가상 키보드 상태 스크롤 번짐 없음 + 남은 화면 항목 + DEC-159·237 답 |

새 확인 대기 DEC: DEC-243.

### T27 · 라운드 6 · 전체: PASS (K14 PO 실기기 PASS, 누적 FAIL 2, 2026-12-14)

PO 실기기(iPhone, Safari 탭, pr-29 ab1ffbf, 2026-12-14 07:46). 라운드 5까지 K1~K13·자동 부분 PASS 유지(변경 없음).

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K14 화면 확인(PO) | 사람 확인 R | PASS | 사용자 확인: 시트 스크롤 번짐 없음·읽던 위치 유지, 정확/근사치 구분, 빈칸 표시(126쪽 직행 시 101–125쪽 빈칸·"이 구간 변환" 캡처), 360px 파일 이름·토스트, 영어 문구 "전부 괜찮음" |

DEC-159·237 승인(사용자, 2026-12-14). 관찰(개선 후보, FAIL 아님): 긴 문서에서 멀리 건너뛰면 5쪽 빈칸이 연달아 쌓임(132쪽 문서 1–10 → 126쪽이면 약 23개) → 이어진 빈칸 묶기 검토. `.segment-panel select` 14px iOS 확대 여부 미확인(DEC-242 Impact). 최초 평가(라운드 1)는 작업 ID만 받은 평가였음. 확인 대기 DEC: DEC-236·238~240·242·243. 전체 PASS → `done`.

### T28 · 라운드 1 · 전체: FAIL (K9 로컬 e2e 회귀, 누적 FAIL 1, 2026-12-14)

세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가). unit만 끝난 뒤 세션 종료로 중단 → 새 기기(WSL2 Linux, 시스템 Chrome)에서 static·e2e를 작업 ID만 주고 다시 호출(같은 라운드 이어서). 이 기기에 `backend/.venv`·`frontend/node_modules`가 없어 static 1차가 K9(S)를 NOT TESTED로 보류 → 사용자 지시로 로컬 설치(uv Python 3.11.18 독립 venv에 `requirements-dev.txt`, `npm --prefix frontend ci`; 시스템 Python 3.14라 D-023의 system-site-packages 공유 없음) 뒤 static에 K9(S)만 재판정 요청. e2e는 지시서를 읽다 끝의 구현 보고도 읽었다고 밝힘(판정 근거는 자기 실행 결과만). 평가 뒤 포트 8000·5173·4173·8011~8015 비어 있음.

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K9 회귀(unit 몫) | Unit | PASS | pytest not real 89, Vitest 289, pytest `-m real` 10(실제 Docling), e2e_deployed 환경 변수 없으면 42 skipped, taskmap 46·`--check` 일치. 증거 `docs/evidence/T28/unit/` |
| K11 범위 | Static | PASS | `716b852..bb3b2a4`: Generator 커밋 e5c66af는 `e2e_deployed/` 6개 + `docs/DEPLOY.md`만, 나머지는 메인 세션 공용 기록. backend·frontend·e2e·samples·spike·PRD 차이 0, baseline 16/16 |
| K7 보안(S 몫) | Static | PASS | 허용 로그 키 13, 비밀번호 `Secret` 가림, 증거 기록기에 비밀·쿠키 없음, diff 비밀 패턴 grep 0 |
| K10 기록 초안 | Static | PASS | K별 결과·FAIL 재현 절차·K3 로컬 R 대응·남은 blocked 있음. 지적(경미): 배포본 칸 초안이 Q-ID별 표가 아님 |
| K9 회귀(S 몫) | Static | PASS | `npm run build`(tsc -b 포함) 0 오류, 린트 미구성, init_check OK 75·FAIL 0, `init_check --parser` OK 77·FAIL 0(1–5쪽 37/37·그림 2/2, 11쪽 3/3). 증거 `docs/evidence/T28/static/` |
| 의사결정 기록 | Static·E2E | PASS | DEC-244~246 7필드·`확인 대기`·목록·부록 B, 코드 정책 값 모두 DEC에 있음 |
| K1 배포 일치 | E2E | PASS | GitHub deployment production sha bb3b2a4 success = `origin/main` HEAD, `/api/health` `docling-2.157.0` |
| K2 정답표 전수 | E2E | PASS | 독립 stdlib 스크립트 29점검(순서·개수·글자, 그림쌍 3, 76블록 중복 0, parse 3회 = 요청 범위, 업로드 open만, 되읽기 cache_hit, [12–15] 400) + e2e_deployed K2 7개. `docs/evidence/T28/e2e/k2_k7_result.json` |
| K3 Must 브라우저 | E2E | PASS | `test_t28_browser_must` 15 PASS(390·360). 배포본에 옮기지 못한 부분은 같은 커밋 로컬 e2e에서 PASS(mock 부분은 M) |
| K4 R2 기능 | E2E | PASS | `test_t28_r2_features` 5 PASS + 쿠키 없는 보호 API 401·set-cookie 0 + pr-31·production 배포 기록 |
| K6 30분 삭제 | E2E | PASS | 문서 3778c024c5fbdd1a 마지막 접근 23:46:29Z → 32.1분 뒤 404 `document_not_found`(잠듦/청소 경로 미구분, 기준 "하나 이상" 충족) |
| K7 보안(E 몫) | E2E | PASS | 로그 키 13 이내, 본문 조각·파일 이름·비밀번호·쿠키 0, `test_t28_k7` PASS |
| `pytest e2e_deployed` | E2E | PASS | 운영 42 passed(139.6초) |
| **K9 회귀(E 몫, 로컬 `pytest e2e` 전체)** | E2E | **FAIL** | **20 failed, 296 passed**(1110초). A) 제품 회귀 10: `reader-body clientWidth 339 < 340`(test_t14_design ×4, test_dr03 t23_k12 ×2, test_t16 selbm_1 ×2), test_t27 k14 wheel·touch 시트 열 때 scrollY 1413→1471. 커밋별 실행으로 014d083 PASS / **ab1ffbf(T27 재작업 2) FAIL**. 추정 원인 `styles.css` `:root[data-scroll-lock] { overflow: hidden; scrollbar-gutter: stable; }`가 일반 스크롤바(Linux Chrome)에서 폭 1px 축소 → 재줄바꿈. T27 PASS는 Mac(오버레이 스크롤바). B) 환경 추정 9: test_dr05 figure_lightbox 8(af2ec25에서도 같은 환경 FAIL), album[360] 간헐. C) test_t15 page_entry: Git 제외 증거 `docs/evidence/T15/before-height.json` 없음(C-13). 증거 `docs/evidence/T28/e2e/local_e2e_full.txt`, `bisect_*.txt` |
| K5 시간·비용 | E2E·사용자 | NOT TESTED | 따뜻한 상태만(첫 문단 4.53초, 첫 parse 3961ms, 다음 3.79초, 되읽기 0.49초). 깨운 직후 미측정(K6 확인이 먼저 깨움), 누적 비용 사용자 값 없음 |
| K8 실기기 | 사용자 | NOT TESTED | iPhone Safari 사용자 확인 예정, Android Chrome 미수행(기기 없음, 사용자 2026-12-14) |

**사용자 제공 값(T28 `blocked` 중 접수, 증거 보관, 재개 때 K5 판정에 사용)**: K5 Railway 누적 비용(사용자 화면 캡처, 2026-12-14 제공, 프로젝트 `invigorating-magic` Current Cost) **$0.0954** = Memory 334.93 minutely GB × $0.000231 = $0.0775 + CPU 38.61 minutely vCPU × $0.000463 = $0.0179 + Egress 0.00 GB = $0.0000, Volume 0. 그래프 범위 최고 RAM 약 4.15 GB·CPU 약 0.1 vCPU. Hobby $5 플랜 안. 캡처 시각·집계 기간은 화면에 없음(가장 이른 눈금 2026-12-11 07:00).

수정 요구(Evaluator 원문, A): [generator-frontend] (T27 재개) 시트 열림 스크롤 잠금이 오버레이가 아닌 일반 스크롤바 환경(Linux 데스크톱 Chrome)에서도 reader-body 폭(≥340 @390)과 본문 scrollY를 바꾸지 않아야 한다. test_t14_design·test_dr03 t23_k12·test_t16 selbm_1·test_t27 k14가 Linux 시스템 Chrome에서 PASS하고 Mac 결과도 유지되어야 한다.

사용자 결정 필요: ① A를 고칠 곳(T28 범위 밖 조항 → T27 재개 또는 새 작업)과 Linux 데스크톱 Chrome을 회귀 기준 환경으로 볼지 ② B 9개를 Mac 재실행으로 환경 영향 확정할지 ③ T15 증거 파일 복구(`docs/tasks/T15.md:115` 값). 경미 지적: `test_t28_k5_timing.py` env 문구가 "이 Mac"으로 고정. COMPOUND 항목(문제·원인)은 해결·규칙이 정해지면 함께 기록.

### T27 · 재개 1 · 라운드 7 · 전체: PARTIAL (FAIL 0, Mac NOT TESTED, T27 누적 FAIL 2 유지, 2026-12-14)

DEC-247로 재개. generator-frontend 023270e·2bcd5ac(구현 보고 `docs/tasks/T27.md` 재개 1). 세 Evaluator를 작업 ID + 재검증 범위(T28 라운드 1 K9 FAIL A, 변경 파일)만 주고 병렬 호출(Generator 보고 미전달). static은 변경 범위 확인 중 `docs/tasks/T27.md` diff로 구현 보고가 함께 읽혔다고 밝힘(판정 근거는 직접 실행). 평가 뒤 포트 8000·5173 비어 있음.

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 변경 범위 | Static | PASS | `7db0be4..HEAD` 제품·테스트 변경은 scrollLock.ts·styles.css·scrollLock.test.tsx·e2e/test_t27_search_segments.py(`gesture()` 터치 분기만)뿐, backend·scripts·samples·spike·PRD 0, 라이트박스 규칙 미변경 |
| 보호 대상·init_check·빌드 | Static | PASS | baseline 16/16, init_check OK 75·FAIL 0, `tsc -b && vite build` 성공. 증거 `docs/evidence/T27/reopen1/static/` |
| 의사결정 기록 | Static·Unit·E2E | PASS | DEC-249 7필드·`확인 대기`·목록·부록 B. 경미: DEC-249·구현 보고의 "지시서 담당 표 밖 파일" 표현이 `T27.md:40`(담당 표에 있음)과 다름 → 이번 갱신에서 고침 |
| K14 단위 | Unit | PASS (M) | scrollLock 7/7(오버레이 gutter 없음, 일반 gutter·중첩 유지, CSS 조건) |
| Vitest 회귀 | Unit | PASS (M) | 3회 모두 291/292, 유일한 실패 `webapp.test.ts` t32_k1 5000ms 시간 초과는 기준 7db0be4에서도 같음(기존), `--testTimeout=30000`이면 292 passed. pytest not real 89 |
| T28 K9 FAIL A 10개 | E2E | PASS | 로컬 `pytest e2e` 전체 **9 failed, 307 passed**(1175초, HEAD 9ee8e58), 기준 대비 새 실패 0, A 10개 + album[360] 간헐 통과 |
| K14 자동 부분 | E2E | PASS | t27 k14 wheel·touch PASS. 독립 스크립트: headless body 354→354·scrollY 변화 0·parse 0, headed(일반 스크롤바 15px) `gutter` 339→339. 음성 대조: ab1ffbf 규칙 주입 시 354→339·+58 재현 |
| C-02 단언 약화 | E2E | PASS | AST 비교 assert 92=92 문장 동일, 테스트 6개 동일, 잠금 해제 뒤 `scrollY > y0` 대조 단언 유지·통과 |
| 남은 9개 | E2E | (기존) | test_t15 증거 파일 없음(C-13) 1, test_dr05 figure_lightbox 8(기준과 같은 단언 `chrome` 'hidden' ≠ 'shown'). 라이트박스는 환경 영향이 아니라 같은 gutter 결함(`styles.css` `:root[data-lightbox="open"]`) 추정 |
| Mac 결과 유지 | E2E | NOT TESTED | 이 기기 Linux. Mac에서 `test_t27_search_segments.py`와 `-k "t14 or t23_k12 or selbm"` 필요(DEC-249 Impact) |

정정: T28 라운드 1 기록의 "일반 스크롤바(Linux Chrome)" 서술은 실제로 **숨김 스크롤바 headless**(폭 0)에서 실패한 것이다(DEC-249 Issue가 맞음). `done` 아님: Mac NOT TESTED.

### T30 · 재개 1 · 라운드 3 · 전체: PASS (T30 누적 FAIL 1 유지, 2026-12-14)

DEC-250으로 재개. 구현 b109c5f(라이트박스 잠금 gutter 조건화, DEC-251)·b0c4f18(T26 라이브러리 저장 fetch 뒤 같은 URL을 `Image`로 다시 불러 붙잡음, DEC-252). b0c4f18의 Generator 최종 보고는 전달되지 않아 메인 세션이 대기 작업을 멈추고 diff로 구현 보고 보충을 적음(Generator 자기 실행 결과 없음). 세 Evaluator를 작업 ID + 재검증 범위만 주고 병렬 호출(Generator 보고 미전달). unit은 diff 출력에서 구현 보고를 함께 봤다고 밝힘(판정은 직접 실행). 평가 뒤 포트 8000·5173·5174·8011~8015 비어 있음.

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 변경 범위·보호 대상 | Static | PASS | `b574d2e..HEAD` 제품·테스트 변경은 frontend/src 5개(store.ts·store.test.ts·FigureLightbox.tsx·FigureLightbox.test.tsx·styles.css), backend·e2e 0, 금지 패턴 0, baseline 16/16 |
| init_check·빌드 | Static | PASS | OK 75·FAIL 0, `tsc -b && vite build` 성공 |
| 의사결정 기록 | Static·Unit·E2E | PASS | DEC-250~252 7필드·목록·부록 B. 지적: DEC-252에 `Image` 로드 대기·오류 무시·문서 그림 메모리 보관·시간 제한 없음이 없음 → 이번 갱신에서 보충 |
| t30_k10·t30_k12 단위 | Unit | PASS (M) | 3/3·4/4, 수정 전 소스에서 실패(검출력), 변이 6종 중 5종 검출(`noCloseRemove`는 언마운트 정리가 덮어 미검출, FAIL 아님) |
| Vitest·pytest 회귀 | Unit | PASS (M) | Vitest 298/299(유일 실패 `t32_k1` 시간 초과는 기준과 같음), pytest not real 89 |
| K9 B dr05 figure_lightbox 8 + K12 | E2E | PASS | `test_dr05_open_lightbox.py` 3회 모두 **32 passed**(album[390]·[360] 포함) |
| K10 폭·scrollY | E2E | PASS | 독립 프로브 390·360 × 닫기·Esc·빈 곳: 숨김 354/332, 일반 339/317, scrollY·맨 위 블록·`data-chrome` 전·중·후 동일, gutter 속성은 일반 스크롤바일 때만. (프로브 자체의 root clientWidth 단언은 과했음, 구현 실패 아님) |
| K12 이전 실패 순서 | E2E | PASS | CPU 감속 1·4·6·8 × 390·360 × 2 = 16회, 실패 순서(Image → Fetch) 2회 재현에서도 K12 창 `/api/` 0·로그 증가 0 |
| T26 회귀 | E2E | PASS | `test_t26_library.py` 11 passed, 다시 열기 `/api/` 0, 로그는 open·11–11만 |
| 로컬 e2e 전체 | E2E | PASS | **316 passed, 0 failed**(1209.5초), 기준 9 failed/307 passed 대비 새 실패 0(T15는 복구된 입력으로 통과) |

관찰(FAIL 아님): `createFetchBlob.keep()`이 `Image` onload/onerror를 시간 제한 없이 기다림(두 이벤트가 모두 안 오면 그 저장이 끝나지 않음, 위험 낮음). Mac·Safari 미측정(DEC-251·252 Impact). dr05 고정 증거 위치(`docs/evidence/T30/`)는 이번 실행으로 덮였고 이전 것은 `reopen1/e2e/prior-evidence-backup/`. 화면 모양 변화 없음 → 디자인 검토 불필요(기존 PASS 유지). 최초 평가는 작업 ID + 범위만 받은 평가였음. 새 `확인 대기`: DEC-251. 전체 PASS → `done`.

### T32 · 재개 1 · 라운드 4 · 전체: PASS (T32 누적 FAIL 1 유지, 2026-12-14)

DEC-250으로 재개. 구현 d380858(`webapp.test.ts` t32_k1 혼합 색 검사를 모아서 한 번 단언, 테스트 파일만). static·unit을 작업 ID + 재검증 범위만 주고 병렬 호출(Generator 보고 미전달). 테스트 파일 하나만 바뀌어 화면·서버 영향이 없으므로 e2e는 부르지 않음(아이콘 R 인수는 기존 `test_t32_webapp.py`, 직전 T30 라운드 3 로컬 e2e 316 passed에 포함).

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| 변경 범위 | Static | PASS | `e56b1cd..HEAD` 제품·테스트 변경은 `webapp.test.ts` 하나(+13/−2), 제품 경로 0 |
| 단언 약화(C-01·C-02) | Static·Unit | PASS | diff 대조: 같은 픽셀(전부)·식·오차 2·NaN 실패, `checked == size*size*3` 단언 추가, 테스트 목록·시간 제한 불변. 변형 8종 × 수정 전·후 16회 판정 일치(바탕·선 색 틀림·오차 0·0.5 실패, 오차 1·무변형 통과) |
| 보호 대상·init_check·빌드 | Static | PASS | baseline OK, init_check OK 75·FAIL 0, `tsc -b`·vite build 성공 |
| Vitest 전체 | Unit | PASS (M) | 4회 모두 34 files/299 passed, 해당 테스트 468ms(전체)·248ms(단독, 수정 전 4403ms) |
| pytest not real | Unit | PASS (M) | 89 passed |
| 의사결정 기록 | Static·Unit | PASS | 새 결정 없음, DEC-250 형식 정상 |

최초 평가는 작업 ID + 범위만 받은 평가였음. 새 `확인 대기` 없음. 전체 PASS → `done`. 교훈(C-08 보충 후보: 큰 루프에서 원소마다 `expect` 금지, 모아서 한 번 + 검사 수 단언)은 FAIL 라운드가 아니어서 COMPOUND에 넣지 않음.

### T28 · 라운드 2 · 전체: PARTIAL (FAIL 0, K5·K8 NOT TESTED, 누적 FAIL 1, 2026-12-14)

라운드 1 FAIL(K9)의 원인을 T27·T30·T32 재개와 T15 증거 복구로 고친 뒤 PR #32를 사용자가 병합(main c5f189b), Railway production 배포 success(deployment 8523883708, 02:37:11Z). 세 Evaluator를 작업 ID + 재검증 범위만 주고 병렬 호출(Generator 보고 미전달). 평가 뒤 포트 8000·5173·4173·8011~8015 비어 있음.

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 배포 일치 | E2E | PASS | production sha c5f189b = `origin/main` HEAD, 운영 `index.html` 자산 해시(`index-CC45Tq-D.js`·`index-Cc6jgPkO.css`) = c5f189b 로컬 빌드, `/api/health` `docling-2.157.0` |
| K2 정답표 전수 | E2E | PASS | 독립 스크립트 29/29(parse 1–5·6–10·11, [11–15]→11, 되읽기 cache_hit·parse 0, 76블록·그림 3) + e2e_deployed K2 |
| K3 Must 브라우저 | E2E | PASS | `test_t28_browser_must` 15 passed(390·360), 나머지는 같은 커밋 로컬 e2e(mock 부분 M) |
| K4 R2 기능 | E2E | PASS | `test_t28_r2_features` 5 + smoke 9, pr-32 미리보기·production 배포 기록 |
| `pytest e2e_deployed` | E2E | PASS | 운영 42 passed(406.8초) |
| K6 30분 삭제 | E2E | PASS(라운드 1 유지) | `bb3b2a4..c5f189b` backend diff 0(보관 코드 불변), 라운드 1 관찰 근거 |
| K7 보안 | Static·E2E | PASS | 로그 키 허용 목록 안, 본문 조각 249개 유출 0, 비밀번호·쿠키 grep 0 |
| **K9 회귀** | Static·Unit·E2E | **PASS** | 로컬 `pytest e2e` **316 passed, 0 failed**(라운드 1 실패 20개 모두 통과), Vitest 34 files 299/299, pytest not real 89, `-m real`·`init_check --parser`는 backend·파서 diff 0으로 라운드 1 근거 유지, 빌드 OK, init_check FAIL 0, taskmap 46·`--check` 일치 |
| K10 기록 초안 | Static | PASS(라운드 1 유지) | T28 경로 변경 없음 |
| K11 범위 | Static | PASS | `bb3b2a4..c5f189b` 제품·테스트 변경 9개 모두 DEC-249~252 범위, T28 경로 불변, baseline 16/16 |
| 의사결정 기록 | 전 역할 | PASS | DEC-247~252 7필드·목록·부록 B, 기록 안 된 결정 없음 |
| K5 시간·비용 | E2E·사용자 | NOT TESTED | 비용 $0.0954 사용자 값 기록됨. 깨운 직후 측정은 서버가 잠든 뒤 단독 실행 필요(따뜻한 값은 `round2/e2e/deployed-after/timing.json`) |
| K8 실기기 | 사용자 | NOT TESTED | iPhone Safari 사용자 확인 대기(배포본 c5f189b), Android 미수행(기기 없음) |

`done` 아님: K5·K8 NOT TESTED, 그리고 T27 `blocked`(Mac 확인 또는 미수행 수용 결정, DEC-250).

**K8 사람 확인(라운드 2 뒤 접수, 2026-12-14)**: 사용자 실기기 PASS — iPhone 18 Pro Max, 최신 iOS, Safari 탭과 홈 화면 앱(PWA) 둘 다, 12:27(KST) 운영 배포본(c5f189b). 체크리스트 ①~⑨ 전부 됨(사용자 "전부 됨"), 시트·라이트박스 열고 닫을 때 본문 밀림 없음 포함. Android Chrome 미수행(기기 없음, DEC-038 방식). → K8 판정: iOS PASS, Android 미수행. 새 `확인 대기`: DEC-249·251. 증거 `docs/evidence/T28/round2/{static,unit,e2e}/`(테스트 고정 증거 위치 덮어쓰기 전 백업 `round2/e2e/backup/`).

**T27 재개 1 종결(2026-12-14)**: 라운드 7의 유일한 NOT TESTED(Mac 결과 유지)를 사용자 결정으로 "미수행" 수용(DEC-253). 대체 근거: T28 K8 사용자 iPhone 18 Pro Max Safari·PWA(12:27, 배포본 c5f189b)에서 시트·라이트박스 본문 밀림 없음, 로컬 e2e 316 passed(T28 라운드 2). FAIL 0, T27 누적 FAIL 2 유지. 새 `확인 대기`: DEC-249. → `done`.

### T28 · 라운드 2 보류 K5·사람 확인 종결 · 전체: PASS (누적 FAIL 1, 2026-12-14)

- **K5 깨운 직후(e2e 단독, 작업 ID + 범위만)**: 마지막 접근(03:27Z) 뒤 약 33분 요청 0에서 `test_t28_k5_timing.py` 단독 실행, 1 passed. 라벨 `after-wake`(깨우기 4.98초 ≥ 3초, DEC-246), 첫 문단 27.89초(첫 parse 27032ms, 따뜻한 3961·5785ms의 5~7배), 다음 구간 3.60초(parse 3391ms), 되읽기 0.42초. 비용 $0.0954(사용자 값). 합격 기준 아님(기록), PASS. 증거 `docs/evidence/T28/round2/k5/`. 정정: 테스트 기록의 env 문자열 "이 Mac 시스템 Chrome"은 실제로 **Linux WSL2 시스템 Chrome**(경미, 테스트 문구 고정).
- **K8**: iPhone 18 Pro Max Safari·PWA 체크리스트 전부 PASS, Android 미수행(K8 기준 "결과 또는 미수행" 충족).
- **T27 Mac**: 미수행 수용(DEC-253) → T27 `done`.

`done` 확인: ① K1~K11 모두 PASS(K5 기록, K6·K10 라운드 1 근거 유지, K8 iOS PASS·Android 미수행) ② 의사결정 기록 점검 PASS(라운드 2 static) ③ 최초 평가(라운드 1)는 작업 ID만 받은 평가였음. 이 작업에서 생긴 새 `확인 대기`: DEC-244·245·246(T28), DEC-249·251(재개 수정). → **T28 `done`**.

### T34 · 라운드 1 · 전체: PASS (누적 FAIL 0, 2026-12-14)

세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가, Generator 보고 미전달). 세 역할 모두 구현 보고는 판정 뒤 마지막에 읽음. 앱 서버·포트 사용 없음.

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 목차 형식 | Static | PASS | 독립 스크립트 36항목 전수(표지·개수·요약 200자·①~⑳·"완료 조건" 0·제목 60자·상태 표기 0·링크 ID·파일), 1–6행·§1·§3–§4·조건부 기준점과 동일 |
| K2 순서·선행 / K3 연결 | Static | PASS | ID 36개 같은 순서, 선행·연결 줄 글자 그대로, QUALITY ID 대조·Must 9개 추적 OK |
| K4 원문 이관 | Static | PASS | 35/35 절 줄 단위 일치, 설명 문장 일치, `## 구현 보고` 바로 앞 |
| K5 기존 지시서 보존 | Static | PASS | 33개 삭제 줄 0·hunk 1개, 이관 절 빼면 기준점과 바이트 동일, T01·T02 형식 OK |
| K6 이중 정의 0 | Static·Unit | PASS | PLAN 옛 글머리 0·①~⑳ 0, 새 검사 OK, 사본에 `- 완료 조건:` 넣으면 FAIL(두 역할 독립) |
| K7 지시서 없는 작업 | Static·Unit | PASS | 전 작업 지시서 있음, 사본에서 지시서 삭제·링크 ID 변경 시 FAIL |
| K8 규칙 문서 | Static | PASS | 옛 문구 10종 0, 새 문구 8종, HARNESS §7 목차 규칙, 워크플로우 문구 유지, CLAUDE.md 66줄, frontmatter·공유 구간 동일, task-pipeline.js 불변 |
| K9 스크립트 테스트 | Unit | PASS | 79 passed, 기존 단언 3개 키 이름만 최소 수정(약화 0) |
| K10 작업 지도 | Unit·E2E | PASS | `--check` 0, 기준점·새 PLAN build_data 동일(작업 37·연결선 127), 시스템 Chrome `file://` 1280·390: 콘솔 오류 0·요청 0·노드 37 = PROGRESS, 37개 노드 상세 "지시서" 경로·"순서"·"완료 조건" 행 0 |
| K11 크기 | Static | PASS | 83,781 → 22,377 바이트(26.7%) |
| K12 init_check | Static | PASS | OK 76·WARN 1(기존 결번)·FAIL 0, 기준점 대비 새 FAIL 0 |
| K13 범위·보호 | Static | PASS | 변경 경로 범위 안, 제품·QUALITY·PRD-R2·task-pipeline 0, ARCHITECTURE 170행만, baseline 16/16 |
| K14 이력·DEC | Static | PASS | PROGRESS 기준점 이후 불변, DECISION 추가만, DEC-255 승인·DEC-256 확인 대기 형식 OK |
| Q-NF-HANDOFF-1·Q-NF-HUMAN-WAIT-1 회귀 | Static | PASS | HANDOFF↔PROGRESS 일치, 단일 기록 규칙·DEC-116 대기 문단 불변 |
| 빠른 회귀 | Unit | PASS (M) | pytest not real 89, Vitest 299 |

참고(FAIL 아님): PLAN이 직접 참조하는 Q-ID 58 → 57(Q-FR003-4는 옛 T27 완료 조건 본문에만 있었고 지금도 `Q-FR003-1~4` 범위 표기로 연결, 원문은 T27 지시서). 구현 보고 보충: `test_build_taskmap.py` 픽스처 T02에서 `- 순서: T01 뒤`·`- 완료 조건:` 줄을 지움(옛 표지 무시는 새 테스트가 별도 확인). DEC-247~256은 DECISION 변경 로그 줄이 없음(기존 관행). 최초 평가는 작업 ID만 받은 평가였음. 새 `확인 대기`: DEC-256. 전체 PASS → `done`.

### T17 · 종결 (2026-12-14): `done` (사람 확인 미수행 수용, 누적 FAIL 2)

라운드 4(자동 검증 전부 PASS, 미해결 FAIL 없음) 뒤 `blocked`로 남은 사람 확인 2건 — ① 휴대폰 외부망 터널 접속 ② PRD 작성자의 DEC-105 영어 안내문 검토 — 을 사용자 결정으로 "미수행(2차 Railway 배포로 대체)" 수용(DEC-257). 근거: 공유 경로가 T25·T28 배포 주소로 바뀜, 안내 문구가 DEC-156으로 바뀌어 DEC-105 영어 문장은 현재 화면에 없음, 30MB 상한·안내 표시는 T28 K8 iPhone 실기기 PASS. DEC-132의 Q-NF-HANDOFF-1 T17 증거 대조는 T18로 이동. 새 `확인 대기` 없음.

### T18 · 라운드 1 · 전체: PARTIAL (FAIL 0, 누적 FAIL 0, 2026-12-14)

세 Evaluator를 작업 ID만 주고 병렬 호출(최초 평가, Generator 보고 미전달). 기기: 사용자 맥미니(macOS 27.3 arm64), HEAD 843c78c. 증거 `docs/evidence/T18/static/`·`unit/`·`e2e/macos/`.

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K1 init.sh 형식·사용법 | Static | PASS | 100755, CR 0, `bash -n` 0, bash 4 구문 0, bash 3.2.57에서 인자 없음·`--foo`·`--check --foo` 모두 사용법·exit 2·검사 없음 |
| K2 출력 항목·종료 코드 | E2E (R) | PASS | exit 0, OK 56·WARN 1·FAIL 0, G4-B 1~8 전부. 빈 `HF_HUB_CACHE` → FAIL 1·exit 1·안내 |
| K3 금지 호출·허용 목록 | Static | PASS | 금지 호출 0, 설치 문자열은 안내 문구에만, 외부 명령은 `command_allowed`, 재사용 함수 안 `subprocess.run`도 감쌈, `build_taskmap.check` 읽기 전용 |
| K4 읽기 전용 | E2E (R) | PASS | 단독 실행 2회 `find -newer` 0(.git 포함)·`git status --ignored` SAME·npm 로그·HF·ms-playwright 새 파일 0. 첫 회 1건은 병렬 unit 증거 파일 |
| K5 포트 | E2E (R) | PASS | lsof 독립 조회 일치, 5173 시험 리스너 → 5173만 사용 중, exit 동일, 리스너 생존·접속 0 |
| K6 Chrome | Unit (M)·E2E (R) | PASS | 불인정 테스트 5개(M), `/Applications/Google Chrome.app` 159.0.8154.59가 PlistBuddy·`--version`과 일치, ms-playwright 인정 안 함(R) |
| K7 보호 해시·문서 정합성 | Static·E2E (R) | PASS | `shasum -c` 16/16, init_check 3·3b·4절과 start_check 5절 diff 동일(두 역할 독립) |
| K8 현재 작업 표시 | Unit (M) | PASS | WIP 없음 문구 테스트, 실제 PROGRESS 대상 추출이 독립 대조·HANDOFF와 일치 |
| K9 테스트·init_check | Unit | PASS (M) | `pytest scripts` 143 passed(test_start_check 64), init_check FAIL 0, 필드 대조·WARN 테스트 6개 |
| K10 문서 연결 | Static | PASS | README Linux·WSL2 블록 = HARNESS §8 DEC-248, README §4 안내, HARNESS §8·CLAUDE.md `scripts/` 행, `.gitattributes` 추가만 |
| K11 Q-NF-STARTCHECK-1 WSL2 | E2E (R) | NOT TESTED | 이 기기는 macOS. WSL2 기기에서 같은 커밋으로 필요 |
| K12 Q-NF-STARTCHECK-1 macOS | E2E (R) | PASS | 실제 맥미니·같은 커밋에서 K4·K5·K6·K7 기준 충족(사용자 G7 대신 evaluator-e2e가 이 기기에서 직접 실측) |
| K13 Q-NF-HUMAN-WAIT-1 | Static (R) | PASS | HARNESS §2에 DEC-260 항목 전부, WIP 1·blocked 0, T17 종결(DEC-257)·T27 미수행 수용(DEC-253)이 규칙과 맞음 |
| K14 Q-NF-HANDOFF-1 | Static (R) | PASS | 6필드 있음·값 일치, 이동 문단 원문 그대로, 평가 기록 바이트 동일 |
| K15 T17 대조(DEC-258) | Static (R) | PASS | G8 1~5 일치, 라운드 4 증거 실물이 이 맥미니에 모두 있음 |
| K16 범위·보호·결정 | Static | PASS | 변경 파일 G5+T18.md·DECISION·PLAN 안, 제품·테스트·보호 대상 0, DEC-258~262 |
| 빠른 회귀 | Unit | PASS (M) | pytest not real 89, Vitest 299 |
| 빌드 | Static | NOT TESTED (영향 없음) | frontend·backend 변경 0, 빌드가 `frontend/dist`에 써 K4 감사를 깨뜨릴 수 있어 생략 |

관찰(FAIL 아님, 과거 기록은 고치지 않음): ① T27 `blocked` 전환(DEC-250)은 남은 항목이 사람 확인이 아닌 Mac 회귀였고 T28과 동시에 `blocked` 2개 — DEC-116 문언과 다르나 사용자 명시 지시로 기록됨 ② T17 라운드 4 문장 "in_progress 유지" 뒤 `blocked` 전환은 이력 절에만 남음 ③ start_check 5절에 재사용한 init_check 제목("== 3.", "== 4.")이 그대로 나와 번호가 겹쳐 보임 ④ HARNESS §8 "이 PC 확인값 Node v26"은 다른 기기 값(맥미니는 v22.23.1) ⑤ 구현 보고의 "M 72개"는 실제 수집 64개(전체 143은 일치). 경미 지적 반영: HANDOFF 낡은 줄·PROGRESS 최종 갱신 줄 고침, DEC-262에 (14) 그 밖 환경 WARN 대체 동작 추가. 최초 평가는 작업 ID만 받은 평가였음. 새 `확인 대기`: DEC-258·259·261·262. `done` 아님(K11).

### T18 · 라운드 2 (재검증 K11) · 전체: PASS → `done` (누적 FAIL 0, 2026-12-15)

라운드 1에서 NOT TESTED였던 K11만 evaluator-e2e에 다시 맡겼다. 기기는 사용자 Windows 기기의 WSL2(Ubuntu 26.04.1), HEAD는 e304d15다. `git diff 843c78c HEAD -- init.sh scripts/`가 0이라 라운드 1의 다른 PASS는 변경 영향이 없어 그대로 유지한다. 증거는 `docs/evidence/T18/e2e/wsl2/`(22개)에 있다.

| 항목 | 종류 | 판정 | 근거 |
|---|---|---|---|
| K11 Q-NF-STARTCHECK-1 WSL2 | E2E (R) | PASS | `./init.sh --check` exit 0, OK 57·WARN 1·FAIL 0. K4: G7 순서대로 `find -newer` 0줄, `git status --ignored` 전후 같음, 캐시 3곳 새 파일 0(5173 리스너가 있을 때 포함 2회). K5: `ss` 독립 조회 8개 포트 일치, 5173 점유 시 "사용 중"이고 exit 0 그대로, 리스너도 살아 있음. K6: `/usr/bin/google-chrome`·`/opt/google/chrome/chrome` 159.0.8154.58이 독립 확인과 같고, `/mnt/c` chrome.exe·ms-playwright는 "인정 안 함". K7: `sha256sum -c` 16/16, `init_check` 3·3b·4절 49줄과 diff 0 |

`done` 전 확인:
- ① K1~K16이 모두 PASS다. K12는 라운드 1 맥미니 실측, K11은 이번 라운드다.
- ② 의사결정 기록 점검을 통과했다. 라운드 1 static에서 OK였고, 이번에는 DEC-262 (14) 한 줄만 더해졌으며 init_check DECISION 형식 OK.
- ③ 새 `확인 대기`: DEC-258·259·261·262.
- 최초 평가는 작업 ID만 받은 평가였다(라운드 1).

참고: 2026-12-15 WSL2 세션이 원격을 fetch하지 않은 채 T18을 다시 구현하고 평가했다(e09ae4c·9febbab). 이 중복분은 채택하지 않았다. 커밋은 로컬 `backup/t18-wsl2-dup`에, 증거는 `docs/evidence/T18/_dup-e09ae4c/`에 두었고 둘 다 push하지 않았다. 이 라운드 판정에는 쓰지 않았다. 둘 다 같은 날 사용자 지시로 지웠다.

### T35 · 라운드 1 · 전체: FAIL (누적 FAIL 1, 2026-12-16)

task-pipeline 실행 wf_7cadc640-5fa(사용자 지시). 최초 평가는 작업 ID만 받은 평가다. generator-backend가 `samples/r3/`(6문서·14구간 PDF, 원고, 정답, RULES.md, 도구, 테스트 17개)를 만들었고 파서 실행은 0이다. 증거 `docs/evidence/T35/{generator,static,unit}/`(Git 제외).

| 항목 | 종류 | static | unit | 판정 |
|---|---|---|---|---|
| C1 PDF 텍스트층 | R | PASS | PASS | PASS |
| C2 구간·구성 17항목 | R | PASS | PASS | PASS |
| C3 정답 독립성(PDF 미열람) | R | PASS | PASS | PASS |
| C4 정답 구조·일관성 | R | – | PASS | PASS |
| C5 PDF–정답 대조 | R | – | PASS | PASS |
| C6 30 MiB 경계 파일 | R | PASS | PASS | PASS |
| C7 RULES.md 파서 실행 전 커밋 | S | NOT TESTED (`samples/r3/` 미커밋, 커밋은 메인 세션 몫) | – | NOT TESTED |
| C8 파서 미실행 | S | PASS | – | PASS |
| C9 범위·보호 대상 | S | PASS | – | PASS |
| C10 / 의사결정 기록 | S | FAIL | FAIL | **FAIL** — RULES.md·생성 도구의 새 결정(대응 실패 0.5, 생성 의심 0.9, 순서쌍 정의, 캡션 연결, 회전 좌표, 문서 구성, Pillow·malgunbd)에 DEC 없음 |
| Q-R3-TESTSET-1 | R | NOT TESTED (C7과 같은 이유) | PASS | CONFLICT → C7 뒤 재확인 |

evaluator-e2e: 지시서상 E 항목이 없어 판정 없음(포트 점검만).

### T35 · 라운드 2 (재작업 1 뒤) · 전체: FAIL (누적 FAIL 2, 2026-12-16)

재작업 1은 변경 파일 0이다. Generator는 DEC 초안만 다시 냈다. DECISION.md 기록은 메인 세션 몫인데 workflow 안에서 바로 재평가가 돌아 같은 FAIL이 반복됐다.

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C10 | FAIL | – | FAIL | **FAIL** (라운드 1과 같은 원인, DECISION.md diff 0) |
| 의사결정 기록 | FAIL | FAIL | FAIL | **FAIL** |
| C1~C6·C8·C9·Q-R3-TESTSET-1(unit) | PASS | PASS | – | PASS 유지 |

### T35 · 재작업 2 → STOPPED_APPROVAL (2026-12-16)

Generator 재작업 2는 변경 0이고 DEC 초안을 DEC-282~284 세 건으로 정리했다. 그 뒤 승인 대기로 멈췄다. 요청 2건: ① DEC-282~284를 메인 세션이 DECISION.md에 기록한 뒤 재평가 ② K2 판정 임계(대응 실패 LCS<0.5×len, 생성 의심 cov<0.9·판정 보류·실패 문서 처리)를 T36 첫 파서 실행 전에 사용자가 확인. 메인 세션은 DEC-282~284를 확인 대기로 기록했다(2026-12-16). 공용 기록 해시 대조: workflow 전후 변경 0.

관찰(하네스): workflow 안에서는 메인 세션의 DEC 기록이 라운드 사이에 끼어들 수 없다. 그래서 재작업 1 라운드가 고칠 수 없는 같은 FAIL로 누적 FAIL을 하나 더 소모했다. 재개 때 다음 FAIL이면 누적 3회로 멈춘다.

### T35 · 라운드 3 (재검증) · 전체: PASS → `done` (누적 FAIL 2, 2026-12-16)

task-pipeline 재개 wf_062e9340-f64(사용자 지시). resume_hint의 rework·recheck를 그대로 쓰고, 라운드 1에서 static이 NOT TESTED로 남긴 C7·Q-R3-TESTSET-1을 static owned_fail_items에 더했다(C-15). Generator 재작업 3은 변경 0. 증거 `docs/evidence/T35/static/round3/` 등(Git 제외).

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C10 의사결정 기록 대조 | PASS (DEC-282 RULES §3~8, DEC-283 §9·10, DEC-284 구성·글꼴·Pillow·회전) | PASS | PASS | PASS |
| 의사결정 기록 | PASS (init_check DECISION 형식 OK) | PASS | PASS | PASS |
| C7 RULES.md 파서 실행 전 커밋 | PASS (samples/r3 첫 커밋 e8d2c6b, 생성 원본 sha256 14/14 일치, 파서 실행 0) | – | – | PASS |
| Q-R3-TESTSET-1 | PASS | PASS | – | PASS |
| C1·C2·C3·C6·C8·C9 회귀 | PASS | PASS | – | PASS |
| C4·C5 회귀 | – | PASS | – | PASS |

`done` 전 확인:
- ① C1~C10과 Q-R3-TESTSET-1이 모두 PASS다(R, 파서 실행 0).
- ② 의사결정 기록 점검 PASS. static 참고 사항 세 가지를 반영했다. DEC-282·283 Decision 문구를 승인 반영으로 고쳤고, `verify_r3.py` TOL_PT ±0.5pt를 DEC-284에 보충했고, 구현 보고에 COMPOUND 확인 줄을 추가했다.
- ③ 새 `확인 대기`: DEC-284(T35 시험 세트 구성·제작 방식). DEC-282·283은 사용자 승인.
- 최초 평가는 작업 ID만 받은 평가였다(wf_7cadc640-5fa 라운드 1 initial).

### T36 · 구현 1 → STOPPED_APPROVAL (평가 전, 누적 FAIL 0, 2026-12-16)

task-pipeline wf_6cc75399-5c7(사용자 지시). 평가 단계 전에 승인 대기로 멈췄다(평가 라운드 아님).
- generator-frontend: 조사만 했다(설치 0, 변경 0). npm `docling.rs-wasm@2.100.1`(MIT, 의존성 0, gzip 약 5.6 MB)을 확인했고, Rust·pdf-lib는 필요 없다(엔진에 `pages` 옵션이 있음). 사용자 고지: 모델 없는 경로는 텍스트층만 추출한다(제목·표·그림 없음).
- generator-backend: `bench/r3/{score,server_baseline,serve,run_quality}.py`, README, 테스트 36+1을 만들었고 `.gitignore`에 3줄을 추가했다. fast 36 passed, real 1 passed. 서버 기준선 11쪽 76/76·그림 3/3, K3 7건 기록, 2회 해시 동일. RULES §3 동률 결함을 발견했다(정상 순서를 틀림으로 셈).
- 사용자 결정(2026-12-16): ① 엔진 설치 승인(DEC-285) ② 동률 규칙 수정(DEC-290, DEC-282 §3 대체). DEC-286~289·291·292는 확인 대기로 기록(Generator 초안 번호를 조정).
- 공용 기록 해시: workflow 전후 변경 0. 작업 트리에는 `.gitignore`·`bench/`가 남았다(Generator 산출물).

### T36 · 승인 뒤 재개 1 → 라운드 1 · 전체: FAIL (누적 FAIL 1, 2026-12-16)

task-pipeline wf_e80e565d-f9a(사용자 지시). 최초 평가는 작업 ID만 받은 평가다(라운드 1 initial). 증거 `docs/evidence/T36/{static,unit,e2e,score,...}/`(Git 제외).
- 구현: generator-frontend가 `docling.rs-wasm@2.100.1`을 승인된 명령으로만 설치했다(DEC-285, integrity 일치). 이어 `bench/r3/web/`(벤치 페이지·Worker·어댑터·vendor 도구)와 Node 테스트 14개를 만들었다. generator-backend는 RULES §3 동률 문장 1곳과 score.py를 고쳤고(DEC-290), 서버 기준선을 다시 채점했다. 통합 담당으로 run_quality(wasm-nomodel)를 실행하고 전송량 측정을 Playwright 요청 이벤트로 바꿨다.
- 결과 요약(R):
  - 서버 Docling 기준선: 11쪽 76/76·그림 3/3. T35 세트에서 ko-a·b·c 통과, en-a 94.8% 미달, en-b·en-c 판정 보류(생성 의심 각 1).
  - 모델 없는 WASM: 11쪽 4항목 모두 일치 1/76(종류 51, 텍스트 23, 순서 72, 쪽 73), 그림–캡션 0/3 → 미달로 기록. 쪽 범위 1–5→11–15→6–10 처리 쪽 일치, 재요청 추가 변환 0, 전송량 5,513,884 B(15 MB 안), 외부 요청 0. 암호화 PDF는 `corrupt_pdf`(제품은 `encrypted_pdf`, DEC-294).

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C1~C5 | – | PASS(C1·C2·C4) | PASS(C1~C5) | PASS (경로별 미달은 기록 대상, 지시서) |
| C6 재현 | PASS | PASS | PASS | PASS |
| C7 정답 읽기 전용 | PASS | PASS | – | PASS |
| C8 단위 | – | PASS | – | PASS |
| C9 범위·Git 제외 | **FAIL** — `bench/r3/web/vendor/`(17.5 MB wasm)가 Git 무시 목록에 없음, 없는 경로 `bench/r3/engines/` | – | – | FAIL |
| C10 회귀 | PASS | PASS | – | PASS |
| C11 의사결정 기록 | **FAIL** — 어댑터 매핑·엔진 오류 코드·쪽 정의 DEC 없음, DEC-291 본문(CDP)과 구현(Playwright) 불일치 | – | – | FAIL |

### T36 · 재작업 1 → STOPPED_APPROVAL (2026-12-16)

- generator-backend: C9를 고쳤다. `.gitignore`의 `bench/r3/engines/`를 `bench/r3/web/vendor/`로 바꾸고 README에 `npm --prefix bench/r3 ci --ignore-scripts`·`run vendor`를 넣었다. check-ignore OK, 새 체크아웃 재현 SHA 일치, pytest 54 passed.
- generator-frontend: 코드 변경 0. DEC 초안 3건을 냈고 C-06 규칙대로 재평가 전에 승인 대기로 멈췄다(FAIL 소모 없음).
- 메인 세션: DEC-293~295(프런트), DEC-296(전송량 측정 원천, DEC-291 대체)을 확인 대기로 기록하고 DEC-291·290 본문에 대체·변경 파일을 적었다. 공용 기록 해시는 workflow 전후 변경 0. `samples/r3/RULES.md` 변경은 DEC-290 범위(1줄).
- remarks: generator-backend #1 응답 끝 JSON 블록 없음(기록만).

### T36 · 라운드 2 (재검증) · 전체: PASS → `done` (누적 FAIL 1, 2026-12-16)

task-pipeline 재개 wf_9454d36b-a73(사용자 지시). resume_hint의 rework·recheck를 그대로 썼다. Generator 재작업은 변경 0이었다(C9·C11 반영 상태 확인만, DEC-293~295 본문과 코드 행 대조 일치).

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C9 범위·Git 제외 | PASS (`git check-ignore -v` vendor wasm exit 0, `bench/r3/engines/` 없음) | – | – | PASS |
| C11 의사결정 기록 | PASS (DEC-285~296, DEC-291→296 대체 표기) | – | – | PASS |
| C1·C2·C4 | – | PASS (score.json 라운드 1과 바이트 동일) | PASS | PASS |
| C3·C5 | – | – | PASS | PASS |
| C6 재현 기록 (담당 S·E) | PASS | (담당 밖, 판정 안 함) | PASS | PASS |
| C7·C10 | PASS | PASS | – | PASS |
| C8 | – | PASS (37 passed) | – | PASS |

workflow 상태는 CONFLICT였다. 메인 세션이 넘긴 recheck에서 C6이 unit 회귀 목록에 들어 있었는데, unit이 "C6은 S·E 몫"이라며 판정하지 않아 빈칸이 생겼다. 지시서상 C6 담당은 S·E이고 둘 다 PASS다. 다른 판정이 아니라 담당 밖 항목이 비어 있었던 것이다. 사용자 결정(2026-12-16)으로 PASS 판정 → `done`.

`done` 전 확인:
- ① C1~C11 PASS(R 증거: 실제 Docling 기준선·실제 WASM 엔진·시스템 Chrome). 경로별 품질 미달(WASM 11쪽 1/76·그림 0/3, 서버 en-a 94.8%)은 지시서상 기록 대상이다.
- ② 의사결정 기록 점검 PASS.
- ③ 새 `확인 대기`: DEC-286~289, DEC-291~296. DEC-285·290은 사용자 승인.
- 최초 평가는 작업 ID만 받은 평가였다(wf_e80e565d-f9a 라운드 1 initial).
- 교훈: C-13에 산출물 폴더 Git 제외 규칙을 보충했다. recheck args의 회귀 목록은 지시서 담당 역할에만 넣는다(이번 CONFLICT 원인).

### T37 · 구현 1 → STOPPED_APPROVAL (평가 전, 누적 FAIL 0, 2026-12-16)

task-pipeline wf_4bf33dc9-d8f(사용자 지시). 평가 단계 전에 승인 대기로 멈췄다.
- generator-frontend: 조사만 했다(설치·내려받기·코드 변경 0). 모델 경로는 설치된 docling.rs-wasm 2.100.1의 `DigitalConverter` + ONNX Runtime Web이고, 쪽 래스터화에 pdf.js가 필요하다(목록 밖). WSL2 Chrome 159 WebGPU는 기본 어댑터 null이고, 플래그를 주면 SwiftShader 대체 어댑터만 나온다(`docs/evidence/T37/generator-frontend/webgpu-probe-wsl2.json`). GPU 경로 추정 전송량은 압축 전 약 218 MB다.
- generator-backend: `run_quality.py --path`, `score.py --compare`, README, `tests/test_t37_paths.py`(14), `.gitignore`의 `bench/r3/models/`를 만들었다. fast 51·real 1 passed, init_check FAIL 0. T36 결과 재채점이 동일했다.
- 사용자 결정(2026-12-16): ORT 1.30.0·Heron INT8·FP32·고지 파일(스냅샷 df257987d1fc) 승인(DEC-297·298), pdf.js bench 설치(DEC-299), WebGPU ③ WSL2 미지원 + SwiftShader 대체 기록 + 맥미니 하드웨어 GPU(DEC-300), GPU 상한 실측 후 기록(DEC-301). DEC-302~307 확인 대기(백엔드 초안 번호 조정).
- 공용 기록 해시: workflow 전후 변경 0.

### T37 · 승인 뒤 재개 1 (구현) → STOPPED_APPROVAL (평가 전, 누적 FAIL 0, 2026-12-16)

task-pipeline wf_4635fbf5-7cf(사용자 지시). 통합 실행과 평가 전에 승인 대기로 멈췄다.
- generator-frontend: 승인된 것만 설치·내려받기 했다. ORT 1.30.0(+17), pdfjs-dist 6.5.438(@napi-rs/canvas 제외), 모델 5개(INT8·FP32 SHA-256이 승인값·SHA256SUMS와 일치, 약 30초). 이어 `bench/r3/web/`(paths.js, model-worker.js, raster.js, fetch-models.mjs, bench.js·index.html·vendor 확장)을 만들었다. node 테스트 25 pass.
  - 브라우저 확인(Playwright route 방식): INT8 CPU 1스레드는 변환까지 성공했고 범위 11–15 → [11], 재요청 캐시 적중이었다. 스레드 8은 세션 생성 중 멈췄고, FP32 172 MB 적재 중에는 브라우저가 닫혔다(원인 미확인, 실제 서버에서 재확인 필요). SwiftShader WebGPU 추론은 쪽당 약 65초다. 모델 경로 오류 4종은 모두 `no_text_layer`로 나왔다(DEC-309).
- generator-backend: `run_quality.py` 어댑터·백엔드 폴백 판정(`webgpu_summary`·`path_checks`), README K9 표에 승인값, 단위 테스트 3개 추가(fast 54 passed). 통합 실행은 아직이다.
- 사용자 결정(2026-12-16): WSL2 SwiftShader FP32는 11쪽 샘플 3구간만, 이 경로만 구간 상한 900초(DEC-316). DEC-308~315 확인 대기(백엔드 초안 308 → 315).
- 공용 기록 해시: workflow 전후 변경 0.

### T37 · 승인 뒤 재개 2 → 라운드 1 · 전체: PARTIAL (FAIL 0, 누적 FAIL 0, 2026-12-16)

task-pipeline wf_b756cf63-998(사용자 지시). 최초 평가는 작업 ID만 받은 평가다(라운드 1 initial). generator-frontend는 계약을 맞췄다(paths.js·bench.js, node 28 pass, DEC-317·318). generator-backend는 통합 담당으로 실제 정적 서버 8020·시스템 Chrome 159·COOP/COEP에서 세 경로를 실행했다. 증거 `docs/evidence/T37/`(Git 제외).
- 결과(R):
  - nomodel 회귀: T36과 재현 동일, 전송 5,524,598 B.
  - INT8 CPU: ORT wasm, numThreads 8, crossOriginIsolated. 3회 재현 동일, 약 1분. 11쪽 4항목 일치 68/76(종류 73·텍스트 71·순서 72·쪽 76), 그림–캡션 0/3 → 미달. T35는 순서쌍 94.1~100%, 재현율 99.2~99.8%, 그림–캡션 0~1개. ko-b·ko-c·en-b는 판정 보류(생성 의심 각 1), 나머지 셋은 미달. 전송 68,496,579 B ≤ 100 MB.
  - FP32 WebGPU(WSL2 SwiftShader, isFallbackAdapter=true, DEC-316 11쪽 3구간): 2회 재현 동일, 약 11분, wasm 폴백 0. 11쪽 블록 해시가 INT8과 같다. 전송 171,693,436 B ≤ 200 MB. 버튼 전 모델 요청 0.

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C1 11쪽 정답표 대조 기록 | – | PASS | PASS | PASS (결과 자체는 미달로 기록) |
| C2 T35 세트 | – | NOT TESTED | NOT TESTED | NOT TESTED — INT8 표·4경로 비교표 있음, FP32 T35는 맥미니 대기(DEC-316) |
| C3 요청 범위 | – | – | PASS | PASS (INT8) |
| C4 그림 출처 | – | NOT TESTED | NOT TESTED | NOT TESTED — INT8 전체·FP32 11쪽 bbox 0~1·비율 ±1% 안, FP32 T35는 맥미니 대기 |
| C5 WebGPU 실제 실행 | – | – | NOT TESTED | NOT TESTED — SwiftShader 대체 어댑터 증거만, 하드웨어 GPU(맥미니) 미실행(DEC-300) |
| C6 전송량 | – | – | PASS | PASS |
| C7 재현 기록 | PASS | – | PASS | PASS |
| C8 규칙·모델 구분 | PASS | – | PASS | PASS |
| C9 범위·보호 | PASS | – | – | PASS |
| C10 회귀·기록 | PASS | PASS | – | PASS |

- 남은 항목(사람·다른 기기 확인): 맥미니 하드웨어 WebGPU에서 FP32 실행(C5)과 T35 6문서 FP32 품질(C2·C4). 확인 주체는 사용자(맥미니). 공용 기록 해시는 workflow 전후 변경 0.
- 관찰: FP32와 INT8의 11쪽 블록이 같아, 하드웨어 GPU에서도 품질 차이는 작을 것으로 보인다(추정, 미검증). 모델 경로도 11쪽 캡션 0/3, T35 완전 통과 0개라 PRD3 K1·K2 기준으로는 아직 미달이다. G1 판정(T39)에 영향이 크다.

### T37 · 라운드 2 (재검증, verify_only) · 전체: FAIL (누적 FAIL 1, 2026-12-16 맥미니) → 재작업 1 → STOPPED_APPROVAL

task-pipeline wf_9e1e3b68-8a9(사용자 지시, 맥미니 Apple M4 Pro, 시스템 Chrome 159.0.8154.60 헤드리스, 임시 프로필). 평가부터 시작해 recheck C2·C4·C5만(e2e C2·C4·C5, unit C2·C4). 공용 기록 해시는 workflow 전후 변경 0. 이 기기에 `bench/r3` 의존성·vendor·모델(SHA-256 일치)을 사용자 승인으로 설치(모두 Git 제외).

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C2 T35 세트 | – | PASS(단독, 재채점 diff 0) | FAIL | **FAIL** — FP32 T35 6문서 재현율 99.237~99.760%, 순서쌍 94.0~100%, 미달 3(ko-a·ko-c·en-a)·판정 보류 3, 실패 구간 0. 4경로 비교표(서버·nomodel·INT8을 맥에서 재실행)의 T35 칸에 원본 쪽 결과·미지원 요소 표시가 없음(`score.py` `_cell_doc`). unit과 e2e가 달랐으나 FAIL 우선 |
| C4 그림 출처 | – | PASS | PASS | PASS — 11쪽 bbox 0~1, 비율 오차 ≤0.42%, 원본 쪽 일치. T35 그림 14개 그림·캡션 원본 쪽 14/14, 비율 ±1% 미달 ko-b·en-a·en-b(결과 그대로 기록) |
| C5 WebGPU 실제 실행 | – | – | PASS | PASS — apple/metal-3, isFallbackAdapter=false, EP webgpu, wasm 폴백 0, 17구간 backend=webgpu 실패 0, 2회 재현(추론 해시 17/17 동일), 1회 약 23초. 데스크톱 Safari는 미지원 기록(원격 자동화 설정 영구 변경 필요, 사용자 원치 않음, D-022) |
| C7~C10 | PASS | – | – | PASS 유지 — 3c72356 이후 코드 변경 0, baseline 해시 일치, init_check FAIL 0 |

- 관찰: 이 맥의 INT8 CPU 11쪽 70/76(WSL2 68/76), FP32 하드웨어도 70/76·캡션 0/3. 하드웨어 FP32 추론 해시는 SwiftShader와 다름. 서버 Docling은 맥 재실행 11쪽 76/76, T35 통과 5·미달 1(en-a 비율).
- 재작업 1(generator-backend, C2): `bench/r3/score.py`에 `_cell_doc_extra`(그림·캡션 원본 쪽 a/n, 미지원 요소 id:result|없음, 실패 구간|없음), `bench/r3/tests/test_t37_paths.py` 테스트 1개 추가(M). pytest not real 58 passed, real 1 passed. 공식 비교표 재생성은 evaluator-e2e 몫(보류). COMPOUND 확인함: C-01·C-02·C-06.
- STOPPED_APPROVAL: DEC-319(표시 형식, DEC-307 보충) 기록 요청 → 메인 세션이 DEC-319(확인 대기) 기록, COMPOUND C-20 추가(C-14 정리, 상한 15).
- 재개(사용자 지시 필요): resume_hint 그대로 — rework generator-backend C2, recheck e2e C2(회귀 C4·C5)·unit C2·C4·static C7~C10, prior_fail_rounds 1.

### T37 · 재작업 1 재개 → 라운드 3 (재검증) · 전체: CONFLICT (FAIL 0, 누적 FAIL 1, 2026-12-16 맥미니)

task-pipeline wf_4811551f-673(사용자 지시, resume_hint 그대로). 직전 wf_288c9597-917은 메인 세션이 `verify_only: true`를 rework와 함께 넣어 INVALID_ARGS(에이전트 호출 0). 공용 기록 해시는 workflow 전후 변경 0.
- 재작업 1 재개(generator-backend): 코드 추가 변경 0(이전 실행이 넣은 `_cell_doc_extra` 확인), pytest not real 58 passed, 실제 score.json 4개로 비교표를 scratch에 재생성해 FP32 값 대조. COMPOUND 확인함: C-20·C-01·C-02·C-06. remarks: 응답 끝 JSON 블록 없음(구조화 결과 누락, 보고 원문은 있음).

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C2 T35 세트 | NOT TESTED(담당 아님, E·U) | PASS | PASS | 메인 세션 판단 PASS(아래) — score.json 4경로 라운드 2와 바이트 동일, 비교표 T35 칸 24/24에 그림·캡션 원본 쪽 a/n·미지원 요소·실패 구간 표시, score.json 독립 대조 불일치 0. 실패 구간 표시는 실제 데이터에 실패가 없어 M 테스트로만 확인 |
| C4 그림 출처 | – | PASS | PASS | PASS — 하드웨어 FP32 재실행(r3) 채점이 라운드 2와 같음, T35 그림 원본 쪽 14/14, 비율 미달은 그대로 기록 |
| C5 WebGPU 실제 실행 | – | – | PASS | PASS — 재실행 22초, apple/metal-3, isFallbackAdapter=false, 17/17 webgpu, 라운드 2 대비 블록·추론 해시 17/17 동일, 전송 174,618,554 B ≤ 200 MB |
| C7~C10 | PASS | – | – | PASS — 변경은 score.py 표시 함수와 테스트 1개, baseline 일치, init_check FAIL 0, DEC-319 형식 OK |

- CONFLICT 원인: static이 C2를 "NOT TESTED(static 몫 아님, 지시서 C2 담당 E·U)"로 적어 workflow가 판정 불일치로 셌다. 판정이 갈린 것이 아니라 담당 밖 표기다. 증거: `docs/evidence/T37/{static,unit/round3,e2e/round3}/`(맥미니).
- 경미: `_cell_doc_extra` docstring이 "재작업 2"로 적힘(기록상 재작업 1, static 지적, 판정 영향 없음).
- 최종(2026-12-16): 메인 세션이 rounds 원문을 대조했다. C2를 판정한 unit·e2e가 모두 PASS이고 static은 담당 밖 표기라 판정 불일치가 아니다. C1·C3·C6은 라운드 1 PASS이고 이후 변경은 비교표 표시 함수뿐이라 채점 값 영향 없음(score.json 바이트 동일). 최초 평가는 작업 ID만 받은 평가(라운드 1 initial). 의사결정 기록 점검 통과(DEC-319 포함). 사용자가 권장대로 확정 → **전체 PASS → `done`**. 새 확인 대기: DEC-302~315·317~319.

### T52 · 구현 1 → 라운드 1 (initial) · 전체: FAIL (누적 FAIL 1, 2026-12-16 맥미니) → STOPPED_ROUTING

task-pipeline wf_d7155e22-f55(사용자 지시). 최초 평가는 작업 ID만 받은 평가(initial). 공용 기록 해시는 workflow 전후 변경 0.
- generator-frontend: `bench/r3/web/adapter.js`(그림 직속 caption 자식을 그림 바로 뒤 블록으로, 연결은 `captions` 참조만, 나머지 자식은 `skippedPictureChildren`), `bench.js`(`includeRaw`/`rawDocument`), `tests/adapter.test.mjs` 8개 추가(옛 어댑터에서 7개 실패 확인). node 36 pass. COMPOUND 확인함: C-01·C-02·C-06.
- generator-backend: `run_quality.py --save-raw`, `diagnose.py`(신규, DEC-321 독립 재구현 대조·변경 영향·미달 진단·재채점 확인), `tests/test_t52_diagnose.py`, README T52 절. pytest not real 80 passed. 통합(맥미니, apple/metal-3): 세 경로 각 2회 reproducible True, 원본 해시 같음, FP32 원본 17/17이 dump_raw.py와 같음. 회전 쪽 래스터 틀 실험(코드 변경 없이 경로 가로채기) → 일반 개선 아님, 변경 0. COMPOUND 확인함: C-01·C-02·C-05·C-06·C-08·C-13·C-15·C-20.
- 결과(R): 두 모델 경로 11쪽 76/76·그림–캡션 3/3(전수 일치), T35 그림–캡션 전 문서 n/n, 재현율 99.9~100%. 통과 문서 INT8 1(ko-c)·FP32 2(ko-a·ko-c). 남은 미달: 영어 순서쌍(en-a 93.1/94.8%, en-b 94.1%, en-c 96.0%), 그림 좌표 비율 1.0~1.6%, 생성 의심 ko-b·en-b·en-c 각 1(텍스트층 덮임률 1.0, 정답 여러 블록 병합). 원인 분류: 엔진 규칙 단계·미확정, 어댑터·벤치로 확정된 원인 없음. 추론 해시 T37과 17/17 같음, 블록 차이는 캡션 추가뿐.

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C1 어댑터 단위 | – | PASS | – | PASS (M) |
| C2 원본 연결 전수 | – | – | PASS | PASS |
| C3 재실행·재현 | – | – | PASS | PASS |
| C4 변경 영향 | – | – | PASS | PASS |
| C5 채점·비교표 | – | PASS | PASS | PASS |
| C6 미달 진단표 | PASS | – | PASS | PASS |
| C7 채점 불변 | PASS | PASS | – | PASS (기준은 T37 라운드 3 사본, DEC-328) |
| C8 수정 원칙 | PASS | – | – | PASS |
| C9 README 기록 | PASS | – | FAIL | **FAIL** — README "T35 그림–캡션 전 문서 0/n → n/n"이 실제 수정 전 값(INT8 ko-a 1/3·ko-b 1/2·ko-c 1/2, FP32 ko-a 1/3·ko-b 1/2)과 다름 |
| C10 범위·보호 | PASS | – | – | PASS |
| C11 회귀·DEC | FAIL | PASS | – | **FAIL** — 새 결정 5건(회전 래스터 미수정, DEC-290 서버 기준선 재해석, includeRaw 계약, 그림 caption 자식 content_layer 필터, diagnose 자동 분류)이 DECISION.md에 없음. 회귀(init_check FAIL 0, pytest 80, node 36)는 통과 |

- STOPPED_ROUTING: C11은 담당 Generator가 없는 기록 항목 → 메인 세션이 Generator 초안으로 DEC-324~330(확인 대기)을 기록했다. C9는 generator-backend 재작업.
- 관찰: `npm --prefix bench/r3 test`(`node --test web/tests/`)는 Node 26에서 폴더 인자 오류로 실패(기존 문제, package.json 범위 밖). 동작하는 명령은 `node --test bench/r3/web/tests/*.test.mjs`.

### T52 · 재작업 1 → 라운드 2 (재검증) · 전체: PASS (누적 FAIL 1, 2026-12-16 맥미니) → `done`

task-pipeline wf_13562ed6-b21(사용자 지시). 공용 기록 해시는 workflow 전후 변경 0.
- 재작업 1(generator-backend, C9): `bench/r3/README.md` 수정 전후 문단을 compare-before-after 값으로 정정(수정 전 T35 그림–캡션 INT8 1/3·1/2·1/2·0/3·0/2·0/2, FP32 1/3·1/2·0/2·0/3·0/2·0/2 → 6문서 n/n, 재현율 99.24~99.78% → 99.88~100%). COMPOUND 확인함: C-06.

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C9 README 기록 | PASS(README 수치 score.json 재추출 대조 전부 일치) | – | PASS(수치 50/50, 명령 그대로 실행 바이트 동일) | PASS |
| C11 회귀·DEC | PASS(init_check FAIL 0, pytest 80, node 36, DEC-324~330 형식 OK) | PASS | – | PASS |
| C1·C5·C7 (회귀) | C7 PASS | C1 PASS(M)·C5 PASS(7경로 재채점 바이트 동일)·C7 PASS | C5 PASS | PASS |
| C2·C3·C4·C6 (회귀) | C6 PASS | – | PASS(C3은 결과 해시 704개 불변·README만 변경 근거로 유지) | PASS |
| C8·C10 (회귀) | PASS | – | – | PASS |

- 최종(2026-12-16): 메인 세션이 rounds 원문을 대조했다. 최초 평가는 작업 ID만 받은 평가(라운드 1 initial). 모든 완료 조건 PASS(C1은 M이 지시서 R/M 기준), R 증거(맥미니 하드웨어 WebGPU 세 경로) 있음, 의사결정 기록 점검 통과 → **전체 PASS → `done`**. static 지적에 따라 COMPOUND C-20 규칙에 문서 요약 수치 대조를 보충. 새 확인 대기: DEC-320~330.

### T38 · 구현 1 → 라운드 1 (initial) · 전체: FAIL (누적 FAIL 1, 2026-12-17 WSL2) → STOPPED_ROUTING

task-pipeline wf_69ca342e-3de(사용자 지시). 공용 기록 해시는 workflow 전후 변경 0. 반환 상태 STOPPED_ROUTING: '의사결정 기록' FAIL 3건(세 Evaluator)은 담당 Generator가 없는 메인 세션 기록 몫이라 자동 라우팅 불가.
- 구현 1(generator-frontend, `bench/r3/web/**`): `measure.html`·`measure-page.js`·`measure.js`(측정 모드, 다섯 시점, 지속 실행 K7, 전송량 K8, WebGPU K6, serve.py 스키마 사본 `RESULT_SPEC`), `sw.js`(벤치 전용 SW 저장소·네트워크 바이트 계수), `bench-manifest.json`, `bench.js`(+27/−6 noCache·resetEngine·measureHooks), `tests/measure.test.mjs`(17). node 53 passed. COMPOUND 확인함: C-06·C-08·C-13·C-20. DEC 초안 A~G → DEC-341~347.
- 구현 1(generator-backend): `serve.py`(`RESULT_SCHEMA` t38-v1, `POST /api/results`·`GET /api/results/schema`, `--models`·`--results-dir`·`--no-results`), `aggregate.py`, `railway_measure.py`(run·c6a·ledger·usage·copies·import, 비밀번호 `~/.flowreader_pw`만), `MEASURE.md`, `tests/test_t38_results.py`(41), `.gitignore`에 `bench/r3/tools/`. cloudflared-linux-amd64 2026.12.1을 `bench/r3/tools/`에 받음(SHA256 0b11d07d…7657, 릴리스·digest 일치, DEC-332). pytest not real 121, real 1. COMPOUND 확인함: C-06·C-08·C-09·C-13·C-18·C-20. DEC 초안 → DEC-333~340.
- 통합 확인(generator-backend, WSL2 Chrome 159 headless): nomodel 5회·int8-cpu 5회 각 30줄 ok, 허용 밖 값 0, 금지 POST 400/413 저장 0. 리허설(로컬 제품 서버) C6a same=True, 실제 Railway 호출 0. 발견: ① 지속 실행 400회 상한이 5분보다 먼저 끝나 '충족' 판정 ② K8 대조에 모델 바이트 제외 ③ 루프백 리허설이 깨움·준비됨 조건으로 절차대로 안 돎(장부 인위 조작으로만 진행) ④ 시크릿 컨텍스트·tmpfs 프로필에서 SW `cache.put` 실패(디스크 영속 프로필만 성공), fp32는 headless SwiftShader(구간 약 300초).
- 메인 세션 기록(반환 뒤): DEC-333~348(348은 터널 공개 범위 임시안, 사용자 확인 필요).

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C1 측정 도구 | PASS(원자료 595건 재검사 거절 0, 금지 값 12종 중 11종 거절·runId 64자 토큰만 통과) | – | PASS(serve 8020 + 시스템 Chrome nomodel 5회 30줄, 재검사 불일치 0, 금지 본문 400·17KB 413 저장 0) | PASS |
| C2 데스크톱 실측 | – | – | NOT TESTED(단독: WSL2 Chrome 기기 경로만 int8 first 중앙값 3961.8 ms·next 2880.9 ms·reopen 24.5 ms, fp32 first 293609 ms; Railway·맥 미측정) | NOT TESTED |
| C3 iPhone 실측 | – | – | NOT TESTED(사람 확인 PO, iPhone Railway는 맥 필요) | NOT TESTED |
| C4 지속 실행 | – | – | **FAIL**(nomodel이 MAX_SUSTAINED 400회에 걸려 13.4초에 끝났는데 aggregate가 '충족'. int8 300.5초·102회·증가율 −8.2%·과부하 중단·복구 예) | FAIL |
| C5 전송량 | – | – | **FAIL**(K8 상한을 bytes.extra만과 대조, 모델 제외. int8 9.8+55.8 MB, fp32 12.8+159.0 MB) | FAIL |
| C6 집계표 | – | PASS(M, 41 passed, 2회 바이트 동일) | PASS(E 부분, 2회 동일) | PASS |
| C6a 기준선 동일성 | – | – | NOT TESTED(보류: Railway 원자료 필요) | NOT TESTED |
| C7 비용 준수 | NOT TESTED(Railway 실측 전) | – | NOT TESTED(보류: 측정 전후 사용량 필요) | NOT TESTED |
| C8 기록 항목 | **FAIL**(원자료 587/587건 evidencePath 없음, 기기 시간 기록 529건 bytes 없음) | – | – | FAIL |
| C9 범위·보호 | PASS(제품 변경 0, baseline 16/16, 비밀번호 grep 0) | – | – | PASS |
| C10 회귀·기록 | PASS(init_check FAIL 0) | PASS(backend 89, bench 121, vitest 299, node 44) | – | PASS |
| 의사결정 기록 | **FAIL** | **FAIL** | **FAIL** | FAIL → 메인 세션이 DEC-333~348 기록 |
| Q-R3-G1-PERF-1 | – | – | NOT TESTED | NOT TESTED |

- 증거: `docs/evidence/T38/{static,unit,e2e,integration,rehearsal}/`(WSL2, Git 제외).
- FAIL 담당: C8 → generator-backend, C4 → generator-frontend(5분 조건)·generator-backend(집계 판정), C5 → generator-backend, 의사결정 기록 → 메인 세션(기록 완료, 재검증 대상).
- 사용자 확인 필요: DEC-336 C6a 호출 몫((a) 계획 안 / (b) 별도 소량 승인), DEC-345 WSL2 fp32 SwiftShader와 워치독 120초, DEC-348 터널로 쓰기 엔드포인트·`/models/` 공개.
- 사용자 결정(2026-12-17): C6a는 별도 승인(DEC-350, 변환 103·업로드 51 총 상한), WSL2 fp32-webgpu는 미수행(DEC-349), 터널은 측정 중에만(DEC-348 ③ 승인).

### T38 · 재작업 1 → STOPPED_APPROVAL (평가 전, 누적 FAIL 1, 2026-12-17 WSL2)

task-pipeline wf_fa82dd2d-d2f(사용자 지시, rework: 평가 FAIL C4·C5·C8 + 사용자 결정 DEC-348~350 + 통합 지적 INT-rehearsal·INT-sw-cache 포함). 공용 기록 해시는 workflow 전후 변경 0. Generator 두 역할이 DEC 초안 기록을 needs_approval로 올려(C-06) 평가 전에 멈춤.
- 재작업 1(generator-frontend): `measure.js`·`measure-page.js` 지속 실행 400회 종료 상한 삭제(30회·5분 둘 다), 변환별 기록 상한 400·실패 30회 중단·덮어쓰는 저장 키. `sw.js` cache.put 실패 → 507·`cache_put_quota_exceeded`/`cache_put_failed`, 회차 전후 storage.estimate(스키마 칸 없어 기록 안 됨). DEC-349 시작 거절(`fp32_webgpu_not_measured_wsl2`, 소프트웨어 어댑터 `webgpu_software_adapter`). node 57 passed. R: nomodel 지속 실행 300 s·8975회·증가율 −2.8%·오류 0, 시크릿 int8 5회차 `cache_put_quota_exceeded`(회차마다 약 105 MB 누적), DEC-349 거절 확인. COMPOUND 확인함: C-06·C-08·C-13·C-20.
- 재작업 1(generator-backend): `serve.py` evidencePath 서버 채움·`--evidence-prefix`, `aggregate.py` 5분 조건·K8 모델 포함·DEC-349 미수행·전송량 연결, `railway_measure.py` C6a 몫 장부·루프백 리허설 조건 기록만·wake/실패 bytes·스니펫 bytes, MEASURE §0·§2·§4·§5.1~5.3·§6~§8, 테스트 41 → 50(bench 131 passed). R: 실제 POST evidencePath 덮어쓰기, 루프백 리허설(로컬 제품 서버) ready·after-wake·c6a 모두 exit 0·same=True, 장부 측정 몫 변환 4·업로드 2, C6a 몫 변환 3·업로드 1. Railway 호출 0. 브라우저 C1 재수집은 프런트 동시 수정으로 미실행. COMPOUND 확인함: C-01·C-02·C-05·C-06·C-08·C-13·C-20.
- 메인 세션 기록: DEC-351~358(Generator 번호 충돌로 재번호: 프런트 351·352, 백엔드 353~358), DEC-333·336·338·345 본문 보충.
- 남은 관찰: `storage` 스키마 칸 미합의(값은 로그에만), 통합 원자료의 int8 transfer 중 `model: 0` 행이 '충족'으로 집계됨(Evaluator 확인 필요), 화면 숨김 복구는 PO 실기기.

### T38 · 라운드 2 (재검증, verify_only) · 전체: FAIL (누적 FAIL 2, 2026-12-17 WSL2) → 재작업 2 → STOPPED_DEC

task-pipeline wf_e2c15eea-144(사용자 지시: 평가만 하는 방식으로 재개). DEC-359 반영 뒤 첫 실행. 평가부터 시작해 recheck(C4·C5·C8·의사결정 기록·USER-DEC-348~350 + 회귀 C1·C6·C9·C10·INT 2건, 변경 파일은 재작업 1의 9개). 라운드 2가 FAIL이라 같은 실행 안에서 재작업 2가 돌았고(HARNESS §6 같은 동의 범위), Generator 두 역할이 `dec_drafts`를 내 평가 전에 `STOPPED_DEC`로 멈췄다. integration_owner를 넘기지 않아 통합 확인은 없었다. 공용 기록 해시는 workflow 전후 변경 0.

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C8 기록 항목 | FAIL | – | FAIL | **FAIL** — evidencePath는 해결(새 원자료 전부 채워짐, 위조 값 덮어씀, T38 밖 폴더면 serve.py exit 2). 그러나 지속 실행 기록에 §8.2 전송량이 없음: static 502건 중 412건, e2e 1023건 중 933건 누락. `runSustained`가 bytes도, 같은 runId의 transfer 기록도 보내지 않아 DEC-354 실행 연결 0 |
| C5 전송량 | FAIL | FAIL | FAIL | **FAIL** — 모델 포함 대조(extra+model)는 해결, 정상 회차 int8 65,633,590 B·nomodel 5,498,329 B·자동 모델 0. 그러나 `aggregate.transfer_rows`가 실패 회차(ok:false)도 판정: int8 asset_fetch_failed(모델 0·18 B) '충족', cache_put_quota_exceeded(모델 2배 111,606,514 B) '미달'. 실패 회차 반례 테스트 없음 |
| C4 지속 실행 | – | – | NOT TESTED | NOT TESTED — WSL2 부분은 고쳐짐: nomodel 8991회·300 s·−1.8%·과부하 중단·복구, int8 100회·302.7 s·+6.5%, 집계 '충족', 5분 미만은 '조건 미충족'. 실제 화면 숨김은 headless·WSLg에서 만들 수 없어 visibilitychange 흉내(M)로만 확인. iPhone(PO)·맥 미측정 |
| 의사결정 기록 | PASS | PASS | PASS | PASS — 재작업 1 결정이 DEC-345·351~358에 모두 있음, init_check DECISION OK |
| USER-DEC-348-349 | PASS | – | – | PASS — MEASURE 터널 측정 중에만·pgrep 확인, `webgpuPlanBlock` wsl2 fp32·소프트웨어 어댑터 거절, 집계 '미수행' |
| USER-DEC-350 | PASS (M) | PASS (M) | – | PASS (M) — 측정 몫 100/50/25·C6a 몫 3/1/0 따로, 총 103/51/25, 초과 차단. 실제 Railway 호출 0 |
| C1 측정 도구 (회귀) | PASS | – | PASS | PASS — e2e nomodel 5회 30줄 불일치 0·금지 값 0·금지 본문 400/413 저장 0, static JSONL 14개 2128건 재검사 거절 0 |
| C6 집계 (회귀) | – | PASS | PASS | PASS — 같은 원자료 2회 집계 바이트 동일 |
| C9 범위·보호 (회귀) | PASS | – | – | PASS — 제품·배포 변경 0, baseline 16/16, 비밀번호 0, 외부 LLM 0, 새 의존성 0 |
| C10 회귀·기록 (회귀) | PASS | PASS | – | PASS — init_check OK 76·WARN 1·FAIL 0, backend not real 89, bench 130, vitest 299, node 57 |
| INT-rehearsal | – | – | PASS | PASS — 로컬 제품 서버로 ready·after-wake·c6a·ledger exit 0, 장부 조작 없음, C6a same=True |
| INT-sw-cache | – | – | PASS | PASS — 시크릿 int8 5회차 `cache_put_quota_exceeded`, 디스크 프로필 5회 실패 0 |

- 지적(FAIL 아님): MEASURE.md 76행 시크릿 누적 '약 68.7 MB/회'가 실측·DEC-351의 약 105 MB/회와 다름(static, C-20). DEC-345 제목 '상한 400회'가 낡음(e2e) → 메인 세션이 제목 수정. 실패 회차 모델 바이트 이중 계수는 프런트 측정 쪽 원인 추정(unit·e2e 참고).
- 재작업 2(generator-frontend, C8): `measure.js` `bytesFromDelta`·`sustainedRecord`/`sustainedSummaryRecord`에 bytes, `measure-page.js` `runSustained` 변환별 앞뒤 swStats 차이·실행 시작부터 요약까지·`unexpected_reload` 요약은 `state.sustainedStats0`부터. Node 테스트 2개 추가(59 pass), bytes를 뺀 변이로 실패 확인. R: WSL2 Chrome 디스크 프로필 nomodel 지속 실행 305.7 s·8939회, int8-cpu 342.1 s·97회(요약 total 65,637,281 B), 강제 새로고침 요약 5,543,980 B → 원자료 926건 §8.2 전송량 누락 0(own 926), 증거 경로 누락 0. tmpfs 프로필 1회 `cache_put_failed`(DEC-358 조건). 남은 관찰: 실패 요약 2건의 '시간' 누락(ms null). COMPOUND 확인함: C-06·C-08·C-13·C-20.
- 재작업 2(generator-backend, C5): `aggregate.py` 실패 회차(`ok:false` 또는 `error`) → 판정 값 '실패 회차'(충족·미달 제외), 행 `ok`·`error`, 표 `성공`·`오류` 열. MEASURE.md 판정 값 목록. 반례 테스트 1개(bench not real 131 passed). R: 원자료 세 묶음 재집계에서 실패 회차를 충족·미달로 센 수 0, 두 번 집계 바이트 동일. 보류: C1·C2·C4 장시간 측정·통합 C1 재수집(범위 밖). 미확정: `transfer_index` 연결이 실패 기록 bytes도 씀. COMPOUND 확인함: C-01·C-02·C-06·C-20.
- 메인 세션 기록(반환 뒤): DEC-360(프런트 초안)·DEC-361(백엔드 초안) 확인 대기, DEC-354 Impact 대체 자리, DEC-345 제목 수정.

### T38 · 라운드 3 (재검증, verify_only) · workflow CONFLICT → 판정 PARTIAL (FAIL 0, 누적 FAIL 2, 2026-12-17 WSL2)

task-pipeline wf_f9cad250-6c4(사용자 지시: 재작업 2를 평가만 하는 방식으로 재개). recheck C5·C8 + 회귀, 변경 파일은 재작업 2의 6개. Generator 호출 0. 공용 기록 해시는 workflow 전후 변경 0.

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C8 기록 항목 | PASS | – | PASS | PASS — 재작업 2 원자료 926건(static)·e2e 새 원자료 1018건(0470de2) §8.2 전송량 누락 0(라운드 2 누락 933), evidencePath 누락 0, 지속 실행 nomodel 815·int8 110건 자기 bytes null 0, 금지 값 0 |
| C5 전송량 | NOT TESTED | PASS | NOT TESTED | **NOT TESTED** — FAIL 원인(실패 회차 판정)은 세 역할 모두 해결 확인: 실패 회차를 충족·미달로 센 수 0, 성공 int8 65,633,590 B ≤ 100 MB·nomodel 5,498,329 B ≤ 15 MB·자동 모델 0, 경계 입력도 '실패 회차'. unit은 자기 몫(집계)만 PASS, static·e2e는 iPhone(PO)·맥 전송량이 없어 항목 전체 NOT TESTED. 판정 차이는 범위 차이라 재확인 없이 NOT TESTED로 확정 |
| 의사결정 기록 | PASS | PASS | PASS | PASS — DEC-360·361 7필드·확인 대기·목록·부록 B |
| USER-DEC-348-349 | PASS | – | – | PASS |
| USER-DEC-350 | PASS (M, 이전 증거 유지) | PASS (M) | – | PASS (M) — railway_measure.py·serve.py 변경 0, Railway 호출 0 |
| C1 (회귀) | PASS | – | PASS | PASS — e2e 390×844 nomodel 5회 전송 실패 0, 1018줄 재검사 불일치 0, 금지 값 400·17 KB 413, 위조 evidencePath 덮어씀 |
| C6 (회귀) | – | PASS | PASS | PASS — 같은 원자료 2회 집계 동일 |
| C9 (회귀) | PASS | – | – | PASS |
| C10 (회귀) | PASS | PASS | – | PASS — init_check FAIL 0, backend 89, bench 131, vitest 299, node 59 |
| INT-rehearsal | – | – | PASS | PASS (관련 코드 변경 0, 이전 증거 유지, 새 집계로 리허설 원자료 누락 0) |
| INT-sw-cache | – | – | PASS | PASS — 시크릿 int8 5회차 507·실패 회차로 기록, 디스크 프로필 실패 0 |

- 지적(FAIL 아님, static): 예전 코드로 만든 개발 원자료(integration/raw, e2e/hold/raw)는 최종 측정 원자료로 쓰지 않는다. MEASURE.md 76행 '약 68.7 MB/회'가 DEC-351의 약 105 MB/회와 여전히 다름. DEC-361 Impact의 미해결 두 가지(`transfer_index`가 실패 기록 bytes도 연결, 실패 회차 모델 이중 계수)가 남음.
- 이번 라운드로 WSL2에서 자동으로 판정할 수 있는 항목은 모두 PASS. 남은 NOT TESTED는 실측(Railway·iPhone·맥) 몫.

### T38 · 구현 2 (갱신 절 G5·G6) → STOPPED_DEC (평가 전, 누적 FAIL 2, 2026-12-18 맥미니)

task-pipeline wf_8746bf91-208(사용자 실행 동의 2026-12-18 "진행하자"). Planner 갱신 절(2026-12-18, DEC-362~369) 뒤 Generator 몫 구현. 순차(generator-backend → generator-frontend, 공용 기대 파일 때문), 통합 확인 generator-frontend. Generator 두 역할이 `dec_drafts`를 내 평가 전에 `STOPPED_DEC`(DEC-359). 평가 0회라 FAIL 수 변화 없음. 실행 전후 공용 기록 해시 동일.

- generator-backend (COMPOUND 확인함): `bench/r3/MEASURE.md` §0~§6 회차 단위 재작성(G1 환경, 회차마다 터널, 15분 규칙 §2.2, 회차 체크리스트 ①②③R §2.3, `sessions.md` 양식, 정본 위치, §5.3 북마클릿, §5.4 C6a WSL2, §5.2·원격 웹 속성 보기는 참고·이력), `aggregate.py`(DEC-363·364·365·367 미수행 행 원자료 없이도, n은 ok·error 없음만, 비교 기준 열, DEC-362 비고), `railway_measure.py`(`records_from_import`, `import` 옵션), `serve.py`(basis `bookmarklet`), `tests/fixtures/t38-bookmarklet-{ready,after-wake,timeout}.json`, `test_t38_results.py`(새 11개, 기존 단언 유지용 fixture, 빈 원자료 단언 1개 새 규칙으로 변경). pytest bench/r3 not real 142 passed, backend not real 89 passed, init_check FAIL 0. 판단: 기존 측정 모드로는 회차 종료 기록을 보낼 수 없음 → frontend 몫.
- generator-frontend (COMPOUND 확인함): `bench/r3/web/bookmarklet.js`·`railway.html`·`railway-page.js`·`railway-import.js`(북마클릿 생성·설치·붙여넣기 → 같은 출처 `/api/results`), `measure-page.js`·`measure.html`(회차 종료 버튼), `measure.js`(클라이언트 스키마 basis), Node 테스트 `railway.test.mjs`·`session-end.test.mjs`(①~⑤, 변이 시험 포함). Node 76/76.
- 통합 확인(generator-frontend): 22/22 통과. 시스템 Chrome 390x844, 로컬 제품 앱(실제 Docling)에서 북마클릿 계측(first 9087.5 ms·next 365 ms, 결과 229자, 본문·파일명 0, 5173 밖 요청 0), 다른 출처 무동작, 붙여넣기 저장 기록 = `records_from_import`, 회차 종료 120건(ok 6·session_timeout 114, 중복 0). 첫 시도 시나리오 오류 2건(계획 3회가 너무 빨리 끝남, 상태 문구 단언 범위)은 시나리오를 고쳐 재실행. 스크립트는 scratchpad(영구 아님).
- 결정 초안 → DEC-370~375(확인 대기). DEC-372에 "①에서 다섯 시점이 5회 채워지면 ② 생략" → 기기 경로 회차가 12보다 줄 수 있음.
- 교훈 초안 2건(COMPOUND 후보): 판정 표 변경 전 기존 테스트 기본 환경 확인 / 순차 인계 때 담당 영역 기준선 테스트 먼저.
- 다음: 사용자 확인 뒤 `verify_only`(recheck 없음 = 작업 ID만 받는 최초 평가, DEC 기록 뒤 평가).

### T38 · 라운드 4 (DEC 기록 뒤 평가, verify_only, 작업 ID만) · workflow CONFLICT → 판정 PARTIAL (FAIL 0, 누적 FAIL 2, 2026-12-18 맥미니)

task-pipeline wf_297186cb-19e(사용자 지시 "돌리자"). 구현 2(갱신 절) 뒤 최초 평가, recheck 없음. 실행 전후 공용 기록 해시 동일. Railway 호출 0.

| 항목 | static | unit | e2e | 판정 |
|---|---|---|---|---|
| C1 측정 도구 | PASS | – | PASS | PASS — 허용 키 변경은 basis `bookmarklet`뿐, 측정 모드 nomodel 5회 30줄 전송 실패 0·거절 0, 회차 종료 기록 정상 |
| C2 미수행 표시(집계 몫) | PASS | – | PASS | PASS — 빈 원자료에서 미수행 15조합이 결정 ID와 함께 표시, 가짜 WSL2 원자료는 값 참고·판정 미수행 |
| C3·C4·C5 iPhone 실측 | – | – | NOT TESTED | NOT TESTED — PO 회차 실측 몫 |
| C6 집계 | – | PASS | PASS | PASS — 미수행·표본 부족(DEC-362)·`session_timeout` n 제외·비교 기준 열(DEC-367)·결정성. 웹앱 비교 기준 열은 M만 |
| C6a 기준선 동일성 | – | – | NOT TESTED | NOT TESTED — WSL2에서 Railway 실측 뒤 |
| C7 비용 준수 | NOT TESTED | – | NOT TESTED | NOT TESTED — 실측 전(장부 없음) |
| C8 기록 항목 | NOT TESTED | – | – | NOT TESTED — iPhone 원자료·sessions.md 없음, 도구 몫은 확인 |
| C9 범위·보호 | PASS | – | – | PASS — 제품 변경 0, baseline 16/16, 새 설치·엔드포인트·CORS 0, 운영 주소·비밀번호 0 |
| C10 회귀 | PASS | PASS | – | PASS — backend 89, vitest 299, bench pytest 142, Node 76, scripts 79, init_check FAIL 0 |
| C11 절차서 | PASS | – | – | PASS |
| C12 북마클릿 | NOT TESTED | PASS(자동 몫) | NOT TESTED | NOT TESTED — 자동 몫 ①~⑤는 세 역할 모두 근거 일치(외부 자원 0, 다른 출처 무동작, 스니펫과 같은 항목, 허용 키 밖 0, JS=Python=기대 파일). 남은 것은 iOS 동작 확인(PO) |
| G4 회차 종료 | – | PASS | (C1에 포함) | PASS |
| 의사결정 기록 | PASS | – | PASS | PASS — DEC-370~375 형식·목록·부록 B 일치 |

- CONFLICT 처리: C12에서 unit은 자동 몫만 판정(PASS)하고 iOS 확인을 별도 항목(NOT TESTED)으로 나눴고, static·e2e는 한 항목으로 NOT TESTED. 판정 범위 차이이고 근거는 서로 맞아 메인 세션이 C12 = NOT TESTED(자동 몫 PASS)로 확정. FAIL 0 → PARTIAL. 누적 FAIL 2 그대로.
- 지적(FAIL 아님): ① 붙여넣기 양식 rep 범위 1~1000 미기록(DEC-374 보완 권장) ② MEASURE §4 "약 68.7 MB/회"와 DEC-351 "약 105 MB/회" 불일치(라운드 3부터) ③ 북마클릿 주소 4,897자 → iOS 길이 제한은 C12에서 확인 ④ 집계 §8.2 "시간 누락" 칸이 원래 시간 없는 `transfer`·`session_timeout` 기록을 누락으로 셈(실측 뒤 C8 판정 때 주의) ⑤ 북마클릿은 본문 안 `next-segment` 버튼만 잡음(독 시트 `sheet-next-segment`로 열면 `next` 미기록) → MEASURE §2.3 R 순서에 "본문 안 다음 구간 버튼" 명시 권장 ⑥ 측정 모드 환경 ID 수동 선택은 UA와 안 맞아도 받음(기존 동작, 기록표 대조로 막음).
- 증거: `docs/evidence/T38/{static,unit,e2e}/` r4-*(맥미니, Git 제외).

### T38 · 미수행 수용 종결 · 전체: 자동 검증 PASS + 실측 미수행 (누적 FAIL 2, 2026-12-23) → `done`

새 평가 실행 없음(코드·도구 변경 0, 라운드 4 판정 유지). 사용자 결정(2026-12-23): 기기 내 변환을 보류하고(DEC-376) T38의 남은 실측을 "미수행"으로 받아들여 닫는다(DEC-379, HARNESS §2 미수행 수용).

| 항목 | 판정 | 근거 |
|---|---|---|
| C1·C2·C6·C9·C10·C11·G4·의사결정 기록 | PASS | 라운드 4 (2026-12-18 맥미니), 이후 변경 0 |
| C12 북마클릿 | 자동 몫 PASS · iOS 동작 확인 **미수행** | DEC-379 |
| C3 iPhone 실측·WebGPU | **미수행** | DEC-379 (PO 회차 실측 0회) |
| C4 지속 실행 | **미수행** | DEC-379 (WSL2 부분 값은 라운드 2·3 기록, DEC-365로 판정 제외) |
| C5 전송량 | 집계 몫 PASS · 실기기 전송량 **미수행** | 라운드 3, DEC-379 |
| C6a 기준선 동일성 | **미수행** | DEC-379 (Railway 실측 0) |
| C7 비용 준수 | **미수행** | 실제 Railway 호출 0, 장부 없음 |
| C8 기록 항목 | 도구 몫 PASS(라운드 3) · 실측 원자료 **미수행** | DEC-379 |
| Q-R3-G1-PERF-1 | **미수행** | DEC-379 |

- `done` 확인: ① 미해결 FAIL 0, 자동 판정 항목 PASS, 남은 항목은 모두 사용자가 명시 수용한 미수행(PASS 아님) ② 의사결정 기록: DEC-376~379 기록(목록·부록 B), 이번 작업의 확인 대기 DEC-333~347·351~358·360·361·370~375 유지 ③ 최초 평가(라운드 1)는 작업 ID만 받은 평가였음(wf_69ca342e-3de initial).
- 남는 위험(DEC-379 Impact): iPhone 기기 경로의 속도·메모리·배터리·발열·WebGPU 실행 여부, iPhone Safari Railway 대기 시간, Railway 출력과 로컬 기준선 동일성 미확인.
- 새 `확인 대기`: DEC-378(round-03 세부값 임시안).
- 후속: T39 이후 작업은 3차 나머지 범위 결정과 Planner 재정의 전에는 착수하지 않는다(DEC-376).

### T53 · 구현 1 → STOPPED_PLANNER (평가 전, 누적 FAIL 0, 2026-12-23 맥미니)

task-pipeline wf_a0bee917-ad0(사용자 실행 동의 2026-12-23). generator-backend·generator-frontend 병렬, 통합 단계 전에 멈춤. 평가 0회라 FAIL 수에 넣지 않는다. 실행 전후 공용 기록 해시 동일. Railway 호출 0, 새 패키지 0.

- **멈춘 이유(C7 로컬 사전 확인)**: 이 맥의 기본 실행(MPS)에서 (b)/(c) 1.90으로 DEC-378 배수 1.25를 넘었다. DEC-383에 따라 구현을 멈췄다. 각 3회 중앙값이고 측정 중 프런트 Generator가 함께 돌았다(부하 약 2).

| 환경 | (a) 준비 없음 | (b) 준비 뒤 첫 구간 | (c) 두 번째 문서 | (b)/(c) |
|---|---|---|---|---|
| 기본(MPS) | 3.873초 | 0.654초 | 0.344초 | 1.90 |
| CPU, 스레드 4(배포 이미지와 같은 설정, `Dockerfile` CPU 전용 torch·`OMP_NUM_THREADS=4`) | 3.853초 | 0.788초 | 0.678초 | 1.16 |

- 진단(제품 코드 밖, 새 프로세스 각 3회 중앙값, 두 번째 구간 대비): 합성 1쪽을 먼저 변환하면 MPS 2.12 → 1.30, CPU 1.16 → 1.09.
- **backend**: `app/warmup.py` 신규, `main.py`·`docling_adapter.py` 수정. pytest `not real` 88 통과·1 실패(`test_q_fr003_2_static_scope_and_routes`의 경로 목록에 `/api/warmup` 두 줄 없음, 재개 때 수정), `real` 10 통과, `init_check` FAIL 0. 미작성: `test_warmup.py`, `t53_wake_measure.py`, `test_deployed_warmup.py`. 미실행: `init_check --parser`.
- **frontend**: `useWarmup.ts`·`client.ts`·`types.ts`·`AppShell.tsx`, `e2e/test_t53_warmup.py`(10개, 수집만). Vitest 322 통과, build 성공. 실서버 e2e와 기존 e2e 회귀는 통합 단계 전이라 미실행.
- DEC 초안 12건 → DEC-392~403(확인 대기). 증거 `docs/evidence/T53/generator-backend/`(Git 제외).
- 수치는 Generator 측정값이다. 메인 세션은 원자료 JSON과 보고가 같은지만 대조했고, 독립 평가는 아직 없다.

### T53 · Planner 갱신 뒤 재개 → STOPPED_DEC (평가 전, 누적 FAIL 0, 2026-12-23 맥미니)

task-pipeline wf_9e237b5a-55a(사용자 재개 동의 2026-12-23, DEC-404). generator-backend·generator-frontend → 통합 확인 generator-frontend. backend가 `dec_drafts` 4건을 내 평가 전에 `STOPPED_DEC`(DEC-359). 평가 0회라 FAIL 수 변화 없음. 실행 전후 공용 기록 해시 동일. Railway 호출 0, 새 패키지 0. 아래는 모두 Generator 자기 확인이다.

- **backend**: `test_warmup.py` 21개(M 20·real 1), `test_documents.py` 경로 두 줄, `e2e_deployed/t53_wake_measure.py`·`test_deployed_warmup.py`. 제품 코드(`backend/app`)는 구현 1 그대로. pytest `not real` 109 통과, `real` 11 통과, 수집 99 → 120(사라진 테스트 0), `init_check --parser` FAIL 0. 일부러 깨 본 9가지 가운데 처음 놓친 2가지는 테스트를 강화해 모두 잡힘.
- **통합(frontend)**: 코드 변경 0. Vitest 322 통과, build 성공, `test_t53_warmup` 10 통과(R 3·M 7), C9 회귀 e2e 다섯 파일 80 통과, 전체 e2e(저장소 복제본) 326 통과. 재시도 간격 1.0·2.0·4.0·8.0·16.0초, 화면 복귀·연결 회복·문서 열기의 추가 준비 호출 0. 화면 숨김은 이벤트로 재현했고 실기기 복귀는 미수행.
- **C8 도구 로컬 시험**: 비율 1.156(2회 중앙값, CPU·스레드 4). C8 증거가 아니다.
- **C8 위험**: 서버가 깨는 중 앱 주소 자체가 502를 주면 앱이 뜨기 전이라 가릴 수 없다. 도구는 이를 보인 오류로 세므로(DEC-407) K43이 미충족이 될 수 있다.
- 남은 것: C7(evaluator-e2e 단독), 최초 평가, C8 Railway 실측.
- 회귀 e2e를 원본 저장소에서 돌려 맥미니의 `docs/evidence/T17`(1개)·`T25`(1개)·`T26`(2개와 `shots` 17개)이 새 실행 결과로 덮였다(Git 제외, 이전 내용 복구 불가). 각 작업의 판정 기록은 이 문서에 그대로 있다.
- DEC 초안 4건 → DEC-405~408(확인 대기). 증거 `docs/evidence/T53/`(Git 제외).

### T53 · 라운드 1 (DEC 기록 뒤 평가, verify_only, 작업 ID만) · 전체: PARTIAL (FAIL 0, 누적 FAIL 0, 2026-12-23 맥미니)

task-pipeline wf_d2607b5f-511, 대상 HEAD 37ff9a6. static·unit·e2e 병렬 뒤 C7만 e2e 단독 재호출. 공용 기록 69개 해시 전후 동일, 작업 트리 변경 0. Railway 호출 0. 증거: `docs/evidence/T53/<static|unit|e2e>/`(맥미니, Git 제외).

| 조건 | 종류 | 판정 | R/M | 근거 |
|---|---|---|---|---|
| C1 | Unit | PASS | R | 새 프로세스 + 실제 Docling: POST 1.9ms에 `warming` → `ready` 3,337ms, builds 1, `warm_start`·`warm_ready` 각 1, 문서 폴더·`open`·`parse` 0 |
| C2 | Unit·E2E | PASS | R | 쿠키 없음·가짜 쿠키 401, 그때 준비 0·기록 파일 없음. 비밀번호 서버에서 로그인 전 호출 0, 로그인 직후 1 |
| C3 | Unit | PASS | R·M | 준비 직후 사본 3개 구간 요청과 POST 5개 동시: 모두 200, 정답표 39/39, 생성 1, 문서별 `parse` 1 |
| C4 | Unit·E2E | PASS | M(주입) | 첫 초기화에만 예외 주입: `failed`, 화면 오류 0, 이어서 고른 파일은 실제 Docling으로 완료 |
| C5 | E2E | PASS | R | 앱 열기 POST 1, 문서 요청 0. 복귀·연결 회복·목록 재열기의 추가 POST 0, 오프라인 0. 화면 복귀는 이벤트로 재현(실기기 미수행) |
| C6 | Unit·E2E | PASS | M(주입) | 502·503·504·연결 거부에서 1·2·4·8·16초 재시도, 오류 표시 0 |
| C7 | E2E 단독 | PASS | R | CPU·스레드 4, 각 3회 중앙값 (a) 3.875 · (b) 0.789 · (c) 0.680초, b/c 1.1616 ≤ 1.25. 참고 MPS 1.861(판정에 안 씀, DEC-404) |
| C8 | E2E | NOT TESTED | R | PR 미리보기 생성 전. `Q-R3-WARM-2`도 같음 |
| C9 | S·U·E | PASS | R | pytest `not real` 109·`real` 11, Vitest 322, build 0, `init_check --parser` FAIL 0(37/37·3/3), t53 e2e 10, 회귀 e2e 80. 단언 약화·skip 0 |
| C10 | Static | PASS | R | 변경 파일이 담당 표 안, 보호 해시 16개 불변, 새 패키지·외부 LLM 0, 서버 기록 허용 밖 키 0 |
| C11 | Static | PASS | R | DEC-383~408 형식·Status·목록·부록 B 일치, 미기록 결정 찾지 못함 |

- 연결 ID: Q-R3-WARM-1 PASS(R, 실패·일시 오류 부분은 M만), 회귀 Q-FR001-1·3, Q-FR003-2, Q-R2-AUTH-1, Q-NF-SEC-1 PASS. Q-R3-WARM-2 NOT TESTED.
- 메인 세션 확인: C7 원자료 JSON의 중앙값·비율, pytest·e2e·Vitest·init_check 출력 끝줄이 보고와 일치. 첫 평가는 작업 ID만 받았다(`rounds` kind `verify_only`, recheck 없음).
- 평가자 지적: 구현 기록에 "COMPOUND 확인함"이 없다 → Generator 응답 원문 5건(구현 1의 2건, 재개의 3건)에는 모두 있었고 메인 세션이 옮겨 적지 않은 것이다.
- 부작용: 회귀 e2e가 Git 제외 증거 `docs/evidence/T17`·`T25`·`T26`을 다시 썼다(테스트가 정한 위치). 재개 때 이미 새로 써진 파일이라 추가로 잃은 원본은 없다.
- 의사결정 기록 점검: PASS. 새 DEC 없음. 확인 대기 DEC-392~403·405~408.
- 다음: 사용자 지시(2026-12-23 "평가 끝나면 PR 열고 C8 실측 진행하자")로 PR을 열고 미리보기에서 C8을 잰다(DEC-390·391).

### T53 · 라운드 2 (C8 Railway 실측) · 전체: FAIL (누적 FAIL 1, 2026-12-25 맥미니)

PR #47 미리보기(배포 eb9e60e, 제품 코드는 라운드 1 대상 6fe60b3과 같음)에서 메인 세션이 `e2e_deployed/t53_wake_measure.py`를 2026-12-24 22:38 ~ 12-25 04:38 KST에 한 회씩 이어서 돌렸다. 맥미니 Chrome 159, Wi-Fi. 회차 10회를 모두 쓰고 골라내지 않았다. 증거: `docs/evidence/T53/deployed/`(`c8-ledger.jsonl`, `c8-report.json`, `c8_loop.log`, 맥미니, Git 제외).

| 조건 | 판정 | R/M | 근거 |
|---|---|---|---|
| C8 보인 오류 (K43) | PASS | R | 잠든 서버 앱 열기 10회(모두 새 프로세스), 앱 주소 200, 보인 오류 0 |
| C8 깨운 직후 대기 (K44) | **FAIL** | R | 첫 문단 중앙값 잠든 13.088초(7.724·12.726·13.088·13.646·41.256) ÷ 준비된 5.566초(4.551·5.524·5.566·5.722·6.092) = **2.351** > 1.25 |
| C8 호출 상한 | PASS | R | 깨우기 10·업로드 10·변환 10 (각 12 이하), 실패 회차 0 |

- 따로 기록한 시간: 서버 깨우기 중앙값 4.95초, 변환기 준비 중앙값 26.3초(19.1~37.4초). C7의 맥미니 준비 시간은 3초대였다.
- 메인 세션 계산(기기·서버 시계 차이는 보정하지 않음): 앱을 연 뒤 준비 완료까지 중앙값 31.7초(24.0~43.1초), 30초 안에 끝난 것은 10회 중 3회다. 파일을 고른 뒤 준비를 기다린 시간은 0·0.9·4.5·7.0·13.1초이고, 이를 빼도 첫 문단 중앙값은 8.6초(1.55배)다. 즉 ① 준비가 30초 안에 끝나지 않고 ② 준비가 끝난 뒤의 첫 변환도 느리다. ②의 원인(모델 파일을 처음 읽는 시간, 첫 추론 비용, CPU 배정)은 확인하지 않았다.
- 합성 쪽 변환(DEC-383 (b))만으로는 부족할 것으로 계산된다: 준비 완료가 지금보다 늦어지는데, 준비를 기다리는 시간의 중앙값(4.5초)이 이미 허용 여유(5.566 × 1.25 − 5.566 = 1.4초)를 넘는다.
- 참고: 준비 기능이 없던 T28의 깨운 직후 첫 문단은 27.89초였다(1회, WSL2 Chrome, 측정 방법이 달라 직접 비교 근거는 아님).
- 연결 ID: Q-R3-WARM-2 FAIL(오류 0은 충족, 대기 배수 초과).
- 사용량: 측정 전 $0.16(2026-12-24 22:37). 측정 후 값은 사용자 확인 대기.
- 다음: DEC-404에 따라 사용자에게 올렸고, 사용자가 2026-12-25 "원인을 찾아 준비 시간을 줄이기"를 골랐다(K44 기준 유지, Planner 호출). 원인이 확정되지 않아 COMPOUND 항목은 대응이 정해진 뒤 쓴다. 다시 재서 고르지 않는다.

### T53 · A단계 구현 (2026-12-25 맥미니, wf_6c0e11e8-39e) → STOPPED_DEC (평가 전, FAIL 수에 넣지 않음)

- 변경(generator-backend, 6개 파일): `Dockerfile`, `backend/app/warmup.py`, `backend/app/parser/docling_adapter.py`, `backend/tests/test_warmup.py`(21 → 55개, 기존 단언 삭제·변경 0), `e2e_deployed/t53_wake_measure.py`, `e2e_deployed/test_deployed_warmup.py`. B단계 코드 0, 새 패키지 0, Railway 호출 0. 전후 공용 기록 해시 동일, 라운드 2 장부 불변.
- Generator 확인(평가 아님): 백엔드 빠른 142 통과, real 12 통과, `init_check --parser` FAIL 0, `e2e/test_t53_warmup.py` 10 통과, 측정 도구를 로컬 서버로 시험(35분 대기와 장부 집계는 가짜 시계 M).
- 미실행: 실제 이미지 빌드(Docker 없음), 리눅스의 `readBytes`·`throttledMs` 실제 값, C14 측정, C7(B단계 뒤).
- 중간 실패 1건: 변환 호출을 보조 함수로 옮겨 정적 검사(`.convert(str(seg_pdf))`)가 깨졌고, 테스트는 두고 구현을 고쳤다.
- DEC 초안 5건 → DEC-425~429(확인 대기). 다음: `verify_only`로 최초 방식(작업 ID만) 평가.
- COMPOUND 확인함(Generator 응답 원문): C-01, C-02, C-05, C-06, C-08, C-13, C-18, C-20.

### T53 · 라운드 3 (A단계 DEC 기록 뒤 평가, verify_only, 작업 ID만, wf_70c09456-c9c) · 전체: FAIL (누적 FAIL 2, 2026-12-25 맥미니) → STOPPED_APPROVAL

대상: 커밋 0308112 + 미커밋 A단계 변경 6개 파일. 증거: `docs/evidence/T53/static/a-*`, `unit/a-*`·`indep_*.py`, `e2e/a-stage/`(라운드 1 e2e 증거는 `e2e/round1/`에 사본). Railway 호출 0.

| 조건 | 역할 | 판정 | R/M | 근거 |
|---|---|---|---|---|
| C1 | Unit | PASS | R·M | 준비 뒤 `ready`, 변환기 생성 1회, 재POST 뒤에도 1회, `convert` 0 |
| C2 | Unit·E2E | PASS | R | 쿠키 없음·가짜 쿠키의 POST·GET 401(`?timings=1` 포함), 서버 기록 0 |
| C3 | Unit | PASS | R·M | 준비 중 문서 3개 동시 요청 모두 200, 정답표 39/39, 변환기 생성 1 |
| C4 | Unit·E2E | PASS | M(주입) | 준비 실패 뒤에도 구간 변환 성공, 화면 오류 0, 예외 문자열 기록 0 |
| C5 | E2E | PASS | R | 앱 열기 POST 1, 문서 요청 0, 복귀·오프라인·로그인 전 추가 0. 실기기 복귀는 미수행 |
| C6 | E2E | PASS | M(주입) | 502 1~4회, 5회 모두 실패, 503·504·끊김 혼합에서 보인 오류 0 |
| C7 | E2E | NOT TESTED | R | 지시서대로 B단계 뒤에 잰다 |
| C8 | 메인 | NOT TESTED | R | `c8-2` 재측정 전. 라운드 2 FAIL(2.351배)은 그대로다. Q-R3-WARM-2도 같음 |
| C9 | S·U·E | PASS | R | build 0, `init_check --parser` FAIL 0(37/37·3/3), pytest `not real` 142·`real` 12, Vitest 322, t53 e2e 10. 나머지 e2e는 지시서대로 B단계에서 |
| C10 | Static | PASS | R | 변경 6개가 담당 표 안, 보호 해시 16/16, 새 패키지·외부 LLM 0 |
| C11 | Static | **FAIL** | R | DEC-425~429를 `승인`으로 적었으나 근거로 든 사용자 말은 진행 지시뿐(HARNESS §10). DEC 내용과 구현은 일치 |
| C12 | Unit | PASS | R·M | 준비 4행 합 3559 대 `elapsedMs` 3560, `converts` 최대 2행, 기본 응답 키 그대로, 노출 0. 리눅스 카운터 계산은 M만 |
| C13 | Static | NOT TESTED | R | 파일 내용은 기준에 맞음. 확인 코드를 앱 사본으로 시험(컴파일 전 종료 1, 뒤 0). 실제 이미지 빌드는 미리보기에서 |
| C14 | 메인 | NOT TESTED | R | `diag-a` 측정 전. 판별 계산은 Unit이 따로 구현해 무작위 2만 건 대조, 불일치 0 |
| C15 | S·U·E | NOT TESTED | – | B단계 미착수 |

- C11 원인: 메인 세션이 DEC 승인과 평가 재개를 한 질문으로 묶어 물었고, "끝나면 원인 분석하고 해결 방법 정리해줘"라는 답을 승인으로 적었다.
- 같은 실행의 재작업 2(generator-backend): 고칠 파일이 모두 공용 기록이라 변경 0, `needs_approval`로 멈춤(COMPOUND 확인함: C-06, C-16).
- 조치(메인 세션): DEC-425~429를 `확인 대기`로 되돌림(본문·목록·부록 B·변경 로그·현재 작업·HANDOFF). C11 재평가는 아직이다.
- 메인 세션 확인: 전후 공용 기록 해시와 코드 diff 동일, 라운드 2 장부 불변, 포트 8000·5173·8011~8018 비어 있음.
- 원인 분석에 참고할 값(원인 확정 근거 아님): 맥에서 첫 변환 681ms·major fault 290, 둘째 387ms·0(쪽 범위가 다르고 다른 평가와 동시에 잼).
- 다음: 사용자에게 DEC-425~429 승인과 C11 재평가 동의를 따로 묻는다 → 2026-12-25 "1. 승인한다. / 2. 다시 진행해". C11 재평가 뒤 FAIL이 없으면 푸시한다.

### T53 · 라운드 4 (C11 재평가, verify_only + recheck, wf_54dae8b2-ef9) · 전체: PARTIAL (FAIL 0, 누적 FAIL 2, 2026-12-25 맥미니)

workflow 반환은 `PASS`지만 재평가 범위의 판정이다. 작업 전체로는 NOT TESTED가 남아 PARTIAL로 확정한다. 대상: afe2184 + 미커밋 문서 3개, 코드는 라운드 3 대상을 커밋한 d93870c와 diff 0. 증거: `docs/evidence/T53/static/round4/`, `unit/r4-*`, `e2e/round4/`. Railway 호출 0.

| 조건 | 역할 | 판정 | R/M | 근거 |
|---|---|---|---|---|
| C11 | Static | PASS | R | DEC-425~429 본문·목록·부록 B가 `승인 (사용자, 2026-12-25)`, 변경 로그의 인용이 사용자 답 원문("1. 승인한다. / 2. 다시 진행해")과 같음. DEC-419·420·424~429와 구현 대조에서 불일치·미기록 결정 없음 |
| C9 | S·U·E | PASS | R | build 0, `init_check --parser` FAIL 0(37/37·3/3), pytest `not real` 142·`real` 12, Vitest 322, t53 e2e 10. 다른 e2e는 B단계 평가에서 |
| C10 | Static | PASS | R | 보호 해시 16/16, 코드 변경 6개가 담당 표 안 |
| C1~C6·C12 | U·E | PASS | R·M | 세 역할이 다시 실행해 라운드 3과 같은 판정(C4·C6은 주입 M, 리눅스 카운터 계산은 M만) |
| C7·C8·C13·C14·C15 | – | NOT TESTED | – | 라운드 3과 같은 이유. C8의 라운드 2 FAIL은 재측정 전까지 유효 |

- 의사결정 기록 점검: PASS. 새 DEC 없음. 첫 A단계 평가(라운드 3)는 작업 ID만 받은 평가였다.
- 메인 세션 확인: 전후 공용 기록·라운드 2 장부 해시 동일, 남은 서버 없음.

### T53 · 배포본 원인 측정 `diag-a` (C13·C14, 메인 세션, 2026-12-25 맥미니) → B단계 중단 조건

평가 라운드가 아니라 메인 세션 담당 조건의 측정이다(FAIL 수에 넣지 않음). 배포 커밋 89de485, PR #47 미리보기. 원자료 `docs/evidence/T53/deployed/diag-a-*`(장부 닫음), 로컬 비교 `docs/evidence/T53/diag/table-model/`.

- **C13 충족**: GitHub 배포 상태 success(19:30, 배포 ID 8841567281). "소스에서 컴파일 0" 확인은 실패하면 빌드가 실패하는 명령이라 성공으로 판단했다. 빌드 로그 문구는 직접 보지 못함(railway CLI 없음).
- **C14 충족**: 온전한 3회, 실패·안 잠든 회차·보인 오류 0. 호출 깨우기 3/4·업로드 6/8·변환 6/8. 기준은 측정 전에 정한 DEC-418·429 그대로다.

| 회차(시작 KST) | W 걸린 시간 | C 계산 | D 기다림 | T 배정 제한 | 준비 `elapsedMs` | 앱 연 뒤 준비 완료 | 잠든/준비된 첫 문단 |
|---|---|---|---|---|---|---|---|
| 1 (20:05) | 34.9 | 20.5 | 14.5 | 0 | 30.8 | 35.5 | 14.8 / 5.6 |
| 2 (20:42) | 58.1 | 45.2 | 12.9 | 0 | 47.2 | 53.2 | 39.0 / 5.6 |
| 3 (21:18) | 50.6 | 33.2 | 17.4 | 0 | 46.5 | 51.3 | 31.5 / 6.3 |
| 중앙값 | 50.6 | 33.2 | 14.5 | 0 | 46.5 | 51.3 | 31.5 / 5.6 |

(단위 초. 앱 연 뒤 준비 완료는 기기·서버 시계 차이 미보정)

| 단계 | 걸린 시간 3회 | CPU 시간 3회 | 읽은 양 |
|---|---|---|---|
| import torch | 9.7 · 16.7 · 17.9 | 5.0 · 9.5 · 11.2 | 약 255MB |
| import transformers | 3.1 · 4.5 · 4.8 | 1.1 · 2.0 · 2.1 | 55MB |
| import docling | 7.5 · 8.1 · 10.1 | 3.7 · 4.9 · 4.7 | 177MB |
| 변환기 초기화(모델) | 10.4 · 17.9 · 13.7 | 6.6 · 21.7 · 11.1 | 456MB |
| 첫 변환 | 9.3 · 16.0 · 9.9 | 26.3 · 40.8 · 28.4 | 약 81MB |
| 둘째 변환 | 5.2 · 5.1 · 5.8 | 16.4 · 16.6 · 18.2 | 0~5MB |

- **판별**: D/W 28.6%(중앙값끼리)로 "섞임"(30% 기준 바로 아래), T 0이라 CPU 배정 제한 아님. max(C, D) 중앙값 **33.2초 > 26.2초** → **B단계를 시작하지 않고 보고**. 3회 중 2회가 한도를 넘었다.
- 관찰: 읽기를 모두 겹쳐도 계산만 33.2초다. 모델 초기화를 0으로 봐도 W는 24.5·40.2·36.9초다. 같은 import의 CPU 시간이 회차에 따라 2배 넘게 달랐고, 둘째 변환의 CPU 시간 차이는 약 1.1배였다. 깨운 직후에만 계산이 늘어나는 까닭은 확인하지 못했다(파일을 메모리에 올리는 커널 시간 또는 다른 서비스와의 CPU 경합으로 추정, `cpuMs`가 둘을 나누지 않음).
- `.pyc` 효과는 이 측정에서 보이지 않았다. 준비 시간이 라운드 2(19.1~37.4초)보다 길었는데 날짜·시간대·코드가 함께 달라 이유를 가릴 수 없다.
- 표 모델 끄기(맥 CPU·스레드 4, 각 3회, 진단용): 초기화 0.73 → 0.58초, import 1.6~1.7초와 변환은 그대로. 샘플 1~5쪽의 항목 39개 출력 동일. 준비의 6~7%라 이것만으로는 부족하다. 검증된 파서 설정이라 바꾸지 않았다.
- 한계: 3회, 하루 저녁, 기기 한 대. C8의 라운드 2 FAIL(2.351배)은 그대로 유효하다. 이 측정의 첫 문단 비율은 판별용이며 C8 판정에 쓰지 않는다.

### T53 · 라운드 5 (C7·C9 로컬 e2e, evaluator-e2e 단독 재검증) · 전체: PARTIAL (FAIL 0, 누적 FAIL 2, 2026-12-26 맥미니)

사용자가 방향 1(미달 기록 뒤 진행)을 골라 B단계로 미뤄 둔 두 항목을 지금 코드(HEAD 77081c4, 제품·테스트 코드는 d93870c와 diff 0)로 판정했다. task-pipeline이 아니라 `evaluator-e2e` 하나를 직접 불렀다. 증거: `docs/evidence/T53/e2e/round5/`(맥미니, Git 제외). Railway 호출 0.

| 조건 | 판정 | R/M | 근거 |
|---|---|---|---|
| C9 로컬 e2e 회귀 | PASS | R(주입 테스트는 M) | 6개 파일 90 통과(t53 10·open_read 9·t17 23·t25 28·t26 11·t11a 9), 실패·skip 0. C9의 나머지는 라운드 4 PASS 유지(코드 변경 0) |
| C7 로컬 사전 확인 | PASS | R | CPU·스레드 4 각 3회 중앙값 0.797초 ÷ 0.681초 = **1.170** ≤ 1.25. 참고값 MPS 1.847(판정에 쓰지 않음) |
| C1~C6·C10~C12 | PASS 유지 | R·M | 라운드 4, 그 뒤 제품 코드 변경 0 |
| C13·C14 | 충족 | R | 메인 세션 확인(2026-12-25) |
| C8 대기(K44) | 미달 2.351배 | R | 라운드 2 그대로. "미달(사용자 수용)"은 DEC-430 승인 뒤 적용 |
| C15 | 판정 안 함 | – | B단계 없음. "해당 없음"은 DEC-430 승인 뒤 적용 |

- C7 측정 중 macOS Spotlight가 약 1코어를 썼다. 회별 편차가 3% 안쪽이라 유효로 보았다. 맥의 결과이며 Railway에서도 맞는다는 뜻은 아니다.
- 의사결정 기록 점검: DEC-430 승인 뒤 확인한다. 메인 세션 확인: 전후 공용 기록 해시 동일, 원자료의 비율·통과 수가 보고와 같음, 남은 서버 없음.

### T53 · 마감 판정 (메인 세션, 2026-12-26) → `done` (예외: DEC-430)

사용자가 DEC-430을 승인해(2026-12-26) 남은 두 항목을 정했다. **전체 PASS가 아니다.** C8 대기는 미달로 남고, 이 항목에만 "모든 완료 조건 PASS" 규칙의 예외를 적용했다.

| 조건 | 최종 |
|---|---|
| C1~C6·C9~C12 | PASS (라운드 4, C9 로컬 e2e는 라운드 5) |
| C7 | PASS 1.170배 (라운드 5) |
| C8 보인 오류(K43)·호출 상한 | PASS (라운드 2) |
| C8 대기(K44) | **미달 2.351배 > 1.25 (사용자 수용)** |
| C13·C14 | 충족 (메인 세션) |
| C15 | 해당 없음 (B단계 하지 않음) |

- 연결 ID: Q-R3-WARM-1 PASS(실패·일시 오류 부분은 M만), Q-R3-WARM-2 미달(사용자 수용). 준비 상태의 글자 표시(K43 끝 문장)는 T44에서 판정한다.
- 의사결정 기록 점검: DEC-383·384·390·391·404·418~430 승인, DEC-392~403·405~408 확인 대기. 첫 평가(라운드 1)는 작업 ID만 받았다.
- 테스트를 다시 돌리지 않았다(HARNESS §2). 측정 후 Railway 사용량은 받지 못했다.

### T54 · 구현 1 → STOPPED_DEC (평가 전, 누적 FAIL 0, 2026-12-28 WSL2)

task-pipeline wf_54866621-695(사용자 실행 동의 2026-12-28). generator-backend·generator-frontend 병렬 → 통합 확인 generator-frontend. 두 역할이 `dec_drafts` 10건을 내 평가 전에 멈췄다(DEC-359). 평가 0회라 FAIL 수 변화 없음. 실행 전후 공용 기록 15개 해시 동일. Railway 호출 0, 새 패키지 0. 아래는 모두 Generator 자기 확인이다(메인 세션은 전체 e2e 출력의 결과 줄만 대조).

- **backend**: `segments.py`(`purpose`, 서버 제한, 락을 기다리지 않는 미리 준비), `convert_log.py`(`source`, `prefetch_skipped`), `test_prefetch.py`(mock 40·real 1), `test_segments.py`, `scripts/prefetch_stats.py`(+테스트 9), `e2e_deployed/t54_collect_log.py`. pytest `not real` 192 통과, `real` 13 통과, `init_check`(파서 재현 없이) FAIL 0. 일부러 깨 본 6가지 가운데 처음 놓친 1가지는 테스트를 더해 모두 잡힘.
- **frontend**: `client.ts`·`types.ts`, `progress.ts`·`usePrefetch.ts`·`useKeepAwake.ts`, `AppShell.tsx`, `e2e/test_t54_prefetch.py`(25개), `prefetch_rules.py`, C6 도구 `t54_wait_sim.py`, 기존 e2e 19개·`e2e_deployed` 4개 파일의 단언. Vitest 358 통과(기준선 322), build 성공.
- **통합 확인**: 제품 코드 변경 0. 새 e2e는 세 번째 실행에서 25 통과(앞 두 번의 실패는 테스트 쪽 오류). 전체 e2e **349 통과·2 실패·error 1**(1,699초, CUDA).
  - `test_t16_selection_bookmark` 1건: 요청 수집기가 미리 준비 요청을 빼지 않은 테스트 누락. 고친 뒤 T16·T54 파일 45 통과. **고친 뒤 전체 e2e는 다시 돌리지 않았다.**
  - `test_t25_auth_retention` retention_1 1건(+teardown error): 기준선과 같은 테스트·같은 증상(8012 서버 첫 변환이 240초 안에 안 끝남). 전체 실행 2번 모두 실패, 파일 단독 실행 2번 모두 28 통과. 그 시간에 메모리 7,745MB 중 7,461MB와 스왑 2,048MB를 다 썼다. 메모리 부족이 유력하나 미확정.
- **C4 (c) 추가 대기**(미리 준비 중 다른 창 요청, 3회): CUDA 178·185·176ms, CPU·스레드 4 2,803·3,153·3,069ms. 배포본은 더 길 수 있다.
- **C6 도구 시험**(CPU·스레드 4, 1회씩, 판정 `INCOMPLETE`, 인수 증거 아님): 60초 읽기는 준비됨·표시 대기 12.3ms, 5초 읽기는 준비 안 됨·1,360ms.
- 실행 안 함: C6 본 측정, C7, `init_check --parser`, 배포본 테스트.
- 세 Generator 응답 모두 "COMPOUND 확인함" 줄 있음.
- DEC 초안 10건 → DEC-433~442(확인 대기). 증거 `docs/evidence/T54/`(`e2e/integration-*.txt`, `assertion-map.md`, WSL2, Git 제외).

### T54 · 라운드 1 (DEC 기록 뒤 평가, verify_only, 작업 ID만, wf_ba22c5eb-b09) · 전체: FAIL (누적 FAIL 1, 2026-12-28 WSL2, 세션 종료로 중단)

사용자가 세션을 끝내기로 해 메인 세션이 workflow를 멈췄다. evaluator-static·unit은 보고를 마쳤고 evaluator-e2e는 전체 e2e 실행까지만 하고 보고 전에 멈췄다(단독 단계 미실행). workflow 판정은 없고, 두 역할이 FAIL을 냈으므로 메인 세션이 엄격하게 FAIL 라운드로 센다. 실행 전후 공용 기록·코드 해시 동일, 남은 서버 0, Railway 호출 0. 원문 `docs/evidence/T54/round1-reports.md`(WSL2, Git 제외).

| 조건 | 판정 | 근거 |
|---|---|---|
| C12 | **FAIL** (static) | `QUALITY.md` Q-R2-SEG-1 "스크롤로 요청 0", `SPEC.md` "자동 선처리 시점은 미정"이 구현과 어긋남. 지시서 갱신 목록에 없던 문장. 메인 세션 몫 |
| C14 | **FAIL** (unit, M) | 깨워 두기 조회가 응답 전일 때 원본 보기를 왕복하면 조회가 왕복마다 1회씩 더 나감(4회 왕복에 5회, 기대 1회). `useKeepAwake.ts`의 `sending`이 effect 지역 변수. 변환·업로드는 늘지 않음. 나머지 C14 조건 통과 |
| C13, 의사결정 기록 | PASS (static, R) | 보호 해시 16/16, CSS·i18n·파서·패키지 변경 0, DEC-433~442 필드 완비 |
| C10 | PASS (unit, M) | 가짜 시계, 1,801초 뒤 삭제 |
| C2·C3·C4·C5·C9 | 일부 PASS | static·unit 몫만(C2~C4 M, C5 M, C9 static·unit). e2e 몫과 C5 실제 파서 로그는 NOT TESTED |
| C1·C6·C8·C11 | NOT TESTED | e2e 보고 없음, `real`·`--parser` 보류. 빠른 회귀는 pytest 192·Vitest 358 통과, build 성공, `init_check` FAIL 0 |
| C7 | NOT TESTED | PO 확인·배포 승인 필요 |

- 전체 e2e 원자료(evaluator-e2e 실행, 역할 판정 없음): **350 통과·1 실패·error 1**(1,722초). 실패는 T25 retention_1 하나로 기준선과 같은 테스트·증상이다(전체 실행 3번 모두 실패, 단독 2번 통과). T16과 T54 새 테스트는 통과. `docs/evidence/T54/e2e/round1/full-e2e.txt`
- 구현을 일부러 바꾼 24가지 가운데 23가지를 기존 테스트가 잡음(unit). 놓친 1가지("이 페이지에서 요청이 성공한 문서만")의 테스트 추가는 C14 재작업에 포함.
- C12 처리: 메인 세션이 Q-R2-SEG-1, SPEC의 세 문장(134·145·261행), DEC-441(`types.ts`)을 고침. **재검증 전이라 FAIL 유지.**
- 지적(판정 제외): `ReaderView.tsx` 22행 주석이 화면 표시 요청에만 맞는 말이 됨.
- COMPOUND: C-20 보충(C12). C14 교훈(요청 상태의 수명을 화면 표시 조건에 묶음)은 재작업의 해결·규칙과 함께 기록한다.

### T54 · 재작업 1 → 라운드 2 (재검증, wf_18037321-78f) · 전체: FAIL (누적 FAIL 2, 2026-12-29 WSL2) → STOPPED_APPROVAL

사용자 동의 "응, T54 재작업 1 지금 실행하자"(2026-12-29). 실행 전후 공용 기록 15개 해시 동일, 남은 서버 0, Railway 호출 0. 원문 `docs/evidence/T54/round2-reports.md`(WSL2, Git 제외).

- **재작업 1(generator-frontend, C14)**: 진행 중 표시를 페이지 수명의 `ServerContact.pinging`으로 옮김(`useKeepAwake.ts`), 테스트 3건 추가. Vitest 361 통과, build 성공. 통합 확인에서 관련 e2e 97 통과. 새 결정 없음. "COMPOUND 확인함" 있음.

| 조건 | 판정 | 근거 |
|---|---|---|
| C12 | **FAIL** (static) | 라운드 1 지적분은 고쳐짐. `SPEC.md` 33행 "10쪽에서 멈추면 11쪽 변환 0회", `README.md` 90행 "11쪽은 직접 요청할 때만", `DEMO.md` 28·32행 로그 수가 구현과 어긋남. 라운드 1 평가도 놓친 문장 |
| C14 | PASS (unit·e2e, M) | 응답 전 원본 보기 왕복 4회에 조회 1회(수정 전 5회). 독립 테스트 14/14, 브라우저 22/22, 구현 변형 11/11 검출 |
| C1·C2·C3·C4·C5·C9 | PASS | e2e 독립 스크립트 52/52(R), C2 숨김·C3·C4 일부는 M. static·unit 몫은 라운드 1 PASS 유지(그 뒤 변경은 `useKeepAwake`뿐, C2 unit은 재실행) |
| C10 | PASS (라운드 1 유지, M) | 백엔드 변경 0, pytest `not real` 192 통과 |
| C13, 의사결정 기록 | PASS (static, R) | 재실행. 보호 해시 16/16, `init_check` FAIL 0 |
| C8 | e2e 몫 PASS(R) | 76블록·그림–캡션 3쌍 일치. unit `real` 몫은 NOT TESTED |
| C11 | e2e 몫 PASS(R) | **전체 e2e 351 통과·실패 0**(1,574.80초), Vitest 361, build. pytest `real`·`init_check --parser`는 NOT TESTED |
| C6·C7 | NOT TESTED | C6 본 측정 미실행, C7은 PO·배포 승인 필요 |

- C4 (c) 추가 대기(CPU·스레드 4, 3회): 3,892·3,098·2,837ms.
- T25 보관 만료 테스트는 이전 전체 실행 3번에서 모두 실패했으나 이번에는 통과했다. WSL을 새로 시작해 스왑이 빈 상태였다. 메모리 부족 추정과 맞지만 확정은 아니다.
- **재작업 2 → STOPPED_APPROVAL**: workflow가 C12를 generator-frontend에 넘겼고, Generator는 메인 세션 담당 문서라 고치지 않고 멈췄다(변경 0). 승인할 비용·설치는 없다.
- C12 처리: 메인 세션이 추적 중인 `.md`를 두 가지 검색식으로 대조해 `SPEC.md` 5곳(33행 2곳·120·152·210행), `QUALITY.md` 2곳(11·36행), `README.md` 5곳(그중 1곳은 "3차는 구현 전"), `DEMO.md` 안내 1곳을 고쳤다. **재검증 전이라 FAIL 유지.** 고치지 않은 것: PRD·PRD-R2·PRD3 재조정 전 문장(요구사항 정본, PRD3 §11.3이 변경을 명시), PLAN 350·351행(352행에 예외), 과거 측정·라운드 기록.
- 이번에 C6·`real`·`--parser`가 빠진 이유: 메인 세션이 재개 인자의 `fail_items`에 C12·C14만 넣었고, 자식에게는 `fail_items`가 재검증 범위로 보인다. 다음 인자에는 남은 항목을 `fail_items`에도 넣는다(C-15).
- 지적(판정 제외): 깨워 두기 조회에 시간 제한이 없어 응답이 끝내 오지 않으면 그 페이지에서는 멈춘다. `ReaderView.tsx` 22행 주석은 화면 표시 요청에만 맞는 말이다.

### T54 · 라운드 3 (재검증, wf_0b1d9b36-ff9) · 전체: FAIL (누적 FAIL 3, 2026-12-29 WSL2) → STOPPED_FAIL_LIMIT

사용자 동의 "실행하자. 노트북은 계속 써야돼"(2026-12-29). `verify_only`, 코드 변경 없음(커밋 ee9f797). 실행 전후 공용 기록 17개 해시 동일, 남은 서버 0, Railway 호출 0. 원문 `docs/evidence/T54/round3-reports.md`(WSL2, Git 제외).

| 조건 | 판정 | 근거 |
|---|---|---|
| C12 | **FAIL** (static) | 라운드 2 지적분은 고쳐짐. `QUALITY.md` 46행 Q-FR004-3 "새로고침 후 4쪽 북마크 선택 → `parse`는 `[1–5]` 하나만, 6–10·11쪽 0"이 남음. 실제 빌드 화면과 가짜 API(M)로 재현: 북마크 이동 직후 읽은 비율 85.8%(18px·1.6)·78.9%(24px·2.0)로 70%를 넘어 6–10쪽 미리 준비 요청 1회 |
| C6 | **PASS** (e2e 단독, R) | CPU·스레드 4, 조건별 10회, 유효 30/30. 60초: 준비 10/10, 표시 대기 중앙값 13.4ms. 120초: 10/10, 18.0ms. 30초(값만 기록): 10/10, 17.25ms. 독립 재계산 일치 |
| C8 | PASS (unit `real` 몫, R) | 76블록·그림–캡션 3쌍 일치, 되읽기 `parse` 증가 0. e2e 몫은 라운드 2 PASS 유지 |
| C11 | PASS | pytest `real` 13(R), `not real` 192·Vitest 361(M), `init_check --parser` FAIL 0(R), build 성공. 전체 e2e 351 통과는 라운드 2(그 뒤 제품 코드 변경 0) |
| C5·C13, 의사결정 기록 | PASS (재실행) | 실제 변환 로그의 `source`·키, 보호 해시 16/16 |
| C1~C4·C9·C10·C14 | PASS 유지 | 라운드 1·2 판정. 그 뒤 제품 코드 변경 0 |
| C7 | NOT TESTED | PO·배포 승인 필요 |

- C6는 사용자가 노트북을 쓰는 상태에서 쟀다(WSL 1분 부하 최대 1.59, Windows 쪽 부하는 재지 않음). 측정 방법 DEC-442는 `확인 대기`다.
- **세 번 모두 C12가 FAIL인 까닭**: 메인 세션이 낱말 검색으로 고쳤고, 의미를 바꾼 테스트의 검증 ID와 QUALITY 문장을 하나씩 대조하지 않았다. 라운드 1·2의 static 평가도 46행을 놓쳤다. 해당 e2e 단언은 이미 새 규칙에 맞다.
- 함께 고치길 권한 문장(판정 제외): `QUALITY.md` Q-R2-LIB-3·Q-R2-SEARCH-2, `SPEC.md` 34·39·64·71행의 "그 구간만"은 사용자 요청 기준임을 밝힐 것. `docs/product/README.md` 13행 "구현·인수 전"은 낡음. `docs/DEPLOY.md`에 `FLOWREADER_PREFETCH` 설명 없음.

### T54 · 라운드 4 (static 단독 재검증) · 전체: FAIL (누적 FAIL 4, 2026-12-29 WSL2)

라운드 3에서 3회로 중단한 뒤 사용자가 "제안대로 하자"(2026-12-29)로 문서 수정과 static 단독 재평가를 승인했다. 대상 7529b4f(문서만 변경, 제품 코드 변경 0). 평가 전후 문서 해시 동일.

| 조건 | 판정 | 근거 |
|---|---|---|
| C12 | **FAIL** | 구현과 어긋나는 문장 **0건**, 라운드 3 지적분과 권고 문장은 해소. 그러나 고친 문장 2건이 원래 기준을 근거 DEC 없이 약하게 만듦(아래 F1·F2) |
| C13 | PASS | 보호 해시 16/16, `init_check` FAIL 0, 작업 지도 일치, DEC 형식 통과 |
| 그 밖의 조건 | PASS 유지 / C7 NOT TESTED | 라운드 1~3 판정. 그 뒤 제품 코드 변경 0 |

- **F1** `QUALITY.md` 106행 Q-R2-LIB-1: "서버 요청·`parse` 0"을 "사용자 구간 요청·`parse` 0"으로 바꿔(7529b4f) 재업로드·그림 요청 0이 기준에서 빠졌다. 수정 요구: 업로드·구간·그림을 포함한 서버 요청 0을 되살리고 미리 준비 요청만 예외로 둔다.
- **F2** `QUALITY.md` 109행 Q-R2-SEG-1: "요청한 창만 `parse`"를 "요청한 창만 화면에 표시"로 바꿔(9617465, 라운드 1 수정) 칩 요청 때 그 창만 변환한다는 기준이 빠졌다. 라운드 2·3 평가도 놓쳤다. 수정 요구: 사용자 요청의 `parse` 또는 `cache_hit`는 요청한 그 창뿐이라는 뜻을 되살린다.
- 제품 동작과 테스트 단언은 두 기준을 그대로 지킨다(코드 문제 아님).
- 판정 근거에 대한 참고: 평가자는 지시서 C12 문구만 보면 충족하지만, 메인 세션이 평가 요청에 넣은 "기준을 약하게 만들었는지" 점검에 따라 엄격하게 판정했다.
- 권고(판정 제외): `DEMO.md` 30행 말할 요점, `DEPLOY.md` 58행 깨워 두기 조건에 "아직 열지 않은 구간이 있을 때만" 누락, `SPEC.md` 3·228행·§13.7 제목과 `ARCHITECTURE.md` 4행의 낡은 상태 표기, `.claude/agents/evaluator-*.md`의 "추가 변환 0회" 정의가 DEC-440과 다르게 읽힐 수 있음.
- 증거 `docs/evidence/T54/static/round4/`(WSL2, Git 제외). 약속한 대로 더 고치지 않고 Planner를 부른다.

### T54 · C12 문장 정리 → 라운드 5 (static 단독 재검증) · 전체: FAIL (누적 FAIL 5, 2026-12-29 WSL2)

사용자 동의 "응, 진행하고 커밋 푸시까지 해줘"(2026-12-29). 판정 방법은 DEC-443(승인), 대상 979d5b4(문서만 변경). 평가 전후 문서 해시 동일. 메인 세션이 F1~F5와 같은 성격의 문장을 원래 기준으로 되돌리고 예외만 덧붙인 뒤 평가했다.

| 조건 | 판정 | 근거 |
|---|---|---|
| C12 | **FAIL** | 108단위(목록 A 60, 바뀌지 않은 목록 B 48, 누락 0) 중 "아니오" 3건. 목록 밖 발견 0 |
| C13 | PASS | 보호 해시 16/16, `init_check` FAIL 0, 작업 지도 일치, DEC-443 형식·승인 확인 |
| 그 밖의 조건 | PASS 유지 / C7 NOT TESTED | 라운드 1~3 판정. 그 뒤 제품 코드 변경 0 |

- 라운드 4의 F1·F2는 **해소**. F3~F5도 "예".
- **G1** `SPEC.md` 63행(Q1): 구간을 요청하는 조작에 "원본 이동"이 있으나 실제로는 요청하지 않는다. T27(1a50bf6)부터 있던 오류이고 T54가 같은 단위를 고쳐 목록 A에 들었다. 수정 요구: 구간을 요청하는 조작만 남긴다.
- **G2** `ARCHITECTURE.md` 38행(Q1): 북마크 이동이 "캐시에 없을 때만" 요청한다고 적혔으나 코드는 화면에 준비됐는지로 정한다. 미리 준비된 창은 서버 캐시에 있어도 요청이 생긴다. 수정 요구: 화면 기준으로 적고 서버 캐시에 있으면 재사용한다고 적는다.
- **G3** `README.md` 125행(Q1, Q2 ④ → Q3): 미리 준비 예외에 "1–5쪽을 70% 읽었을 때" 조건이 없다(979d5b4에서 생김). 수정 요구: 같은 문단에 조건을 적는다.
- 경계("예"로 판정, 함께 고치길 권함): `SPEC.md` 27·210행은 예외에 70%를 직접 쓰지 않고 참조만 함. 62행 캐시 적중 기록은 서버가 문서를 잊은 뒤에는 맞지 않음. 152행에 브라우저 저장이 빠짐.
- 증거: `docs/evidence/T54/static/round5/c12-table.md`(WSL2, Git 제외). 메인 세션은 약속한 대로 더 고치지 않았다.

### T54 · C12 문장 7개 수정 → 라운드 6 (static 단독 재검증) · 전체: FAIL (누적 FAIL 6, 2026-12-29 WSL2)

사용자 동의 "제안대로 하자"(2026-12-29). 대상 2e6e034(문서만 변경). 평가 전후 문서 해시 동일. 바뀐 7단위를 다시 판정하고, 나머지 101단위는 글과 제품 코드가 979d5b4 뒤 바뀌지 않아 라운드 5 판정을 유지했다.

| 조건 | 판정 | 근거 |
|---|---|---|
| C12 | **FAIL** | 108단위 = 예 101 · 아니오 2 · 해당 없음 5, 누락 0 |
| C13 | PASS | 보호 해시 16/16, `init_check` FAIL 0, 작업 지도 일치, 문서만 변경 |
| 그 밖의 조건 | PASS 유지 / C7 NOT TESTED | 라운드 1~3 판정. 그 뒤 제품 코드 변경 0 |

- G1·G3 **해소**. G2는 코드와 맞게 됐으나 아래 H2가 남았다.
- **H1** `SPEC.md` 62행(Q1): "서버가 문서를 잊었으면 재업로드·재변환 없이 화면에 있던 결과를 쓴다"가 한 경우에 틀리다. 서버가 문서를 잊은 뒤 새 구간을 요청해 PDF가 다시 올라가고, 저장 목록에서 같은 문서를 다시 연 다음 `준비 완료` 칩을 누르면 그 구간이 다시 변환된다(`parse`, `source=user`). 원인은 `openSaved`가 `memoryOnly` 표시를 비우는 것이다(T26, 12ca3b5부터 있던 동작, T54와 무관). 재현은 가짜 API·가짜 파서(M)이고 실제 Docling·브라우저로는 확인하지 않았다.
- **H2** `ARCHITECTURE.md` 38행(Q1 예, Q2 ② → Q3 아니오): 옛 문장은 서버 캐시에 있으면 요청하지 않는다고 적었으나 코드는 화면에 없으면 요청한다(추가 변환 0). 새 문장은 코드와 맞지만, 이 요청을 허용하는 DEC-074가 `확인 대기`라 승인된 근거가 없다.
- 판정 제외 지적: H1의 경우를 넓게 보면 `QUALITY.md` Q-R2-RETENTION-1("화면의 준비 구간은 재변환 0")과도 부딪칠 수 있다. T40의 다시 열기 완료 조건(C8)에는 구간 칩 되읽기가 적혀 있지 않다.
- 증거: `docs/evidence/T54/static/round6/`(`c12-table.md`, `probe.log`, `probe_backend.log`, WSL2, Git 제외).

### T54 · DEC-444 문장 8개 추가 → 라운드 7 (static 단독 재검증) · 전체: FAIL (누적 FAIL 7, 2026-12-29 WSL2)

사용자 동의 "제안대로 하자"와 DEC-444 승인(2026-12-29). 대상 f5c5e0e(문서만 변경). 평가 전후 문서 해시 동일.

| 조건 | 판정 | 근거 |
|---|---|---|
| C12 | **FAIL** | 108단위 = 예 95 · 아니오 8 · 해당 없음 5, 누락 0. 원인 2가지(I1·I2) |
| C13 | PASS | 문서 10개만 변경, 보호 해시 16/16, `init_check` FAIL 0, DEC-074·444 형식·승인 일치, T40 C1~C12 불변 |
| 그 밖의 조건 | PASS 유지 / C7 NOT TESTED | 라운드 1~3 판정. 그 뒤 제품 코드 변경 0 |

- **H2 해소**(`ARCHITECTURE.md` 38행 "예", 근거 DEC-074). **H1의 누락 지적도 해소**.
- **I1**(Q1, `SPEC.md` 34·62·152·219, `QUALITY.md` 11·105, `README.md` 125, `DEMO.md` 5): 화면이 이미 404를 받아 서버가 문서를 잊은 것을 아는 구간(`memoryOnly`)은 조건이 모두 맞아도 요청 0·재변환 0인데, 새 문장은 무조건 다시 변환한다고 적었다. 결함을 실제보다 넓게 적은 것이다.
- **I2**(Q1·Q3, `SPEC.md` 219): "서버에 문서는 있고"가 빠져 X4 범위를 넘는다.
- 원인: 초안(T54.md E1~E8)이 같은 절의 "공통 조건"과 "생기지 않는 경우"를 문장에 옮기지 않았고, 메인 세션도 적용 전에 대조하지 않았다.
- 수정 요구: 8단위와 T54.md X4·E1~E8, DEC-444 (2)에 I1 조건을 넣고 219행에 I2 조건을 넣는다. 예외를 좁히는 방향이다. 권고: README의 "1–5쪽 결과만 없으면"을 "1–5쪽 결과가 없으면"으로.
- 증거: `docs/evidence/T54/static/round7/`(`c12-table.md`, `probe.log`는 가짜 API라 M, WSL2, Git 제외).

### T54 · 알려진 결함 조건 보완 → 라운드 8 (static 단독 재검증) · 전체: PARTIAL (누적 FAIL 7 유지, 2026-12-29 WSL2)

사용자 동의 "제안대로 하자"(2026-12-29). 대상 c50f14b(문서만 변경). 평가 전후 문서 해시 동일.

| 조건 | 판정 | 근거 |
|---|---|---|
| C12 | **PASS** | 108단위 = 예 103 · 아니오 0 · 해당 없음 5, 누락 0. 바뀐 8단위와 영향 단위 3개 재판정, 97단위는 글·제품 코드가 바뀌지 않아 유지 |
| C13 | PASS | 문서 9개만 변경, 보호 해시 16/16, `init_check` FAIL 0, DEC-444 본문·X4·초안·실제 문장 일치 |
| C1~C6·C8~C11·C14 | PASS 유지 | 라운드 1~3 판정. 그 뒤 제품 코드 변경 0 |
| C7 | NOT TESTED | 배포 환경 10분 읽기. 배포·Railway 호출 승인과 PO 확인 필요 |

- I1·I2 **해소**. 메인 세션은 평가 전에 가짜 API로 6경우(변환이 생기는 3, 생기지 않는 3)를 확인했다(M, `docs/evidence/T54/main-precheck/`). 미리 준비 요청이 404를 받는 경우는 코드로만 확인했다.
- 해석이 갈릴 수 있는 점(평가자 지적, FAIL 아님): `SPEC.md` 34·219행과 `README.md` 125행의 "되읽으면 `cache_hit`"은 서버에 결과가 있을 때의 말로 읽었다(근거 DEC-156 (3)).
- 증거: `docs/evidence/T54/static/round8/`(`c12-table.md`, `unchanged-basis.txt`, `probe.log`, WSL2, Git 제외).

### T54 · 배포 환경 읽기 → 라운드 9 (e2e 단독, C7) · 전체: PASS (누적 FAIL 7 유지, 2026-12-31 WSL2) → `done`

PR #50 미리보기 환경(커밋 e92db0a, 제품 코드는 라운드 2~8에서 평가한 3116496과 git 해시 동일). PO가 iPhone Safari로 읽었다.

| 읽기 | 결과 |
|---|---|
| 읽기 0 (제외) | 홈 화면 앱으로 읽음. 미리보기 서버에 기록 없음(404). 운영 주소로 추정하나 미확인. PO 체감 "평균 5초 정도" |
| 읽기 1 (사본 1) | 열기 → 마지막 이벤트 519초, 1–5쪽에 351초. 8분·10분 기준에는 못 미쳐 준비율·연 비율·서버 시간에만 씀. 준비 2/2, 연 구간 2/2, 서버 시간 26·17ms. PO "기다림 없이 바로 됐다" |
| 읽기 2 (사본 2) | **774초(12분 54초)**, 1–5쪽에 **711.7초(11분 52초)** 머문 뒤 6–10쪽 열기. 문서 이벤트 626.9초 공백 뒤 미리 준비 성공, 재업로드 0(`open` 1건), 서버 시간 22ms. PO "1초가 채 안 걸렸어" |

| 조건 | 판정 | 근거 |
|---|---|---|
| C7 | **PASS** | 준비율 3/3, 미리 준비한 구간 중 연 비율 3/4(75%, 안 연 11쪽은 메인 세션 안내), 표시 대기는 서버 시간 17~26ms(화면은 계측값이 아니라 PO 관찰), Railway $0.22 → $0.24(알림 $5·한도 $10 미도달), 호출은 읽기 0까지 넣어 업로드 3/3 · 변환 최대 9/30 · 깨우기 2/3 |
| C1~C6·C8~C14 | PASS 유지 | 라운드 1~3·8 판정. 그 뒤 제품 코드 변경 0 |

- 평가는 두 번에 나눠 했다. 첫 판정은 NOT TESTED(읽기 0의 호출 수가 증거에 없음)였고, PO 답변("1번", 새로고침 "없어")을 받은 뒤 PASS가 됐다.
- **남는 불확실성**: 읽기 0의 호출 수는 로그가 아니라 PO 답변이다. 자동 재업로드(DEC-156)가 있었다면 업로드가 4로 초과지만, 체감 대기 5초가 재업로드 뒤 첫 변환 시간(T28 K5: 18~28초)과 맞지 않아 없었다고 추론했다. 깨워 두기 조회는 이 로그에 남지 않아 서버가 깨어 있던 결과만 확인했다. 실제 스크롤 간격은 듣지 못했다. 구간 4개뿐이라 연 비율은 평소 사용의 대표값이 아니다.
- 의사결정 기록 점검: 라운드 8 C13 PASS, 그 뒤 새 결정 0. `확인 대기` DEC-433~442를 사용자에게 알림.
- 받은 값: T53 측정 후이자 C7 시작 전 Railway 사용량 $0.22(T53 측정 전 $0.16).
- 증거: `docs/evidence/T54/deployed/`(로그 2건, `po-observation.md`), `docs/evidence/T54/e2e/round9/`(WSL2, Git 제외).

### T40 · 구현 1 → STOPPED_DEC (평가 전, 누적 FAIL 0, 2026-12-31 WSL2)

task-pipeline wf_b1ad8596-210(사용자 실행 동의 2026-12-31). generator-frontend 하나가 구현과 통합 확인을 했고 `dec_drafts` 3건을 내 평가 전에 멈췄다(DEC-359). 평가 0회라 FAIL 수 변화 없음. 실행 전후 공용 기록 70개 해시 동일. Railway 호출 0, 새 패키지 0. 아래는 Generator 자기 확인이다(메인 세션은 제품 코드 diff와 실행 출력의 결과 줄만 대조).

- **제품 코드 3개 파일**: `library/store.ts`(구간 값의 `schemaVersion`, 다른 번호는 미사용), `reader/useOpenDocument.ts`(저장 구간이 하나라도 있으면 요청 없이 열기, 불러온 구간의 칩은 서버에 묻지 않음), `reader/session.ts`(주석). `AppShell.tsx`는 바꿀 필요 없음. `backend/`·CSS·마크업·i18n·패키지 변경 0.
- **테스트**: 신규 `library/store.t40.test.ts`·`app/Reopen.test.tsx`(M), `e2e/test_t40_reuse.py` 8건(R 7, 실패 주입 M 1). 바꾼 기존 단언 0건.
- **C13 수정 전 재현**: 수정 전 코드(383a55d)에서 (a)·(b) 모두 실패. 6–10쪽 칩에서 구간 요청 1건과 `parse`(`source=user`) 1건. DEC-444의 결함이 실제 Docling·Chrome에서 처음 재현됐다. 수정 뒤 요청 0·로그 증가 0.
- **실행**: T40 e2e 8 통과(107초), Vitest 381 통과, 전체 e2e **359 통과**·실패 0·skip 0(1,551초), build 성공, `init_check` FAIL 0. T40 e2e의 C6은 첫 실행에서 실패했고 원인은 테스트가 지난 목록을 읽은 것이라 테스트만 고쳤다.
- 실행 안 함: 백엔드 pytest, `init_check --parser`, `e2e_deployed`.
- **P5(다시 열지 않은 화면)는 남음**(코드 확인, 재현 안 함). C14 전에 사용자에게 묻는다.
- 고치지 않고 알린 것(T40 전부터 있던 동작, 코드로만 판단): ① 저장된 그림을 읽지 못하면 본문은 저장본으로 열리지만 그림은 서버 주소로 요청 ② 구간 요청 중 다른 문서를 눌렀는데 그 기록을 읽지 못하면 원래 문서에 "준비 중"이 남을 수 있음 ③ 삭제 중 구간 저장이 겹치면 목록에 없는 구간이 남을 수 있음.
- 교훈 초안(평가 뒤 COMPOUND 반영 여부 판단): 요청 0을 단언하는 도우미가 시작할 때 수집기를 비우면 앞 단계의 요청이 사라진다. 비우기 전에 0인지 먼저 단언한다.
- "COMPOUND 확인함" 있음. DEC 초안 3건 → DEC-446~448(확인 대기). 보류 C14. 증거 `docs/evidence/T40/generator/`(WSL2, Git 제외).

### T40 · 라운드 1 (DEC 기록 뒤 평가, verify_only, 작업 ID만, wf_35cfb21f-ff8) · 전체: FAIL (누적 FAIL 1, 2026-12-31 WSL2) → STOPPED_APPROVAL

대상 커밋 47b02ee. 세 역할 모두 작업 ID만 받은 최초 평가다. workflow는 사용자 결정이 필요해 `STOPPED_APPROVAL`(FAIL 라운드 0)로 멈췄지만, C6에 FAIL 판정이 있으므로 HARNESS §5대로 전체 FAIL 1회로 센다. 실행 전후 공용 기록 70개 해시 동일, 작업 트리 깨끗함. Railway 호출 0.

| ID | 판정 | R/M | 역할 | 근거 |
|---|---|---|---|---|
| C1 | PASS | R·M | U·E | 섞임 0, 키의 파서 버전과 `schemaVersion` 1 확인, 번호 2인 구간은 미사용·미삭제 |
| C2 | PASS | R | E | 383a55d 빌드로 저장한 데이터를 새 빌드에서 요청 0으로 다시 엶, 건수 같음, DB 버전 1 |
| C3 | PASS | R·M | U·E | 끊김·401·500에서 삭제 0, 버전 변경 확인 때 구간·그림만 삭제 |
| C4 | PASS | R·M | E·U | 같은 문단 복귀(첫 구간 없는 문서 포함), 쪽 열기 폴백 |
| C5 | PASS | R | E | 삭제 뒤 세 저장소 0 |
| **C6** | **FAIL** | M | U | 저장소 원자성과 목록 표시는 맞음(E 몫 PASS). 저장 실패·커밋 전에도 읽기 화면은 "1–10쪽 준비 완료", 저장소에는 1–5쪽만 있음(`unit/eval_c6_display.json`) |
| C7 | PASS | R·M | E·U | 두 탭 동시 요청 `parse` 1, 늦은 응답 3경우 섞임 0 |
| C8 | PASS | R | E | 문서 API 요청 0, 로그 증가 0 |
| C9 | PASS | R | E | 6–10·11쪽만으로 열기 요청 0, 선택 때 그 구간만 |
| C10 | PASS | R | U·E | 전체 e2e 359 통과·실패 0·skip 0(26분 02초), Vitest 381, pytest `not real` 192 |
| C11 | PASS | R | S | 제품 코드 3개 파일, 보호 대상 16개 해시 일치, 빌드 성공 |
| C12 | PASS | – | S | DEC-388·445와 일치, DEC-446~448 있음 |
| C13 | PASS | R·M | E·U | (a)·(b) 요청 0·로그 증가 0, 수정 전 코드에서는 실패함을 평가자도 확인. (c) `cache_hit` +1, (d) 요청 0 |
| C14 | NOT TESTED | – | S | C13 PASS 뒤 문서 변경과 P5 결정이 먼저 |

- **C6 원인(Evaluator)**: `requestMore`·`open`이 저장을 기다리지 않고 화면을 준비 완료로 바꾼다. T40 전부터 있던 동작이고 승인된 DEC-158 (7), 기존 `Library.test.tsx` 단언과 같다. T40 G2·C6 문장과 부딪치며 어느 쪽인지 정한 DEC가 없었다 → DEC-449(확인 대기). 메인 세션이 착수 때 이 충돌을 찾지 못했다.
- **P5 실측(e2e)**: 파일로 연 화면을 둔 채 서버가 문서를 잊고 다른 곳에서 같은 파일이 올라온 뒤 6–10쪽 칩을 누르면 `parse` 1건(`e2e/probe-p5.json`). T40 FAIL은 아니지만 C14 전에 사용자 결정이 필요하다.
- **테스트 빈틈(unit 지적, FAIL 아님)**: 구현을 하나씩 되돌린 10가지 중 3가지를 관련 테스트가 잡지 못했다 — ① `putSegment` 실패 때 `tx.abort()` 제거 ② `requestMore`의 늦은 응답 버림 제거(다른 문서도 요청 중인 경우) ③ 불러온 구간의 그림만 쓰는 필터 제거. 지금 동작은 평가자의 별도 확인에서 맞았다. 보강할지는 미정.
- static 지적: DEC-223에 대체 표시 없음 → 표시함. `SPEC.md` 62행의 알려진 결함 문장은 C14에서 정리.
- 생략: `init_check --parser`, 백엔드 `real`(백엔드 변경 0). 증거 `docs/evidence/T40/{static,unit,e2e}/`(WSL2, Git 제외).

### T40 · 라운드 2 (unit 단독 재검증, C6) · 전체: PARTIAL (C14만 NOT TESTED, 누적 FAIL 1 유지, 2026-12-31 WSL2)

DEC-449 (나) 승인(사용자) 뒤 메인 세션이 T40 G2·C6, QUALITY Q-R3-STORE-1, ARCHITECTURE §4.1 문장을 고치고 evaluator-unit에 C6만 다시 맡겼다. 47b02ee 뒤 제품 코드·테스트 변경 0. 실행 전후 공용 기록 70개 해시 동일. 첫 호출은 기록 스크립트가 중간에 멈춰 지시서가 고쳐지기 전에 시작됐으므로, 결과가 나오기 전에 중단하고 문서를 맞춘 뒤 새로 호출했다(중단된 호출은 라운드로 세지 않음).

- **C6 (U 몫) PASS (M)**: 앱 빌드 + Chrome IndexedDB + 가짜 서버 응답 9경우. 그림 받기 500, 그림 쓰기 QuotaExceeded, 비동기 쓰기 실패, 트랜잭션 중단, Chrome 자체의 저장 한도 초과에서 저장 키 불변, 목록 "준비: 1–5쪽", 다시 열기는 1–5쪽만·문서 API 요청 0, 저장 실패 글자 표시. 커밋 전에는 목록에 1–10쪽이 나오지 않음. 하니스는 두 번 고친 뒤(칩 상태 이름, 한도를 거는 시점, 대기 시간) 최종본을 2회 실행. C6의 R 몫(E)은 라운드 1 PASS 유지(코드 변경 0).
- **회귀**: Vitest 381 통과. pytest·전체 e2e는 코드 변경 0이라 다시 돌리지 않음.
- **문장 점검(unit)**: 고친 네 곳은 DEC-449·158 (7)과 맞고 더 약하지 않음. DEC-449 한정이 없던 옛 표현 네 곳(T40.md 목표·G5, PLAN T40 요약, SPEC §13 R3-003)은 메인 세션이 이번에 맞춤(이 네 곳은 재검증 전, C14의 static 때 함께 확인).
- **지적**: ① 저장 실패 글자는 읽기 화면 맨 위에 고정돼 있어 6–10쪽에서는 화면 밖이고 2.4초 토스트만 보인다(DEC-224 현행, T44에서 볼 항목) ② 라운드 1의 테스트 빈틈 3건은 그대로.
- C1~C5·C7~C13은 라운드 1 PASS 유지. C14 NOT TESTED(P5 결정 대기). 증거 `docs/evidence/T40/unit/round2/`.

### T40 · 구현 2 → STOPPED_DEC (갱신 2 범위, 평가 전, 누적 FAIL 1 유지, 2026-12-31 WSL2)

task-pipeline wf_55336a15-090(사용자 실행 동의 2026-12-31). generator-backend·generator-frontend가 구현을 마쳤고 통합 확인 중에 노트북 메모리가 모자라(쓸 수 있는 메모리 최저 217MB) 사용자가 일을 할 수 없었다. 메인 세션이 workflow를 멈췄고, 멈추지 말고 가볍게 돌리라는 사용자 말에 따라 남은 통합 확인을 메인 세션이 직접 실행했다(코드 수정 0). `dec_drafts` 1건이 있어 평가 전에 멈춘 것으로 적는다(DEC-359). 평가 0회. 실행 전후 공용 기록 70개 해시 동일. 새 패키지·Railway 호출 0. 아래는 Generator와 메인 세션의 확인이며 평가가 아니다.

- **서버**(H3): `segments.py`(`cachedOnly` 검증과 전용 처리, 변환을 기다리지 않음), `convert_log.py`(선택 `code`), `scripts/prefetch_stats.py`(`not_cached` 제외). 테스트 24개 추가. `not real` 303 통과, `real` 14 통과, `init_check --parser` FAIL 0, 사본에서 망가뜨린 12건을 모두 잡음.
- **화면**(H4): `client.ts`·`types.ts`·`useKeepAwake.ts`·`useOpenDocument.ts`. 화면에 있는 구간의 되읽기만 `cachedOnly`로 보내고 결과가 없으면 화면의 결과를 쓴다. `store.ts`·`openSaved`·`saveSegment` 변경 0. Vitest 390 통과, build 성공, 되돌린 시험 8건(C19 ①②③ 포함)을 모두 잡음.
- **C15**: 수정 전 610d60d에서 (a)·(b) 모두 실패(6–10쪽 `parse` 1건, `source=user`), 수정 뒤 모두 통과(`parse` 증가 0).
- **전체 e2e**: 한 번에 돌린 1회차는 361건 중 360 통과·1 실패(1,856초). 실패는 T25 보관 만료 테스트이고 그 파일만 돌리면 28건 통과. 2회차도 같은 테스트가 실패했고 T26부터는 중단으로 못 돌았다. 그 뒤 T25·T26·T27·T32·T40·T53·T54를 파일별로 나눠 메모리 상한 3GB에서 돌려 모두 통과(28·11·18·17·10·10·25건). 전체가 한 번의 실행에서 모두 통과한 기록은 없다. 실패 원인은 메모리 부족으로 의심하며 확정하지 않았다.
- 상한 3GB에서 T25·T53 파일을 통째로 돌리면 서버 두 개가 겹쳐 강제 종료된다(rc 143, 판정 아님). `-k`로 나누면 통과한다.
- 고치지 않고 알린 것(전부터 있던 동작, 코드로만 판단): ① 저장에 실패했던 구간을 되읽어 결과 없음이나 404를 받으면 저장을 다시 시도하며 그림을 요청한다 ② 되읽기의 404가 문서를 바꾼 뒤 늦게 오면 새 문서의 같은 구간이 되읽기 요청을 보내지 않게 된다(재변환 없음).
- 교훈 초안(평가 뒤 COMPOUND 반영 여부 판단): 되돌린 구현을 사본에서 시험할 때는 되돌리지 않은 사본이 먼저 모두 통과하는지 확인한다.
- "COMPOUND 확인함" 둘 다 있음. DEC 초안 1건 → DEC-454(확인 대기). 증거 `docs/evidence/T40/generator/`의 `backend-*.txt`, `update2/`(`integration`·`light`·`light2`)(WSL2, Git 제외).

### T40 · 라운드 3 (DEC 기록 뒤 평가, 작업 ID와 실행 제약만) · 전체: PARTIAL (C14만 NOT TESTED, 누적 FAIL 1 유지, 2026-12-31 WSL2)

대상 커밋 d7829f2(사용자 동의 "T40 독립 평가 시작하자"). 메모리를 아끼려고 task-pipeline 대신 메인 세션이 세 평가자를 한 명씩 차례로 불렀다(HARNESS §4의 동시 시작과 다름, 사용자 요청). 구현 보고는 넘기지 않았다. 무거운 실행은 상한 3GB. 실행 전후 공용 기록 70개 해시 동일, 작업 트리 깨끗함, Railway 호출 0.

| ID | 판정 | R/M | 역할 | 근거 |
|---|---|---|---|---|
| C7 | PASS | R·M | U·E | 동시 요청 `parse` 1회, 늦은 응답 섞임 0 |
| C8·C9 | PASS | R | E | 다시 연 뒤 조작과 칩에서 요청 0·로그 증가 0. 미준비 결과를 고를 때만 그 구간 요청 |
| C10 | PASS | R·M | U·E·S | `not real` 214, `real` 14(셋으로 나눔, 한 번에는 상한에 걸려 137), Vitest 390, 관련 e2e 모두 통과 |
| C11·C12·C20 | PASS | R·– | S | 변경 16개 모두 H5 표 안, 보호 대상 16개 해시 OK, DEC-388·450~453과 코드 일치 |
| C13 | PASS | R·M | U·E | (a)(b) 요청 0·로그 증가 0, (c) `cache_hit` +1·`parse` 0, (d) M |
| C15 | PASS | R | E | (a)·(b) 추가 `parse`·업로드·그림 요청 0, 정답표 일치. 610d60d에서는 두 건 모두 `parse (6,10,user)` 1건 증가로 실패 |
| C16 | PASS | R·M | U | 독립 테스트 6건, 계약 위반 8가지를 커밋된 테스트가 모두 잡음 |
| C17 | PASS | M | U | 실제 요청 경로를 거친 독립 테스트 6건, 위반 5가지를 모두 잡음 |
| C18 | PASS | R·M | U·E·S | `cachedOnly` 없는 요청의 응답·로그가 610d60d와 같음. `init_check --parser`·build·Vitest PASS. 전체 e2e 361건 중 360 통과, 1 실패(아래, 새 FAIL 아님) |
| C19 | PASS | M | U | ①②③을 하나씩 되돌리면 각각 1건 실패, 되돌리지 않으면 390 통과 |
| C1~C6 | PASS 유지 | R·M | U·E | `store.ts`·`openSaved`·`saveSegment` 변경 0, 관련 테스트 재통과 |
| C14 | NOT TESTED | – | S | 보류(문서 변경 뒤 따로 판정) |

- **e2e 실패 1건**: `test_t17_upload_notice.py`의 `..._limit_plus_1_rejected_in_browser_without_request[ko]`. 이 파일만 돌리면 수정 전 610d60d에서도 같은 이유로 실패하고, `test_smoke.py` 뒤에 돌리면 24건 통과한다. 테스트 순서 의존(첫 테스트가 폴더 목록을 적은 뒤 서버 준비 로그 파일이 생김, 원인은 코드를 읽은 추정)이라 T40의 새 FAIL로 세지 않는다. 테스트는 고치지 않았고 HARNESS §8에 실행 방법을 적었다. 전체 e2e는 파일별로 나눠 돌렸고 누락·중복·건너뜀 0.
- 앞서 의심한 T25 보관 만료 실패는 나눠 돌린 이번 평가에서 나지 않았다.
- **지적(FAIL 아님)**: ① DEC-450 본문의 옛 문장("승인되지 않았다")에 보충 표시함 ② 저장에 실패했던 구간의 되읽기가 저장을 다시 시도하며 그림을 요청 ③ 되읽기의 404가 문서를 바꾼 뒤 늦게 오면 새 문서의 같은 구간이 확인 요청을 보내지 않을 수 있음(추정, 전부터 있던 순서, 재변환 없음).
- e2e 평가자의 확인 스크립트 1건은 첫 실행에서 실패했다(미리 준비 요청을 함께 셈). 단언을 고쳐 그 시험만 다시 돌려 통과했다.
- 이어서 메인 세션이 C14 문서(H7 E1~E8, 동작 문장 초안, T54.md 종료 표시)를 고쳤다. 증거 `docs/evidence/T40/{static,unit,e2e}/round3/`(WSL2, Git 제외).

### T40 · 라운드 4 (static 단독, C14) · 전체: FAIL (누적 FAIL 2, 2026-12-31 WSL2)

대상 커밋 132fe7a. d7829f2 뒤 제품·테스트 코드 변경 0. 실행 전후 공용 기록 70개 해시 동일. `init_check` FAIL 0.

- **PASS**: ① 예외 문장 8곳 제거 ③ T54 X4 종료 표시 ④ DEC-449 네 곳. 보호 대상 16개 OK, 문서에만 생긴 새 결정 없음. 예외를 넣기 전보다 약해진 문장 없음.
- **FAIL ②**: 네 문장이 구현보다 넓게 읽힘. F1 `README.md` 125행과 F2 `SPEC.md` 34행은 다시 연 문서의 칩도 `cache_hit`이 는다고 읽히지만 실제 요청·로그 0. F3 `DEMO.md` 5행과 F4 `QUALITY.md` Q-R3-REUSE-1은 다시 연 문서의 모든 칩이 요청 0이라고 읽히지만 다시 연 뒤 새로 받은 구간은 결과 확인 요청 1회. 근거는 라운드 3 `network.json`의 `c8/chip 1`, `c15b/6-10`.
- **원인**: 메인 세션이 H7 초안을 그대로 옮기고, 불러온 구간과 새로 받은 구간을 문장마다 대조하지 않았다.
- **수정(메인 세션)**: 네 문장에 경우를 나눠 적음. 제품 코드 변경 0. 재판정은 라운드 5.
- 증거 `docs/evidence/T40/static/round4/`(WSL2, Git 제외).

### T40 · 라운드 5 (static 단독 재검증, C14) · 전체: PASS (누적 FAIL 2 유지, 2026-12-31 WSL2) → `done`

대상 커밋 49c2856. d7829f2 뒤 제품·테스트 코드 변경 0. 실행 전후 공용 기록 70개 해시 동일.

- **C14 PASS**: 라운드 4의 네 문장(F1~F4)이 코드·라운드 3 실측 기록과 맞고 예외를 넣기 전보다 약하지 않음. ①③④ 유지. 보호 대상 16개 OK, `init_check` FAIL 0. "문서 없음(404)" 경우는 실측 기록이 아니라 코드로 확인.
- C1~C13·C15~C20은 라운드 3 PASS 유지. **C1~C20 모두 PASS**. 사람 확인 항목 없음.
- 의사결정 기록 점검: C12·C20 PASS, 그 뒤 새 결정 0. `확인 대기` DEC-446~448·454를 사용자에게 알림.
- 첫 평가(라운드 1)는 작업 ID만 받은 최초 평가였다.
- 남는 사실: 전체 e2e를 한 번에 돌려 모두 통과한 기록은 구현 1(359건)뿐이고, 구현 2는 파일별로 나눠 확인했다(T17 단독 실행 실패 1건은 T40 전부터의 순서 의존). 실기기·배포 환경에서는 확인하지 않았다.
- 지적(고치지 않음): `SPEC.md` 34행에 "화면에 있는 구간은"을 넣으면 더 분명함.
- 증거 `docs/evidence/T40/static/round5/`(WSL2, Git 제외).

### T42 · 구현 1 (중단: 세션 종료, 평가 전, 누적 FAIL 0, 2026-12-31 WSL2)

사용자 실행 동의("응, T42 구현과 평가 시작하자") 뒤 역할을 하나씩 불렀다. 사용자가 세션을 끝내기로 해 generator-frontend를 작업 도중에 멈췄다. **미완성 코드이며 Generator 보고가 없다.** 공용 기록 70개 해시 동일.

- **서버 몫 끝남**(generator-backend 보고): 제품 코드 변경 0. `/sw.js`는 기존 규칙으로 이미 JavaScript MIME·`no-cache`·인증 밖. `test_static_cache.py`에 테스트 4개 추가(9 통과), `not real` 218 통과. 사본에서 틀리게 바꾼 5종을 모두 잡음. "COMPOUND 확인함" 있음, DEC 초안 0.
  - 알린 것: 없는 자산도 200 `text/html`로 온다. `sw.js` 파일을 지우는 것은 해제 수단이 아니다. 해시 이름이 아닌 파일은 `assets/` 밖에 둔다.
- **화면 몫, 작성된 것**(메인 세션이 파일을 확인): 신규 `frontend/public/sw.js`·`src/app/offline.ts`·`src/ui/OfflineNotices.tsx`·`e2e/test_t42_offline.py`, `vite.config.ts`(빌드 파일 목록·내용 해시 주입, PDF.js cMap·표준 글꼴을 `/pdfjs/`로 냄, 해제 스위치), 배너·준비 카드·변환 불가 안내의 화면 연결(수정 18개 파일).
- **확인된 것**(메인 세션이 멈춘 뒤 실행): 타입 검사 통과, Vitest 390 통과(기존 테스트만), `test_static_cache.py` 9 통과. e2e는 C1·C4 테스트 1건만 통과(Generator 실행: 빌드 파일 741개 = 캐시 741개, 캐시 약 10.8MB, 서비스 워커를 거친 `/api` 0).
- **남은 것**
  1. e2e 작성은 됐지만 결과가 없는 3건: 앱을 닫고 오프라인으로 3회 다시 열기(C2·C5·C14), 서버만 내려간 경우(C5), 로그인 뒤에만 등록(C5).
  2. 아직 없는 e2e: C6(불완전 준비 6종), C7(업데이트 전환)과 해제 수단, C8(자동 재전송 0), C9(화면 규칙), C15(변환 불가 안내), C16(읽던 위치), `e2e_deployed/test_deployed_offline.py`.
  3. 새 Vitest 0건. `offline.ts`·안내·DEC-411·414·416 동작의 단위 테스트가 필요하다.
  4. DEC 초안을 받지 못함. 코드에 이미 들어간 결정: 캐시 이름과 버전 계산, 동시 내려받기 4개, 내용 해시 검사, `index.html` 처리(파일이 빠졌으면 서버 것 먼저), 해제 스위치(`SERVICE_WORKER`, `FLOWREADER_SW=off`), PDF.js cMap·글꼴 추가, 오프라인 되읽기는 화면의 결과 사용. 평가 전에 DEC로 적는다.
  5. DEPLOY.md 해제 절차 문단 초안, 완료 조건 자기 점검, 전체 e2e.
- 증거 `docs/evidence/T42/{generator,e2e}/`(WSL2, Git 제외).

### T42 · 구현 1 (재개) → 라운드 1 (static·unit·e2e, 작업 ID와 실행 환경만) · 전체: PARTIAL (FAIL 0, 누적 FAIL 0, 2027-01-01 맥미니)

사용자 동의("진행하자") 뒤 역할을 직접 불렀다(workflow 아님). 대상은 7f8eb1f + 커밋하지 않은 작업 트리. 구현 보고는 `docs/tasks/T42.md`. 구현 전후 공용 기록·보호 대상 219개, 평가 전후 전체 파일 428개 해시 동일.

| ID | 판정 | 근거 |
|---|---|---|
| C1 | PASS (R) | 빌드 파일 741개 = Cache Storage 741개, 경로·SHA-256 1:1, 약 10.8MB |
| C2 | PASS (R) | 서버를 내리고 Chrome 종료 → 오프라인 재실행 3회. 블록 정답표 일치, 원본 4쪽 상관 0.945(다른 쪽 최대 0.458) |
| C3 | NOT TESTED | PO 실기기(Safari·홈 화면 웹앱), 미리보기 필요 |
| C4 | PASS (R) | 사용 뒤 캐시의 `/api` 0·Set-Cookie 0, 서비스 워커가 답한 `/api` 0. 정적 검사도 통과 |
| C5 | PASS (R) | 인증 전 등록 0, 오프라인 시작의 변환 조작 서버 요청 0, 쿠키 없는 기기는 회복 뒤 누르면 401 → 비밀번호 화면 |
| C6·C7 | PASS (R) | 불완전 준비 전 종류 준비됨 오표시 0·손실 0, A→B 전환, 해제 빌드 |
| C8 | PASS (R) | 막힌 요청 자동 재전송 0, 다시 누르면 1회, 보내던 요청을 끊은 뒤 6초 재전송 0 |
| C9 | PASS (R) | 96장 넘침·잘림 0, 대비 344건 통과(글자 최저 5.92, 테두리 최저 3.55), 문구 18키 DR-07과 일치 |
| C10 | NOT TESTED (배포본 몫) | 헤더 pytest·로컬 실서버는 PASS. 미리보기 필요 |
| C11 | PASS (R) | 전체 e2e **385 통과·skip 0**(27분 26초), pytest `not real` 218, Vitest 424, 타입 검사·빌드 통과 |
| C12 | PASS (R) | 보호 대상 16개 OK, 새 패키지 0, 담당 표 밖 7개는 DEC-467과 일치. DR-07 밖 여백 값은 DEC-466을 받아들인다는 전제(거절되면 재판정) |
| C13 | NOT TESTED | PO 디자인 검토 |
| C14·C15 | PASS (R) | 오프라인에서 warmup·미리 준비 0. 경로 7종 요청 0·안내 1개·알림 1회. unit은 C15를 M만 확인해 NOT TESTED로 두었고 R 판정은 e2e 몫(충돌 아님) |
| C16 | PASS (R) | 읽기 화면 중간에서 위치 변화 최대 0.25px |

- 의사결정 기록 점검 통과: DEC-456~467(확인 대기), 누락 0. 첫 평가는 작업 ID와 실행 환경만 받은 최초 평가였다.
- FAIL이 아닌 지적
  1. 맨 위(스크롤 0)에서 읽다가 연결이 돌아오면 배너가 사라지며 본문이 약 62px 올라간다. C16은 중간 위치 기준이라 PASS지만 DEC-416 (라)에는 예외가 없다 → DEC-467에 적고 사용자 확인.
  2. 오프라인으로 시작한 뒤 연결만 돌아오면, 쿠키가 없어도 서버 요청을 누를 때까지 저장 문서를 계속 읽을 수 있다 → DEC-461에 적고 사용자 확인.
  3. 직전 토스트(예: `1–5쪽 준비 완료`)가 변환 불가 안내를 잠깐 가릴 수 있다(메인 세션이 `offline-reader-panel-390-light-ko.png`로 확인) → C13 검토 때 본다.
  4. 검색 결과·북마크·시트 다음 구간의 오프라인 막기를 없애도 새 Vitest는 잡지 못한다(e2e는 세 경로를 본다). Vitest 추가 권고, 미반영.
  5. Liberation 글꼴 4개는 GPL v2 + 글꼴 예외, Foxit은 BSD 형식(메인 세션이 동봉 라이선스 확인) → 운영 배포 전 사용자 확인(DEC-457).
- `done` 때 할 일: `SPEC.md` 40행의 "오프라인·서비스 워커 없음" 수정, SPEC §13 행 이동, DESIGN.md·DR-07 상태.
- Generator의 교훈 초안 3건은 FAIL에서 나온 것이 아니고 COMPOUND가 15개 상한이라 넣지 않았다.
- 증거 `docs/evidence/T42/{generator,static,unit,e2e,e2e-eval}/`(맥미니, Git 제외).

## 블로커·열린 항목

- (T40 라운드 3, 후속) `e2e/test_t17_upload_notice.py`가 혼자 돌리면 첫 테스트가 실패하는 순서 의존. 다음에 e2e를 고치는 작업에서 정리.

- T17 완료 대기: 휴대폰 외부 터널 접속(이 Mac에서 주소 발급 429), DEC-105 영어 안내의 PRD 작성자 검토.
- 후속 검토(T03 평가에서 나옴): ① `init_check.py`의 'Playwright Chromium 바이너리' 점검이 NOT BUILT로 남음 — D-022(시스템 Chrome)에 맞게 기준을 바꿀지 사용자와 결정 ② `npm run build`는 실행되지 않음(T03 범위 밖이면 T12 전에 확인) ③ 기존 venv 불변을 파일 시각으로 확인하지는 않음(설치 버전·pip check로만 확인) ④ 첫 git 커밋 미실행.
- 주의: Docling 모델 첫 다운로드가 약 2분(이 PC에 이미 받아 둠). 다른 환경에서 시연하려면 사전 실행 필요.
- 주의: 샘플 하나·PC 하나의 결과임. 실제 강의 PDF에서는 T12 이후 추가 확인 필요.
- 미확정 기술 항목은 `DECISION.md` 참고

## 변경 기록

- 2026-12-11: PR #12(T25 러너)·#13(T22 + T25 기록) `main` 병합, #14(인수인계)는 #13 브랜치로 병합되어 후속 PR로 `main`에 반영. T22 PO 디자인 검토 재확인 PASS, 라운드 2 자동 재검증만 남음.
- 2026-12-11: 세션 종료. T25 배포 운영 중(라운드 3 PARTIAL, `blocked`), T22 `in_progress`(라운드 1 FAIL → 재작업 1·2 반영, 라운드 2 대기). 다른 기기 이어 하기용 `docs/HANDOFF.md` 자동 로드(DEC-186). 열린 PR #12·#13·인수인계 PR.
- 2026-12-11: T22 라운드 2 재검증 전체 PASS → `done`. DESIGN.md·DR-03 상태·SPEC 갱신. T25 `in_progress` 재개, K2 이미지 크기 "미표시" 확정(사용자).
- 2026-12-11: T25 라운드 4 FAIL(K12 DEC 누락, 누적 2) → 재작업 2 DEC-187 기록. K2 PASS.
- 2026-12-11: T25 라운드 5 PARTIAL(K12 PASS, K9(b) 사용자 확인 PASS, K9(a) 남음).
- 2026-12-11: T25 라운드 6 PASS(K9(a) PR #16 미리보기 비밀번호 화면) → `done`. SPEC §6·§12 갱신. 진행 중 작업 없음, 다음 후보 T23.
- 2026-12-11: PR #16 병합(사용자). T23 착수(수동 위임), QUALITY Q-UI-STICKY-1·Q-UI-SELBM-1 해석 주석, 기준점 기록.
- 2026-12-12: T23 구현 라운드 1(generator-frontend) 보고 기록, DEC-188~192 추가. 최초 평가 대기.
- 2026-12-12: T23 라운드 1 PARTIAL(FAIL 0, K21 디자인 검토만 남음). DEC-189 보충(시트 제목 글자 출처). PR 미리보기로 PO 검토 요청.
- 2026-12-12: T23 PO 디자인 검토 PASS(pr-17) → `done`. DESIGN.md·DR-03 상태·SPEC 갱신. 다음 후보 T24.
- 2026-12-12: PR #17 병합(사용자). T24 착수(수동 위임), QUALITY Q-UI001-2·Q-UI002-2 해석 주석, 기준점 기록.
- 2026-12-12: T24 구현 라운드 1(generator-frontend) 보고 기록, DEC-193~196 추가. 최초 평가 대기.
- 2026-12-12: T24 라운드 1 PARTIAL(FAIL 0, K15 디자인 검토만 남음). PR 미리보기로 PO 검토 요청.
- 2026-12-12: T24 디자인 검토 4건을 디자이너 논의로 넘김. DR-03 §12 질문 6~10·DESIGN.md §0 질문 8·스크린샷 3장 추가.
- 2026-12-12: 사용자가 PR #18(T24 구현 + 기록, `done` 전)과 PR #19(외부 디자이너 DR-04 초안)를 `main`에 병합. DR-04 전체 채택(사용자 "그대로 반영", DEC-197, §12 질문 1 권장안 ①·질문 2 안 A).
- 2026-12-12: T24 디자인 검토 PASS → `done`(사용자 선택: DR-04는 새 작업). DESIGN.md·DR-03·SPEC 갱신.
- 2026-12-12: Planner가 DR-04 구현을 T29로 정의(PLAN 절·`docs/tasks/T29.md`, T26 선행을 T29로), DEC-198~200(확인 대기). 다음 착수 후보 T29.
- 2026-12-12: T29 착수(수동 위임), 기준점 기록.
- 2026-12-12: T29 구현 라운드 1(generator-frontend) 보고 기록, DEC-201~203 추가. 최초 평가 대기.
- 2026-12-12: T29 라운드 1 PARTIAL(FAIL 0, K17 디자인 검토만 남음). PR 미리보기로 PO 검토 요청.
- 2026-12-12: T29 PO 디자인 검토 PASS(pr-20) → `done`. DESIGN.md·DR-04 상태·SPEC 갱신. 다음 후보 T26.
- 2026-12-12: 사용자가 PR #20(T29) 병합. 외부 디자이너 DR-05(PR #21, 병합됨) 채택(DEC-204, 사용자: 둘 다 채택·T26 앞·스와이프 없음). PRD-R2 §3에 R2-011(그림 라이트박스) 추가, R2-005~007에 DR-04·DR-05 보완 반영(이전 T29 갱신에서 빠졌던 PRD-R2 동기화 포함), SPEC §12 갱신. Planner가 DR-05 구현을 T30 한 작업으로 정의(DEC-205~208), QUALITY에 Q-R2-LIGHTBOX-1 추가.
- 2026-12-12: T30 착수(수동 위임), DEC-208 승인, 기준점 기록.
- 2026-12-12: T30 구현 라운드 1 보고 기록(e2e 260 passed / 1 failed, `test_open_read.py` 그림·캡션 단언이 DR-05와 충돌 → 승인 대기로 멈춤, DEC-211). DEC-209~211 추가. 평가 전.
- 2026-12-12: DEC-211 승인(권장안 ②). T30 승인 뒤 재개 1: test_open_read 112·113행 같은 의미 수정, 해당 테스트 1 passed. 최초 평가 대기.
- 2026-12-12: T30 라운드 1 FAIL(K18 기록 불일치, 누적 1) → 재작업 1(기록): DEC-211 정정(사용자 확인)·DEC-210 보충·DEC-180 대체 표시·COMPOUND C-06.
- 2026-12-12: T30 라운드 2 PARTIAL(K18 PASS, K19 디자인 검토만 남음). PR 미리보기로 PO 검토 요청.
- 2026-12-12: T30 PO 디자인 검토 PASS(pr-22) → `done`. DESIGN.md·DR-05(적용됨)·SPEC 갱신. 다음 후보 T26.
- 2026-12-12: 사용자 지적(구간 패널 대기 목록이 로그 같음) → 1번 한 줄 요약 채택(DEC-212). PO 결정 소규모 라운드 DR-06 작성(외부 디자이너 검토 없음), PRD-R2 R2-006·SPEC §12 반영. Planner가 T31로 정의(DEC-213~215), QUALITY Q-FR003 해석 주석.
- 2026-12-12: T31 착수(수동 위임), DEC-214 승인(단수 키), DR-06 §7 갱신, 기준점 기록.
- 2026-12-12: T31 구현 라운드 1 보고 기록(e2e 270 passed, Vitest 221), DEC-216·217 추가. 최초 평가 대기.
- 2026-12-12: T31 라운드 1 PARTIAL(FAIL 0, K12 디자인 검토만 남음). PR 미리보기로 PO 검토 요청.
- 2026-12-13: T31 PO 디자인 검토 PASS(pr-23) → `done`. DESIGN.md·DR-06(적용됨)·SPEC 갱신. 다음 후보 T26.
- 2026-12-13: T26 착수(수동 위임). DEC-158 승인 + 보강(persist 요청·안내 문구). ARCHITECTURE §1·§4.1. 새 요구사항 R2-012(홈 화면 웹앱) PRD-R2·SPEC 추가.
- 2026-12-13: Planner가 R2-012를 T32로 정의(DEC-218·219, 권장 순서 T26 → T32 → T27), QUALITY Q-R2-PWA-1~3 추가.
- 2026-12-13: T32 순서 확정(T26 → T32 → T27), 아이콘 (a)·viewport-fit=cover 사용자 결정(DEC-218·219 일부). PLAN T27 선행 → T32.
- 2026-12-13: T26 구현 라운드 1 보고 기록(e2e 281 passed, Vitest 241), DEC-220~225 추가. PR 미리보기 준비 후 최초 평가(K11 배포본 포함).
- 2026-12-13: T26 라운드 1 PARTIAL(FAIL 0). K11 배포본(비밀번호 파일 없음)·K14 PO 확인 남음.
- 2026-12-13: 사용자가 PR #24 병합(T26 `done` 전), `~/.flowreader_pw` 생성. T26 라운드 2 PASS(K11 운영 주소, K14 PO 확인 PASS) → `done`. T32 착수(백엔드·프런트 병렬).
- 2026-12-13: 사용자 제안 `docs/` 3분할 정리(제품·디자인·개발)를 3차 후보로 PRD-R2 §3 다음 라운드 후보에 기록(이름·배치 미확정).
- 2026-12-13: 3차 PRD 작업을 병렬로 시작하기 위해 `docs/product/` 신설(사용자 지시): README(흐름·규칙), `PRD3.md` 초안 뼈대(기록된 3차 후보 목록), `rounds/`(README·_TEMPLATE, `round-NN-*.md`). CLAUDE.md 문서 지도에 추가. 기존 문서 이동은 하지 않음. DEC-232로 기록.
- 2026-12-11: T21 done. 수동 위임, 평가 라운드 1 전체 PASS(23개 완료 조건). 외부 디자이너 협업 구조(`docs/design/` README·DESIGN·rounds·handoff, 6역할 지침, HARNESS §9), CLAUDE.md 100→53줄(HARNESS §8·§10으로 이동), 작업 지도 생성기·`docs/taskmap.html`·init_check 검사. 새 확인 대기 DEC: 115·133·134·135·136.
- 2026-12-11: T20 done. 평가 9라운드(전체 FAIL 5회: 1·3·6·7·8, 사용자가 3회 상한 뒤 계속 진행을 두 번 승인). 최종: 6역할·task-pipeline·HARNESS.md import·CLAUDE.md 100줄, 실제 세션 절차(R) PASS(라운드 7), 판정 루프(M) PASS(라운드 8). Q-NF-HANDOFF-1의 T17 대조는 T17 재개로 이동(DEC-132). 새 확인 대기 DEC: 119·120·122(5 제외)·123·125·127·129·130. 다음: 디자인 구조 묶음(T17보다 먼저).
- 2026-12-09: T08 done. Generator 1회 → Evaluator 라운드 1(완료 조건 3개 PASS, FAIL 0, 연결 ID 일부 NOT TESTED). 새 의사결정 DEC-065~068 + 보충 DEC-069(pdfjs-dist 선택 의존성) 확인 대기. `COMPOUND.md`에 C-09(Generator 작성)·C-10 추가, 규칙 첫 적용에서 Generator가 "COMPOUND 확인함"을 보고. 사용자 지시로 T08까지 진행 후 커밋하고 T09는 착수하지 않음. 테스트 재실행은 하지 않음(규칙).
- 2026-12-09: T07 done. Generator 1회 → Evaluator 라운드 1(FAIL 0, 연결 ID 일부 NOT TESTED). 새 의사결정 DEC-062~064 확인 대기. Evaluator의 경미한 관찰(새 파일 선택 시 이전 상태 폐기가 DEC에 없음)은 규칙상 기록 누락이므로 코드 변경 없이 DEC-064에 보충. 이 작업부터 `docs/COMPOUND.md` 규칙이 적용(T07 Generator는 파일 생성 전에 끝나 해당 줄 없음). 테스트 재실행은 하지 않음(규칙).
- 2026-12-09: T06 done. Generator 1회 → Evaluator 라운드 1 PASS(FAIL 없음). 새 의사결정 DEC-058~061 확인 대기. 프런트: vitest 13개, e2e 6개, `npm run build` 성공 확인(T03에서 미실행이던 build 해소).
- 2026-12-09: T05 done. Generator → Evaluator 라운드 1 FAIL(F1 T04 테스트 재작성 약화, F2 DEC 누락) → Generator 재작업 → 라운드 2 PASS. 새 의사결정 DEC-048~057 모두 확인 대기(049·051은 사용자가 임시안 진행 승인). ARCHITECTURE §4·§5를 실제 코드에 맞게 갱신. 테스트를 unit(`-m "not real"`)/real로 분리, 변환기 세션당 1회 초기화·구간 결과 공유로 real 변환 호출 약 10→5회. 잔존 임시 폴더 1개 삭제. git 첫 커밋(d0903b4)·보호 파일 바이트 보존 수정(a6de324) 이후 변경분은 미커밋.
- 2026-12-09: T04a done. 사용자 지시로 T05 앞에 추가한 작업. Generator 1회 → Evaluator 라운드 1 PASS. 새 의사결정 DEC-047(확인 대기). 임시 폴더 `%TEMP%\flowreader-*`는 사용자 승인("지워도 될 것 같아")으로 이전 4개와 재현 때 생긴 1개를 Orchestrator가 삭제, 지금 0개. 보완: `DECISION.md` 백스페이스 문자 1개 수정, `scripts/baseline.sha256` 줄바꿈 CRLF→LF.
- 2026-12-09: T04 done. Generator 1회 → Evaluator 라운드 1 PASS. 새 의사결정 DEC-039~046 모두 확인 대기. 보완: DEC-046 추가, ARCHITECTURE §5 갱신.
- 2026-12-09: 평가 기록 절 추가. Evaluator의 평가를 `PROGRESS.md`에도 작업·라운드별로 남기도록 규칙 변경, T03 평가를 이관.
- 2026-12-09: 의사결정 기록 체계 도입. `DECISION.md`를 DEC 8항목 형식으로 재작성(DEC-001~038, D-012 결번, 신규 DEC-026~038), 부록 B에 PRD 작성자 답변표. `CLAUDE.md`에 기록 규칙, planner·generator·evaluator에 기록·점검 의무, `init_check.py`에 형식 점검 추가. Status 집계: 확인 대기 30 · 승인 7 · 수정 필요 0. 앞으로 모든 작업은 `done` 전에 새 결정을 기록해야 한다.
- 2026-12-09: T03 done. Generator 1회 구현 → Evaluator 라운드 1 PASS(FAIL 재작업 없음). 시스템 Chrome 158(channel="chrome"), Node 26.14에서 vite 8.4.2·vitest 5.1.2·typescript 7.0.2 동작 확인. init_check FAIL 0.
- 2026-12-09: `git init` 실행(커밋 없음). 점검 재실행 FAIL 0.
- 2026-12-09: 초기 상태 점검. `scripts/init_check.py`·`init.ps1`·`parser_repro.py`·`baseline.sha256`·`.gitignore` 추가. 낡은 서술 3건 수정. 결과는 위 "초기 상태 점검 기록".
- 2026-12-09: 하네스 구성. `.claude/agents/` planner·generator·evaluator 작성, `CLAUDE.md`에 Orchestrator 흐름 추가, `docs/tasks/` 생성. (작업 T번호는 아님)
- 2026-12-09: T02 완료. 1–5쪽 37/37·2그림, 6–10쪽 33/33·1그림, 11쪽 3/3 정확 일치. Docling 채택.
- 2026-12-09 14:50: T01 완료. `verify_sample.py` 통과(쪽수 11, 텍스트층, 문단·칸 위치, 그림 3).
- 2026-12-09: 계획 문서 6종 작성. PRD 사본을 `docs/PRD.pdf`에 둠(원본 불변).
- 2026-12-13: T32 구현 라운드 1(backend ∥ frontend) 보고 기록. e2e 전체 287 passed / 11 failed(홈 화면 안내가 DR-05 en 360 수납·T26 위치 단언과 충돌 10 + 간헐 1) → 사용자 결정 대기(DEC-231). DEC-226~232 기록.
- 2026-12-13: DEC-231 사용자 결정 — 홈 화면 안내를 보관 안내 상자 밖 아래로. T32 승인 뒤 재개 1(generator-frontend).
- 2026-12-13: T32 승인 뒤 재개 1 보고 기록 — 안내 상자 밖 이동으로 DR-05·T26 회복, T25 보관 안내 위치 단언 16개 새로 실패 → 사용자 결정 대기(DEC-233).
- 2026-12-13: DEC-233 (A) 승인(사용자). T32 승인 뒤 재개 2 보고 기록 — T25 단언 1개 최소 수정, 전체 e2e 298 passed / 0 failed, Vitest 261. 평가 3종 대기.
- 2026-12-13: T32 평가 라운드 1 FAIL(K10 새 체크아웃 수집 중단·K2 간헐 RST, K11 배포본 매니페스트·아이콘 누락(`.dockerignore`), K13 DEC 본문) 기록. 누적 FAIL 1. DEC-218 (6)·229 본문 갱신, DEC-234 추가. COMPOUND C-06·C-13 재발, C-03 삭제·C-17 추가.
- 2026-12-13: T32 재작업 1 보고 기록(K10 F1·F2, K11 수정, 전체 e2e 298 passed, Vitest 262). COMPOUND C-17 해결·규칙, C-13 재발 해결, C-04 삭제·C-18 추가.
- 2026-12-13: T32 평가 라운드 2 PARTIAL(FAIL 0, K10·K11·K13 PASS, 전체 e2e 298, 배포본 pr-27 PASS) 기록. K14 PO 실기기 확인 남음. DEC-229 Reason·Impact 보완, DECISION 변경 로그 순서 정리.
- 2026-12-13: T32 K14 PO 실기기 확인 PASS("괜찮다") → 라운드 3 전체 PASS → `done`. SPEC §2·§12 R2-012 갱신. T27 착수(`in_progress`, 사용자 지시 "다음으로 넘어가자").
- 2026-12-13: 사용자가 PR #27 병합(main 병합 충돌은 `docs/product/rounds/README.md` 표 1행, round-02 행 유지로 해결). 홈 화면 앱 업데이트 반영 위험(index.html `Cache-Control` 없음) → 사용자 결정으로 T33 추가(Planner: 지시서·PLAN·DEC-235), 순서 T27 → T33 → T28.
- 2026-12-14: T27 구현 보고 기록(generator-frontend 단독, 전체 e2e 310 passed, Vitest 285). DEC-236~240 확인 대기. HARNESS §8 T27 e2e 명령.
- 2026-12-14: T27 평가 라운드 1 PARTIAL(FAIL 0, e2e 310, pr-29 배포본 K1·K4·K5 재현 PASS) 기록. K14 PO 화면 확인·DEC-159·237 확인 남음.
- 2026-12-14: T27 `blocked`(DEC-116 사람 확인 대기 전환, R2 상시 승인). T33 착수(`in_progress`).
- 2026-12-14: T33 구현 보고 기록(generator-backend 단독, 전체 e2e 310, pytest not real 89, 로컬 실서버 헤더 R PASS). DEC-241 확인 대기. HARNESS §8 T33 명령.
- 2026-12-14: T33 평가 라운드 1 PASS → `done`. SPEC §12 R2-012 갱신. WIP 비어 있음, T27 PO 확인 대기.
- 2026-12-14: T27 재개(blocked → in_progress). PO 실기기 K14 FAIL(검색 입력 14px → iOS 포커스 확대) → 라운드 2 FAIL 기록, 누적 1.
- 2026-12-14: T27 재작업 1 구현 보고 기록(검색 입력 16px, 전체 e2e 314). DEC-242 확인 대기.
- 2026-12-14: T27 라운드 3 재검증 PARTIAL(FAIL 0, pr-29 배포본 16px 확인). K14 PO 실기기 확인 대기.
- 2026-12-14: T27 라운드 4 FAIL(K14 PO: 시트 스크롤 번짐, 입력 확대는 PASS), 누적 2. 사용자 결정으로 재작업 2 착수.
- 2026-12-14: T27 재작업 2 구현 보고 기록(시트 본문 스크롤 잠금, 전체 e2e 316). DEC-243 확인 대기.
- 2026-12-14: T27 라운드 5 재검증 PARTIAL(FAIL 0, 전체 e2e 316, pr-29 배포본 확인). K14 PO 실기기 확인 대기.
- 2026-12-14: T27 라운드 6 K14 PO PASS → `done`. DEC-159·237 승인. SPEC §3.2·§12 갱신, COMPOUND C-19 추가(C-12 삭제).
- 2026-12-14: PR #29·#30 병합(main 716b852). T28 착수(`in_progress`).
- 2026-12-14: T28 구현 보고 기록(e2e_deployed 확장, 운영 42 passed, K6 관찰). DEC-244~246 확인 대기. HARNESS §8 T28 명령.
- 2026-12-14: T28 평가 라운드 1 중단 기록(unit PASS, static·e2e 미완 — 사용자 세션 종료). HANDOFF 갱신.
- 2026-12-14: 새 기기(WSL2)에 로컬 환경 설치(uv Python 3.11 venv, npm ci). T28 라운드 1 재개·완료: FAIL(K9 로컬 e2e 20 failed, 그중 10은 T27 재작업 2 ab1ffbf 회귀 추정), 운영 배포본 K1~K4·K6·K7 PASS. 누적 FAIL 1.
- 2026-12-14: 사용자 지시로 T27 재개(`in_progress`), T28 `blocked`(DEC-247). 시연용 샘플 URL 안은 사용자가 철회(기록만).
- 2026-12-14: T27 재개 1 구현(023270e·2bcd5ac, DEC-249) → 라운드 7 PARTIAL(FAIL 0, Mac NOT TESTED). 라이트박스 8건은 같은 gutter 결함 추정.
- 2026-12-14: 사용자(Mac 없음) 지시로 T27 `blocked`, T30 재개(`in_progress`), 순서 T30 → T32 테스트 시간 → T15 증거 복구(DEC-250). T15 `before-height.json` 로컬 복구(6,765px·37·26, C-13).
- 2026-12-14: T30 재개 1 라운드 3 PASS(dr05 3회 32 passed, 로컬 e2e 316 passed·0 failed) → `done`. T32 재개 1(`in_progress`, Vitest 시간 초과).
- 2026-12-14: T32 재개 1 라운드 4 PASS → `done`. T28 `in_progress` 복귀(병합·배포 뒤 재검증).
- 2026-12-14: PR #32 사용자 병합(main c5f189b), Railway production 배포 success(02:37Z). T28 재평가 시작.
- 2026-12-14: T28 라운드 2 PARTIAL(FAIL 0): 운영 42 passed, 로컬 e2e 316 passed·0 failed. 남은 것 K5 깨운 직후, K8 iPhone, T27 Mac.
- 2026-12-14: T28 K8 사용자 iPhone(Safari·PWA) 체크리스트 전부 PASS, Android 미수행.
- 2026-12-14: 사용자 결정으로 T27 Mac 확인 미수행 수용(DEC-253) → T27 `done`.
- 2026-12-14: T28 K5 깨운 직후 단독 측정(after-wake 4.98초, 첫 문단 27.89초) → T28 전체 PASS → `done`. QUALITY §5 T28 결과 기록.
- 2026-12-14: 정리: T20 패치 삭제(DEC-254), 병합된 원격 브랜치 10개 삭제, PR #33 병합(379e203). Planner가 T34 정의(PLAN 목차화) → 사용자 4가지 권장안 승인(DEC-255) → T34 착수(`in_progress`).
- 2026-12-14: T34 단계 A(46dda09)·B(b2331bd·43676f0) → 라운드 1 PASS → `done`. DEC-256 확인 대기.
- 2026-12-14: PR #34 병합(44ec3b1). 사용자 결정으로 T17 사람 확인 2건 미수행 수용(DEC-257) → T17 `done`, T18 착수 가능.
- 2026-12-14: T18 착수(`in_progress`), 지시서 갱신을 위해 Planner 호출.
- 2026-12-14: Planner가 T18 지시서 갱신(G1~G12, DEC-258~261). 사용자 DEC-260 승인. 현재 작업 절을 DEC-261 형식으로 바꾸고 지난 문단을 이력 절로 이동. HARNESS §2(미수행 수용·기본 대기)·§7(현재 인계 형식)·§8, CLAUDE.md 문서 지도.
- 2026-12-14: T18 generator-backend 구현 중 사용자 세션 종료 → Generator 중지, 부분 작업은 로컬 브랜치 `wip/t18-init-sh`(검토·평가 전). HANDOFF 갱신.
- 2026-12-14: 맥미니에서 T18 처음부터 구현(843c78c, DEC-262) → 라운드 1 PARTIAL(FAIL 0, K12 macOS PASS, K11 WSL2 NOT TESTED).
- 2026-12-23: 사용자 결정으로 기기 내 변환 보류·서버 변환 대기 줄이기(round-03) 3차 채택(DEC-376), 미리 준비 기본 켜짐(DEC-377), T38 미수행 수용 `done`(DEC-379). DEC-378 확인 대기. PRD3·SPEC·PLAN 반영과 T39 이후 재정의는 3차 나머지 범위 결정 뒤.
- 2026-12-23: 사용자 결정 DEC-380(3차 남은 범위: R3-012·013·003·004·007, 전송 동의·구간 전송 보류). PRD3 §11(K42~K47)·SPEC §13.7 추가. Planner가 T39~T47·T51 재정의, T53·T54 신규, DEC-381~389(확인 대기). PROGRESS 행·QUALITY §3b·작업 지도 갱신. 구현은 Claude Code task-pipeline으로 진행 예정(사용자).
- 2026-12-23: 사용자 "제안대로 하자" → DEC-378 승인, DEC-390(화면 복귀 때 다시 깨우지 않음, T53·T54 Railway 측정 상한 승인).
- 2026-12-23: PR #46(T38 도구·기록, 3차 범위 재조정) `main` 병합(6bfc5ac, 사용자 승인). T53 착수(task-pipeline 실행 동의, DEC-383·384·391 승인).
- 2026-12-23: T53 구현 1 → STOPPED_PLANNER(C7 로컬 배율 1.90 > 1.25, 평가 전). DEC-392~403 기록.
- 2026-12-23: DEC-404(C7은 CPU·스레드 4로 판정, 사용자 승인). Planner가 T53 지시서 갱신(C7 측정 방법·담당 e2e 단독, 기존 테스트 담당 표, 재개 때 남은 일). 사용자 동의로 task-pipeline 재개.
- 2026-12-23: T53 재개 → 구현·통합 확인 완료, STOPPED_DEC(평가 전). DEC-405~408, HARNESS §8 T53 명령, DEPLOY.md `FLOWREADER_WARMUP`, COMPOUND C-08 보충.
- 2026-12-23: T53 라운드 1(wf_d2607b5f-511) PARTIAL, FAIL 0, C8만 NOT TESTED. 사용자 지시로 PR 생성·C8 실측으로 진행.
- 2026-12-23: PR #47 생성, 미리보기 배포 성공(조회 3회로 코드·비밀번호 확인). C8 장부 생성 뒤 첫 회 대기 중 세션이 다시 시작되어 측정이 멈춤(깨우기·업로드·변환 0회).
- 2026-12-24: 사용자가 사용량을 바로 확인할 수 없어 C8 보류. DEC-385·386·387·389 승인, DR-07 요청서 확정(전달 전).
- 2026-12-26: T53 라운드 5(C7 1.170배·로컬 e2e 90 PASS) → DEC-430 승인(K44 미달 2.351배를 사용자 수용, 기준 유지) → `done`. SPEC §13.7·QUALITY·T45·T51·COMPOUND C-08 갱신.
- 2026-12-26: PR #47 병합(fd26cc1), PR #49(DEC-431·T54 지시서 보완, 다른 세션 작성)를 기준 `main`으로 바꿔 병합(9a7278b). 운영 배포 둘 다 성공, `/api/health` 200, 로그인 없는 `GET /api/warmup` 401 확인(로그인한 화면은 확인하지 않음). DEC-431 승인(사용자). T54 착수 조건 충족, 실행 동의 대기.
- 2026-12-27: 사용자가 T54를 클라우드 세션에서 돌리기로 함("클라우드로 해"). 지시서에 "실행 환경: 클라우드 VM" 절 추가(범위·완료 조건·기준값 변경 0, 준비 절차는 클라우드에서 미검증). `feat/t54-prefetch` 푸시.
- 2026-12-28: WSL2에서 원격과 맞춘 뒤(`main`보다 33커밋 뒤였음) T54 착수. 사용자가 실행 장소를 클라우드에서 이 PC로 바꾸고 task-pipeline 실행에 동의함("응, 이 PC에서 T54 진행하자"). 지시서 "실행 환경" 절 갱신. DEC-377 규칙 문장(CLAUDE.md·HARNESS §10·ARCHITECTURE §2·§4·§5·SPEC §3.2·§13.7·QUALITY Q-FR003-1·NOTE·Q-R3-PREFETCH-2)을 이 브랜치에서 고침(구현과 함께 병합).
- 2026-12-28: DEC-432 승인(사용자, "DEC-432 승인할게"). T54 task-pipeline 실행 지시("기준선 끝나면 T54 task-pipeline 실행해"). 구현 전 기준선: pytest 142·Vitest 322 통과, e2e 325 통과·1 실패(T25 보관 만료 테스트의 첫 변환 멈춤, 단독 재실행 28 통과, 원인 미확인).
- 2026-12-28: T54 구현 1(wf_54866621-695) → STOPPED_DEC(평가 전). DEC-433~442, HARNESS §8 T54 명령, COMPOUND C-02·C-11 보충. 전체 e2e 349 통과·2 실패(T16 테스트 누락은 수정, T25 보관 만료는 기준선과 같은 실패).
- 2026-12-28: T54 평가 실행("지금 파이프라인을 진행하자") → 사용자가 세션을 끝내 중단. 라운드 1 FAIL(C12·C14, 누적 1). C12 문장(QUALITY Q-R2-SEG-1, SPEC 3곳)을 메인 세션이 고침, 재검증 전.
- 2026-12-29: T54 재작업 1 → 라운드 2 FAIL(C12 문서 문장, 누적 2) → STOPPED_APPROVAL. C14 PASS, 전체 e2e 351 통과. SPEC·QUALITY·README·DEMO의 옛 미리 준비 문장을 메인 세션이 고침, 재검증 전. 사용자 "끝나면 결과 커밋하고 푸시해줘".
- 2026-12-29: T54 라운드 3 FAIL(C12, `QUALITY.md` 46행) → 누적 3회로 중단. C6 본 측정·C8·C11 PASS. 남은 것은 C12와 C7. 사용자 결정 대기.
- 2026-12-29: 사용자 승인으로 C12 문장 정리(7529b4f) → 라운드 4(static 단독) FAIL: 어긋나는 문장 0건, 고친 문장 2건이 기준을 약하게 만듦. 누적 4회. Planner 호출.
- 2026-12-29: DEC-443 승인 → C12 문장 정리(979d5b4) → 라운드 5(static 단독) FAIL: 108단위 중 3건. F1·F2 해소. 누적 5회, 사용자 결정 대기.
- 2026-12-29: 문장 7개 수정(2e6e034) → 라운드 6(static 단독) FAIL: H1(다시 연 문서의 칩 재변환)·H2(DEC-074 확인 대기). 누적 6회, 사용자 결정 대기.
- 2026-12-29: DEC-074 승인(사용자) — H2의 근거. 재판정 전.
- 2026-12-29: DEC-444 초안(Planner, 확인 대기)과 T40 C13·C14 추가. 승인 전이라 문장 수정·재평가 안 함.
- 2026-12-29: DEC-444 승인(사용자) → E1~E8 문장 8개 적용(f5c5e0e) → 라운드 7(static 단독) FAIL: I1(8단위)·I2(1단위). H1·H2 해소. 누적 7회.
- 2026-12-29: 사용자 동의로 I1·I2 조건을 문장 8개·X4·DEC-444 (2)에 추가(예외를 좁힘, c50f14b) → 라운드 8(static 단독) C12·C13 PASS, 전체 PARTIAL(C7만 NOT TESTED).
- 2026-12-29: 사용자 지시로 PR #50을 열고 미리보기 환경에 배포(e92db0a).
- 2026-12-31: PO가 배포 환경에서 읽음 → 라운드 9 C7 PASS → T54 `done`. `main` 병합·운영 배포는 별도 승인.
- 2026-12-31: 사용자 승인으로 PR #50 병합(415697a) → 운영 배포 성공. 확인: `/api/health` 200(`docling-2.157.0`), 비밀번호 잠금 유지(로그인 없는 로그 조회 401), 화면 코드에 미리 준비 포함. 운영 서버에서 업로드·변환 시험은 하지 않음.
- 2026-12-31: DEC-445 승인(다시 연 문서의 준비 완료 칩은 서버 요청 0), T40 지시서 C13 강화.
- 2026-12-31: DEC-388 승인(T40 범위 축소, 현행 저장 키 유지).
- 2026-12-31: DEC-381 승인(3차 남은 작업 순서와 보류 작업 표기). T40 착수 전 결정 모두 끝남.
- 2026-12-31: T40 착수(`in_progress`), 사용자가 T40 task-pipeline 실행에 동의. QUALITY Q-R3-STORE-1·Q-R3-REUSE-1, ARCHITECTURE §1·§4.1, SPEC §3.2·§13.7 문장을 지시서 G1·G2·G5대로 갱신.
- 2026-12-31: T40 구현 1 완료(wf_b1ad8596-210) → STOPPED_DEC, DEC-446~448 기록(확인 대기). 평가 전.
- 2026-12-31: T40 라운드 1(wf_35cfb21f-ff8) FAIL(C6), 누적 FAIL 1. DEC-449 추가(확인 대기). 사용자 지시로 `feat/t40-reopen` 푸시.
- 2026-12-31: DEC-449 승인((나) 저장 목록·다시 열기 기준). T40 G2·C6, QUALITY Q-R3-STORE-1, ARCHITECTURE §4.1 문장 정리.
- 2026-12-31: T40 라운드 2(unit 단독) C6 PASS → 전체 PARTIAL(C14만 남음).
- 2026-12-31: 사용자가 P5를 T40에서 서버까지 고치고 테스트 빈틈 3건을 보강하기로 함(DEC-450 승인). Planner가 T40.md "갱신 2"(H1~H9, C15~C20)·DEC-450~453·PLAN T40 요약과 연결을 갱신. 제품 코드 변경 0.
- 2026-12-31: DEC-451~453 승인. T40.md H7의 계약 문장을 ARCHITECTURE §4·§5와 README API 표에 넣음(구현 전).

## 지난 현재 작업 문단 (이력, T18에서 이동)

T18(DEC-261)에서 `## 현재 작업 (WIP)` 절과 `## 다음 세션 인수인계 (2026-12-09 …)` 절에 있던 문단을 원문 그대로 옮겼다.

### 옮긴 `## 현재 작업 (WIP)` 문단 (2026-12-14 시점)

T18(시작 점검과 작업 인계 정리)이 `in_progress`다(2026-12-14 착수, 브랜치 `docs/t17-close`에 이어서, DEC-111). 지시서가 12/10(T20 하네스·HANDOFF.md·DEC-116 HARNESS 반영·T34 이전)에 쓰여 현재 구조와 어긋나 Planner가 지시서를 갱신한다. Q-NF-HANDOFF-1의 T17 증거 대조 포함(DEC-257). 실제 macOS 확인은 사용자 맥미니에서 필요.

**R2 일정·범위 (사용자 결정 2026-12-11)**: 2026-12-14(월) 오후까지 PRD-R2 요구사항 완료·배포. 순서 고정: ① Railway 배포(R2-003, Hobby $5 플랜, 서비스 1개·공유 비밀번호·PR 미리보기·유휴 시 재우기·사용량 알림, 디자인 검토를 배포 주소로) ② DR-03 1·2·3단계(T22~T24, DEC-137·138) ③ 이전 PDF 다시 열기(R2-002, 브라우저 저장소 IndexedDB) ④ 본문 검색(R2-001, 준비 구간 정확 검색 + 미준비 구간 텍스트층 미리보기 + 누르면 그 5쪽 창만 변환) + 순서 무관 구간 로드 ⑤ 배포본 최종 인수. 요구사항이 더 추가될 여지는 있으나 미확정. **상시 승인**: R2 기간 동안 자동 검증 모두 PASS이고 디자인 검토(사람 확인)만 남은 작업은 매번 묻지 않고 `blocked`로 옮기고 다음 작업으로 넘어간다(DEC-116 전환, PASS 기록 전 `done` 아님). DR-03 PO 답(2026-12-11): 원본 보기 플로팅 필 높이 52px(§4 기준, 독은 54px), 원본 보기 화면의 테마·언어 메뉴는 디자이너 가이드대로 제거(Q-UI001-2·Q-UI002-2의 원본 화면 전환 흐름 해석 변경 → DEC, PRD 작성자 확인 권장), 문구 키 질문은 재질문 중. 조건부 요구사항(사용자 결정 2026-12-11): R2-009 음성 읽기(Web Speech API), R2-010 DOCX·TXT·MD — T28 뒤 시간이 남으면. EPUB·DOC은 2차에서 아예 제외. 문서 동기화(사용자 지시): PRD-R2·SPEC·작업 지시서(T#)는 서로 같은 요구사항 ID로 맞춘다. 서버 보관(사용자 결정 2026-12-11): 월요일 배포는 읽는 동안만 서버 임시 보관 + 마지막 접근 후 30분 미사용 시 삭제(서버가 잠들 때도 삭제), 영구 볼륨 없음, 보관 안내 문구(DEC-105) 갱신. 서버 무보관(브라우저가 요청 구간만 잘라 전송)은 R2 다음 후보. DEC는 Planner 작업이 끝난 뒤 기록.

T17 재개: 이 PC(WSL2)에 Google Chrome 설치 완료(2026-12-11, 159.0.8154.58) → T17 라운드 4 자동 검증을 다시 돌려 대체 증거 생성 → **Q-NF-HANDOFF-1의 T17 증거 대조**(DEC-132, T20에서 이동) 판정. 사람 확인 2건은 별도.

DEC-116에 따라 사용자가 T20 우선 착수를 명시 승인했다. T17은 `blocked`, 아래 **T17 라운드 4**의 증거 경로와 판정 `PARTIAL`을 유지한다(필수 자동 검증 PASS, 누적 전체 FAIL 2회, 미해결 FAIL 없음). 사용자의 휴대폰 외부 터널 접속과 PRD 작성자의 DEC-105 영어 안내문 검토가 남았다. T20 중에는 새 증거만 수집하고, WIP가 비면 T17로 재개해 기존 PASS의 적용 범위와 대조한다. T18은 T17 `done` 뒤에만 착수한다.

### 다음 세션 인수인계 (2026-12-09 T08 종료 시점)

- **현재 상태**: T00~T08 완료(T04a 포함), 진행 중인 작업 없음. **T09는 사용자가 지시하지 않아 착수하지 않았다.**
- **새 세션 시작 순서**: `CLAUDE.md` → 이 파일 → `docs/COMPOUND.md`(Generator는 모든 개발 시작 전 필수) → `PLAN.md`의 T09. 규칙은 `CLAUDE.md` Harness 절(Planner 조건부, Generator가 PLAN 직접 참조, Evaluator는 관련 검증만, Orchestrator는 PASS 후 테스트 재실행 안 함, 전체 통합은 T12).
- **T09 시작 전 사용자 결정 (PRD 작성자와 연락할 수 없으므로 개발자가 정한다)**:
  - **DEC-029 앞 구간으로 돌아가는 조작**: PRD 화면 시안에 없는 UI다. 임시안 ③은 준비된 구간을 이어서 보이되 "구간 이동" 컨트롤을 추가해 이동 시 서버를 조회하고 `cache_hit`을 기록하는 것(서버 로그로 Q-FR003-3을 판정하려면 필요). 대안 ①은 스크롤로만 되돌아가고 적중 기록은 클라이언트 로그로 남기는 것(UI 추가 없음, 서버 로그 판정 불가).
  - **DEC-030 "다음 구간"의 기준**: 임시안 ① 준비된 마지막 쪽 + 1(`ARCHITECTURE.md` §2). 북마크로 11쪽에 먼저 점프하면 6–10쪽이 "요청 대기"로 남는다.
  - 시안을 보고 결정하기로 했다. 그 전에 Planner를 부르거나 임시안으로 바로 진행할지도 사용자가 정한다.
- **사용자 확인 대기**: DEC-069(`pdfjs-dist`와 함께 설치된 `@napi-rs/canvas` 선택 의존성·네이티브 바이너리 37MB 허용 여부), Evaluator의 "경미 지적"도 `COMPOUND.md`에 한 줄 남길지(미답변), 360px·실기기 검증 범위(DEC-038).
- **PRD 작성자에게 전달할 질문**: `DECISION.md` 부록 B(DEC-001~069 중 확인 대기 약 55건). 우선순위는 `DECISION.md` 1절 목록 아래 문단 참고(DEC-028·004·029·011·027 등). 연락이 될 때 부록 B를 그대로 건넨다.
- **알아둘 점**: 아직 NOT TESTED로 남은 것 — 구간 재사용·북마크(T09·T10), 읽기 설정 조합 잘림과 읽던 블록 앵커(T11), 360px·실기기·핀치(T12). 설정 버튼이 머리글에만 있어 스크롤된 상태의 앵커 유지는 T11에서 판정한다. 전체 통합과 최종 종료 판단은 T12·T13.

### 옮긴 `## 현재 작업 (WIP)` 6줄 (2026-12-23 시점, T38 종결 전)

- 작업: T38 `in_progress` (2026-12-17 WSL2 착수, 브랜치 `t38-measure`)
- 마지막 평가: T38 라운드 4 (2026-12-18 맥미니, DEC 기록 뒤 평가) · workflow CONFLICT → 판정 PARTIAL (FAIL 0, C1·C2·C6·C9·C10·C11 PASS, C12 자동 몫 PASS·iOS 확인 NOT TESTED)
- 누적 전체 FAIL: T38 2 (라운드 3은 FAIL 아님. 한 번 더 FAIL이면 3회 상한)
- 남은 항목·확인 주체: NOT TESTED C12 iOS 북마클릿 동작(PO, 첫 Railway 회차 전), C3·C4·C5 iPhone 회차 실측(PO), C6a·C7(WSL2 Railway 실측 뒤), C8(원자료·sessions.md). 범위는 갱신 절(DEC-362~369): iPhone Safari·홈 화면 웹앱 int8·fp32, Safari Railway 3회차. 사용자 확인: DEC-370~375, DEC-352 일반화, DEC-360·361
- 증거: `docs/evidence/T38/` (라운드 1~3과 실측 정본은 WSL2, 라운드 4는 맥미니, Git 제외)
- 다음 단계: PO 실측 단계 — WSL2에서 벤치 서버·터널(회차 동안만) → iPhone에서 북마클릿 iOS 동작 확인(C12) → 기기 경로 회차(①③, ①에서 5회 채우면 ② 생략, DEC-372)·Safari Railway 3회차(서버 잠든 상태에서 시작) → C6a(WSL2) → 원자료로 평가만 재개

### 옮긴 `## 현재 작업 (WIP)` 6줄 (2026-12-26 시점, T53 종결 직전)

- 작업: T53 `in_progress` (2026-12-23 맥미니 착수, 브랜치 `feat/t53-warmup`, 기준 main 6bfc5ac)
- 마지막 평가: T53 라운드 5 PARTIAL (2026-12-26, evaluator-e2e 단독, FAIL 0. C7 1.170배 PASS, C9 로컬 e2e 90 통과). C8 대기 2.351배 미달과 C15만 DEC-430 승인에 달림
- 누적 전체 FAIL: T53 2 (한 번 더 FAIL이면 중단)
- 남은 항목·확인 주체: DEC-430 승인(사용자). C8 대기는 DEC-430 승인 뒤 "미달(사용자 수용)", C15는 "해당 없음". C13·C14는 메인 세션이 확인해 충족(2026-12-25). 측정 후 Railway 사용량(사용자, 측정 전 $0.16). 확인 대기 DEC-333~347·351~358·360·361·370~375·381·382·388·392~403·405~408·430
- 증거: `docs/evidence/T53/` (맥미니, Git 제외)
- 다음 단계: 사용자가 방향 1(미달 기록 뒤 진행)을 고름(2026-12-26 "1번으로 진행하자"). DEC-430 승인 확인 → T53 `done` → PR #47 병합은 따로 승인 → T54(실행 동의 따로)
- 2026-12-31: T40 구현 2 완료(wf_55336a15-090, 통합 확인은 메모리 상한을 걸어 메인 세션이 마무리) → STOPPED_DEC, DEC-454 기록(확인 대기). 평가 전.
- 2026-12-31: T40 라운드 3 PARTIAL(C15~C20과 다시 판정한 조건 모두 PASS, C14만 남음, 누적 FAIL 1). 예외 문장 8곳을 지우고 T54 X4를 종료로 표시.
- 2026-12-31: T40 라운드 4 FAIL(C14 ② 문장 4곳, 누적 FAIL 2) → 문장 수정, 재판정 전.
- 2026-12-31: T40 라운드 5 C14 PASS → 전체 PASS, T40 `done`. 푸시·PR·병합은 별도 승인.
- 2026-12-31: 사용자 지시로 `feat/t40-reopen` 푸시, PR #51 생성(미리보기 배포 시작). 병합은 별도 승인.
- 2026-12-31: 사용자 지시로 PR #51 병합(8fb131e, merge commit)과 운영 배포. 병합 전 미리보기 서버 200 확인. 배포 뒤 운영 화면 파일이 미리보기와 같은 새 버전, `/api/health` 200, 로그인 없는 문서 API 401 확인. 운영에서 PDF 읽기 시험은 하지 않음.
- 2026-12-31: T42 착수(DEC-279·455 승인, 사용자 실행 동의). 역할을 하나씩 차례로 부른다.
- 2026-12-31: T42 구현 1 도중 세션 종료(사용자). 서버 몫 끝남, 화면 몫은 미완성 상태로 커밋, 평가 전.
- 2027-01-01: T42 구현 1을 맥미니에서 재개(사용자 동의). generator-frontend에 남은 몫과 통합 확인을 맡김.
- 2027-01-01: T42 구현 1 완료(Generator 확인: 전체 e2e 379 통과·6 실패 → T53 단언 수정 뒤 그 파일 10 통과). DEC-456~467 확인 대기, HARNESS §8 명령과 DEPLOY.md 해제 절차 추가. 평가 전.
- 2027-01-01: T42 라운드 1 PARTIAL(FAIL 0, 전체 e2e 385 통과). C3·C13(PO)과 C10 배포본 몫만 남음. ARCHITECTURE §5 캐시 문단, DEC-457·458·460·461·467 보충.
