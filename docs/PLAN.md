# PLAN

근거: [PRD.md](../PRD.md) v1.2. **WIP=1**: 한 번에 `in_progress`는 하나뿐이다. 작업이 완료 조건을 모두 만족하기 전에는 다음으로 넘어가지 않는다.
상태는 `PROGRESS.md`가 정본이다. 시각은 PRD §10의 12/9 KST 일정에 맞춘 목표이며, 약속이 아니다.

PRD 일정 기준점: 14:10 입출력 예시 합의 · 14:35 파서 판단 · 15:30 실제 PDF 첫 통합 · 16:15 세 목표 점검 · 17:00 기능 동결 · 17:30 시연·인계.

## 1. 선행 조건 확인 (현재 상태)

| 항목 | 상태 | 비고 |
|---|---|---|
| [PRD.md](../PRD.md) | 있음 | 요구사항 기준. 원본 보관본 `docs/PRD.pdf`와 `flow_reader.pdf`는 바이트 동일(DEC-112) |
| 11쪽 2단 예제 PDF (텍스트층) | 있음 (2026-12-09 T01) | `samples/sample-11p.pdf`, 자체 제작 가상 본문 |
| 독립 정답표 | 있음 (2026-12-09 T01) | `samples/sample-11p.answer.json`, 원고에서 생성, 파서 실행 전 |
| Docling 2.157.0 | 설치됨 (`backend/.venv`, T02) | 모델 캐시 포함. PyMuPDF는 보류(D-002). pytest·FastAPI·reportlab·pypdfium2·playwright(Python) 설치됨 / Playwright 브라우저·Node 의존성은 미구축(T03) |

PRD 7쪽의 튜링 테스트 슬라이드, 11쪽의 "강변의 아침"은 **화면 삽화**이며 검증용 샘플이 아니다 (PRD §8, FR-002 "예시 데이터로 그린 화면은 통과 증거에서 제외").

## 2. 작업 순서

작업 목차다(DEC-255). 작업마다 제목·`- 요약:`·`- 선행:`(있는 작업만)·`- 연결:`·`- 지시서:`만 둔다. **범위와 완료 조건의 정본은 지시서 `docs/tasks/<ID>.md`**이고, 순서(이 절 안의 위치)·선행·연결 ID는 이 목차가 정본이다. 상태는 `PROGRESS.md`가 정본이다. T34 전 이 절의 작업 정의 원문은 각 지시서의 `## PLAN 원문 (T34 이관, …)` 절에 그대로 있다.
각 작업의 "연결"은 `QUALITY.md`의 검증 ID다. Must 9개는 모두 최소 한 작업과 한 검증에 연결된다. `- 선행:` 줄은 작업 지도(`docs/taskmap.html`)의 선행 연결선 근거이며, 이 줄이 없는 작업은 이 절의 순서상 바로 앞 작업을 선행으로 그린다(DEC-134). 새 작업은 Planner가 목차 항목과 지시서를 같은 갱신에서 만들고, 지시서 없는 작업은 착수하지 않는다.

### T01 · 예제 PDF와 독립 정답표 확보
- 요약: 텍스트층이 있는 11쪽 2단 샘플 PDF를 두고, 파서를 실행하기 전에 사람이 독립 정답표를 작성한다.
- 연결: Q-FR002-1, Q-FR003-1, Q-FR001-1 (정답표 의존 전부)
- 지시서: [docs/tasks/T01.md](tasks/T01.md)

### T02 · 실험 환경 설치와 스파이크 S1 (Docling 쪽 범위 검증)
- 요약: Docling을 설치하고 샘플 PDF로 전체·5쪽 구간 변환, 읽기 순서·그림·캡션, 처리 쪽수를 검증해 파서를 정한다.
- 연결: Q-FR003-2, Q-FR002-1, Q-NF-SEC-1(로그)
- 지시서: [docs/tasks/T02.md](tasks/T02.md)

### T03 · 프로젝트 스캐폴드와 최소 하네스
- 요약: FastAPI·Vite React·Playwright 골격과 health API, 빈 화면, 러너별 스모크 테스트를 만든다.
- 연결: 없음(인프라). Q-NF-COMPAT-1의 실행 기반.
- 지시서: [docs/tasks/T03.md](tasks/T03.md)

### T04 · 문서 열기 API와 변환 로그
- 요약: 문서 업로드 API(저장·쪽수·식별자·오류 코드)와 open 이벤트 변환 로그·로그 조회 API를 만든다.
- 연결: Q-FR001-1, Q-FR001-3(서버측), Q-FR003-2
- 지시서: [docs/tasks/T04.md](tasks/T04.md)

### T04a · e2e 하네스 서버 정상 종료
- 요약: e2e 하네스가 백엔드를 정상 종료하고 프런트 dev 서버를 남기지 않도록 고친다. 앱 코드 변경은 없다.
- 연결: Q-NF-OPS-1(재구동·정리)의 기반. 새 검증 ID 없음.
- 지시서: [docs/tasks/T04a.md](tasks/T04a.md)

### T05 · 구간 변환 API와 세션 캐시
- 요약: 파서 어댑터, 구간 변환 API, 세션 캐시·동시 요청 합치기·실패 비캐시, 자산 API, parse·cache_hit 로그를 만든다.
- 연결: Q-FR002-1, Q-FR003-1~4
- 지시서: [docs/tasks/T05.md](tasks/T05.md)

### T06 · 앱 셸·i18n·테마·설정 저장소
- 요약: 화면 틀, ko/en 사전, 기기 추종·수동 테마, 다섯 설정의 독립 저장소(저장 불가 폴백)를 만든다.
- 연결: Q-UI001-1~2, Q-UI002-1~2
- 지시서: [docs/tasks/T06.md](tasks/T06.md)

### T07 · 문서 열기 화면과 첫 구간 한 열 읽기
- 요약: 파일 선택부터 업로드·총 쪽수·1–5쪽 요청·한 열 렌더와 상태·오류 안내까지 클라이언트 흐름을 만든다.
- 연결: Q-FR001-1, Q-FR001-3, Q-FR002-2, Q-FR002-3
- 지시서: [docs/tasks/T07.md](tasks/T07.md)

### T08 · 원본 쪽 보기와 왕복
- 요약: PDF.js로 로컬 파일의 해당 쪽을 보이고 확대하며, 읽기로 돌아가면 같은 블록으로 복귀한다.
- 연결: Q-FR001-2, Q-FR002-4, Q-UI-CACHE-1
- 지시서: [docs/tasks/T08.md](tasks/T08.md)

