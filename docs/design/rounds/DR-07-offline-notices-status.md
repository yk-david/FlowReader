# DR-07 · 오프라인 상태, 문서 열기 전송·보관 안내, 준비 상태와 범위

| 항목 | 내용 |
|---|---|
| 상태 | 승인 (DEC-409) |
| 작성자 | Antigravity (AI 디자이너, PO 방향 확정 반영) |
| 작성일 | 2026-12-24 |
| 기준 커밋 | `6bfc5ac` (`main`) · 요청서 `DR-07-request.md` (브랜치 `feat/t53-warmup` `eb9e60e`) |
| 관련 요구사항 | [PRD3](../../product/PRD3.md) R3-004·R3-007·R3-012·R3-013, K13·K14·K16·K18·K19·K29~K32·K43·K45 |
| 관련 DEC | DEC-110(포커스 잉크), DEC-137(DR-03), DEC-158(T26 목록·기기 저장 안내), DEC-199(상태 알림 시각 숨김), DEC-204~208(DR-05), DEC-212~217(DR-06), DEC-231(홈 화면 안내), DEC-276·279·384·387·389·390 |
| 관련 검증 ID | Q-R3-OFFLINE-1·2, Q-R3-NOTICE-1, Q-R3-RANGE-1, Q-UI-NOTICE-1, Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1 |
| 쓰는 작업 | [T42](../../tasks/T42.md) 오프라인 재실행, [T44](../../tasks/T44.md) 안내와 준비 범위 |

---

## 1. 목표

1. **문서 열기 첫 화면(K29·K30)**: 현재 상단 삽화(`ReflowArt`, 약 185px)와 카드 밖 `LibraryList` 때문에 `360×640`에서는 전송·보관 안내가 `~680px` 아래로, 저장된 PDF가 2~10개이면 `~870px~2000px+` 아래로 밀린다. 삽화를 제거하고 **서버 전송·보관**과 **기기 저장** 핵심 안내 2요소를 파일 선택 버튼 바로 아래(카드 내부)로 끌어올려, `360×640`·`390×844` × 한국어·영어 × 라이트·다크 × 저장 PDF `0·1·10개` 24조건 모두에서 스크롤 0 상태에 파일 선택과 핵심 안내가 함께 보이도록 한다.
2. **오프라인 상태 및 오프라인 읽기 준비(T42, K16·K18·K19)**: 모든 화면 공통 위치(상단 고정 머리글 바로 아래)에 오프라인 상태 배너를 두고, `오프라인 읽기 준비` 4상태(준비 중·준비됨·실패·업데이트 대기)와 `취소`·`다시 준비`·`지금 적용` 조작을 홈 화면 앱 설치와 명확히 분리한다. 오프라인에서 새 PDF·미준비 구간을 선택하면 변환 불가와 연결 회복 후 수동 재요청 안내를 표시한다.
3. **준비 상태와 불연속 준비 범위, 문제 안내(T44, K13·K14·K31·K43·K45)**: 서버 미리 깨우기(T53)는 문서 열기 카드 상단의 중립 상태 배지로만 표시하고(실패 시 비표시, 오류 요소 0), 다음 구간 미리 준비(T54)는 **표시 없음(DR-07)** 으로 단순화한다. 불연속 준비 범위(`1–5쪽, 11쪽`)를 구간 패널과 `role="status"` 알림에 1:1 일치시키고, K13(재변환 뒤 북마크 문단 미발견)과 K14(기기 저장 공간 부족) 안내를 정의한다.

---

## 2. 범위 / 범위 밖

- **범위**
  - **T42 (오프라인 재실행)**:
    - 전 화면 공통 오프라인 상태 배너(`offline-banner`)
    - 문서 열기 화면 내 `오프라인 읽기 준비` 상태 카드(준비 중+`취소` / 준비됨 / 실패+`다시 준비` / 업데이트 대기+`지금 적용`)
    - 오프라인 시 새 PDF 선택 및 미준비 구간(다음 구간 버튼, 구간 시트 칩, 빈칸 `이 구간 변환`, 검색 결과, 북마크 이동) 변환 불가 안내 + 연결 회복 시 자동 재전송 없음 문구
  - **T44 (안내와 준비 범위)**:
    - 문서 열기 카드 재구성: `ReflowArt` 삭제, `open.headline` + 서버 준비 상태 배지(T53) 1행 배치, `PDF 파일 선택`, 1줄 요약 메타(기존 칩 2개 대체), 카드 내부 핵심 안내 2요소(`서버` vs `기기` 분리) + 1탭 `<details>` 상세 펼침(보존 비보장·iPhone 홈 화면 앱 분리)
    - 불연속 준비 범위 4케이스(`1–5쪽`, `1–10쪽`, `1–5쪽, 11쪽`, `전체 N쪽`)의 `SegmentPanel` 및 `role="status"` 단일 알림 정합
    - T54 다음 구간 미리 준비: **표시 없음(DR-07)** 명문화
    - K13(재변환 뒤 북마크 문단 미발견 안내) 및 K14(기기 저장 공간 부족으로 저장 실패 안내)
- **범위 밖**
  - 처리 방식 선택, 전송 동의 화면, 기기 안 변환 상태, 모델 선택, 구간만 전송하는 안내, 미리 읽기 설정 등 보류 항목(DR-07 요청서 §5)
  - 백엔드(`backend/`) API·저장 로직 변경(T42의 `sw.js` 정적 헤더 1줄은 T42 기술 범위)
  - 개인 설정 항목 추가(미리 준비 켜기·끄기 포함)
  - 읽기 설정 CSS 변수(`--reader-font`, `--reader-size`, `--reader-lh`) 및 원본 보기 왕복 앵커 로직
  - 한 열 읽기 본문의 쪽 구분선(`원본 N쪽 보기 ↗`) 정리는 별도 라운드 [DR-08](DR-08-reader-page-divider.md)로 분리
- **새 기능 여부**: 없음(요청서 확정 범위인 PRD3 R3-004·R3-007·R3-012·R3-013의 UI·안내·상태 표현 명세).

