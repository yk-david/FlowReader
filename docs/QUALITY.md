# QUALITY

근거: [PRD.md](../PRD.md) v1.2 §5.2, §14 각 기능의 인수 기준, §14.3 인수 절차, §15 비기능 요구사항.

## 0. 판정 규칙

- **R (Real)**: 실제 샘플 PDF(`samples/sample-11p.pdf`) → 실제 백엔드·실제 파서 → 실제 브라우저 화면. 정답표·파서 로그로 판정. **제품 인수는 R만 인정한다.**
- **M (Mock)**: 고정 JSON, 파서 스텁, 가짜 PDF 등으로 만든 입력. UI 로직 개발 중 회귀 방지용. 통과해도 **인수 증거가 아니다.** 테스트 이름에 `mock`을 붙이고 결과 표에 `M`으로 구분한다.
- 한 항목이 R로 통과하기 전에는 `done`이 될 수 없다. M만 통과한 항목은 `PROGRESS.md`에 "M만 통과"로 기록한다.
- 사전 조건(블로커): 샘플 PDF와 독립 정답표가 있어야 R 판정이 가능하다 (T01). 정답표는 **파서 실행 전 작성**하며, 파서 출력으로 정답표를 고치지 않는다. 정답표가 틀렸다면 변경 사유·시각을 `DECISION.md`에 남긴다.
- "추가 변환 0회"는 `GET /api/documents/{id}/log`의 `parse` 이벤트 수 증가가 0임으로 판정한다. `open`(열기·총 쪽수)은 변환으로 세지 않는다.
- 390px는 `viewport 390×844`의 Playwright(Chromium)로 측정. 360px·실기기는 별도 열에 기록, 미수행이면 "미수행".

## 1. 기능 요구사항

도구: PW = Playwright, PY = pytest(API·로그), VT = vitest(단위).

### FR-001 PDF 가져오기와 원본 확인
| ID | 기준 (PRD) | 방법 | 판정 |
|---|---|---|---|
| Q-FR001-1 | 11쪽 예제를 열면 총 11쪽으로 표시되고 첫 구간을 읽을 수 있다 | PY: `POST /documents` → `totalPages==11`, 로그에 `open`만 / PW: 화면에 "11" 표시, 첫 구간 문단 보임 | R |
| Q-FR001-2 | 지정한 그림의 출처를 누르면 정답표의 원본 쪽이 열리고, 돌아오면 같은 그림을 찾을 수 있다 | PW: 출처 클릭 → 원본 화면의 쪽 번호 == 정답표, 복귀 후 해당 그림 요소가 뷰포트 안 | R |
| Q-FR001-3 | 지원하지 않는 입력은 읽기 완료로 표시하지 않고 원본 확인 또는 재선택 경로 제공 | PY: 비PDF·손상·암호화 → 각 오류 코드 / PW: 오류 문구와 "다른 파일 선택" 경로, 읽기 화면 미진입 / 텍스트층 없는 쪽은 원본 안내 | R (오류 입력 파일은 자체 제작) |

### FR-002 모바일 한 열 읽기
| ID | 기준 | 방법 | 판정 |
|---|---|---|---|
| Q-FR002-1 | 검사 대상 문단 ID가 독립 정답표와 순서·개수까지 일치 | PY: 실제 `[1–5]` 응답 블록의 문단 순서·개수를 정답표와 비교(정확 일치) | R |
| Q-FR002-2 | 390px 세로에서 본문 가로 스크롤 없음(0px) | PW: 본문 컨테이너 `scrollWidth - clientWidth == 0`, 문서 `scrollWidth ≤ 390` | R |
| Q-FR002-3 | 지정한 그림과 캡션 한 쌍이 함께 보임 | PW: 정답표의 그림 요소와 캡션 요소가 같은 뷰포트 높이 안에, 캡션이 그림 바로 아래, 그림 가로세로 비율 원본과 ±1% | R |
| Q-FR002-4 | 판독이 어려운 요소의 원본 쪽을 열 수 있다 / 예시 데이터 화면은 통과 증거에서 제외 | PW: 블록의 원본 쪽 보기 진입점 존재(문단·그림 각 1건) / 결과 표에서 M 제외 확인. **T15(DEC-091, 사용자 결정 2026-12-10) 이후** "문단 진입점"은 "그 문단이 속한 쪽의 쪽 머리 버튼"으로 읽고 Q-UI-PAGEENTRY-1이 판정한다(그림·텍스트층 없는 쪽 진입점은 그대로) | R |

### FR-003 구간 변환과 세션 캐시
| ID | 기준 | 방법 | 판정 |
|---|---|---|---|
| Q-FR003-1 | 빈 캐시에서 열면 1–5쪽만 변환, 버튼 1회에 6–10쪽만 추가, 10쪽에서 멈추면 11쪽 변환 0회 | PY: 로그의 `parse.processedPages` 합집합이 `[1..5]` → 버튼 후 `[1..10]`, 11 포함 `parse` 0건 / PW: 같은 시나리오를 UI로 | R |
| Q-FR003-2 | 파일 열기·총 쪽수 조회와 실제 변환은 별도 이벤트이며, 요청 범위와 실제 처리 쪽을 기록 | PY: `open` 시점 `parse` 0건, `parse.inputPages == end-start+1`, `processedPages == [start..end]`. 입력 PDF 쪽 수와 파서 결과 쪽 수가 같음 | R |
| Q-FR003-3 | 첫 구간 복귀 시 캐시 재사용이 기록되고 추가 변환 0회. 같은 파일·절차로 재확인 가능 | PY: 복귀 요청 후 `cache_hit` 증가, `parse` 증가 0 / 새 서버 프로세스(빈 캐시)에서 같은 절차 한 번 더 | R |
| Q-FR003-4 | 마지막 구간 명시 요청 시 11쪽만 처리. 실패 후 앞 구간 읽기 가능, 재시도해도 블록 중복 없음 | PY: `[11–15]` 요청 → `processedPages==[11]` / 실패 주입(파서 예외)은 M으로 단위 검증, 실제 실패 1건은 R(잘못된 구간) 후 재시도 → `blockId` 중복 0 | R (실패 주입 단위는 M, 구분 표기) |

### FR-004 문단 북마크
| ID | 기준 | 방법 | 판정 |
|---|---|---|---|
| Q-FR004-1 | 북마크 추가 시 현재 PDF 목록에 1회 나타남, 선택하면 이동, 해제하면 사라짐 | PW: 4쪽 문단(정답표 지정) 추가×2회 클릭 시도 → 목록 1건 / 선택 시 같은 문단이 뷰포트 안 / 해제 → 0건. **T16(DEC-097, 사용자 결정 2026-12-10) 이후** "문단 버튼 클릭"은 "문단을 선택해 뜬 막대의 추가 버튼 클릭"으로 읽고, "추가×2회"는 "같은 문단을 두 번 선택해 추가 시도(두 번째는 해제 버튼) → 목록 1건"으로 읽는다. 판정 Q-UI-SELBM-1 | R |
| Q-FR004-2 | 같은 브라우저에서 같은 PDF를 다시 열고 글꼴·크기·줄 간격을 바꿔도 같은 문단 / 다른 PDF 목록에 없음 | PW: 북마크 → 페이지 새로고침 → 같은 파일 재선택 → 선택 → 문단 텍스트 == 정답표. 설정 3종 변경 후 같은 문단. 다른 PDF 열면 목록 0건 | R (다른 PDF는 자체 제작 2번째 샘플, 쪽수 자유) |
| Q-FR004-3 | 저장·목록 열기 동안 추가 변환 0회. 선택 시 준비된 구간은 캐시, 미준비 구간은 해당 구간만 요청 | PY: 추가/목록 조작 구간의 `parse` 증가 0 / 새로고침 후 4쪽 북마크 선택 → `parse`는 `[1–5]` 하나만, 6–10·11쪽 0 | R |

## 2. 인터페이스 요구사항

