# DR-08 · 한 열 읽기 쪽 구분선 정리 (순수 리더 구분선 · 원본 진입 하단 독 일원화)

| 항목 | 내용 |
|---|---|
| 상태 | 승인 (DEC-410) |
| 작성자 | Antigravity (AI 디자이너, PO 실기기 피드백 반영) |
| 작성일 | 2026-12-24 |
| 기준 커밋 | `6bfc5ac` (`main`) |
| 관련 요구사항 | FR-002(한 열 읽기), FR-004(원본 보기 왕복), UI-001~005 |
| 관련 DEC | DEC-093(쪽 진입 복귀 우선순위), DEC-137(DR-03 하단 통합 독 `원본 · 현재 쪽`), DEC-141(쪽 구분선 헤더) |
| 관련 검증 ID | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1 |

---

## 1. 목표

iPhone 실기기 사용 중 슬라이드형·짧은 쪽이 연속되는 PDF(예: 1쪽 표지, 2쪽 목차, 3쪽 요약)를 읽을 때, 쪽마다 파란 강조 색의 `원본 N쪽 보기 ↗` 링크와 `44px` 높이의 쪽 머리줄이 한 화면에 3줄 이상 겹쳐 나타나 리더 몰입을 크게 해치는 문제가 확인됐다.  
DR-03(T23) 이후 하단 통합 독에 **`원본 (현재 쪽)`** 버튼이 상시 제공되고, 본문 그림에는 `그림 출처 · 원본 N쪽 보기` 칩이, 텍스트 없는 쪽에는 `원본 N쪽 보기` 안내 버튼이 이미 존재하므로, 일반 본문 쪽 머리줄의 반복 `원본 N쪽 보기 ↗` 링크를 제거하고 전자책 스타일의 슬림한 중앙 헤어라인 구분선(`— N쪽 —`)으로 정리한다.

---

## 2. 범위 / 범위 밖

- **범위**
  - `frontend/src/reader/ReaderView.tsx`: `.page-head`에서 일반 쪽의 `<OriginalButton kind="page" ... />` 제거. `<p class="page-mark" data-testid="page-mark">`를 양쪽 1px 헤어라인(`.page-rule`) 사이에 중앙 배치.
  - `frontend/src/styles.css`: `.page-head`, `.page-head .page-mark`, `.page-rule`을 슬림한 리더 구분선 스타일로 갱신(세로 높이 `44px → ~22px`).
  - 유지되는 원본 보기 진입 경로 3곳:
    1. **하단 통합 독 `원본 (현재 쪽)`** (현재 읽고 있는 쪽의 원본 보기 진입 + 복귀)
    2. **본문 그림 카드 아래 `그림 출처 · 원본 N쪽 보기` 칩** (`data-entry-kind="figure"`) 및 라이트박스 하단 `원본 N쪽 ↗`
    3. **텍스트 없는 쪽(`noTextPages`) 안내 문단 아래 `원본 N쪽 보기` 버튼** (`data-entry-kind="no-text"`)
- **범위 밖**
  - DR-07 범위(T42 오프라인, T44 문서 열기 안내·준비 범위·워밍업) — 독립 작업으로 분리
  - `OriginalView` 화면 레이아웃, `FigureLightbox`, 하단 통합 독, `SelectionBar`
  - `backend/`, API, 읽기 설정 5가지 CSS 변수 및 앵커 복원 로직
- **새 기능 여부**: 없음 (기존 중복 UI 정리 및 가독성 개선).

---

## 3. 토큰 변경

**해당 없음.** 기존 포커스 잉크 토큰(`--border`, `--muted`, `--surface`)을 그대로 사용한다.

- 쪽 번호 텍스트(`--muted` on `--surface`): 라이트 `#555c65 / #ffffff` = **`6.76:1`**, 다크 `#a0a6ae / #1c1e21` = **`6.81:1`** (WCAG AA `>= 4.5:1` 충족).
- 헤어라인 구분선(`.page-rule`): `1px solid var(--border)` (장식 요소, `aria-hidden="true"`).

