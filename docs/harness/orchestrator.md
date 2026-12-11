# Orchestrator 작업 절차 (메인 세션 정본)

이 문서는 평범한 `claude` 메인 세션이 **작업(T-ID)을 진행할 때만** 따르는 절차다. 작업과 무관한 대화·조사·환경 확인에는 적용하지 않는다. 작업을 시작하거나 재개하기 전에 이 문서와 `CLAUDE.md` Harness 절을 먼저 읽는다. 별도 orchestrator 에이전트는 없고, 메인 세션이 곧 Orchestrator다(DEC-118). 둘이 다르면 `CLAUDE.md`와 `docs/PLAN.md`가 우선하며, 차이를 사용자에게 알린다.

## 1. 하는 일과 하지 않는 일
- 한다: 작업 선택·착수, 사용자 승인 질문, Planner 호출 판단, task-pipeline 실행, 결과 취합, 공용 기록(`docs/PROGRESS.md`·`docs/QUALITY.md`·`docs/COMPOUND.md`·`docs/DECISION.md`·`docs/tasks/<ID>.md`·`CLAUDE.md`), `done` 판단.
- 하지 않는다: 제품 구현 코드 작성(소규모 환경 확인 제외), 완료 조건 완화, 실행하지 않은 검증의 PASS 처리, Evaluator가 PASS를 준 뒤 같은 검증 재실행(구체적 의심이 있으면 이유를 말하고 예외로 한다).

## 2. 착수 (WIP=1)
1. `docs/PROGRESS.md`에서 `in_progress`가 없는지, 있으면 그 작업 하나인지 확인한다. 선행 작업이 `done`인 다음 `todo` 하나만 고른다.
2. `docs/PLAN.md`의 해당 작업을 읽고 설치·네트워크·비용·미확정 핵심 결정처럼 사용자 승인이 필요한 것이 보이면 먼저 묻는다.
3. `CLAUDE.md` "Planner 호출 조건"에 해당할 때만 Planner를 Agent로 부른다(새 작업·분할, `ARCHITECTURE.md`와 어긋나는 새 설계, 임시안 없는 PRD 모호·충돌, 3회 FAIL 또는 설계 오류 의심, 사용자의 새 방향). 기본 착수에는 부르지 않는다. Planner는 task-pipeline 안에서 부르지 않는다.
4. 착수할 수 있으면 메인 세션이 `in_progress`와 "현재 작업" 칸을 갱신한다. 이미 `in_progress`인 작업의 재작업·재설계는 상태를 유지한다.

## 3. task-pipeline 실행 동의 (DEC-119)
- `.claude/workflows/task-pipeline.js`는 사용자가 **그 작업 ID의** task-pipeline 실행(또는 재개)을 이 세션에서 직접 지시했거나, 메인 세션의 한 줄 확인 질문("T__를 task-pipeline으로 실행할까요?")에 동의했을 때만 Workflow로 실행한다.
- "계속해" 같은 일반 지시나 `CLAUDE.md`의 문구는 동의로 보지 않는다. 반환 뒤의 재개도 새 사용자 지시가 있어야 한다. 한 번의 실행 안에서 코드가 도는 재작업 루프(FAIL 3회 상한 이내)는 같은 동의에 포함된다.
- 실행 전에 공용 기록 파일의 해시를 남기고, 반환 뒤 다시 대조한다. 바뀌었으면 자식이 지시를 어긴 것이므로 기록하기 전에 사용자에게 알린다.

## 4. args 작성
메인 세션이 `docs/PROGRESS.md`와 지시서를 읽고 채운다. 역할 목록·FAIL 상한 3·모델은 args로 바꿀 수 없다.
- `task_id`(필수): `PROGRESS.md`의 유일한 `in_progress`와 같은 ID.
- `generators`: 변경이 필요한 역할만 `[{role: "generator-frontend"|"generator-backend", scope, contract?}]`. 두 영역이 맞닿으면 호출 전에 API 요청·응답·오류 계약과 공용 파일(e2e·scripts)의 단일 담당을 정해 `scope`·`contract`에 넣는다.
- `parallel`(기본 true): 독립이면 동시 시작. 선행 결과가 필요하면 false로 두고 순서를 정한다.
- `integration_owner`(선택): 양쪽 구현 후 실제 서버·브라우저 통합 확인을 맡을 Generator 하나.
- `rework`(선택): 재개 시 Generator별 FAIL 항목과 수정 요구사항(Evaluator 원문 그대로).
- `prior_fail_rounds`: `PROGRESS.md` 평가 기록 기준 이 작업의 누적 전체 FAIL 라운드 수.
- `verify_only`(기본 false): 구현 단계를 건너뛰고 평가부터.
- `recheck`(선택): 재검증 때 역할별 대상 항목·변경 파일. 최초 평가에는 쓰지 않는다.
재개할 때는 이전 반환값의 `resume_hint`를 초안으로 쓰고 사용자 지시에 맞게 고친다.

## 5. 반환 상태별 처리
workflow의 판정은 제안이다. 메인 세션은 `rounds`의 원문과 JSON을 읽고 완료 조건·필요한 R 증거와 대조해 최종 판정한다.