| ID | 기준 | 방법 | 판정 |
|---|---|---|---|
| Q-UI001-1 | 저장값 없으면 기기 테마를 따르고, 선택하면 즉시 반영 | PW: `colorScheme: light/dark` 각각으로 새 컨텍스트 → `data-theme` 확인 / 토글 후 배경 색 변화 | R |
| Q-UI001-2 | 테마 변경 시 언어·읽던 위치·보기 모드·준비 구간 유지, 새로고침 복원 **R2 해석(DEC-152, T24)**: 원본 보기 화면에는 테마·언어 메뉴가 없다. "원본 보기에서 변경 후 복귀"는 "읽기 화면(또는 문서 열기 화면)에서 바꾼 뒤 원본 보기로 갔다가 돌아와도 같은 블록·같은 언어/테마·준비 구간 유지·`parse` 증가 0, 원본 화면은 바뀐 테마·언어로 그려짐, 새로고침 복원"으로 판정한다. 측정 기준 수치는 그대로(DEC-095, 단언 수 감소 0). | PW: 4쪽 읽는 중 테마 변경 → 같은 블록, 같은 언어, `parse` 증가 0 → 새로고침 후 테마 유지 | R |
| Q-UI002-1 | 저장값 없으면 기기 언어와 무관하게 한국어, 영어 선택 시 메뉴·버튼·상태·오류·접근성 레이블이 즉시 영어 | PW: `locale: en-US`로 열어도 ko / 전환 후 화면 문구와 `aria-label`이 사전의 en 값. 사전 ko·en 키 집합 일치 VT | R (+VT는 M 아님, 단위) |
| Q-UI002-2 | 언어 변경 시 테마·읽던 위치·보기 모드·준비 구간 유지, 새로고침 복원, PDF 본문은 원래 언어 **R2 해석(DEC-152, T24)**: 원본 보기 화면에는 테마·언어 메뉴가 없다. "원본 보기에서 변경 후 복귀"는 "읽기 화면(또는 문서 열기 화면)에서 바꾼 뒤 원본 보기로 갔다가 돌아와도 같은 블록·같은 언어/테마·준비 구간 유지·`parse` 증가 0, 원본 화면은 바뀐 테마·언어로 그려짐, 새로고침 복원"으로 판정한다. 측정 기준 수치는 그대로(DEC-095, 단언 수 감소 0). | PW: 위 Q-UI001-2와 동일 방식 / 본문 텍스트가 변하지 않음 | R |
| Q-UI003-1 | 저장값 없으면 산세리프, 세리프 선택 시 한글·영문에 즉시 적용 | PW: 본문·캡션 `font-family` 계열 확인, 한글·영문이 섞인 문단 | R |
| Q-UI003-2 | 글꼴 변경 후 원본을 왕복해도 같은 블록, 추가 변환 0회, 새로고침 복원 | PW + 로그 | R |
| Q-UI004-1 | 기본 18px, 2px 단위 16~24, 16px에서 줄이기·24px에서 키우기 비활성, 기본값 복원 18px | PW: 버튼 상태·`font-size` 계산값(본문), 캡션 크기가 본문에 비례 | R |
| Q-UI004-2 | 모든 단계에서 390px 가로 넘침 0px, 읽던 블록 유지, 새로고침 복원 | PW: 5단계 × 넘침 측정, 앵커 블록 뷰포트 안 | R |
| Q-UI005-1 | 본문·캡션 각자 글자 크기의 1.6배로 시작, 1.4·1.6·1.8·2.0 즉시 적용, 기본값 복원 1.6 | PW: `line-height` 계산값 / 글자 크기 바꿔도 배수 유지 | R |
| Q-UI005-2 | 390px에서 24px·2.0배 포함 모든 글꼴·크기·줄 간격 조합에 잘림·겹침 없음, 새로고침 복원 | PW: 2 × 5 × 4 = 40조합 순회, 각 조합 넘침 0px, 그림 캡션 박스가 인접 요소와 겹치지 않음(`getBoundingClientRect` 교차 검사) | R |
| Q-UI-CACHE-1 | (§14.2) 어느 읽기 설정을 바꿔도, 원본을 왕복해도 같은 블록이 남고 추가 변환 0 | PW: 설정 5종 각각 변경 → 같은 블록 + `parse` 0 | R |
| Q-UI-DESIGN-1 | (T14, DEC-086·088) 화면 3종이 PRD 11쪽·21쪽 시안의 모양(크림/어두운 갈색 바탕, 청록·살구 주 버튼, 테라코타 라벨, 세리프 화면 제목, 카드, 아이콘)을 따르고, 시안에 없는 기능을 추가하지 않음 **R2 해석(DEC-141, T22~T24)**: 모양 기준은 `docs/design/DESIGN.md`와 DR-03(포커스 잉크). 증거 `docs/evidence/T22/`. | PW: 라이트·다크 × ko·en × 390px(및 360px) × 문서 열기·한 열 읽기(구간 패널·북마크 목록 펼침·읽기 설정 패널 포함)·원본 보기 스크린샷을 `docs/evidence/T14/`에 저장, PRD 11·21쪽 렌더와 나란히 사람이 검토(스크린샷 판정은 사람 검토이며 자동 단언은 토큰 적용 확인까지) + 마크업 diff에 testid·aria·i18n 키 변경 0 | R (모양 일치 판정은 사람 검토, 자동 판정 아님을 결과에 표기) |
| Q-UI-CONTRAST-1 | (T14) 두 테마의 본문·UI 글자 대비 4.5:1 이상, 경계·초점 표시·막대 등 비글자 3:1 이상. 상태는 색만으로 구분하지 않음 | PW: 주요 요소의 계산된 글자색과 실제 배경색(투명도 합성)으로 WCAG 대비 비를 계산해 `docs/evidence/T14/contrast.json`에 기록, 요소 목록·수치 공개. 비활성 버튼은 면제하되 수치 기록 | R |
| Q-UI-STICKY-1 | (T14, DEC-087) 고정된 머리글이 본문 첫 줄·원본 복귀 착지·북마크 이동 착지·읽기 설정 버튼을 가리지 않고, 높이 상한을 지키며, 설정 변경 앵커 오차가 유지됨 **R2 해석(DEC-141, T22)**: 머리글은 52px 1줄로 상시 고정(DR-03 1단계). 몰입형 숨김은 T23에서 같은 의미로 다시 읽는다. 증거 `docs/evidence/T22/`. **R2 해석(DEC-141, T23)**: "고정 영역"은 **표시 상태의** 상단 바(52px, 높이 ≤ 120px 상한 유지)와 하단 독. 착지 블록 상단 ≥ 상단 바 하단은 프로그램 스크롤 뒤 300ms 숨김 잠금 동안 판정. 숨김 상태에서는 상·하단 바가 뷰포트 밖이고 진행선·미니 배지 외 고정 요소가 본문과 교차 0. `reading-toggle`은 독 설정 칸(`reading-settings-toggle`)으로 읽는다. 앵커 오차 ≤ 2px·가로 넘침 0은 그대로. 증거 `docs/evidence/T23/`. | PW: 스크롤 후 고정 영역이 뷰포트 상단에 있고 높이 ≤ 120px(390·360px), `scrollIntoView` 착지 블록 상단 ≥ 고정 영역 하단, 설정 변경 전후 앵커 위치 오차 ≤ 2px, 고정 영역과 `reading-toggle`·버튼 bounding rect 교차 0, 24px·2.0배·ko/en 조합에서 가로 넘침 0 | R |
| Q-UI-PAGEENTRY-1 | (T15, DEC-091~093) 원본 진입은 쪽 머리 버튼 1개(쪽당)·그림 출처 버튼·텍스트층 없는 쪽 안내 버튼뿐이며(문단·제목·캡션 버튼 0), 각각 정답표 쪽을 열고, 어느 쪽을 보다 와도 복귀 앵커가 정의된 블록·쪽 구분으로 돌아오며, 변환·로그 증가 0 | PW(실제 서버·샘플): `open-original` 개수 = (텍스트층 있는 쪽 수 + 그림 수 + noText 쪽 수), `data-entry-kind` ∈ {page, figure, no-text}, 쪽 버튼 → 원본 쪽 번호가 `data-page`와 일치 → `<` `>` 후 복귀 → 진입 순간 읽던 블록이 뷰포트 안(그림은 같은 그림), 로그 parse·segment_request·open·cache_hit 증가 0 | R |
| Q-UI-BMCOMPACT-1 | (T15, DEC-094) 문단 북마크 토글이 문단당 한 줄·본문 폭 손실 없이 붙고(오른쪽 정렬 아이콘+짧은 글자), 상태는 글자·`aria-pressed`로 구분되며, 24px·2.0배·ko/en·두 테마·390/360px에서 잘림·겹침·가로 넘침 0, 터치 영역 ≥ 44px | PW: 북마크 토글 높이·폭 ≥ 44px, 다음 블록과 bounding rect 교차 0, `.reader` 문단 폭이 변경 전과 같음, 40조합 단언 불변, 변경 전·후 `reader-body` 높이 수치 기록 | R (T16 이후 문단 토글은 Q-UI-SELBM-1로 대체, 이 ID의 결과는 T15 시점 기록으로 보존) |
| Q-UI-A11Y-MOTION-1 | (T16, DEC-096) `prefers-reduced-motion: reduce`에서도 대기 표시가 "살아 있음"을 보이되 이동·확대 없음: 막대는 불투명도만 느리게(주기 ≥ 2s) 변하고 `transform` 변화 0, 글자·`role=status` 1곳·`aria-hidden` 막대·퍼센트·`progressbar` 없음 | PW(실제 서버, `emulate_media(reduced_motion="reduce")`, 라이트·다크 × ko·en): 막대 `animation-name`이 이동용이 아님·`animation-duration` ≥ 2s·`iteration-count` infinite, 300ms 이상 간격 샘플에서 `transform` 동일하고 `opacity` 최댓값−최솟값 ≥ 0.4, 막대 폭 = 트랙 폭, 줄무늬(`repeating-linear-gradient`) 0, 글자·알림 1회·`role` 구조 불변, reduce 아닐 때 이동 애니메이션 유지. 실기기 폰에서 깜박임이 보이는지는 사람 검토 | R (실기기는 사람 검토, 미수행이면 "미수행") |
| Q-UI-SELBM-1 | (T16, DEC-097~099, DEC-094 대체) 본문 선택 시 북마크 막대가 뜨고 문단 단위 추가·해제가 되며, 문단마다 북마크 버튼 0, 북마크된 문단은 아이콘 표식(보이는 글자 없음, 사용자 결정)과 접근성 이름으로 상태 구분, 선택 없는 추가 경로는 사용자 결정으로 제외(2026-12-10, DEC-097), 막대·표식이 본문·고정 머리글(92px)·읽기 설정 버튼·패널을 가리지 않고 변환·로그 증가 0 **R2 해석(DEC-141, T23)**: "고정 머리글(92px)·읽기 설정 버튼·패널"은 "상단 바(52px)·하단 독·바텀시트"로, "보이는 글자 없음"은 DEC-137에 따라 "배지 글자 `북마크됨`/`Bookmarked` + 접근성 이름"으로 읽는다(DEC-099의 표식 부분 대체). 선택 없는 추가 경로 제외(DEC-097)와 나머지 단언은 그대로. 증거 `docs/evidence/T23/`. | PW(실제 서버·샘플, 선택은 `Selection`/`Range`로 만들어 `selectionchange` 발생): 단일 문단·여러 문단(시작 문단 1건)·제목만(버튼 없음, 안내)·캡션만 선택, 이미 북마크된 문단(막대 "북마크 해제"·표식 `aria-label`), 표식 탭 해제·목록 해제(`bookmark-add-current`는 사용자 결정으로 제외, 검증 없음), 선택 해제 시 막대 숨김, `bookmark-toggle-block` 0개, 막대·표식과 고정 머리글·`reading-toggle`·`reading-panel`·다음 블록 bounding rect 교차 0, 터치 ≥ 44px, 390·360px 가로 넘침 0, 40조합 잘림·겹침 0, 로그 `parse`·`cache_hit`·`segment_request`·`open` 증가 0, 설정 변경·원본 왕복·북마크 이동 후 같은 문단. 실제 터치 선택·네이티브 선택 도구 겹침·TalkBack·VoiceOver는 사람 검토 | R (터치 선택·보조기기는 사람 검토/NOT TESTED) |
| Q-UI-NOTICE-1 | (T17, DEC-105) 파일 선택 화면에 사용자 지정 삭제 안내 문구가 ko·en으로 보이고(영어는 PRD 작성자 검토 대기), 안내가 현재 구현과 사실이며(정상 종료 시 세션 폴더 삭제, 강제 종료 시 잔존), 알림 영역을 추가하지 않고, 390·360px·24px·두 테마에서 가로 넘침·잘림·겹침 0, 글자 대비 4.5:1 **R2(T25, DEC-156)**: 배포본 문구는 "서버 임시 보관, 마지막 접근 후 30분 미사용 시 삭제"로 바뀌며 사실 확인 기준도 그 동작으로 바뀐다. | PW(실제 서버): `open-retention-notice` 글자가 사전 문구와 일치(ko·en 전환), `role`·`aria-live` 없음·`role=status` 1곳 유지, 오류 표시 중에도 유지, 읽기 화면에는 없음, 넘침 0·`getBoundingClientRect` 겹침 0(버튼·오류 문구), 대비 수치를 `docs/evidence/T17/contrast.json`에 기록 + PY: 정상 종료 시 세션 폴더 삭제(기존 T04a·T13 증거와 같은 방식으로 한 번 재확인) | R |
| Q-UI-INDEP-1 | (§14.2) 다섯 설정은 독립 적용·독립 저장, 저장 제한 브라우저에서도 현재 화면에는 적용 | VT: 저장소 키 5개 분리 / PW: `localStorage` 쓰기를 막은 컨텍스트에서 변경이 화면에 반영 | R (저장 차단은 브라우저 컨텍스트 조작) |