---

## 3. 토큰 변경

포커스 잉크 기본 토큰은 모두 유지한다. 오프라인 배너·오프라인 준비 실패·저장 공간 부족(K14)을 파란 선택 강조(`--accent`)나 빨간 치명 오류와 구분해 차분하게 알리기 위해 **경고/주의 표면 3토큰**만 추가한다. 모든 조합은 WCAG 2.1 기준(글자 `>= 4.5:1`, 비글자 `>= 3.0:1`)을 통과한다.

| 토큰 | 라이트 현재 → 제안 | 다크 현재 → 제안 | 쓰는 곳 | 대비 (대상 배경, 비) |
|---|---|---|---|---|
| `--warn-bg` (신규) | 없음 → `#fef6e7` | 없음 → `#332614` | 오프라인 배너, 오프라인 준비 실패 카드, 오프라인 변환 불가 안내, K14 저장 공간 부족 카드 배경 | `--warn-fg` 대 `--warn-bg`: 라이트 **`8.00:1`**, 다크 **`9.58:1`** (`>= 4.5:1`) |
| `--warn-fg` (신규) | 없음 → `#6e4200` | 없음 → `#f7ca79` | 위 경고/오프라인 Surface의 제목·본문 글자 | 위 `--warn-bg` 행 참조 (`>= 4.5:1`) |
| `--warn-border` (신규) | 없음 → `#9c6309` | 없음 → `#d49a38` | 위 경고/오프라인 Surface 테두리(`1px~1.5px`) | 대 `--surface`: 라이트 **`5.00:1`** / 다크 **`6.74:1`** · 대 `--bg`: 라이트 **`4.66:1`** / 다크 **`7.51:1`** · 대 `--warn-bg`: 라이트 **`4.65:1`** / 다크 **`5.94:1`** (`>= 3.0:1`) |

기존 토큰 재사용 조합의 대비 확인:
- 서버 태그·준비됨 배지·K13 안내(`--accent-ink` on `--sel-bg`): 라이트 `7.97:1` / 다크 `8.15:1` (`>= 4.5:1`)
- 기기 태그·서버 준비 중 배지·상세 펼침 본문(`--muted` on `--tint`): 라이트 `5.92:1` / 다크 `5.96:1` (`>= 4.5:1`)
- 핵심 안내 본문·메타 줄(`--muted` on `--surface`): 라이트 `6.76:1` / 다크 `6.81:1` (`>= 4.5:1`)

---

## 4. 레이아웃

기준 폭 `390px` 세로 / `360px` 세로 공통 적용.

### 4.1 시안 그림

| 문서 열기 360×640 (0개, ko, 라이트) | 문서 열기 360×640 (10개, ko, 라이트) | 문서 열기 390×844 (0개·상세 펼침, ko, 라이트) |
|---|---|---|
| ![문서 열기 360 빈 목록](assets/DR-07-open-empty-360-ko-light.png) | ![문서 열기 360 목록 10개](assets/DR-07-open-list10-360-ko-light.png) | ![문서 열기 390 상세 펼침](assets/DR-07-open-empty-390-ko-light.png) |

| 문서 열기 390×844 (10개, English, 다크) | 오프라인 · 문서 열기 + 준비 4상태 (390, ko, 라이트) | 오프라인 · 한 열 읽기 (390, ko, 다크) | 불연속 준비 범위 & K13·K14 (390, ko, 라이트) |
|---|---|---|---|
| ![문서 열기 390 영어 다크](assets/DR-07-open-list10-390-en-dark.png) | ![오프라인 문서 열기](assets/DR-07-offline-open-390-ko-light.png) | ![오프라인 한 열 읽기 다크](assets/DR-07-offline-reader-390-ko-dark.png) | ![불연속 범위 및 오류 안내](assets/DR-07-range-gap-390-ko-light.png) |

### 4.2 기존 문서 열기 요소 처분표 (DR-07 요청서 §3-가)

| 기존 요소 (`OpenScreen.tsx`) | 처분 | 사유 및 대체 |
|---|---|---|
| `.open-art` (`<ReflowArt />`, `~185px`) | **삭제** | 첫 화면 높이를 과도하게 차지해 핵심 안내를 뷰포트 밖으로 밀어냄. 저장 PDF `0·1·10개` 모든 사용자에게 삭제(PO 확정). `styles.css`의 `--art-*` 토큰은 기존 호환성상 남겨도 무방하며 `.open-art` 마크업은 제거 |
| `.open-desc` (`PDF 파일을 선택해 엽니다.`) | **삭제(시각)** | 바로 아래 주 버튼 `PDF 파일 선택`과 중복. 헤드라인 + 주 버튼으로 충분 |
| `.open-chips` (칩 2개: `PDF 전용 · 최대 30MB`, `5쪽씩 빠른 변환`) | **축소(1줄 메타로 통합)** | 칩 2개 세로 줄바꿈 높이(`~40~76px`)를 `12px` 한 줄 메타 `.open-meta` (`PDF 전용 · 최대 30MB · 5쪽씩 변환`) `~18px`로 축소. `open-chips` / `open-chip-limit` / `open-chip-chunk` testid가 필요하면 `<p class="open-meta" data-testid="open-chips">` 내부 `<span>`으로 보존 가능 |
| `.open-notice-box` (`open-device-notice`, `open-retention-notice`) | **이동·분리(카드 내부로 승격)** | `LibraryList` **위**, `open-card` 내부 `choose-file` 바로 아래로 이동. `서버` 행(`open-retention-notice`)과 `기기` 행(`open-device-notice`)을 시각·DOM상 서로 다른 두 `<p>` 요소와 구분 배지(`서버` / `기기`)로 명확히 분리 |
| `open-homescreen-notice` (홈 화면 앱 안내) + 기기 저장 비보장 상세 | **이동(1탭 `<details>` 안으로)** | `open-card` 하단 `<details class="notice-details">` 안에 `보존 기간 비보장` + `iPhone 홈 화면 앱 저장소·로그인 분리` 두 항목을 묶어 1회 탭으로 즉시 확인 가능하게 배치 |