---

## 4. 레이아웃

기준 폭 `390px` 세로 / `360px` 세로 공통 적용.

### 4.1 시안 그림

| Before vs After (360×640, 슬라이드형 짧은 쪽 연속, ko, 라이트) | After 확인 (390px, English, 다크) |
|---|---|
| ![쪽 구분선 Before/After](assets/DR-08-reader-page-divider-before-after-light.png) | ![쪽 구분선 다크 영어](assets/DR-08-reader-page-divider-dark-en.png) |

### 4.2 요소·치수 명세

| 화면 | 요소 | 현재 (`6bfc5ac`) | 제안 (`DR-08`) | 치수·위치 |
|---|---|---|---|---|
| 한 열 읽기 | 쪽 구분선 헤더 (`.page-head`) | 좌 `[1쪽]` 캡슐(`--tint`) + 1px 선 + 우 `원본 1쪽 보기 ↗`(`--accent`, `min-height: 44px`). 짧은 슬라이드 3쪽이 연속되면 한 화면에 파란 링크 3줄·`132px` 점유 | **양쪽 헤어라인 + 가운데 연한 쪽 번호(`— 1쪽 —`)**. 마크업: `<div class="page-head"><span class="page-rule" aria-hidden="true" /><p class="page-mark" data-testid="page-mark">{t("reader.page", { page })}</p><span class="page-rule" aria-hidden="true" /></div>`. 일반 쪽의 `OriginalButton(kind="page")` 제거 | `display: flex; align-items: center; gap: 10px; margin: 14px 0 4px;`. `.page-mark`: `flex: none; margin: 0; padding: 0; background: transparent; border-radius: 0; color: var(--muted); font-size: 12px; font-weight: 500; line-height: 1.4;`. 전체 시각 높이 약 `18~22px`(기존 `44px` 대비 **약 50% 축소**) |
| 한 열 읽기 | 텍스트 없는 쪽 원본 버튼 (`kind="no-text"`) | `no-text-notice` 아래 `OriginalButton(kind="no-text")` 표시 | **유지** | 기존과 동일(`min-height: 44px`) |
| 한 열 읽기 | 그림 출처 칩 (`kind="figure"`) | `<figure>` 아래 `그림 출처 · 원본 N쪽 보기` 칩 | **유지** | 기존과 동일(`min-height: 44px`) |
| 한 열 읽기 | 하단 독 `원본 (현재 쪽)` | 현재 `readPage`로 원본 보기 진입 | **유지 (주 진입 경로)** | 기존과 동일(`54px` 독, `44px+` 터치 영역) |

---

## 5. 인터랙션

| 요소 | 트리거 | 동작 | 임계값·시간 | reduced-motion |
|---|---|---|---|---|
| `.page-head` / `.page-mark` | 없음(비대화형 구분선) | 읽기 흐름 중 현재 쪽 위치만 은은히 표시. 본문 탭 시 기존 `useImmersiveChrome` 상하단 바 토글을 방해하지 않음 | — | — |
| 원본 보기 진입 | 본문 탭 → 하단 독 `원본 (현재 쪽)` 탭 | 현재 읽고 있는 쪽(`readPage`)의 원본 보기로 이동, 복귀 시 읽던 블록으로 복원(기존 동작 100% 동일) | 기존과 동일 | 기존과 동일 |

---

## 6. 접근성

- **대비**: `.page-mark`는 `--muted` on `--surface`로 라이트 `6.76:1`, 다크 `6.81:1` (`>= 4.5:1`).
- **랜드마크·스크린 리더**: `<section class="page" data-page={g.page} aria-label={t("reader.page", ...)}>`와 `<p class="page-mark" data-testid="page-mark">` 텍스트(`"1쪽"`, `"Page 1"`)는 그대로 유지한다. 양쪽 `.page-rule`에는 `aria-hidden="true"`를 부여한다.
- **키보드 탐색 개선**: 매 쪽마다 반복되던 중복 `원본 N쪽 보기` 탭 정지점이 사라져, 키보드·스크린 리더 사용자의 본문 탐색 피로도가 크게 줄어든다. 원본 진입은 하단 독(`원본`), 그림 출처 칩, 텍스트 없는 쪽 버튼으로 여전히 키보드 접근 가능하다.
- **읽기 설정 40조합 및 캐시 불변(Q-UI-CACHE-1, Q-UI005-2)**: `.page-mark`는 고정 `12px` UI 크기이며 `flex: none`이므로 360px/390px × 40조합 모두에서 가로 넘침 `0px`, 잘림·겹침 `0`.