## 3. 비기능 요구사항 (§15)

| ID | 항목 | 방법 | 판정 |
|---|---|---|---|
| Q-NF-PERF-1 | 파일 선택~첫 본문 표시 시간 기록(첫 열기·되읽기 따로, 기기·파일·캐시 상태 병기). 목표치는 첫 실측 후 | PW: 시각 측정값을 결과 표에 기록. **합격/불합격 아님, 기록 존재 여부로 판정** | R |
| Q-NF-SEC-1 | 자체 제작/사용 권한 PDF만 사용. 로그에 문서 ID·처리 쪽수만, PDF 원문 없음 | PY: 로그 JSON 키 허용 목록 검사 + 문자열 값에 샘플 본문 부분 문자열이 없음 / 샘플 출처 문서 기재 | R |
| Q-NF-SCALE-1 | 쪽 범위 단위 요청, 마지막 구간은 남은 쪽에 맞춤 | PY: `[11–15]`→`[11]`, 범위 시작이 총 쪽수 초과 → `range_invalid` | R |
| Q-NF-STAB-1 | 다음 구간 준비 실패에도 현재 본문 보존, 중복 요청·재시도에서 같은 문단 두 번 표시 안 함 | PW: 실패 응답을 가로챈 상태에서 본문 유지 확인(M) + PY: 동일 구간 동시 요청 2개 → `parse` 1건(R) | R+M 구분 |
| Q-NF-A11Y-1 | 두 테마 모두 준비 중·완료·실패를 글자로 표시하고 선택한 언어로 보조기기에 알림. 모든 읽기 설정 조합에서 줄바꿈·캡션 잘림 없음 | PW: `aria-live` 영역 텍스트가 선택 언어 / 상태 문구가 색 없이 텍스트로 존재 / UI005-2와 동일 조합 | R |
| Q-NF-COMPAT-1 | 모바일 웹, 인수 390px, 360px·실기기 별도 기록 | PW: 360×800도 FR-002·UI005 넘침 검사 실행하여 별도 칸 기록. 실기기는 수행하지 않았으면 "미수행" | R |
| Q-NF-DATA-1 | 테마·언어·글꼴·크기·줄 간격 각각 저장, 북마크는 문서별 브라우저 저장, 변환 캐시는 세션 안 검증, 문서 ID·변환기 버전이 다르면 결과를 섞지 않음, 원본 쪽 번호 보존 | PY: parserVersion을 바꿔 같은 문서 재요청 → `cache_hit` false / 쪽 번호 정답표 일치 / 다른 문서 ID 캐시 비공유 | R |
| Q-NF-OPS-1 | 시연 환경에서 같은 샘플·실행 방법으로 재구동 | 새 터미널에서 문서 명령만으로 기동·시나리오 통과, 소요 기록 | R |
| Q-NF-UPLOAD-1 | (T17, DEC-104·109) 30 MiB(31,457,280 B) 이하는 열리고, 서버에 초과 요청이 도착하면 413 `file_too_large`로 거절된다. 서버는 본문을 다 읽기 전에 거절(`Content-Length` 선검사·스트리밍 누적 검사)하고 세션 폴더·임시 파일·로그에 아무것도 남기지 않는다(문서 ID·파일 이름 없음). 브라우저에서 초과 파일을 선택하면 전송 없이 선택한 언어로 안내하고, 기존 415·422 오류가 바뀌지 않는다. | PY(unit): reportlab로 만든 유효 PDF에 `%` 주석 패딩으로 정확한 바이트 크기(상한 직전 −1·정확히 상한·상한+1·상한+64KiB 초과)의 파일을 임시 폴더에 생성 → 201·201·413·413, 413 본문 `{"error":{"code","message"}}`·파일 이름 미포함, 헤더 거짓·청크 전송(`Content-Length` 없음) 본문 → 413과 소비 바이트 상한(한도 + 한 청크) 이하, 413 뒤 세션 폴더·`%TEMP%` 임시 파일·로그 증가 0, 비PDF 31MiB → 413(크기 우선), 비PDF 소형 415·0바이트 415·손상 422·암호화 422 불변 / PW(실제 서버·시스템 Chrome 390px): 상한+1 및 45 MiB 선택 → 업로드·구간 요청 0, `open-error` `data-code="file_too_large"`·ko/en 문구·읽기 미진입, "다른 파일 선택"으로 정상 샘플 열림 / 실제 HTTP(Vite 프록시): 상한+1 직접 전송 → 413 및 정확한 오류 JSON. 두 거절 경로 모두 복구 전 서버 로그·`%TEMP%\flowreader-*` 파일 목록 불변 | R (생성 파일은 임시·비커밋) |
| Q-NF-TUNNEL-1 | (T17, DEC-103·106) 터널 주소의 Host(`*.trycloudflare.com`)를 프런트 서버가 허용하고 다른 Host는 계속 막으며, 기존 `127.0.0.1`·`--host 0.0.0.0` 폰 접속·e2e 하네스·`/api` 프록시가 그대로이고, 실제 `cloudflared` quick tunnel로 연 외부 주소에서 `/api/health`와 화면이 응답 | HTTP(`curl.exe`): 선택한 서버(preview 4173 및 dev 5173)에 `Host: x.trycloudflare.com` → 200, `Host: evil.example` → 403, 기본 `127.0.0.1` Host → 200, `/api/health` 프록시 200 / 실제 터널(R, Evaluator가 직접 실행하고 즉시 종료): `cloudflared tunnel --url http://127.0.0.1:<포트>`가 출력한 `https://*.trycloudflare.com` 주소로 `/api/health` 200·`/` HTML 200, 가능하면 시스템 Chrome(390px)으로 그 주소에서 샘플 PDF 열기·첫 구간 표시, 종료 후 터널·서버 포트 정리 확인. 폰에서 터널 주소 접속은 사람 검토 | R (폰 접속은 사람 검토/미수행 표기) |
| Q-NF-EVENT-1 | (T17, DEC-107) `docs/DEMO.md` "체험 행사(터널 공유)" 절의 명령·순서만으로 기동·터널 열기·주소 확인·워밍·종료가 재현되고, 경고(주소 변동·로그인 없음·공개)와 개발자 메모(서버 용량 미측정)가 명시됨 | 문서 점검(항목 체크리스트: 기동 명령 2, cloudflared 명령, 주소 확인법, 사전 워밍, 참가자 안내(샘플 공유·캐시 공유·권한 있는 PDF만·30MB), 종료 절차(터널 먼저), 임시 폴더 확인, 당일 요령 2~3줄, 경고, 개발자 메모) + 새 PowerShell에서 문서 명령 그대로 실행해 재현(Evaluator) | R (문서 재현) |

