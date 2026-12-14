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

각 작업의 "연결"은 `QUALITY.md`의 검증 ID다. Must 9개는 모두 최소 한 작업과 한 검증에 연결된다.
선택 줄 `- 선행: T.., T..`(또는 `없음`)는 작업 지도(`docs/taskmap.html`)의 선행 연결선 근거다. 이 줄이 없는 작업은 이 절의 순서상 바로 앞 작업을 선행으로 그린다(DEC-134). 상태와 착수 조건의 정본은 여전히 각 작업의 "순서" 문장과 `PROGRESS.md`다.

### T01 · 예제 PDF와 독립 정답표 확보 — 완료 (2026-12-09)
- 내용: 텍스트층이 있는 11쪽 2단 PDF(자체 제작 또는 사용 권한 있는 파일)를 `samples/sample-11p.pdf`로 둔다. 파서를 **한 번도 실행하기 전에** 정답표 `samples/sample-11p.answer.json`을 사람이 작성한다.
- 정답표 최소 항목: 검사할 문단 ID·순서·개수(최소 1–5쪽 전체 + 6–10쪽 일부), 그림–캡션 1쌍과 그 원본 쪽, 4쪽 같은 위치의 한 문단(북마크용), 1~5쪽/6~10쪽/11쪽 경계 문단.
- 구성 요구: 2단 읽기 순서가 의미 있는 쪽, 그림+캡션 쪽, 마지막(11) 쪽이 짧을 것. 자극적이지 않은 자체 텍스트.
- 완료 조건: ① PDF 쪽수 11, 텍스트 선택 가능(텍스트 추출 도구로 확인) ② 정답표가 JSON 스키마를 따름 ③ 정답표 파일의 커밋/수정 시각이 첫 파서 실행 로그보다 앞섬(`PROGRESS.md`에 시각 기록) ④ 사용 권한 출처 기재.
- 연결: Q-FR002-1, Q-FR003-1, Q-FR001-1 (정답표 의존 전부)
- 결과: 사용자가 "임의의 본문으로" 지시 → 자체 제작(D-010 확정). 추가로 북마크 분리 확인용 2번째 문서와 오류 입력 4종(`samples/invalid/`)을 같이 만들었다 (Q-FR004-2, Q-FR001-3용). 자세한 내용은 `samples/README.md`.

### T02 · 실험 환경 설치와 스파이크 S1 (Docling 쪽 범위 검증) — 완료 (2026-12-09, Docling 채택)
- 내용: `backend/` venv에 Docling 설치, 샘플 PDF에 대해 (a) 전체 11쪽 변환 시간·메모리 기록, (b) 임시 5쪽 PDF 입력으로 1–5쪽 변환, (c) 읽기 순서·그림·캡션·bbox 출력 확인, (d) `processedPages`가 입력과 같은지 확인. 비교용으로 PyMuPDF 텍스트·이미지 추출 가능성도 짧게 확인.
- 완료 조건: ① Docling이 5쪽 입력에서 2단 읽기 순서를 정답표와 일치하게 반환 ② 그림 자산을 파일로 얻음 ③ 실제 처리 쪽 수가 입력 쪽 수와 같음을 로그로 확인 ④ 모델 다운로드 포함 설치 소요와 1회 변환 시간 기록 ⑤ **판단**: Docling 채택 / PyMuPDF 전환을 DECISION D-001에 근거와 함께 기록.
- 실패 기준(전환 조건): 14:35까지 첫 변환 없음, 또는 순서가 정답표와 불일치, 또는 처리 쪽 수 통제 불가 → PyMuPDF 좌표 기반 추출(D-002).
- 결과: 실패 기준에 해당하지 않음. 1–5/6–10/11쪽 모두 정답표와 정확 일치, 입력 쪽 수 == 처리 쪽 수. 결과표와 한계는 `DECISION.md` §5. PyMuPDF 비교는 Docling 통과로 생략(D-002 보류).
- 연결: Q-FR003-2, Q-FR002-1, Q-NF-SEC-1(로그)

### T03 · 프로젝트 스캐폴드와 최소 하네스
- 내용: `backend`(FastAPI+pytest), `frontend`(Vite+React+TS+vitest), Playwright 설치. `GET /api/health`, 빈 화면 한 개, 각 테스트 러너가 통과하는 스모크 테스트 하나씩.
- 완료 조건: 백엔드·프런트 개발 서버 기동 명령과 테스트 명령이 동작하고 `CLAUDE.md` Run commands에 기록됨.
- 연결: 없음(인프라). Q-NF-COMPAT-1의 실행 기반.

### T04 · 문서 열기 API와 변환 로그 (FR-001 일부, FR-003 기반)
- 내용: `POST /api/documents`(저장·쪽수·식별자·오류 코드), `ConvertLog` `open` 이벤트, `GET /api/documents/{id}/log`.
- 완료 조건: 샘플 업로드 → `totalPages=11`, 로그에 `open`만 있고 `parse` 0건. 손상·암호화·비PDF가 각각 오류 코드로 응답.
- 연결: Q-FR001-1, Q-FR001-3(서버측), Q-FR003-2

### T04a · e2e 하네스 서버 정상 종료 (T03·T04 후속 수정)
- 배경: T04 평가에서 e2e를 돌릴 때마다 `%TEMP%\flowreader-*` 폴더가 남는 것이 확인됨. `e2e/conftest.py`가 서버를 `taskkill /F`로 강제 종료해 lifespan 정리가 실행되지 않는 것이 원인으로 보임(추정, 원인 확정은 이 작업에서).
- 내용: e2e 하네스가 백엔드를 정상 종료(lifespan shutdown 실행)하고, 프런트 dev 서버도 남기지 않도록 고친다. 새 기능이나 앱 코드 변경 없음. 범위는 `e2e/conftest.py`와 필요 시 e2e 문서·테스트뿐.
- 완료 조건: ① e2e 실행 전후로 `%TEMP%\flowreader-*` 폴더 수가 늘지 않는다(이 PC의 기존 4개는 건드리지 않음) ② e2e 1개 통과 ③ 실행 후 8000·5173 LISTEN 없음 ④ 백엔드 pytest·vitest 회귀 없음 ⑤ `init_check` FAIL 0·보호 대상 해시 불변.
- 연결: Q-NF-OPS-1(재구동·정리)의 기반. 새 검증 ID 없음.

### T05 · 구간 변환 API와 세션 캐시 (FR-002 서버, FR-003)
- 내용: 파서 어댑터(§ARCHITECTURE 3), `POST .../segments`, 캐시, 동시 요청 합치기, 실패 시 비캐시, 자산 엔드포인트, `parse`·`cache_hit` 이벤트.
- 완료 조건: ① 빈 캐시 `[1–5]` → 처리 쪽 1–5만 ② `[6–10]` → 6–10만, 11쪽 `parse` 0건 ③ `[1–5]` 재요청 → `cache_hit`, 추가 `parse` 0 ④ `[6–15]` 같은 초과 범위는 11쪽에서 자름 ⑤ 실패 주입 후 재시도해도 블록 중복 없음 ⑥ 모든 블록이 정답표와 일치(Q-FR002-1).
- 연결: Q-FR002-1, Q-FR003-1~4

### T06 · 앱 셸·i18n·테마·설정 저장소 (UI-001, UI-002 기반)
- 내용: 화면 3개 틀, i18n 사전 ko/en(안내·상태·오류·aria-label), 테마(`prefers-color-scheme` 추종 + 수동), 설정 저장소(5개 독립 키, 저장 불가 폴백).
- 완료 조건: 저장값 없을 때 기기 테마 추종·언어 ko, 전환 즉시 반영, 새로고침 복원, 설정끼리 저장 독립.
- 연결: Q-UI001-1~2, Q-UI002-1~2

### T07 · 문서 열기 화면과 첫 구간 한 열 읽기 (FR-001, FR-002 클라이언트)
- 내용: 파일 선택→업로드→총 쪽수 표시→`[1–5]` 요청→한 열 렌더(제목·문단·그림+캡션). 준비 중·완료·실패 글자 표시. 지원하지 않는 입력 안내와 재선택 경로.
- 완료 조건: 샘플 열기 → "총 11쪽", 1–5쪽 표시, 390px 본문 `scrollWidth ≤ clientWidth`, 그림 비율 유지·캡션이 그림 바로 아래.
- 연결: Q-FR001-1, Q-FR001-3, Q-FR002-2, Q-FR002-3

### T08 · 원본 쪽 보기와 왕복 (FR-001)
- 내용: PDF.js로 로컬 `File`의 해당 쪽 표시, 확대 가능, "읽기로 돌아가기"로 같은 블록 복귀(구간 상태 유지).
- 완료 조건: 정답표의 그림 1쌍의 "출처" → 정답표의 원본 쪽 열림 → 복귀 시 같은 그림이 보이고 추가 `parse` 0. 텍스트층 없는 쪽은 원본 안내.
- 연결: Q-FR001-2, Q-FR002-4, Q-UI-CACHE-1

### T08a · 원본 보기 쪽 이동 (T08 후속, 사용자 지시, DEC-075·076)
- 내용: 원본 보기 "읽기로 돌아가기" 옆에 이전 쪽 `<`·다음 쪽 `>` 추가(첫·끝 쪽 비활성). 읽기 화면의 문단·제목·그림·쪽 안내 "원본 N쪽 보기" 버튼은 **현행 유지**(사용자 결정, 제거·도구줄 안 함). 상세와 미완 수정 정리는 `docs/tasks/T08a.md`.
- 완료 조건: ① 읽기 화면 진입 버튼(문단·제목·그림·쪽 안내)이 현행과 같고 모두 정답표 쪽을 연다 ② `<` `>`로 쪽 이동, 첫·끝 쪽 비활성, 이동 중 parse·cache_hit·segment_request·open 로그 증가 0 ③ 어느 쪽을 보다 와도 "읽기로 돌아가기"는 진입한 블록(그림이면 같은 그림)으로 복귀 ④ 한·영 문구, 390px 가로 넘침 0, 터치 44px.
- 연결: Q-FR001-2, Q-FR002-4, Q-UI-CACHE-1

### T09 · 다음 구간 요청과 되읽기 (FR-003 클라이언트)
- 내용: "다음 구간 읽기" 버튼, 읽은 위치와 준비된 범위를 따로 표시, 11쪽은 "요청 대기", 앞 구간 복귀 시 재사용.
- 완료 조건: 열기 → 버튼 1회 → 10쪽에서 멈춤, 11쪽 `parse` 0 → 첫 구간 복귀 `parse` 증가 0 → 마지막 구간 명시 요청 시 11쪽만. 실패 후 재시도 중복 없음.
- 연결: Q-FR003-1~4

### T10 · 문단 북마크 (FR-004) — 북마크는 추가 형식보다 우선
- 내용: 문단 단위 추가·해제, 현재 PDF만의 목록, 항목 선택 시 이동(캐시 우선, 없으면 해당 구간만 요청), 문서별 localStorage.
- 완료 조건: 4쪽 문단 북마크 → 목록 1회 표시 → 해제 시 사라짐 → 재열기 후 선택하면 같은 문단 → 글꼴·크기·줄 간격 변경 후에도 같은 문단 → 다른 PDF 목록에 없음 → 저장·목록 열기 동안 `parse` 0 → 미준비 구간 선택 시 그 구간만 요청.
- 연결: Q-FR004-1~3

### T11a · 구간 변환 대기 표시 (FR-003 클라이언트 보완, 사용자 지시, DEC-077~079)
- 내용: "N쪽 준비 중" 글자만 있어 진행 여부를 알 수 없는 문제를 해결한다. 퍼센트 없는 움직이는 불확정 막대(장식)를 글자와 함께 보이는 컴포넌트 하나를 문서 열기(업로드·첫 구간)와 모든 구간 요청(다음 구간·구간 이동·미준비 구간 북마크 이동·재시도)에 쓴다. `prefers-reduced-motion`이면 정지 표시. 프런트만 변경(백엔드·로그·변환 동작 불변). 상세 `docs/tasks/T11a.md`.
- 완료 조건: ① 변환 중에만 막대+글자 표시, 완료·실패 즉시 소멸(실패 문구 불변) ② 퍼센트·`progressbar` 값 없음, 알림 영역은 기존 한 곳(중복 알림 없음, ko/en) ③ reduced-motion에서 애니메이션 0·글자 유지 ④ 두 테마·390px 가로 넘침 0 ⑤ 표시 중·후 `parse`·`cache_hit`·`segment_request`·`open` 로그 증가가 변경 전과 동일 ⑥ 기존 테스트 단언 약화 없음.
- 연결: Q-NF-A11Y-1, Q-UI-CACHE-1(회귀), Q-FR003-1~4(회귀)

