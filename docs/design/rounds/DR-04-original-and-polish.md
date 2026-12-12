# DR-04 · 원본 보기 세로 정렬·빈 상태 정리·상태 알림 시각 숨김·미니 배지 경량화 (DR-03 후속 마감)

| 항목 | 내용 |
|---|---|
| 상태 | 적용됨 (T29, 2026-12-12) · 승인 DEC-197 |
| 작성자 | Antigravity (AI 디자이너, T24/T23 디자인 검토 반영) |
| 작성일 | 2026-12-12 |
| 기준 커밋 | `556f028` (`main`, PR #18 병합 직후) |
| 관련 요구사항 | FR-001, FR-002, UI-001~005, [DR-03](DR-03-immersive-reader-shell.md) §12 질문 6~10 |
| 관련 DEC | DEC-137(DR-03 채택), DEC-152, DEC-189, DEC-193~196 |
| 관련 검증 ID | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1, Q-NF-A11Y-1, Q-NF-COMPAT-1 |

> **DR-03 §12 질문 6~10 (`DESIGN.md` §0 질문 8) 일괄 해소 라운드**  
> T24(PR #18)와 T23 디자인 검토에서 제기된 5개 시각·UX 이슈를 최소 변경으로 깔끔하게 마감하기 위한 후속 명세다.

---

## 1. 목표

T24 원본 보기와 T23 몰입형 읽기의 실기기·스크린샷 검토에서 드러난 4가지 시각 잡음(① 원본 숨김 시 위쪽 52px 빈 띠 + 16:9 가로 슬라이드 상단 쏠림, ② 문서 없는 원본 화면의 `+`·`100%` 활성 표시, ③ 페이지 바닥 `원본 보기 화면` 상태 문구 노출, ④ 우하단 미니 배지의 본문 가림 및 독/필 숨김 이동량 명세 불일치)을 해소해 DR-03의 시각적 완성도를 마무리한다.

---

## 2. 범위 / 범위 밖

- **범위**
  1. **원본 보기 세로 가운데 정렬(질문 6·7 통합 해법)**: 100% 맞춤 배율 기준은 '폭 맞춤'을 유지하되, `100dvh` 스테이지 안에서 PDF 캔버스를 세로 가운데 정렬(`margin-block: auto`)한다.
  2. **문서 없는 원본 화면 정리(질문 8)**: `!file` 빈 상태에서 하단 `.orig-pill`과 상단 `맞춤` 버튼을 숨긴다(기존 테스트가 DOM 존재를 요구하는 경우의 최소 대안도 함께 명시).
  3. **상태 알림(`.live`) 전 화면 시각 숨김(질문 9)**: `role="status" aria-live="polite"`는 그대로 유지하되, 문서 열기·원본 보기에서도 시각적으로는 `.sr-only` 처리해 바닥 잡음 문구를 없앤다.
  4. **T23 후속 마감(질문 10)**:
     - 독·원본 필 숨김 이동량 `+ 12px`(DEC-189·195)을 공식 명세로 확정.
     - 한 열 읽기 우하단 미니 배지를 `4 / 11쪽 · 메뉴`에서 경량 숫자 칩 **`4/11`**(시각 높이 `28px`, 터치 히트 영역 `44px` 유지)로 축소해 본문 가림 면적을 절반 이하로 줄인다.
- **범위 밖**
  - 백엔드(`backend/`), API, Docling 파서, 원본 PDF 렌더링 배율 단계(`ZOOMS = [100..400]`) 및 '폭 맞춤' 기본 정책.
  - `.reader`의 읽기 설정 CSS 변수 및 앵커 복원 로직.
  - `DESIGN.md` §0 질문 5의 미사용 토큰/키 정리(별도 정리 작업으로 분리 가능).
- **새 기능 여부**: 없음 (기존 화면의 레이아웃·표시 조건·치수 보정만 포함).

---

## 3. 토큰 변경

기존 포커스 잉크 토큰은 유지하고, 경량 미니 배지의 가독성과 투과감 균형을 위해 `--pill-glass`의 불투명도만 미세 조정한다(WCAG 2.1 상대 휘도 검증 완료).

| 토큰 | 라이트 현재 → 제안 | 다크 현재 → 제안 | 쓰는 곳 | 대비 (대상 배경, 비) |
|---|---|---|---|---|
| `--pill-glass` | `rgba(27, 29, 33, 0.82)` → `rgba(27, 29, 33, 0.72)` | `rgba(38, 41, 45, 0.92)` → `rgba(38, 41, 45, 0.85)` | 한 열 읽기 숨김 시 우하단 경량 미니 배지(`4/11`) | `--pill-fg` 대 합성 배경: 라이트 `#ffffff` / `#5b5c5f` = `6.69:1`, 다크 `#e6e7e9` / `#24272b` = `12.12:1` (모두 `>= 4.5:1`) |

*(참고: 시각 토스트 `.toast`는 기존 대비·가독성을 유지하기 위해 `background: var(--primary-bg); color: var(--primary-fg);` 또는 기존 불투명도 `0.88+`를 유지해도 무방하다.)*

---

## 4. 레이아웃

기준 폭 390px 세로 / 360px 세로 공통 적용.

| 화면 | 요소 | 현재 (`556f028`) | 제안 (`DR-04`) | 치수·위치 |
|---|---|---|---|---|
| 원본 보기 (파일 있음) | 스테이지(`.orig-scroll`) & `<canvas>` | `main`에 `padding: 52px 0 0;`, `.orig-scroll`은 `min-height: calc(100dvh - 52px);`이며 `canvas`가 상단 고정 → 숨김 시 위쪽 52px 빈 띠, 16:9 슬라이드 상단 26% 쏠림 | `main[data-testid="screen-original"]`의 `padding-top: 52px` 제거. `.original[data-bars="fixed"] .orig-scroll`에 **`min-height: 100dvh; display: flex; flex-direction: column; padding: 52px 0 calc(76px + env(safe-area-inset-bottom));`** 적용, `canvas`에 **`margin-block: auto; flex: none;`** 적용 | ① 16:9 슬라이드(219px)와 A4 세로 문서(551px) 모두 상·하단 바 사이의 정중앙에 균형 배치. ② 숨김 탭 시 `canvas` 위치 점프 0px. ③ 확대(150%~400%)해서 캔버스가 뷰포트보다 커지면 `margin-block: auto`가 자동으로 `0`이 되어 위쪽부터 자연 스크롤되며 상단 52px 영역까지 풀스크린 활용. ④ 가로 확대 시 `margin-inline`은 건드리지 않아 좌측 잘림 0. |
| 원본 보기 (파일 없음, `!file`) | 하단 필(`.orig-pill`) & 상단 `맞춤`(`.orig-fit`) | `!file`이어도 필이 노출되고 `+`·`100%`가 활성 상태로 보임 | **권장안(①)**: `!file`이면 `.orig-pill`과 `.orig-fit`을 렌더링하지 않음(오류 안내 카드와 `← 읽기로 돌아가기`만 표시). **테스트 호환 대안(②)**: DOM 유지가 필요하면 `zoom-in`·`zoom-out`·`zoom-fit` 모두 `disabled={!canNav \|\| ...}`로 비활성화하고 `zoom-level`은 `opacity: 0.5`. | 빈 상태에서 조작 불가능한 컨트롤 노출 0. |
| 공통 (문서 열기·읽기·원본) | 상태 알림 (`.live`) | 읽기 화면 외(원본 보기·문서 열기)에서 페이지 바닥에 `원본 보기 화면` 회색 글자가 노출됨 | `.live`에 `.sr-only` 스타일을 전 화면 공통 적용해 시각적으로 숨기고, 스크린 리더 알림(`role="status" aria-live="polite"`)만 유지. | Safari 주소창 위·카드 아래 바닥 잡음 문구 제거. 행동 결과 시각 피드백은 읽기 화면의 기존 `.toast`가 담당. |
| 한 열 읽기 (숨김 상태) | 우하단 미니 배지 (`.mini-menu-pill`) | `4 / 11쪽 · 메뉴` (폭 ~108px, 시각 높이 36px)가 우하단 본문·버튼 일부 가림 | 텍스트를 **`{page}/{total}`**(예: `4/11`)로 축소. 내부 시각 칩은 `height: 28px; padding: 0 10px; border-radius: 999px; font-size: 12px; font-weight: 600;`으로 줄이되, 버튼 자체는 투명 패딩으로 **`min-width: 44px; min-height: 44px;`** 터치 영역을 유지. | 시각 폭 약 48px(기존 대비 55% 축소)로 본문 가림 최소화 + 현재 쪽·메뉴 호출 단서 유지. |
| 한 열 읽기 & 원본 보기 | 하단 독·필 숨김 이동량 | DR-03 §4 표기는 `calc(120% + safe-area)`, 구현은 `+ 12px` 보정(DEC-189·195) | **`translateY(calc(120% + 12px + env(safe-area-inset-bottom)))`**를 정본 치수로 확정. | 숨김 시 하단 1.2px 잔상 완전 제거. |

---

## 5. 인터랙션

| 요소 | 트리거 | 동작 | 임계값·시간 | reduced-motion |
|---|---|---|---|---|
| 원본 보기 캔버스 세로 정렬 | 캔버스 1회 탭(상·하단 바 숨김/표시) | 상·하단 바만 슬라이드 인/아웃, `canvas` 좌표는 불변(Layout Shift 0px) | `180ms ease-out` (현행 유지) | `transition: none` |
| 경량 미니 배지 (`4/11`) | 1회 탭 | 상·하단 바 즉시 복귀 (현행과 동일) | 1탭 | 즉시 전환 |

---

## 6. 접근성

- **대비**: 경량 미니 배지 라이트 `6.69:1` / 다크 `12.12:1` (기준 `>= 4.5:1` 통과).
- **터치 타겟**: 경량 미니 배지의 시각 칩은 `28px` 높이이지만, 버튼 래퍼(`<button class="mini-menu-pill">`)에 `min-width: 44px; min-height: 44px; background: transparent; border: 0; padding: 8px;`를 두고 내부 `<span class="mini-menu-chip">`에 배경·높이 `28px`를 입혀 **실제 터치 영역 44px 이상**을 엄격히 지킨다.
- **스크린 리더 알림**: `.live`가 전 화면에서 `.sr-only`가 되더라도 `role="status" aria-live="polite"`와 선택 언어 문구(`원본 보기 화면` 등)는 DOM에 그대로 유지되므로 `Q-NF-A11Y-1` 계약을 100% 충족한다.
- **미니 배지 접근성 이름**: 시각 글자가 `4/11`로 짧아지므로 기존 `aria-label={t("dock.miniMenuAria", { page, total })}`("현재 4쪽, 메뉴 열기")를 그대로 유지한다.

---

## 7. 문구 (ko / en)

기존 키 삭제 없음. 미니 배지 시각 텍스트는 언어 중립 숫자 표기 `{page}/{total}`(원본 필의 `original-pill-page`와 동일한 형식)을 사용해 신규 번역 부담이 없다. (`dock.miniMenu` 키는 기존 호환을 위해 유지하거나 미사용 정리 대상에 남긴다.)

| 키 | ko | en | 비고 |
|---|---|---|---|
| *(신규 키 없음)* | — | — | 미니 배지 시각 표기는 `{page}/{total}`, `aria-label`은 기존 `dock.miniMenuAria` 재사용 |

---

## 8. 파일별 변경 범위

| 파일 | 변경 | 담당 (Generator 역할) |
|---|---|---|
| `frontend/src/styles.css` | ① `.app[data-original-bar] main[data-testid="screen-original"]` `padding-top: 0`, `.original[data-bars="fixed"] .orig-scroll` `display: flex; flex-direction: column; min-height: 100dvh; padding: 52px 0 calc(76px + env(safe-area-inset-bottom));`, `canvas { margin-block: auto; flex: none; }` ② `.live`에 `.sr-only` 적용 ③ `--pill-glass` 미세 조정 및 `.mini-menu-pill` / `.mini-menu-chip` 44px 히트영역 + 28px 시각 칩 분리 | generator-frontend |
| `frontend/src/original/OriginalView.tsx` | `!file`일 때 `.orig-pill`·`.orig-fit` 조건부 숨김 (PO가 대안 ② 선택 시 `zoom-in`/`zoom-out`/`zoom-fit`에 `!canNav` 비활성화 추가) | generator-frontend |
| `frontend/src/reader/ReaderDock.tsx` | 미니 배지 표시 텍스트 `{page}/{total}` 및 내부 `.mini-menu-chip` 스팬 분리 | generator-frontend |

**바꾸지 않는 파일**: `backend/` 전체, `PRD.md`, `samples/`, `scripts/baseline.sha256`, `frontend/package.json`.

---

## 9. 테스트 영향

| 구분 | 내용 |
|---|---|
| 기존 테스트 같은 의미 수정 (DEC-095) | ① `OriginalView.test.tsx` / `e2e/test_original.py`: `!file` 빈 상태에서 `.orig-pill` 숨김(권장안 ①) 채택 시, 빈 상태 줌 버튼 존재 단언을 "필 미노출"로 같은 의미 수정(대안 ② 채택 시 `zoom-in` disabled 단언 추가). ② `e2e/test_dr03_immersive.py`: 원본 캔버스 상단 좌표·가시 영역 단언을 세로 가운데 정렬 기준으로 갱신, 미니 배지 텍스트 `{page}/{total}` 확인. |
| 새 자동 검증 | ① 16:9 가로 슬라이드(960×540pt) 390px에서 캔버스 중심 Y가 뷰포트 중심 ±20px 이내인지 단언. ② 탭 숨김 전후 캔버스 `getBoundingClientRect().top` 변화 `0px` 단언. ③ `!file` 원본 화면에서 활성 줌 버튼 0개 단언. ④ 경량 미니 배지 버튼 크기 `>= 44×44px` 및 대비 `>= 4.5:1` 단언. |
| 관련 QUALITY ID | `Q-UI-DESIGN-1`, `Q-UI-CONTRAST-1`, `Q-NF-A11Y-1`, `Q-NF-COMPAT-1` |
| 실제 파서·실기기가 필요한 확인 | iPhone Safari 실기기에서 16:9 슬라이드 중앙 정렬, 확대(200%) 시 상단 52px 영역까지 스크롤 가능 여부, Safari 주소창 위 바닥 문구 미노출 확인. |

---

## 10. 디자인 검토 체크리스트

- [ ] 390px·360px 원본 보기에서 16:9 가로 슬라이드와 A4 세로 문서 모두 상·하단 바 사이의 세로 정중앙에 균형 있게 배치된다.
- [ ] 원본 캔버스를 탭해 상·하단 바를 숨길 때 지면이 위아래로 점프하지 않으며(0px), 150%~400% 확대 후 위로 스크롤하면 상단 52px 영역까지 지면이 올라온다.
- [ ] 문서 없이 원본 보기를 열었을 때 쓸 수 없는 `+`·`100%` 버튼이 활성으로 보이지 않는다(필 숨김 또는 전체 비활성).
- [ ] 원본 보기와 문서 열기 화면 맨 아래에 `원본 보기 화면` 같은 상태 문구가 시각적으로 노출되지 않는다(스크린 리더용 `role="status"`는 유지).
- [ ] 한 열 읽기 숨김 상태에서 우하단 미니 배지가 `4/11` 경량 칩으로 줄어 본문 가림이 현저히 줄었고, 한 손 탭이 여전히 편하다(터치 영역 44px).
- 검토 환경: 390px 브라우저 / 360px 브라우저 / iPhone Safari 실기기(PR 미리보기)

---

## 11. DEC 초안

Orchestrator가 PO 승인 후 번호를 붙여 `docs/DECISION.md`에 옮긴다.

### DEC-NNN · DR-04 원본 보기 세로 가운데 정렬·빈 상태 정리·상태 알림 시각 숨김·미니 배지 경량화
- **Related Requirement**: FR-001, FR-002, UI-001~005, DR-03 §12 질문 6~10
- **Issue**: T24(PR #18) 및 T23 디자인 검토에서 ① 원본 숨김 시 위쪽 52px 빈 띠, ② 16:9 가로 슬라이드의 상단 26% 쏠림 및 하단 74% 공백, ③ 파일 없는 원본 화면의 `+`·`100%` 활성 표시, ④ 페이지 바닥 `원본 보기 화면` 시각 문구 노출, ⑤ 우하단 미니 배지의 본문 가림 및 독/필 숨김 이동량 `+ 12px` 명세 차이가 확인됐다.
- **Options**: ① 현행 유지 ② 높이 맞춤 전환 + 숨김 시 캔버스 상단 이동 ③ **폭 맞춤 유지 + `100dvh` 세로 가운데 정렬(`margin-block: auto`), `!file` 시 필·`맞춤` 숨김, `.live` 전 화면 `.sr-only`, 미니 배지 `4/11` 경량 칩 + 숨김 이동량 `+ 12px` 확정 (DR-04)**
- **Decision**: ③ 채택(DEC-197로 기록).
- **Reason**: 탭 시 Layout Shift(지면 점프)와 가로 슬라이드 좌우 잘림을 피하면서도 상·하 여백 균형을 맞추고, 빈 상태·바닥 문구·배지 가림 같은 시각 잡음을 최소 변경으로 제거한다.
- **Impact**: `styles.css`, `OriginalView.tsx`, `ReaderDock.tsx` 3개 파일만 수정. `DR-03` §12 질문 6~10과 `DESIGN.md` §0 질문 8을 일괄 해소한다.
- **Status**: 승인 (사용자, 2026-12-12) — DEC-197

---

## 12. 열린 질문

| # | 질문 | 답할 사람 |
|---|---|---|
| 1 | 문서 없는 원본 화면(`!file`)에서 권장안 ①(필·`맞춤` 숨김)과 대안 ②(DOM 유지 + 전부 비활성) 중 어느 쪽을 택할지 | PO |
| 2 | 우하단 미니 배지를 `4/11` 경량 칩(안 A, 본 라운드 기본안)으로 갈지, 아예 제거(안 B, 진행선만 유지)할지 | PO |

---

## 13. 결정 기록

- 2026-12-12 PO(사용자): "디자이너 피드백 그대로 반영" → DR-04 전체 채택, DEC-197. §12 질문 1은 권장안 ①(문서 없는 원본 화면에서 필·`맞춤` 렌더링 안 함), 질문 2는 안 A(`4/11` 경량 칩). 구현은 새 작업(Planner 지시서), 완료 조건에 §10 디자인 검토 체크리스트 포함.

---

## 14. 인계 메모

- 본 라운드 `DR-04`는 `DR-03` §12 질문 6~10(`DESIGN.md` §0 질문 8)에 대한 공식 디자이너 해법 명세다.
- PO 채택 시 Orchestrator가 `DESIGN.md` §0에 반영할 줄:
  - `진행 중 라운드`: `[DR-04](rounds/DR-04-original-and-polish.md) 원본 보기 세로 정렬·빈 상태·상태 문구·미니 배지 경량화 — 초안 (DR-03 §12 질문 6~10 해소)`
  - `다음 라운드 번호`: `DR-05`
  - `열린 디자인 질문 #8`: `DR-04` 초안으로 해법 제출됨(PO 채택 및 구현 대기)
