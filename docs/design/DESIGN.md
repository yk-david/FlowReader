# FlowReader 디자인 기준 (DESIGN.md)

- 이 문서는 `main`에 **구현된** 디자인만 적는다. 제안과 검토 중인 변경은 [rounds/](rounds/)에 있다.
- 값의 정본은 코드다: `frontend/src/styles.css`(색·치수·레이아웃), `frontend/src/settings/readingStyle.ts`(읽기 글꼴·크기·줄 간격), `frontend/src/ui/icons.tsx`(아이콘). 이 문서와 코드가 다르면 코드가 맞고, 이 문서를 고친다.
- 갱신 주체: 디자인 라운드 작업이 `done`이 된 직후 Orchestrator. 디자이너는 갱신할 내용을 라운드 파일로 넘긴다.
- 기준 커밋: 46127e4 (T31, 갱신할 때마다 바꾼다)

## 0. 현재 상태와 인계

| 항목 | 내용 |
|---|---|
| 마지막 갱신 | 2026-12-13 · DR-06 적용(T31, DEC-212~217) |
| 디자인 시스템 | 포커스 잉크(DEC-110): 흰 바탕·흑연색 글자·파란 강조 하나, IBM Plex Sans KR |
| 적용된 라운드 | [DR-01](rounds/DR-01-focus-ink-tokens.md) 색 토큰·글꼴·버튼 · [DR-03](rounds/DR-03-immersive-reader-shell.md) 1단계(52px 머리글·팝오버 메뉴·세그먼트·문서 열기 카드, T22) · 2단계(안 C 몰입형 읽기·하단 독·바텀시트·토스트, T23) · 3단계(원본 보기 상단 1줄·플로팅 필·캔버스 탭 토글, T24) · [DR-04](rounds/DR-04-original-and-polish.md) 원본 세로 가운데·문서 없는 원본·상태 문구 시각 숨김·미니 배지 경량 칩(T29) · [DR-05](rounds/DR-05-open-polish-figure-lightbox.md) 문서 열기 다듬기·본문 그림 라이트박스(T30) · [DR-06](rounds/DR-06-segment-panel-summary.md) 구간 패널 한 줄 요약(T31) |
| 진행 중 라운드 | [DR-07](rounds/DR-07-offline-notices-status.md) 승인(DEC-409, T42·T44에서 구현 예정) · [DR-08](rounds/DR-08-reader-page-divider.md) 승인(DEC-410, T44 뒤 별도 작업). [DR-02](rounds/DR-02-bottom-toolbar-autohide.md)는 DR-03으로 대체(DEC-138, PR #5 닫음) |
| 다음 라운드 번호 | DR-09 |

**열린 디자인 질문**

| # | 질문 | 근거 | 답할 사람 |
|---|---|---|---|
| 1 | **해소(2026-12-11)**: DR-03 초안 저장(PR #9) 후 채택(DEC-137), DR-02 정리(DEC-138). 원래 질문: 채널에서 공유된 UI/UX 구현 가이드(포커스 잉크 2단계 · 안 C: 자동 숨김 크롬, 하단 독, 바텀 시트, 52px 머리글, 3단계 계획)를 DR-03 초안으로 리포에 저장할지. 원본 링크가 로컬 경로라 리포 안 파일로 옮겨야 한다. DR-02와 겹치는 부분 정리 필요 (구 DES-001, 접수·미채택. 원문: 디자이너 제출 메시지 「FlowReader UI/UX 개선 상세 구현 가이드」, 저장소 이관 대기) | 2026-12-11 채널 검토 | PO |
| 2 | **해소(2026-12-11)**: DR-03 1단계로 팝오버 메뉴 2개 채택(DEC-137). 원래 질문: 머리글의 테마·언어 세그먼트 버튼을 각각 하나의 메뉴로 줄일지 | [PRD-R2](../PRD-R2.md) "모바일 화면 정리 제안"(범위 미확정) | PO·의뢰자 |
| 3 | **해소(2026-12-11)**: DR-03 1단계 수직 균형 카드 채택(DEC-137). 원래 질문: 문서 열기 카드의 세로 위치·정렬(긴 화면에서 아래 빈 공간) | PRD-R2 같은 절 | PO·의뢰자 |
| 4 | `QUALITY.md` Q-UI-DESIGN-1의 설명이 DEC-110 이전 팔레트(크림·청록·테라코타)를 적고 있다. 현재 디자인 기준으로 문구를 고칠지 | QUALITY.md, DEC-110 | PO |
| 5 | `styles.css`에 정의만 있고 쓰이지 않는 토큰 `--brand`, `--serif`, `--brand-bg`/`--brand-fg`(T23 이후)와 쓰이지 않는 키 `segment.move.label`·`segment.move.go`·`bookmark.list`·`reading.toggle`·`segment.position`·`segment.pending`(T31 이후 미사용), CSS `.segment-panel select`·`.seg-move`를 정리할지(읽기 세리프는 `readingStyle.ts`의 스택을 쓴다) | styles.css | 다음 라운드 디자이너 |
| 6 | 대비 e2e(Q-UI-CONTRAST-1)를 실제 Docling PC에서 다시 돌려야 한다 | DEC-110 Impact | PO(개발 PC) |
| 7 | 디자인 검토 기준 기기: 390px 브라우저만인지, 360px·iPhone Safari 실기기까지인지 | DEC-038 | PO |
| 8 | **해소(2026-12-12): DR-04 적용(T29, DEC-197).** 원래 질문: T24(DR-03 3단계, 원본 보기) 디자인 검토에서 나온 4건: ① 숨김 상태에서도 위쪽 52px 빈 띠 ② 맞춤 배율에서 PDF 지면은 +65px만 커지고 가로 슬라이드 아래 넓은 빈 영역 ③ 문서 없는 원본 화면의 `+`·`100%` 활성 ④ 상태 문구(`원본 보기 화면`)가 페이지 맨 아래 보이는 글자로 남음. 세부·스크린샷은 [DR-03 §12 질문 6~9](rounds/DR-03-immersive-reader-shell.md#12-열린-질문). T23 후속(미니 배지 가림, 독 이동량 +12px)은 같은 절 질문 10 | DR-03 §12, DEC-189·193·195, T24 라운드 1 | PO · 디자이너 |

**결정 대기 DEC (디자인 관련):** DEC-115(이 구조 도입) 확인 대기 (사용자). DEC-137(DR-03 채택)·DEC-138(PR #5 대체)은 승인.

## 1. 원칙

근거가 리포에 있는 것만 적는다.

1. **본문이 주인공.** 본문 카드에 테두리·그림자를 두지 않고, 조작 요소는 본문보다 낮은 위계로 둔다(DEC-110).
2. **강조색은 파란색 하나.** 선택·초점·링크성 버튼·그림 출처 칩이 같은 강조색을 쓴다(DEC-110).
3. **한 손·세로 휴대폰.** 대상 사용자는 대중교통에서 휴대폰을 세로로 든 학습자다(PRD §6). 기준 화면 폭 390px.
4. **상태는 글자로.** 색만으로 상태를 구분하지 않고, 선택한 언어로 보조기기에 알린다(PRD, Q-NF-A11Y-1).
5. **읽기 설정을 깨지 않는다.** 어떤 레이아웃 변경도 40가지 읽기 설정 조합의 넘침 0·잘림 0과 같은 블록 유지를 지킨다(UI-003~005, Q-UI-CACHE-1).
6. **시안에 없는 기능은 만들지 않는다.** 모양만 맞추고, 새 기능·새 문구는 DEC로 따로 정한다(DEC-086·088).
7. **외부 자산 없음.** 글꼴은 앱에 포함(`@fontsource/ibm-plex-sans-kr` 5.3.1), 아이콘은 인라인 SVG(DEC-089·110).

## 2. 토큰

### 2.1 색 (`styles.css` `:root` / `:root[data-theme="dark"]`)

| 토큰 | 용도 | 라이트 | 다크 |
|---|---|---|---|
| `--bg` | 화면 바탕, 고정 머리글 바탕 | `#f7f7f5` | `#121315` |
| `--surface` | 카드(`main`)·버튼·패널 면 | `#ffffff` | `#1c1e21` |
| `--fg` | 기본 글자 | `#1b1d21` | `#e6e7e9` |
| `--muted` | 보조 글자(캡션·쪽 표시·안내) | `#555c65` | `#a0a6ae` |
| `--border` | 장식 구분선(대비 요구 없음) | `#e2e4e7` | `#30343a` |
| `--border-strong` | 버튼·입력·팝오버·칩 테두리(비글자 3:1) | `#767d87` | `#6e747d` |
| `--accent` | 강조: 선택 테두리, 원본 버튼 글자, 아이콘, 대기 막대 | `#2b5fa6` | `#7fa9e8` |
| `--sel-bg` | 선택된 버튼·팝오버 선택 항목·오류 상자 바탕 | `#eaf1fb` | `#1d2c42` |
| `--accent-ink` | 강조 위 진한 글자(T22에서 정의) | `#1d4885` | `#a8c7f5` |
| `--primary-bg` / `--primary-fg` | 주 버튼(파일 선택 등) | `#1b1d21` / `#ffffff` | `#e6e7e9` / `#121315` |
| `--brand-bg` / `--brand-fg` | T23부터 쓰이지 않음(그림 출처 칩은 `--sel-bg`·`--accent`·`--accent-ink`로 바뀜, §0 질문 5) | `#2b5fa6` / `#ffffff` | `#7fa9e8` / `#121315` |
| `--pill-glass` / `--pill-fg` | 미니 배지 칩 바탕·글자 | `rgba(27, 29, 33, 0.72)` / `#ffffff` | `rgba(38, 41, 45, 0.85)` / `#e6e7e9` |
| `--toast-glass` | 토스트 바탕(글자는 `--pill-fg`, DEC-198) | `rgba(27, 29, 33, 0.82)` | `rgba(38, 41, 45, 0.92)` |
| `--lightbox-bg` / `--lightbox-fg` | 라이트박스 배경 스크림·글자(라이트·다크 같음) | `rgba(11, 13, 17, 0.94)` / `#f3f4f6` | 같음 |
| `--lightbox-btn-bg` / `--lightbox-btn-border` | 라이트박스 버튼 면·테두리 | `rgba(255, 255, 255, 0.12)` / `#7b8290` | 같음 |
| `--lightbox-orig-bg` / `--lightbox-orig-fg` / `--lightbox-orig-border` | 라이트박스 `원본 N쪽 ↗` 버튼 | `rgba(127, 169, 232, 0.22)` / `#d8e7ff` / `#7fa9e8` | 같음 |
| `--fig-badge-bg` | 본문 그림 확대 배지 | `rgba(18, 20, 24, 0.78)` | 같음 |
| `--focus` | 초점 윤곽선 | `#2b5fa6` | `#7fa9e8` |
| `--panel` | 원본 보기 캔버스 패널 | `#eceef2` | `#23262b` |
| `--shadow` | 떠 있는 요소 그림자 | `rgba(20, 22, 26, 0.12)` | `rgba(0, 0, 0, 0.5)` |
| `--shadow-sm` | 문서 열기 카드 | `0 2px 8px rgba(20, 22, 26, 0.08)` | `0 2px 10px rgba(0, 0, 0, 0.4)` |
| `--shadow-lg` | 팝오버 메뉴 | `0 8px 24px rgba(20, 22, 26, 0.14)` | `0 8px 28px rgba(0, 0, 0, 0.55)` |
| `--glass` | 하단 독 면(미지원 시 `--surface`), T24 원본 보기에서도 사용 예정 | `rgba(255, 255, 255, 0.94)` | `rgba(28, 30, 33, 0.94)` |
| `--art-page` / `--art-line` / `--art-accent` / `--art-bg` | 열기 화면 장식 삽화 | `#ffffff` / `#1b1d21` / `#2b5fa6` / `#eef0f3` | `#26292d` / `#e6e7e9` / `#7fa9e8` / `#26292d` |
| `--tint` | 세그먼트 트랙·칩·보관 안내 박스 바탕 | `#eef0f3` | `#26292d` |
| `--brand` | 정의만 있고 쓰이지 않음(§0 질문 5) | `#2b5fa6` | `#7fa9e8` |

- 원본 쪽 캔버스 바탕은 테마와 무관하게 `#fff`(원본 지면 색).
- [T14 초기 시안](../tasks/T14.md)의 청록·테라코타는 현행 팔레트가 아니다.
- 대비 목표: 글자 4.5:1, 비글자 3:1(Q-UI-CONTRAST-1). 대비 표는 아직 문서화되지 않았다 → **TBD**(라운드에서 새 색을 넣을 때 해당 조합의 비를 적는다).

### 2.2 글꼴

| 용도 | 값 | 출처 |
|---|---|---|
| UI 글꼴 `--ui` | `"IBM Plex Sans KR", system-ui, "Malgun Gothic", "Noto Sans KR", sans-serif` (400·600·700 포함) | styles.css, main.tsx |
| 읽기 산세리프(기본) | `"IBM Plex Sans KR", system-ui, "Malgun Gothic", "Noto Sans KR", sans-serif` | readingStyle.ts `FONT_STACKS.sans` |
| 읽기 세리프 | `"Batang", "Noto Serif KR", "Times New Roman", serif` (기기 글꼴) | readingStyle.ts `FONT_STACKS.serif` |
| `--serif` | `"Noto Serif KR", Batang, Georgia, serif` — 정의만 있고 쓰이지 않음 | styles.css |

### 2.3 읽기 설정 (UI-003~005, DEC-083·085)

| 설정 | 값 | 기본 |
|---|---|---|
| 글자 크기 `--reader-size` | 16 · 18 · 20 · 22 · 24px | 18px |
| 줄 간격 `--reader-lh` | 1.4 · 1.6 · 1.8 · 2.0 (각자 글자 크기의 배수) | 1.6 |
| 글꼴 `--reader-font` | 산세리프 · 세리프 | 산세리프 |
| 제목 `.reader h3` | 1.25em, 700 | — |
| 캡션 | 0.9em, `--muted` | — |

`.reader`의 `font-family`·`font-size`·`line-height`는 이 세 변수로만 정한다. 디자인 라운드가 이 규칙을 바꾸려면 DEC가 필요하다.

- 테마·한국어/영어 전환은 앱 UI에 적용하며 PDF 원문을 번역하지 않는다.
- 시안 검토 시 24px·2.0배에서도 캡션과 조작부가 겹치지 않는지 본다.

### 2.4 UI 글자 크기 (현재 쓰는 값)

정해진 단계(타입 스케일)는 없다 → **TBD**. 현재 쓰는 값: 13px(화면 라벨 `h2`, 머리글 메뉴 트리거, 세그먼트 탭, 칩, 쪽 원본 버튼, 선택 막대 안내), 14px(기본 버튼·팝오버 항목·패널·상태·보관 안내), 15px(넓은 버튼·열기 설명), 19px(브랜드 `h1`, 700), 22px(열기 카드 제목 `open.headline`, 700).

### 2.5 모양·치수

| 항목 | 값 |
|---|---|
| 앱 최대 폭 | 640px, 좌우 안쪽 여백 8px (`.app`) |
| 고정 머리글 높이 `--top-h` | 52px, 1줄(브랜드 왼쪽 · `화면 모드`·`언어` 메뉴 트리거 오른쪽), 바탕 `--surface` |
| 팝오버 메뉴 | `popover="auto"`, 최소 폭 168px·최대 `100vw - 16px`, 안쪽 여백 6px, 모서리 12px, 테두리 1px `--border-strong`, `--shadow-lg`. 화면 밖이면 `position-try-fallbacks: flip-inline`(DEC-182) |
| 세그먼트(화면 이동) | 3등분 그리드, 트랙 바탕 `--tint`·모서리 12px·안쪽 4px, 탭 모서리 9px·13px 한 줄. 탭 라벨은 `nav.label.*`(en `Open`·`1-column`·`Original`), 화면 제목은 `screen.*` 유지(DEC-185) |
| 문서 열기 카드 | 모서리 18px, 안쪽 여백 24px 18px 20px, 테두리 1px `--border`, `--shadow-sm`, 세로 가운데(`margin: auto 0`, 높이 640px 이하 화면은 자연 스크롤). 주 버튼 높이 52px·모서리 12px. 칩 높이 32px·모서리 999px. 보관 안내 박스 바탕 `--tint`·모서리 12px |
| 카드 `main` | 모서리 12px, 안쪽 여백 16px 14px, 테두리·그림자 없음 |
| 버튼 | 최소 높이 44px, 모서리 8px, 테두리 1px `--border-strong` |
| 선택된 버튼 | 테두리 2px `--accent`, 바탕 `--sel-bg`, 굵기 600 |
| 알약 모양 | 모서리 999px(그림 출처 칩, 문서 열기 사전 안내 칩, 읽기 설정 버튼) |
| 초점 | `outline: 3px solid var(--focus)`, `outline-offset: 2px` |
| 아이콘 | 20px(선택 막대 안 16px) |
| 간격 단계 | 정해진 단계 없음 → **TBD** (4·6·8·10·12·14·16px가 섞여 있다) |
| 그림자·높이 단계 | 정해진 단계 없음 → **TBD** |
| 하단 독 `--dock-h` | 54px, `left/right 10px`, `bottom calc(12px + safe-area)`, 최대 폭 620px, 모서리 16px, 4칸(주 글자 12px/700, 보조 11px `--muted`), 면 `--glass` + 1px `--border-strong`, 열린 칸 `--sel-bg`. 숨김 `translateY(calc(120% + 12px + safe-area))`(DR-03 값 + 12px, DEC-189) |
| 진행선·미니 배지 | 진행선 상단 2.5px `--accent`(상시). 미니 배지 오른쪽·아래 12px: 투명 버튼(터치 44px 이상) 안에 칩 `.mini-menu-chip` 높이 28px·안쪽 0 10px·알약·12px/600·`--pill-glass`/`--pill-fg`·`--shadow-lg`, 글자 `{page}/{total}`(접근성 이름은 `dock.miniMenuAria`, DEC-200) |
| 바텀시트 | 최대 높이 70dvh, 모서리 20px 20px 0 0, 안쪽 12px 16px calc(18px + safe-area), 핸들 36×4px `--border-strong`, 제목 15px/700, 백드롭 라이트 `rgba(20,22,26,.32)`·다크 `rgba(0,0,0,.5)`. 구간 칩 3열·간격 8px·높이 ≥ 52px·모서리 12px |
| 토스트 | 독 위(`bottom calc(74px + safe-area)`), 좌우 14px, 최대 612px, 안쪽 10px 14px, 모서리 12px, 14px, `--toast-glass`/`--pill-fg`, 2.4초, `aria-hidden`(알림은 `role=status` 한 곳) |
| 읽기 본문 | 좌우 18px(360px 이하 14px), 아래 `calc(96px + safe-area)`. 쪽 배지 `--tint` 13px + 1px `--border` 선, 북마크 문단 왼쪽 3px `--accent` 선 + `--sel-bg` 배지(`--accent-ink` 13px/600), 그림 카드 `--bg` 모서리 14px, 출처 칩 `--sel-bg`·1.5px `--accent`·`--accent-ink`·높이 44px |
| 원본 보기 | 상단 1줄 52px: 면 `--glass`(blur 10px), 아래 1px `--border`, back은 글자 버튼(14px/600, 아이콘 `--accent`, 채움 없음), 쪽 글자 14px/600. 필 52px: `--glass` + 1px `--border-strong` + `--shadow-lg`, 아래 `12px + safe-area`, 버튼 44×44(글리프 18px/700), 숫자 14px/600 tabular-nums, 구분선 1×24px. 스테이지 테두리·모서리 없음, 바탕 `--panel`. 숨김 상단 `translateY(-105%)`·필 `translateY(calc(120% + 12px + safe-area))` (DEC-195) |
| 원본 보기 지면 배치(DR-04) | 고정 모드 `main` 위 패딩 0, `.orig-scroll` 세로 flex·`min-height: 100dvh`·안쪽 위 52px·아래 `76px + safe-area`, 캔버스 `margin-block: auto`(위아래 조작부 사이 가운데, 탭 전후 지면 이동 0, 확대하면 위 끝부터 스크롤). 고정 모드 오류·불러오는 중 글자 위 여백 `calc(52px + 6px)`(DEC-201). 문서 없는 원본 화면은 필·`맞춤`을 그리지 않음 |
| 문서 열기(DR-05) | 화면 제목 `h2`는 시각 숨김(DOM·heading 유지), 사전 안내 칩 테두리 0·`--tint`/`--muted`·4px 10px·12px·알약, `.open-stage` `min-height: calc(100dvh - 132px)`(위 요소 실측 합, DEC-209)·아래 `16px + safe-area` |
| 본문 그림·라이트박스(DR-05) | 그림 트리거 버튼으로 가운데 정렬(`fit-content`·모서리 8px), 우하단 8px 확대 배지 30×30(`--fig-badge-bg`, 아이콘 16px). 라이트박스는 body 포털 `<dialog>` 전체 화면, 상단 카운터·쪽·닫기 44px, 가운데 그림(100% contain · 160 · 220%), 하단 캡션(최대 3줄)·`‹ 배율 원본 N쪽 ↗ ›` 한 줄(간격 6px, 버튼 44px 알약). 열림 페이드 180ms ease-out·그림 팝 200ms, reduced-motion 없음. 라이트박스 안 초점 링 `--lightbox-orig-border`(DEC-207) |
| 구간 패널(DR-06) | 본문 끝 패널: 1줄 `segment-status`(`N–M쪽 준비 완료`), 2줄 `p.seg-summary` `--muted`(`읽은 위치 N쪽` + `aria-hidden` ` · ` + `남은 K쪽은 필요할 때 준비`, K = 0이면 위치만, K = 1이면 단수 키). 대기 구간은 나열하지 않음(구간 시트 칩이 담당) |
| 쌓임 순서(z-index) | 팝오버(최상위 레이어) · 토스트 45 · 시트 40 · 백드롭 35 · 진행선 30 · 선택 막대 26 · 읽기 바 `.app-top`·독·미니 배지 25 |
| 화면 폭 구간(breakpoint) | 없음. 390px 기준, 360px는 별도 기록(DEC-038) |

- 선택 상태는 색뿐 아니라 굵기와 테두리로 구분하고 키보드 초점은 외곽선으로 표시한다.

### 2.6 움직임

- 대기 막대: 1.4초 주기로 가로 이동. `prefers-reduced-motion: reduce`에서는 이동 없이 2초 주기 불투명도 변화(DEC-096).
- 읽기 바·독 숨김/복귀·토스트: 180ms ease-out, 시트 열림 180ms 슬라이드 업. `prefers-reduced-motion: reduce`에서는 `transition: none`·`animation: none`(DEC-189).
- 안 C 임계값(DR-03 §5): 아래 24px 숨김, 위 75px 복귀(40px 무시), 최상단 `y ≤ 12px`·최하단 24px 복귀, 선택 해제 뒤 180ms 탭 무시, 프로그램 스크롤 뒤 300ms 잠금.

## 3. 화면 구조

세 화면을 라우터 없이 메모리 상태로 전환한다(DEC-060). 모든 화면이 같은 머리글과 같은 알림 영역을 쓴다.

```
.app
├─ header.app-header
│   ├─ .app-top (고정, 52px 1줄): h1 책 아이콘 + FlowReader · .settings(`화면 모드`·`언어` 메뉴 트리거 + 팝오버, 안의 버튼은 role=group·aria-pressed)
│   └─ nav.nav (3등분 세그먼트: 문서 열기 · 한 열 읽기 · 원본 보기, 본문과 함께 스크롤)
├─ main[data-testid=screen-*] (카드)
└─ .live (role=status, 알림 영역 하나, 모든 화면에서 시각 숨김 — DR-04, DEC-199)
```

| 화면 | 구성 (위에서 아래) | 관련 DEC |
|---|---|---|
| 1. 문서 열기 | 세로 가운데 카드: 2단→1단 리플로우 삽화 · 제목(22px) · 설명 · 사전 안내 칩 2개(`PDF 전용 · 최대 30MB`, `5쪽씩 빠른 변환`) · 문서 정보·준비·오류 표시 · 52px 파일 선택 주 버튼. 카드 아래 보관 안내 박스. 드래그&드롭 없음 | DEC-064·088·089·105·108·137·182 |
| 2. 한 열 읽기 | (문서가 있을 때) 52px 읽기 바(`← 파일 이름` · 화면 모드·언어 메뉴, 세그먼트 없음) · 문서 머리줄 · 쪽마다 `N쪽` 배지·구분선·`원본 N쪽 ↗` · 제목·문단·그림 카드(+출처 칩)·캡션 · 본문 끝 구간 패널(다음 구간·대기 표시) · 하단 독 4칸(구간·이동 / 북마크 n / 원본 / 가 설정) → 바텀시트 3종 · 본문 선택 시 독 자리에 선택 막대 · 숨김 상태 진행선·미니 배지 · 토스트. 문서가 없으면 공통 머리글·세그먼트 | DEC-062·070·077~085·091·092·097~102·137·140·141·188~191 |
| 3. 원본 보기 | (문서가 있을 때) 고정 상단 1줄 52px(`← 읽기로 돌아가기` · `원본 {p}/{total}쪽` · `맞춤`, 메뉴·세그먼트 없음) · `--panel` 스테이지 안 흰 쪽 캔버스 · 아래 가운데 플로팅 필(`‹ {p}/{total} › \| − 배율 +`). 캔버스 1회 탭으로 상단 1줄·필 숨김/표시. 문서가 없으면 공통 머리글·세그먼트 + 흐름 안 조작부 | DEC-065·066·068·076·151·152·193~195 |

시안(PRD §8, 원본 11쪽) 대비 생략한 요소는 [SPEC.md §11.1](../SPEC.md#111-prd-시안-대비-의도적으로-생략한-요소)을 따른다.

### 3.1 화면별 유지해야 할 경험

사용자는 이동 중에 휴대폰을 한 손으로 들고 두 단 기술 문서를 읽는다. 화면을 설계할 때는 **줄마다 좌우로 밀지 않고 읽을 수 있는가**, **그림 출처를 확인한 뒤 읽던 곳을 잃지 않는가**를 먼저 본다.

| 화면 | 사용자 동작 | 유지해야 할 경험 |
|---|---|---|
| 문서 열기 | PDF를 선택하고 파일명·총 쪽수와 준비 상태를 확인한다. | 준비 중과 완료를 구분한다. 열 수 없는 파일은 이유와 **다른 파일 선택**을 함께 표시한다. |
| 한 열 읽기 | 제목·문단·그림·캡션을 세로로 읽고 **다음 구간 읽기**를 누른다. | 그림 색과 비율을 유지하고 캡션을 바로 아래에 둔다. 읽은 위치와 준비된 범위는 구분한다. 다음 구간 준비에 실패해도 이미 읽던 본문은 남는다. |
| 원본 보기 | 그림 출처에서 같은 원본 쪽을 열고, 쪽 이동·확대 후 **읽기로 돌아가기**를 누른다. | 원본 지면과 서식을 유지한다. 다른 쪽을 둘러봐도 복귀 지점은 출발한 그림이나 읽던 블록이다. |

문단 북마크는 **본문 선택**으로 시작한다. 선택 막대와 읽기 설정 패널은 동시에 표시하지 않는다. 선택 없는 추가 경로는 현재 없으며, 키보드·보조기기로 추가하는 경험은 확인이 남아 있다. 원래 시안에서 생략한 요소와 이런 예외는 [SPEC §11](../SPEC.md#11-디자인과-현재-구현-차이)을 본다.

원래 화면 의도는 [PRD §8](../../PRD.md#8-주요-화면), 결정 근거는 [DECISION.md](../DECISION.md), 검증 기준은 [QUALITY.md](../QUALITY.md)를 본다. 미병합 브랜치의 디자인은 `main`의 현행 기준과 구분한다.

## 4. 컴포넌트

| 컴포넌트 | 위치 | 비고 |
|---|---|---|
| 아이콘 `BookIcon` `FileIcon` `ArrowIcon` `RibbonIcon` `ReflowArt` (+ 쓰이지 않는 `BookArt`) | `frontend/src/ui/icons.tsx` | 장식은 `aria-hidden` |
| 테마·언어 메뉴 `SettingsControls` | `frontend/src/settings/` | 트리거 + `popover="auto"` 패널, ESC·바깥 클릭 닫힘, 선택에 체크·`--sel-bg` |
| 대기 표시 `PreparingIndicator` | `frontend/src/reader/` | 글자 + 막대(`aria-hidden`), 퍼센트 없음 |
| 선택 북마크 막대 `SelectionBar` | `frontend/src/bookmarks/` | 독 자리(54px)에 독과 1:1 교체, 선택과 겹치면 상단 바 아래로, 시트 열림 중 숨김 |
| 읽기 설정 `ReadingSettings` | `frontend/src/settings/` | 읽기 설정 시트 내용(가시 라벨·통합 초기화) |
| 안 C 훅 `useImmersiveChrome` | `frontend/src/ui/` | 판정은 순수 함수, 임계값 단위 테스트 |
| 바텀시트 `BottomSheet` | `frontend/src/ui/` | `role=dialog`·`aria-modal=false`, ESC·백드롭·닫기, 연 칸으로 초점 복귀 |
| 하단 독 `ReaderDock` | `frontend/src/reader/` | 독 4칸·미니 배지·진행선 |

## 5. 변경 이력

| 일자 | 라운드·DEC | 내용 |
|---|---|---|
| 2026-12-13 | DR-06 · T31 · DEC-212~217 | 구간 패널 요청 대기 목록 → `읽은 위치 N쪽 · 남은 K쪽은 필요할 때 준비` 한 줄 요약, 새 키 3쌍(영어 단수 포함). 디자인 검토 PASS(PO, iPhone Safari, pr-23) |
| 2026-12-12 | DR-05 · T30 · DEC-204~211 | 문서 열기 제목 시각 숨김·칩 테두리 제거·스테이지 높이 132px, 본문 그림 가운데 정렬 + 확대 배지, 그림 라이트박스(확대·넘기기·원본 연결, 스와이프 없음, R2-011). 토큰 8개 추가. 디자인 검토 PASS(PO, iPhone Safari, pr-22) |
| 2026-12-12 | DR-04 · T29 · DEC-197~203 | 원본 지면 세로 가운데(폭 맞춤 유지), 문서 없는 원본 화면 필·`맞춤` 미표시, 상태 알림 `.live` 전 화면 시각 숨김, 미니 배지 `{page}/{total}` 경량 칩(28px·터치 44px), `--pill-glass` 0.72·0.85, 새 `--toast-glass`(토스트 색 유지). 디자인 검토 PASS(PO, iPhone Safari, pr-20) |
| 2026-12-12 | DR-03 3단계 · T24 · DEC-151·152·193~196 | 원본 보기 고정 상단 1줄·플로팅 필·캔버스 탭 토글, 원본 화면 테마·언어 메뉴·세그먼트 제거, 문서 없는 원본 화면 쪽 표시 비움. 새 키 `original.pageShort`·`original.fitShort`, 토큰 변경 0. 디자인 검토 PASS(PO, pr-18, iPhone Safari) — 발견 4건은 DR-04(DEC-197)로 |
| 2026-12-12 | DR-03 2단계 · T23 · DEC-140~142·188~192 | 안 C 몰입형 읽기, 52px 읽기 바, 하단 독 4칸, 바텀시트 3종, 진행선·미니 배지·토스트, 쪽 구분선·북마크 왼쪽 선/배지·그림 카드. 토큰 `--pill-glass`·`--pill-fg`·`--dock-h` 추가, `--glass` 사용 시작, `--brand-bg`/`--brand-fg` 미사용. 독 숨김 이동 DR-03 값 + 12px. 디자인 검토 PASS(PO, PR 미리보기 pr-17) |
| 2026-12-11 | DR-03 1단계 · T22 · DEC-139~142·182·185 | 52px 1줄 머리글, `화면 모드`·`언어` 팝오버, 3등분 세그먼트(en 짧은 라벨 `nav.label.*`), 문서 열기 카드·칩·보관 안내 박스. 토큰 `--muted`·`--border-strong`·`--sel-bg`·`--panel` 값 변경, `--accent-ink`·`--glass`·`--shadow-sm`·`--shadow-lg` 추가, `--top-h` 92→52px. 디자인 검토 PASS(PO, iPhone Safari) |
| 2026-12-11 | DEC-115 · T21 | 기존 docs/DESIGN.md(현행 요약·DES-001)를 이 문서와 README로 병합 |
| 2026-12-11 | DEC-115 | 이 문서 신설. c81dfa4 기준 값 기록 |
| 2026-12-10 | DR-01 · DEC-110 | 포커스 잉크 1단계: 색 토큰·글꼴·버튼 |