### 4.3 화면별 요소·치수 명세

| 화면 | 요소 | 현재 (`6bfc5ac`) | 제안 (`DR-07`) | 치수·위치 (390px / 360px) |
|---|---|---|---|---|
| 전 화면 공통 (T42) | 오프라인 상태 배너 (`data-testid="offline-banner"`) | 없음 | 온라인일 때는 DOM 미렌더. 오프라인일 때 `.app-top`(52px 고정 머리글) 바로 아래 흐름 최상단(문서 열기에서는 `.nav` 위, 읽기 화면에서는 본문 위)에 배치. `background: var(--warn-bg); border: 1px solid var(--warn-border); color: var(--warn-fg); border-radius: 10px; padding: 8px 12px; margin: 8px 0 0; font-size: 12.5px; line-height: 1.45;`. 첫 줄 굵은 상태 글자(`오프라인 상태`) + 둘째 줄 안내(`저장한 구간·그림·원본 보기는 계속 읽을 수 있습니다.`) | 390px·360px 모두 가로 넘침 `0px`, 높이 약 `52~64px`. 원본 보기 고정 모드에서도 상단 1줄(`52px`) 바로 아래 비겹침 표시(상단 숨김 시 함께 숨김) |
| 문서 열기 (T44) | 카드 컨테이너 (`.open-stage` / `.open-card`) | `.open-card { margin: auto 0; padding: 24px 18px 20px; }` — 빈 화면 중앙 정렬로 스크롤 0 아래 여백 낭비 | `.open-stage { gap: 10px; min-height: 0; padding-bottom: calc(16px + env(safe-area-inset-bottom)); }`, `.open-card { margin: 0; padding: 14px 14px 12px; border-radius: 16px; }` | 위에서 아래로 자연 배치. iOS Safari 하단 도구막대 비겹침 유지 |
| 문서 열기 (T44) | 제목 행 + 서버 준비 배지 (T53) | `open-headline` `22px` 단독 | `.open-head-row` (`display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-bottom: 10px;`). 좌: `.open-headline` `18px/700`, 우: `data-testid="warmup-status"` (`.warmup-badge`: `padding: 3px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 600;`). `warming`은 `--tint`/`--muted`, `ready`는 `--sel-bg`/`--accent-ink`. **`failed`·`disabled`·`idle`·`offline`에서는 렌더하지 않음(오류 요소 0)**. | 영어 360px에서는 `flex-wrap: wrap`으로 자연 줄바꿈(`0px` 넘침). 파일 선택 버튼을 막지 않음 |
| 문서 열기 (T44) | 파일 선택 버튼 + 1줄 메타 | `.open-cta` `52px` + `.open-chips` 2줄 | `.open-cta` `min-height: 48px; border-radius: 12px; font-size: 14.5px;`. 바로 아래 `.open-meta` (`margin: 8px 0 0; font-size: 12px; color: var(--muted);`) 1줄. 오프라인일 때는 클릭 시 서버 요청 없이 바로 아래 `data-testid="offline-convert-notice"` 표시(또는 비활성 스타일+클릭 안내) | 터치 높이 `>= 48px` (`>= 44px` 충족) |
| 문서 열기 (T44) | 핵심 안내 2행 (`서버` / `기기`) + `<details>` | 카드 밖 목록 아래 `~680~2000px` | `.notice-core` (`margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--border); display: flex; flex-direction: column; gap: 6px;`). 각 행 `.notice-row` (`display: flex; align-items: flex-start; gap: 7px; font-size: 12px; line-height: 1.45; color: var(--muted);`). ① `data-testid="open-retention-notice"`: 배지 `서버`(`--sel-bg`/`--accent-ink`) + PDF 전체 서버 전송·30분/절전 삭제 문구. ② `data-testid="open-device-notice"`: 배지 `기기`(`--tint`/`--fg`) + 브라우저 저장·정리/직접 삭제 문구. 바로 아래 `<details class="notice-details">`: `<summary data-testid="open-notice-details-toggle">` (`min-height: 44px; font-size: 12.5px; font-weight: 600; color: var(--accent-ink);`), 펼침 본문(`data-testid="open-homescreen-notice"`, `--tint` 상자): 보존 비보장 + iPhone 홈 화면 앱 분리 2항목 | Chromium 24조건 실측 기준 `open-device-notice` 하단: `360×640 ko` **`338px`**, `360×640 en` **`398px`**, `390×844 ko` **`338px`**, `390×844 en` **`380px`** — 저장 PDF `0·1·10개`와 무관하게 **모든 조건에서 첫 화면(640px/844px) 안에 여유롭게 수납** |
| 문서 열기 (T42) | 오프라인 읽기 준비 카드 (`data-testid="offline-readiness"`) | 없음 | `open-card` 바로 아래, `LibraryList` 위(`padding: 10px 12px; border-radius: 12px; border: 1px solid var(--border); background: var(--surface); display: flex; align-items: center; justify-content: space-between; gap: 10px;`). 4상태를 글자로 구분: ① `준비 중` + `취소` 버튼(44×44px) ② `준비됨` 배지(`--sel-bg`/`--accent-ink`) ③ `실패`(`--warn-bg`/`--warn-border`/`--warn-fg`) + `다시 준비` 버튼(44×44px, `--accent` 테두리) ④ `업데이트 대기` + `지금 적용` 버튼(44×44px, `.btn-primary`). 보조 문구에 홈 화면 추가와 별도임을 명시 | 모든 조작 버튼 `min-height: 44px; min-width: 44px;`. 서비스 워커 미지원·미인증 상태에서는 미렌더 |
| 문서 열기 (T44) | 저장된 PDF 목록 (`LibraryList`) | 카드와 안내 사이 | `offline-readiness` 바로 아래 배치. 목록이 10개여도 핵심 안내와 오프라인 준비 카드가 위에 고정되어 밀리지 않음 | `360×640`에서도 목록 상단 1~2행이 첫 화면에 노출 |
| 한 열 읽기 (T44) | 구간 패널 (`SegmentPanel`) 불연속 범위 | `readyRanges(segments).map(r => segment.done).join(", ")` — 문장이 장황하고 `role="status"`와 표현 불일치 가능 | `data-testid="segment-status"`와 `role="status"` 알림을 **동일한 단일 포맷 함수**로 생성: ① `1–5쪽` → `준비됨: 1–5쪽` ② `1–10쪽` → `준비됨: 1–10쪽` ③ `1–5쪽과 11쪽` → `준비됨: 1–5쪽, 11쪽` ④ `전체 N쪽` → `전체 N쪽 준비 완료`. T54 미리 준비 창은 포함 `0` | 40가지 읽기 설정 조합에서 `.segment-panel`은 고정 UI 크기(`14px`/`13px`) 유지로 잘림·겹침 0 |
| 한 열 읽기 (T42) | 오프라인 미준비 구간 변환 불가 안내 | 없음(네트워크 오류) | 오프라인에서 `다음 구간 읽기`, 구간 시트 칩, 빈칸 `이 구간 변환`, 검색 결과(미준비 쪽), 북마크 이동(미준비 쪽) 실행 시 서버 요청 `0`, 해당 영역(빈칸 박스·구간 패널·시트 내)에 `data-testid="offline-convert-notice"` (`--warn-bg`/`--warn-border`/`--warn-fg`) 인라인 표시 + `role="status"` 1회 알림 | 연결 회복 시 자동 재전송 없음, "연결이 돌아온 뒤 다시 눌러 주세요" 명시 |
| 한 열 읽기 (T44) | K13 북마크 문단 미발견 안내 · K14 저장 공간 부족 안내 | 없음 / 일반 저장 실패 문구 | **K13**: 북마크 이동 후 재변환으로 원래 문단을 찾지 못한 경우 해당 쪽 처음으로 이동하고, 상단 본문 카드 안(또는 토스트/배너)에 `--sel-bg`/`--accent`/`--accent-ink` 안내 카드(`data-testid="bookmark-unresolved-notice"`)로 이동한 쪽과 다시 저장하는 방법 안내 + `role="status"` 1회 알림. **K14**: 기기 저장 공간 부족으로 저장 실패 시 `--warn-bg`/`--warn-border`/`--warn-fg` 안내 카드(`data-testid="storage-quota-notice"`)로 읽기는 계속 가능하나 다시 열지 못할 수 있음을 안내(저장 완료 표시 0) | 두 카드 모두 `font-size: 13px; line-height: 1.5; padding: 10px 12px; border-radius: 10px;`, 읽기 설정 40조합에서 잘림·겹침 0 |

