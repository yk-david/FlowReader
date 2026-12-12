# DR-03 · 포커스 잉크 2단계 확장: 52px 슬림 머리글·하이브리드 몰입형 읽기(안 C)·하단 통합 독·바텀시트

| 항목 | 내용 |
|---|---|
| 상태 | 승인 (DEC-137, 2026-12-11) · 1단계 적용됨 (T22, 2026-12-11; 탭 라벨 `nav.label.*` 3개 추가는 DEC-185) · 2단계 적용됨 (T23, 2026-12-12; 독 숨김 이동은 §4 값 + 12px, DEC-189) · 3단계 적용됨 (T24, 2026-12-12; §12 질문 6~10은 DR-04로 해소, DEC-197) |
| 작성자 | Antigravity (AI 디자이너, PO 검토 및 안 C 채택 반영) |
| 작성일 | 2026-12-11 |
| 기준 커밋 | `ff4baf2` (`main`) |
| 관련 요구사항 | UI-001, UI-002, UI-003~005, FR-001, FR-002, FR-004, [PRD-R2 모바일 화면 정리 제안](../../PRD-R2.md#모바일-화면-정리-제안) |
| 관련 DEC | DEC-110(포커스 잉크 1단계), DEC-087·DEC-113·DEC-114(DR-02/PR #5 대체·확장), DEC-095, DEC-097~099, DEC-104~105 |
| 관련 검증 ID | Q-UI-DESIGN-1, Q-UI-CONTRAST-1, Q-UI-STICKY-1, Q-UI-CACHE-1, Q-UI005-2, Q-NF-A11Y-1, Q-NF-COMPAT-1 |

> **DR-02(PR #5)와의 관계 (`DESIGN.md` §0 열린 질문 #1 정리)**  
> - `DR-02`(PR #5)는 하단 고정 도구막대(화면 이동 3개 + 읽기 설정, DEC-113)와 스크롤 방향 자동 숨김(DEC-114)을 제안했다.  
> - 본 라운드 `DR-03`은 `DR-02`의 문제의식(한 손 조작·가용 읽기 공간 확보)을 계승·확장하며, PO와의 시안 비교에서 채택된 **안 C(하이브리드 몰입형 읽기)**, **52px 1행 슬림 머리글(테마·언어 팝오버 2개)**, **구간·북마크·읽기 설정 바텀시트 통합**, **문서 열기 수직 균형**, **원본 보기 몰입화**를 하나의 일관된 명세로 정리한다.  
> - PO는 항목별(1단계 헤더/열기 · 2단계 몰입형 읽기/독/시트 · 3단계 원본 보기)로 채택·보류·미채택을 선택할 수 있다. PR #5를 먼저 병합하지 않고 본 라운드로 대체하거나, PR #5 병합 후 후속 개정으로 적용할 수 있다.

---

## 1. 목표

390px/360px 모바일 세로 화면에서 현재 상단 고정 머리글(92px, 설정 버튼 5개 상시 노출)과 중복 제목·원본 보기 5층 크롬(~285px)이 본문과 PDF 지면의 가용 면적을 크게 잠식하며, 구간 이동과 북마크 목록이 본문 맨 아래에 묻혀 접근성이 떨어진다.  
이 라운드가 적용되면 ① 상단 머리글을 **52px 1행 팝오버 구조**로 축소하고, ② 읽기·원본 보기 화면에서 **안 C(하이브리드 자동 숨김)**로 읽는 동안 가용 면적을 **99% 이상**으로 확보하며, ③ 구간·북마크·원본·읽기 설정을 **하단 통합 독 + 바텀시트**로 어디서나 1탭 접근할 수 있게 만든다.

---

## 2. 범위 / 범위 밖

- **범위**
  1. **공통 슬림 머리글 (52px)**: 브랜드(좌) + `화면 모드` / `언어` 팝오버 메뉴 2개(우).
  2. **문서 열기 화면 (`OpenScreen`)**: 3등분 세그먼트 내비게이션, 엄지 영역(Thumb Zone) 중심 수직 균형 카드, 2단→1단 리플로우 SVG 삽화, 52px 주 CTA + 데스크톱 드래그&드롭, 사전 조건 안내 칩(30MB · 5쪽 변환), 보관 안내 박스.
  3. **한 열 읽기 화면 (`ReaderView` + 하단 통합 독 + 바텀시트 3종)**:
     - **안 C 하이브리드 몰입형 크롬**(`useImmersiveChrome`): 아래 스크롤 숨김 + 본문 1회 탭 또는 위로 큰 스크롤(75px↑) 복귀 + 상단 2.5px 진행선 + 우하단 미니 배지.
     - 본문 리듬 정리: 쪽 구분선 헤더(`3쪽 ─── 원본 3쪽 ↗`), 북마크 문단 좌측 강조선(3px) + 배지(`float: right` 제거), 그림 카드 + 틴트/테두리 출처 칩.
     - 하단 통합 독(54px, 4슬롯)과 `SelectionBar` 1:1 자리 교체(겹침 0).
     - 공용 `BottomSheet` 기반 구간 칩 그리드·북마크 목록(텍스트 선택 가이드 포함)·읽기 설정(가시 라벨 + 통합 초기화).
     - `role="status"` 알림의 비차단 시각 토스트화(2.4초).
  4. **원본 보기 화면 (`OriginalView`)**: 상단 1줄(52px) + 최대화 PDF 캔버스 스테이지 + 하단 플로팅 필(쪽 이동·확대/축소) + 캔버스 1회 탭 몰입 토글.
- **범위 밖**
  - 백엔드(`backend/`), API 스펙, Docling 파서 옵션, 업로드 30MB 정책·삭제 정책 자체.
  - `.reader`의 읽기 설정 CSS 변수(`--reader-font`, `--reader-size`, `--reader-lh`)와 앵커 복원 로직(`captureAnchor`/`restoreAnchor`).
  - `PreparingIndicator`의 접근성 규칙(퍼센트·`progressbar`·`aria-live` 금지, 막대 `aria-hidden`).
  - 외부 CDN 폰트·외부 이미지·외부 UI 라이브러리 추가.
  - 선택 없는 북마크 추가 경로 신설(DEC-097 유지; 본 라운드에서는 발견성 안내 문구만 보강).
- **새 기능 여부**: 있음 — ① 문서 열기 데스크톱 드래그&드롭(선택 적용 가능), ② 안 C 하이브리드 탭 토글·우하단 미니 배지·상단 2.5px 진행선, ③ 구간/북마크 바텀시트 및 3열 구간 칩 선택. 모두 11절 DEC 초안에 포함한다.

---

## 3. 토큰 변경

기존 `styles.css`의 포커스 잉크 토큰(`--bg`, `--surface`, `--fg`, `--border`, `--accent`, `--primary-bg`, `--primary-fg`, `--focus`, `--shadow`)은 유지한다. 아래 표의 수정·추가 토큰만 반영한다. (모든 대비는 WCAG 2.1 상대 휘도 공식으로 검증 완료; 글자 `>= 4.5:1`, 비글자 `>= 3.0:1`.)

| 토큰 | 라이트 현재 → 제안 | 다크 현재 → 제안 | 쓰는 곳 | 대비 (대상 배경, 비) |
|---|---|---|---|---|
| `--muted` | `#596069` → `#555c65` | `#a0a6ae` (유지) | 캡션, 쪽 표시, 사전 안내 칩, 보관 안내 | 라이트: `--surface` `6.76:1`, `--bg` `6.31:1`, `--tint` `5.92:1` / 다크: `--surface` `6.81:1`, `--bg` `7.58:1`, `--tint` `5.96:1` |
| `--border-strong` | `#868c95` → `#767d87` | `#6e747d` (유지) | 버튼·독·팝오버·입력 테두리 | 라이트: `--surface` `4.16:1`, `--bg` `3.87:1` / 다크: `--surface` `3.55:1`, `--bg` `3.95:1` |
| `--sel-bg` | `#e5edf8` → `#eaf1fb` | `#1d2a3d` → `#1d2c42` | 선택됨 배경, 그림 출처 칩, 안내 박스 | `--accent-ink` 배경 용도 (아래 행 참조) |
| `--accent-ink` (신규) | 없음 → `#1d4885` | 없음 → `#a8c7f5` | `--sel-bg`·`--surface` 위 강조 텍스트(그림 출처 칩, 북마크 배지, 팝오버 선택 항목) | 라이트: `--sel-bg` `7.97:1`, `--surface` `9.06:1` / 다크: `--sel-bg` `8.15:1`, `--surface` `9.67:1` |
| `--panel` | `#eef0f3` → `#eceef2` | `#26292d` → `#23262b` | 원본 보기 PDF 캔버스 스테이지 배경 | 장식 면(원본 캔버스는 테마 무관 `#ffffff` 유지) |
| `--glass` (신규) | 없음 → `rgba(255, 255, 255, 0.94)` | 없음 → `rgba(28, 30, 33, 0.94)` | 상단바·하단 독·원본 플로팅 필 배경(`backdrop-filter: blur(10px)` 병행, 미지원 시 불투명 `--surface`) | `--fg` 대 합성 배경: 라이트 `16.87:1` / 다크 `13.65:1` |
| `--pill-glass` (신규) | 없음 → `rgba(27, 29, 33, 0.82)` | 없음 → `rgba(38, 41, 45, 0.92)` | 몰입 모드 우하단 미니 배지 배경 | `--pill-fg` 대 합성 배경: 라이트 `9.47:1` / 다크 `11.96:1` |
| `--pill-fg` (신규) | 없음 → `#ffffff` | 없음 → `#e6e7e9` | 몰입 모드 우하단 미니 배지 글자 | 위 `--pill-glass` 행 참조 |
| `--shadow-sm` (신규) | 없음 → `0 2px 8px rgba(20, 22, 26, 0.08)` | 없음 → `0 2px 10px rgba(0, 0, 0, 0.4)` | 열기 카드, 세그먼트 활성 탭 | 그림자(비글자) |
| `--shadow-lg` (신규) | 없음 → `0 8px 24px rgba(20, 22, 26, 0.14)` | 없음 → `0 8px 28px rgba(0, 0, 0, 0.55)` | 하단 독, 팝오버, 바텀시트, 토스트 | 그림자(비글자) |
| `--top-h` | `92px` → `52px` | `92px` → `52px` | 상단 슬림 머리글 높이, `html { scroll-padding-top: 60px }` | 치수 토큰 |
| `--dock-h` (신규) | 없음 → `54px` | 없음 → `54px` | 하단 통합 독 및 원본 플로팅 필 높이 | 치수 토큰 |

> **미사용 토큰 정리(`DESIGN.md` §0 질문 5)**: `--tint`(`#eef0f3` / `#26292d`)는 본 라운드에서 세그먼트 탭 트랙·사전 안내 칩·쪽 배지·보관 안내 카드에 실사용한다. `--brand`와 `--serif`는 본 라운드에서도 사용하지 않으므로 유지하거나 PO 승인 후 제거할 수 있다(12절 열린 질문 참조).

---

## 4. 레이아웃

기준 폭은 **390px 세로**이며, **360px 세로**에서도 가로 넘침 0px·버튼 높이 44px 이상·본문 `clientWidth >= 310px`(390px에서는 `>= 340px`)을 유지한다. 데스크톱은 기존대로 `max-width: 640px; margin: 0 auto;` 가운데 정렬을 유지한다.

| 화면 | 요소 | 현재 (`main`) | 제안 (`DR-03`) | 치수·위치 (390px 기준 / 360px 보정) |
|---|---|---|---|---|
| 공통 | 상단 고정 머리글 (`.app-top`) | 2줄 92px (브랜드 + 테마3/언어2 버튼) | **1줄 52px** (좌 브랜드 · 우 `화면 모드 ▾`, `언어 ▾` 팝오버 2개) | `height: 52px; padding: 0 12px; z-index: 25;`. 360px에서도 버튼 2개라 줄바꿈 없음(`min-height: 44px`). |
| 공통 | 화면 이동 내비게이션 (`.nav`) | 알약 버튼 3개 좌측 정렬 | 문서 열기 상단에 **3등분 세그먼트 트랙**(`--tint` 배경, 활성 탭 `--surface`+`--shadow-sm`). 읽기·원본에서는 하단 독/상단 복귀 버튼으로 이동. | `display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; padding: 4px; border-radius: 12px;`. |
| 공통 | 상태 알림 (`.live`) | 페이지 맨 아래 정적 텍스트 | `role="status"` DOM 유지 + 하단 독 위 **비차단 시각 토스트** 병행 | `position: fixed; left: 14px; right: 14px; bottom: calc(74px + env(safe-area-inset-bottom)); z-index: 45; max-width: 612px; margin: 0 auto;`. |
| 문서 열기 | 히어로 카드 & CTA | 상단 치우침, 카드 아래 큰 빈 여백 | 수직 균형 컨테이너(`min-height: calc(100dvh - 140px)`) 안 `margin: auto 0` 히어로 카드 + 2단→1단 리플로우 SVG + 52px 주 CTA + 사전 안내 칩 2개 + 하단 보관 안내 박스 | 카드 `padding: 24px 18px 20px; border-radius: 18px; border: 1px solid var(--border);`. CTA `min-height: 52px; border-radius: 12px;`. 짧은 화면(640px 이하)에서는 자연 스크롤. |
| 한 열 읽기 | 상단 읽기 바 + 진행선 | 92px 머리글 + `h2` + `doc-head` 3겹 | **52px 1줄 바**(좌 `← {fileName}` · 우 테마/언어 메뉴, 안 C 자동 숨김) + **최상단 2.5px 진행선**(상시 유지). 중복 `h2`는 `.sr-only`. | 진행선 `position: fixed; top: 0; height: 2.5px; z-index: 30;`. 본문 상단 패딩 `66px`, 좌우 `18px`(360px에서 `14px` → `clientWidth >= 332px`). |
| 한 열 읽기 | 쪽 구분 · 북마크 · 그림 | 쪽 머리 박스 버튼, `float: right` 리본, 진한 파란 채움 그림 출처 버튼 | `[3쪽]` 배지 + 1px 가로선 + `원본 3쪽 ↗` 텍스트 버튼 / 북마크 문단 `border-left: 3px solid var(--accent); padding-left: 12px;` + 상단 1줄 배지·해제 / 그림 `<figure>` 카드(`--bg`, 14px) + **틴트/테두리 출처 칩**(`--sel-bg`, `1.5px solid var(--accent)`, `--accent-ink`) | 쪽 원본 버튼 `min-height: 44px; padding: 0 8px;`. 그림 출처 칩 `min-height: 44px; padding: 0 14px; border-radius: 999px;`. |
| 한 열 읽기 | 하단 통합 독 (`ReaderDock`) | 우하단 `읽기 설정` 버튼 단독, 구간·북마크는 본문 맨 아래 | **하단 통합 4슬롯 독**(`{page}/{total}쪽 구간·이동` · `북마크 {n}` · `원본` · `가 설정`, 안 C 자동 숨김). 숨김 시 우하단 **미니 배지**(`{page}/{total}쪽 · 메뉴`) 표시. | `position: fixed; left: 10px; right: 10px; bottom: calc(12px + env(safe-area-inset-bottom)); max-width: 620px; height: 54px; border-radius: 16px; z-index: 25;`. 본문 하단 패딩 `calc(96px + env(safe-area-inset-bottom))`. |
| 한 열 읽기 | 선택 북마크 막대 (`SelectionBar`) | `bottom: 64px` (설정 버튼 위) | `selTarget !== null`일 때 `ReaderDock`을 숨기고 **같은 자리(`bottom: calc(12px + env(safe-area-inset-bottom))`)**에 1:1 교체 표시(겹침 0). 선택 영역과 겹치면 기존대로 상단 플립. | `min-height: 54px; border-radius: 16px; border: 2px solid var(--accent); z-index: 26;`. |
| 한 열 읽기 | 바텀시트 3종 (`BottomSheet`) | 하단 인라인 패널 / 고정 상자 | 반투명 백드롭(`z-index: 35`) + 하단 시트(`z-index: 40`, `max-height: 70dvh`, 상단 36×4px 핸들). ① 구간: 3열 칩 그리드 + 다음 구간 버튼 ② 북마크: 선택 안내 배너 + 목록 ③ 읽기 설정: **가시 라벨**(`글꼴`/`글자 크기`/`줄 간격`) + `가− / {n}px / 가+` + 통합 `초기화`/`완료`. | `border-radius: 20px 20px 0 0; padding: 12px 16px calc(18px + env(safe-area-inset-bottom)); max-width: 640px; margin: 0 auto;`. |
| 원본 보기 | 상단 1줄 + 하단 플로팅 필 | 캔버스 위 5층 크롬 (~285px) | **상단 1줄(52px)**: `← 읽기로 돌아가기` · `원본 {p}/{total}쪽` · `맞춤`. **하단 플로팅 필(52px, `999px`)**: `‹ {p}/{total} ›` \| `− {zoom}% +`. 캔버스 스테이지 최대화(`min-height: calc(100dvh - 52px)`). | PDF 가시 높이 약 `+120px`(+38%) 확대. 캔버스 배경 `#ffffff` 유지. |

---

## 5. 인터랙션

| 요소 | 트리거 | 동작 | 임계값·시간 | reduced-motion |
|---|---|---|---|---|
| 안 C 몰입형 크롬 (상단바 + 하단 독) | 아래로 사용자 스크롤 (읽기 화면) | 상단바 `translateY(-105%)`, 하단 독 `translateY(calc(120% + safe-area))`로 숨김, 우하단 미니 배지 표시 | 연속 아래 스크롤 `>= 24px` (방향 전환 시 반대 누적치 `0` 리셋, 오버스크롤 clamp 적용) | `transition: none` (즉시 전환) |
| 안 C 몰입형 크롬 | 위로 사용자 스크롤 (읽기 화면) | 상단바·하단 독 복귀, 미니 배지 숨김 | 연속 위 스크롤 `>= 75px` (앞 줄 재독 시 오작동 방지) | 즉시 전환 |
| 안 C 몰입형 크롬 | 최상단 / 최하단 도달 | 상단바·하단 독 자동 복귀 | `y <= 12px` 또는 `maxScroll - y <= 24px` | 즉시 전환 |
| 안 C 몰입형 크롬 | 본문(또는 원본 캔버스) 빈 영역 1회 탭 | 표시/숨김 즉시 토글 | `button, a, input, select, label, [role="dialog"]` 클릭 제외, `!selection.isCollapsed` 또는 선택 해제 후 `180ms` 이내 클릭 무시 | 즉시 전환 |
| 안 C 몰입형 크롬 | 우하단 미니 배지 탭 | 상단바·하단 독 즉시 복귀 | 1탭 | 즉시 전환 |
| 안 C 몰입형 크롬 (숨김 잠금) | 바텀시트 열림 · `SelectionBar` 활성 · 바 내부 `:focus-within` · 프로그램 스크롤(원본 복귀·북마크·구간 이동) | 항상 표시 유지(숨기지 않음) | 프로그램 스크롤 후 `300ms` 동안 자동 숨김 잠금 | — |
| 헤더 팝오버 (`화면 모드` / `언어`) | 트리거 클릭 / ESC / 외부 클릭 | 네이티브 `popover="auto"` 열기·닫기 (`@supports (position-area: block-end)` 앵커 배치 + `@supports not` 우상단 고정 폴백) | `180ms` 이내 | 애니메이션 없음 |
| 바텀시트 3종 | 독 슬롯 탭 / 백드롭 클릭 / ESC / 닫기 버튼 | 시트 열기·닫기 (닫힐 때 호출한 독 버튼으로 포커스 복귀) | `180ms ease-out` 슬라이드 업 | `animation: none` |
| 시각 토스트 | 북마크 추가·해제·이동, 구간 완료·실패 등 `announce` 갱신 | 하단 독 위 토스트 표시 후 자동 소멸 (`role="status"` 텍스트는 유지) | `2400ms` 후 페이드아웃 | 페이드·이동 없이 즉시 표시/소멸 |
| 문서 열기 드래그&드롭 | PDF 파일 드래그 오버 / 드롭 | 카드 테두리 `2px dashed var(--accent)` + `--sel-bg` 강조 → 드롭 시 `onPick(file)` 호출 | — | 즉시 전환 |

---

## 6. 접근성

- **대비**: 3절 표에 기록한 모든 조합이 라이트·다크에서 글자 `>= 4.5:1`, 비글자 `>= 3.0:1`을 만족한다(최저치 다크 `--border-strong` `3.55:1`, 라이트 `--muted` on `--tint` `5.92:1`).
- **터치 타겟 & 초점**: 상단 팝오버 트리거·하단 독 4슬롯·미니 배지(외부 패딩 포함)·시트 내 버튼·원본 플로팅 필 버튼 모두 최소 `44px × 44px`. `:focus-visible`은 `3px solid var(--focus); outline-offset: 2px;` 유지. 상·하단 바 내부에 키보드 포커스가 진입하면 `:focus-within`으로 숨김이 자동 해제된다.
- **역할·이름 (`aria-*`, `role`)**:
  - 헤더 팝오버는 `role="menu"`/`aria-haspopup`을 쓰지 않고 기존과 동일하게 `role="group"` + `aria-pressed` 버튼 그룹 패턴을 유지한다(키보드 화살표 메뉴 계약 미구현으로 인한 보조기기 오동작 방지).
  - 바텀시트는 `role="dialog" aria-modal="false"`(또는 `role="group"`) + `aria-label`로 제공하며, 닫기 버튼과 `Escape` 키로 닫을 수 있고 닫힘 시 트리거 버튼으로 포커스를 복귀한다.
  - 읽기 화면의 `<h2>한 열 읽기</h2>`는 DOM에 유지하되 `.sr-only`로 감춰 랜드마크 계층을 보존한다.
- **상태 알림**: 알림 영역은 기존 `role="status" aria-live="polite"` 1곳 원칙(Q-NF-A11Y-1)을 유지한다. 시각 토스트는 같은 알림 상태를 보여주되 중복 `aria-live`를 두지 않는다(`aria-hidden="true"` 시각 미러링 또는 단일 `role="status"` 요소 스타일링).
- **읽기 설정 40조합 & 캐시 불변(Q-UI005-2, Q-UI-CACHE-1)**:
  - `.reader`의 글꼴·크기(16~24px)·줄 간격(1.4~2.0) CSS 변수와 `captureAnchor`/`restoreAnchor` 로직은 건드리지 않는다.
  - 북마크 표식을 `float: right`에서 블록 상단 1줄 배지 + 좌측 3px 선으로 변경하므로, 24px·2.0배 360px 조합에서도 문단 첫 줄이 좁아지거나 아이콘과 겹치는 현상이 사라진다.
  - 테마·언어 팝오버 및 읽기 설정 바텀시트 조작 시 서버 재파싱(`parse`, `open`) 0회, `scroll-padding-top: 60px`로 북마크·구간·원본 복귀 착지 블록이 52px 상단바 아래에 정확히 착지한다.

---

## 7. 문구 (ko / en)

기존 `frontend/src/i18n/ko.ts`·`en.ts`의 키는 삭제·변경하지 않고 유지한다. 아래 신규 키만 양쪽에 동일하게 추가한다.

| 키 | ko | en | 비고 |
|---|---|---|---|
| `header.themeMenu` | `화면 모드` | `Appearance` | 상단 테마 팝오버 버튼 |
| `header.langMenu` | `언어` | `Language` | 상단 언어 팝오버 버튼 |
| `open.headline` | `PDF를 한 열로 편하게` | `Read PDFs in one clean column` | 열기 카드 헤드라인 |
| `open.chip.limit` | `PDF 전용 · 최대 30MB` | `PDF only · up to 30 MB` | 사전 안내 칩 1 |
| `open.chip.chunk` | `5쪽씩 빠른 변환` | `Fast 5-page chunks` | 사전 안내 칩 2 |
| `dock.segments` | `구간·이동` | `Segments` | 하단 독 슬롯 1 보조 라벨 |
| `dock.bookmarks` | `북마크 {n}` | `Bookmarks {n}` | 하단 독 슬롯 2 |
| `dock.bookmarksSub` | `목록` | `List` | 하단 독 슬롯 2 보조 라벨 |
| `dock.original` | `원본` | `Original` | 하단 독 슬롯 3 |
| `dock.originalSub` | `현재 쪽` | `Current page` | 하단 독 슬롯 3 보조 라벨 |
| `dock.settings` | `설정` | `Display` | 하단 독 슬롯 4 보조 라벨 |
| `dock.miniMenu` | `{page} / {total}쪽 · 메뉴` | `p.{page}/{total} · Menu` | 숨김 시 우하단 미니 배지 |
| `dock.miniMenuAria` | `현재 {page}쪽, 메뉴 열기` | `Page {page}, open menu` | 미니 배지 접근성 이름 |
| `sheet.close` | `닫기` | `Close` | 바텀시트 닫기 |
| `sheet.done` | `완료` | `Done` | 읽기 설정 시트 완료 |
| `sheet.reset` | `초기화` | `Reset` | 읽기 설정 통합 초기화 |
| `bookmark.guide` | `본문 문단의 글자를 선택하면 하단 막대에서 북마크를 추가할 수 있어요.` | `Select any paragraph text to add a bookmark from the bottom bar.` | 북마크 시트 상단 가이드 |
| `bookmark.markedBadge` | `북마크됨` | `Bookmarked` | 문단 상단 북마크 배지 |

---

## 8. 파일별 변경 범위

| 파일 | 변경 | 담당 (Generator 역할) |
|---|---|---|
| `frontend/src/ui/useImmersiveChrome.ts` (신규) | 안 C 하이브리드 숨김/복귀 훅 + 단위 테스트(`useImmersiveChrome.test.ts`) | generator-frontend |
| `frontend/src/ui/BottomSheet.tsx` (신규) | 공용 바텀시트 래퍼(백드롭, ESC, 포커스 복귀, safe-area) | generator-frontend |
| `frontend/src/reader/ReaderDock.tsx` (신규) | 하단 통합 4슬롯 독, 우하단 미니 배지, 상단 2.5px 진행선 | generator-frontend |
| `frontend/src/styles.css` | 3절 토큰 반영, 52px 슬림 헤더·팝오버·세그먼트 탭·독·시트·토스트·안 C 전환 스타일 | generator-frontend |
| `frontend/src/ui/icons.tsx` | 2단→1단 리플로우 SVG(`ReflowArt`), 셰브론·체크·닫기·해·달 장식 아이콘 | generator-frontend |
| `frontend/src/settings/SettingsControls.tsx` | 5버튼 → `화면 모드`·`언어` 2개 `popover="auto"` 메뉴(기존 `data-testid`/`data-value` 보존) | generator-frontend |
| `frontend/src/app/AppShell.tsx` | 52px 슬림 헤더, 세그먼트 내비, `useImmersiveChrome` 연동, 시트 상태, 시각 토스트 | generator-frontend |
| `frontend/src/app/OpenScreen.tsx` | 수직 균형 카드, `ReflowArt`, 사전 안내 칩, 보관 안내 박스, 드래그&드롭 | generator-frontend |
| `frontend/src/reader/ReaderView.tsx` | 쪽 구분선 헤더, 좌측 3px 북마크 강조선+배지, 그림 카드 + 틴트/테두리 출처 칩 | generator-frontend |
| `frontend/src/reader/SegmentPanel.tsx` | 바텀시트용 3열 구간 칩 그리드 + 본문 끝 인라인 다음 구간 카드 | generator-frontend |
| `frontend/src/bookmarks/BookmarkList.tsx` | 바텀시트용 목록 + 상단 텍스트 선택 가이드 배너 | generator-frontend |
| `frontend/src/bookmarks/SelectionBar.tsx` | 하단 독 자리(`bottom: 12px + safe-area`) 1:1 교체 배치 | generator-frontend |
| `frontend/src/settings/ReadingSettings.tsx` | 바텀시트용 레이아웃, 가시 라벨(`글꼴`·`글자 크기`·`줄 간격`), 통합 초기화 | generator-frontend |
| `frontend/src/original/OriginalView.tsx` | 상단 1줄(52px) + 최대화 캔버스 + 하단 플로팅 필 + 캔버스 1회 탭 토글 | generator-frontend |
| `frontend/src/i18n/ko.ts`, `frontend/src/i18n/en.ts` | 7절 신규 키 추가 | generator-frontend |

**바꾸지 않는 파일**: `backend/` 전체, `PRD.md`, `samples/`, `scripts/baseline.sha256`, `frontend/package.json`(새 패키지 없음).

---

## 9. 테스트 영향

| 구분 | 내용 |
|---|---|
| 기존 테스트 같은 의미 수정 (DEC-095) | ① `e2e/test_t14_design.py` (`Q-UI-STICKY-1`): 스크롤 시 고정 헤더 상시 노출 단언 → 안 C 동작(아래 스크롤 24px↑ 숨김 → 탭 또는 미니 배지로 복귀 → 팝오버 열어 테마·언어 전환 시 위치 변화 0px·로그 증가 0)으로 같은 의미 수정. ② `e2e/test_t14_design.py`·`test_settings.py`의 테마·언어 클릭 헬퍼: 팝오버 트리거 클릭 후 `[data-value]` 선택으로 갱신. ③ `e2e/test_t16_selection_bookmark.py`: 선택 막대 위치(`bottom: 12px` 독 자리 교체) 단언 갱신. ④ 구간·북마크 E2E(`test_segments.py`, `test_t10_bookmarks.py`): 하단 독 버튼으로 바텀시트를 연 뒤 조작하도록 갱신. |
| 새 자동 검증 | ① `useImmersiveChrome.test.ts`(Vitest): 아래 24px 숨김, 위로 40px 무시 vs 75px 복귀, 최상단/최하단 복귀, 텍스트 선택 중 탭 무시, 잠금 상태 숨김 방지. ② `e2e/test_dr03_immersive.py`: 390px/360px × 라이트/다크 × ko/en에서 52px 헤더, 팝오버 비잘림, 안 C 숨김·복귀, 3종 바텀시트 열기/ESC 닫기, 선택 막대↔독 겹침 0, 원본 보기 플로팅 필 및 대비(4.5:1/3:1) 전수 검증. |
| 관련 QUALITY ID | `Q-UI-DESIGN-1`, `Q-UI-CONTRAST-1`, `Q-UI-STICKY-1`, `Q-UI-CACHE-1`, `Q-UI005-2`, `Q-NF-A11Y-1`, `Q-NF-COMPAT-1` |
| 실제 파서·실기기가 필요한 확인 | 실제 Docling PC 전체 `pytest e2e`, iPhone Safari 세로 실기기(주소창 접힘·관성 스크롤과 안 C 숨김 상호작용, `safe-area-inset-bottom`, 실제 터치 텍스트 선택과 탭 토글 무간섭). |

---

## 10. 디자인 검토 체크리스트

- [ ] 390px·360px 라이트·다크 × 한국어·영어에서 상단 머리글 높이가 52px 이하이고 버튼 줄바꿈·잘림이 없다.
- [ ] `화면 모드`·`언어` 팝오버를 열었을 때 화면 밖으로 잘리지 않으며, 현재 선택 항목에 체크(`✓`)와 강조 배경이 표시된다.
- [ ] 문서 열기 화면에서 히어로 카드와 `PDF 파일 선택` 버튼이 세로 화면 중앙~하단(엄지 영역)에 균형 있게 위치하고, 사전 안내 칩(30MB·5쪽)과 보관 안내가 한눈에 구분된다.
- [ ] 한 열 읽기에서 아래로 스크롤(24px↑)하면 상·하단 바가 부드럽게 숨겨져 본문 가용 면적이 99% 이상 확보되고, 상단 2.5px 진행선과 우하단 미니 배지만 남는다.
- [ ] 앞 문장을 보려고 위로 살짝(40px) 올릴 때는 메뉴가 튀어나오지 않고, 본문 빈 영역을 1회 탭하거나 위로 크게(75px↑) 올리면 상·하단 바가 즉시 복귀한다.
- [ ] 문단 텍스트를 길게 눌러 선택할 때 탭 토글이 오작동하지 않으며, 하단 독이 `SelectionBar`로 겹침 없이 1:1 교체된다.
- [ ] 하단 독에서 구간·북마크·읽기 설정 바텀시트를 각각 1탭으로 열 수 있고, 읽기 설정 시트에 `글꼴`·`글자 크기`·`줄 간격` 라벨이 명확히 보인다.
- [ ] 24px·줄 간격 2.0배·세리프 조합(390px/360px)에서 북마크 문단(좌측 3px 선)·그림 출처 칩·쪽 헤더가 겹치거나 가로로 넘치지 않는다.
- [ ] 원본 보기 화면에서 상단 1줄 + 하단 플로팅 필로 PDF 지면이 시원하게 보이며, 다크 모드에서도 원본 지면은 `#ffffff`를 유지하고 캔버스 1회 탭으로 풀스크린 토글이 동작한다.
- [ ] `prefers-reduced-motion: reduce`에서 상·하단 바·바텀시트·토스트의 이동 애니메이션이 비활성화된다.
- 검토 환경: 390px 브라우저 / 360px 브라우저 / 실기기(iPhone Safari 권장)

---

## 11. DEC 초안

Orchestrator가 PO 승인 후 번호를 붙여 `docs/DECISION.md`에 옮긴다.

### DEC-NNN · 포커스 잉크 2단계 확장: 52px 슬림 머리글·안 C 하이브리드 몰입형 읽기·하단 통합 독·바텀시트 (DR-03)
- **Related Requirement**: UI-001, UI-002, UI-003~005, FR-001, FR-002, FR-004, PRD-R2 모바일 화면 정리 제안
- **Issue**: 390px/360px 모바일 세로 화면에서 92px 상단 머리글(5개 버튼 상시 노출)과 중복 제목·원본 보기 5층 크롬이 가독 면적을 줄이고, 구간 이동·북마크 목록이 본문 맨 아래에 묻혀 있다. 또한 `DR-02`(PR #5)의 스크롤 방향 숨김은 위로 살짝만 올려도 메뉴가 다시 뜨고, 텍스트 선택·원본 보기·바텀시트 구조까지 통합하지 않았다.
- **Options**: ① `DR-02`(PR #5)만 유지(92px 헤더 + 단순 스크롤 방향 숨김) ② 본문 탭 전용 토글(안 B) ③ **52px 슬림 헤더 팝오버 + 안 C 하이브리드 자동 숨김(아래 24px 숨김, 탭 또는 위로 75px 복귀, 2.5px 진행선, 우하단 미니 배지) + 하단 통합 독·바텀시트 3종 + 원본 보기 플로팅 필 (DR-03)**
- **Decision**: (PO 승인 대기 — 채널 시안 비교에서 안 C 선호 확인) ③ 채택. 구현은 3단계(1단계: 헤더 팝오버·문서 열기 / 2단계: 안 C 몰입형 읽기·독·바텀시트 / 3단계: 원본 보기·E2E 검증)로 나누어 적용할 수 있다.
- **Reason**: 모바일 독서 중 99% 이상의 가용 공간을 확보하면서도(안 C), 앞 줄을 다시 볼 때의 메뉴 오작동을 줄이고 1탭으로 구간·북마크·읽기 설정·원본 보기에 도달하게 한다.
- **Impact**: `DEC-087`(머리글 상시 고정) 및 `DEC-113·114`(DR-02/PR #5)를 대체·확장한다. `e2e/test_t14_design.py`, `test_t16_selection_bookmark.py` 등 기존 E2E 조작 경로를 DEC-095 규칙에 따라 같은 의미로 수정해야 하며, 신규 i18n 키 18쌍이 추가된다.
- **Status**: 확인 대기 (사용자)

---

## 12. 열린 질문

| # | 질문 | 답할 사람 |
|---|---|---|
| 1 | `DR-02`(PR #5)를 닫고 `DR-03`으로 일괄 진행할지, PR #5 병합 후 `DR-03`을 후속 적용할지 | PO |
| 2 | 3단계 구현 범위(1단계 헤더·열기 / 2단계 몰입형 읽기·독·시트 / 3단계 원본 보기)를 한 작업으로 묶을지, 작업 `Txx`를 단계별로 나눌지 | PO · Planner |
| 3 | 몰입 모드에서 우하단 미니 배지(`{page}/{total}쪽 · 메뉴`)를 기본 표시할지, 진행선만 두고 배지는 생략할지 | PO |
| 4 | 문서 열기 데스크톱 드래그&드롭을 본 라운드에 포함할지, 2차 후속으로 분리할지 | PO |
| 5 | `styles.css`의 미사용 토큰 `--brand`, `--serif`를 이번 구현 시 함께 정리할지(`DESIGN.md` §0 질문 5) | PO · Generator |
| 6 | **[T24 디자인 검토 → DR-04로 해소(DEC-197)]** 원본 보기에서 캔버스를 탭해 상단 1줄·필을 숨겨도 **위쪽 52px가 빈 `--panel` 띠로 남는다**(본문 `main`의 위쪽 52px 여백, DEC-195). 숨김 상태에서 캔버스를 위로 끌어올려 52px를 지면에 줄지, 지금처럼 위치를 고정해 탭 전후 지면이 움직이지 않게 둘지. 그림: [숨김 상태](assets/DR-03-t24-original-hidden-390.png) · [표시 상태](assets/DR-03-t24-original-shown-390.png) | PO · 디자이너 |
| 7 | **[T24 디자인 검토 → DR-04로 해소(DEC-197)]** 조작부를 줄여 **스테이지는 약 +300px(390: 488.5 → 792px)** 커졌지만 **"화면에 맞춤" 배율에서 PDF 지면 자체는 +65px(486.5 → 551.6px)** 만 커졌다(§4 추정 +120px). 맞춤 배율은 폭에 맞추므로 쪽 비율이 지면 높이를 정하고, 나머지는 빈 `--panel`이다. 특히 **가로로 긴 슬라이드 PDF**는 지면이 화면 위쪽 1/3 정도만 차지하고 아래가 넓은 회색 영역으로 남는다(PO 실기기 확인, iPhone Safari, PR 미리보기 pr-18). 390×844에서 16:9 슬라이드는 지면 높이 219px로 화면의 약 26%만 차지한다. 지면을 세로 가운데에 둘지, 맞춤 기준을 "폭"과 "높이" 중 고를지, 빈 영역을 그대로 둘지. 그림(자체 제작 16:9 슬라이드 PDF, 5쪽 960×540pt): [가로 슬라이드 표시 상태](assets/DR-03-t24-original-landscape-shown-390.png) · [가로 슬라이드 숨김 상태](assets/DR-03-t24-original-landscape-hidden-390.png), 세로 문서 비교: [표시 상태](assets/DR-03-t24-original-shown-390.png) | PO · 디자이너 |
| 8 | **[T24 디자인 검토 → DR-04로 해소(DEC-197)]** 문서 없이 원본 보기를 열면(예: 새로고침 직후 PDF를 열기 전 `원본 보기` 탭) 쪽 표시는 빈 글자로 바뀌었지만(이전 "page 1 of 0", DEC-193) **확대 `+`와 `100%`가 눌리는 상태로 보인다**(쪽 이동 `‹ ›`·`−`는 비활성). 문서가 없을 때 필 전체를 숨길지, 모두 비활성으로 보일지. 그림: [문서 없는 원본 화면](assets/DR-03-t24-original-nofile-390.png) | PO · 디자이너 |
| 9 | **[T24 디자인 검토 → DR-04로 해소(DEC-197)]** 화면 전환을 보조기기에 알리는 상태 문구(`role="status"`, 예: `원본 보기 화면`)가 **페이지 맨 아래에 보이는 글자로 남는다**(§4 "공통 상태 알림" 행은 읽기 화면만 토스트로 바꿈). 원본 보기에서는 필 아래, iPhone Safari에서는 주소창 바로 위에 보인다. 원본 보기에서도 시각 문구를 숨기고(`.sr-only`) 알림만 남길지, 읽기 화면처럼 토스트로 보일지. 그림: [문서 없는 원본 화면](assets/DR-03-t24-original-nofile-390.png)의 카드 아래 글자 | PO · 디자이너 |
| 10 | **[T23 수용 → DR-04로 해소(DEC-197)]** 한 열 읽기 숨김 상태의 미니 배지(`{page} / {total}쪽 · 메뉴`, 오른쪽 아래)가 본문 글자·`원본 N쪽 보기` 버튼 일부를 가린다(T23 디자인 검토에서 수용). 그리고 §4 독 숨김 이동량 `translateY(calc(120% + safe-area))`로는 독이 1.2px 남아 구현에서 `+ 12px`를 더했다(DEC-189, 원본 필도 같은 값 DEC-195). 배지 위치·크기를 바꿀지, §4 이동량 값을 `+ 12px`로 개정할지 | 디자이너 |

---

## 13. 결정 기록

- 2026-12-11 PO(사용자) 결정 → DEC-137(승인)·DEC-138(승인).
  - 채택: 전체(③). 구현은 1단계 머리글·문서 열기 / 2단계 몰입형 읽기·독·시트 / 3단계 원본 보기의 작업 3개로 나눈다.
  - 열린 질문 답: (1) PR #5는 닫고 DR-03으로 대체 (2) 단계별 작업 분할 (3) 우하단 미니 배지 표시 (4) 데스크톱 드래그&드롭은 이번 범위에서 빼고 2차 후속 후보 (5) `--brand`·`--serif` 정리는 결정 보류(기본 유지).
  - 드래그&드롭 관련 항목(§2 범위 2의 "데스크톱 드래그&드롭", §5 마지막 행, §8 `OpenScreen.tsx`의 드래그&드롭)은 이번 구현 범위가 아니다.

---

## 14. 인계 메모

- 본 라운드는 `DESIGN.md` §0 열린 질문 #1(채널에서 공유된 포커스 잉크 2단계·안 C 가이드의 리포 이관 및 DR-02 정리)을 해소하기 위한 공식 초안이다.
- PO 검토·채택 시 Orchestrator가 `DESIGN.md` §0에 반영할 줄:
  - `진행 중 라운드`: `[DR-03](rounds/DR-03-immersive-reader-shell.md) 52px 슬림 머리글·안 C 하이브리드 몰입형 읽기·하단 독·바텀시트 — 초안 (PO 검토 대기, DR-02/PR #5 정리 포함)`
  - `다음 라운드 번호`: `DR-04`
  - `열린 디자인 질문 #1`: `DR-03` 초안 저장 완료로 갱신(채택·PR #5 정리만 남김)
- 미확인 환경: iPhone Safari 실기기 관성 스크롤·주소창 접힘과 안 C 숨김의 상호작용, 실제 Docling PC 전체 E2E.