### T08a · 원본 보기 쪽 이동
- 요약: 원본 보기에 이전·다음 쪽 이동을 더한다. 읽기 화면의 원본 진입 버튼은 현행을 유지한다.
- 연결: Q-FR001-2, Q-FR002-4, Q-UI-CACHE-1
- 지시서: [docs/tasks/T08a.md](tasks/T08a.md)

### T09 · 다음 구간 요청과 되읽기
- 요약: 다음 구간 읽기, 읽은 위치·준비 범위 표시, 앞 구간 복귀 시 캐시 재사용을 만든다.
- 연결: Q-FR003-1~4
- 지시서: [docs/tasks/T09.md](tasks/T09.md)

### T10 · 문단 북마크
- 요약: 문단 단위 북마크 추가·해제, 현재 PDF 목록, 이동(캐시 우선), 문서별 저장을 만든다.
- 연결: Q-FR004-1~3
- 지시서: [docs/tasks/T10.md](tasks/T10.md)

### T11a · 구간 변환 대기 표시
- 요약: 퍼센트 없는 불확정 대기 막대를 글자와 함께 문서 열기와 모든 구간 요청에 쓴다.
- 연결: Q-NF-A11Y-1, Q-UI-CACHE-1(회귀), Q-FR003-1~4(회귀)
- 지시서: [docs/tasks/T11a.md](tasks/T11a.md)

### T11 · 읽기 설정 3종
- 요약: 글꼴·글자 크기 16~24px·줄 간격 1.4~2.0 설정과 기본값 복원, 읽던 블록 앵커 유지를 만든다.
- 연결: Q-UI003-1~2, Q-UI004-1~2, Q-UI005-1~2
- 지시서: [docs/tasks/T11.md](tasks/T11.md)

### T12 · 통합 QA
- 요약: QUALITY 전체 항목을 실제 샘플로 실행하고 비기능·새 세션 시나리오와 360px·실기기 결과를 기록한다.
- 연결: 전체
- 지시서: [docs/tasks/T12.md](tasks/T12.md)

### T14 · 화면 시안 스타일 적용
- 요약: PRD 시안의 색·글꼴·카드·아이콘 모양을 스타일로만 입힌다. 동작·API·키 의미는 바꾸지 않는다.
- 연결: Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1 (신규), 회귀 Q-UI001-1·Q-UI002-1·Q-UI005-2·Q-UI-CACHE-1·Q-NF-A11Y-1·Q-NF-COMPAT-1·Q-FR002-2
- 지시서: [docs/tasks/T14.md](tasks/T14.md)

### T13 · 기능 동결·시연 인계
- 요약: 시연 환경 재실행 확인, 2분 시연 리허설 절차, 재현 명령·로그·커밋 목록을 기록한다.
- 연결: Q-NF-OPS-1
- 지시서: [docs/tasks/T13.md](tasks/T13.md)

### T15 · 원본 진입 쪽 단위 정리와 북마크 토글 정리
- 요약: 블록마다 붙던 원본 보기 버튼을 쪽당 하나로 줄이고 북마크 토글을 정리한다.
- 연결: Q-UI-PAGEENTRY-1, Q-UI-BMCOMPACT-1 (신규), 회귀 Q-FR001-2, Q-FR002-4(T15 해석 주석), Q-FR004-1~3, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-UI-STICKY-1, Q-UI-CONTRAST-1
- 지시서: [docs/tasks/T15.md](tasks/T15.md)

### T16 · 대기 표시 동작 줄이기 보정과 선택 북마크
- 요약: reduced-motion 대기 표시를 보정하고, 본문 선택 기반 북마크 막대로 바꾼다.
- 연결: Q-UI-A11Y-MOTION-1, Q-UI-SELBM-1 (신규), 회귀 Q-NF-A11Y-1, Q-FR003-1~4, Q-FR004-1~3(T16 해석 주석), Q-UI-CACHE-1, Q-UI005-2, Q-UI-STICKY-1, Q-UI-CONTRAST-1, Q-UI-DESIGN-1. Q-UI-BMCOMPACT-1(T15 문단 토글)은 T16이 대체한다.
- 지시서: [docs/tasks/T16.md](tasks/T16.md)

### T17 · 체험 공유 준비
- 요약: 터널로 임시 주소를 열어 체험 행사를 준비한다: 삭제 안내 문구, 업로드 30MB 상한, 터널 호스트 허용, 행사 절차.
- 연결: Q-UI-NOTICE-1, Q-NF-UPLOAD-1, Q-NF-TUNNEL-1, Q-NF-EVENT-1 (신규), 회귀 Q-FR001-1~3, Q-NF-SEC-1, Q-NF-A11Y-1, Q-UI005-2, Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-NF-OPS-1 + R3 보완 Q-FR001-2, Q-FR002-4, Q-UI-CACHE-1, Q-UI-SELBM-1, Q-FR004-1~3, Q-UI-STICKY-1
- 지시서: [docs/tasks/T17.md](tasks/T17.md)

### T18 · 시작 점검과 작업 인계 정리
- 요약: macOS·WSL2 공통 읽기 전용 `./init.sh --check`, 사람 확인 대기·재개 규칙 보완, 현재 인계 형식 정리, Q-NF-HANDOFF-1의 T17 기록 대조(DEC-257)를 다룬다.
- 연결: Q-NF-STARTCHECK-1, Q-NF-HUMAN-WAIT-1, Q-NF-HANDOFF-1 (개발 운영)
- 지시서: [docs/tasks/T18.md](tasks/T18.md)

### T20 · Claude Code 단일 실행기 하네스
- 요약: 메인 세션 Orchestrator, 전문 6역할, task-pipeline workflow로 개발 하네스를 옮긴다(제품과 독립).
- 선행: 없음 (DEC-116 전환으로 T17 `blocked` 중 진행한 독립 작업)
- 연결: Q-NF-HUMAN-WAIT-1, Q-NF-HANDOFF-1(기존 운영 규칙 회귀). 실행기 자체는 지시서의 T20 전용 검사로 판정하며 제품 인수 결과를 바꾸지 않는다.
- 지시서: [docs/tasks/T20.md](tasks/T20.md)

### T21 · 디자인 문서 구조·CLAUDE.md 얇은 층·작업 지도
- 요약: docs/design 구조와 디자인 라운드, 얇은 CLAUDE.md, PLAN·PROGRESS 기반 작업 지도를 만든다.
- 선행: T20
- 연결: 지시서의 T21 전용 검사(A·B·C)로 판정한다. 회귀 Q-NF-HANDOFF-1(인계·단일 기록 책임), Q-NF-HUMAN-WAIT-1(디자인 검토를 사람 확인으로 남기는 규칙과의 정합). 제품 인수 결과를 바꾸지 않는다.
- 지시서: [docs/tasks/T21.md](tasks/T21.md)