---

## 5. 인터랙션

| 요소 | 트리거 | 동작 | 임계값·시간 | reduced-motion |
|---|---|---|---|---|
| `<details class="notice-details">` | `<summary>` 탭 / Enter·Space | 보존 비보장·iPhone 홈 화면 앱 분리 상세 문구 펼침/접힘(브라우저 네이티브 동작) | 즉시 전환 | 즉시 전환 |
| 서버 준비 상태 배지 (T53) | `useWarmup` 상태 변화 (`warming` → `ready`) | 앱 시작 시 `warming`이면 즉시 `서버 준비 중` 표시, 완료 시 `서버 준비됨`으로 전환. `failed`·`disabled`·`idle`·`offline` 시 DOM에서 제거(오류 표시 0). 파일 선택은 항상 가능 | 지연 임계값 없음(항상 표시, 아래 §12 질문 1 답변 참조) | 점 표시 깜박임 없음(정적 점 + 글자) |
| 오프라인 읽기 준비 `취소` | 버튼 탭 (준비 중 상태) | 진행 중인 서비스 워커/자산 캐시 준비 중단 → 상태 `준비 안 됨/실패`로 전환(이전 호환 버전 유지, 완료 표시 0) | 즉시 반영 | 즉시 반영 |
| 오프라인 읽기 준비 `다시 준비` | 버튼 탭 (실패 상태, 온라인) | 자산 준비 재시도 → `준비 중` 전환 | 즉시 반영 | 즉시 반영 |
| 오프라인 읽기 `지금 적용` | 버튼 탭 (업데이트 대기 상태) | 대기 중인 새 서비스 워커 활성화 후 앱 새로고침. 사용자가 누르지 않으면 **다음 실행 시 자동 적용** | 즉시 전환 | 즉시 전환 |
| 오프라인에서 새 PDF·미준비 구간 선택 | 버튼/칩/검색/북마크 탭 (오프라인) | 서버 요청 0회. 해당 위치에 오프라인 변환 불가 안내 표시 + `role="status"` 1회 알림 | 즉시 표시 | 즉시 표시 |
| 온라인 연결 회복 | `online` 이벤트 | 오프라인 배너 제거. **이전에 막혔던 요청을 자동 재전송하지 않음**(대기열 0). 사용자가 버튼을 다시 누를 때만 1회 요청 | 즉시 배너 숨김 | 즉시 전환 |

---

## 6. 접근성

- **대비**: 3절 표 기준 라이트·다크 모든 신규/재사용 조합이 글자 `>= 4.5:1`(최저 `5.92:1`), 비글자 테두리 `>= 3.0:1`(최저 `4.65:1`)을 충족한다.
- **터치 영역**: `choose-file`(`48px`), `<summary>`(`44px`), `취소`·`다시 준비`·`지금 적용`(`44×44px`), 오프라인 미준비 안내 닫기/다시 시도 버튼(`44px`) 모두 `>= 44px`.
- **키보드 순서**: 문서 열기에서 `choose-file` → `<summary>`(상세 펼침) → `offline-readiness` 버튼(있을 때) → `LibraryList` 순으로 자연 DOM 순서와 일치.
- **색이 아닌 글자 + `role="status"` 단일 알림 원칙(DEC-199)**:
  - 모든 상태(`서버 준비 중/됨`, `오프라인 상태`, `오프라인 읽기 준비 중/준비됨/실패/업데이트 대기`, `변환 중`, `불연속 준비 범위`, `오프라인 변환 불가`, `K13`, `K14`)는 반드시 명시적 한국어·영어 글자로 표시한다.
  - 화면의 `role="status"` 영역은 기존 `AppShell`의 단일 `.live`(`.sr-only`) 한 곳만 사용한다. `offline-banner`, `warmup-status`, `offline-readiness`, `segment-status` 등에 중복 `role="status"`나 `aria-live`를 붙이지 않는다(중복 알림 0).
  - 문서 다시 열기 시 준비 범위 알림은 `AppShell` 단일 `.live`에서 **1회만** 송출하며, `SegmentPanel`의 `segment-status`와 1:1 동일한 포맷 함수를 쓴다.
