# PRD 라운드

PRD 한 차수를 만들기 위해 모으는 논의·제안 하나가 라운드 하나다. 채택된 내용은 `../PRD<차수>.md`로 옮겨진다.

## 이름

`round-NN-짧은-영문-슬러그.md` (예: `round-01-candidates.md`)

- `NN`은 두 자리 번호로, 차수와 상관없이 이 폴더 안에서 결번 없이 이어 붙이고 재사용하지 않는다.
- 디자인 라운드(`DR-NN`)·결정(`DEC-nnn`)·요구사항(`R3-nnn`)과 헷갈리지 않도록 `round-` 접두를 쓴다.
- 양식은 [_TEMPLATE.md](_TEMPLATE.md).

## 상태 값

| 상태 | 뜻 | 바꾸는 사람 |
|---|---|---|
| 초안 | 작성 중이거나 PO에게 넘긴 직후 | 작성자 |
| 검토 중 | PO가 읽고 논의 중 | Orchestrator(PO 지시) |
| 채택 (DEC-nnn) | PO가 채택, 채택 항목이 PRD 정본에 들어감 | Orchestrator |
| 일부 채택 (DEC-nnn) | 항목별로 채택·보류·미채택이 섞임(결정 기록 절에 항목별로) | Orchestrator |
| 보류 / 폐기 | 이번 차수에 넣지 않음, 이유를 결정 기록 절에 | Orchestrator(PO 지시) |

## 라운드 목록

| 번호 | 제목 | 대상 차수 | 상태 | DEC |
|---|---|---|---|---|
| [round-01](round-01-candidates.md) | 3차 후보 모음(2차 진행 중 기록된 항목 정리) | 3차 | 검토 중 | [PRD 반영 내역](../PRD3.md#scope-decision) · 등재 전 |
| [round-02](round-02-on-device-parsing.md) | 온디바이스 PDF 변환(로컬 우선 AI 리더) | 3차 | 검토 중 | [PRD 반영 내역](../PRD3.md#scope-decision) · 등재 전 |