### T25 · R2-003 Railway 배포·공유 비밀번호·서버 임시 보관
- 요약: Dockerfile 하나로 Railway 서비스 1개에 배포하고 공유 비밀번호와 30분 임시 보관을 넣는다.
- 선행: T21
- 연결: R2-003 (근거: PRD-R2 R2-003 · SPEC §12). Q-UI-NOTICE-1(문구 갱신), Q-NF-SEC-1, Q-NF-UPLOAD-1, Q-NF-PERF-1, Q-NF-OPS-1, Q-FR001-1, Q-FR002-1, Q-FR003-1~3(배포본 첫 구간·재요청) + 신규 초안 Q-R2-DEPLOY-1, Q-R2-AUTH-1, Q-R2-RETENTION-1(메인 세션이 QUALITY에 추가)
- 지시서: [docs/tasks/T25.md](tasks/T25.md)

### T22 · DR-03 1단계: 슬림 머리글 팝오버·문서 열기 균형
- 요약: DR-03 1단계로 52px 머리글 팝오버와 문서 열기 화면의 수직 균형 배치를 적용한다.
- 선행: T25
- 연결: R2-004, R2-005 (근거: PRD-R2 R2-004·R2-005 · SPEC §12). Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1 (DEC-141 해석), 회귀 Q-UI001-1·2, Q-UI002-1·2, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-NF-COMPAT-1, Q-UI-NOTICE-1, Q-NF-UPLOAD-1(브라우저 부분), Q-FR001-1·3
- 지시서: [docs/tasks/T22.md](tasks/T22.md)

### T23 · DR-03 2단계: 몰입형 읽기·하단 독·바텀시트
- 요약: DR-03 2단계로 몰입형 읽기, 하단 통합 독, 바텀시트 3종, 토스트, 본문 리듬을 적용한다.
- 선행: T22
- 연결: R2-006 (근거: PRD-R2 R2-006 · SPEC §12). Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-NF-COMPAT-1 (DEC-141 해석), 회귀 Q-UI-SELBM-1, Q-FR003-1~4, Q-FR004-1~3, Q-UI-PAGEENTRY-1, Q-UI003-1·2, Q-UI004-1·2, Q-UI005-1, Q-UI-INDEP-1, Q-UI-A11Y-MOTION-1
- 지시서: [docs/tasks/T23.md](tasks/T23.md)

### T24 · DR-03 3단계: 원본 보기 상단 1줄·플로팅 필
- 요약: DR-03 3단계로 원본 보기를 상단 1줄과 하단 플로팅 필, 캔버스 탭 토글로 바꾼다.
- 선행: T23
- 연결: R2-007 (근거: PRD-R2 R2-007 · SPEC §12). Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-NF-COMPAT-1, Q-UI-CACHE-1, Q-NF-A11Y-1, 회귀 Q-FR001-2, Q-FR002-4, Q-UI-PAGEENTRY-1, Q-UI001-2, Q-UI002-2(DEC-152 해석)
- 지시서: [docs/tasks/T24.md](tasks/T24.md)

### T29 · DR-04: 원본 세로 가운데·상태 알림·미니 배지
- 요약: DR-04로 원본 세로 가운데 정렬, 문서 없는 원본 화면, 상태 알림 시각 숨김, 미니 배지 경량 칩을 적용한다.
- 선행: T24
- 연결: R2-006, R2-007 후속 마감 (근거: PRD-R2 R2-006·R2-007 · SPEC §12 · DR-04). Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-NF-A11Y-1, Q-NF-COMPAT-1, 회귀 Q-UI-STICKY-1, Q-FR001-2, Q-FR002-4, Q-UI-PAGEENTRY-1, Q-UI-CACHE-1
- 지시서: [docs/tasks/T29.md](tasks/T29.md)

### T30 · DR-05: 문서 열기 다듬기·본문 그림 라이트박스
- 요약: DR-05로 문서 열기 화면을 다듬고 본문 그림 가운데 정렬과 라이트박스(앨범 뷰)를 만든다.
- 선행: T29
- 연결: R2-005(DR-05 보완), R2-011 (근거: PRD-R2 R2-005·R2-011 · SPEC §12 · DR-05). Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-NF-COMPAT-1 + 신규 초안 Q-R2-LIGHTBOX-1(메인 세션이 QUALITY에 추가), 회귀 Q-UI-SELBM-1, Q-FR001-1·2·3, Q-FR002-3·4, Q-UI-PAGEENTRY-1, Q-UI-STICKY-1, Q-UI-NOTICE-1, Q-NF-UPLOAD-1(브라우저 부분)
- 지시서: [docs/tasks/T30.md](tasks/T30.md)

### T31 · DR-06: 구간 패널 남은 쪽 한 줄 요약
- 요약: DR-06으로 구간 패널의 요청 대기 목록을 남은 쪽 한 줄 요약으로 줄인다.
- 선행: T30
- 연결: R2-006(DR-06 추가), FR-003(PRD Step 3 표시) (근거: PRD-R2 R2-006 · SPEC §12 · DR-06). Q-FR003-1~4(PW 표시 부분, DEC-212 해석), Q-NF-A11Y-1, Q-UI005-2, Q-UI-CACHE-1, Q-UI-CONTRAST-1, Q-NF-COMPAT-1, 회귀 Q-UI002-1, Q-FR004-3, Q-UI-DESIGN-1
- 지시서: [docs/tasks/T31.md](tasks/T31.md)

### T26 · R2-002 이전 PDF 다시 열기
- 요약: PDF와 준비된 구간을 브라우저 IndexedDB에 저장하고 목록에서 다시 열거나 지운다.
- 선행: T31
- 연결: R2-002 (근거: PRD-R2 R2-002 · SPEC §12). Q-FR003-3(재변환 0 확장), Q-FR004-2·3, Q-NF-DATA-1(파서 버전 분리), Q-FR001-2(저장 PDF로 원본), Q-NF-A11Y-1, Q-NF-COMPAT-1 + 신규 초안 Q-R2-LIB-1·2·3
- 지시서: [docs/tasks/T26.md](tasks/T26.md)

### T32 · R2-012 홈 화면 웹앱
- 요약: 웹 앱 매니페스트·아이콘·standalone 표시와 저장소 분리 안내로 홈 화면 웹앱을 지원한다.
- 선행: T26
- 연결: R2-012 (근거: PRD-R2 R2-012 · SPEC §12). Q-UI-NOTICE-1, Q-R2-AUTH-1, Q-UI-CACHE-1, Q-UI001-1·2(테마 색), Q-UI002-1(안내 언어), Q-NF-A11Y-1, Q-NF-COMPAT-1, Q-NF-SEC-1(정적 공개 범위) 회귀 + 신규 초안 Q-R2-PWA-1·2·3
- 지시서: [docs/tasks/T32.md](tasks/T32.md)