### T11 · 읽기 설정 3종 (UI-003, UI-004, UI-005)
- 내용: 글꼴(기본 산세리프/세리프), 글자 크기 16~24px 2px 단위(기본 18, 한계에서 버튼 비활성, 기본값 복원), 줄 간격 1.4·1.6·1.8·2.0(기본 1.6, 복원). 읽던 블록 앵커 유지.
- 완료 조건: 모든 조합에서 390px 가로 넘침 0px·잘림·겹침 없음(24px·2.0배 포함), 변경 중 같은 블록 유지, 새로고침 복원, 원본 왕복 후 같은 블록·`parse` 0.
- 연결: Q-UI003-1~2, Q-UI004-1~2, Q-UI005-1~2

### T12 · 통합 QA (PRD §14.3 제품 인수 절차)
- 내용: `QUALITY.md`의 전체 항목을 실제 샘플로 실행, 비기능 항목 점검, 새 세션에서 시나리오 한 번 더, 360px·실기기 결과는 별도 칸에 기록(미수행이면 "미수행" 표기).
- 완료 조건: `QUALITY.md` 결과 표의 Must 항목이 모두 Real 판정 또는 사유가 있는 실패/미수행, 실패 항목에는 재현 절차.
- 연결: 전체

### T14 · 화면 시안 스타일 적용 (사용자 지시 2026-12-10, T12 후·T13 앞, DEC-086~088)
- 내용: PRD 11쪽(세 화면)·21쪽(라이트·다크) 시안의 모양(크림 바탕, 청록·테라코타 색, 세리프 제목, 카드, 아이콘, 다크 갈색·살구색)을 `frontend/src/styles.css` 중심으로 입힌다. **시각 스타일만**: 동작·로직·API·백엔드·i18n 키 의미·`data-testid`·aria·`role=status` 구조·읽기 설정 CSS 변수(T11)·대기 표시 접근성 규칙(T11a)은 불변. 머리글의 브랜드·테마·언어 줄을 상단 고정(DEC-087). 새 기능이 필요한 시안 요소(샘플 읽기·머리글 쪽 표시 등)는 구현하지 않고 DEC-088로 기록. 상세 `docs/tasks/T14.md`.
- 완료 조건: ① 기존 회귀 통과(e2e 51개·vitest 103개·pytest `-m "not real"`, 단언 약화 없음) ② 라이트·다크 × ko/en × 390px(및 360px) × 화면 3종의 스크린샷을 `docs/evidence/T14/`에 저장(사용자가 눈으로 확인) ③ 본문·UI 글자 대비를 수치로 측정해 4.5:1 이상(비글자 경계 3:1) ④ 40조합 잘림·겹침 0과 390·360px 가로 넘침 0 유지 ⑤ 머리글 고정이 본문·원본 복귀·북마크 이동 착지를 가리지 않고 앵커 오차가 유지됨 ⑥ 변경 파일이 허용 범위(스타일·클래스·장식 아이콘) 안, 새 패키지·외부 자산 0.
- 연결: Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1 (신규), 회귀 Q-UI001-1·Q-UI002-1·Q-UI005-2·Q-UI-CACHE-1·Q-NF-A11Y-1·Q-NF-COMPAT-1·Q-FR002-2

### T13 · 기능 동결·시연 인계 (T14 디자인 적용 후 실행)
- 내용: 시연 환경 재실행 확인, 2분 시연 리허설 절차, 재현 명령·로그·커밋 목록을 `PROGRESS.md`에 기록. 순서는 T12 → **T14 → T13**(디자인이 바뀐 뒤의 화면으로 시연 인계).
- 완료 조건: 새 터미널에서 문서 절차만으로 기동·시연 재현.
- 연결: Q-NF-OPS-1

### T15 · 원본 진입 쪽 단위 정리 + 북마크 토글 정리 (사용자 지시 2026-12-10 실기기 테스트 후, 동결 이후 변경, DEC-091~095)
- 내용: 한 열 읽기에서 문단·제목·짝 없는 캡션마다 붙던 "원본 N쪽 보기" 버튼을 없애고 쪽 머리 구분선 줄 오른쪽에 쪽당 작은 버튼 1개로 줄인다. 그림 출처 버튼·텍스트층 없는 쪽 안내 버튼·상단 메뉴 진입·원본 `<` `>`(T08a)는 유지. 복귀 앵커는 그림=그림, 쪽 버튼=진입 순간 읽던 블록(없으면 쪽 구분), 쪽 안내=쪽 구분(DEC-093). 문단 북마크 토글은 오른쪽 정렬 아이콘+짧은 글자로 줄인다(DEC-094, 기능·testid·aria 유지). 읽기 설정·버튼 크기·본문 폭은 불변. 동결 이후 변경 사유를 `PROGRESS.md` 동결 기록에 남긴다. 상세 `docs/tasks/T15.md`.
- 완료 조건: ① 문단·제목·캡션 원본 버튼 0, `open-original` = 쪽 머리(텍스트층 있는 쪽)+그림+텍스트층 없는 쪽 안내, 모두 정답표 쪽을 연다 ② 쪽 버튼·그림·쪽 안내 각각 왕복 후 정의된 복귀 앵커가 뷰포트 안, 왕복·`<` `>`·북마크·설정 변경 중 `parse`·`cache_hit`·`segment_request`·`open` 증가 0 ③ 북마크 추가·목록·이동·해제, 이동 후 같은 문단, 설정 변경 후 같은 문단, 상태 글자 유지 ④ 390·360px 가로 넘침 0, 40조합 잘림·겹침 0, 터치 ≥ 44px ⑤ 기존 회귀(e2e 전체·vitest·pytest `-m "not real"`·build·init_check) 통과, 수정한 기존 단언은 같은 의미 최소 수정과 전후 목록(약화 0) ⑥ 스크린샷 `docs/evidence/T15/`(라이트·다크 × ko·en × 390·360) 저장, 사람 검토 항목 분리.
- 연결: Q-UI-PAGEENTRY-1, Q-UI-BMCOMPACT-1 (신규), 회귀 Q-FR001-2, Q-FR002-4(T15 해석 주석), Q-FR004-1~3, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-UI-STICKY-1, Q-UI-CONTRAST-1

### T16 · 대기 표시 동작 줄이기 보정 + 선택 북마크 (사용자 지시 2026-12-10 실기기 테스트 중, **T15 `done` 뒤 실행**, DEC-096~100)
- 내용: [A] `prefers-reduced-motion: reduce`에서 정지 줄무늬 대신 이동 없는 느린 불투명도 깜박임(주기 2s)으로 대기 막대가 "진행 중"임을 알린다(글자·`role=status` 1회·퍼센트 없음 불변, DEC-096). [B] 문단마다 붙는 북마크 버튼(`bm-btn`, T15 DEC-094)을 없애고 본문 선택 시 화면 하단 고정 막대에 "북마크 추가/해제"(대상 = 시작 문단)를 띄운다. 북마크된 문단은 떠 있는 작은 아이콘 표식(탭하면 해제, 접근성 이름에 상태, 보이는 글자 없음)을 둔다. 선택 없는 추가 경로("현재 읽는 문단 북마크" 버튼)는 사용자 결정으로 제외한다(DEC-097~099, 2026-12-10). 북마크 저장·목록·이동·알림 문구·로그·API 불변, 요구(추가·목록·이동·해제·설정 변경 후 같은 문단) 축소 금지. 새 i18n 키는 ko·en 모두. 새 패키지·백엔드 변경 0. 상세 `docs/tasks/T16.md`.
- 완료 조건: ① [A] reduce에서 막대가 transform 변화 없이 불투명도만 주기 ≥ 2s로 변하고 글자·알림 1회·aria-hidden·progressbar 없음 구조 불변, reduce 아닐 때 이동 애니메이션 유지(라이트·다크 × ko·en) ② [B] 선택 → 막대 → 추가·해제, 여러 문단 선택 = 시작 문단 1건, 제목·캡션만 선택 = 안내만, 이미 북마크 = 막대 "북마크 해제"·표식, 문단당 북마크 버튼 0 ③ 표식·목록 해제 동작(선택 없는 추가 경로 `bookmark-add-current`는 사용자 결정으로 제외, DEC-097) ④ 북마크 목록·이동·설정 변경·새로고침 후 같은 문단·원본 왕복 후 같은 문단·다른 PDF 목록 격리(Q-FR004-1~3, Q-UI-CACHE-1), 변환 로그 `parse`·`cache_hit`·`segment_request`·`open` 증가 0 ⑤ 390·360px 가로 넘침 0, 40조합 잘림·겹침 0, 막대·표식이 본문·고정 머리글(92px)·읽기 설정 버튼·패널·다음 블록을 가리지 않음, 터치 ≥ 44px ⑥ 기존 회귀(e2e 전체·vitest·pytest `-m "not real"`·build·init_check) 통과, 수정한 기존 단언은 같은 의미 최소 이동과 전후 목록(약화 0) ⑦ 스크린샷 `docs/evidence/T16/`(라이트·다크 × ko·en × 390·360), 사람 검토 항목(실기기 터치 선택·네이티브 선택 도구 겹침·TalkBack/VoiceOver·폰의 깜박임 확인) 분리.
- 연결: Q-UI-A11Y-MOTION-1, Q-UI-SELBM-1 (신규), 회귀 Q-NF-A11Y-1, Q-FR003-1~4, Q-FR004-1~3(T16 해석 주석), Q-UI-CACHE-1, Q-UI005-2, Q-UI-STICKY-1, Q-UI-CONTRAST-1, Q-UI-DESIGN-1. Q-UI-BMCOMPACT-1(T15 문단 토글)은 T16이 대체한다.

### T17 · 체험 공유 준비 (사용자 지시 2026-12-10, 반 약 35명이 하루 동안 폰으로 체험, DEC-103~107)
- 내용: 이 PC에서 앱을 돌리고 `cloudflared` quick tunnel(계정 불필요, 이미 설치)로 임시 https 주소를 여는 행사를 준비한다. **공유 기능은 4개만**: ① 파일 선택 화면에 사용자 지정 삭제 안내 문구(ko·en, 영어는 PRD 작성자 검토 대기, DEC-105) ② 업로드 30MB(30 MiB) 상한: 초과 시 서버가 413 `file_too_large`로 거절(Content-Length 선검사 + 스트리밍 누적 검사 + 정확 검사), 화면 ko·en 문구, 거절 시 아무것도 남기지 않음(DEC-104) ③ `frontend/vite.config.ts`의 호스트 허용(`.trycloudflare.com` 한정)과 공유 방식(build+preview 채택, 개발 서버 대체)(DEC-106) ④ `docs/DEMO.md`에 "체험 행사(터널 공유)" 절(기동·터널·워밍·참가자 안내·종료·당일 요령·경고·개발자 메모, DEC-107). 클라우드 배포·로그인·APK/IPA·DB·서버 용량 측정은 범위 밖(DEC-103). 새 패키지 0. 상세 `docs/tasks/T17.md`.
- 완료 조건: ① [안내] 파일 선택 화면에 문구가 ko·en으로 보이고 알림 영역을 늘리지 않으며 390·360px·24px·두 테마에서 가로 넘침·잘림·겹침 0, 글자 4.5:1, 정상 종료 시 세션 폴더 삭제 사실 재확인 ② [상한] 서버는 30 MiB 이하 201, 상한+1 이상 413 `file_too_large`(경계 −1·정확히 상한·+1을 실제 PDF 바이트 크기로 pytest, 헤더 거짓·청크 전송 포함), 거절은 본문을 다 읽기 전, 세션 폴더·임시 파일·로그 증가 0(문서 ID·파일 이름 없음). 실제 브라우저에서 초과 파일 선택 시 서버 요청 0, ko·en 문구와 "다른 파일 선택" 복구(DEC-109). 실제 Vite 프록시 경유 HTTP 요청으로 서버 413도 별도 검증. 기존 415·422 불변 ③ [터널 허용] 선택한 서버에 `Host: *.trycloudflare.com` 200·다른 Host 403, `127.0.0.1`·`--host 0.0.0.0`·e2e 하네스·`/api` 프록시 불변, 실제 `cloudflared` 터널의 외부 주소에서 `/api/health`와 화면 응답(Evaluator가 직접 실행하고 즉시 종료, 열어 둔 채 두지 않음) ④ [절차] DEMO.md 새 절이 체크리스트 항목을 모두 갖추고 문서 명령 그대로 재현됨, 경고와 개발자 메모 명시 ⑤ 기존 회귀(e2e 전체·vitest·pytest `-m "not real"`·build·init_check) 통과, 수정한 기존 단언은 같은 의미 최소 수정과 전후 목록(약화 0, C-01·C-02), 변환 로그 이벤트 증가 규칙(open·segment_request·parse·cache_hit) 불변 ⑥ 사람 검토(폰에서 터널 주소 접속, 영어 번역 검토)는 분리 기록.
- R3 회귀 보완(완료 조건 ⑤에 추가, 사용자 명시 승인 2026-12-10, 현재 T17 안에서만): 원본 150% 1건은 실제 화면 완료와 픽셀 검사 시점을 분리 진단하고 기존 동일 쪽·폭 ×1.5·비백색 `> 500`·스크롤·복귀·로그 단언 유지(제품 결함일 때만 최소 제품 수정). T16 설정 패널 4건(ko/en × 390/360)은 최초 표시부터 선택 막대 부재·동시 표시 0, 기존 선택·접근성 보존. 변경 케이스 단독 및 macOS 전체 E2E R 모두 통과(기존 조건 그대로, sleep·skip·단언 약화 금지). T15는 로컬 복구 기준 사용만(수정 범위 밖), 터널·영어·PRD 조건 불변. 누적 세 번째 전체 FAIL이면 중단·사용자 보고. 허용 파일·검증 맵은 `docs/tasks/T17.md`의 「R3 회귀 보완」.
- 연결: Q-UI-NOTICE-1, Q-NF-UPLOAD-1, Q-NF-TUNNEL-1, Q-NF-EVENT-1 (신규), 회귀 Q-FR001-1~3, Q-NF-SEC-1, Q-NF-A11Y-1, Q-UI005-2, Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-NF-OPS-1 + R3 보완 Q-FR001-2, Q-FR002-4, Q-UI-CACHE-1, Q-UI-SELBM-1, Q-FR004-1~3, Q-UI-STICKY-1

