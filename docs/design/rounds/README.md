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
| [DR-02](DR-02-bottom-toolbar-autohide.md) | 포커스 잉크 2단계: 하단 도구막대·자동 숨김 | 대체됨 (DR-03, DEC-138), PR #5 닫음 | DEC-113·114(결번)·138 |
| [DR-03](DR-03-immersive-reader-shell.md) | 포커스 잉크 2단계 확장: 52px 슬림 머리글·안 C 몰입형 읽기·하단 통합 독·바텀시트 | 적용됨 (T22·T23·T24) | DEC-137 |
| [DR-04](DR-04-original-and-polish.md) | 원본 보기 세로 정렬·빈 상태 정리·상태 알림 시각 숨김·미니 배지 경량화 (DR-03 후속 마감) | 적용됨 (T29) | DEC-197~203 |
| [DR-05](DR-05-open-polish-figure-lightbox.md) | 문서 열기 화면 다듬기 · 본문 그림 인라인 라이트박스(앨범 뷰) | 적용됨 (T30) | DEC-204~211 |
| [DR-06](DR-06-segment-panel-summary.md) | 한 열 읽기 구간 패널 글자 줄이기(요청 대기 목록 → 한 줄 요약) | 적용됨 (T31) | DEC-212~217 |
| [DR-07](DR-07-offline-notices-status.md) | 오프라인 상태, 문서 열기 전송·보관 안내, 준비 상태와 범위 (T42·T44) | 승인 | DEC-409 |
| [DR-08](DR-08-reader-page-divider.md) | 한 열 읽기 쪽 구분선 정리(순수 리더 구분선 · 원본 진입 하단 독 일원화) | 승인 | DEC-410 |