### T27 · R2-001 본문 검색·R2-008 순서 무관 구간 로드
- 요약: 준비 구간 정확 검색과 미준비 구간 텍스트층 미리보기, 5쪽 창을 순서와 무관하게 요청하는 구간 로드를 만든다.
- 선행: T32
- 연결: R2-001, R2-008 (근거: PRD-R2 R2-001·R2-008 · SPEC §12). Q-FR003-1~4, Q-FR004-3, Q-NF-SCALE-1, Q-NF-A11Y-1, Q-UI005-2, Q-NF-COMPAT-1 + 신규 초안 Q-R2-SEARCH-1·2, Q-R2-SEG-1
- 지시서: [docs/tasks/T27.md](tasks/T27.md)

### T33 · R2-012 보완: 정적 화면 캐시 헤더
- 요약: 배포 뒤 홈 화면 앱이 옛 화면을 쓰지 않도록 정적 파일에 Cache-Control을 붙인다.
- 선행: T27
- 연결: R2-012 보완(새 R2 ID 없음, DEC-235) (근거: PRD-R2 R2-012 · SPEC §12). Q-R2-PWA-1, Q-R2-DEPLOY-1, Q-R2-AUTH-1, Q-NF-SEC-1 회귀 + 신규 초안 Q-R2-PWA-4
- 지시서: [docs/tasks/T33.md](tasks/T33.md)

### T28 · R2 배포본 최종 인수
- 요약: 운영 배포본에서 R2-001~008과 Must 9개 회귀를 실제 파서·브라우저·정답표로 판정하고 실기기는 사람 확인으로 분리한다.
- 선행: T33
- 연결: R2-001~008 전체 (근거: PRD-R2 R2-001~008 · SPEC §12). Must 9개 Q-FR001~004·Q-UI001~005 전체 회귀, Q-UI-CACHE-1, Q-UI-INDEP-1, Q-NF-PERF-1, Q-NF-SEC-1, Q-NF-COMPAT-1, Q-NF-OPS-1 + 신규 초안 Q-R2-ACCEPT-1
- 지시서: [docs/tasks/T28.md](tasks/T28.md)

### T34 · PLAN 목차화(PLAN·지시서 이중 정의 정리)
- 요약: PLAN을 작업 목차(제목·요약·선행·연결·지시서 링크)로 줄이고 작업별 범위·통과 기준의 정본을 지시서로 모으며, 기존 PLAN 원문은 지시서에 글자 그대로 옮긴다. 제품 코드 변경 0.
- 선행: 없음 (제품과 독립인 개발 운영, T28 `done` 뒤 사용자 결정 2026-12-14, DEC-255)
- 연결: 개발 운영(PRD 외). 지시서의 T34 전용 검사 K1~K14로 판정. 회귀 Q-NF-HANDOFF-1, Q-NF-HUMAN-WAIT-1. 제품 인수 결과를 바꾸지 않는다.
- 지시서: [docs/tasks/T34.md](tasks/T34.md)

### R3 (3차, PRD3) 작업 안내
근거는 [PRD3](product/PRD3.md) R3-001~013과 SPEC §13, 분할은 DEC-272. **2026-12-23 범위 재조정(PRD3 §11, DEC-376·377·380)으로 순서를 다시 정했다(DEC-381, 승인 2026-12-31)**: T53(R3-012) → T54(R3-013) → T40(R3-003) → T42(R3-004) → T44(R3-007) → T55(DR-08, DEC-410·417) → T45(G2 판정) → T51(G5). T39(G1 마감 기록)는 T45 전에 끝낸다. 보류: T41(R3-005)·T46(R3-006)은 DEC-380, T43(R3-002)·T47(R3-008)은 DEC-376이며 착수하지 않는다. "연결"의 K는 PRD3 §6·§11.2 인수 기준이고, `Q-R3` 접두 ID는 지시서가 제안해 QUALITY §3b에 옮긴 검증 ID다. T39~T51 지시서는 끝의 `## 갱신 (2026-12-23, Planner)` 절이 정본이다. T53·T54·T40은 화면 변경이 없다. T42·T44는 디자인 라운드 DR-07(승인 DEC-409), T55는 DR-08(승인 DEC-410)을 구현한다. T53·T54의 착수 조건이던 DEC-378은 승인됐다. P2(T48~T50)는 사용자의 별도 착수 승인 뒤에만 시작한다.

### T35 · R3 시험 PDF 세트와 사전 정답
- 요약: 파서를 실행하기 전에 한국어 3·영어 3개 이상의 자체 제작 두 단 기술 PDF와 원고에서만 만든 정답·정규화 규칙을 고정한다(5쪽 구간 12개 이상, 회전·쪽 크기 차이 포함).
- 선행: 없음 (R3 첫 작업. G0 결정 DEC-263~271 승인 2026-12-16 뒤)
- 연결: R3-001·002 (PRD3 K2·K3 입력, DEC-270·275) + 신규 초안 Q-R3-TESTSET-1
- 지시서: [docs/tasks/T35.md](tasks/T35.md)

### T36 · G1-A 벤치 하네스와 모델 없는 WASM 경로 품질 대조
- 요약: 제품과 분리한 벤치 하네스를 만들고 모델 없는 브라우저 WASM 변환과 서버 Docling을 같은 입력·정답으로 전수 대조해 품질·구간 처리·그림 출처·전송량·재현 기록을 남긴다.
- 선행: T35
- 연결: R3-001 (PRD3 K1~K4, K8·K9, DEC-274) + 신규 초안 Q-R3-G1-QUALITY-1
- 지시서: [docs/tasks/T36.md](tasks/T36.md)

### T37 · G1-B 선택 모델 경로(Heron INT8 CPU·FP32 WebGPU) 품질과 실행 확인
- 요약: 벤치 하네스에 Heron INT8 CPU와 FP32 WebGPU 경로를 붙여 실행 가능한 환경에서 모델 로드·실행과 품질을 같은 정답으로 기록한다. 모델은 버튼을 눌러야 받는다.
- 선행: T36
- 연결: R3-001 (PRD3 K1~K4, K6 WebGPU, K8·K9, K10 준비, DEC-273) + Q-R3-G1-QUALITY-1
- 지시서: [docs/tasks/T37.md](tasks/T37.md)

### T52 · G1-B2 기기 경로 어댑터 캡션 누락 수정·재채점·남은 미달 진단
- 요약: 벤치 어댑터가 그림 자식 캡션을 내지 않던 결함을 고치고, 맥미니에서 모델 없는 경로·INT8 CPU·FP32 WebGPU를 다시 돌려 채점·비교표를 갱신하며, 영어 순서쌍·그림 비율·생성 의심 미달의 원인을 분류해 T39 입력으로 남긴다.
- 선행: T37
- 연결: R3-001 (PRD3 K1·K2·K4, K9, DEC-266·274·275, DEC-320~323) + Q-R3-G1-QUALITY-1
- 지시서: [docs/tasks/T52.md](tasks/T52.md)