### T18 · 시작 점검과 작업 인계 정리 (T17 `done` 뒤 착수, DEC-111)
- 내용: ① macOS·WSL2 공통 `./init.sh --check` ② 사람 확인만 남은 작업의 대기·재개 ③ `PROGRESS.md` 현재 인계. 상세 `docs/tasks/T18.md`.
- 완료 조건: ① 실제 macOS·WSL2 각각에서 venv·Node/npm·시스템 Chrome·Docling 캐시·보호 파일·문서·포트·현재 작업을 읽기 전용으로 확인. 설치·테스트·서버 기동 없음 ② 사람 확인은 같은 WIP에서 대기하는 것이 기본이다. DEC-116 조건을 모두 충족해 기록한 경우만 `blocked`로 전환 가능하다. 재개 시 기존 PASS 적용 범위·변경 영향을 검토하고 남은 확인과 필요한 회귀를 평가해 전체 PASS 후 완료 ③ 현재 인계에 작업 ID·마지막 평가·누적 FAIL·남은 항목·확인 주체·증거·재개 조건 또는 다음 단계가 있고 이력과 기존 기록 책임 유지.
- 연결: Q-NF-STARTCHECK-1, Q-NF-HUMAN-WAIT-1, Q-NF-HANDOFF-1 (개발 운영)

### T20 · Claude Code 단일 실행기 하네스: 전문 6역할·task-pipeline workflow (제품과 독립인 개발 운영)
- 내용: 평범한 Claude Code 메인 세션이 Orchestrator다(별도 orchestrator 에이전트·`--agent` 고정 시작 없음). `.claude/agents/`에 전문 역할 6개(본문 직접 포함, 모델 지정·재위임 없음), `.claude/workflows/task-pipeline.js`가 Generator → Evaluator 3종 병렬 → 취합 → FAIL 재작업 루프(전체 FAIL 3회 중단)를 고정하고 결과만 반환한다. 공용 기록은 메인 세션만 쓴다. 역할별 경로 경계는 지시문 수준(hook·프로젝트 설정 강제 없음). 이전 실행기는 퇴역하고 설정 파일은 삭제한다(마지막 구성은 커밋 `8ab19f3`). Product Designer 추가 없음. 메인 세션 절차는 별도 Read 문서(`docs/harness/orchestrator.md`, 폐지)가 아니라 CLAUDE.md와 그 `@` import 파일 `docs/HARNESS.md`로 세션 시작 시 자동 로드하고, CLAUDE.md는 100줄 이내로 관리한다(DEC-124·125). 파일별 담당과 사용자 적용 절차는 [T20 지시서](tasks/T20.md). 근거 DEC-118~127.
- 순서: 사용자가 DEC-116에 따라 T20 우선 착수를 별도로 명시 승인했다. `PROGRESS.md` 기준 T17은 `blocked`이고 T20만 `in_progress`다. T18은 T17 `done` 후에만 착수한다.
- 완료 조건: ① `.claude/agents/` 6역할만, 모델 지정·`Agent` 도구 0, 형제 공유 본문 동일, 실제 새 세션에서 역할 본문 로딩 ② 기존 로컬 수정 보존 및 사용자 패치의 격리 적용·복구 재현, 의도하지 않은 차이 0 ③ 실제 일반 `claude` 메인 세션에서 6종 호출·응답, 자식 재위임 불가(도구 미노출), 메인 세션이 별도 Read 없이 CLAUDE.md(import 포함) 절차를 따름(자동 로드·반환 상태별 처리·1회 기록 실측), 사용자 실행 지시 후 task-pipeline 실행 성공, 역할별 도구 노출 실측과 강제되지 않는 경계의 명시 ④ 실제 task-pipeline 실행에서 병렬 시작·합류, 최초 평가는 작업 ID만, 자식·스크립트의 공용 기록 쓰기 0과 메인 세션 1회 기록, 재개 실행 1회 이상 + 판정 분기(FAIL 우선·누락 NOT TESTED/PARTIAL·충돌·누적 3회 중단·승인/Planner 멈춤) 검증 ⑤ 이전 실행기 설정 부재와 커밋 보존, 활성 실행 안내 문서의 이전 실행기 참조 0, 빠른 회귀 통과. 미적용·미실행은 PASS가 아니다.
- ②·③ 적용 순서(DEC-117 중 격리·승인 부분, DEC-118): 실제 저장소 적용 전, 별도 실행 승인을 받아 격리 사본에서 검증한다. hook 기반 집행 게이트는 DEC-118로 대체됐다. 미지원·미검증·미승인 구간에서는 중지한다.
- 연결: Q-NF-HUMAN-WAIT-1, Q-NF-HANDOFF-1(기존 운영 규칙 회귀). 실행기 자체는 지시서의 T20 전용 검사로 판정하며 제품 인수 결과를 바꾸지 않는다.
- 선행: 없음 (DEC-116 전환으로 T17 `blocked` 중 진행한 독립 작업)

### T21 · 디자인 문서 구조·CLAUDE.md 얇은 층·작업 지도 (제품과 독립인 개발 운영, 사용자 지시 2026-12-11)
- 내용: [A] 외부 디자이너 명세(2026-12-11, 기준 `c81dfa4`)대로 `docs/design/`(README·DESIGN·rounds 양식·DR-01·DR-02)을 만들되 OpenCode 단계는 빼고 명세의 역할 지침은 6역할 공유 구간·`planner.md`·`docs/HARNESS.md`로 옮긴다. 기존 `docs/DESIGN.md`는 `docs/design/`으로 합치고 삭제한다(DES-001 → 새 DESIGN.md §0 열린 질문 1, `docs/SPEC.md`는 링크 한 줄만). PR #5(DEC-113·114)는 열어 둔 채 `c81dfa4` 값으로 적용한다. 명세 원본 두 파일은 `docs/design/handoff/`에 바이트 그대로 보관한다(DEC-115). [B] `CLAUDE.md`를 개요·핵심 규칙·문서 지도·`@docs/HARNESS.md` import만 남는 얇은 층(목표 50–60줄, 상한 100)으로 줄이고 세부는 정본 문서로 옮기며 내용 손실이 없음을 대조 표로 증명한다(DEC-133). `CLAUDE.md`·`docs/HARNESS.md`는 Orchestrator가 쓰고 Evaluator가 검증한다. [C] `docs/PLAN.md`·`docs/PROGRESS.md`를 읽어 작업·상태·선행 관계·연결 검증 ID를 노드·연결선으로 보여 주는 단일 HTML `docs/taskmap.html`(인라인 CSS·JS·데이터, 외부 의존·네트워크 0)과 이를 다시 만드는 표준 라이브러리 전용 생성 스크립트, "작업 상태가 바뀌면 다시 생성" 규칙(DEC-134). 제품 코드·테스트·PRD·보호 대상 변경 0. 상세와 파일별 담당은 [T21 지시서](tasks/T21.md).
- 순서: 사용자 결정(2026-12-11)으로 T17(`blocked`)보다 먼저 진행한다(DEC-135). T17 재개 조건·T18 선행 조건은 그대로다.
- 완료 조건: ① [A] `docs/design/` 6개 문서가 명세 본문과 같고 차이는 지시서의 허용 조정뿐, 링크·색 값 대조 스크립트 `OK`, 기존 `docs/DESIGN.md` 부재와 병합 대조 표 누락 0, SPEC 변경 1줄, 명세 원본 2개 해시 일치, 6역할 공유 구간 바이트 동일·디자인 지침 포함·OpenCode 참조 0, 처음 보는 독자 시험 일치 ② [B] `CLAUDE.md` 줄 수 ≤ 60(61–70은 대조 표에 사유, 70 초과 FAIL), 단독 줄 `@docs/HARNESS.md` 유지, 변경 전 `CLAUDE.md`의 비어 있지 않은 모든 줄이 대조 표에 있고 각 행의 핵심 구절이 옮긴 곳에 실제로 있음(손실 0), 역할 파일의 옛 `CLAUDE.md` 절 참조 0, `scripts/init_check.py` 3b 전 항목 OK이며 실행 명령 검사는 약화 없이 `CLAUDE.md`∪`docs/HARNESS.md`에서 찾음(음성 검사 포함) ③ [C] 생성 스크립트가 표준 라이브러리만 쓰고 같은 입력에 바이트 동일 출력, `--check`가 현재 PLAN·PROGRESS와 일치(0)·불일치(1)를 구분, 독립 대조로 작업 집합·상태·선행 연결선·검증 연결선이 PLAN·PROGRESS와 모두 일치, 외부 참조 0, 실제 시스템 Chrome에서 `file://`로 열어 네트워크 요청 0·콘솔 오류 0·노드 수 일치·노드 선택 시 상세 표시, HARNESS의 재생성 규칙 한 줄과 init_check 낡음 WARN(음성 검사 포함) ④ DEC-115·133·134·135 형식(7항목·목록·부록 B·변경 로그), 변경 경로가 지시서 허용 목록 안, 보호 대상 해시 불변, `init_check` 빠른 회귀에서 새 FAIL 0. 미적용·미실행은 PASS가 아니다.
- 연결: 지시서의 T21 전용 검사(A·B·C)로 판정한다. 회귀 Q-NF-HANDOFF-1(인계·단일 기록 책임), Q-NF-HUMAN-WAIT-1(디자인 검토를 사람 확인으로 남기는 규칙과의 정합). 제품 인수 결과를 바꾸지 않는다.
- 선행: T20

