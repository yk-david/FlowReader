# DR-05 · 문서 열기 화면 다듬기 · 본문 그림 인라인 라이트박스(앨범 뷰)

| 항목 | 내용 |
|---|---|
| 상태 | 적용됨 (T30, 2026-12-12) · 승인 DEC-204 |
| 작성자 | Antigravity (AI 디자이너, PO 실기기 검토 및 시안 채택 반영) |
| 작성일 | 2026-12-12 |
| 기준 커밋 | `b8e2311` (`main`, T29/DR-04 병합 직후) |
| 관련 요구사항 | FR-001(문서 열기), FR-002(한 열 읽기·그림 확인), UI-001~005, [PRD-R2 모바일 화면 정리 제안](../../PRD-R2.md#모바일-화면-정리-제안) |
| 관련 DEC | DEC-180(문서 열기 `h2` 유지 대체), DEC-137(DR-03), DEC-197~203(DR-04) |
| 관련 검증 ID | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-NF-COMPAT-1 |

---

## 1. 목표

iPhone Safari 실기기 검토에서 두 가지 UX 병목이 확인됐다.  
① **문서 열기 화면**: 상단 세그먼트 탭에 이미 `문서 열기`가 활성 표시되어 있는데 아래에 26px `문서 열기` `h2`가 왼쪽 끝에 밀착되어 중복·답답함을 만들고, 그 높이 때문에 맨 아래 보관 안내 박스의 마지막 줄이 iOS Safari 하단 주소창에 가린다. 또한 사전 안내 칩 2개에 진한 테두리가 있어 버튼처럼 오인된다.  
② **한 열 읽기의 본문 그림**: 사진 속 작은 라벨·도표를 크게 보려고 해도 그림을 눌러 바로 확대할 수 없어 매번 `원본 N쪽 보기`로 화면을 이탈해야 하며, 폭이 작은 이미지는 회색 `<figure>` 카드 안에서 왼쪽으로 치우쳐 보인다.  
이 라운드가 끝나면 문서 열기 화면이 iOS Safari 첫 화면에 깔끔히 수납되고, 본문 그림은 가운데 정렬 + 탭 한 번으로 **중앙 팝업 라이트박스(앨범 뷰)**에서 즉시 확대·좌우 탐색할 수 있게 된다.

---

## 2. 범위 / 범위 밖

- **범위**
  1. **문서 열기 화면 다듬기 (`OpenScreen` / `AppShell`)**
     - `main[data-testid="screen-open"] > h2`를 시각적으로 `.sr-only` 처리(한 열 읽기·원본 보기와 규칙 통일, DEC-180 대체).
     - 사전 안내 칩 2개(`PDF 전용 · 최대 30MB`, `5쪽씩 빠른 변환`)의 테두리 제거(`border: 0; background: var(--tint);`).
     - `.open-stage` 하단 여백 보강(`padding-bottom: calc(16px + env(safe-area-inset-bottom))`)으로 iOS Safari 플로팅 주소창과 보관 안내 박스 비겹침 확보.
  2. **본문 그림 가운데 정렬 & 인라인 라이트박스(앨범 뷰) (`ReaderView` / `FigureLightbox`)**
     - 본문 `<figure>` 내부 이미지를 가운데 정렬(`margin: 0 auto`)하고 `<button class="fig-trigger">`로 감싸 우하단에 은은한 확대 배지(`⤢`)를 표시한다.
     - 그림 탭 시 네이티브 `<dialog>`(`showModal()`) 기반 **중앙 팝업 라이트박스(앨범 뷰)**를 띄운다:
       - 화면 이탈 0 · 서버 요청 0회(이미 로드된 `assetUrl` 재사용).
       - 상단: `{현재} / {전체}` 카운터 + `{page}쪽` + 닫기 `✕` (44px).
       - 중앙: 어두운 스크림 위 그림 + 캡션, 사진 탭 또는 줌 버튼으로 `100% → 160% → 220%` 확대 토글(확대 시 스크롤로 세부 확인).
       - 하단: `‹ 이전 그림` · `확대 {zoom}%` · `원본 {page}쪽 ↗`(클릭 시 라이트박스 닫고 기존 `onOpenOriginal` 호출) · `다음 그림 ›`.
       - 현재 준비된 구간의 그림 목록을 좌우 버튼·키보드(`ArrowLeft`/`ArrowRight`)로 연속 탐색.
- **범위 밖**
  - 백엔드(`backend/`), API, Docling 파서, 그림 추출 해상도, 미준비 구간의 그림 미리 불러오기(라이트박스 앨범은 현재 메모리에 준비된 구간의 그림만 대상).
  - 기존 `그림 출처 · 원본 N쪽 보기` 칩의 동작 및 `OriginalView` 왕복 복귀 로직.
  - `.reader`의 읽기 설정 CSS 변수(`--reader-font`, `--reader-size`, `--reader-lh`)와 앵커 복원 로직.
  - 외부 라이브러리·외부 CDN·핀치 제스처 전용 라이브러리 추가(브라우저 기본 스크롤·줌 버튼/탭 확대만 사용).
- **새 기능 여부**: **있음** — 본문 그림 탭 인라인 라이트박스(앨범 뷰, 확대 및 준비 구간 그림 좌우 탐색). 11절 DEC 초안에 포함한다.

---

## 3. 토큰 변경

기존 포커스 잉크 토큰은 유지한다. 라이트박스는 사진 감상에 집중하기 위해 라이트·다크 테마 모두 일관된 다크 스크림 팔레트를 쓰며, 모든 조합은 WCAG 2.1 기준(글자 `>= 4.5:1`, 비글자 `>= 3.0:1`)을 통과한다.

| 토큰 | 라이트 현재 → 제안 | 다크 현재 → 제안 | 쓰는 곳 | 대비 (대상 배경, 비) |
|---|---|---|---|---|
| `--lightbox-bg` (신규) | 없음 → `rgba(11, 13, 17, 0.94)` | 없음 → `rgba(11, 13, 17, 0.94)` | 라이트박스 `<dialog>` 배경 스크림 | `--lightbox-fg` 대 합성 배경: 라이트 `15.52:1`, 다크 `17.67:1` |
| `--lightbox-fg` (신규) | 없음 → `#f3f4f6` | 없음 → `#f3f4f6` | 라이트박스 상단 정보·캡션 텍스트 | 위 `--lightbox-bg` 행 참조 (`>= 4.5:1`) |
| `--lightbox-btn-bg` (신규) | 없음 → `rgba(255, 255, 255, 0.12)` | 없음 → `rgba(255, 255, 255, 0.12)` | 라이트박스 닫기·이전/다음·줌 버튼 면 | `#ffffff` 대 합성 배경 `11.94:1` (`>= 4.5:1`) |
| `--lightbox-btn-border` (신규) | 없음 → `#7b8290` | 없음 → `#7b8290` | 라이트박스 버튼 테두리 | `--lightbox-bg` 대 `4.42:1` (`>= 3.0:1`) |
| `--lightbox-orig-bg` (신규) | 없음 → `rgba(127, 169, 232, 0.22)` | 없음 → `rgba(127, 169, 232, 0.22)` | 라이트박스 하단 `원본 N쪽 ↗` 브릿지 버튼 면 | `--lightbox-orig-fg` 대 합성 배경 `9.06:1` |
| `--lightbox-orig-fg` (신규) | 없음 → `#d8e7ff` | 없음 → `#d8e7ff` | 라이트박스 하단 `원본 N쪽 ↗` 글자 | 위 `--lightbox-orig-bg` 행 참조 (`>= 4.5:1`) |
| `--lightbox-orig-border` (신규) | 없음 → `#7fa9e8` | 없음 → `#7fa9e8` | 라이트박스 하단 `원본 N쪽 ↗` 테두리 | `--lightbox-bg` 대 `7.11:1` (`>= 3.0:1`) |
| `--fig-badge-bg` (신규) | 없음 → `rgba(18, 20, 24, 0.78)` | 없음 → `rgba(18, 20, 24, 0.78)` | 본문 그림 우하단 확대 배지(`⤢`) 배경 | `#ffffff` 대 합성 배경 `9.17:1` (`>= 4.5:1`) |

*(문서 열기 사전 안내 칩은 기존 `--tint` 배경 + `--muted` 글자를 그대로 사용하며, 대비는 라이트 `5.92:1` / 다크 `5.96:1`로 `>= 4.5:1` 충족.)*

---

## 4. 레이아웃

기준 폭 390px 세로 / 360px 세로 공통 적용.

| 화면 | 요소 | 현재 (`b8e2311`) | 제안 (`DR-05`) | 치수·위치 |
|---|---|---|---|---|
| 문서 열기 | 화면 제목 `h2` | 26px 굵은 글씨로 카드 밖 좌측 상단에 노출(DEC-180) | `.sr-only`로 시각 숨김(스크린 리더 랜드마크 및 DOM 유지, 읽기·원본 화면과 통일) | 세로 약 `40px` 확보 → 히어로 카드와 보관 안내가 첫 화면에 안정적으로 수납 |
| 문서 열기 | 사전 안내 칩 2개 | `border: 1px solid var(--border-strong)`으로 버튼처럼 보임 | **`border: 0; background: var(--tint); color: var(--muted);`** 정보 배지로 변경 | `padding: 4px 10px; border-radius: 999px; font-size: 12px;` (비인터랙티브 칩) |
| 문서 열기 | 스테이지 하단 여백 (`.open-stage`) | 보관 안내 마지막 줄이 iOS Safari 플로팅 주소창에 살짝 가림 | `min-height: calc(100dvh - 116px); padding-bottom: calc(16px + env(safe-area-inset-bottom));` | Safari 하단 주소창 위로 보관 안내 박스 전체 노출(짧은 화면은 자연 스크롤) |
| 한 열 읽기 | 그림 블록 (`.fig`) & 트리거 | `.fig img`가 좌측 정렬, 클릭 무반응 | `.fig-trigger` 버튼으로 이미지를 감싸 **`display: block; margin: 0 auto; position: relative; border: 0; padding: 0; background: transparent; cursor: zoom-in;`** 적용. 우하단 `8px` 위치에 원형 확대 배지(`.fig-expand-badge`, `30px × 30px`, `⤢` 장식 SVG, `aria-hidden="true"`). 이미지 로드 실패(`failed`) 시에는 트리거/배지 없이 기존 오류 문구만 표시. | 이미지 폭이 화면보다 작아도 카드 정중앙 배치. `.fig-trigger`는 버튼이므로 `useImmersiveChrome`의 본문 탭 토글과 간섭 0. |
| 한 열 읽기 | 그림 라이트박스 (`FigureLightbox`, `<dialog>`) | 없음 | 전체 뷰포트 `<dialog class="fig-lightbox">` (`width: 100%; height: 100%; max-width: none; max-height: none; margin: 0; padding: 0; border: 0; background: var(--lightbox-bg);`). 3단 세로 플렉스: ① 상단바(`padding: calc(12px + env(safe-area-inset-top)) 14px 8px;`): 좌 `{idx} / {total}` + `{page}쪽`, 우 닫기 `✕`(44×44px) ② 중앙 스테이지(`flex: 1; overflow: auto; display: flex;`): `100%`일 때 `align-items: center; justify-content: center;`, `160%`/`220%` 확대 시 `align-items: flex-start; justify-content: flex-start;` ③ 하단바(`padding: 10px 14px calc(16px + env(safe-area-inset-bottom));`): 캡션(있을 때만, 최대 3줄) + 컨트롤 1줄(`‹` · `{zoom}%` · `원본 {page}쪽 ↗` · `›`). | 모든 컨트롤 버튼 `min-width: 44px; min-height: 44px; border-radius: 999px;`. 360px에서도 4개 버튼이 1줄에 넘침 없이 배치(`gap: 6px`). 그림이 1장뿐이면 `‹`/`›`는 비활성(`disabled`). |

---

## 5. 인터랙션

| 요소 | 트리거 | 동작 | 임계값·시간 | reduced-motion |
|---|---|---|---|---|
| 본문 그림 트리거 (`.fig-trigger`) | 탭 / 클릭 / Enter·Space | `dialog.showModal()`로 해당 그림 인덱스의 라이트박스 열기 (`zoom = 100%` 초기화, 배경 스크롤 잠금) | 페이드 `180ms` + 이미지 팝 `scale(0.94→1)` `200ms cubic-bezier(0.22, 1, 0.36, 1)` | `animation: none; transition: none;` (즉시 열림) |
| 라이트박스 확대 | 중앙 이미지 탭 또는 하단 `zoom` 버튼 탭 | `100% → 160% → 220% → 100%` 순환 토글. 확대 시 스테이지 스크롤로 세부 확인 | `width` 전환 `180ms ease` | 즉시 전환 |
| 앨범 좌우 탐색 | 하단 `‹` / `›` 버튼 또는 키보드 `ArrowLeft` / `ArrowRight` | 준비된 구간의 이전/다음 그림으로 이동하고 배율을 `100%`로 리셋 | 경계(첫/끝 그림)에서 버튼 `disabled` | 즉시 전환 |
| 라이트박스 닫기 | 상단 `✕` 버튼 · 어두운 배경(스테이지 빈 영역) 탭 · `Escape` 키 | `dialog.close()` 실행 → 읽던 스크롤 위치 변화 `0px` 유지 + 호출했던 `.fig-trigger` 버튼으로 포커스 복귀 | 즉시 닫힘 | 즉시 닫힘 |
| 원본 쪽 연결 | 하단 `원본 {page}쪽 ↗` 버튼 탭 | 라이트박스를 닫고 해당 그림의 `{ page, blockId, kind: "figure" }`로 기존 `onOpenOriginal` 호출(원본 보기 → 복귀 시 해당 그림 블록으로 돌아옴) | — | — |

---

## 6. 접근성

- **대비**: 3절 표의 모든 신규 토큰 조합이 라이트·다크에서 글자 `>= 4.5:1`, 비글자 `>= 3.0:1`을 만족한다(최저치 `--lightbox-btn-border` `4.42:1`, 사전 안내 칩 `5.92:1`).
- **문서 열기 `h2` 유지**: `main[data-testid="screen-open"] > h2`는 DOM에서 삭제하지 않고 `.sr-only`로만 숨겨 스크린 리더 랜드마크 계층을 그대로 유지한다.
- **라이트박스 모달 표준**: 네이티브 `<dialog>`의 `showModal()`을 사용해 Top Layer 승격, 외부 요소 `inert` 처리(포커스 트랩), `Escape` 키 닫기, 닫힘 시 호출 버튼 포커스 복귀를 보장한다. `<dialog>`에는 `aria-label={t("lightbox.aria")}`를 둔다.
- **버튼 접근성 이름**:
  - `.fig-trigger`: `aria-label={t("lightbox.openAria", { page })}` (내부 확대 배지 `⤢`는 `aria-hidden="true"`).
  - 닫기 `✕`, 이전 `‹`, 다음 `›`, 확대 `{zoom}%`: 모두 `aria-label` 제공, `min-width: 44px; min-height: 44px;`.
- **읽기 설정·캐시 불변 (Q-UI-CACHE-1, Q-UI005-2)**:
  - 라이트박스 열기·닫기·앨범 탐색 중 서버 요청(`parse`, `segment_request`, `open`) 0회, 본문 스크롤 위치 변화 0px.
  - `.fig-trigger`는 이미지 크기(`max-width: 100%`)를 따르므로 360px/390px × 40가지 읽기 설정 조합에서 가로 넘침 0px 유지.
  - `SelectionBar`가 떠 있을 때 그림을 눌러 라이트박스를 열면 선택을 해제하거나 Top Layer 위로 덮어 겹침이 없게 한다.

---

## 7. 문구 (ko / en)

기존 키 삭제·변경 없음. 라이트박스용 신규 키 7쌍만 `frontend/src/i18n/ko.ts`·`en.ts`에 동일하게 추가한다.

| 키 | ko | en | 비고 |
|---|---|---|---|
| `lightbox.aria` | `그림 크게 보기` | `Image viewer` | `<dialog>` 접근성 이름 |
| `lightbox.openAria` | `{page}쪽 그림 크게 보기` | `Enlarge figure on page {page}` | `.fig-trigger` 버튼 `aria-label` |
| `lightbox.close` | `닫기` | `Close` | 상단 `✕` 버튼 `aria-label` |
| `lightbox.prev` | `이전 그림` | `Previous figure` | 하단 `‹` 버튼 `aria-label` |
| `lightbox.next` | `다음 그림` | `Next figure` | 하단 `›` 버튼 `aria-label` |
| `lightbox.zoomAria` | `확대 배율 {zoom}% (눌러서 변경)` | `Zoom {zoom}% (press to change)` | 하단 줌 버튼 `aria-label` |
| `lightbox.originalShort` | `원본 {page}쪽` | `Original p.{page}` | 하단 원본 브릿지 버튼 (화살표 `↗`는 장식) |

---

## 8. 파일별 변경 범위

| 파일 | 변경 | 담당 (Generator 역할) |
|---|---|---|
| `frontend/src/reader/FigureLightbox.tsx` (신규) | 네이티브 `<dialog>` 기반 중앙 팝업 라이트박스(앨범 뷰): 카운터, `100%/160%/220%` 확대 토글, 좌우 앨범 탐색, 키보드(`Esc`/`←`/`→`), 배경 탭 닫기, `원본 N쪽` 브릿지 + 단위 테스트(`FigureLightbox.test.tsx`) | generator-frontend |
| `frontend/src/reader/ReaderView.tsx` | 준비된 구간 내 유효 그림 목록(`assetId` 있고 로드 실패 아닌 항목) 수집, `<figure>` 이미지를 `<button class="fig-trigger">` + 우하단 `ExpandIcon` 배지로 감싸기, `FigureLightbox` 연동 | generator-frontend |
| `frontend/src/ui/icons.tsx` | 장식용 `ExpandIcon`(`⤢`, `aria-hidden="true"`) 추가 | generator-frontend |
| `frontend/src/styles.css` | ① `main[data-testid="screen-open"] > h2` `.sr-only` 처리 ② `.open-chip` `border: 0` ③ `.open-stage` 하단 `safe-area` 여유 보강 ④ `.fig-trigger` 가운데 정렬·`.fig-expand-badge` ⑤ 3절 라이트박스 토큰 및 `.fig-lightbox` 스타일·`reduced-motion` | generator-frontend |
| `frontend/src/i18n/ko.ts`, `frontend/src/i18n/en.ts` | 7절 신규 키 7쌍 추가 | generator-frontend |

**바꾸지 않는 파일**: `backend/` 전체, `PRD.md`, `samples/`, `scripts/baseline.sha256`, `frontend/package.json`(새 패키지 없음).

---

## 9. 테스트 영향

| 구분 | 내용 |
|---|---|
| 기존 테스트 같은 의미 수정 (DEC-095) | ① `e2e/test_t14_design.py`·T22 관련 테스트 중 `main[data-testid="screen-open"] > h2`가 시각적으로 보인다고 전제한 대비/높이 단언이 있다면 `.sr-only` 기준(시각 제목은 `.open-headline`)으로 같은 의미 수정. ② `ReaderView.test.tsx`: `<figure>` 안에 `<img>`를 감싼 `.fig-trigger` 버튼이 추가되더라도 기존 `figure`·`img`·`figcaption`·`data-block-id`·`open-original` 구조는 불변. |
| 새 자동 검증 | ① `FigureLightbox.test.tsx`(Vitest): 그림 클릭 시 열림, `100→160→220→100%` 확대 순환, `‹`/`›` 및 `ArrowLeft`/`ArrowRight` 앨범 탐색, 첫/끝 그림 버튼 비활성, `Esc`/닫기/배경 클릭 시 닫힘 및 포커스 복귀, `원본 N쪽` 클릭 시 닫히고 `onOpenOriginal` 호출 확인. ② `e2e/test_dr05_open_lightbox.py`: 390px/360px × 라이트/다크 × ko/en에서 문서 열기 `h2` `.sr-only`·칩 테두리 0·보관 안내 뷰포트 수납 확인, 본문 그림 가운데 정렬·탭 시 라이트박스 열림(안 C 크롬 토글 무간섭)·확대·앨범 넘김·닫기 후 스크롤 위치 변화 0px·서버 요청 증가 0회·신규 토큰 대비(4.5:1/3:1) 검증. |
| 관련 QUALITY ID | `Q-UI-DESIGN-1`, `Q-UI-CONTRAST-1`, `Q-UI-CACHE-1`, `Q-UI005-2`, `Q-NF-A11Y-1`, `Q-NF-COMPAT-1` |
| 실제 파서·실기기가 필요한 확인 | iPhone Safari 실기기에서 ① 문서 열기 보관 안내 박스가 하단 플로팅 주소창과 겹치지 않는지, ② 실제 PDF 그림 탭 시 라이트박스 열림·확대 스크롤·닫기 복귀가 자연스러운지 확인. |

---

## 10. 디자인 검토 체크리스트

- [ ] 390px·360px 문서 열기 화면에서 중복 `문서 열기` `h2`가 시각적으로 사라지고, 히어로 카드와 하단 보관 안내 박스가 iOS Safari 하단 주소창과 겹치지 않고 한 화면에 깔끔히 수납된다.
- [ ] 문서 열기 화면의 `PDF 전용 · 최대 30MB`, `5쪽씩 빠른 변환` 칩이 테두리 없는 연한 정보 배지로 보여 검은색 `PDF 파일 선택` 버튼에만 시선이 집중된다.
- [ ] 한 열 읽기 본문에서 폭이 작은 그림도 `<figure>` 카드 정중앙에 놓이고, 우하단의 작은 확대 배지(`⤢`)가 그림 내용을 크게 가리지 않으면서 탭 가능함을 알린다.
- [ ] 본문 그림을 탭하면 안 C 상·하단 바 토글과 충돌 없이 어두운 배경 위 중앙 라이트박스가 즉시 열리며, 닫았을 때 읽던 본문 스크롤 위치가 1px도 흔들리지 않는다.
- [ ] 라이트박스 안에서 이미지 탭 또는 줌 버튼으로 `100% · 160% · 220%` 확대가 동작해 작은 라벨을 선명하게 볼 수 있고, `‹ ›` 버튼으로 준비된 구간의 다른 그림으로 바로 넘어갈 수 있다.
- [ ] 라이트박스 하단 `원본 N쪽 ↗` 버튼을 누르면 라이트박스가 닫히고 해당 원본 쪽으로 정상 이동하며, `읽기로 돌아가기` 시 원래 그림 블록으로 복귀한다.
- [ ] `prefers-reduced-motion: reduce`에서 라이트박스 팝업·확대 애니메이션이 비활성화된다.
- 검토 환경: 390px 브라우저 / 360px 브라우저 / iPhone Safari 실기기(PR 미리보기)

---

## 11. DEC 초안

Orchestrator가 PO 승인 후 번호를 붙여 `docs/DECISION.md`에 옮긴다.

### DEC-NNN · 문서 열기 화면 다듬기(h2 시각 숨김·테두리 없는 정보 칩) 및 본문 그림 인라인 라이트박스(앨범 뷰) 도입 (DR-05)
- **Related Requirement**: FR-001, FR-002, UI-001~005, PRD-R2 모바일 화면 정리 제안, DEC-180
- **Issue**: ① iPhone Safari 실기기에서 문서 열기 화면의 `h2`(DEC-180 임시 유지)가 상단 세그먼트 탭과 중복되고 좌측에 밀착되어 답답하며, 세로 공간을 밀어 하단 보관 안내가 Safari 주소창에 가린다. 사전 안내 칩의 진한 테두리는 버튼으로 오인된다. ② 한 열 읽기에서 그림 속 작은 글자를 확대해 보려면 매번 `원본 보기`로 화면을 전환해야 해 읽기 흐름이 끊긴다.
- **Options**: ① 현행 유지 ② 문서 열기 화면만 다듬고 그림 확대는 `원본 보기`만 유지 ③ **문서 열기 `h2` `.sr-only`(DEC-180 대체)·정보 칩 테두리 제거·하단 여백 보강 + 본문 그림 가운데 정렬·네이티브 `<dialog>` 기반 인라인 라이트박스(앨범 뷰: `100%/160%/220%` 확대·준비 구간 그림 좌우 탐색·원본 N쪽 브릿지) 도입 (DR-05)**
- **Decision**: ③ 채택(DEC-204로 기록).
- **Reason**: 문서 열기 화면의 첫인상과 iOS Safari 한 화면 수납을 완성하고, 본문 그림 확인을 화면 이탈·서버 요청 0회의 즉시 경험으로 개선하면서 `원본 보기`는 지면 전체·표 확인이라는 본래 역할에 집중시킨다.
- **Impact**: `DEC-180`(문서 열기 `h2` 유지)을 대체한다. 신규 기능(인라인 그림 라이트박스·앨범 탐색)과 신규 i18n 키 7쌍, 신규 컴포넌트 `FigureLightbox.tsx`가 추가된다. 백엔드·파서·API 변경은 없다.
- **Status**: 승인 (사용자, 2026-12-12) — DEC-204

---

## 12. 열린 질문

| # | 질문 | 답할 사람 |
|---|---|---|
| 1 | 라이트박스 안에서 터치 좌우 스와이프 제스처까지 1차에 포함할지, `‹ ›` 버튼 + 키보드 `← →`만 먼저 넣을지 | PO · Generator |
| 2 | 문서 열기 다듬기(소규모 CSS)와 그림 라이트박스(신규 컴포넌트)를 한 작업(`Txx`)으로 묶을지, 두 작업으로 나눌지 | PO · Planner |

---

## 13. 결정 기록

- 2026-12-12 PO(사용자): DR-05 전체 채택(문서 열기 다듬기 + 본문 그림 라이트박스), DEC-204. 라이트박스는 새 요구사항 R2-011(PRD-R2 §3). §12 질문 1 → 스와이프 없이 `‹ ›` 버튼·키보드 `←` `→`만. 질문 2(작업 분할)는 Planner가 정한다. 작업 순서는 T26 앞(바로 다음). 구현 완료 조건에 §10 디자인 검토 체크리스트 포함.

---

## 14. 인계 메모

- 본 라운드 `DR-05`는 iPhone Safari 실기기 검토에서 나온 문서 열기 화면 개선과 본문 그림 인라인 라이트박스(앨범 뷰) 제안을 통합한 초안이다.
- PO 채택 시 Orchestrator가 `DESIGN.md` §0에 반영할 줄:
  - `진행 중 라운드`: `[DR-05](rounds/DR-05-open-polish-figure-lightbox.md) 문서 열기 화면 다듬기 · 본문 그림 인라인 라이트박스(앨범 뷰) — 초안 (PO 검토 대기)`
  - `다음 라운드 번호`: `DR-06`
- 미확인 환경: iPhone Safari 실기기에서 하단 플로팅 주소창과 보관 안내 비겹침, `<dialog>` 확대 시 터치 스크롤 감각.