### 개발 운영 검증

| ID | 검증 기준 | 검증 방법 | R/M |
|---|---|---|---|
| Q-NF-STARTCHECK-1 | (T18) macOS·WSL2에서 시작 상태를 읽기 전용으로 확인 | 두 환경에서 `./init.sh --check` 실행, 도구·캐시·보호·문서·WIP 출력과 종료 코드 기록. 포트 표시를 독립 조회와 대조하고 점유 시 실패나 강제 종료가 없음을 확인. 쓰기·설치·네트워크·테스트·서버 기동 없음 확인 | R (시뮬레이션은 M) |
| Q-NF-HUMAN-WAIT-1 | (T18) 필수 사람 확인은 같은 작업 ID로 대기·재판정. 자동 검증 전부 PASS·미해결 FAIL 없음·지정된 사람 확인만 남음·사용자 명시 승인 시에만 `blocked`로 독립 작업에 양보 | 대기 사유·확인 주체·증거·누적 FAIL·재개 조건, WIP≤1, 선행 조건 유지, 이전 PASS 적용 범위와 변경 영향 검증, 모든 필수 조건 PASS 후 완료를 대조 | R (운영 문서) |
| Q-NF-HANDOFF-1 | (T18) 현재 인계가 기존 평가 이력과 단일 기록 책임을 보존 | 현재 작업 ID·마지막 평가·누적 전체 FAIL·남은 항목·증거 경로·다음 단계를 실제 WIP과 대조 | R (운영 기록) |

## 3a. 2차 요구사항 (PRD-R2, 2026-12-11)