---

## 7. 문구 (ko / en)

**해당 없음.** 기존 `reader.page`(`"{page}쪽"` / `"Page {page}"`)와 `reader.original.page`(`no-text` 쪽에서 계속 사용)를 그대로 유지한다. 신규·삭제 키 없음.

---

## 8. 파일별 변경 범위

| 파일 | 변경 | 담당(Generator 역할) |
|---|---|---|
| `frontend/src/reader/ReaderView.tsx` | `.page-head`에서 `OriginalButton(kind="page")` 제거, `.page-mark` 양쪽에 `.page-rule` 배치 (`no-text`·`figure` 버튼은 유지) | generator-frontend |
| `frontend/src/styles.css` | `.page-head`·`.page-head .page-mark` 슬림 중앙 구분선 스타일로 갱신, 미사용 `.orig-btn[data-entry-kind="page"]` 정리 | generator-frontend |

바꾸지 않는 파일: `backend/`, `frontend/src/i18n/*`, `frontend/src/original/OriginalView.tsx`, `frontend/src/settings/*`, `PRD.md`, `docs/design/DESIGN.md`, `docs/DECISION.md`.

---

## 9. 테스트 영향

| 구분 | 내용 |
|---|---|
| 기존 테스트 같은 의미 수정(DEC-095) | 쪽 머리 `data-entry-kind="page"` 버튼 제거에 따라 아래 테스트를 "일반 쪽 머리 버튼 0개, `page-mark` 목록 불변, 원본 진입은 하단 독·그림 출처·`no-text`로 확인"으로 갱신한다:<br>1. `frontend/src/reader/ReaderView.test.tsx` (`.page-head` 안 `page` 버튼 단언 → 미존재 단언, `page-mark` 텍스트 목록 유지)<br>2. `frontend/src/app/Roundtrip.test.tsx` (`q_fr002_4` mock: `page-head` 버튼 대신 하단 독·`figure`·`no-text` 원본 진입 검증)<br>3. `e2e/test_t15_page_entry.py` (쪽 머리 버튼 대신 하단 독 `원본`·`figure`·`no-text` 왕복 및 `page-mark` 표시 검증)<br>4. `e2e/test_t16_selection_bookmark.py` (`pagehead-gap.json` 및 `.orig-btn[data-entry-kind='page']` 측정 블록을 `.page-head .page-mark` 대비·간격 측정으로 대체)<br>5. `e2e/test_open_read.py` (`page-mark` 텍스트 목록 단언은 **변경 없이 통과**, 쪽 2 `open-original` 단언이 있으면 하단 독/그림 출처 기준으로 확인) |
| 새 자동 검증 | 일반 본문 쪽에 `[data-entry-kind="page"]` 버튼 `0`개, `.page-head` 높이 `<= 28px`, `noTextPages`에는 `[data-entry-kind="no-text"]` 1개 유지, 360px/390px × 40조합 넘침 `0px` |
| 관련 QUALITY ID | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1 |
| 실제 파서·실기기가 필요한 확인 | 슬라이드형 PDF(짧은 쪽 3개 이상 연속)에서 본문 가독성 및 하단 독 `원본 (현재 쪽)` 왕복 복귀 확인 |

---

## 10. 디자인 검토 체크리스트