### T25 · R2-003 상시 앱: Railway 배포·공유 비밀번호·서버 임시 보관 30분 (사용자 결정 2026-12-11, DEC-143·145~147·154~157·160·161)
- 내용: ① 저장소 루트 Dockerfile 하나(Node 단계 프런트 빌드 → Python 3.11 단계 FastAPI, Docling 2.157.0과 모델을 이미지에 포함, CPU 전용 torch)와 `.dockerignore`, FastAPI가 `FLOWREADER_STATIC_DIR`이 있을 때만 정적 파일과 SPA 폴백을 서빙(DEC-154) ② 공유 비밀번호(`FLOWREADER_PASSWORD`, 미설정이면 꺼짐): `GET/POST /api/session`, 서명 쿠키, 나머지 `/api/*` 401 `auth_required`, 프런트 비밀번호 화면 ko·en(DEC-155) ③ 서버 임시 보관: 문서별 마지막 접근 후 30분(`FLOWREADER_RETENTION_SECONDS`) 미사용 시 폴더·캐시 삭제하는 백그라운드 청소, 영구 볼륨 없음, 프런트는 `document_not_found`에 들고 있는 파일을 한 번 재업로드·재시도(DEC-156) ④ 파일 선택 화면 보관 안내 문구 갱신(`open.notice.retention`, DEC-156) ⑤ Railway: GitHub 자동 배포·PR 미리보기·재우기·사용량 알림(사용자 단계 + Generator가 공식 문서로 확인한 절차를 `docs/DEPLOY.md`에) ⑥ 배포본 최소 확인 러너 `e2e_deployed/`(DEC-161). 검증된 파서 설정·구간 규칙·로그 키·로컬 실행 명령·e2e 하네스 불변. 상세 `docs/tasks/T25.md`.
- 순서: R2 첫 작업(DEC-143). T17은 `blocked` 유지(DEC-153). 사용자 단계(Railway 계정·프로젝트·GitHub 연결·변수·플랜·도메인·알림)가 끝나야 배포본 항목을 판정할 수 있다.
- 완료 조건: ① [로컬 불변] 환경 변수 없이 기존 백엔드·프런트 실행 명령과 `pytest e2e` 전체·vitest·pytest `-m "not real"`·build·init_check(새 FAIL 0)가 통과, 기존 단언 약화 0(DEC-095) ② [이미지] `docker build`가 성공하고(로컬 Docker가 없으면 Railway 빌드 로그로 판정) 이미지 안 `docling==2.157.0`, 실행 중 모델 다운로드 0(네트워크 차단 실행 또는 로그로 확인), 이미지에 `samples`·`spike`·`docs`·`.venv`·`node_modules` 없음 ③ [비밀번호] 설정 시 쿠키 없는 `/api/documents`·segments·assets·log 401 `auth_required`, 틀린 비밀번호 401 `auth_failed`, 맞으면 204·쿠키 후 정상, `/api/health` 공개, 미설정 시 모든 API 기존과 동일(pytest), 브라우저에서 비밀번호 화면 ko·en·`role=status` 1곳·390·360 가로 넘침 0, 비밀번호·쿠키 값이 로그·응답 본문에 없음 ④ [보관] 가짜 시계 pytest로 30분 경계(−1초 유지·+1초 삭제), 접근 시 갱신, 변환 중 비삭제, 삭제 후 폴더·캐시·로그 0과 `document_not_found`, 다른 문서 영향 0. 실제 서버(짧은 보관 시간 환경 변수)+브라우저에서 만료 뒤 다음 구간 요청이 재업로드(`open` 1)→그 구간만 `parse`로 복구되고, 화면에 있던 구간 되읽기는 `parse` 0 ⑤ [안내] `open.notice.retention` ko·en이 DEC-156 문구, 기존 testid·`role`/`aria-live` 없음 불변, Q-UI-NOTICE-1 측정(넘침·겹침·대비) 통과 ⑥ [배포본 R] 운영 주소에서: health 200·`parserVersion` `docling-2.157.0`, 비밀번호 화면 → 샘플 열기 → 1–5쪽 블록이 정답표와 정확 일치(39블록(텍스트 37·그림 2))·로그 `processedPages` 1..5·11쪽 `parse` 0, 같은 구간 재요청 `cache_hit`, 30 MiB+1 바이트 직접 전송 413, 시스템 Chrome 390px에서 첫 구간 표시, 깨운 직후 첫 구간 시간 기록(Q-NF-PERF-1) ⑦ [Railway 기능] PR 미리보기 주소가 열리고 비밀번호가 걸림, `main` 병합 뒤 자동 배포, 유휴 시 잠들었다가 요청으로 깨어남과 깨어난 뒤 이전 문서 `document_not_found`(재울 때 삭제), 사용량 알림 설정을 사용자 화면 캡처 또는 사용자 확인으로 기록 ⑧ `docs/DEPLOY.md`에 사용자 단계·변수·공식 문서 출처·롤백·비밀번호 변경 절차 ⑨ 변경 파일이 지시서 허용 목록 안, 보호 대상 해시 불변, 비밀 값 커밋 0 ⑩ **화면 확인(사람 확인, PO)**: 비밀번호 화면과 새 보관 안내를 배포 주소에서 390px(가능하면 실기기)로 확인(DEC-160).
- 연결: R2-003 (근거: PRD-R2 R2-003 · SPEC §12). Q-UI-NOTICE-1(문구 갱신), Q-NF-SEC-1, Q-NF-UPLOAD-1, Q-NF-PERF-1, Q-NF-OPS-1, Q-FR001-1, Q-FR002-1, Q-FR003-1~3(배포본 첫 구간·재요청) + 신규 초안 Q-R2-DEPLOY-1, Q-R2-AUTH-1, Q-R2-RETENTION-1(메인 세션이 QUALITY에 추가)
- 선행: T21

### T22 · DR-03 1단계: 52px 슬림 머리글 팝오버·문서 열기 수직 균형 (사용자 지시 2026-12-11, DEC-137·139·140)
- 내용: 승인된 디자인 라운드 [DR-03](design/rounds/DR-03-immersive-reader-shell.md) 1단계. ① §3 토큰 중 기존 토큰 값 변경(`--muted`·`--border-strong`·`--sel-bg`·`--panel`·`--top-h` 92→52px)과 이 단계가 쓰는 새 토큰(`--accent-ink`·`--glass`·`--shadow-sm`·`--shadow-lg`) 반영, `html { scroll-padding-top: 60px }` ② 세 화면 공통 머리글을 1줄 52px(왼쪽 브랜드, 오른쪽 `화면 모드`·`언어` 네이티브 `popover="auto"` 메뉴 2개)로, 버튼 그룹은 `role="group"`+`aria-pressed` 유지(`role="menu"` 없음), 기존 testid·`data-value` 보존 ③ 화면 이동은 3등분 세그먼트 트랙(이 단계에서는 세 화면 모두 유지, DEC-140) ④ 문서 열기: 수직 균형 컨테이너, 2단→1단 리플로우 SVG(`ReflowArt`), 52px 주 버튼, 사전 안내 칩 2개, 보관 안내 박스(T17 삭제 안내 문구·testid 그대로) ⑤ DR-03 §7 키 중 이 단계 몫(`header.themeMenu`·`header.langMenu`·`open.headline`·`open.chip.limit`·`open.chip.chunk`) ko·en. **데스크톱 드래그&드롭은 범위 밖**(DEC-137). 백엔드·파서·`.reader` 읽기 변수·앵커 로직·외부 자산·새 패키지 변경 0. 상세 `docs/tasks/T22.md`.
- 순서: 사용자 지시로 T17(`blocked`)보다 먼저(DEC-139). R2 순서상 T25 뒤(DEC-143), 디자인 검토는 T22 PR의 Railway 미리보기 주소로 한다. T22 → T23 → T24.
- 완료 조건: ① 토큰: DR-03 §3의 이 단계 행이 라이트·다크 계산값과 일치, 그 밖의 기존 토큰 값 불변·삭제 0 ② 머리글: 390·360px × 라이트·다크 × ko·en × 화면 3종에서 높이 ≤ 52px·한 줄(줄바꿈 0)·트리거 ≥ 44×44px, 팝오버가 트리거·ESC·바깥 클릭으로 열고 닫히며 뷰포트 밖으로 잘림 0, 현재 항목이 `aria-pressed="true"`·체크 표시·강조 배경 ③ 테마·언어 동작 불변: 기기 테마 추종·기본 한국어(en-US에서도)·즉시 반영·새로고침 복원, 읽는 중 전환 시 같은 블록(오차 ≤ 2px)·`parse`·`cache_hit`·`segment_request`·`open` 증가 0 ④ 문서 열기: 세그먼트 3칸(`data-screen`·`aria-current` 유지), 주 버튼 높이 ≥ 52px, 칩 2개·보관 안내가 ko·en 사전 문구와 일치, `open-retention-notice` 문구 불변·`role`/`aria-live` 없음, 오류·다른 파일 선택·30 MiB 초과 안내 동작 불변, 드래그&드롭 처리기 0 ⑤ i18n: 새 키 5개가 ko·en 양쪽에 있고 기존 키 삭제·값 변경 0 ⑥ 대비: 라이트·다크에서 머리글·팝오버·열기 화면·기존 읽기/원본 요소 글자 ≥ 4.5:1, 비글자 ≥ 3:1을 수치로 기록 ⑦ 390·360px 세 화면 가로 넘침 0, 40조합(390·360) 잘림·겹침 0, Q-UI-STICKY-1(이 단계는 머리글 상시 고정): 착지 블록 상단 ≥ 머리글 하단, 설정 변경 앵커 오차 ≤ 2px, 머리글과 `reading-settings-toggle` 교차 0 ⑧ 기존 회귀(e2e 전체·vitest·pytest `-m "not real"`·`npm run build`·init_check 새 FAIL 0) 통과, 수정한 기존 단언은 DEC-095 규칙(같은 의미 최소 수정·전후 목록·약화·skip 0) ⑨ 변경 파일이 지시서 허용 목록 안, 백엔드·`package.json`·lock·보호 대상 변경 0, 외부 URL 0 ⑩ 스크린샷 `docs/evidence/T22/`(화면 3종 + 팝오버 열림 × 라이트·다크 × ko·en × 390·360) ⑪ **디자인 검토(사람 확인, PO)**: DR-03 §10 1~3번(머리글 52px 줄바꿈·잘림 없음 / 팝오버 비잘림·체크·강조 / 열기 화면 엄지 영역 균형·칩·보관 안내 구분), 검토 환경 390px·360px 브라우저(실기기는 iPhone Safari 권장). PASS 기록 전에는 `done` 아님.
- 연결: R2-004, R2-005 (근거: PRD-R2 R2-004·R2-005 · SPEC §12). Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1 (DEC-141 해석), 회귀 Q-UI001-1·2, Q-UI002-1·2, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-NF-COMPAT-1, Q-UI-NOTICE-1, Q-NF-UPLOAD-1(브라우저 부분), Q-FR001-1·3
- 선행: T25