근거는 [PRD-R2 §3](PRD-R2.md#3-2차-범위와-요구사항)과 [SPEC §12](SPEC.md#12-2차-요구사항-r2)의 같은 ID다. 문구 초안은 각 작업 지시서(T25~T28)에서 옮겼다. 조건부 R2-009·R2-010의 검증 ID는 착수 때 만든다.

| ID | 항목 | 방법 | 판정 |
|---|---|---|---|
| Q-R2-DEPLOY-1 | (T25, DEC-145·154) 배포본(서비스 1개)이 정적 화면과 `/api`를 함께 내고, 이미지에 Docling 2.157.0과 모델이 포함되어 실행 중 다운로드가 없으며, 배포본 첫 구간이 정답표와 정확 일치하고 로그 `processedPages`가 요청 범위와 같다. | 방법: `e2e_deployed`(배포본 R) + 빌드 로그. 판정 R. | R |
| Q-R2-AUTH-1 | (T25, DEC-146·155) 비밀번호 설정 시 `/api/health`·`/api/session` 밖 API는 쿠키 없이 401, 맞는 비밀번호 뒤 정상, 비밀번호·쿠키 값이 로그·본문에 없고, 미설정 시 기존과 같다. | 방법: PY + PW(로컬) + 배포본. 판정 R. | R |
| Q-R2-RETENTION-1 | (T25, DEC-147·156) 문서별 마지막 접근 후 30분 미사용 시 원본·그림·로그·캐시 삭제, 접근 시 갱신, 변환 중 비삭제, 잠들 때 삭제, 만료 뒤 클라이언트 재업로드로 미준비 구간만 변환하고 화면의 준비 구간은 재변환 0. | 방법: PY(가짜 시계) + PW(짧은 보관 시간) + 배포본 관찰. 판정 R(가짜 시계 단위는 M 아님, 단위). | R |
| Q-R2-LIB-1 | (T26, DEC-148·158) 연 문서의 PDF·준비 구간·그림이 브라우저에 저장되고 목록(파일명·총 쪽수·마지막 연 시각·준비 구간)에 보이며, 서버가 문서를 모르는 상태에서도 목록에서 열면 저장 구간을 서버 요청·`parse` 0으로 보이고 블록이 정답표와 일치 | PW(실제 서버 재기동). R. | R |
| Q-R2-LIB-2 | (T26) 직접 삭제 시 그 문서 저장분만 0, 다른 문서·북마크 불변, 파서 버전이 다르면 저장 구간·그림 무효화, 저장 실패 시 글자 안내·읽기 계속 | PW + VT(실패 주입 M). R(+M 구분). | R |
| Q-R2-LIB-3 | (T26, DEC-156) 서버가 문서를 잊은 뒤 미준비 구간 요청은 저장 PDF 재업로드 1회 후 그 구간만 `parse`, 같은 `documentId`·북마크 유지 | PW + 로그. R. | R |
| Q-R2-SEG-1 | (T27, DEC-150·159) 5쪽 고정 창을 순서와 무관하게 사용자 조작으로만 요청하고, 요청한 창만 `parse`, 미준비 창 사이 빈칸 표시, 스크롤로 요청 0, 순차 사용 시 Q-FR003-1과 같은 결과 | PY 로그 + PW. R. | R |
| Q-R2-SEARCH-1 | (T27, DEC-149) 준비 구간 정확 검색 결과로 해당 블록 이동, 검색 동안 `parse`·`segment_request` 0, 검색어 비전송 | PW + 로그. R. | R |
| Q-R2-SEARCH-2 | (T27, DEC-149·159) 미준비 쪽은 텍스트층 미리보기("근사치" 표시, 서버 요청 0), 결과를 누르면 그 창만 `parse` 후 정답표 블록으로 이동, 못 찾으면 쪽 구분 + 안내 | PW + 로그(+VT M). R(+M 구분). | R |
| Q-R2-LIGHTBOX-1 | (T30, R2-011, DEC-204~208) 한 열 읽기에서 본문 그림을 누르면 화면 이탈 없이 라이트박스가 열리고, 100·160·220% 확대, 준비 구간 그림 이전·다음 넘기기(버튼·키보드 ← →), 닫기(ESC·닫기·빈 배경) 뒤 연 그림으로 초점 복귀, `원본 N쪽` 왕복 복귀가 되며, 열고 닫고 넘기는 동안 `/api/` 요청·`open`·`segment_request`·`parse`·`cache_hit` 증가 0, 본문 `scrollY` 변화 0, 안 C 바 상태 불변, 새 토큰 대비 글자 4.5:1·비글자 3:1, 40조합 넘침 0 | PW(실제 서버·샘플 PDF·시스템 Chrome, 390·360 × 4환경): 1–5쪽 그림 2장·6–10쪽 준비 뒤 3장으로 넘기기, 로그 전후 비교, `scrollY` 전후 비교, 계산 스타일 대비. iPhone Safari `<dialog>`·스크롤 잠금은 PO 확인 | R |
| Q-R2-PWA-1 | (T32, DEC-218·219): 배포 주소의 웹 앱 매니페스트를 Chrome이 오류 0으로 읽고(`Page.getAppManifest`) 설치 가능성 오류 0(`Page.getInstallabilityErrors`), 매니페스트·아이콘 4개가 인증 없이 올바른 `Content-Type`으로 서빙, 아이콘 크기가 선언과 같음. PW(로컬 실서버 + 배포 미리보기) + pytest + Vitest. R(로컬·배포본 Chrome), 정적 부분은 S. | 지시서 T32 참조 | R |
| Q-R2-PWA-2 | (T32, DEC-218): head 메타(`apple-*`·`theme-color`·`viewport-fit=cover`)가 있고 테마 선택에 따라 `theme-color`가 `--surface` 값과 같음, 홈 화면 안내 문구가 문서 열기(항상)·비밀번호 화면(standalone일 때만)에 ko·en으로 보이며 390·360 넘침 0·대비 4.5:1, 테마 전환 변환 0. PW + VT(standalone 흉내는 M). | 지시서 T32 참조 | R |
| Q-R2-PWA-3 | (T32): iPhone Safari 홈 화면 추가 → 아이콘·이름·주소창 없음, standalone에서 비밀번호·열기·읽기·원본·목록 동작, 상태 표시줄·홈 인디케이터 겹침 0, 재실행 뒤 로그인 유지, Safari 탭과 목록 분리. 사람 확인(PO, 실기기). 안드로이드는 수행 시만. | 지시서 T32 참조 | 사람 확인 |
| Q-R2-PWA-4 | (T33, DEC-235): 정적 화면 응답의 `Cache-Control`이 실제 내보낸 파일 기준으로 `assets/` 안 해시 자산은 `public, max-age=31536000, immutable`, index.html(SPA 폴백 포함)·매니페스트·아이콘은 `no-cache`이고, `/api/*` 응답·그림 자산 캐시 값·인증 동작은 불변. pytest(M) + `e2e_deployed/test_deployed_cache_headers.py`(로컬 실서버·PR 미리보기 R). 홈 화면 앱의 실제 반영은 선택 관찰. | 지시서 T33 참조 | R |
| Q-R2-ACCEPT-1 | (T28, DEC-161) 운영 배포본에서 정답표 전수 대조·Must 9개 브라우저 회귀·R2-001~008 기능이 통과하고, 시간·비용·30분 삭제 관찰과 실기기 사람 확인(또는 미수행)이 기록됨. | 방법: `e2e_deployed` + 배포본 로그 + 사람 확인. 판정 R(실기기는 사람 확인 별도 표기). | R |

## 3b. 3차 요구사항 (PRD3, 2026-12-16)

근거는 [PRD3 §6](product/PRD3.md#acceptance) 인수 기준 K1~K41과 [SPEC §13](SPEC.md#13-3차-요구사항-r3)의 같은 R3 ID다. 아래는 Planner가 지시서 T35~T51에 쓴 초안을 옮긴 것이며(2026-12-16, DEC-272), 문장 세부와 완료 조건은 각 지시서가 정본이다. 착수 때 지시서와 함께 고칠 수 있다. P2(Q-R3-TTS-1·TEXT-1·DND-1)는 별도 착수 승인 전까지 보류다.

| ID | 항목 | 방법 | 판정 |
|---|---|---|---|
| Q-R3-TESTSET-1 | (T35, DEC-270·275): R3 추가 시험 PDF(한국어 3·영어 3 이상, 5쪽 구간 12개 이상, 두 단·그림–캡션·회전·쪽 크기 차이·미지원 요소 포함)와 원고에서만 만든 정답·정규화 규칙이 파서 실행 전에 고정되어 있고 PDF와 정합. pytest(R, 파서 없음) + 정적 검사. | 지시서 T35 참조 | R |
| Q-R3-G1-QUALITY-1 | (T36·T37, DEC-274·275): 기기 엔진 경로별로 11쪽 정답표 76블록·그림–캡션 3쌍 전수 대조, T35 세트의 문자 재현율·문단 순서쌍 정확도(≥98%)·그림–캡션·원본 쪽(100%), 요청 쪽 = 처리 쪽, 그림 비율 ±1%·bbox 0~1, 추가 전송량 상한 결과가 경로별로 기록됨. R(실제 엔진·실제 브라우저·실제 Docling). 판정은 경로별 통과/미달 기록. | 지시서 T36·T37 참조 | R |
| Q-R3-G1-PERF-1 | (T38, DEC-266·269·271): DEC-271 환경별로 기기 경로와 Railway(준비됨/깨운 직후)의 다섯 시점 시간(경로별 5회 이상, 중앙값·최댓값), 30회 지속 실행·5분 증가율·자원 관측, 전송량이 원자료와 함께 기록되고 §4 목표와 대조됨. R(실기기는 사람 실측, PO). 미달은 지원 목록 제외 근거로 기록. | 지시서 T38 참조 | R + 사람 확인. 결과: 미수행(2026-12-23, DEC-379 — iPhone·Railway 실측 0, 도구·집계 몫만 T38 라운드 4 PASS) |
| Q-R3-G1-REPORT-1 | (T39, DEC-266·272): G1 비교표(경로×환경, 규칙/모델 구분, 증거 경로), 실패 분석 3건 이상, K23 벤치 추정(산식·분리 집계), 운영비 산식(실측/가정 구분), 지원 목록(미달·미수행 미지원)과 재현 자료가 있고 PO의 G1 판정이 DEC로 기록됨. R + 사람 결정(PO). | 지시서 T39 참조 | R + 사람 확인 |
| Q-R3-STORE-1 | (T40, DEC-267·277): 저장 구간·그림이 엔진 묶음별로 격리·판정되고(서버 버전 변경은 서버 결과만, 오프라인·오류 때 삭제 0, 원본·북마크 유지), 구간과 그림을 모두 저장한 뒤에만 완료, 늦은 결과·동시 요청 섞임 0. PW(R) + VT(M). | 지시서 T40 참조 | R |
| Q-R3-REUSE-1 | (T40): 저장 문서 다시 열기·검색·북마크·설정·라이트박스·원본 왕복에서 문서 API 요청과 변환 0, 첫 구간 없이도 남은 저장 구간을 열고 미준비 결과 선택 때만 그 구간 1회 요청. PW(R). | 지시서 T40 참조 | R |
| Q-R3-CONSENT-1 | (T41, DEC-264·265·278): 처음 상태·기기 전용·동의 전·거부 후 자동 업로드 0, 동의 화면의 문서·방식·보관 기간 표시, 같은 실행·문서·방식 안에서만 동의 유효(저장 0), 만료 재전송은 항상 새 동의, 철회·기기 전용 전환 즉시 적용, 인증 ≠ 동의, 401 재인증, 로그 개인 정보 0. PW(R) + VT·pytest. | 지시서 T41 참조 | R |
| Q-R3-NOSEND-1 | (T41·T43·T45): 처음 상태·기기 전용 경로에서 문서 데이터(파일·구간·본문·그림·파일명·문서 ID·해시·검색어) 외부 전송 0, 정적 자산·인증·선택 모델 요청은 따로 집계. PW(R) 네트워크 기록. | 지시서 T41·T43·T45 참조 | R |
| Q-R3-OFFLINE-1 | (T42, DEC-279): 온라인 준비 뒤 앱 완전 종료 → 비행기 모드 재실행 3회(Safari·홈 화면 웹앱 각각, 사람 확인)에서 목록·저장 구간·그림·원본 왕복·검색·북마크 성공, 선택 모델 없이 통과. Chrome 오프라인 재실행 PW(R). | 지시서 T42 참조 | R + 사람 확인 |
| Q-R3-OFFLINE-2 | (T42): 서비스 워커 캐시에 `/api/*`·인증·쿠키 응답 0, 인증 전 등록 0, 네트워크 오류 ≠ 인증 성공, 401 재인증, 불완전 준비(끊김·취소·용량·자산 삭제·저장소 제거·업데이트 중단) 때 준비 완료 표시 0·PDF·북마크 손실 0. PW(R) + pytest. | 지시서 T42 참조 | R |
| Q-R3-LOCAL-1 | (T43): 제품 기기 경로가 11쪽 정답표 76블록·그림–캡션 3쌍 전수 일치, T35 구간 문자 재현율·순서쌍 ≥ 98%·그림·쪽 100%, 요청 쪽 = 처리 쪽, 그림 비율 ±1%. PW(R, 실제 엔진). | 지시서 T43 참조 | R |
| Q-R3-LOCAL-2 | (T43, DEC-266): 지원 환경별 제품 경로 시간(5회 이상)·30회 지속·전송량이 §4와 대조되고 미달 조합은 지원 표시 0, iPhone 조작·취소 응답 1초 이내 10회씩, 비행기 모드 새 변환 성공·전송 0. 사람 확인(PO) + PW(R). | 지시서 T43 참조 | R + 사람 확인 |
| Q-R3-NOTICE-1 | (T44): 24개 화면 조건에서 첫 화면에 파일 선택과 핵심 전송·보관 안내가 함께 보이고 넘침·겹침 0, 안내가 실제 처리 방식과 같음, 상태 8종 글자 구분. PW(R). | 지시서 T44 참조 | R |
| Q-R3-RANGE-1 | (T44): 다시 연 문서의 네 준비 상태에서 구간 패널과 ko·en 보조기기 알림이 같은 범위·중복 0, 44px·대비·읽기 설정 40조합. PW(R). | 지시서 T44 참조 | R |
| Q-R3-DEPEND-1 | (T39 추정·T45 실측, DEC-269): 같은 30개 구간 요청을 같은 초기 캐시로 기존 서버 방식과 기기 우선 방식으로 실행해 완료율(≥ 50%)·서버 실제 변환 감소율(≥ 30%), 캐시·실패·재시도 분리, Railway 자원·사용료 대조. R. | 지시서 T39·T45 참조 | R |
| Q-R3-G2-1 | (T45): 같은 커밋에서 K12~K23·K29~K34 판정 표(증거 경로), 실기기 통합 확인(PO), G2 판정 DEC. R + 사람 확인. | 지시서 T45 참조 | R + 사람 확인 |
| Q-R3-SLICE-1 | (T46, DEC-280): 브라우저 부분 PDF의 쪽 수·원본 쪽 번호 일치, 선택 밖 쪽·첨부물·공유 객체·속성 표식 전송 0, 분리 실패 시 전송 중단(전체 자동 업로드 0), 응답에 그림 포함·재열기 요청 0·재시도 중복 0. PW(R) + pytest + VT. | 지시서 T46 참조 | R |
| Q-R3-NORETAIN-1 | (T46): 성공·실패·취소·끊김 각 3회 60초 안 임시 파일·그림·결과·문서별 로그 0, 강제 종료 뒤 재기동 정리, 장기 기록은 익명 집계만. pytest + 실서버(R). | 지시서 T46 참조 | R |
| Q-R3-SLICE-PERF-1 | (T46, DEC-269): 방식별 5회 이상 전송 바이트·분리·전송·변환·자원 비교와 1.25배 판정, G3 결정 DEC. R. | 지시서 T46 참조 | R |
| Q-R3-PREFETCH-1 | (T47): 기본 꺼짐, 켜짐·70%·활성·바로 다음 창 미준비일 때만 기기에서 한 창, 동시 1개·사용자 요청 우선·숨김/취소/과부하 중단, 서버·전체 선변환 0, 금지 조건 자동 요청 0, 30·60·120초 시뮬레이션 10회씩(60·120초 준비율 ≥ 80%·대기 중앙값 ≤ 1초), 실제 10분 읽기(PO). PW(R) + 사람 확인. | 지시서 T47 참조 | R + 사람 확인 |
| Q-R3-TTS-1 | (T48): `localService` 음성만, 현재 문단부터 ko·en 각 5문단 이상, 조작·배속·강조·스크롤, 미준비 구간 앞 대기, 문서·원본 전환 중단, 중복 재생·자동 변환·외부 전송 0. PW(R) + 사람 확인. | 지시서 T48 참조 | R + 사람 확인 |
| Q-R3-TEXT-1 | (T49): ko·en TXT·Markdown 각 2개 이상의 블록 순서·원문 일치, 읽기 설정·북마크·재열기, 코드만 가로 스크롤, 전송·HTML·스크립트·외부 리소스 0, 인코딩·손상·용량 안내. PW(R) + VT. | 지시서 T49 참조 | R |
| Q-R3-DND-1 | (T50): 데스크톱 Chrome·Safari에서 PDF 한 개 놓기가 파일 선택과 같은 흐름, 비PDF·초과·여러 파일 오류·자동 업로드 0, 키보드·모바일 흐름 유지. PW(R) + 사람 확인(Safari). | 지시서 T50 참조 | R + 사람 확인 |
| Q-R3-ACCEPT-1 | (T51): 운영·미리보기 같은 커밋에서 확정 범위 K 판정 표(FAIL 0, 미지원·미채택 사유 DEC), 공통 회귀 K33·동일 버전 K34, 운영·실기기 안내–실제 처리 대조(PO), 지원 목록(미수행·미달 지원 표시 0), PO 최종 인수 DEC. R + 사람 확인. | 지시서 T51 참조 | R + 사람 확인 |

## 4. PRD §14.3 제품 인수 절차 (T12에서 순서대로 실행)

1. 저장된 설정 없는 브라우저에서 앱을 열고 파일 선택 화면의 기본 테마·언어 확인 (UI001-1, UI002-1)
2. 11쪽 예제를 열고 다음 구간까지 준비 (FR003-1)
3. 한 열 보기와 원본 보기에서 각각 테마·언어를 바꾸고, 원본 같은 쪽에서 복귀했을 때 블록·구간 유지 (UI001-2, UI002-2, FR001-2)
4. 한 열 보기에서 읽기 설정을 바꾸고 원본 왕복, 같은 블록, `parse` 증가 0 (UI-CACHE-1)
5. 새로고침 후 다섯 설정의 개별 복원, 기기·브라우저·결과 기록 (UI003~005-x)

## 5. 결과 기록 (T12에서 채움)

| ID | R/M | 해상도 | 결과 | 근거(로그·스크린샷 경로) | 비고 |
|---|---|---|---|---|---|
| Q-FR001-1 (PY부분만) | R | - | PASS | docs/evidence/T04/manual.txt (T04 R1) | 화면 "11" 표시는 T07, NOT TESTED |
| Q-FR001-3 (서버측만) | R | - | PASS | docs/evidence/T04/manual.txt | 텍스트층 없음 안내·화면 오류 문구는 T05·T07, NOT TESTED |
| Q-FR003-2 (open 부분만) | R | - | PASS | docs/evidence/T04/graceful.txt | parse 쪽수 검증은 T05, NOT TESTED |
| Q-NF-SEC-1 (open 로그만) | R | - | PASS | docs/evidence/T04/manual.txt | parse 이벤트·샘플 출처는 T05·T12, NOT TESTED |
| Q-FR002-1 (PY, 전부) | R | - | PASS | docs/evidence/T05/independent_check.txt | 새 uvicorn, [1–5] 39·[6–10] 34·[11] 3·[6–11] 37 전수 일치. 화면은 T07 (T05 R1 전체는 FAIL: 테스트 약화·DEC 누락, 제품 동작 아님) |
| Q-FR003-1·2·3·4 (PY 부분) | R | - | PASS | docs/evidence/T05/independent_check.txt | processedPages·11쪽 parse 0·cache_hit·[11–15]→[11]. 실패 주입 R은 pytest real 래퍼(출력은 메모). PW는 T09 NOT TESTED |
| Q-NF-SCALE-1 | R | - | PASS | docs/evidence/T05/independent_check.txt | range_invalid 400 20종(정수 아님·범위·본문 오류), 초과 범위 자름 |
| Q-NF-STAB-1 (PY 부분) | R | - | PASS | docs/evidence/T05/independent_check2.txt | 실제 어댑터 동시 2요청 parse 1·cache_hit 1. PW는 T09 NOT TESTED |
| Q-NF-DATA-1 (PY 부분) | R | - | PASS | docs/evidence/T05/independent_check2.txt | parserVersion 변경 시 miss. 문서 격리는 M(NOT TESTED as R) |
| Q-NF-SEC-1 (parse 로그 부분) | R | - | PASS | docs/evidence/T05/independent_check.txt | 키 ⊆ 13, 파일 이름·경로 없음. 샘플 출처는 T12 NOT TESTED |
| Q-FR001-3 (no_text_layer 서버) | R | - | PASS | docs/evidence/T05/independent_check.txt | 422, parse 0. 화면은 T07·T08 NOT TESTED |
| Q-UI001-1 | R | 390 | PASS | docs/evidence/T06/test_indep.py, e2e/test_settings.py | 기기 테마 추종·수동 즉시·새로고침 복원. 읽던 위치 유지(-2)는 T07 NOT TESTED |
| Q-UI002-1 | R | 390 | PASS | docs/evidence/T06/test_indep.py | 기본 ko(en-US에서도), 영어 선택 시 문구·aria-label·aria-live가 사전 en과 일치. 상태·오류 문구의 실제 표시는 T07 NOT TESTED |
| Q-UI-INDEP-1 | R | 390 | PASS | docs/evidence/T06/test_indep.py | 5키 독립, 잘못된 값 개별 처리, 저장 차단 3종에서 화면 적용·오류 0. 글꼴·크기·줄 간격 UI는 T11 NOT TESTED |
| Q-NF-A11Y-1 (알림 영역만) | R | 390 | PASS | docs/evidence/T06/test_indep.py | role=status 글자 알림·선택 언어. 준비·완료·실패 표시·잘림은 T07·T11 NOT TESTED |
| Q-FR001-1 (화면) | R | 390 | PASS | docs/evidence/T07/test_indep.py | 샘플 업로드 → "총 11쪽", 1–5쪽 텍스트 블록 37개가 정답표와 순서·쪽·text 일치, parse 1. 원본 쪽 열기는 T08 NOT TESTED |
| Q-FR001-3 (화면) | R | 390 | PASS | docs/evidence/T07/test_indep.py | 비PDF·손상·암호화·no-text-layer: ko·en 문구, "다른 파일 선택", 읽기 화면·준비 완료 없음, 비밀번호 입력 0, no-text-layer parse 0. noTextPages 안내는 이미지 전용 쪽 포함 PDF로 R. 원본 안내 버튼은 T08 NOT TESTED |
| Q-FR002-2 | R | 390 | PASS | docs/evidence/T07/test_indep.py | 본문 scrollWidth-clientWidth 0, 문서 390, 390 밖 요소 0 |
| Q-FR002-3 | R | 390 | PASS | docs/evidence/T07/test_indep.py | fig-1(2쪽)·fig-2(4쪽) 비율 원본과 동일, 캡션 간격 4px, IMG→FIGCAPTION, 같은 뷰포트 |
| Q-NF-A11Y-1 (준비 중·완료·실패) | R | 390 | PASS | docs/evidence/T07/test_indep.py | 실제 변환 중 "1–5쪽 준비 중"·완료·no-text 실패가 글자와 aria-live(ko·en)로 표시. 읽기 설정 조합 잘림은 T11 NOT TESTED, 360px NOT TESTED |
| Q-UI001-2·Q-UI002-2 (읽기 화면) | R | 390 | PASS(부분) | docs/evidence/T07/test_indep.py | 테마·언어 변경 시 블록·본문 불변, 추가 요청 0, 로그 증가 0. 설정 버튼이 머리글이라 dispatch_event 사용: 사용자 실제 스크롤-변경의 읽던 블록 앵커는 T11 NOT TESTED |
| Q-FR001-2 | R | 390 | PASS | docs/evidence/T08/test_indep.py | fig-2 출처 → "원본 4쪽", PDF.js 렌더 4쪽(pdfium 독립 렌더 상관 0.979, 다른 쪽 ≤0.58), 복귀 후 그림·캡션 뷰포트 안, parse·segment_request·open·cache_hit 증가 0, 요청 127.0.0.1만 |
| Q-FR002-4 | R | 390 | PASS | docs/evidence/T08/test_indep.py, e2e/test_original.py | 제목 9·문단 26·그림 2 전부 진입 버튼·쪽 일치, 텍스트층 없는 쪽(직접 만든 PDF)의 안내에서 원본 2쪽 → 복귀 시 안내 보임 |
| Q-UI-CACHE-1 (테마·언어·원본 왕복) | R | 390 | PASS(부분) | e2e/test_original.py | 테마·언어 변경 후 원본 왕복 같은 블록·parse 0. 글꼴·크기·줄 간격은 T11 NOT TESTED |

### T12 통합 QA 결과 (2026-12-10, Must 항목 전체 R 판정)

환경: 이 PC(Windows 11), 시스템 Chrome 158.0.8127.108, Playwright(Python), Python 3.11.9, Docling 2.157.0, 실제 샘플 `samples/sample-11p.pdf`·정답표. 근거 폴더 `docs/evidence/T12/`(`records.jsonl`, `records_solo_fresh_server.jsonl`, `api_sec.txt`, `api_ops.txt`, `py_independent_check*.txt`). 새 e2e는 `e2e/test_t12_integration.py`(12개)이며 기존 테스트는 바꾸지 않았다.

| ID | R/M | 해상도 | 결과 | 근거 | 비고 |
|---|---|---|---|---|---|
| Q-FR001-1 | R | 390 | PASS | e2e/test_open_read.py, T12 py_independent_check(새 uvicorn 8031) | "총 11쪽", 1–5쪽 블록 정답표 일치 |
| Q-FR001-2 | R | 390 | PASS | e2e/test_original.py, test_t08a_paging.py, T12 acceptance 흐름 | 출처 → 원본 4쪽 → 복귀 같은 블록. 복귀 후 위치 오차는 아래 |
| Q-FR001-3 | R | 390 | PASS | e2e/test_open_read.py, T12 a11y 4조합 | 텍스트층 없음(ko/en)·읽기 화면 미진입. 비PDF·손상·암호화는 test_open_read |
| Q-FR002-1 | R | - | PASS | py_independent_check.txt (새 uvicorn, [1–5] 39·[6–10] 34·[11] 3·[6–11] 37 전수) | 정답표 순서·개수 일치, 60 PASS 0 FAIL |
| Q-FR002-2 | R | 390 / 360 | PASS | e2e/test_open_read.py, T12 360px | 본문 넘침 0px |
| Q-FR002-3 | R | 390 | PASS | e2e/test_open_read.py | fig-1·fig-2 비율·캡션 인접 |
| Q-FR002-4 | R | 390 | PASS | e2e/test_original.py | 제목·문단·그림 진입 버튼 |
| Q-FR003-1 | R | 390 | PASS | e2e/test_segments.py, T12 test_q_fr003_3_real_fresh_server... | [1–5] → 버튼 1회 후 합집합 [1..10], 11쪽 parse 0 |
| Q-FR003-2 | R | - | PASS | py_independent_check.txt, e2e/test_segments.py | open과 parse 분리, inputPages·processedPages 일치 |
| Q-FR003-3 | R | 390 | PASS | T12 solo 새 pytest 프로세스(T12_EXPECT_COLD=1: 빈 캐시 cacheHit false, parse 1) + 구간 이동 복귀 cache_hit(1,5) +1·parse +0, py_independent_check(새 uvicorn 8031) | 새 서버 프로세스 재현 완료 |
| Q-FR003-4 | R+M | 390 | PASS | py_independent_check.txt, backend `-m real` 10 passed, e2e/test_segments.py | [11–15]→[11], 잘못된 구간 후 재시도 중복 0은 R. 실패 주입(UI 실패 응답)은 M(구분) |
| Q-FR003-NOTE | **해석(DEC-212, T31)**: PRD Step 3 "11쪽은 요청 대기 상태로 남는다"의 화면 표시는 본문 끝 구간 패널의 남은 쪽 요약(`남은 K쪽은 필요할 때 준비` / `K more pages load on demand`)과 구간 시트 칩의 `요청 대기` 글자로 판정한다. 대기 구간 목록을 단언하던 PW 단언은 남은 쪽 수 + 같은 상태의 `segment-status` 정확 일치(준비 범위)로 같은 의미 수정한다(DEC-215). 대기 구간이 없으면 남은 쪽 글자가 없다. | Q-FR003-1~4 PW와 같음 | R |
| Q-FR004-1 | R | 390 | PASS | e2e/test_t10_bookmarks.py | 추가 1건·선택·해제 |
| Q-FR004-2 | R | 390 | PASS | e2e/test_t10_bookmarks.py + T12 test_q_fr004_real_bookmark_survives_setting_changes... | 글꼴 serif·24px·2.0 실제 UI로 바꾼 뒤·새로고침·재선택 후 같은 문단(정답표 텍스트), 다른 PDF 0건 |
| Q-FR004-3 | R | 390 | PASS | e2e/test_t10_bookmarks.py, T12 | 저장·목록 로그 증가 0, 새로고침 후 [1–5]만 |
| Q-UI001-1 | R | 390 | PASS | e2e/test_settings.py, T12 test_q_ui001_1_q_ui002_1_real_default... | dark/light 기기(en-US)에서 data-theme dark/light, 배경 rgb(18,18,18)/rgb(255,255,255) |
| Q-UI001-2 | R | 390 | PASS | T12 acceptance 흐름 | 4쪽 읽는 중 테마 변경: 블록 위치 변화 0px, 1–10쪽 준비 유지, 본문 불변, parse·cache_hit·segment_request·open 증가 0, 새로고침 복원. 원본 보기에서 변경 후 복귀도 같음 |
| Q-UI002-1 | R | 390 | PASS | T12 test_q_ui001_1_q_ui002_1..., e2e/test_settings.py | en-US 기기에서도 ko, 전환 시 en |
| Q-UI002-2 | R | 390 | PASS | T12 acceptance 흐름 | 위와 동일, PDF 본문 텍스트 불변(`body_texts` 비교) |
| Q-UI003-1·2 | R | 390 | PASS | e2e/test_t11_reading_settings.py, T12 | 기본 산세리프, 세리프 즉시, 왕복·새로고침 복원 |
| Q-UI004-1·2 | R | 390 | PASS | e2e/test_t11_reading_settings.py | 5단계·버튼 비활성·복원 18px |
| Q-UI005-1 | R | 390 | PASS | e2e/test_t11_reading_settings.py | 1.4·1.6·1.8·2.0, 복원 1.6 |
| Q-UI005-2 | R | 390 / 360 | PASS | e2e/test_t11_reading_settings.py(390, 4조합×40), T12 360px(ko 밝게·en 어둡게 각 40조합) | 넘침·잘림·겹침 0 |
| Q-UI-CACHE-1 | R | 390 | PASS | T12 test_q_ui_cache_1... | 5설정 각각 변경 후 같은 블록(오차 최대 0.98px), parse·cache_hit·segment_request·open 증가 0. 원본 왕복 후 같은 블록 뷰포트 안(위치 오차 약 6px, 아래) |
| Q-UI-INDEP-1 | R | 390 | PASS | T12 test_q_ui_indep_1... | 저장 차단 3종(setItem·getItem·getter 예외)에서 5설정 모두 화면 적용, pageerror 0. 5키 분리는 VT와 e2e/test_settings.py |
| Q-NF-PERF-1 | R | 390 | 기록 | records_solo_fresh_server.jsonl | 첫 열기(빈 서버 캐시, 실제 변환, 파일 선택~첫 문단 표시) 12.52초(새 서버 프로세스, 이 PC, 앞서 같은 샘플을 변환한 적 있는 워밍 상태). 되읽기(서버 세션 캐시 적중) 0.05초. 이 PC의 다른 측정은 48.68초(모델 첫 로드 포함)로 환경에 따라 크게 다름(C-08). 목표치 없음 |
| Q-NF-SEC-1 | R | - | PASS | api_sec.txt | 로그 키 ⊆ 13개 허용 목록, 정답표 본문 12글자 조각 351개가 로그에 없음, 파일 이름·경로 없음, 샘플 출처는 `samples/README.md`(자체 제작·가상 본문) |
| Q-NF-SCALE-1 | R | - | PASS | py_independent_check.txt | [11–15]→[11], 시작이 총 쪽수 초과 → range_invalid |
| Q-NF-STAB-1 | R+M | 390 | PASS | py_independent_check2.txt(R: 동시 2요청 parse 1), e2e/test_segments.py(M: 실패 응답 가로채기 후 본문 보존) | R과 M 구분 표기 |
| Q-NF-A11Y-1 | R | 390 | PASS | T12 a11y 4조합(밝게·어둡게 × ko·en) | 준비 중(실제 변환, 전송만 1.5초 지연)·완료·실패가 글자와 role=status aria-live=polite로 선택 언어. 40조합 잘림은 UI005-2 |
| Q-NF-COMPAT-1 | R | 390 / 360 | PASS(390·360) / 미수행(실기기) | T12 360px 2개 | 360×800: 파일 선택·읽기·북마크 목록·원본 보기 문서 폭 ≤360, 본문 넘침 0, 40조합 ko 밝게·en 어둡게 0. 실제 모바일 기기 미수행. 핀치 확대 미수행 |
| Q-NF-DATA-1 | R | - | PASS | api_sec.txt, py_independent_check2.txt | 다른 문서 캐시 비공유(R), blockId 문서 ID 접두, parserVersion 변경 시 miss(R), 원본 쪽 번호 정답표 일치 |
| Q-NF-OPS-1 | R | - | PASS(부분 기록) | api_ops.txt | CLAUDE.md의 백엔드·프런트 명령 그대로 기동: 둘 다 1.1초 안에 응답, 프록시 경유 업로드·[1–5] 변환 정답표 39블록 일치(41.1초: 이 실행은 모델 첫 로드 포함), 정상 종료 확인. 새 터미널 창은 아니고 새 프로세스. T13에서 시연 환경 재실행 |

회귀(느린 검증, 이번에 모두 실행): `pytest backend -m "not real"` 31 passed 3.4초 · `-m real` 10 passed 20.3초 · vitest 103 passed · `init_check` OK 50/FAIL 0 · `init_check --parser` OK 52/FAIL 0(1–5쪽 37/37·11쪽 3/3 재현) · `pytest e2e` 전체 51 passed 120초(기존 39 + T12 12, 단독 12 passed·전체 실행 모두 통과, C-09). 실행 뒤 `%TEMP%\flowreader-*` 전후 동일, 8000·5173 리스너 0.

관찰(실패 아님): ① 한 열 보기에서 스크롤해 읽는 중에는 머리글의 테마·언어 버튼이 화면 밖이라 위로 올라가야 누를 수 있다(설정 3종은 떠 있는 버튼). 테스트는 `dispatch_event`로 눌렀다. ② 원본 보기에서 돌아오면 같은 블록은 뷰포트 안이지만 위치 오차가 약 6px(테마·언어 변경 포함 흐름 6.0, 설정 변경 후 흐름 1.0)다. ③ 영어 UI에서 쪽 범위는 "Pages 1–5"이고 쪽 1개는 "Page 1"이다.

미수행: 실제 모바일 기기(Q-NF-COMPAT-1), 실제 핀치 확대, 실제 보조기기(스크린 리더) 청취, reduced-motion 정지 줄무늬의 사람 검토.

### T28 R2 배포본 최종 인수 결과 (2026-12-14, 운영 c5f189b, Q-R2-ACCEPT-1)

| ID | R/M | 해상도 | 결과 | 근거 | 비고 |
|---|---|---|---|---|---|
| Q-R2-ACCEPT-1 (K1 배포 일치) | R | - | PASS | docs/evidence/T28/round2/e2e/k1-deploy-status.txt | production c5f189b = main, 자산 해시 일치, `docling-2.157.0` |
| Q-FR002-1·Q-FR003-1~4·Q-NF-SCALE-1 (배포본 정답표 전수, K2) | R | - | PASS | docs/evidence/T28/round2/e2e/k2_k7_result.json | [1–5]·[6–10]·[11] 76블록·그림 3 정확 일치, processedPages = 요청, 되읽기 cache_hit, [11–15]→11 |
| Must 9개 브라우저 회귀 (K3) | R | 390·360 | PASS | docs/evidence/T28/round2/e2e/e2e_deployed.txt | `test_t28_browser_must` 15, 배포본에 못 옮긴 부분은 같은 커밋 로컬 e2e 316 passed(mock 부분 M) |
| R2-001~008 기능 (K4) | R | 390 | PASS | 같은 파일 | `test_t28_r2_features` 5 + smoke 9 |
| Q-NF-PERF-1 (K5, 기록) | R | 390 | 기록 | docs/evidence/T28/round2/k5/, round2/e2e/deployed-after/timing.json | 깨운 직후 깨우기 4.98초·첫 문단 27.89초·다음 3.60초 / 따뜻함 첫 문단 약 4.5초. 비용 $0.0954(사용자). 측정 환경 Linux WSL2 시스템 Chrome |
| Q-R2-RETENTION-1 (K6) | R | - | PASS | docs/evidence/T28/e2e/k6_result.json | 마지막 접근 32.1분 뒤 404 `document_not_found`(잠듦/청소 경로 미구분) |
| Q-NF-SEC-1·Q-R2-AUTH-1 (K7) | R | - | PASS | docs/evidence/T28/round2/e2e/k2_k7_result.json | 로그 키 허용 목록 안, 본문·파일 이름·비밀번호·쿠키 0, 쿠키 없는 401 |
| Q-NF-COMPAT-1 (K8 실기기, 사람 확인) | R(사람) | 실기기 | PASS / 미수행 | 사용자 보고 2026-12-14 12:27 | iPhone 18 Pro Max 최신 iOS Safari·PWA 체크리스트 ①~⑨ 전부 PASS. Android Chrome 미수행(기기 없음) |
| 로컬 회귀 (K9) | R | 390·360 | PASS | docs/evidence/T28/round2/e2e/local_e2e_full.txt | 로컬 e2e 316 passed·0 failed, Vitest 299/299, pytest not real 89, init_check(--parser 라운드 1) FAIL 0 |

미수행: Android 실기기, Mac 데스크톱(DEC-253). 배포본 FAIL 재현 절차 없음(배포본 FAIL 0). 라운드 1 로컬 회귀 FAIL(20건)은 T27·T30·T32 재개로 해소(DEC-247·249~252).