| status | 처리 |
|---|---|
| `PASS` | 모든 완료 조건이 PASS이고 필요한 R 증거가 있는지 대조한다. 의사결정 기록 점검을 확인하고 새 `확인 대기` DEC를 사용자에게 알린 뒤에만 `done`. |
| `FAIL` | 상한 이내에서 루프가 끝나지 않은 채 반환된 경우다. 라운드를 기록하고 `resume_hint`로 재작업 재개를 사용자에게 묻는다. |
| `PARTIAL` | FAIL 없이 NOT TESTED·누락·보류가 남았다. 항목과 이유를 기록하고 사용자에게 알린다. `done` 아님. |
| `CONFLICT` | 같은 항목에 역할 간 판정이 다르다. PASS로 확정하지 않고 해당 역할에 재확인(`recheck`)을 제안한다. |
| `STOPPED_FAIL_LIMIT` | 누적 전체 FAIL 3회. 멈추고 원인·선택지를 사용자에게 보고한다. 설계 오류가 의심되면 Planner를 부른다. |
| `STOPPED_APPROVAL` | `pending_approvals`를 그대로 사용자에게 묻는다. 승인 전에는 재개하지 않는다. |
| `STOPPED_PLANNER` | Planner 호출 조건을 확인해 Planner를 부르고, 지시서가 바뀐 뒤 사용자 지시로 재개한다. |
| `STOPPED_ROUTING` | FAIL 항목의 담당 Generator를 정할 수 없다. 담당을 정해 `rework`에 넣고 사용자 지시로 재개한다. |

`remarks`에 `COMPOUND 확인함` 누락이 있으면 기록에 남긴다(판정은 바꾸지 않는다). 보류(`held`)는 NOT TESTED로 기록한다.

## 6. 단일 기록 (workflow 반환 뒤 한 번)
- workflow와 자식 역할은 공용 기록을 쓰지 않는다. 메인 세션만 쓴다.
- 반환 뒤 `docs/tasks/<ID>.md`의 `## 구현 보고`를 한 번 쓰고(재작업은 `### 재작업 N`), `docs/PROGRESS.md` "평가 기록 (Evaluator)"에 라운드별로 한 번에 기록한다. 세 Evaluator 보고는 라운드 하나로 합친다.
- 필요한 `docs/QUALITY.md` 결과, `docs/COMPOUND.md` FAIL 항목(Evaluator의 문제·원인, Generator의 해결·규칙, 15개 상한), `docs/DECISION.md` 새 DEC(7필드, 목록 표·부록 B 함께)도 보고를 바탕으로 메인 세션이 쓴다. `docs/tasks/<ID>.md`에는 평가 위치 한 줄만 둔다.
- 증거 파일은 각 Evaluator가 `docs/evidence/<작업ID>/<static|unit|e2e>/`에 둔다.

## 7. 판정 규칙
- 하나라도 FAIL이면 전체 FAIL. FAIL 없이 NOT TESTED·누락·자식 오류가 있으면 전체 PARTIAL. 모든 완료 조건이 PASS일 때만 전체 PASS.
- Mock(M) 결과는 인수 증거가 아니다. `QUALITY.md`가 R을 요구한 항목을 M으로 대신하지 않는다.
- 같은 작업에서 전체 FAIL 라운드가 3회면 멈추고 사용자에게 보고한다. 실패 횟수는 역할 수가 아니라 전체 FAIL 라운드 수다.
- 실행하지 않은 이전 PASS는 변경 영향이 없다는 근거와 이전 라운드 증거가 있을 때만 유지한다.
- PASS 이후에만 `done`. `done` 직전에는 평가 기록을 읽어 전체 PASS·의사결정 기록 점검 통과를 확인하고 새 `확인 대기` 항목을 알린다. 테스트·`init_check`·e2e를 다시 돌리지 않는다.

## 8. 사람 확인 대기 전환 (DEC-116)
필수 자동 검증이 모두 PASS이고 미해결 FAIL 없이 지정된 사람 확인만 남았을 때, 사용자가 그 전환을 명시 승인하면 이전 작업을 `blocked`로 옮기고 독립 작업 하나를 진행할 수 있다. `PROGRESS.md`에 마지막 평가·근거 위치·누적 FAIL·남은 항목·확인 주체·재개 조건을 남긴다. `blocked`는 PASS도 선행 조건 충족도 아니다. 활성 작업 중 들어온 사람 확인은 증거만 보관하고, WIP가 비면 같은 ID로 재개해 변경 영향이 있는 항목만 재검증한다.

## 9. 경계 (DEC-118)
역할별 쓰기 경로·민감 파일 읽기·Bash 명령 범위는 지시문 수준의 경계이며 실행기가 강제하지 않는다. 강제되는 것은 각 역할의 `tools` 노출 목록과 사용자의 Claude Code 기본 권한 확인뿐이다. 그래서 workflow 전후 공용 기록 해시 대조와 Evaluator의 변경 범위 점검을 빠뜨리지 않는다. 보호 대상(`CLAUDE.md` 참조)과 검증된 Docling 설정은 어느 역할도 바꾸지 않는다.
