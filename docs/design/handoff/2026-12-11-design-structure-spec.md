# FlowReader 디자인 문서 구조 도입 — 로컬 에이전트 적용 명세

- 작성: 외부 디자이너(Claude, 채널 "flowreader"), 2026-12-11
- 기준 커밋: `main` c81dfa4 (PR #6 병합 직후). 열린 PR #5(DEC-113·114)는 아직 `main`에 없다.
- 이 문서를 받는 사람: Claude Code 또는 OpenCode의 Orchestrator. 사람(PO)이 이 문서를 그대로 넘기면 된다.
- 이 명세는 **문서·에이전트 설정만** 바꾼다. 제품 코드(`frontend/`, `backend/`), 테스트(`e2e/`, `*.test.*`), `scripts/`, PRD와 보호 대상 파일은 건드리지 않는다.

---

## 0. 먼저 읽을 것 (적용 조건)

1. **목표.** 어느 외부 디자이너(사람이든 어떤 AI 도구든)가 `docs/design/`만 열어도 현재 디자인 상태와 일하는 방법을 알고 다음 라운드를 이어갈 수 있게 한다. 디자인 변경은 PRD → DEC → 작업(Planner → Generator → Evaluator) 흐름을 거쳐서만 코드에 들어간다.
2. **PR #5 먼저 처리.** PR #5가 DEC-113·114를 쓰고 있다. 이 명세의 새 DEC는 **`main`의 마지막 DEC 번호 + 1**이다.
   - PR #5가 병합된 뒤 적용하면 → **DEC-115** (이 문서는 DEC-115로 적었다).
   - PR #5를 병합하지 않고 닫은 뒤 적용하면 → 이 문서의 `DEC-115`를 모두 `DEC-113`으로 바꾼다.
   - PR #5가 열린 채로 적용하면 `scripts/init_check.py`가 "예상 밖의 결번 DEC-113·114" WARN을 낸다. 가능하면 PR #5를 먼저 처리한다.
3. **PR #5 병합 여부에 따라 바뀌는 값**이 `DESIGN.md`에 있다. 2.2절의 "PR #5가 병합된 경우" 표시를 따른다. 마지막에는 5절 검증 스크립트가 `styles.css`와 문서 값을 대조한다.
4. **작업 방식.** 새 브랜치 `docs/design-structure`에서 작업하고 PR을 연다. 병합은 사용자(PO)가 한다. 이 작업은 PLAN.md의 제품 작업(T번호)이 아니라 DEC-111·112처럼 문서·개발 운영 변경이다. 따라서 `PROGRESS.md`의 작업 표·WIP는 바꾸지 않는다. 현재 `in_progress`인 T17에도 영향이 없다.
5. **AGENTS.md는 만들지 않는다.** 리포에 AGENTS.md가 없고, OpenCode는 AGENTS.md가 없을 때 CLAUDE.md를 규칙 파일로 읽는다. AGENTS.md를 새로 만들면 OpenCode가 CLAUDE.md 대신 그것을 읽게 되어 규칙이 두 곳으로 갈라진다. 에이전트용 문구는 모두 CLAUDE.md와 `.claude/agents/*.md`에 넣는다.

### 범위 밖 (하지 말 것)

- 디자인 값 자체를 바꾸는 것(토큰·레이아웃·문구). 이번 작업은 **현재 값을 기록**만 한다.
- `scripts/init_check.py`의 필수 파일 목록에 `docs/design/`을 추가하는 것. 필요해지면 별도 DEC로 한다.
- `QUALITY.md`, `PLAN.md`, `SPEC.md`, `PRD.md`, `docs/PRD-R2.md` 수정.
- 사용자가 채널에서 공유한 UI/UX 구현 가이드를 DR-03으로 만드는 것. 원본이 로컬 경로 링크라 리포에서 볼 수 없다. 사용자가 파일을 주면 별도 라운드로 저장한다(2.2절 §0 열린 질문 1).

---

## 1. 변경 파일 목록

| 구분 | 경로 | 내용 |
|---|---|---|
| 새 파일 | `docs/design/README.md` | 외부 디자이너 진입점: 역할·경계·읽는 순서·작업 흐름·라운드 작성·인계·검토 |
| 새 파일 | `docs/design/DESIGN.md` | 현재 `main`에 **구현된** 디자인의 단일 기준 + §0 현재 상태와 인계 |
| 새 파일 | `docs/design/rounds/README.md` | 라운드 이름 규칙·상태 값·이미지 규칙 |
| 새 파일 | `docs/design/rounds/_TEMPLATE.md` | 라운드 명세 양식 |
| 새 파일 | `docs/design/rounds/DR-01-focus-ink-tokens.md` | 과거 라운드 정리(DEC-110, 리포 기록만으로 작성) |
| 새 파일 | `docs/design/rounds/DR-02-bottom-toolbar-autohide.md` | 과거 라운드 정리(DEC-113·114, PR #5) |
| 수정 | `CLAUDE.md` | 문서 표 한 줄, Harness의 디자인 라운드 흐름·디자인 검토 완료 조건, 문서 규칙 |
| 수정 | `.claude/agents/planner.md` | 읽을 문서, 지시서 형식에 디자인 라운드·디자인 검토 항목 |
| 수정 | `.claude/agents/generator.md` | UI 작업 시 DESIGN.md·라운드 파일 읽기 |
| 수정 | `.claude/agents/evaluator.md` | 디자인 검토는 사람 확인이라 NOT TESTED로 남김 |
| 수정 | `opencode.jsonc` | Orchestrator 편집 허용에 `docs/design/` 두 줄 |
| 수정 | `docs/DECISION.md` | 목록 표·본문·부록 B·변경 로그에 DEC-115 |
| 수정 | `README.md` | "관련 문서"에 디자인 문서 한 줄 |

---

## 2. 새 파일 전문

아래 각 블록(`~~~~` 사이)을 그대로 파일로 만든다. 블록 바깥의 설명은 파일에 넣지 않는다.

### 2.1 `docs/design/README.md`

~~~~markdown
# FlowReader 디자인 작업 안내 (외부 디자이너용)

이 폴더만 읽으면 FlowReader의 디자인 작업을 이어받을 수 있게 만든 안내서다. 사람 디자이너와 AI 디자이너(도구 종류와 무관)가 모두 같은 규칙을 따른다.

## 1. 처음 열었을 때 읽는 순서

1. [DESIGN.md](DESIGN.md) §0 **현재 상태와 인계** — 지금 어디까지 왔고 다음에 무엇이 남았는지
2. [DESIGN.md](DESIGN.md) 나머지 — 지금 `main`에 구현된 원칙·토큰·화면 구조
3. [rounds/](rounds/) 의 최근 라운드 파일 1~2개 — 최근 결정의 맥락
4. 필요한 부분만: [PRD.md](../../PRD.md) §8(주요 화면)·§14.2(UI-001~005), [SPEC.md](../SPEC.md) §5·§10·§11, [DECISION.md](../DECISION.md)에서 라운드 파일이 가리키는 DEC
5. 값을 확인할 때: `frontend/src/styles.css`(색·치수), `frontend/src/settings/readingStyle.ts`(읽기 글꼴·크기·줄 간격)

`DESIGN.md`와 코드가 다르면 **코드가 현재 사실**이다. 차이를 발견하면 라운드 파일의 "열린 질문"에 적는다.

## 2. 역할과 경계

디자이너는 **명세를 쓴다.** 코드를 쓰거나 리포에 직접 커밋하지 않는다. 구현은 로컬 코딩 에이전트(Orchestrator → Planner → Generator → Evaluator)가 하고, 채택과 병합은 PO(리포 소유자)가 정한다.

하는 일
- 라운드 명세 작성: [rounds/_TEMPLATE.md](rounds/_TEMPLATE.md) 양식으로, 에이전트가 추측 없이 구현할 수 있을 만큼 구체적인 값(색 값·px·문구 키·파일 범위)을 적는다.
- 디자인 검토 체크리스트 작성과, PO가 요청하면 구현 결과 검토 의견 제시.
- 라운드를 마칠 때 `DESIGN.md` §0에 넣을 인계 내용 작성.

하지 않는 일
- 제품 코드·테스트·`scripts/`·에이전트 설정 수정, 브랜치·PR 생성.
- `PRD.md` 수정, 요구사항 축소. PRD에 없는 기능 추가 제안은 할 수 있지만 "새 기능"으로 표시하고 DEC 초안을 붙인다.
- 근거 없는 새 토큰. 새 값은 라운드 파일의 "토큰 변경" 표에만 적고, 대비 계산을 함께 적는다.
- 리포 밖에만 있는 자료(로그인이 필요한 링크, `file://` 같은 로컬 경로, 특정 AI 도구 전용 문서)를 근거로 삼는 것. 필요한 그림은 리포 안 파일로 넣는다(4절).

## 3. 디자인이 코드에 들어가는 흐름

```
디자이너: 라운드 초안 DR-NN (상태 초안)
   ↓ PO에게 전달
PO: 검토 → 채택이면 Orchestrator에게 저장·기록 지시
   ↓
Orchestrator: rounds/DR-NN 저장(상태 승인), DECISION.md에 DEC 기록(Status 승인, 승인자·일자)
   ↓
Planner: docs/tasks/Txx.md 지시서 — 라운드 파일을 범위로, 완료 조건에 "디자인 검토" 포함
   ↓
Generator: DESIGN.md + DR-NN을 읽고 구현
   ↓
Evaluator: 자동 검증(넘침·대비·e2e 등). 디자인 검토는 사람 몫이라 NOT TESTED로 남김
   ↓
PO(필요하면 디자이너와 함께): 라운드의 "디자인 검토 체크리스트"로 확인 → 결과를 Orchestrator가 PROGRESS.md 평가 기록에 남김
   ↓ 전체 PASS
Orchestrator: 작업 done → DESIGN.md를 구현된 값으로 갱신, 라운드 상태 적용됨, §0 인계 갱신
```

- 디자인 변경은 라운드 파일과 DEC 없이 `main`에 들어가지 않는다. 작업 루프 밖에서 만든 디자인 PR도 병합 전에 라운드 파일과 DEC를 갖춘다.
- `DESIGN.md`는 `main`에 **구현된 것만** 적는다. 제안·검토 중인 값은 라운드 파일에만 있다.

## 4. 라운드 쓰는 법

- 이름·상태·이미지 규칙: [rounds/README.md](rounds/README.md)
- 양식: [rounds/_TEMPLATE.md](rounds/_TEMPLATE.md). 모든 절을 채우고, 해당 없으면 "해당 없음"이라고 쓴다.
- 다음 라운드 번호는 `DESIGN.md` §0의 "다음 라운드 번호"를 쓴다.
- 지켜야 하는 제품 조건(라운드마다 확인):
  - 390px 세로 화면에서 본문 가로 넘침 0px. 글꼴 2 × 글자 크기 5(16~24px) × 줄 간격 4(1.4~2.0) = 40조합에서 잘림·겹침 없음(UI-003~005).
  - 글자 대비 4.5:1 이상, 테두리·초점·막대 같은 비글자 3:1 이상, 라이트·다크 모두(Q-UI-CONTRAST-1).
  - 상태(준비 중·완료·실패)는 색이 아니라 글자로 표시하고 선택한 언어로 보조기기에 알린다(Q-NF-A11Y-1).
  - 누르는 대상은 최소 44px. 모든 문구는 한국어·영어 두 벌(`frontend/src/i18n/ko.ts`·`en.ts`의 같은 키).
  - `prefers-reduced-motion: reduce`에서는 이동·확대 애니메이션을 없앤다.
  - 외부 CDN·외부 이미지·외부 LLM API를 쓰지 않는다. 글꼴과 아이콘은 앱에 포함한다.
  - 읽기 설정 다섯 가지(테마·언어·글꼴·크기·줄 간격)를 바꾸거나 원본을 왕복해도 같은 블록이 남고 추가 변환 0회(Q-UI-CACHE-1). 레이아웃 변경이 이것을 깨지 않는지 라운드에 적는다.

## 5. 인계 (라운드를 마칠 때)

라운드 파일의 "인계 메모" 절을 채우고, PO에게 `DESIGN.md` §0에 반영할 줄을 함께 넘긴다. §0은 다음 디자이너가 가장 먼저 읽는 곳이므로 아래를 항상 최신으로 둔다.

- 마지막으로 적용된 라운드와 진행 중인 라운드(상태 포함)
- 열린 디자인 질문(누가 답해야 하는지)
- 결정 대기 DEC
- 다음 라운드 번호

## 6. 디자인 검토 (완료 조건)

디자인 라운드를 구현하는 작업은 자동 검증 외에 **디자인 검토**를 완료 조건으로 가진다.

- 검토 기준: 해당 라운드 파일의 "디자인 검토 체크리스트".
- 검토 환경: 최소 390px 세로(브라우저), 라운드가 요구하면 실기기(예: iPhone Safari). 사용한 환경을 기록한다.
- 검토자: PO. 디자이너 의견은 참고 자료다.
- 기록: Orchestrator가 `docs/PROGRESS.md`의 해당 작업 평가 기록에 `디자인 검토: PASS|FAIL (검토자, 일자, 환경)`으로 남긴다. 기록이 없으면 NOT TESTED이고 작업은 `done`이 되지 않는다.
- FAIL이면 일반 재작업 루프(같은 작업, FAIL 항목만 수정)를 따른다.
~~~~

### 2.2 `docs/design/DESIGN.md`

아래는 `main` c81dfa4 기준 값이다. **PR #5가 병합된 뒤 적용하면** 블록 아래의 "PR #5 병합 시 바꿀 부분"을 반영한다.

~~~~markdown
# FlowReader 디자인 기준 (DESIGN.md)

- 이 문서는 `main`에 **구현된** 디자인만 적는다. 제안과 검토 중인 변경은 [rounds/](rounds/)에 있다.
- 값의 정본은 코드다: `frontend/src/styles.css`(색·치수·레이아웃), `frontend/src/settings/readingStyle.ts`(읽기 글꼴·크기·줄 간격), `frontend/src/ui/icons.tsx`(아이콘). 이 문서와 코드가 다르면 코드가 맞고, 이 문서를 고친다.
- 갱신 주체: 디자인 라운드 작업이 `done`이 된 직후 Orchestrator. 디자이너는 갱신할 내용을 라운드 파일로 넘긴다.
- 기준 커밋: c81dfa4 (갱신할 때마다 바꾼다)

## 0. 현재 상태와 인계

| 항목 | 내용 |
|---|---|
| 마지막 갱신 | 2026-12-11 · 디자인 문서 구조 도입(DEC-115) |
| 디자인 시스템 | 포커스 잉크(DEC-110): 흰 바탕·흑연색 글자·파란 강조 하나, IBM Plex Sans KR |
| 적용된 라운드 | [DR-01](rounds/DR-01-focus-ink-tokens.md) 색 토큰·글꼴·버튼 |
| 진행 중 라운드 | [DR-02](rounds/DR-02-bottom-toolbar-autohide.md) 하단 도구막대·자동 숨김 — PR #5 열림(DEC-113·114 승인), 가짜 파서 테스트만 통과, 실제 Docling 전체 e2e·실기기 미확인 |
| 다음 라운드 번호 | DR-03 |

**열린 디자인 질문**

| # | 질문 | 근거 | 답할 사람 |
|---|---|---|---|
| 1 | 채널에서 공유된 UI/UX 구현 가이드(포커스 잉크 2단계 · 안 C: 자동 숨김 크롬, 하단 독, 바텀 시트, 52px 머리글, 3단계 계획)를 DR-03 초안으로 리포에 저장할지. 원본 링크가 로컬 경로라 리포 안 파일로 옮겨야 한다. DR-02와 겹치는 부분 정리 필요 | 2026-12-11 채널 검토 | PO |
| 2 | 머리글의 테마·언어 세그먼트 버튼을 각각 하나의 메뉴로 줄일지 | [PRD-R2](../PRD-R2.md) "모바일 화면 정리 제안"(범위 미확정) | PO·의뢰자 |
| 3 | 문서 열기 카드의 세로 위치·정렬(긴 화면에서 아래 빈 공간) | PRD-R2 같은 절 | PO·의뢰자 |
| 4 | `QUALITY.md` Q-UI-DESIGN-1의 설명이 DEC-110 이전 팔레트(크림·청록·테라코타)를 적고 있다. 현재 디자인 기준으로 문구를 고칠지 | QUALITY.md, DEC-110 | PO |
| 5 | `styles.css`에 정의만 있고 쓰이지 않는 토큰 `--tint`, `--brand`, `--serif`를 정리할지(읽기 세리프는 `readingStyle.ts`의 스택을 쓴다) | styles.css | 다음 라운드 디자이너 |
| 6 | 대비 e2e(Q-UI-CONTRAST-1)를 실제 Docling PC에서 다시 돌려야 한다 | DEC-110 Impact | PO(개발 PC) |
| 7 | 디자인 검토 기준 기기: 390px 브라우저만인지, 360px·iPhone Safari 실기기까지인지 | DEC-038 | PO |

**결정 대기 DEC (디자인 관련):** DEC-115(이 구조 도입) 확인 대기 (사용자).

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
| `--muted` | 보조 글자(캡션·쪽 표시·안내) | `#596069` | `#a0a6ae` |
| `--border` | 장식 구분선(대비 요구 없음) | `#e2e4e7` | `#30343a` |
| `--border-strong` | 버튼·입력 테두리(비글자 3:1) | `#868c95` | `#6e747d` |
| `--accent` | 강조: 선택 테두리, 원본 버튼 글자, 아이콘, 대기 막대 | `#2b5fa6` | `#7fa9e8` |
| `--sel-bg` | 선택된 버튼·오류 상자 바탕 | `#e5edf8` | `#1d2a3d` |
| `--primary-bg` / `--primary-fg` | 주 버튼(파일 선택 등) | `#1b1d21` / `#ffffff` | `#e6e7e9` / `#121315` |
| `--brand-bg` / `--brand-fg` | 그림 출처 칩 | `#2b5fa6` / `#ffffff` | `#7fa9e8` / `#121315` |
| `--focus` | 초점 윤곽선 | `#2b5fa6` | `#7fa9e8` |
| `--panel` | 원본 보기 캔버스 패널 | `#eef0f3` | `#26292d` |
| `--shadow` | 떠 있는 요소 그림자 | `rgba(20, 22, 26, 0.12)` | `rgba(0, 0, 0, 0.5)` |
| `--art-page` / `--art-line` / `--art-accent` / `--art-bg` | 열기 화면 장식 삽화 | `#ffffff` / `#1b1d21` / `#2b5fa6` / `#eef0f3` | `#26292d` / `#e6e7e9` / `#7fa9e8` / `#26292d` |
| `--brand`, `--tint` | 정의만 있고 쓰이지 않음(§0 질문 5) | `#2b5fa6`, `#eef0f3` | `#7fa9e8`, `#26292d` |

- 원본 쪽 캔버스 바탕은 테마와 무관하게 `#fff`(원본 지면 색).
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

### 2.4 UI 글자 크기 (현재 쓰는 값)

정해진 단계(타입 스케일)는 없다 → **TBD**. 현재 쓰는 값: 12px(PR #5 도구막대), 13px(화면 라벨 `h2`, 머리글 설정 버튼, 쪽 원본 버튼, 선택 막대 안내), 14px(기본 버튼·패널·상태), 15px(넓은 버튼·열기 설명), 19px(브랜드 `h1`, 700), 26px(열기 화면 제목, 700).

### 2.5 모양·치수

| 항목 | 값 |
|---|---|
| 앱 최대 폭 | 640px, 좌우 안쪽 여백 8px (`.app`) |
| 고정 머리글 높이 `--top-h` | 92px |
| 카드 `main` | 모서리 12px, 안쪽 여백 16px 14px, 테두리·그림자 없음 |
| 버튼 | 최소 높이 44px, 모서리 8px, 테두리 1px `--border-strong` |
| 선택된 버튼 | 테두리 2px `--accent`, 바탕 `--sel-bg`, 굵기 600 |
| 알약 모양 | 모서리 999px(그림 출처 칩, 화면 이동 버튼, 읽기 설정 버튼) |
| 초점 | `outline: 3px solid var(--focus)`, `outline-offset: 2px` |
| 아이콘 | 20px(선택 막대 안 16px) |
| 간격 단계 | 정해진 단계 없음 → **TBD** (4·6·8·10·12·14·16px가 섞여 있다) |
| 그림자·높이 단계 | 정해진 단계 없음 → **TBD** |
| 쌓임 순서(z-index) | 머리글 `.app-top` 30 · 읽기 설정 버튼·패널 20 · 선택 막대 19 |
| 화면 폭 구간(breakpoint) | 없음. 390px 기준, 360px는 별도 기록(DEC-038) |

### 2.6 움직임

- 대기 막대: 1.4초 주기로 가로 이동. `prefers-reduced-motion: reduce`에서는 이동 없이 2초 주기 불투명도 변화(DEC-096).
- 그 밖의 전환 애니메이션: 없음.

## 3. 화면 구조

세 화면을 라우터 없이 메모리 상태로 전환한다(DEC-060). 모든 화면이 같은 머리글과 같은 알림 영역을 쓴다.

```
.app
├─ header.app-header
│   ├─ .app-top (고정, 92px): h1 책 아이콘 + FlowReader · .settings(테마 3개, 언어 2개 세그먼트)
│   └─ nav.nav (화면 이동 3개: 문서 열기 · 한 열 읽기 · 원본 보기, 본문과 함께 스크롤)
├─ main[data-testid=screen-*] (카드)
└─ .live (role=status, 알림 영역 하나)
```

| 화면 | 구성 (위에서 아래) | 관련 DEC |
|---|---|---|
| 1. 문서 열기 | 큰 제목(26px) · 장식 삽화 패널 · 설명 · 파일 선택 주 버튼 · 준비/오류 표시 · 업로드 삭제 안내(14px) | DEC-064·088·089·105·108 |
| 2. 한 열 읽기 | 문서 머리줄(책 아이콘·파일 이름·총 쪽수) · 쪽마다 쪽 머리줄(쪽 표시 + "원본 N쪽 보기") · 제목·문단·그림(+출처 칩)·캡션 · 구간 패널(준비 범위·읽은 위치·다음 구간·구간 이동·대기 표시 자리 48px) · 북마크 목록 · 하단 고정 "읽기 설정" 버튼(오른쪽 아래)과 패널 · 본문 선택 시 하단 선택 막대 | DEC-062·070·077~085·091·092·097~102 |
| 3. 원본 보기 | 도구줄(읽기로 돌아가기 · `<` `>` 쪽 이동) · 확대 · 회색 패널 안 흰 쪽 캔버스 | DEC-065·066·068·076 |

시안(PRD §8, 원본 11쪽) 대비 생략한 요소는 [SPEC.md §11.1](../SPEC.md#111-prd-시안-대비-의도적으로-생략한-요소)을 따른다.

## 4. 컴포넌트

| 컴포넌트 | 위치 | 비고 |
|---|---|---|
| 아이콘 `BookIcon` `FileIcon` `ArrowIcon` `RibbonIcon` `BookArt` | `frontend/src/ui/icons.tsx` | 장식은 `aria-hidden` |
| 대기 표시 `PreparingIndicator` | `frontend/src/reader/` | 글자 + 막대(`aria-hidden`), 퍼센트 없음 |
| 선택 북마크 막대 `SelectionBar` | `frontend/src/bookmarks/` | 하단 고정, 선택과 겹치면 위로 |
| 읽기 설정 `ReadingSettings` | `frontend/src/settings/` | 하단 버튼 + 패널 |

## 5. 변경 이력

| 일자 | 라운드·DEC | 내용 |
|---|---|---|
| 2026-12-11 | DEC-115 | 이 문서 신설. c81dfa4 기준 값 기록 |
| 2026-12-10 | DR-01 · DEC-110 | 포커스 잉크 1단계: 색 토큰·글꼴·버튼 |
~~~~

**PR #5 병합 시 바꿀 부분** (병합된 `main`에 적용할 때만. 값은 반드시 병합된 `styles.css`에서 다시 읽어 맞춘다)

1. §0 "적용된 라운드"에 DR-02를 추가하고 "진행 중 라운드"는 `없음`으로 바꾼다. DR-02 줄에 "실제 Docling 전체 e2e·실기기 확인 남음"을 남긴다.
2. §2.1 표 끝에 추가:
   `| --glass-bg / --glass-surface | 자동 숨김 머리글·도구막대 반투명 면(흐림 지원 브라우저만) | rgba(247, 247, 245, 0.85) / rgba(255, 255, 255, 0.85) | rgba(18, 19, 21, 0.85) / rgba(28, 30, 33, 0.85) |`
3. §2.5 쌓임 순서를 `머리글 30 · 읽기 설정 버튼 26 · 하단 도구막대 25 · 읽기 설정 패널 20 · 선택 막대 19`로, 화면 아래 여백 `.app` 96px·`reader-pane` 160px을 추가한다.
4. §2.6에 "머리글·도구막대 자동 숨김: 0.2초 `transform` 전환, reduced-motion에서는 전환 없음(DEC-114)"을 추가한다.
5. §3 트리에서 `nav.nav`를 "하단 고정 도구막대(화면 이동 3개 + 읽기 설정 버튼), 한 열 읽기에서 아래로 스크롤하면 머리글과 함께 숨김"으로 바꾸고, 화면 2의 "하단 고정 읽기 설정 버튼"을 "도구막대 오른쪽 읽기 설정 버튼(92px)"으로 바꾼다. 관련 DEC에 113·114를 더한다.
6. §5 변경 이력에 `| 2026-12-10 | DR-02 · DEC-113·114 | 하단 도구막대, 머리글·도구막대 자동 숨김과 유리 효과 |`를 DR-01 줄 위에 추가한다.
7. 2.6절 DR-02 파일의 상태를 `적용됨 (PR #5, 2026-12-10 병합 기준 날짜로 고침)`으로 바꾼다.

### 2.3 `docs/design/rounds/README.md`

~~~~markdown
# 디자인 라운드

디자이너가 한 번에 넘기는 디자인 명세 하나가 라운드 하나다. 라운드 파일은 제안과 그 결정 과정을 남기고, 구현이 끝나면 결과는 [../DESIGN.md](../DESIGN.md)에 옮겨진다.

## 이름

`DR-NN-짧은-영문-슬러그.md` (예: `DR-03-header-menus.md`)

- `DR`은 Design Round. `NN`은 두 자리 번호로, 결번 없이 이어 붙이고 재사용하지 않는다. 다음 번호는 `DESIGN.md` §0에 있다.
- `D-0nn`(옛 DEC 번호), `PRD-R2`(PRD 2차)와 헷갈리지 않도록 반드시 `DR-` 접두를 쓴다.
- 양식은 [_TEMPLATE.md](_TEMPLATE.md).

## 상태 값

파일 맨 위 메타 표의 `상태` 칸에 하나만 쓴다.

| 상태 | 뜻 | 바꾸는 사람 |
|---|---|---|
| 초안 | 디자이너가 작성 중이거나 PO에게 넘긴 직후 | 디자이너 |
| 검토 중 | PO가 리포에 저장하고 검토 중 | Orchestrator(PO 지시) |
| 승인 (DEC-nnn) | PO가 채택, DEC 기록됨 | Orchestrator |
| 적용 중 (Txx) | 작업 지시서가 만들어져 구현 중 | Orchestrator |
| 적용됨 (Txx 또는 PR) | 작업 `done`, `DESIGN.md` 갱신됨 | Orchestrator |
| 보류 / 폐기 | 채택하지 않음. 이유를 "결정 기록" 절에 적는다 | Orchestrator(PO 지시) |

## 그림과 링크

- 시안 그림은 `rounds/assets/DR-NN-설명.png`(또는 `.svg`)로 리포에 넣고 상대 경로로 링크한다.
- `file://` 같은 로컬 경로, 로그인이 필요한 링크, 특정 AI 도구 전용 문서 링크를 근거로 쓰지 않는다. 외부 도구(Figma 등)에서 만들었다면 그림을 내보내 함께 넣고, 외부 링크는 참고로만 적는다.
- 그림만으로 값을 전달하지 않는다. 색·px·문구는 반드시 표로도 적는다.

## 라운드 목록

| 번호 | 제목 | 상태 | DEC |
|---|---|---|---|
| [DR-01](DR-01-focus-ink-tokens.md) | 포커스 잉크 1단계: 색 토큰·글꼴·버튼 | 적용됨 (PR #2) | DEC-110 |
| [DR-02](DR-02-bottom-toolbar-autohide.md) | 포커스 잉크 2단계: 하단 도구막대·자동 숨김 | 승인 (DEC-113·114), PR #5 열림 | DEC-113·114 |
~~~~

(PR #5가 병합된 뒤 적용하면 DR-02 줄의 상태를 `적용됨 (PR #5)`로 쓴다.)

### 2.4 `docs/design/rounds/_TEMPLATE.md`

~~~~markdown
# DR-NN · 제목

| 항목 | 내용 |
|---|---|
| 상태 | 초안 |
| 작성자 | 이름 또는 도구(예: 사람 디자이너, AI 디자이너 이름) |
| 작성일 | YYYY-MM-DD |
| 기준 커밋 | 읽은 `main` 커밋 해시 |
| 관련 요구사항 | PRD ID(예: UI-001, FR-002), PRD-R2 항목 |
| 관련 DEC | 바꾸거나 기대는 DEC-nnn |
| 관련 검증 ID | QUALITY.md ID(예: Q-UI-CONTRAST-1) |

## 1. 목표

한두 문장. 무엇이 왜 문제이고(근거: 사용자 피드백·관찰·PRD 조항), 이 라운드가 끝나면 무엇이 달라지는지.

## 2. 범위 / 범위 밖

- 범위: 화면·컴포넌트 단위로 나열
- 범위 밖: 일부러 건드리지 않는 것(특히 동작·API·읽기 설정 변수)
- 새 기능 여부: 없음 / 있음(있으면 11절 DEC 초안 필수)

## 3. 토큰 변경

변경이 없으면 "해당 없음". 새 토큰은 이름 규칙 `--역할` 소문자·하이픈.

| 토큰 | 라이트 현재 → 제안 | 다크 현재 → 제안 | 쓰는 곳 | 대비(대상 배경, 비) |
|---|---|---|---|---|
| | | | | |

## 4. 레이아웃

화면별로 위에서 아래 순서, 치수는 px, 기준 폭 390px. 360px에서 달라지는 점도 적는다.

| 화면 | 요소 | 현재 | 제안 | 치수·위치 |
|---|---|---|---|---|
| | | | | |

## 5. 인터랙션

| 요소 | 트리거 | 동작 | 임계값·시간 | reduced-motion |
|---|---|---|---|---|
| | | | | |

## 6. 접근성

- 대비(3절 표 참조), 누르는 대상 44px, 초점 표시, 키보드 순서
- 역할·이름(`aria-*`, `role`) 변경 여부와 이유
- 상태 알림(알림 영역 하나 원칙, 선택 언어)
- 읽기 설정 40조합에서 넘침·잘림·겹침이 생길 수 있는 곳

## 7. 문구 (ko / en)

새 문구나 바뀐 문구만. 키는 `frontend/src/i18n/ko.ts`·`en.ts`의 키.

| 키 | ko | en | 비고 |
|---|---|---|---|
| | | | |

## 8. 파일별 변경 범위

구현 담당이 그대로 지시서로 옮길 수 있게 쓴다.

| 파일 | 변경 | 담당(OpenCode) |
|---|---|---|
| `frontend/src/styles.css` | | generator-frontend |
| | | |

바꾸지 않는 파일: (예: `backend/`, `PRD.md`, 보호 대상)

## 9. 테스트 영향

| 구분 | 내용 |
|---|---|
| 기존 테스트 같은 의미 수정(DEC-095) | 파일·단언·이유 |
| 새 자동 검증 | 무엇을 어떤 값으로 단언할지 |
| 관련 QUALITY ID | |
| 실제 파서·실기기가 필요한 확인 | |

## 10. 디자인 검토 체크리스트

PO가 구현 결과를 보고 PASS/FAIL을 고르는 항목. 하나씩 관찰 가능한 문장으로 쓴다.

- [ ] (예) 390px 라이트·다크에서 머리글 높이가 52px 이하다
- [ ] 
- 검토 환경: 390px 브라우저 / 360px / 실기기(기종·브라우저)

## 11. DEC 초안

`docs/DECISION.md` 0절 형식. Orchestrator가 번호를 붙여 옮긴다.

- **Related Requirement**:
- **Issue**:
- **Options**:
- **Decision**:
- **Reason**:
- **Impact**:
- **Status**: 확인 대기 (사용자)

## 12. 열린 질문

| # | 질문 | 답할 사람 |
|---|---|---|
| | | |

## 13. 결정 기록

PO 결정과 날짜, 보류·폐기 이유. (Orchestrator가 채운다)

## 14. 인계 메모

다음 디자이너가 알아야 할 것: 남은 일, 미확인 환경, `DESIGN.md` §0에 반영할 줄.
~~~~

### 2.5 `docs/design/rounds/DR-01-focus-ink-tokens.md`

리포 기록(DEC-110, SPEC §11)만으로 정리한 과거 라운드다. 새 내용을 지어내지 않는다.

~~~~markdown
# DR-01 · 포커스 잉크 1단계: 색 토큰·글꼴·버튼

| 항목 | 내용 |
|---|---|
| 상태 | 적용됨 (PR #2) |
| 작성자 | 과거 기록 정리(원 작업: 외부 Claude 프로젝트 스레드) |
| 작성일 | 2026-12-10 (정리 2026-12-11) |
| 기준 커밋 | PR #2 병합 시점 |
| 관련 요구사항 | UI-001, UI-003, FR-002 |
| 관련 DEC | DEC-110 (DEC-086·089 대체) |
| 관련 검증 ID | Q-UI-CONTRAST-1, Q-UI-DESIGN-1 |

> 이 라운드는 디자인 라운드 구조가 생기기 전에 진행됐다. 내용은 DECISION.md DEC-110 요약이며, 작업 루프(PLAN·PROGRESS) 밖에서 PR #2로 들어갔다.

## 1. 목표

인수 후 사용자가 화면이 단조롭다고 했다(모든 조작이 같은 무게의 테두리 버튼, 제목·본문 강약 없음, 그림 출처 버튼이 그림보다 눈에 띔). 시안 3종(A 에디토리얼 페이퍼, B 포커스 잉크, C 스터디 노트) 중 B를 1단계로 적용한다.

## 2. 범위 / 범위 밖

- 범위: 색 토큰(라이트·다크), UI 글꼴과 읽기 산세리프, 본문 카드 테두리·그림자 제거, 그림 출처 버튼을 옅은 보조 칩으로.
- 범위 밖: 레이아웃(하단 도구막대 등) → DR-02. 세리프 읽기 글꼴은 기기 글꼴 유지.

## 3. 토큰 변경

결과 값은 [DESIGN.md §2.1](../DESIGN.md#21-색-stylescss-root--roottheme-dark). 핵심: 바탕 `#f7f7f5`/면 `#ffffff`/글자 `#1b1d21`/강조 `#2b5fa6`(다크 `#121315`/`#1c1e21`/`#e6e7e9`/`#7fa9e8`). 비글자 3:1을 위해 `--border-strong` 신설. 글꼴 IBM Plex Sans KR 400·600·700 앱 포함.

## 4~8. 레이아웃·인터랙션·접근성·문구·파일

레이아웃·인터랙션·문구 변경 없음. 파일: `frontend/src/styles.css`, `frontend/src/main.tsx`(글꼴 import), `frontend/src/settings/readingStyle.ts`(산세리프 스택), `frontend/package.json`.

## 9. 테스트 영향

e2e 읽기 글꼴 스택 상수(`test_t11_reading_settings.py`, `test_t12_integration.py`)를 같은 의미로 수정(DEC-095). 대비 e2e(Q-UI-CONTRAST-1)는 실제 Docling PC에서 다시 돌려야 한다.

## 10. 디자인 검토 체크리스트

기록 없음(라운드 구조 도입 전).

## 11. DEC

DEC-110 (승인, 사용자, 2026-12-10, 시안 B 선택).

## 12. 열린 질문

- `QUALITY.md` Q-UI-DESIGN-1 설명이 이전 팔레트 문구로 남아 있다(DESIGN.md §0 질문 4).
- 대비 e2e 재실행(DESIGN.md §0 질문 6).

## 13. 결정 기록

2026-12-10 사용자가 시안 B 선택.

## 14. 인계 메모

레이아웃은 DR-02에서 다룬다.
~~~~

### 2.6 `docs/design/rounds/DR-02-bottom-toolbar-autohide.md`

~~~~markdown
# DR-02 · 포커스 잉크 2단계: 하단 도구막대·머리글 자동 숨김

| 항목 | 내용 |
|---|---|
| 상태 | 승인 (DEC-113·114), PR #5 열림 |
| 작성자 | 과거 기록 정리(원 작업: 외부 Claude 프로젝트 스레드) |
| 작성일 | 2026-12-10 (정리 2026-12-11) |
| 기준 커밋 | PR #5 브랜치 `claude/project-thread-pol9qi` |
| 관련 요구사항 | UI-001, UI-002, FR-002, FR-004 |
| 관련 DEC | DEC-113, DEC-114 (DEC-087 대체), DEC-110 |
| 관련 검증 ID | Q-UI-STICKY-1, Q-UI-CONTRAST-1 |

> 디자인 라운드 구조가 생기기 전에 진행됐다. 내용은 PR #5의 DEC-113·114 요약이며 작업 루프 밖에서 만들어졌다.

## 1. 목표

화면 이동 메뉴가 머리글 아래에 있어 한 손으로 누르기 어렵고, 머리글(92px)과 떠 있는 조작이 세로 화면의 읽기 영역을 차지한다. 조작을 화면 아래 도구막대 하나로 모으고, 읽는 동안에는 숨긴다.

## 2. 범위 / 범위 밖

- 범위: 화면 이동 3개 + 읽기 설정 버튼을 하단 고정 도구막대로(DEC-113). 한 열 읽기에서 아래로 스크롤하면 머리글·도구막대·읽기 설정 버튼 숨김, 위로 올리면 복귀, 두 막대 85% 불투명 + 흐림(DEC-114).
- 범위 밖: 문서 열기·원본 보기 화면의 자동 숨김, 머리글 메뉴 정리(PRD-R2 제안).

## 3. 토큰 변경

`--glass-bg`, `--glass-surface` 추가(라이트 `rgba(247, 247, 245, 0.85)` / `rgba(255, 255, 255, 0.85)`, 다크 `rgba(18, 19, 21, 0.85)` / `rgba(28, 30, 33, 0.85)`). 흐림을 못 쓰는 브라우저는 불투명 면.

## 4. 레이아웃

도구막대: 하단 12px, 폭 `calc(100% - 24px)` 최대 616px, 모서리 16px, 버튼 최소 높이 52px·글자 12px·아이콘 위 글자 아래. 선택 막대와 읽기 설정 패널은 하단 84px로 올림. 본문 아래 여백 `reader-pane` 160px, `.app` 96px.

## 5. 인터랙션

| 요소 | 트리거 | 동작 | 임계값 | reduced-motion |
|---|---|---|---|---|
| 머리글·도구막대 | 사용자 스크롤 아래로 | 숨김 | 24px 이상 연속 | 전환 없이 즉시 |
| 같음 | 위로 / 맨 위·맨 끝 | 보임 | 12px 이상 / 80px 안 | 같음 |
| 같음 | 프로그램 스크롤(원본 복귀·북마크·구간 이동), 메뉴 포커스, 패널·선택 막대 열림 | 항상 보임 | — | — |

## 6. 접근성

반투명 배경 위 대비는 기존 대비 e2e가 배경 합성으로 계산. 키보드 포커스가 메뉴에 오면 항상 보임.

## 7. 문구

새 문구 없음(아이콘 추가).

## 8. 파일

`frontend/src/app/AppShell.tsx`, `frontend/src/app/useAutoHideChrome.ts`(+테스트), `frontend/src/settings/ReadingSettings.tsx`, `frontend/src/styles.css`, `frontend/src/ui/icons.tsx`.

## 9. 테스트 영향

`e2e/test_t14_design.py`(nav 고정 단언), `e2e/test_t16_selection_bookmark.py`(막대 위치 64→84px, 스크롤 여유 120→140px) 같은 의미 수정(DEC-095). 새 `e2e/test_dec114_autohide.py`. 가짜 파서로만 통과했고 실제 Docling 전체 e2e는 아직이다.

## 10. 디자인 검토 체크리스트

기록 없음(라운드 구조 도입 전). 남은 확인: iPhone Safari 관성 스크롤·주소창 접힘과 자동 숨김의 상호작용.

## 11. DEC

DEC-113 (승인, 사용자, 2026-12-10, "도구막대까지 적용"), DEC-114 (승인, 사용자, 2026-12-10, "스크롤 방향으로 숨김").

## 12. 열린 질문

- 채널에서 공유된 UI/UX 구현 가이드(52px 머리글·바텀 시트 등)와 겹치는 부분 정리(DESIGN.md §0 질문 1).

## 13. 결정 기록

2026-12-10 사용자 선택. PR #5 병합은 PO 결정 대기.

## 14. 인계 메모

PR #5 병합 뒤 `DESIGN.md`에 도구막대·자동 숨김·유리 토큰을 반영하고 이 파일 상태를 `적용됨 (PR #5)`로 바꾼다. 실제 Docling PC 전체 e2e와 실기기 확인이 남았다.
~~~~

(PR #5가 병합된 뒤 적용하면 메타 표 `상태`를 `적용됨 (PR #5)`로, 13절 끝 문장을 `PR #5 병합(YYYY-MM-DD).`로 쓴다. 날짜는 `gh api repos/yk-david/flowreader/pulls/5 --jq .merged_at`으로 확인한다.)

---

## 3. 기존 파일 수정

각 항목은 **찾을 문자열 → 바꿀 내용**이다. 찾을 문자열이 정확히 한 번 나오지 않으면 멈추고 사용자에게 보고한다.

### 3.1 `CLAUDE.md`

**(1) Architecture (docs) 표에 한 줄 추가.** `| docs/DECISION.md` 줄 바로 아래에:

~~~~markdown
| `docs/design/` | 디자인 기준과 라운드. [`DESIGN.md`](docs/design/DESIGN.md)는 `main`에 구현된 디자인의 단일 기준, `rounds/DR-NN-*.md`는 디자이너가 넘긴 라운드 명세. 외부 디자이너 진입점은 [`docs/design/README.md`](docs/design/README.md) |
~~~~

**(2) Planner 호출 조건에 한 항목 추가.** `- 사용자가 새 방향을 지시했을 때` 줄 바로 아래에:

~~~~markdown
- 승인된 디자인 라운드(`docs/design/rounds/DR-NN-*.md`, 상태 `승인`)를 구현할 때. 지시서는 라운드 파일을 범위로 삼고, 라운드의 "디자인 검토 체크리스트"를 완료 조건 "디자인 검토"로 옮긴다
~~~~

**(3) 워크플로우 2번(Generator)에 문장 추가.** `Planner 지시서(\`docs/tasks/<ID>.md\`)가 있으면 그 범위를 따른다.` 바로 뒤(같은 줄)에:

~~~~markdown
 화면 모양(CSS·마크업·아이콘·문구)을 바꾸는 작업이면 `docs/design/DESIGN.md`와 지시서가 가리키는 라운드 파일도 읽는다. 두 문서에 없는 디자인 값을 새로 정하지 않는다.
~~~~

**(4) 워크플로우 5번에 디자인 검토 규칙 추가.** `5. **PASS 이후에만**`으로 시작하는 항목의 마지막 문장 뒤(같은 항목 안, 다음 줄)에 들여쓴 하위 항목으로:

~~~~markdown
   - **디자인 검토**: 디자인 라운드를 구현한 작업은 완료 조건에 "디자인 검토"가 있다. 사람(PO)이 라운드의 체크리스트로 확인하는 항목이라 Evaluator는 NOT TESTED로 남긴다. PO가 결과를 알려 주면 Orchestrator가 `PROGRESS.md` 평가 기록에 `디자인 검토: PASS|FAIL (검토자, 일자, 환경)`을 적는다. PASS 기록 전에는 `done`이 아니다. FAIL이면 4번 재작업 루프를 따른다.
   - **디자인 문서 갱신**: 디자인 라운드 작업을 `done`으로 바꾼 직후 Orchestrator가 `docs/design/DESIGN.md`(구현된 값, §0 현재 상태와 인계, 변경 이력)와 라운드 파일의 상태(`적용됨 (Txx)`)를 갱신한다.
~~~~

**(5) 문서 규칙 끝에 문장 추가.** `**문서 규칙**:`으로 시작하는 문단 끝(`... T12에서만 돌린다.` 뒤)에:

~~~~markdown
 디자인 변경은 라운드 파일과 DEC 없이 코드에 넣지 않는다(작업 루프 밖 PR 포함). `docs/design/DESIGN.md`에는 `main`에 구현된 값만 쓰고, 제안 값은 라운드 파일에만 둔다.
~~~~

### 3.2 `.claude/agents/planner.md`

**(1) "먼저 읽을 것" 6번 아래에 추가:**

~~~~markdown
7. 디자인 라운드를 구현하는 작업이면 `docs/design/DESIGN.md`와 해당 `docs/design/rounds/DR-NN-*.md`
~~~~

**(2) "작업 지시서 작성" 형식 목록에서 `- 알려진 위험과 미확정 결정(\`DECISION.md\` ID)` 줄 바로 아래에 추가:**

~~~~markdown
   - 디자인 라운드(해당할 때): 라운드 번호와 경로. 라운드의 "파일별 변경 범위"·"테스트 영향"을 범위와 완료 조건으로 옮기고, "디자인 검토 체크리스트"를 완료 조건 `디자인 검토(사람 확인, PO)`로 그대로 넣는다. 라운드에 없는 디자인 값은 지시서에 새로 만들지 않고 Orchestrator에게 보고한다
~~~~

### 3.3 `.claude/agents/generator.md`

**"시작 전 확인" 2번 끝(`없는 것은 문제가 아니다.` 뒤, 같은 줄)에 추가:**

~~~~markdown
 화면 모양을 바꾸는 작업이면 `docs/design/DESIGN.md`와 지시서가 가리키는 라운드 파일을 읽는다. 둘에 없는 색·치수·문구가 필요하면 임의로 정하지 말고 멈추고 보고한다.
~~~~

### 3.4 `.claude/agents/evaluator.md`

**"수행하는 검증" 목록의 마지막 항목(`- **테스트 계층**: ...`) 아래에 추가:**

~~~~markdown
- **디자인 검토(사람 확인)**: 완료 조건에 "디자인 검토"가 있으면 판정하지 않고 `NOT TESTED (사람 확인: PO 디자인 검토)`로 기록한다. 대신 라운드 파일의 "디자인 검토 체크리스트" 중 자동으로 잴 수 있는 항목(치수·대비·넘침)은 일반 검증으로 판정하고 근거를 남긴다.
~~~~

### 3.5 `opencode.jsonc`

Orchestrator `permissions`에서 다음 줄을 찾는다.

```
        { "action": "edit", "resource": "CLAUDE.md", "effect": "allow" },
```

바로 아래에 두 줄 추가:

```
        { "action": "edit", "resource": "docs/design/*.md", "effect": "allow" },
        { "action": "edit", "resource": "docs/design/rounds/*.md", "effect": "allow" },
```

Planner·Generator·Evaluator 권한은 바꾸지 않는다(Planner는 이미 모든 파일을 읽을 수 있다). Orchestrator `system` 문자열도 바꾸지 않는다(CLAUDE.md Harness를 따르라고 이미 적혀 있다).

### 3.6 `docs/DECISION.md`

번호는 0절 규칙을 따른다(여기서는 DEC-115). 네 곳을 고친다.

**(1) 1절 목록 표 마지막 행(현재 `| DEC-112 |` 또는 PR #5 병합 후 `| DEC-114 |`) 바로 아래에:**

~~~~markdown
| DEC-115 | 디자인 문서 구조 도입: `docs/design/`(DESIGN.md·rounds), 디자인 라운드 흐름과 사람 디자인 검토 완료 조건 | 문서·개발 운영(제품 PRD 외), DEC-110·111·113·114 | 확인 대기 (사용자) |
~~~~

**(2) 2절 마지막 DEC 본문 바로 아래(`---`와 `## 부록 A` 앞)에:**

~~~~markdown
### DEC-115 · 디자인 문서 구조 도입 (`docs/design/`, 디자인 라운드, 사람 디자인 검토)
- **Related Requirement**: 문서·개발 운영(제품 PRD 외), `CLAUDE.md` Harness, DEC-110(포커스 잉크 1단계)·DEC-111(사람 확인 대기)·DEC-113·114(2단계)
- **Issue**: 디자인 결정이 DECISION.md 본문, PR 설명, 리포 밖 문서에 흩어져 있어 새 디자이너나 새 에이전트 세션이 현재 디자인 기준을 한 곳에서 확인할 수 없다. DEC-110·113·114는 작업 루프(PLAN·PROGRESS) 밖 PR로 들어갔고 실제 파서·실기기 확인 없이 남았다.
- **Options**: ① 현행 유지(DECISION.md와 PR 설명만) ② `docs/design/`에 현재 기준 문서(DESIGN.md)와 라운드별 명세(rounds/)를 두고, 디자인 변경을 라운드 → DEC → Planner 지시서 → Generator → Evaluator로 넣으며 사람 디자인 검토를 완료 조건으로 둔다 ③ 리포 밖 문서 도구(Notion 등)에 디자인 기준을 둔다
- **Decision**: ②를 제안한다. `docs/design/README.md`(외부 디자이너 진입점), `DESIGN.md`(구현된 값만, §0 현재 상태와 인계), `rounds/`(DR-NN 명세, 양식·상태 값)를 만들고 과거 라운드 DR-01(DEC-110)·DR-02(DEC-113·114)를 기록만으로 정리한다. `CLAUDE.md`·`.claude/agents/`·`opencode.jsonc`에 라운드를 읽고, 디자인 검토를 NOT TESTED(사람 확인)로 두고, `done` 직후 DESIGN.md를 갱신하는 규칙을 넣는다. AGENTS.md는 만들지 않는다(OpenCode가 CLAUDE.md를 읽는 경로 유지).
- **Reason**: 기준 문서가 리포 안 한 곳에 있어야 모든 에이전트와 디자이너가 같은 버전을 본다. 디자인 변경도 제품 작업과 같은 검증·기록 흐름을 거치게 해 루프 밖 변경을 줄인다. 리포 밖 문서는 도구에 따라 읽을 수 없고 버전이 갈린다.
- **Impact**: 문서와 에이전트 지침·권한만 바뀐다. 제품 코드·테스트·PRD·보호 대상·`scripts/init_check.py`는 그대로다. 디자인 라운드를 구현하는 작업은 PO의 디자인 검토 기록 전에는 `done`이 되지 않는다. DESIGN.md 값이 코드와 어긋날 수 있으므로 라운드 작업 `done`마다 Orchestrator가 갱신한다.
- **Status**: 확인 대기 (사용자)
~~~~

**(3) 부록 B 표에서 `| DEC-112 |` 행(또는 마지막 DEC 행) 바로 아래, `| DEC-003/005/006/008/009/019 |` 행 위에:**

~~~~markdown
| DEC-115 | PRD 작성자 확인 대상 아님(문서·개발 운영) | `docs/design/` 디자인 기준·라운드 구조와 사람 디자인 검토 완료 조건 도입 제안 | |
~~~~

**(4) 변경 로그 맨 위(첫 `- 2026-12-` 줄 위)에:**

~~~~markdown
- 2026-12-11: DEC-115 추가(디자인 문서 구조 도입 제안, `docs/design/`).
~~~~

사용자가 승인하면 Orchestrator가 목록 표와 본문의 Status를 `승인 (사용자, YYYY-MM-DD)`로, 부록 B 답변 칸을 `사용자 승인(YYYY-MM-DD)`로 바꾼다. 이 명세를 적용하는 시점에는 승인으로 쓰지 않는다.

### 3.7 `README.md`

"## 관련 문서" 목록의 `- [의사결정 기록](docs/DECISION.md) — ...` 줄 바로 아래에:

~~~~markdown
- [디자인 기준과 라운드](docs/design/README.md) — 현재 디자인 토큰·화면 구조, 외부 디자이너 작업 방법
~~~~

---

## 4. 디자인 검토가 완료 조건에 들어가는 방식 (요약)

| 단계 | 누가 | 무엇을 |
|---|---|---|
| 지시서 | Planner | 라운드의 체크리스트를 완료 조건 `디자인 검토(사람 확인, PO)`로 옮김 |
| 평가 | Evaluator | 자동으로 잴 수 있는 항목은 판정, 사람 검토는 `NOT TESTED (사람 확인)` |
| 검토 | PO | 390px(필요하면 실기기)에서 체크리스트 확인, 결과를 Orchestrator에 전달 |
| 기록 | Orchestrator | `PROGRESS.md` 평가 기록에 `디자인 검토: PASS|FAIL (검토자, 일자, 환경)` |
| 완료 | Orchestrator | 전체 PASS일 때만 `done` → DESIGN.md·라운드 상태 갱신 |

기존 규칙(NOT TESTED가 하나라도 있으면 `done` 아님)을 그대로 쓰므로 새 상태 값이 필요 없다. DEC-111의 "같은 WIP에서 사람 확인 대기"(T18에서 도입 예정)가 들어오면 디자인 검토 대기도 그 방식으로 표시한다.

---

## 5. 적용 후 검증

모두 저장소 루트에서 실행한다. Windows는 `backend/.venv/Scripts/python.exe`, macOS는 `backend/.venv/bin/python`.

1. **바뀐 파일 범위.** `git diff --stat main` 결과가 1절 표의 13개 경로만 포함한다. `frontend/`, `backend/`, `e2e/`, `scripts/`, `PRD.md`, `docs/PRD.pdf`, `samples/`, `spike/`가 없어야 한다.
2. **DECISION 형식.** `python scripts/init_check.py`에서 다음이 OK다: "DECISION 7개 필드(+ID) 누락: 없음", "Status 값 모두 유효", "목록 표 ↔ 본문 일치". PR #5 병합 후 적용이면 "예상 밖의 결번" WARN이 없어야 한다. 그 밖의 항목 결과는 적용 전과 같아야 한다(적용 전에 한 번 돌려 비교).
3. **opencode.jsonc 구문.** OpenCode를 새로 열었을 때 설정 오류가 없고 기본 에이전트가 `orchestrator`다. 또는 주석을 지운 뒤 JSON으로 읽히는지 확인한다.
4. **문서 링크와 금지 경로.** 링크 대상이 `file:`인 것이 없고, 상대 링크가 모두 실제 파일을 가리키고, `styles.css`의 색 값이 모두 DESIGN.md에 있는지 본다. 아래 스크립트가 `OK`만 출력한다(리포에 파일로 추가하지 말고 임시로 실행).

```python
import pathlib, re, sys
root = pathlib.Path(".")
bad = []
for p in list(root.glob("docs/design/**/*.md")):
    t = p.read_text(encoding="utf-8")
    if re.search(r"\]\(\s*file:", t): bad.append(f"{p}: file: 링크")
    for link in re.findall(r"\]\(([^)#\s]+)", t):
        if link.startswith(("http://", "https://")): continue
        if not (p.parent / link).resolve().exists(): bad.append(f"{p}: 깨진 링크 {link}")
css = (root / "frontend/src/styles.css").read_text(encoding="utf-8")
design = (root / "docs/design/DESIGN.md").read_text(encoding="utf-8")
for name, val in re.findall(r"(--[a-z-]+):\s*([^;]+);", css):
    val = val.strip()
    if name in ("--top-h",): continue
    if val.startswith(("#", "rgba")) and val not in design: bad.append(f"DESIGN.md에 {name} 값 {val} 없음")
print("\n".join(bad) if bad else "OK")
sys.exit(1 if bad else 0)
```

이 스크립트는 c81dfa4 복사본에 2절 파일을 만든 상태로 미리 돌려 `OK`를 확인했다. 3절의 찾을 문자열도 모두 현재 파일에서 정확히 한 번 나오는 것을 확인했다.

5. **처음 보는 디자이너 시험(사람이 1회).** 이 리포를 처음 여는 다른 AI 도구(또는 새 세션)에 `docs/design/README.md`만 알려 주고 "현재 디자인 상태, 진행 중 라운드, 다음 라운드 번호, 새 라운드를 쓰는 방법을 알려 줘"라고 묻는다. 답이 DESIGN.md §0(진행 중 DR-02 또는 없음, 다음 DR-03)과 rounds/README.md 규칙과 맞으면 통과다.

---

## 6. PR 설명 초안

제목: `docs: 디자인 기준 문서와 디자인 라운드 구조 도입 (DEC-115)`

```
Before: 디자인 결정이 DECISION.md 본문과 PR 설명에 흩어져 있고, 새 디자이너나 새 에이전트 세션이 현재 디자인 기준을 한 곳에서 볼 수 없었다. 디자인 변경(PR #2, #5)은 작업 루프 밖에서 들어왔다.

After: docs/design/에 외부 디자이너 진입점(README.md), 구현된 디자인의 단일 기준(DESIGN.md, 현재 상태와 인계 포함), 라운드 명세 양식과 과거 라운드 DR-01·DR-02가 생긴다. 에이전트 지침은 디자인 작업 때 이 문서를 읽고, 디자인 라운드 작업은 PO의 디자인 검토 기록 전에는 done이 되지 않는다.

How: 문서와 에이전트 지침·권한만 바꿨다(CLAUDE.md, .claude/agents/, opencode.jsonc, DECISION.md DEC-115, README.md). 제품 코드·테스트·PRD는 그대로다. DEC-115는 확인 대기(사용자).
```