### T38 · G1-C 실기기 성능·안정성 실측 (기기 경로·Railway)
- 요약: iPhone 18 Pro Max(Safari·홈 화면 웹앱)의 기기 경로와 Safari의 Railway 경로의 시간·지속 실행·전송량을 15분 이하 회차로 재고 성공 지표와 대조한 원자료를 남긴다. 데스크톱·모델 없는 경로·웹앱 Railway는 미수행으로 기록한다.
- 선행: T52 (T52 어댑터로 잰다, DEC-320)
- 연결: R3-001 (PRD3 K5~K8, DEC-266·269·271·274·362~369) + 신규 초안 Q-R3-G1-PERF-1
- 지시서: [docs/tasks/T38.md](tasks/T38.md)

### T39 · G1-D G1 마감 기록 (비교표·실패 분석·재현 자료)
- 요약: 새 측정 없이 G1 원자료로 경로별 비교표, 실패 분석, 재현 자료 위치, 기기 내 변환 지원 조합 0의 근거를 한 보고서로 모아 G1을 닫는다. 판정은 DEC-376·379·380을 인용한다.
- 선행: T38
- 연결: R3-001 (PRD3 K10·K11, DEC-266·376·379·382) + Q-R3-G1-REPORT-1(문장 갱신). Q-R3-DEPEND-1은 미적용(DEC-380·382)
- 지시서: [docs/tasks/T39.md](tasks/T39.md)

### T53 · R3-012 앱을 열 때 서버·변환기 미리 준비 (미리 깨우기)
- 요약: 앱을 열면(인증 직후) 문서 전송·변환 없이 서버를 깨워 변환기를 미리 올리고, 준비 중 요청은 이어서 처리하며 깨우는 중의 일시 오류는 다시 시도한다. 화면 변경은 없다.
- 선행: 없음 (DEC-378 확정이 착수 조건, DEC-381)
- 연결: R3-012 (PRD3 K42~K44, K43 표시 문장은 T44, DEC-269·376·378·383·384) + 신규 초안 Q-R3-WARM-1·2, 회귀 Q-FR001-1·3, Q-FR003-2, Q-R2-AUTH-1, Q-NF-SEC-1
- 지시서: [docs/tasks/T53.md](tasks/T53.md)

### T54 · R3-013 다음 한 구간 서버 미리 준비
- 요약: 현재 구간을 정한 비율만큼 읽으면 화면이 켜져 있는 동안 바로 다음 한 구간만 서버에서 미리 변환해 두고, 변환 로그에 요청 출처를 남긴다. 사용자 요청이 먼저이고 화면 변경은 없다.
- 선행: T53 (DEC-378 확정이 착수 조건)
- 연결: R3-013, FR-003·R2-008 변경 (PRD3 K45~K47, DEC-269·377·378·385·386·431) + Q-R3-PREFETCH-1(재정의)·신규 초안 Q-R3-PREFETCH-2, Q-FR003-1 문장 변경, 회귀 Q-FR003-1~4, Q-R2-SEG-1, Q-R2-RETENTION-1, Q-NF-SEC-1
- 지시서: [docs/tasks/T54.md](tasks/T54.md)

### T40 · R3-003 저장 구간 재사용 (서버 요청 없는 다시 열기)
- 요약: 저장 문서는 첫 구간이 없어도 서버 요청 없이 다시 열고, 구간과 그림을 모두 저장한 뒤에만 저장 목록에 준비됨으로 표시한다. 화면에 있는 구간을 다시 누르면 서버는 저장된 결과만 확인하고 다시 변환하지 않는다. 엔진별 저장 구조 이전과 화면 변경은 없다.
- 선행: T54
- 연결: R3-003, FR-003 (PRD3 K12~K15, DEC-267·388·445·450) + 신규 초안 Q-R3-STORE-1, Q-R3-REUSE-1, 회귀 Q-R2-LIB-1~3, Q-FR003-3, Q-FR004-1~3, Q-NF-DATA-1, Q-R2-SEARCH-1·2, Q-R2-SEG-1, Q-R2-RETENTION-1, Q-R3-PREFETCH-1·2
- 지시서: [docs/tasks/T40.md](tasks/T40.md)

### T41 · R3-005 처리 방식 선택·전송 동의·자동 업로드 제거 (보류 DEC-380)
- 요약: 보류(DEC-380), 착수하지 않음. 새 PDF를 서버 전송 없이 열고 사용자가 전송 범위에 동의·인증해야 서버를 쓰게 하는 작업이었다. 되살리려면 새 결정과 지시서 갱신이 먼저다.
- 선행: 없음 (보류 DEC-380, 착수하지 않음)
- 연결: R3-005 보류 (PRD3 K20~K23 미적용). 초안 Q-R3-CONSENT-1, Q-R3-NOSEND-1은 보류
- 지시서: [docs/tasks/T41.md](tasks/T41.md)

### T42 · R3-004 저장 구간 오프라인 읽기 (서비스 워커·자산 준비)
- 요약: 서비스 워커로 앱·PDF.js 자산을 준비해 앱을 닫고 비행기 모드에서 다시 열어도 저장 문서를 읽게 하고, 오프라인에서는 새 변환이 안 됨을 알리며 인증·문서 API 응답은 캐시에서 뺀다.
- 선행: T40 (DR-07은 승인됨, DEC-409)
- 연결: R3-004 (PRD3 K16·K18·K19, K32, DEC-279·389·409·411·414·416) + 신규 초안 Q-R3-OFFLINE-1·2, 회귀 Q-R2-PWA-1~4, Q-R2-AUTH-1, Q-UI-CACHE-1, Q-R3-WARM-1, Q-R3-PREFETCH-1
- 지시서: [docs/tasks/T42.md](tasks/T42.md)

### T43 · R3-002 기기 내 구간 변환 (보류 DEC-376)
- 요약: 보류(DEC-376), 착수하지 않음. 검증된 환경에서 요청 구간을 기기에서 변환하는 작업이었다. G1 지원 조합이 0이다. 되살리려면 실측과 새 결정, 지시서 갱신이 먼저다.
- 선행: 없음 (보류 DEC-376, 착수하지 않음)
- 연결: R3-002 보류 (PRD3 K1~K9·K17 미적용). 초안 Q-R3-LOCAL-1·2는 보류
- 지시서: [docs/tasks/T43.md](tasks/T43.md)