### T23 · DR-03 2단계: 안 C 몰입형 읽기·하단 통합 독·바텀시트 3종·토스트·본문 리듬 (사용자 지시 2026-12-11, DEC-137·139~142)
- 내용: DR-03 2단계. ① 새 토큰 `--pill-glass`·`--pill-fg`·`--dock-h` ② 읽기 화면 상단 52px 읽기 바(`← {fileName}` · 테마/언어 메뉴), 중복 `h2`는 `.sr-only`, 최상단 2.5px 진행선(상시), 세그먼트 트랙은 읽기 화면에서 상단 바·독으로 대체 ③ `useImmersiveChrome`(안 C): 아래 연속 24px 숨김, 위 연속 75px 복귀(40px 무시), 최상단 `y ≤ 12px`·최하단 `maxScroll − y ≤ 24px` 복귀, 본문 빈 곳 1회 탭 토글(조작 요소·선택 중·선택 해제 뒤 180ms 제외), 숨김 때 우하단 미니 배지(표시, DEC-137) 탭 복귀, 시트 열림·선택 막대·`:focus-within`·프로그램 스크롤 뒤 300ms 숨김 잠금 ④ 하단 통합 독 4칸(구간·이동 / 북마크 n / 원본 / 설정), 선택 막대는 독 자리와 1:1 교체 ⑤ 공용 `BottomSheet`(`role="dialog" aria-modal="false"`, ESC·백드롭·닫기, 트리거로 초점 복귀): 구간(3열 칩 + 다음 구간), 북마크(선택 안내 배너 + 목록), 읽기 설정(가시 라벨 + 통합 초기화·완료, 설정별 기본값 유지 DEC-142) ⑥ 본문 리듬: 쪽 구분선 헤더, 북마크 문단 왼쪽 3px 선 + 위쪽 배지(`float: right` 제거), 그림 카드 + 틴트·테두리 출처 칩 ⑦ `role="status"` 한 곳 유지 + 독 위 2.4초 시각 토스트(중복 `aria-live` 0) ⑧ reduced-motion에서 바·시트·토스트 이동 애니메이션 없음 ⑨ DR-03 §7 나머지 키(`dock.*`·`sheet.*`·`bookmark.guide`·`bookmark.markedBadge`) ko·en. 북마크 추가는 본문 선택으로만(DEC-097), 구간 규칙·캐시·로그 불변. 백엔드·파서·`.reader` 읽기 변수·`captureAnchor`/`restoreAnchor`·`PreparingIndicator` 접근성 규칙·외부 자산·새 패키지 변경 0. 상세 `docs/tasks/T23.md`.
- 순서: T22 `done` 뒤. T17보다 먼저(DEC-139). R2 기간에는 T22가 디자인 검토만 남은 `blocked`여도 착수할 수 있다(DEC-144·153).
- 완료 조건: ① 토큰 3개가 DR-03 §3 값과 일치, 다른 토큰 불변 ② 안 C: Vitest `useImmersiveChrome.test.ts`가 아래 24px 숨김·위 40px 무시·75px 복귀·최상단/최하단 복귀·선택 중 탭 무시·선택 해제 뒤 180ms 탭 무시·조작 요소 탭 제외·잠금 4종(시트·선택 막대·초점·프로그램 스크롤 300ms)을 각각 단언하고 통과, 실제 브라우저에서 휠 스크롤로 숨김·40px 무시·75px 복귀, 본문 빈 곳 탭·미니 배지 탭 복귀 ③ 숨김 상태: 상단 바·독이 뷰포트 밖, 보이는 고정 요소는 진행선·미니 배지뿐, (뷰포트 높이 − 진행선 높이) / 뷰포트 높이 ≥ 0.99를 수치로 기록 ④ 독 4칸·미니 배지·시트 안 버튼 모두 ≥ 44×44px, 독 칸 1탭으로 시트 3종이 각각 열리고 ESC·백드롭·닫기로 닫히며 닫힌 뒤 초점이 해당 독 칸 ⑤ 선택 막대가 뜨면 독이 보이지 않고 막대가 같은 자리, 막대·독 교차 0, 선택 북마크 동작(Q-UI-SELBM-1, DEC-141 해석) 불변 ⑥ 구간: 칩이 모든 구간 칸을 상태 글자(준비됨/요청 대기)와 함께 보이고, 준비된 칩 이동은 `cache_hit`만·`parse` 0, 다음 구간은 사용자가 누를 때만 6–10쪽 `parse` 1회(Q-FR003-1~4 회귀) ⑦ 북마크: 시트의 목록·이동·해제·선택 안내 배너, 북마크 문단 왼쪽 선 + `북마크됨` 배지 + `bookmark-mark` 해제, 이동 후 같은 문단, Q-FR004-1~3 회귀 ⑧ 읽기 설정: 시트에 `글꼴`·`글자 크기`·`줄 간격` 가시 라벨, 통합 초기화는 세 읽기 설정만 기본값, `size-reset`·`lh-reset` 유지, 변경마다 같은 블록(오차 ≤ 2px)·변환 0(Q-UI-CACHE-1) ⑨ 토스트: 알림 갱신 때 독 위에 보였다가 2400ms 뒤 사라지고 `live-region` 글자는 유지, 문서 안 `aria-live` 요소 수가 이 작업 전과 같음, 상태 문구가 선택 언어 글자(Q-NF-A11Y-1) ⑩ reduced-motion에서 상단 바·독·시트·토스트의 `transition-duration`·`animation-name`이 이동 없음 ⑪ 390·360px × 라이트·다크 × ko·en 가로 넘침 0, 40조합(390·360) 잘림·겹침 0(북마크 배지·왼쪽 선·그림 칩·쪽 헤더·마지막 블록과 독 포함), Q-UI-STICKY-1(DEC-141 해석) ⑫ 대비: 독·미니 배지·시트·토스트·칩·배지·쪽 헤더 라이트·다크 글자 ≥ 4.5:1, 비글자 ≥ 3:1 수치 기록 ⑬ 새 `e2e/test_dr03_immersive.py`의 읽기 화면 부분 + 기존 회귀 전체(e2e·vitest·pytest `-m "not real"`·build·init_check) 통과, 기존 단언 수정은 DEC-095 규칙 ⑭ 변경 파일이 허용 목록 안, 백엔드·`package.json`·보호 대상 변경 0 ⑮ `docs/DEMO.md`의 바뀐 조작 경로만 갱신(체험 행사 절 본문 불변) ⑯ 스크린샷 `docs/evidence/T23/`(표시·숨김·시트 3종·선택 막대·토스트 × 라이트·다크 × ko·en × 390·360) ⑰ **디자인 검토(사람 확인, PO)**: DR-03 §10 4~8번과 10번(바·시트·토스트 부분), 검토 환경 390px·360px 브라우저 + 실기기(iPhone Safari 권장, 미수행이면 기록). PASS 기록 전에는 `done` 아님.
- 연결: R2-006 (근거: PRD-R2 R2-006 · SPEC §12). Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-NF-COMPAT-1 (DEC-141 해석), 회귀 Q-UI-SELBM-1, Q-FR003-1~4, Q-FR004-1~3, Q-UI-PAGEENTRY-1, Q-UI003-1·2, Q-UI004-1·2, Q-UI005-1, Q-UI-INDEP-1, Q-UI-A11Y-MOTION-1
- 선행: T22

### T24 · DR-03 3단계: 원본 보기 상단 1줄·플로팅 필·캔버스 탭 토글 (사용자 지시 2026-12-11, DEC-137·139·140)
- 내용: DR-03 3단계. 원본 보기를 상단 1줄 52px(`← 읽기로 돌아가기` · 원본 쪽 표시 · 맞춤) + 캔버스 스테이지 최대화(`min-height: calc(100dvh − 52px)`, 배경 `--panel`, 캔버스 `#ffffff` 유지) + 하단 플로팅 필(쪽 이동 `‹ {p}/{total} ›` | 확대·축소 `− {zoom}% +`, 배경 `--glass`) + 캔버스 1회 탭 몰입 토글(T23 훅의 탭 규칙 재사용)로 바꾼다. 세그먼트 트랙은 원본 화면에서 상단 1줄로 대체. 기존 testid(`back-to-reader`·`page-prev`·`page-next`·`zoom-*`·`original-page`·`original-canvas`) 보존. 복귀 앵커·쪽 이동·확대 단계·PDF.js 렌더 로직 불변. 이것으로 DR-03 §9의 새 자동 검증 `e2e/test_dr03_immersive.py`를 완성한다. 상세 `docs/tasks/T24.md`.
- 순서: T23 `done` 뒤. T17보다 먼저(DEC-139). R2 기간에는 T23이 디자인 검토만 남은 `blocked`여도 착수할 수 있다(DEC-144·153). T24 `done` 뒤 Orchestrator가 DR-03 상태를 `적용됨 (T22~T24)`으로 바꾼다.
- PO 답(DEC-151·152, 2026-12-11): 상단 1줄 글자는 새 키 `original.pageShort`·`original.fitShort`, 플로팅 필 높이 52px, 원본 화면에는 테마·언어 메뉴를 두지 않는다(Q-UI001-2·Q-UI002-2는 DEC-152 해석).
- 완료 조건: ① 상단 1줄 높이 ≤ 52px·한 줄, 필 안 버튼 ≥ 44×44px, 390·360px × 라이트·다크 × ko·en에서 줄바꿈·잘림·가로 넘침 0 ② 다크 모드에서도 캔버스 픽셀 바탕 흰색, 원본 쪽 렌더가 이전과 같은 쪽(기존 `test_original.py`·`test_t08a_paging.py` 단언 유지) ③ 캔버스 1회 탭으로 상단 1줄·필 숨김/복귀, 버튼 위 탭은 토글 안 함, 숨김 중에도 `back-to-reader`가 키보드 초점으로 다시 보임(`:focus-within`) ④ 캔버스 스테이지 가시 높이를 변경 전·후 390×844에서 수치로 기록(DR-03 추정 +120px과 비교) ⑤ 원본 왕복 복귀 앵커(그림·쪽 버튼·쪽 안내)·`‹` `›`·확대 단계·150% 렌더가 이전과 같고 변환 로그 증가 0(Q-FR001-2, Q-FR002-4, Q-UI-PAGEENTRY-1, Q-UI-CACHE-1) ⑥ reduced-motion에서 상단 1줄·필 이동 애니메이션 없음 ⑦ 대비: 상단 1줄·필 글자 ≥ 4.5:1·비글자 ≥ 3:1 라이트·다크 수치 기록 ⑧ `e2e/test_dr03_immersive.py` 전체(DR-03 §9: 390·360 × 라이트·다크 × ko·en, 52px 머리글·팝오버 비잘림·안 C·시트 3종·선택 막대↔독 겹침 0·원본 필·대비) 통과 + 기존 회귀 전체 통과, 기존 단언 수정은 DEC-095 규칙 ⑨ 변경 파일 허용 목록 안, 백엔드·`package.json`·보호 대상 변경 0 ⑩ `docs/DEMO.md`의 원본 보기 조작 경로만 갱신 ⑪ 스크린샷 `docs/evidence/T24/` ⑫ **디자인 검토(사람 확인, PO)**: DR-03 §10 9번과 10번(원본 보기 부분), 검토 환경 390px·360px 브라우저 + 실기기(iPhone Safari 권장). PASS 기록 전에는 `done` 아님.
- 연결: R2-007 (근거: PRD-R2 R2-007 · SPEC §12). Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-NF-COMPAT-1, Q-UI-CACHE-1, Q-NF-A11Y-1, 회귀 Q-FR001-2, Q-FR002-4, Q-UI-PAGEENTRY-1, Q-UI001-2, Q-UI002-2(DEC-152 해석)
- 선행: T23

### T29 · DR-04: 원본 보기 세로 가운데 정렬·문서 없는 원본 화면 정리·상태 알림 시각 숨김·미니 배지 경량 칩 (사용자 지시 2026-12-12, DEC-197)
- 내용: 승인된 디자인 라운드 [DR-04](design/rounds/DR-04-original-and-polish.md)(DR-03 §12 질문 6~10 해소). ① 원본 보기(파일 있음): `screen-original` main 위쪽 52px 패딩 제거, 스테이지 `.orig-scroll`을 `min-height: 100dvh` 세로 flex(안쪽 위 52px·아래 `76px + safe-area`), 캔버스 `margin-block: auto` — 폭 맞춤·확대 단계 불변 ② 문서 없는 원본 화면은 하단 필과 `맞춤`을 렌더링하지 않음(DEC-197 권장안 ①) ③ 상태 알림 `.live`를 전 화면 시각 숨김(`role="status" aria-live="polite"`·글자 유지) ④ 읽기 화면 숨김 상태 미니 배지를 `{page}/{total}` 경량 칩(시각 28px·터치 44px, aria-label `dock.miniMenuAria` 유지, `dock.miniMenu` 키 삭제 0, DEC-197 안 A)으로 ⑤ `--pill-glass` 불투명도 조정(라이트 0.72·다크 0.85), 토스트는 이전 값 유지(DEC-198 임시안) ⑥ 독·필 숨김 이동량 `+ 12px`은 기존 구현값(DEC-189·195) 그대로 정본 확정. 새 i18n 키·새 패키지·백엔드 변경 0. 상세 `docs/tasks/T29.md`.
- 순서: T24 `done` 뒤, T26 앞(사용자 선택 2026-12-12). R2 기간에는 디자인 검토만 남은 `blocked`여도 다음 작업 착수 가능(DEC-144·153).
- 완료 조건: ① [세로 가운데] 390·360 × 라이트·다크 × ko·en, 100%에서 자체 제작 16:9 슬라이드(960×540pt, 테스트 실행 중 생성·커밋 0)와 샘플 4쪽 모두 캔버스 중심 Y가 뷰포트 중심 ±20px, 상·하단 바와 겹침 0 ② [탭 이동 0] 캔버스 탭 숨김·복귀 전후 캔버스 `top` 변화 0px(T24 탭 규칙 회귀) ③ [확대] 150%~400%에서 스크롤 0일 때 캔버스 위 끝 52px, 아래로 스크롤하면 상단 52px 영역까지 지면, 표시 폭 = 렌더 폭, 좌측 잘림 0, 150% 비백색 픽셀 단언 유지(C-12) ④ [지면] 다크에서도 캔버스 `#ffffff`, 스테이지 `--panel`, 스테이지 가시 높이를 T24 기록과 비교 기록 ⑤ [문서 없는 원본] 필·`맞춤`·줌·쪽 버튼 DOM 0, 활성 줌 버튼 0, 안내 글자·`back-to-reader` 유지 ⑥ [상태 알림] 모든 화면에서 `live-region` 시각 숨김·`role`/`aria-live`/`aria-label`/선택 언어 글자 유지, 화면별 `[aria-live]`·`role=status` 수 불변, 준비 중·완료·실패가 다른 글자 요소에 보임(DEC-199 대응표, Q-NF-A11Y-1) ⑦ [미니 배지] 글자 `{page}/{total}`, 버튼 ≥ 44×44px, 칩 28px, aria-label 사전 값, 탭 복귀, 숨김 시 보이는 고정 요소는 진행선·미니 배지뿐(면적 ≥ 0.99), 칩 대비 ≥ 4.5:1 라이트·다크 ⑧ [토큰·토스트] `--pill-glass`가 DR-04 §3 값, 토스트 배경 DEC-198 값·대비 ≥ 4.5:1 재측정, 그 밖의 토큰 불변 ⑨ [이동량] 독·필 숨김 규칙 diff 0·잔상 0 ⑩ reduced-motion 회귀, 390·360 가로 넘침 0·40조합 잘림·겹침 0 ⑪ 기존 회귀 전체(e2e·vitest·pytest `-m "not real"`·build·init_check 새 FAIL 0), 기존 단언 수정은 DEC-095 규칙(약화·삭제·skip 0), 새 고정 대기는 위치·이유 기록 ⑫ 변경 파일 허용 목록 안, 백엔드·`package*.json`·`AppShell.tsx`·`useImmersiveChrome.ts`·i18n 사전·`samples/`·보호 대상 변경 0 ⑬ `docs/DEMO.md` 미니 배지 문구 한 문장만 ⑭ 스크린샷 `docs/evidence/T29/` ⑮ **디자인 검토(사람 확인, PO)**: DR-04 §10 체크리스트 5개, 검토 환경 390px·360px 브라우저 + iPhone Safari 실기기(PR 미리보기). PASS 기록 전에는 `done` 아님.
- 연결: R2-006, R2-007 후속 마감 (근거: PRD-R2 R2-006·R2-007 · SPEC §12 · DR-04). Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-NF-A11Y-1, Q-NF-COMPAT-1, 회귀 Q-UI-STICKY-1, Q-FR001-2, Q-FR002-4, Q-UI-PAGEENTRY-1, Q-UI-CACHE-1
- 선행: T24