- **읽기 설정 40조합 및 캐시 불변(Q-UI-CACHE-1, Q-UI005-2)**:
  - 오프라인 배너, 구간 패널, K13·K14 안내는 본문 `.reader`의 `--reader-size`/`--reader-lh`에 종속되지 않는 UI 고정 폰트(`12.5px~14px`)를 쓰므로 40조합 모두에서 가로 넘침 `0px`, 잘림·겹침 `0`.
  - 읽기 설정 변경·원본 왕복 시 추가 서버 요청 0회 유지.

---

## 7. 문구 (ko / en)

금지 표현(`"서버에 보관하지 않음"`, `"기기에서 변환"`, `"동의"`) 사용 **0건**. 영어 줄바꿈은 `360px` 기준 실측 검증 완료.

### 7.1 변경되는 기존 키 (전후 대응표)

| 키 | 변경 전 (ko) | 제안 (ko) | 제안 (en) | 비고 |
|---|---|---|---|---|
| `open.notice.retention` | 올린 PDF와 변환 결과는 읽는 동안에만 서버에 임시로 보관됩니다. 마지막으로 사용한 뒤 30분이 지나거나 서버가 쉬는 상태가 되면 삭제됩니다. | `PDF 전체가 서버로 전송되어 변환되며, 미사용 30분 또는 절전 시 삭제됩니다.` | `Your full PDF is sent to the server to convert, then deleted after 30 min idle or sleep.` | 핵심 안내 ① (`서버` 배지 옆). 사실 일치(PDF 전체 전송 + 30분/절전 삭제) |
| `open.notice.device` | 연 PDF와 변환 결과는 다시 열 수 있도록 이 기기의 브라우저에 저장됩니다. 오래 사용하지 않거나 기기 저장 공간이 부족하면 브라우저가 지울 수 있으며, 목록에서 직접 삭제할 수 있습니다. | `연 PDF와 변환 결과는 이 브라우저에 남으며, 브라우저가 지우거나 직접 삭제할 수 있습니다.` | `Opened PDFs and text stay in this browser; the browser may clear them, or you can delete them.` | 핵심 안내 ② (`기기` 배지 옆). 보존 비보장 상세는 `<details>`에 보강 |
| `open.notice.homeScreen` | iPhone에서 홈 화면에 추가한 앱은 Safari와 저장 공간·로그인이 따로라, 목록이 따로 쌓이고 비밀번호를 한 번 더 입력해야 합니다. | *(문구 유지, 위치만 `<details>` 내부로 이동)* | *(문구 유지, 위치만 `<details>` 내부로 이동)* | T32 계약 유지 |

### 7.2 신규 키