### T44 · R3-007 전송·보관 안내와 준비 범위·준비 상태 알림
- 요약: 작은 화면 첫 화면에서 파일 선택과 실제 전송·보관 안내를 함께 보이고, 다시 연 문서의 불연속 준비 범위와 서버 준비 상태를 글자와 보조기기 알림으로 알린다. 다음 구간 미리 준비는 표시하지 않는다.
- 선행: T42 (DR-07은 승인됨, DEC-409)
- 연결: R3-007 (PRD3 K29~K32, K13·K14 안내 문구, K43 표시 문장, DEC-387·389·409·412·413·415·416) + 신규 초안 Q-R3-NOTICE-1, Q-R3-RANGE-1, 회귀 Q-UI-NOTICE-1, Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI005-2, Q-NF-A11Y-1, Q-FR003-1~4(표시)
- 지시서: [docs/tasks/T44.md](tasks/T44.md)

### T55 · DR-08 한 열 읽기 쪽 구분선 정리 (쪽 머리 원본 버튼 제거)
- 요약: 쪽마다 있던 원본 버튼을 없애고 얇은 선과 가운데 쪽 번호만 남긴다. 원본 보기는 하단 독, 그림 출처, 텍스트층 없는 쪽 안내로 들어가며, 쓰지 않게 된 복귀 코드와 기존 테스트를 함께 정리한다.
- 선행: T44
- 연결: FR-001·FR-002 (DR-08, DEC-093·410·417) + Q-FR002-4·Q-UI-PAGEENTRY-1 문장 변경, 회귀 Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-CACHE-1, Q-UI-STICKY-1, Q-UI-SELBM-1, Q-UI005-2, Q-NF-A11Y-1, Q-FR001-2, Q-FR002-1·3
- 지시서: [docs/tasks/T55.md](tasks/T55.md)

### T45 · G2 핵심 기능 통합 판정
- 요약: T53·T54·T40·T42·T44·T55를 합친 같은 커밋에서 저장 구간 재사용·오프라인 읽기·안내·미리 깨우기·미리 준비를 판정하고, 실기기 통합 확인 뒤 PO가 G2 통과를 결정한다.
- 선행: T55, T39
- 연결: R3-003·004·007·012·013 (PRD3 K12~K16·K18·K19, K29~K34, K42~K47) + 신규 초안 Q-R3-G2-1, Must 9개·R2 회귀. Q-R3-DEPEND-1은 미적용
- 지시서: [docs/tasks/T45.md](tasks/T45.md)

### T46 · R3-006 요청 구간만 전송·서버 무보관 (G3, 보류 DEC-380)
- 요약: 보류(DEC-380), 착수하지 않음. 요청 구간만 담은 부분 PDF를 보내고 서버가 흔적을 정리하는 작업이었다. G3은 진행하지 않는다. 되살리려면 새 결정과 지시서 갱신이 먼저다.
- 선행: 없음 (보류 DEC-380, 착수하지 않음)
- 연결: R3-006 보류 (PRD3 K24~K28 미적용). 초안 Q-R3-SLICE-1, Q-R3-NORETAIN-1, Q-R3-SLICE-PERF-1은 보류
- 지시서: [docs/tasks/T46.md](tasks/T46.md)

### T47 · R3-008 기기 내 다음 구간 미리 읽기 (G4, 보류 DEC-376)
- 요약: 보류(DEC-376), 착수하지 않음. 사용자가 켰을 때 기기에서 다음 한 구간을 미리 준비하는 작업이었다. 서버에서 미리 준비하는 R3-013(T54)으로 대체됐다.
- 선행: 없음 (보류 DEC-376, 착수하지 않음)
- 연결: R3-008 보류 (PRD3 K35·K36 미적용). Q-R3-PREFETCH-1은 T54가 재정의해 이어 씀
- 지시서: [docs/tasks/T47.md](tasks/T47.md)

### T48 · R3-009 기기 내 음성 읽기 (P2, 별도 승인 후 — 보류)
- 요약: 기기 내 브라우저 음성으로 현재 문단부터 읽고 재생·속도·강조를 제공한다. 사용자의 별도 착수 승인 뒤 Planner가 지시서를 완성한다.
- 선행: T45, 사용자 착수 승인(P2)
- 연결: R3-009 (PRD3 K37·K38, K32) + 착수 시 초안 Q-R3-TTS-1
- 지시서: [docs/tasks/T48.md](tasks/T48.md)

### T49 · R3-010 TXT·기본 Markdown 기기 내 읽기 (P2, 별도 승인 후 — 보류)
- 요약: UTF-8 TXT와 기본 Markdown을 전송 없이 기기 안에서 한 열로 읽는다. 사용자의 별도 착수 승인 뒤 Planner가 지시서를 완성한다.
- 선행: T45, 사용자 착수 승인(P2)
- 연결: R3-010 (PRD3 K39·K40, K32) + 착수 시 초안 Q-R3-TEXT-1
- 지시서: [docs/tasks/T49.md](tasks/T49.md)

### T50 · R3-011 데스크톱 PDF 드래그 앤 드롭 (P2, 별도 승인 후 — 보류)
- 요약: 데스크톱 Chrome·Safari에서 PDF 한 개를 끌어다 놓으면 파일 선택과 같은 흐름을 따른다. 사용자의 별도 착수 승인 뒤 Planner가 지시서를 완성한다.
- 선행: T45, 사용자 착수 승인(P2)
- 연결: R3-011 (PRD3 K41, K32) + 착수 시 초안 Q-R3-DND-1
- 지시서: [docs/tasks/T50.md](tasks/T50.md)

### T51 · R3 최종 인수 (G5)
- 요약: 운영과 미리보기의 같은 커밋에서 3차 확정 범위와 공통 회귀를 실제 파서·브라우저·실기기로 판정하고 안내와 실제 처리를 대조해 지원 목록과 미수행 목록을 확정한다.
- 선행: T45, T48, T49, T50 (P2는 각각 `done` 또는 미착수 DEC. 보류 작업은 DEC-376·380으로 갈음, DEC-381)
- 연결: R3 확정 범위 R3-003·004·007·012·013과 채택된 P2 (PRD3 K33·K34 + 확정 범위의 K 전체) + 신규 초안 Q-R3-ACCEPT-1, Must 9개·R2 전 항목 회귀
- 지시서: [docs/tasks/T51.md](tasks/T51.md)