### T30 · DR-05: 문서 열기 화면 다듬기 · 본문 그림 가운데 정렬과 라이트박스(앨범 뷰) (사용자 결정 2026-12-12, DEC-204)
- 내용: 승인된 디자인 라운드 [DR-05](design/rounds/DR-05-open-polish-figure-lightbox.md). ① 문서 열기: `main[data-testid="screen-open"] > h2` 시각 숨김(DOM·heading 유지, DEC-180 대체), 사전 안내 칩 2개 테두리 없는 정보 배지, `.open-stage` 하단 `safe-area` 여백 보강 ② 한 열 읽기: 본문 그림 가운데 정렬 + `.fig-trigger` 버튼·우하단 확대 배지, 그림을 누르면 네이티브 `<dialog>` `showModal()` 라이트박스(`{idx} / {total}`·`{page}쪽`·닫기, 100→160→220% 확대, 준비된 구간 그림 사이 `‹ ›`·`←` `→` 넘기기(스와이프 없음, DEC-204), `원본 N쪽 ↗` = 기존 `onOpenOriginal`), `✕`·`Escape`·빈 영역으로 닫고 연 트리거로 초점 복귀, 서버 요청·변환 0·본문 스크롤 변화 0·안 C 탭 토글 무간섭(포털 렌더링), 로드 실패 그림은 트리거 없음, reduced-motion 즉시 전환 ③ DR-05 §3 새 토큰 8개, §7 새 i18n 키 7쌍. 백엔드·파서·API·`useImmersiveChrome`·원본 왕복 로직·읽기 변수·새 패키지 변경 0. 상세 `docs/tasks/T30.md`.
- 순서: T29 `done` 뒤, T26 앞(사용자 선택 2026-12-12). DR-05 §12 질문 2에 따라 한 작업(Planner, DEC-205).
- 완료 조건: ① [제목] 4환경 × 390·360에서 문서 열기 `h2`가 DOM·heading·사전 글자 유지, 표시 상자 ≤ 1×1px ② [칩] 네 변 테두리 0, `--tint`·`--muted`, DR §4 치수, 글자 대비 ≥ 4.5:1 ③ [보관 안내] 대리 기준(DEC-205·208): 390×844·360×800 스크롤 0에서 보관 안내 상자 아래 끝 ≤ 뷰포트 − 16px, 390×664·360×640에서 스크롤 0 또는 끝까지 스크롤해 같은 기준, 계산 `padding-bottom` 16px + `env()`, T22 K5 회귀 ④ [그림 카드] 트리거 중심 = 카드 중심(±1px), 배지 30px·우하단 8px·`aria-hidden`, 트리거 aria-label 사전 값, 그림·캡션·`open-original`·`data-*` 구조 기준점과 같음 ⑤ [열기] 클릭·Enter·Space로 모달, 이름·카운터 문서 순서·버튼 ≥ 44px·aria-label 사전 값 ⑥ [확대] 그림 탭·줌 버튼으로 100→160→220→100(폭 1.6·2.2배 ±2px), 확대 시 스테이지 스크롤 ⑦ [넘기기] 1–5 준비 상태에서 2쪽↔4쪽, 6–10 준비 뒤 3장(4쪽→8쪽), 경계 `disabled`, 넘기면 100%, 본문 스크롤 0(샘플 그림 3개로 검증, 자체 제작 입력 없음) ⑧ [닫기] `✕`·`Escape`·빈 영역 각각, 처음 연 트리거로 초점 ⑨ [원본 연결] 닫히고 그 그림 원본 쪽, `읽기로 돌아가기`로 그 그림 블록(T15·T24 회귀) ⑩ [무간섭] 열기·확대·넘기기·닫기 전후 `scrollY` 차이 0·상단 블록 같음(±0.5px, 문서 끝 포함), 열린 동안 휠로 `scrollY` 변화 0, 안 C 바 상태 불변(표시·숨김 출발 각각) ⑪ [선택 막대] 선택 중 그림을 누르면 선택 해제·막대와 라이트박스 겹침 0·북마크 수 변화 0 ⑫ [요청 0] 라이트박스 조작 동안 `/api/` 요청 0, `open`·`segment_request`·`parse`·`cache_hit` 증가 0(Q-UI-CACHE-1) ⑬ [대비] 라이트·다크 렌더 합성과 `#ffffff` 최악 합성 둘 다 글자 ≥ 4.5:1·테두리 ≥ 3:1·배지 아이콘 ≥ 4.5:1·라이트박스 초점 링 ≥ 3:1(DEC-207), DR §3 수치와 비교 기록 ⑭ 4환경 × 390·360 문서 열기·읽기·라이트박스(100·220%) 가로 넘침 0·하단 컨트롤 한 줄, 40조합(390·360) 잘림·겹침 0, 라이트박스는 읽기 변수 상속 0, reduced-motion 애니메이션·전환 0 ⑮ 새 키 7쌍 ko·en·기존 키 diff 0, 새 토큰 8개 DR 값·기존 토큰 불변, 변경 경로 허용 목록 안(백엔드·`package*.json`·`AppShell.tsx`·`useImmersiveChrome.ts`·`roundtrip.ts`·`anchor.ts`·`readingStyle.ts`·`OriginalView.tsx`·`samples/`·`docs/DEMO.md`·보호 대상 변경 0) ⑯ 기존 회귀 전체(e2e·Vitest·build·init_check 새 FAIL 0), 기존 단언 수정은 DEC-095·205 규칙(약화·삭제·skip 0, `or` 단언 각 항 단독 실패 가능), 새 고정 대기는 위치·이유 기록 ⑰ 스크린샷 `docs/evidence/T30/` ⑱ DEC-204~208이 구현과 일치 ⑲ **디자인 검토(사람 확인, PO)**: DR-05 §10 체크리스트 7개, 검토 환경 390px·360px 브라우저 + iPhone Safari 실기기(PR 미리보기). PASS 기록 전에는 `done` 아님.
- 연결: R2-005(DR-05 보완), R2-011 (근거: PRD-R2 R2-005·R2-011 · SPEC §12 · DR-05). Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-NF-COMPAT-1 + 신규 초안 Q-R2-LIGHTBOX-1(메인 세션이 QUALITY에 추가), 회귀 Q-UI-SELBM-1, Q-FR001-1·2·3, Q-FR002-3·4, Q-UI-PAGEENTRY-1, Q-UI-STICKY-1, Q-UI-NOTICE-1, Q-NF-UPLOAD-1(브라우저 부분)
- 선행: T29

### T31 · DR-06: 한 열 읽기 구간 패널 글자 줄이기 (요청 대기 목록 → 한 줄 요약) (사용자 결정 2026-12-12, DEC-212)
- 내용: 승인된 디자인 라운드 [DR-06](design/rounds/DR-06-segment-panel-summary.md)(PO 결정 소규모 라운드). 본문 끝 구간 패널(`segment-panel`)의 1줄 `segment-status`(`N–M쪽 준비 완료`)는 그대로 두고, 2·3줄 `reading-position`·`segment-pending`을 한 줄 `<p class="seg-summary">`(`--muted`) 안의 두 `span`(testid 유지)과 `aria-hidden` 구분자 ` · `로 합친다: `읽은 위치 N쪽 · 남은 K쪽은 필요할 때 준비`, 대기가 없으면 `읽은 위치 N쪽`만. K = 총 쪽수 − 준비된 쪽 합집합(떨어진 구간 포함). 새 i18n 키 2쌍(`segment.positionShort`·`segment.pendingSummary`), 기존 키·testid·`segment-all-ready`·구간 시트·독·`PreparingIndicator`·요청 로직·백엔드 변경 0. 상세 `docs/tasks/T31.md`, 구현 세부 DEC-213~215.
- 순서: T30 `done` 뒤, T26 앞(사용자 선택 2026-12-12, DR-05 때와 같이 작은 디자인 작업을 먼저). R2 기간에는 디자인 검토만 남은 `blocked`여도 다음 작업 착수 가능(DEC-144·153).
- 완료 조건: ① [구조] ko·en에서 `reading-position`과 `segment-pending`의 부모가 같은 `p.seg-summary`, 순서 = 읽은 위치 → 구분자(`aria-hidden="true"`, 글자 `·`) → 남은 쪽, 대기 없으면 구분자·`segment-pending` DOM 0, 별도 aria-label 0, 줄 글자색 = `--muted` 계산값 ② [남은 쪽 수] 샘플 실제 흐름(R)에서 1–5 준비 → `남은 6쪽은 필요할 때 준비`, 1–10 → `남은 1쪽…`(en은 DEC-214), 1–11 → `segment-pending` 0·`segment-all-ready` 보임, 1–5·11(구간 칩) → `남은 5쪽…`. Vitest(M)로 같은 4상태 + 총 51쪽 가짜 문서(1–15 준비 → `남은 36쪽`)와 중복 구간 1회 계산 ③ [읽은 위치] `읽은 위치 N쪽`/`Reading p.N`, 스크롤에 따른 갱신 규칙이 이전과 같음(기존 1·10·11쪽 단언) ④ [1줄 유지] `segment-status` 글자·요소 불변, DEC-199 대응표(구간 완료 → `segment-status` + 토스트) 회귀, 1–5 준비 상태에서 패널 직계 `p` 3 → 2(1–11 상태는 `segment-status`·요약·`segment-all-ready` 3) ⑤ [공존] 1–5·11 상태에서 `segment-all-ready`와 남은 쪽 요약이 함께 보이는 현행 동작(DEC-213 (d)) 기록 ⑥ [넘침·줄] 390·360 × 라이트·다크 × ko·en에서 패널 가로 넘침 0, 390에서 샘플 문구의 요약 줄이 한 줄(360은 줄 수 기록, 자연 줄바꿈 허용), 40조합 잘림·겹침 0 회귀 ⑦ [대비] 요약 줄 글자 대비 ≥ 4.5:1 라이트·다크 수치 기록 ⑧ [변환 0] 패널 글자 갱신·언어 전환 동안 `open`·`segment_request`·`parse` 증가 0(Q-UI-CACHE-1) ⑨ 새 키 2쌍 ko·en이 DR §7(+DEC-214 결정) 값, 기존 키 diff 0, 변경 경로가 지시서 허용 목록 안(백엔드·`package*.json`·`AppShell.tsx`·`session.ts`·`PreparingIndicator.tsx`·`ReaderDock.tsx`·`samples/`·보호 대상 변경 0) ⑩ 기존 회귀 전체(e2e·Vitest·build·init_check 새 FAIL 0), 기존 단언 수정은 DEC-095·DEC-215 규칙(약화·삭제·skip 0, 전후 목록) ⑪ `docs/DEMO.md` 26행 상태 칸 문구만 ⑫ 스크린샷 `docs/evidence/T31/` ⑬ DEC-212~215가 구현과 일치, 코드에만 있는 결정 0 ⑭ **디자인 검토(사람 확인, PO)**: DR-06 §10 체크리스트 3개, 검토 환경 iPhone Safari(PR 미리보기) + 390·360px 브라우저. PASS 기록 전에는 `done` 아님.
- 연결: R2-006(DR-06 추가), FR-003(PRD Step 3 표시) (근거: PRD-R2 R2-006 · SPEC §12 · DR-06). Q-FR003-1~4(PW 표시 부분, DEC-212 해석), Q-NF-A11Y-1, Q-UI005-2, Q-UI-CACHE-1, Q-UI-CONTRAST-1, Q-NF-COMPAT-1, 회귀 Q-UI002-1, Q-FR004-3, Q-UI-DESIGN-1
- 선행: T30