| 키 | ko | en | 비고 |
|---|---|---|---|
| `open.meta` | `PDF 전용 · 최대 30MB · 5쪽씩 변환` | `PDF only · up to 30 MB · 5-page chunks` | 기존 칩 2개 대체 1줄 메타 |
| `open.notice.tagServer` | `서버` | `Server` | 서버 보관 행 구분 배지 |
| `open.notice.tagDevice` | `기기` | `Device` | 기기 저장 행 구분 배지 |
| `open.notice.detailsToggle` | `보관·홈 화면 앱 안내 자세히` | `Storage & Home Screen app details` | `<details><summary>` 버튼 글자 |
| `open.notice.deviceNoGuarantee` | `기기 저장은 보존 기간을 약속하지 않습니다. 오래 쓰지 않거나 공간이 부족하면 브라우저가 지울 수 있습니다.` | `Device storage retention is not guaranteed. The browser may clear data when unused or low on space.` | `<details>` 상세 항목 1 (T42/T44 공통) |
| `warmup.warming` | `서버 준비 중` | `Warming server` | T53 배지 + `role="status"` |
| `warmup.ready` | `서버 준비됨` | `Server ready` | T53 배지 + `role="status"` (실패 키 없음 — 오류 표시 0) |
| `offline.banner.title` | `오프라인 상태` | `Offline` | 전 화면 공통 배너 제목 |
| `offline.banner.body` | `저장한 구간·그림·원본 보기는 계속 읽을 수 있습니다.` | `Saved ranges, figures, and original pages remain available.` | 전 화면 공통 배너 보조 문구 |
| `offline.ready.title` | `오프라인 읽기 준비` | `Offline reading` | 문서 열기 오프라인 준비 카드 제목 |
| `offline.ready.preparing` | `준비 중` | `Preparing` | T42 상태 1 |
| `offline.ready.preparingDesc` | `앱 화면과 원본 보기 파일을 내려받는 중입니다. (홈 화면 추가와는 별도)` | `Downloading app and original-view files. (Separate from Home Screen install.)` | T42 상태 1 설명 |
| `offline.ready.ready` | `준비됨` | `Ready` | T42 상태 2 |
| `offline.ready.readyDesc` | `저장한 구간·그림·원본 보기를 오프라인에서도 열 수 있습니다. (홈 화면 추가와는 별도)` | `Saved ranges, figures, and originals open offline. (Separate from Home Screen install.)` | T42 상태 2 설명 |
| `offline.ready.failed` | `실패` | `Failed` | T42 상태 3 |
| `offline.ready.failedDesc` | `일부 파일을 받지 못해 준비가 완료되지 않았습니다. 온라인에서 다시 준비해 주세요.` | `Some files could not be downloaded. Try again when online.` | T42 상태 3 설명 |
| `offline.ready.updateWaiting` | `업데이트 대기` | `Update ready` | T42 상태 4 |
| `offline.ready.updateDesc` | `새 버전이 준비되었습니다. 다음 실행 시 자동 적용되며, 지금 적용할 수도 있습니다.` | `A new version is ready. It applies on next launch, or you can apply it now.` | T42 상태 4 설명 |
| `offline.ready.cancel` | `취소` | `Cancel` | 준비 중 취소 버튼 |
| `offline.ready.retry` | `다시 준비` | `Retry setup` | 실패 시 재시도 버튼 |
| `offline.ready.applyNow` | `지금 적용` | `Apply now` | 업데이트 즉시 적용 버튼 |
| `offline.cannotConvertFile` | `오프라인에서는 새 PDF를 변환할 수 없습니다. 연결이 돌아온 뒤 파일을 다시 선택해 주세요.` | `New PDFs cannot be converted offline. Reconnect and choose the file again.` | 오프라인 새 PDF 선택 안내(자동 재전송 없음) |
| `offline.cannotConvertSegment` | `오프라인에서는 미준비 구간을 변환할 수 없습니다. 연결이 돌아온 뒤 다시 눌러 주세요.` | `Unready segments cannot be converted offline. Reconnect and try again.` | 오프라인 미준비 구간 5경로 공통 안내 |
| `segment.readySummary` | `준비됨: {ranges}` | `Ready: {ranges}` | `1–5쪽`, `1–10쪽`, `1–5쪽, 11쪽` 공통(패널 + `role="status"` 1:1) |
| `segment.readyAllSummary` | `전체 {total}쪽 준비 완료` | `All {total} pages ready` | 전체 준비 완료 시(패널 + `role="status"` 1:1) |
| `bookmark.unresolved` | `다시 변환되어 원래 문단을 찾지 못해 {page}쪽 처음으로 이동했습니다. 원하는 문단의 글자를 선택하면 북마크를 다시 저장할 수 있습니다.` | `After re-conversion, the original paragraph could not be matched, so moved to the start of page {page}. Select any paragraph text to save the bookmark again.` | K13 안내 |
| `library.saveFailedQuota` | `기기 저장 공간이 부족해 이 브라우저에 저장하지 못했습니다. 지금 읽기는 계속할 수 있지만, 앱을 닫으면 목록에서 다시 열지 못할 수 있습니다.` | `Not enough device storage to save in this browser. You can keep reading now, but you may not be able to reopen it after closing the app.` | K14 안내(완료 표시 0) |

*(참고: 영문 범위 조립 시 `rangeLabel`이 `Pages 1–5`, `Page 11`을 반환하므로, `segment.readySummary`의 `{ranges}`에 불연속 축약형 `pp. 1–5, 11` 또는 기존 `rangeLabel` 조합 `Pages 1–5, Page 11` 중 일관된 단일 함수를 `reader/labels.ts`에 두고 패널과 `role="status"`가 반드시 같은 문자열을 반환하도록 한다.)*

---

## 8. 파일별 변경 범위

| 파일 | 변경 | 담당(Generator 역할) |
|---|---|---|
| `frontend/src/styles.css` | `--warn-bg`·`--warn-fg`·`--warn-border` 3토큰 추가(라이트·다크), `.offline-banner`, `.open-head-row`, `.warmup-badge`, `.open-meta`, `.notice-core`, `.notice-row`, `.notice-tag`, `.notice-details`, `.offline-card`, `.inline-alert`, `.inline-info` 스타일 추가 및 `.open-stage`/`.open-card` 여백 축소 | generator-frontend |
| `frontend/src/app/OpenScreen.tsx` | `<ReflowArt />`·`.open-desc` 제거, 제목+`warmup-status` 배지, 1줄 메타, 카드 내 `서버`/`기기` 핵심 안내 2행 + `<details>` 상세 펼침, `offline-readiness` 카드 배치, 오프라인 새 PDF 변환 불가 안내 연결 | generator-frontend |
| `frontend/src/app/AppShell.tsx` | 전 화면 공통 `offline-banner` 배치, 단일 `.live`(`role="status"`)로 오프라인·워밍업·준비 범위(1회)·K13·K14 알림 연결(중복 알림 0) | generator-frontend |
| `frontend/src/reader/SegmentPanel.tsx`, `frontend/src/reader/labels.ts` | 4가지 준비 범위(연속·불연속·전체) 단일 포맷 함수 적용(T54 미리 준비 창 미포함), 오프라인 미준비 구간 변환 불가 안내 표시 | generator-frontend |
| `frontend/src/notice/` (신규, T44) | 온라인·오프라인·오프라인 준비 상태 기준 안내 선택 단일 함수 및 단위 테스트 | generator-frontend |
| `frontend/src/app/offline.ts` (신규, T42) | 오프라인 상태·준비 4상태·취소·다시 준비·지금 적용 상태 관리 | generator-frontend |
| `frontend/src/i18n/ko.ts`, `frontend/src/i18n/en.ts` | 7절 기존 2키 문구 갱신 + 신규 26키 쌍 추가 | generator-frontend |

바꾸지 않는 파일: `backend/`(T42의 `sw.js` `no-cache` 헤더 1줄 외 전부), `PRD.md`, `docs/design/DESIGN.md`, `docs/DECISION.md`, 보호 대상 파일.

---

## 9. 테스트 영향