### 조건부 (T13 이후, 시간이 남을 때만)
- C1 TXT, C2 Markdown (PRD §9.2): PDF·북마크 검증 완료 + 17:00 기능 동결 전 필수 QA 시간이 남을 때만, TXT → Markdown 순서. 착수 시 `DECISION`에 기록하고 PLAN에 작업을 추가한다.
- EPUB·DOCX·DOC, 본문 검색, 영속 이어읽기, 오프라인, 자동 선처리, 광고·크레딧: 범위 밖. 구현하지 않는다.
- R2 예외(사용자 결정 2026-12-11, DEC-143): 본문 검색은 T27(R2-001), 브라우저 저장 재열기는 T26(R2-002), Railway 서비스 1개 배포는 T25(R2-003)로 범위에 들어온다. 오프라인·자동 선처리·OCR·계정·서버 영구 저장·EPUB·DOC은 계속 범위 밖이다. R2-009 음성 읽기·R2-010 DOCX·TXT·Markdown은 T28 뒤 시간이 남을 때만(DEC-162).
- R3 이관(PRD3 §2.2, DEC-263): R2-009 음성 읽기는 R3-009(T48), R2-010 중 TXT·Markdown은 R3-010(T49)으로 옮겨 P2(별도 착수 승인)로 둔다. DOCX는 4차 이후 후보, EPUB·DOC·OCR은 계속 범위 밖. R3에서 오프라인(저장 구간 읽기, T42)과 자동 선처리 예외가 범위에 들어온다. 자동 선처리 예외는 2026-12-23 재조정으로 R3-013(서버에서 바로 다음 한 구간, 기본 켜짐, T54, DEC-377)이며 R3-008(기기 내, T47)은 보류다. 문서 전체 선변환은 계속 범위 밖이다.

## 3. Must 요구사항 ↔ 작업 ↔ 검증 추적