### T26 · R2-002 이전 PDF 다시 열기: 브라우저 IndexedDB 저장·목록·삭제 (사용자 결정 2026-12-11, DEC-148·158·160)
- 내용: ① 문서를 열면 PDF를, 구간이 준비될 때마다 블록·`noTextPages`·그림 바이트를 IndexedDB(`flowreader`, 저장소 `documents`·`segments`·`assets`)에 자동 저장 ② 문서 열기 화면 목록(파일명·총 쪽수·마지막 연 시각·준비 구간, 최근순)과 항목별 삭제 ③ 목록에서 열면 저장 구간은 서버 요청 없이 그림(그림은 Blob URL), 원본 보기는 저장 PDF로 ④ 미준비 구간 요청 때 서버가 문서를 모르면 저장 PDF를 재업로드 후 그 구간만 요청(T25 흐름 재사용) ⑤ 시작 때 서버 `parserVersion`과 다른 저장 구간·그림 무효화(PDF·북마크 유지) ⑥ 저장 실패는 글자로 알리고 읽기 계속 ⑦ 기기 저장 안내 1줄(`open.notice.device`) ko·en. 북마크 저장 방식·문서 격리·구간 규칙·백엔드 API 불변(백엔드 변경 0). 새 화면 요소는 기존 토큰·컴포넌트만(DEC-160). 상세 `docs/tasks/T26.md`.
- 순서: T31 `done` 뒤(사용자 선택 2026-12-12로 T24 → T29 → T30 → T31 → T26. R2 기간에는 디자인 검토만 남은 `blocked`여도 착수, DEC-144·153·204·212).
- 완료 조건: ① [저장] 샘플 열기 → 1–5쪽 준비 → IndexedDB에 PDF 1·구간 1·그림 2, 다음 구간 뒤 구간 2·그림 3(바이트 크기 일치) ② [목록] 새로고침 뒤 목록 1건에 파일명·"총 11쪽"·마지막 연 시각·준비 구간(1–10쪽) 글자, 두 문서는 최근순 ③ [재열기 재변환 0] 서버를 새로 띄운 뒤(빈 캐시) 목록에서 열면 1–10쪽 블록이 정답표와 일치해 보이고 서버 로그 `open`·`segment_request`·`parse` 증가 0, 그림 표시, 원본 4쪽 왕복 가능 ④ [재업로드] 같은 상태에서 11쪽 구간을 요청하면 로그가 `open` 1 → `segment_request`·`parse`(11) 1, 1–10쪽 `parse` 0 ⑤ [북마크·격리] 재열기 뒤 4쪽 북마크 이동이 같은 문단, 두 번째 문서 목록에 첫 문서 북마크 0, 저장소의 다른 문서 구간이 섞이지 않음 ⑥ [무효화] 저장 `parserVersion`을 다른 값으로 바꾼 상태로 시작하면 그 구간·그림이 지워지고 PDF·북마크는 남음, 다시 열면 1–5쪽만 새로 `parse` ⑦ [삭제] 항목 삭제 뒤 목록·IndexedDB에서 그 문서 PDF·구간·그림 0, 다른 문서 불변, 북마크(localStorage) 유지 ⑧ [저장 실패] 저장을 실패하게 한 컨텍스트(쓰기 예외 주입, M 표기)에서 글자 안내·읽기 계속 ⑨ 안내 문구 ko·en, `role=status` 1곳, 390·360 × 라이트·다크 × ko·en 가로 넘침 0·목록 항목 터치 ≥ 44px·대비 4.5:1 ⑩ 기존 회귀 전체 통과·단언 약화 0, 새 패키지 0(필요하면 멈추고 보고), 백엔드 변경 0 ⑪ 배포 미리보기 주소에서 ③④를 한 번 재현(R) ⑫ **화면 확인(사람 확인, PO)**: 목록·삭제·안내를 390px·실기기(가능하면)로 확인.
- 연결: R2-002 (근거: PRD-R2 R2-002 · SPEC §12). Q-FR003-3(재변환 0 확장), Q-FR004-2·3, Q-NF-DATA-1(파서 버전 분리), Q-FR001-2(저장 PDF로 원본), Q-NF-A11Y-1, Q-NF-COMPAT-1 + 신규 초안 Q-R2-LIB-1·2·3
- 선행: T31

### T32 · R2-012 홈 화면 웹앱: 웹 앱 매니페스트·아이콘·standalone 표시·저장소 분리 안내 (사용자 결정 2026-12-13, DEC-218·219)
- 내용: ① `frontend/public/manifest.webmanifest`(`FlowReader`, `id`·`start_url`·`scope` `/`, `display: standalone`, `theme_color` = `--surface` 라이트, `background_color` = `--bg` 라이트, 아이콘 192·512·maskable 512) ② 아이콘 PNG 4개(위 3개 + `apple-touch-icon` 180)를 기존 `BookIcon`·기존 토큰 값으로 만들고 생성 스크립트 `scripts/build_app_icons.py`(Playwright + 시스템 Chrome, 새 설치 0) ③ `index.html`에 manifest·apple-touch-icon 링크, `theme-color`(라이트·다크), `apple-mobile-web-app-capable`·`mobile-web-app-capable`·`apple-mobile-web-app-title`·`apple-mobile-web-app-status-bar-style: default`, viewport `viewport-fit=cover`(기존 `env(safe-area-inset-*)`가 실제 작동) ④ 앱 테마에 맞춰 `theme-color` 동기화 ⑤ 홈 화면 앱은 Safari와 저장소·로그인이 따로라는 안내: 문서 열기 안내 상자에 항상 1줄, 비밀번호 화면에는 standalone일 때만 1줄(새 키 2쌍) ⑥ 백엔드는 `.webmanifest` MIME 명시 등록 1줄만(정적 파일은 이미 인증 밖, 비밀번호 예외 추가 0). 서비스 워커·오프라인·푸시·설치 배너 커스텀·화면 방향 고정·새 토큰·새 패키지는 범위 밖(PRD §9.3). 아이콘은 새 시각 자산이라 착수 전 사용자 확인(DEC-219, DEC-160 확장 해석 또는 DR-07). 상세 `docs/tasks/T32.md`.
- 순서: **사용자 확인 필요.** 권장 T26 `done` 뒤, T27 앞(T26 → T32 → T27 → T28). 이유: 목록(T26)을 standalone 인수 대상으로 쓰고 안내가 T26 안내 상자에 들어가므로 T26 뒤, 작업이 작고(프런트 위주, 백엔드 1줄) T27(가장 큰 작업)이 마감에 밀려도 R2-012를 지킬 수 있으며, 실기기 확인을 먼저 열어 T27·T28 PO 확인을 홈 화면 앱에서도 할 수 있다. 확인되면 메인 세션이 T27 선행을 T32로 바꾼다. R2 기간에는 화면 확인만 남은 `blocked`여도 착수(DEC-144·153).
- 완료 조건: ① [정적] 매니페스트 JSON 필드·값, 아이콘 4개 존재와 PNG 크기 = 선언(192·512·512·180), apple-touch-icon 불투명, 색 값이 기존 토큰과 같음(새 색 0) ② [서빙] 비밀번호 켠 실서버에서 쿠키 없이 매니페스트 200·`application/manifest+json`, 아이콘 200·`image/png`(index.html 폴백 아님), `/api/documents` 401 유지 ③ [Chrome 판정] 시스템 Chrome 영구 프로필에서 CDP `Page.getAppManifest` 오류 0·필드 일치, `Page.getInstallabilityErrors` 0(서비스 워커 요구가 나오면 FAIL로 멈춰 보고) ④ [head] 링크·메타 7종 1개씩, viewport에 `viewport-fit=cover` ⑤ [테마 색] 라이트·다크 전환과 새로고침에서 `theme-color` = 현재 테마 `--surface`, 전환 중 변환 0 ⑥ [안내] 문서 열기 안내 항상, 비밀번호 화면 안내는 standalone 흉내(M)일 때만, ko·en 문구, `role=status`·`aria-live` 수 변화 0 ⑦ [화면] 두 화면 390·360 × 라이트·다크 × ko·en 가로 넘침 0·잘림 0·대비 4.5:1 ⑧ [viewport 영향] 데스크톱 390·360에서 독·필·시트·스테이지 rect 전후 변화 0 ⑨ [기존 흐름] 같은 실서버에서 비밀번호 → 열기 → 1–5 → 원본 왕복 → 목록, 로그 Q-FR003-1 기준 ⑩ 회귀 전체 새 FAIL 0·단언 약화 0 ⑪ PR 미리보기(HTTPS)에서 ②③ 재현(R) ⑫ 범위: 서비스 워커 0, 패키지·lock 변경 0, 백엔드는 MIME 1줄과 새 테스트만, 보호 대상 불변 ⑬ DEC-218·219 일치·새 결정 기록 ⑭ **실기기 확인(사람 확인, PO)**: iPhone Safari 홈 화면 추가 → 아이콘·이름·주소창 없음·비밀번호 안내·로그인·열기·읽기·원본·목록·상태 표시줄/홈 인디케이터 겹침 0·재실행 뒤 로그인 유지·Safari 탭과 목록 분리·Safari 탭 독 위치, 안드로이드는 수행 시만(아니면 "미수행").
- 연결: R2-012 (근거: PRD-R2 R2-012 · SPEC §12). Q-UI-NOTICE-1, Q-R2-AUTH-1, Q-UI-CACHE-1, Q-UI001-1·2(테마 색), Q-UI002-1(안내 언어), Q-NF-A11Y-1, Q-NF-COMPAT-1, Q-NF-SEC-1(정적 공개 범위) 회귀 + 신규 초안 Q-R2-PWA-1·2·3
- 선행: T26