| 구분 | 내용 |
|---|---|
| 기존 테스트 같은 의미 수정(DEC-095) | `OpenScreen`의 `.open-art`(`ReflowArt`) 삭제, `.open-chips` 1줄 메타화, `open-retention-notice`·`open-device-notice` 문구 단축 및 `open-homescreen-notice`의 `<details>` 이동을 반영하는 기존 테스트(`e2e/test_t14_design.py`, `OpenFlow.test.tsx`, `Library.test.tsx` 등)는 전후 대응표(7.1절)와 DEC를 근거로 갱신한다. `open-retention-notice`·`open-device-notice`·`open-homescreen-notice` `data-testid`는 유지한다. |
| 새 자동 검증 | **T42 (`e2e/test_t42_offline.py`)**: 오프라인 배너 노출, 준비 4상태 글자 구분 + `취소`/`다시 준비`/`지금 적용`, 오프라인 새 PDF·미준비 5경로 변환 불가 안내, 온라인 회복 시 자동 재전송 `0`, 360·390 × 라이트·다크 × ko·en 넘침 `0`·대비 통과.<br>**T44 (`e2e/test_t44_notice_ranges.py`)**: 24조건(`360×640`·`390×844` × `ko`·`en` × `light`·`dark` × 저장 PDF `0·1·10개`) 스크롤 0에서 `choose-file`·`open-retention-notice`·`open-device-notice` 뷰포트 내 rect 판정 + 서로 다른 요소 + 넘침 `0`; 네 준비 범위(`1–5`, `1–10`, `1–5+11`, `전체`)에서 `segment-status`와 `role="status"` 일치·중복 `0`; T53 워밍업 `warming`→`ready` 알림 및 실패 시 오류 요소 `0`; T54 미리 준비 표시 `0`(표시 없음 기록); K13·K14 ko/en 확인; 읽기 설정 40조합. |
| 관련 QUALITY ID | Q-R3-OFFLINE-1·2, Q-R3-NOTICE-1, Q-R3-RANGE-1, Q-UI-NOTICE-1, Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1 |
| 실제 파서·실기기가 필요한 확인 | iPhone Safari와 홈 화면 웹앱 각각에서 안전 영역·도구막대 비겹침, 비행기 모드 3회 재실행(T42 C3), `<details>` 펼침/접힘 터치 감각 |

---

## 10. 디자인 검토 체크리스트

T42와 T44가 별도 작업으로 구현되므로 체크리스트를 분리한다.

### 10.1 T42용 디자인 검토 체크리스트 (오프라인 상태 · 준비 4종 · 변환 불가 안내)

- [ ] 오프라인일 때 문서 열기·한 열 읽기·원본 보기 모든 화면의 공통 상단 위치(52px 머리글 바로 아래)에 오프라인 배너가 나타나며, 저장한 구간은 계속 읽을 수 있음을 글자로 알린다.
- [ ] 오프라인 읽기 준비 상태 4종(`준비 중`+`취소`, `준비됨`, `실패`+`다시 준비`, `업데이트 대기`+`지금 적용`)이 색이 아닌 글자로 명확히 구분되고, 모든 버튼이 `44×44px` 이상이다.
- [ ] 오프라인 읽기 준비 설명에 "홈 화면 추가와는 별도"임이 드러나며, 홈 화면 설치만으로 준비됨으로 보이지 않는다.
- [ ] 오프라인에서 새 PDF를 고르거나 미준비 구간(다음 구간 버튼·구간 칩·빈칸 `이 구간 변환`·검색 결과·북마크 이동)을 누르면 서버 요청 없이 변환 불가 안내와 "연결이 돌아온 뒤 다시 눌러 주세요"가 보인다.
- [ ] 온라인으로 복귀하면 오프라인 배너가 사라지고, 막혔던 요청이 자동으로 다시 나가지 않는다.
- [ ] 360px·390px × 라이트·다크 × 한국어·영어에서 오프라인 배너·준비 카드·변환 불가 안내의 가로 넘침이 `0px`이고, 대비 기준(글자 `4.5:1`, 테두리 `3:1`)을 충족한다.
- 검토 환경: 360px·390px 브라우저(라이트·다크, ko·en) + iPhone Safari 및 홈 화면 웹앱(PR 미리보기 HTTPS)

### 10.2 T44용 디자인 검토 체크리스트 (문서 열기 첫 화면 24조건 · 준비 범위 · T53/T54 · K13/K14)

- [ ] 문서 열기 상단 삽화(`ReflowArt`)가 제거되어 `360×640`과 `390×844` × 한국어·영어 × 라이트·다크 × 저장된 PDF `0·1·10개` 모든 조합(24조건)에서 스크롤 0 상태에 `PDF 파일 선택` 버튼과 `서버`/`기기` 핵심 안내 2행이 한 화면에 함께 보인다.
- [ ] `서버` 보관(PDF 전체 서버 전송·30분/절전 삭제)과 `기기` 저장(브라우저 저장·정리/직접 삭제)이 서로 다른 요소와 구분 배지로 한눈에 구별되며, 금지 표현(`서버에 보관하지 않음`, `기기에서 변환`, `동의`)이 0건이다.
- [ ] `보관·홈 화면 앱 안내 자세히`를 1회 탭하면 보존 기간 비보장과 iPhone 홈 화면 앱 저장소·로그인 분리 안내가 펼쳐지고, iOS Safari 하단 도구막대와 겹치지 않는다.
- [ ] 서버 준비 상태(T53)는 `서버 준비 중` → `서버 준비됨`으로 중립 표시되며, 준비 중에도 파일 선택을 막지 않고, 준비 실패 시 오류 요소·오류 문구가 0건이다.
- [ ] 다음 구간 미리 준비(T54)는 화면에 별도 표시하지 않으며(`표시 없음(DR-07)`), 미리 준비된 창이 `준비됨` 범위 문구나 보조기기 알림에 섞이지 않는다.
- [ ] 다시 연 문서의 네 상태(`1–5쪽`, `1–10쪽`, `1–5쪽과 11쪽`, `전체 N쪽`)에서 구간 패널 문구와 `role="status"` 알림(한국어·영어)이 정확히 같은 범위를 말하고(셋째 경우 `6–10쪽` 포함 0), 알림이 1회만 울린다.
- [ ] 재변환 뒤 북마크 문단을 못 찾은 경우(K13) 해당 쪽과 다시 저장 방법이 안내되고, 기기 저장 공간 부족 시(K14) 저장 실패 안내가 보이며 완료 표시가 0건이다.
- [ ] 읽기 설정 40조합(글꼴 2 × 크기 5 × 줄 간격 4)에서 구간 패널·K13·K14 안내의 잘림·겹침·가로 넘침이 0px이다.
- 검토 환경: 360×640·390×844 브라우저(라이트·다크, ko·en) + iPhone Safari 및 홈 화면 웹앱(PR 미리보기)