| 요구사항 | 작업 | 검증 ID |
|---|---|---|
| FR-001 | T04, T07, T08 | Q-FR001-1~3 |
| FR-002 | T05, T07, T08 | Q-FR002-1~4 |
| FR-003 | T04, T05, T09, T11a | Q-FR003-1~4 |
| FR-004 | T10 | Q-FR004-1~3 |
| UI-001 | T06 | Q-UI001-1~2 |
| UI-002 | T06 | Q-UI002-1~2 |
| UI-003 | T11 | Q-UI003-1~2 |
| UI-004 | T11 | Q-UI004-1~2 |
| UI-005 | T11 | Q-UI005-1~2 |
| UI-001~005 (시각 회귀) | T14 | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1 + 기존 UI ID 회귀 |
| FR-001·FR-002 원본 진입 / FR-004 북마크 UI 정리 | T15 | Q-UI-PAGEENTRY-1, Q-UI-BMCOMPACT-1 + Q-FR001-2, Q-FR002-4, Q-FR004-1~3 회귀 |
| FR-001·FR-002 원본 진입 정리 (DR-08, DEC-410) | T55, 판정 T45 | Q-FR002-4, Q-UI-PAGEENTRY-1 (문장 변경) + Q-FR001-2, Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1 회귀 |
| FR-004 선택 북마크 / FR-003 대기 표시(동작 줄이기) | T16 | Q-UI-SELBM-1, Q-UI-A11Y-MOTION-1 + Q-FR004-1~3, Q-FR003-1~4, Q-NF-A11Y-1 회귀 |
| FR-001 업로드 한도·안내 / 체험 공유(터널) | T17 | Q-NF-UPLOAD-1, Q-UI-NOTICE-1, Q-NF-TUNNEL-1, Q-NF-EVENT-1 + Q-FR001-1~3, Q-NF-SEC-1, Q-NF-A11Y-1 회귀 |
| FR-001 원본 확대 / FR-004 선택 막대와 읽기 설정 (R3 회귀 보완) | T17 | Q-FR001-2, Q-FR002-4, Q-UI-CACHE-1, Q-UI-SELBM-1, Q-FR004-1~3, Q-UI005-2, Q-UI-STICKY-1, Q-NF-A11Y-1 회귀 |
| 비기능 | T04~T17 | Q-NF-* |
| 비기능 (개발 운영: 시작 점검·대기·인계, PRD 외) | T18 | Q-NF-STARTCHECK-1, Q-NF-HUMAN-WAIT-1, Q-NF-HANDOFF-1 |
| 개발 운영 (디자인 문서 구조·CLAUDE.md 얇은 층·작업 지도, PRD 외) | T21 | 지시서 전용 검사 + Q-NF-HANDOFF-1, Q-NF-HUMAN-WAIT-1 회귀 |
| UI-001·UI-002 머리글 팝오버 / FR-001 문서 열기 배치 (DR-03 1단계) | T22 | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1 + Q-UI001-1·2, Q-UI002-1·2, Q-UI-NOTICE-1, Q-NF-UPLOAD-1 회귀 |
| FR-002·FR-003·FR-004·UI-003~005 몰입형 읽기·독·바텀시트 (DR-03 2단계) | T23 | Q-UI-STICKY-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1 + Q-UI-SELBM-1, Q-FR003-1~4, Q-FR004-1~3 회귀 |
| FR-001 원본 보기 크롬 (DR-03 3단계) | T24 | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-NF-COMPAT-1 + Q-FR001-2, Q-FR002-4, Q-UI-PAGEENTRY-1, Q-UI001-2·Q-UI002-2(DEC-152) 회귀 |
| R2-003 상시 앱(배포·비밀번호·임시 보관 30분·안내) | T25 | Q-R2-DEPLOY-1, Q-R2-AUTH-1, Q-R2-RETENTION-1(초안) + Q-UI-NOTICE-1, Q-NF-SEC-1, Q-NF-UPLOAD-1, Q-NF-PERF-1, Q-FR002-1, Q-FR003-1~3 |
| R2-004 머리글 메뉴 · R2-005 문서 열기 정렬 | T22 | 위 T22 행과 같음 |
| R2-006 몰입형 읽기·독·바텀시트 | T23 | 위 T23 행과 같음 |
| R2-007 원본 보기 상단 1줄·플로팅 필 | T24 | 위 T24 행과 같음 |
| R2-006·R2-007 후속 마감(DR-04: 원본 세로 가운데·문서 없는 원본·상태 알림 시각 숨김·미니 배지 경량 칩) | T29 | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-NF-A11Y-1, Q-NF-COMPAT-1 + Q-UI-STICKY-1, Q-FR001-2, Q-FR002-4, Q-UI-PAGEENTRY-1, Q-UI-CACHE-1 회귀 |
| R2-005 보완(DR-05: 문서 열기 제목 시각 숨김·정보 칩·보관 안내 수납) · R2-011 본문 그림 라이트박스 | T30 | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-NF-COMPAT-1, Q-R2-LIGHTBOX-1(초안) + Q-UI-SELBM-1, Q-FR001-1~3, Q-FR002-3·4, Q-UI-PAGEENTRY-1, Q-UI-NOTICE-1 회귀 |
| R2-006 보완(DR-06: 구간 패널 요청 대기 목록 → 남은 쪽 한 줄 요약) · FR-003 Step 3 표시 | T31 | Q-FR003-1~4(표시 부분, DEC-212 해석), Q-NF-A11Y-1, Q-UI005-2, Q-UI-CACHE-1, Q-UI-CONTRAST-1, Q-NF-COMPAT-1 + Q-UI002-1, Q-FR004-3, Q-UI-DESIGN-1 회귀 |
| R2-002 이전 PDF 다시 열기 | T26 | Q-R2-LIB-1~3(초안) + Q-FR003-3, Q-FR004-2·3, Q-NF-DATA-1 |
| R2-012 홈 화면 웹앱(매니페스트·아이콘·standalone·저장소 분리 안내) | T32 (순서 사용자 확인: T26 뒤·T27 앞 권장) | Q-R2-PWA-1·2·3(초안) + Q-UI-NOTICE-1, Q-R2-AUTH-1, Q-UI-CACHE-1, Q-NF-A11Y-1, Q-NF-COMPAT-1 |
| R2-001 본문 검색 · R2-008 순서 무관 구간 로드 | T27 | Q-R2-SEARCH-1·2, Q-R2-SEG-1(초안) + Q-FR003-1~4, Q-FR004-3, Q-NF-SCALE-1 |
| R2-012 보완(정적 화면 캐시 헤더, 배포 뒤 새 버전 반영) | T33 | Q-R2-PWA-4(초안) + Q-R2-PWA-1, Q-R2-DEPLOY-1, Q-R2-AUTH-1, Q-NF-SEC-1 |
| R2 전체 배포본 인수 + Must 9개 회귀 | T28 | Q-R2-ACCEPT-1(초안) + Must 전 항목 |
| 개발 운영 (PLAN 목차화·지시서 정본, PRD 외) | T34 | 지시서 전용 검사 K1~K14 + Q-NF-HANDOFF-1, Q-NF-HUMAN-WAIT-1 회귀 |
| R2-009 PDF 음성 읽기(Web Speech API, 우선순위 7) | R3-009로 이관 → T48(P2, 별도 착수 승인, DEC-263) | 아래 R3-009 행 |
| R2-010 DOCX·TXT·Markdown 지원(우선순위 8) | TXT·Markdown은 R3-010으로 이관 → T49(P2). DOCX는 4차 이후 후보(PRD3 §8.1) | 아래 R3-010 행 |
| R3-001 기기 내 변환 실현 가능성 비교(G1, 마감: 지원 조합 0) | T35, T36, T37, T52, T38, T39(마감 기록) | PRD3 K1~K11(K5~K8 실기기 미수행 DEC-379, K23 미적용 DEC-382) · Q-R3-TESTSET-1, Q-R3-G1-QUALITY-1, Q-R3-G1-PERF-1, Q-R3-G1-REPORT-1 |
| R3-002 기기 내 구간 변환 — **보류(DEC-376)** | T43 (착수하지 않음) | PRD3 K1~K9·K17 미적용 · Q-R3-LOCAL-1·2 보류 |
| R3-003 저장 구간 재사용(엔진은 서버 Docling 하나) | T40, 판정 T45 | PRD3 K12~K15 · Q-R3-STORE-1, Q-R3-REUSE-1 (초안) + Q-R2-LIB-1~3, Q-FR003-3, Q-FR004-1~3, Q-NF-DATA-1 |
| R3-004 저장 구간 오프라인 읽기 | T42, 판정 T45 | PRD3 K16·K18·K19(K17 보류) · Q-R3-OFFLINE-1·2 (초안) + Q-R2-PWA-1~4, Q-R2-AUTH-1 |
| R3-005 기기 전용 선택·전송 동의 — **보류(DEC-380)** | T41 (착수하지 않음) | PRD3 K20~K23 미적용 · Q-R3-CONSENT-1, Q-R3-NOSEND-1, Q-R3-DEPEND-1 보류 |
| R3-006 요청 구간만 전송·서버 무보관(G3) — **보류(DEC-380)** | T46 (착수하지 않음) | PRD3 K24~K28 미적용 · Q-R3-SLICE-1, Q-R3-NORETAIN-1, Q-R3-SLICE-PERF-1 보류 |
| R3-007 전송·보관 안내와 준비 범위·준비 상태 알림 | T44 (디자인 검토는 T42·T44 각각), 판정 T45 | PRD3 K29~K32, K43 표시 문장 · Q-R3-NOTICE-1, Q-R3-RANGE-1 (초안) + Q-UI-NOTICE-1, Q-NF-A11Y-1, Q-UI-CONTRAST-1 |
| R3-008 기기 내 다음 구간 미리 읽기(G4) — **보류(DEC-376), R3-013으로 대체** | T47 (착수하지 않음) | PRD3 K35·K36 미적용 |
| R3-012 앱을 열 때 서버·변환기 미리 준비 | T53, 표시 T44, 판정 T45 | PRD3 K42~K44 · Q-R3-WARM-1·2 (초안) + Q-R2-AUTH-1, Q-FR003-2 |
| R3-013 다음 한 구간 서버 미리 준비(FR-003·R2-008 변경, DEC-377) | T54(화면 표시 없음, T44가 확인), 판정 T45 | PRD3 K45~K47 · Q-R3-PREFETCH-1(재정의), Q-R3-PREFETCH-2 (초안) + Q-FR003-1~4(Q-FR003-1 문장 변경), Q-R2-RETENTION-1 |
| R3-009 기기 내 음성 읽기(P2) | T48 (별도 착수 승인, 보류) | PRD3 K37·K38 · Q-R3-TTS-1 (착수 시 초안) |
| R3-010 TXT·기본 Markdown(P2) | T49 (별도 착수 승인, 보류) | PRD3 K39·K40 · Q-R3-TEXT-1 (착수 시 초안) |
| R3-011 데스크톱 드래그 앤 드롭(P2) | T50 (별도 착수 승인, 보류) | PRD3 K41 · Q-R3-DND-1 (착수 시 초안) |
| R3 공통 회귀·최종 인수(G2 범위 판정·G5) | T45, T51 | PRD3 K33·K34 · Q-R3-G2-1, Q-R3-ACCEPT-1 (초안) + Must 9개·R2 전 항목 |

## 4. 위험 순서 (먼저 검증할 것)

1. ~~샘플·정답표 부재 (T01)~~ — 해소됨. 단, 정답표를 파서 출력으로 고치지 말 것.
2. Docling의 쪽 범위 처리와 읽기 순서 (T02) — 실패 시 파서 교체가 이후 구조를 바꾼다.
3. 그림·캡션 연결과 그림 자산 추출 (T02, T05).
4. 설정 변경 중 읽던 블록 유지 (T11).