### T27 · R2-001 본문 검색 + R2-008 순서 무관 구간 로드 (사용자 결정 2026-12-11, DEC-149·150·159·160)
- 내용: [구간] 5쪽 고정 창 `[5k+1, min(5k+5, 총)]`을 유지하되 어느 창이든 사용자 조작(구간 칩·빈칸 버튼·검색 결과·북마크·다음 구간)으로 요청, 준비 안 된 구간 사이 빈칸("N–M쪽 준비 안 됨" + "이 구간 변환") 표시, "다음 구간" = 읽던 창 뒤 첫 미준비 창, 스크롤만으로 요청 0(DEC-159). [검색] 읽기 바 검색 버튼 → 검색 시트: 준비 구간(메모리·IndexedDB) 블록 정확 검색(변환 0), 미준비 쪽은 PDF.js 텍스트층 미리보기("미리보기(근사치)", 서버 요청 0), 미리보기 결과를 누르면 그 창만 변환 후 일치 블록으로 이동(없으면 쪽 구분 + 안내). 검색어는 서버·로그로 보내지 않음. 백엔드 API·캐시 키·로그 키 불변. ARCHITECTURE §2 갱신은 착수 전 메인 세션 몫. 상세 `docs/tasks/T27.md`.
- 순서: T26 `done` 뒤(R2 기간에는 디자인 검토만 남은 `blocked`여도 착수, DEC-144·153).
- 완료 조건: ① [순서 무관] 샘플 열기(1–5) 뒤 구간 칩으로 11쪽 창 요청 → `parse` 11쪽만, 6–10 `parse` 0, 화면에 1–5 · "6–10쪽 준비 안 됨" 빈칸 · 11 순서 표시, 빈칸 버튼 → 6–10만 `parse` 후 빈칸 사라짐 ② [자동 요청 0] 빈칸·문서 끝까지 스크롤해도 `segment_request` 증가 0 ③ [다음 구간] 순차로만 누르면 Q-FR003-1 결과와 같음(1–5 → 6–10, 11쪽 `parse` 0), 4쪽에서 11쪽만 준비된 상태면 다음 구간 = 6–10 ④ [정확 검색] 정답표의 4쪽 문단 고유 구절로 검색 → 준비 구간 결과 1건 이상, 누르면 그 블록이 뷰포트 안, 검색 동안 `parse`·`segment_request` 증가 0 ⑤ [미리보기] 1–5만 준비된 상태에서 8쪽에만 있는 구절 검색 → "미리보기(근사치)" 결과(8쪽), 서버 요청 0·`parse` 0. 누르면 6–10만 `parse` 1회 후 정답표의 해당 블록이 뷰포트 안 ⑥ [이동 실패] 텍스트층에만 있고 블록에서 못 찾는 경우(M 주입)에 쪽 구분 이동과 안내 글자 ⑦ 정규화(대소문자·공백·NFC)·2자 미만 안내·결과 상한 50과 "더 있음" 단위 테스트 ⑧ 결과 수·이동을 `role=status` 1곳으로 선택 언어로 알림, 시트 접근성(T23 규칙) ⑨ 390·360 × 라이트·다크 × ko·en 가로 넘침 0, 40조합 잘림·겹침 0(빈칸 요소 포함), 대비 수치 ⑩ 북마크 미준비 구간 이동(Q-FR004-3)·되읽기 `cache_hit`(Q-FR003-3)·재시도 중복 0(Q-FR003-4) 회귀, 기존 회귀 전체·단언 약화 0(DEC-030 기준 단언을 바꾸면 DEC-159와 전후 목록) ⑪ 배포 미리보기 주소에서 ①④⑤를 한 번 재현(R) ⑫ **화면 확인(사람 확인, PO)**: 검색 시트·결과 구분(정확/근사치)·빈칸을 390px·실기기(가능하면)로 확인.
- 연결: R2-001, R2-008 (근거: PRD-R2 R2-001·R2-008 · SPEC §12). Q-FR003-1~4, Q-FR004-3, Q-NF-SCALE-1, Q-NF-A11Y-1, Q-UI005-2, Q-NF-COMPAT-1 + 신규 초안 Q-R2-SEARCH-1·2, Q-R2-SEG-1
- 선행: T32

### T33 · R2-012 보완: 정적 화면 파일 캐시 헤더(배포 뒤 새 버전 반영) (사용자 결정 2026-12-13, DEC-235)
- 내용: 서비스 워커가 없는 홈 화면 앱·브라우저가 배포 직후에도 옛 `index.html`을 휴리스틱 캐시로 쓰지 않도록 `backend/app/main.py` `SpaStaticMiddleware`가 실제로 내보낸 파일 기준으로 `Cache-Control`을 붙인다: 정적 루트 `assets/` 안 실제 파일(Vite 해시 이름)은 `public, max-age=31536000, immutable`, 그 밖의 정적 응답(`index.html` 직접·`/`·SPA 폴백·없는 `/assets/*` 폴백, `manifest.webmanifest`, 아이콘)은 `no-cache`. GET·HEAD 같음, `ETag`·`Last-Modified`·`Content-Type` 현행 유지. `/api/*` 응답·그림 자산 `private, max-age=86400`·인증·쿠키·`Dockerfile` 불변, 프런트 변경 0, 304 구현·서비스 워커·새 버전 알림은 범위 밖. generator-backend 단독. 상세 `docs/tasks/T33.md`.
- 순서: T27 `done` 뒤, T28 앞(사용자 결정 2026-12-13, T27 → T33 → T28).
- 완료 조건: ① [pytest 경로별 헤더, M] 임시 빌드 폴더로 `/`·`/index.html`·`/reader`·`/some/deep/link`·`/assets`·`/assets/missing.js`·루트 밖 경로 → index 본문 + `no-cache`, 매니페스트·아이콘 4개 `no-cache`(Content-Type 현행), 해시 JS·CSS `public, max-age=31536000, immutable`, HEAD = GET, index `ETag`·`Last-Modified` 유지, 비밀번호 켠 상태 쿠키 없이 같은 정적 헤더·`/api/documents` 401 `auth_required`·401과 `/api/health` 응답에 `Cache-Control` 없음, 정적 미설정이면 `/` 404 현행. 헤더 줄을 빼면 FAIL함을 확인 ② [회귀] `pytest backend -m "not real"` 새 FAIL 0(기존 정적·그림 자산 캐시 단언 수정 0), 빌드 정적 서빙 e2e(T25·T26·T32 파일) 통과, `init_check` 새 FAIL 0, 단언 약화 0 ③ [로컬 실서버 R] 빌드 결과를 uvicorn `127.0.0.1:8015`(비밀번호 켬)로 띄우고 신규 `e2e_deployed/test_deployed_cache_headers.py` 통과(index.html에서 읽은 실제 해시 JS·CSS `immutable`, `/`·`/reader`·없는 자산 폴백·매니페스트·apple-touch-icon `no-cache`, 401·health에 `Cache-Control` 없음) ④ [PR 미리보기 R] 같은 테스트 + `curl -sI` 원문 증거, `test_deployed_webapp.py` 회귀 통과(주소 없으면 NOT TESTED) ⑤ [전제] `frontend/dist/assets/` 모든 파일 이름에 Vite 해시, `frontend/public/assets/` 없음 ⑥ [범위] 변경은 `main.py` 헤더 추가·신규 pytest·신규 e2e_deployed 파일뿐, 프런트·`segments.py`·인증·Dockerfile·패키지 변경 0, 보호 대상 불변 ⑦ DEC-235 일치·새 결정 기록. 사람 확인은 완료 조건 아님(선택 관찰: PO가 배포 뒤 홈 화면 앱을 완전히 닫았다 다시 열어 새 버전 반영 확인, 안 하면 "미수행").
- 연결: R2-012 보완(새 R2 ID 없음, DEC-235) (근거: PRD-R2 R2-012 · SPEC §12). Q-R2-PWA-1, Q-R2-DEPLOY-1, Q-R2-AUTH-1, Q-NF-SEC-1 회귀 + 신규 초안 Q-R2-PWA-4
- 선행: T27

### T28 · R2 배포본 최종 인수 (사용자 결정 2026-12-11, DEC-143·161)
- 내용: 운영 배포 주소에서 R2-001~008 전체와 1차 Must 9개 회귀를 실제 Docling(배포 컨테이너)·실제 브라우저(시스템 Chrome 390·360)·정답표·배포본 변환 로그로 판정하고, 휴대폰 실기기는 사람 확인으로 분리 기록한다. `e2e_deployed/`를 넓힌다(DEC-161). 남은 `blocked` 작업(T22~T27 디자인·화면 확인, T17)의 상태를 인계에 정리한다. 새 기능 0. 상세 `docs/tasks/T28.md`.
- 순서: T33 `done` 뒤(사용자 결정 2026-12-13로 T27 → T33 → T28. R2 기간에는 디자인 검토만 남은 `blocked`여도 착수, DEC-144·153). 마감 2026-12-14(월) 오후.
- 완료 조건: ① 배포 커밋이 `main` 최신 커밋과 같음(배포 화면 또는 health 응답·빌드 로그로 확인) ② 정답표 전수 대조: 배포본에서 1–5·6–10·11쪽 블록이 정답표와 정확 일치, `processedPages`가 요청 범위와 같음, 열기 시 `parse` 0, 되읽기 `cache_hit`·`parse` 0(Q-FR002-1, Q-FR003-1~4) ③ 브라우저 R(390·360): Q-FR001-1~3, Q-FR002-2~4, Q-FR004-1~3, Q-UI001~005, Q-UI-CACHE-1, Q-UI-INDEP-1 중 `e2e_deployed`로 옮긴 시나리오 통과(옮기지 못한 항목은 같은 커밋의 로컬 R 결과와 함께 사유 기록) ④ R2: 비밀번호·보관 안내·PR 미리보기·자동 배포(T25), 머리글 팝오버·문서 열기(T22), 몰입형 읽기·독·시트(T23), 원본 보기(T24), 재열기 재변환 0·삭제(T26), 검색·미리보기·순서 무관 로드(T27) 각각 배포본에서 1회 이상 통과 ⑤ 깨운 직후·따뜻한 상태 첫 구간 시간과 비용(사용량 화면) 기록(Q-NF-PERF-1) ⑥ 30분 삭제를 배포본에서 1회 관찰(마지막 접근 + 30분 뒤 `document_not_found`, 또는 잠든 뒤 삭제) ⑦ 실기기 사람 확인 기록(iPhone Safari·Android Chrome 중 수행한 것, 비밀번호→열기→읽기→다음 구간→검색→재열기→원본 왕복), 미수행이면 "미수행" ⑧ `QUALITY.md` 결과 표에 배포본 칸(메인 세션 기록용 초안)과 실패 항목 재현 절차 ⑨ 보호 대상 해시 불변·init_check 새 FAIL 0.
- 연결: R2-001~008 전체 (근거: PRD-R2 R2-001~008 · SPEC §12). Must 9개 Q-FR001~004·Q-UI001~005 전체 회귀, Q-UI-CACHE-1, Q-UI-INDEP-1, Q-NF-PERF-1, Q-NF-SEC-1, Q-NF-COMPAT-1, Q-NF-OPS-1 + 신규 초안 Q-R2-ACCEPT-1
- 선행: T33

### T34 · PLAN 목차화(PLAN·지시서 이중 정의 정리)
- 요약: PLAN을 작업 목차(제목·요약·선행·연결·지시서 링크)로 줄이고 작업별 범위·통과 기준의 정본을 지시서로 모으며, 기존 PLAN 원문은 지시서에 글자 그대로 옮긴다. 제품 코드 변경 0.
- 선행: 없음 (제품과 독립인 개발 운영, T28 `done` 뒤 사용자 결정 2026-12-14, DEC-255)
- 연결: 개발 운영(PRD 외). 지시서의 T34 전용 검사 K1~K14로 판정. 회귀 Q-NF-HANDOFF-1, Q-NF-HUMAN-WAIT-1. 제품 인수 결과를 바꾸지 않는다.
- 지시서: [docs/tasks/T34.md](tasks/T34.md)

### 조건부 (T13 이후, 시간이 남을 때만)
- C1 TXT, C2 Markdown (PRD §9.2): PDF·북마크 검증 완료 + 17:00 기능 동결 전 필수 QA 시간이 남을 때만, TXT → Markdown 순서. 착수 시 `DECISION`에 기록하고 PLAN에 작업을 추가한다.
- EPUB·DOCX·DOC, 본문 검색, 영속 이어읽기, 오프라인, 자동 선처리, 광고·크레딧: 범위 밖. 구현하지 않는다.
- R2 예외(사용자 결정 2026-12-11, DEC-143): 본문 검색은 T27(R2-001), 브라우저 저장 재열기는 T26(R2-002), Railway 서비스 1개 배포는 T25(R2-003)로 범위에 들어온다. 오프라인·자동 선처리·OCR·계정·서버 영구 저장·EPUB·DOC은 계속 범위 밖이다. R2-009 음성 읽기·R2-010 DOCX·TXT·Markdown은 T28 뒤 시간이 남을 때만(DEC-162).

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
| R2-009 PDF 음성 읽기(Web Speech API, 우선순위 7) | 조건부, 작업 미정(T28 뒤 시간이 남을 때만, DEC-162) | 미정 |
| R2-010 DOCX·TXT·Markdown 지원(우선순위 8) | 조건부, 작업 미정(T28 뒤 시간이 남을 때만, DEC-162) | 미정 |

## 4. 위험 순서 (먼저 검증할 것)

1. ~~샘플·정답표 부재 (T01)~~ — 해소됨. 단, 정답표를 파서 출력으로 고치지 말 것.
2. Docling의 쪽 범위 처리와 읽기 순서 (T02) — 실패 시 파서 교체가 이후 구조를 바꾼다.
3. 그림·캡션 연결과 그림 자산 추출 (T02, T05).
4. 설정 변경 중 읽던 블록 유지 (T11).