---

## 11. DEC 초안

- **Related Requirement**: PRD3 R3-004, R3-007, R3-012, R3-013, K13·K14·K16·K18·K19·K29~K32·K43·K45
- **Issue**: 문서 열기 상단 삽화(`ReflowArt`)와 카드 밖 목록 배치로 360×640·390×844 첫 화면에 핵심 전송·보관 안내가 보이지 않고, 서버 보관과 기기 저장이 한 상자에 섞여 있으며, 오프라인 상태·준비 4종·서버 준비(T53)·미리 준비(T54)·불연속 범위·K13/K14 안내 표현이 미정이다.
- **Options**:
  1. **안 A (채택 제안)**: 문서 열기 삽화 전면 제거 + 제목 행 중립 서버 준비 배지(실패 시 비표시) + 카드 내 `서버`/`기기` 2행 핵심 안내 + 1탭 `<details>` 상세 + 전 화면 공통 상단 오프라인 배너 + T54 `표시 없음(DR-07)` + `--warn-*` 3토큰 추가.
  2. **안 B**: 저장 PDF가 1개 이상일 때 카드 위 1줄 `이어 읽기` 퀵 바 추가(영어 360px 세로 여유 축소, 새 목록 정렬 규칙 필요).
- **Decision**: 안 A를 DR-07 명세로 채택한다. 업데이트 대기 전환은 "다음 실행 시 자동 적용 + `지금 적용` 버튼 병행"으로 정한다.
- **Reason**: 360×640·390×844 × ko·en × 0·1·10개 PDF 24조건 모두에서 첫 화면 수납과 0px 넘침을 가장 안정적으로 보장하며, 정보 밀도와 인지 부하를 최소화한다.
- **Impact**: `OpenScreen.tsx`, `AppShell.tsx`, `SegmentPanel.tsx`, `labels.ts`, `styles.css`, `i18n/ko.ts`·`en.ts`, 신규 `offline.ts`·`notice/`, e2e(`test_t42_offline.py`, `test_t44_notice_ranges.py`) 및 기존 `OpenScreen` 안내 단언 일부 갱신.
- **Status**: 확인 대기 (사용자)

---

## 12. 열린 질문 (DR-07 요청서 §7 답변 포함)

요청서 §7의 4가지 질문에 대한 디자이너 확정 답변:

| # | 질문 (DR-07 요청서 §7) | 확정 답변 |
|---|---|---|
| 1 | 서버 준비 상태를 항상 보일지, 준비가 길어질 때만 보일지? | **항상 표시(중립 배지)**. `warming` → `서버 준비 중`, `ready` → `서버 준비됨`을 제목 행 우측에 은은하게 표시한다. `failed`·`disabled`·`idle`·`offline` 시에는 숨겨 오류처럼 보이지 않게 한다. |
| 2 | 다음 구간 미리 준비(T54)를 보일지, 보이지 않을지? | **보이지 않음(`표시 없음(DR-07)`)**. 백그라운드 최적화가 화면 소음을 늘리지 않도록 숨기고, "준비됨" 범위 문구·알림에도 절대 포함하지 않는다(T44 C10 허용 범위). |
| 3 | 오프라인 표시는 모든 화면 공통 위치에 둘지, 화면마다 둘지? | **모든 화면 공통 위치(상단 52px 고정 머리글 바로 아래)** 에 `offline-banner` 1종을 배치한다. 오프라인 변환 불가 안내는 조작이 일어난 해당 화면(문서 열기 카드 / 읽기 빈칸·구간 패널)에 인라인 표시한다. |
| 4 | 저장된 PDF가 있는 사용자에게도 삽화를 계속 보일지? | **전면 제거(0개·1개·10개 모두 미표시)**. PO와 합의하여 삽화를 없애고 확보한 `~185px`를 핵심 전송·보관 안내와 저장된 PDF 목록 가시성에 재배분한다. |

추가 열린 질문: 없음.

---

## 13. 결정 기록

- 2026-12-24 · PO 채택(안 A), DEC-409. **아래 보완이 본문보다 우선한다.**
  - `open.notice.retention`: ko `PDF 전체가 서버로 전송되어 변환되며, 30분 동안 쓰지 않거나 서버가 쉬면 삭제됩니다.` / en `Your full PDF is sent to the server to convert, then deleted after 30 min unused or when the server sleeps.` ("절전"이 폰의 절전 모드로 읽힐 수 있음)
  - 그림과 표가 다르면 표를 따른다. 저장 목록의 내용·삭제 버튼과 기존 아이콘은 그대로 둔다.
  - 한 가지로 정해지지 않은 곳(준비 취소 뒤 표시, 북마크 문단 미발견 안내의 위치, 영어 쪽 범위 표기, 오프라인 때 파일 선택 버튼의 상태)은 T42·T44 지시서에서 정한다.

---

## 14. 인계 메모

- 본 라운드는 T42와 T44 두 작업의 공통 디자인 명세다. 구현 시 10.1절(T42)과 10.2절(T44) 체크리스트를 각 작업 지시서에 옮겨 사용한다.
- `DESIGN.md` §0 갱신 초안(적용 완료 시 반영용):
  - 진행 중 라운드: `DR-07` (초안 — 오프라인 상태, 문서 열기 전송·보관 안내, 준비 상태와 범위; T42·T44 대상)
  - 후속 제안 라운드: `DR-08` (초안 — 한 열 읽기 쪽 구분선 정리, 별도 작업)
  - 다음 라운드 번호: `DR-09`