- [ ] 한 열 읽기 본문의 각 쪽 경계에 파란 `원본 N쪽 보기 ↗` 링크가 사라지고, 얇은 헤어라인 가운데 연한 쪽 번호(`— 1쪽 —` / `— Page 1 —`)만 표시된다.
- [ ] 슬라이드형 PDF처럼 내용이 짧은 쪽이 연속될 때도 구분선 높이가 슬림해(`<= 28px`) 본문 흐름을 끊지 않는다.
- [ ] 하단 통합 독 `원본 (현재 쪽)`을 눌러 현재 읽고 있는 쪽의 원본 보기로 이동하고, `읽기로 돌아가기` 시 읽던 위치로 정확히 복귀한다.
- [ ] 본문 그림 아래 `그림 출처 · 원본 N쪽 보기` 칩과 텍스트 없는 쪽의 `원본 N쪽 보기` 버튼은 그대로 동작한다.
- [ ] 360px·390px × 라이트·다크 × 한국어·영어 × 읽기 설정 40조합에서 `.page-head` 가로 넘침 `0px`, 대비 `>= 4.5:1`을 충족한다.
- 검토 환경: 360px·390px 브라우저(라이트·다크, ko·en) + iPhone Safari(슬라이드형 PDF 포함)

---

## 11. DEC 초안

- **Related Requirement**: FR-002(한 열 읽기 가독성), FR-004(원본 보기 왕복), UI-001~005
- **Issue**: DR-03(T23)에서 하단 통합 독에 `원본 (현재 쪽)` 버튼이 도입된 뒤에도, 모든 본문 쪽 경계에 파란 `원본 N쪽 보기 ↗` 버튼이 남아 슬라이드형·짧은 쪽 문서에서 시각 소음과 세로 공간 낭비를 유발한다.
- **Options**:
  1. **안 1 (채택 제안)**: 일반 쪽 머리줄의 `원본 N쪽 보기 ↗` 버튼을 제거하고 슬림한 중앙 헤어라인 구분선(`— N쪽 —`)만 표시. 원본 진입은 하단 독 `원본 (현재 쪽)`, 그림 출처 칩, 텍스트 없는 쪽 버튼으로 일원화.
  2. **안 2**: 오른쪽 파란 링크만 없애고 가운데 `N쪽` 숫자 자체를 탭 가능한 원본 진입 버튼(`44px`)으로 통합.
- **Decision**: 안 1을 DR-08로 채택한다(DR-07 T42/T44와 분리해 독립 작업으로 반영).
- **Reason**: 리더 본질에 가장 충실한 미니멀 시각 밀도를 제공하며, 세로 높이를 절반(`44px → ~22px`)으로 줄여 짧은 쪽 문서에서도 읽기 몰입을 지킨다.
- **Impact**: `ReaderView.tsx`, `styles.css`, 기존 쪽 머리 원본 버튼 테스트(`ReaderView.test.tsx`, `Roundtrip.test.tsx`, `test_t15_page_entry.py`, `test_t16_selection_bookmark.py`) 갱신.
- **Status**: 확인 대기 (사용자)

---

## 12. 열린 질문

| # | 질문 | 답할 사람 |
|---|---|---|
| 1 | DR-08 구현 시점을 T42/T44 직후로 잡을지, 별도 소형 작업으로 먼저 반영할지? | PO · Orchestrator |

---

## 13. 결정 기록

- 2026-12-24 · PO 채택(안 1), DEC-410. 사용자 결정 DEC-091(쪽마다 원본 버튼 1개)을 대체한다. T44 뒤의 별도 작업으로 한다(§12 질문 1의 답).
- 고칠 기존 테스트는 §9의 목록보다 많다. 대상은 작업 지시서에서 확정한다.

---

## 14. 인계 메모

- 본 라운드는 DR-07 요청서(T42·T44)의 범위를 흐리지 않기 위해 의도적으로 `DR-08`로 분리했다.
- 구현 시 9절의 기존 테스트 4개(`ReaderView.test.tsx`, `Roundtrip.test.tsx`, `test_t15_page_entry.py`, `test_t16_selection_bookmark.py`)는 DEC-095(같은 의미 수정) 절차에 따라 DR-08 DEC를 근거로 함께 갱신해야 한다.
