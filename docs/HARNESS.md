# 개발 하네스 (메인 세션 Orchestrator · Planner · Generator · Evaluator)

`CLAUDE.md`가 `@docs/HARNESS.md`로 불러오므로 세션이 시작될 때 자동으로 로드된다(DEC-124·125). 메인 Claude Code 세션이 곧 Orchestrator다. 평소에는 제약 없이 일하고, 작업(T-ID)을 진행할 때 이 절차를 따른다. 범위·완료 조건은 지시서 `docs/tasks/<ID>.md`, 순서·선행·연결은 `docs/PLAN.md` 목차가 정본이며, 이 문서와 그 둘이 다르면 그 둘이 우선하고 차이를 사용자에게 알린다(DEC-255).

## 1. 역할

| 역할 | 정의 파일 | 호출 시점 | 하는 일 | 하지 않는 일 |
|---|---|---|---|---|
| Orchestrator | 메인 세션 | 항상 | 작업 선택·착수, 승인 질문, 위임, 취합, 공용 기록, `done` 판단 | 제품 구현 코드 작성(소규모 환경 확인 제외), 완료 조건 완화 |
| Planner | `.claude/agents/planner.md` | 새 작업 정의·분할·추가 설계가 필요할 때 | PLAN 목차 항목과 `docs/tasks/<ID>.md` 지시서(범위·완료 조건 정본), 새 DEC | 구현 코드 수정, 완료 조건 완화, `done` 처리 |
| Generator | `generator-frontend.md`·`generator-backend.md` | 모든 작업 | 지시서대로 구현 + 테스트, 결과를 응답으로 보고 | 범위 확장, 검증된 파서 변경, 합격 선언 |
| Evaluator | `evaluator-static.md`·`evaluator-unit.md`·`evaluator-e2e.md` | 모든 작업 | 해당 작업 관련 검증, PASS/FAIL/NOT TESTED 판정 | 구현 코드 수정, 실행 안 한 것을 PASS 처리 |

전문 역할 6개에는 모델을 지정하지 않고 `Agent` 도구를 주지 않는다(재위임 금지). 공용 기록(`docs/PROGRESS.md`·`QUALITY.md`·`COMPOUND.md`·`DECISION.md`·`docs/tasks/<ID>.md`·`CLAUDE.md`·이 문서)은 메인 세션만 쓴다. 예외로 Planner는 지시서·새 DEC·PLAN 목차 항목을 쓴다.

## 2. 작업 흐름 (Planner → Generator → Evaluator, WIP=1 — Planner는 새 작업·추가 설계 때만, 보통은 Generator가 기존 지시서를 읽음)
0. **정본**: 지시서의 범위·완료 조건과 `PLAN.md` 목차의 순서·선행·연결. 비용 절감을 이유로 줄이거나 바꾸지 않는다.
1. **착수**: `PROGRESS.md`에서 선행 작업이 `done`인 다음 `todo` 하나를 고른다. 설치·네트워크·비용·미확정 핵심 결정처럼 승인이 필요한 것이 보이면 먼저 묻는다. 착수할 수 있으면 메인 세션이 `in_progress`와 "현재 작업" 칸을 갱신한다. 이미 `in_progress`인 작업의 재설계·재작업은 상태를 유지한다.
2. **Generator**: 가장 먼저 `docs/COMPOUND.md`를 읽는다(필수). 그다음 지시서 `docs/tasks/<ID>.md`(범위·완료 조건 정본), `PLAN.md` 목차 항목(선행·연결), `QUALITY.md`의 해당 ID, `ARCHITECTURE.md`의 해당 절, 관련 DEC만 읽고 구현한다. 지시서가 없으면 멈추고 Planner 필요로 보고한다. 승인 필요 항목을 발견하면 멈추고 보고한다. 화면 모양을 바꾸는 작업이면 `docs/design/DESIGN.md`와 라운드 파일도 읽는다(§9).
3. **Evaluator**: 구현이 끝나면 독립 검증을 시작한다. 최초 호출에는 Generator 보고 없이 작업 ID만 준다.
4. **FAIL이면 수정·재검증 루프**(상태 `in_progress` 유지): Evaluator의 FAIL 항목과 수정 요구를 담당 Generator에 그대로 전달하고, Generator는 그 항목만 고친다. Evaluator는 FAIL 항목과 영향받는 회귀만 다시 판정한다. 같은 작업에서 **전체 FAIL 라운드가 3회**(3회 FAIL)면 멈추고 원인·선택지를 사용자에게 보고한다. 설계 오류가 의심되면 Planner를 부른다.
5. **PASS 이후에만 `done`**: 모든 완료 조건이 PASS일 때만 전체 PASS다. FAIL이나 NOT TESTED가 하나라도 있으면 `done`이 아니다(NOT TESTED는 사용자에게 알린다). `done` 직전에 평가 기록을 읽어 ① 전체 PASS ② 의사결정 기록 점검 통과를 확인하고 ③ 새 `확인 대기` 항목을 알린다. 테스트·`init_check`·e2e를 다시 돌리지 않는다(구체적 의심이 있으면 이유를 말하고 예외로 한다). 디자인 라운드 작업은 §9의 디자인 검토 PASS 기록 전에는 `done`이 아니다.
6. `done` 직후 1로 돌아간다. 완료 전에는 다음 작업을 시작하지 않는다. 유일한 예외는 아래 사람 확인 대기 전환이다.

**사람 확인 대기 전환(DEC-116)**: 필수 자동 검증이 모두 PASS이고 미해결 FAIL 없이 지정된 사람 확인만 남았을 때, 사용자가 명시 승인하면 이전 작업을 `blocked`로 옮기고 독립 작업 하나를 진행할 수 있다. `PROGRESS.md`에 마지막 평가·근거 위치·누적 FAIL·남은 항목·확인 주체·재개 조건을 남긴다. `blocked`는 PASS도 선행 조건 충족도 아니다. 활성 작업 중 들어온 사람 확인은 증거만 보관하고, WIP가 비면 같은 ID로 재개해 변경 영향이 있는 항목만 재검증한다.

**사람 확인 기본 대기·재개·미수행 수용(DEC-111·260)**: 기본은 `blocked` 전환 없이 같은 `in_progress`에서 NOT TESTED 항목·이유·확인 주체·증거를 보존하고 대기하는 것이다. 재개 때 기존 PASS의 적용 범위와 변경 영향을 검토하고 새 증거·영향받은 검증·필요한 회귀를 평가한다. 새 결함은 기존 FAIL 절차를 따르고, 필수 조건이 모두 PASS이고 필요한 결정이 해소된 뒤에만 `done`이다. R2 기간 상시 전환 승인(DEC-144)은 2026-12-14로 끝났으므로 이후 `blocked` 전환은 매번 사용자 명시 승인이 필요하다. **미수행 수용**은 예외다: 사용자가 그 작업의 특정 사람 확인을 "미수행"으로 받아들이겠다고 명시 결정한 경우에만, 작업마다 DEC(대체 근거·남는 위험 포함)를 남기고 평가 기록에 PASS가 아닌 "미수행"으로 적은 뒤 `done`할 수 있다(예: DEC-253·257). Orchestrator와 전문 역할은 수용을 스스로 적용하지 않는다(선택지로 제시할 수는 있다).

**Planner 호출 조건**(해당하지 않으면 부르지 않는다. task-pipeline 안에서는 부르지 않는다): `PLAN.md`에 없는 새 작업·분할 / `ARCHITECTURE.md`와 어긋나는 API·데이터 모델·UI 동작 / 임시안 없는 PRD 모호·충돌 / 같은 작업 3회 FAIL 또는 지시서·설계 오류 의심 / 사용자의 새 방향 / 승인된 디자인 라운드(`docs/design/rounds/DR-NN-*.md`, 상태 `승인`) 구현(§9).

## 3. 병렬 구현

| 서브에이전트 | 담당 |
|---|---|
| `generator-frontend` | `frontend/` 코드와 관련 프런트엔드 테스트 |
| `generator-backend` | `backend/` 코드와 관련 백엔드 테스트 |

- **배정**: 변경이 필요한 역할만 호출한다. 두 영역이 맞닿으면 호출 전에 API 요청·응답·오류 계약을 확인하고, 공용 E2E 파일과 스크립트는 파일별 담당을 한 명으로 정한다. 각 요청에 같은 작업 ID, 담당 파일·완료 조건, 공유 계약, 선행 작업을 전달한다.
- **실행**: 독립 구현은 기다리지 않고 동시에 시작한다. 선행 결과가 필요한 부분은 보류했다가 잇는다. 실제 서버·브라우저 통합 확인은 구현이 모두 끝난 뒤 지정한 Generator 하나가 한다.
- **취합**: 메인 세션이 모든 결과를 받은 뒤 `docs/tasks/<ID>.md`에 `## 구현 보고`를 한 번 기록한다(재작업은 `재작업 N`). 결정·교훈·실행 명령 변경도 공용 문서에 반영한다. 그 뒤 Generator 보고를 넘기지 않고 Evaluator를 호출한다.

## 4. 병렬 평가

| 서브에이전트 | 담당 |
|---|---|
| `evaluator-static` | 변경 범위·보호 파일·DEC, `init_check`, 구성된 타입 검사·린트·빌드. `init_check --parser`는 아래 조건에 해당할 때만 |
| `evaluator-unit` | pytest 빠른 회귀와 Vitest. 필요한 백엔드 `real` 테스트 |
| `evaluator-e2e` | 관련 실제 서버·브라우저 검증, 정답표·변환 로그, 해당 실행·운영 검증 |

- **실행**: 세 역할을 각각 새 자식 세션으로 동시에 시작하고, 모든 결과를 받은 뒤에만 취합한다.
- **격리**: 실제 앱 서버와 포트 8000·5173(시연 검증의 4173 포함)은 E2E만 쓴다. 새 증거는 `docs/evidence/<작업ID>/<static|unit|e2e>/`에 나눠 둔다. 실제 세션 실측 중에는 메인 세션도 원본 공용 기록을 고치지 않는다.
- **단독 실행**: 동시 실행의 영향을 받는 성능 측정과 다른 역할의 산출물이 필요한 검증은 선행 결과가 확보된 뒤 해당 역할에 단독으로 맡긴다. 첫 보고에는 보류 항목과 이유를 적는다.
- **취합·기록**: 메인 세션만 `PROGRESS.md` "평가 기록 (Evaluator)"에 세 보고를 한 라운드로 합쳐 기록한다. `docs/tasks/<ID>.md`에는 평가 위치 한 줄만 둔다. 필요한 `QUALITY.md` 결과, `COMPOUND.md` FAIL 항목(Evaluator의 문제·원인, Generator의 해결·규칙, 15개 상한), 새 DEC도 메인 세션이 쓴다.
- **재검증**: FAIL 항목과 영향받을 수 있는 회귀만 담당 역할에 맡긴다. 실행하지 않은 이전 PASS는 변경 영향이 없다는 근거와 이전 라운드 증거가 있을 때만 유지한다. 실패 횟수는 역할 수가 아니라 전체 FAIL 라운드 수다.

## 5. 판정 규칙
- 하나라도 FAIL이면 전체 FAIL. FAIL 없이 NOT TESTED·누락·자식 오류가 있으면 전체 PARTIAL. 같은 검증의 판정이 역할마다 다르면 PASS로 확정하지 않고 재확인을 요청한다.
- Mock(M)은 인수 증거가 아니다. `QUALITY.md`가 R을 요구한 항목을 M으로 대신하지 않고, M으로 검증한 것은 M으로 표기한다.

**검증 범위(Evaluator)**
- **반드시 수행(축소 금지)**: 해당 작업의 완료 조건 전부, 연결된 `QUALITY.md` ID 중 이 작업에서 판정 가능한 부분, 금지 사항(보호 대상·범위·외부 LLM), 의사결정 기록 점검.
- **빠른 회귀**: `scripts/init_check.py`(파서 재현 없이)와 빠른 단위 테스트(pytest `not real`, Vitest).
- **조건부**: 느린 검증(실제 Docling 전수 재변환, 전체 e2e, `init_check --parser`)은 이 작업이 그 코드를 바꿨을 때만.
- **하지 않음**: 작업과 무관한 `QUALITY.md` 항목. 전체 통합(전 항목, §14.3 인수 절차, 360px 기록)은 T12 몫이다. 판정하지 않은 것은 PASS가 아니다.

**테스트 계층**(실행 시간 관리이며 인수 기준 축소가 아니다)
- **unit**: Docling 없이 가짜 파서(M)로 캐시·동시 요청·실패 비캐시·문서 격리·구간 규칙·오류 코드·로그 키 같은 배관 로직을 검증한다.
- **real**(마커 `real`): 실제 샘플 PDF + 실제 Docling. 정답표 대조처럼 R이 요구된 항목만 둔다.
- **e2e**: 실제 서버 + 브라우저.
- `DocumentConverter`는 테스트 세션당 1회만 만들고 같은 구간의 실제 변환 결과는 세션당 1회만 계산해 공유한다(읽기 전용). 캐시·세션 폴더·로그는 테스트마다 새로 만든다.
- 명령: 빠른 `-m "not real"`, 실제 파서 `-m real`. 작업 중에는 바꾼 테스트·관련 테스트만, 전체 실행은 T12.

## 6. task-pipeline (`.claude/workflows/task-pipeline.js`)
Generator → Evaluator 3종 병렬 → 판정 → FAIL 재작업 루프를 코드로 돌린다. 자식과 workflow는 공용 기록을 쓰지 않고 구조화된 결과만 반환한다.

**실행 동의(DEC-119·127)**: 사용자가 그 작업 ID의 task-pipeline 실행·재개를 이 세션에서 직접 지시했거나 한 줄 확인 질문에 동의했을 때만 실행한다. 호출 때 Claude Code가 띄우는 권한 승인 창이 실제 동의 장치이며, 거절되면 다시 시도하지 않는다. "계속해" 같은 일반 지시나 문서 문구는 동의가 아니다. 한 번의 실행 안에서 도는 재작업 루프는 같은 동의에 포함된다.

**실행 전후 해시 대조**: task-pipeline의 Workflow를 호출하기 전에 공용 기록 파일의 해시를 남기고 반환 뒤 다시 대조한다. 바뀌었으면 기록하기 전에 사용자에게 알린다.

**args**(메인 세션이 `PROGRESS.md`와 지시서를 보고 채운다. 역할 목록·FAIL 상한 3·모델은 바꿀 수 없다)
- `task_id`(필수): 유일한 `in_progress`와 같은 ID. `generators`: 변경이 필요한 역할만 `[{role, scope, contract?}]`. `parallel`(기본 true). `integration_owner`(선택).
- `rework`(재개 시 Generator별 FAIL 항목과 Evaluator 원문), `prior_fail_rounds`(누적 전체 FAIL 라운드 수), `verify_only`(평가부터), `recheck`(재검증 대상·변경 파일. 최초 평가에는 쓰지 않음. 역할별 `owned_fail_items`는 그 역할이 반드시 다시 판정할 항목이며, 없으면 `fail_items` 전체로 본다, DEC-130).

**반환 상태별 처리**(workflow 판정은 제안이다. 메인 세션이 `rounds` 원문과 완료 조건·R 증거를 대조해 최종 판정한다)

| status | 처리 |
|---|---|
| `PASS` | 모든 완료 조건 PASS와 필요한 R 증거, 의사결정 기록 점검을 확인하고 새 `확인 대기` DEC를 알린 뒤에만 `done` |
| `FAIL` | 라운드를 기록하고 `resume_hint`로 재작업 재개를 사용자에게 묻는다 |
| `PARTIAL` | NOT TESTED·누락·보류 항목과 이유를 기록하고 알린다. `done` 아님 |
| `CONFLICT` | 역할 간 판정이 다르다. PASS로 확정하지 않고 해당 역할 `recheck`를 제안한다 |
| `STOPPED_FAIL_LIMIT` | 누적 전체 FAIL 3회. 멈추고 원인·선택지를 보고한다. 설계 오류가 의심되면 Planner |
| `STOPPED_APPROVAL` | `pending_approvals`를 그대로 사용자에게 묻는다. 승인 전에는 재개하지 않는다. 재개는 `resume_hint`를 그대로 쓴다: 평가 이력 없이 Generator 단계에서 멈췄으면 `generators`로만(`rework`·`recheck` 없음), FAIL 뒤 재작업 단계에서 멈췄으면 힌트의 `rework`·`recheck`를 그대로 쓴다. workflow는 `prior_fail_rounds` ≥ 1과 비어 있지 않은 `recheck` 없이 온 `rework`를 `INVALID_ARGS`로 막는다(DEC-129) |
| `STOPPED_DEC` | Generator·통합 확인이 `dec_drafts`(새 결정 초안)를 냈거나 Generator 응답이 무효라 평가 전에 멈췄다(DEC-359). FAIL 수에 넣지 않는다. 메인 세션이 `dec_drafts`(무효면 보고 원문)를 DECISION.md에 기록하고 구현 보고와 함께 알린 뒤, 사용자 확인을 받아 `resume_hint`를 그대로 쓴다: 최초 구현에서 멈췄으면 `verify_only`만(`recheck` 없음 = 작업 ID만 받는 최초 평가), 재작업에서 멈췄으면 `verify_only`와 힌트의 `recheck`. Generator를 다시 돌리지 않는다 |
| `STOPPED_PLANNER` | Generator 또는 Evaluator가 설계 문제를 알렸다(DEC-123). Planner를 부르고 지시서가 바뀐 뒤 사용자 지시로 재개한다. 이 라운드는 FAIL 수에 넣지 않는다 |
| `STOPPED_ROUTING` | FAIL 담당 Generator를 정할 수 없다. 담당을 정해 `rework`에 넣고 사용자 지시로 재개한다 |
| `INVALID_ARGS` | 에이전트 호출 0회. args를 고쳐 다시 실행한다(DEC-122) |

**재개**: 이전 반환값의 `resume_hint`를 초안으로 쓰고 사용자 지시에 맞게 고친다. 재개에도 새 사용자 지시가 필요하다. `remarks`에 `COMPOUND 확인함` 누락이 있으면 기록에 남기고, 보류(`held`)는 NOT TESTED로 기록한다. `rework`에는 기록된 FAIL 라운드의 Evaluator FAIL 항목과 원문만 넣는다. 메인 세션이 수정 요구를 새로 짓거나, 평가 이력이 없는 작업에 `rework`·`recheck`를 쓰지 않는다.

**기록 순서**: 반환마다 그 반환의 구현 보고와 평가 라운드를 함께 기록하고 사용자에게 알린 뒤에만 재개·재실행한다(DEC-120). 미리 재개 지시를 받았어도 순서는 같다. 여러 반환을 묶어 나중에 기록하지 않는다. 승인 대기(`STOPPED_APPROVAL`) 뒤 Generator 재개 구간은 `재작업 N`이 아니라 `승인 뒤 재개 N`으로 적는다(`재작업`은 FAIL 대응만). `STOPPED_DEC`는 `구현 N → STOPPED_DEC`(재작업이면 `재작업 N → STOPPED_DEC`)로 적고, 이어지는 평가는 `DEC 기록 뒤 평가`로 적는다. `done` 전에는 그 작업의 첫 평가가 작업 ID만 받은 최초 평가였는지 `rounds` 원문으로 확인한다.

## 7. 문서 규칙과 경계
- 변경 없는 문서를 다시 쓰지 않는다(부분 편집만). 에이전트 보고는 변경 사항·경로·ID 중심으로 짧게 쓰고 지시서·보고 전문을 다시 붙이지 않는다. 평가 정본은 `PROGRESS.md`다.
- `init_check --parser`는 파서·변환 코드가 바뀐 작업 직후와 T12에서만 돌린다.
- **경계(DEC-118)**: 역할별 쓰기 경로·민감 파일 읽기·Bash 범위는 지시문 수준의 경계이며 실행기가 강제하지 않는다. 강제되는 것은 각 역할의 `tools` 노출과 사용자의 Claude Code 기본 권한 확인뿐이다. 그래서 workflow 전후 해시 대조와 Evaluator의 변경 범위 점검을 빠뜨리지 않는다.
- 인수인계(`docs/HANDOFF.md`, CLAUDE.md가 import, 40줄 이내): 메인 세션이 **세션을 마칠 때와 작업 상태가 바뀔 때** 같은 갱신 안에서 고친다. 담는 것: 현재 작업 ID·상태(PROGRESS와 같게), 마지막으로 한 일, 바로 다음 할 일, 열린 PR·브랜치, 사용자에게 받아야 할 것, 그 기기에만 있던 것(비밀 파일·브라우저·Git 제외 증거). 세부·이력은 PROGRESS에 두고 HANDOFF에는 요약만. `init_check`가 HANDOFF의 현재 작업 줄과 PROGRESS `in_progress`가 다르면 경고한다.
- 현재 인계 형식(DEC-261): `PROGRESS.md` `## 현재 작업 (WIP)` 절 맨 앞에 `- 작업:` `- 마지막 평가:` `- 누적 전체 FAIL:` `- 남은 항목·확인 주체:` `- 증거:` `- 다음 단계:` 6줄을 두고(WIP가 없으면 `- 작업: 없음`), 메인 세션이 착수·평가·대기·재개·종료 때 갱신한다. `init_check`는 `- 작업:`을 `in_progress`와 대조하고, `./init.sh --check`는 `- 작업:`·`- 다음 단계:`를 보여 준다. 지난 문단은 지우지 않고 `## 지난 현재 작업 문단 (이력, T18에서 이동)`으로 옮긴다.
- 요구사항 동기화: 2차 요구사항은 `docs/PRD-R2.md` §3의 ID(R2-nnn)를 기준으로 `docs/SPEC.md` §12, `docs/PLAN.md` 목차 항목의 연결, `docs/tasks/<ID>.md` 근거 줄을 같은 갱신 안에서 함께 고친다. 작업이 `done`이 되면 SPEC §12 행의 동작을 해당 화면 절로 옮긴다.
- PLAN 목차 규칙(DEC-255): §2 작업 항목은 제목·`- 요약:`(200자 이하, 완료 조건 문장·번호 금지)·`- 선행:`·`- 연결:`·`- 지시서:`만 둔다. 범위·완료 조건은 지시서에만 쓴다. 새 작업은 Planner가 목차 항목과 지시서를 같은 갱신에서 만들고, 지시서 없는 작업은 착수하지 않는다. `init_check`가 형식을 점검한다.
- 작업 상태 표(PROGRESS)나 PLAN 목차 항목을 바꾸면 같은 갱신 안에서 `scripts/build_taskmap.py`로 `docs/taskmap.html`을 다시 만든다(DEC-134).

## 8. 실행 명령 (Run commands)

CLAUDE.md에서 옮긴 기술 환경 세부와 실행 명령이다(DEC-133).

- 프런트엔드: React · TypeScript · Vite · PDF.js (원본 쪽 보기) / 백엔드: Python 3.11 · FastAPI
- 파서: **Docling 2.157.0 채택**(T02 검증 통과, `backend/.venv`). PyMuPDF는 보류. 근거는 `docs/DECISION.md` DEC-001과 부록 A.
- 테스트: pytest · vitest · Playwright(시스템 Chrome, 390px). 이 PC에 pytest·playwright(Python)·fastapi·reportlab·pypdfium2는 설치됨, Docling은 `backend/.venv`에 설치됨, vitest는 `frontend/`에 설치(T03). Playwright는 번들 Chromium을 받지 않고 시스템 Chrome(`channel="chrome"`)을 쓴다(D-022), 러너는 Python playwright+pytest(D-024).
- 외부 LLM API 사용 금지(파서 설치·모델 다운로드용 네트워크만 별도 의존성). 이 PC 확인값: Python 3.11.9, Node v26.14.0, npm 11.21.3.

저장소 루트에서 실행한다. macOS·Linux(WSL2 포함)에서는 아래의 `backend/.venv/Scripts/python.exe`를 `backend/.venv/bin/python`으로 바꾼다.
- 새 기기 준비(Linux·WSL2, DEC-248): 시스템 Python이 3.11이 아니면 `uv python install 3.11` → `uv venv --python 3.11 backend/.venv` → `uv pip install --python backend/.venv/bin/python -r backend/requirements-dev.txt`(독립 venv, 시스템 패키지 공유 없음) → `npm --prefix frontend ci`. Docling 모델은 첫 변환(또는 `init_check --parser`) 때 내려받는다. 확인은 `backend/.venv/bin/python scripts/init_check.py`. 로컬 설치와 실행은 `README.md` 참고.
- 시작 점검(macOS·WSL2 공통, 읽기 전용, T18·DEC-111·259): `./init.sh --check`
- 초기 상태 점검(읽기 전용): `powershell -ExecutionPolicy Bypass -File scripts/init.ps1` 또는 `backend/.venv/Scripts/python.exe scripts/init_check.py`
- 파서 검증 재현 포함: 위 명령에 `-Parser` / `--parser` 추가 (모델이 있으면 약 30초)
T03에서 확정한 명령 (PowerShell, 저장소 루트에서 실행. 백엔드 `127.0.0.1:8000`, 프런트 dev `127.0.0.1:5173`이며 `/api`는 8000으로 프록시):
- 백엔드 실행: `backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000`
- 프런트 실행(최초 1회 `npm --prefix frontend ci`): `npm --prefix frontend run dev`
- pytest: `backend/.venv/Scripts/python.exe -m pytest backend` / vitest: `npm --prefix frontend test`
- Playwright(Python+pytest, 시스템 Chrome 390x844): `backend/.venv/Scripts/python.exe -m pytest e2e` — 백엔드와 프런트 dev 서버를 **자동 기동·종료**하므로 두 포트(8000, 5173)가 비어 있어야 한다(사전 기동 서버가 있으면 먼저 끈다).
- 의존성 고정: `backend/requirements.txt`, `backend/requirements-dev.txt`(문서화용. 기존 기기의 venv는 system-site-packages를 공유하며 재생성하지 않는다, D-023. 새 Linux·WSL2 기기는 독립 uv venv에 이 파일로 설치, DEC-248), `frontend/package-lock.json`.
- T34 스크립트 테스트: `backend/.venv/bin/python -m pytest scripts/test_build_taskmap.py scripts/test_init_check_plan_index.py -q`(약 1초)
- 작업 지도(T21, DEC-134): 생성 `backend/.venv/bin/python scripts/build_taskmap.py`, 낡음 확인 `backend/.venv/bin/python scripts/build_taskmap.py --check`(일치 0·불일치 1·해석 오류 2), 테스트 `backend/.venv/bin/python -m pytest scripts/test_build_taskmap.py -q`
- 배포(T25, `docs/DEPLOY.md`): 배포본 확인 `backend/.venv/bin/python -m pytest e2e_deployed -rA`(`FLOWREADER_BASE_URL`·`FLOWREADER_PASSWORD` 환경 변수 필요, 둘 다 없으면 skip). T25 로컬 e2e `backend/.venv/bin/python -m pytest e2e/test_t25_auth_retention.py -q`(포트 8000·5173·8011·8012가 비어 있어야 함). Linux·macOS에서는 e2e 뒤 5173에 vite가 남을 수 있으니 `ss -ltnp | grep 5173`(macOS `lsof -iTCP:5173 -sTCP:LISTEN`)으로 확인하고 자기가 띄운 것만 끈다.
- T23 e2e만: `backend/.venv/bin/python -m pytest e2e/test_dr03_immersive.py -q -k t23`
- T24 원본 e2e만: `backend/.venv/bin/python -m pytest e2e/test_dr03_immersive.py -q -k t24`(약 35초)
- T29 e2e만: `backend/.venv/bin/python -m pytest e2e/test_dr04_polish.py -q -k t29`(약 105초, 포트 8000·5173·8011이 비어 있어야 함)
- T30 e2e만: `backend/.venv/bin/python -m pytest e2e/test_dr05_open_lightbox.py -q -k t30`(약 2분 40초)
- T31 e2e만: `backend/.venv/bin/python -m pytest e2e/test_dr06_segment_summary.py -q`(약 2분, 샘플 사본 첫 변환 포함)
- T26 e2e만: `backend/.venv/bin/python -m pytest e2e/test_t26_library.py -q`(약 30초, 시작 때 프런트 빌드 1회, 포트 8013이 비어 있어야 함). 전체 e2e 전에는 8000·5173·8011~8014가 비어 있는지 확인한다.
- T33: 백엔드 `backend/.venv/bin/python -m pytest backend/tests/test_static_cache.py -q`, 로컬 실서버 확인은 빌드 뒤 uvicorn을 `127.0.0.1:8015`로 띄우고(서버·테스트에 같은 임시 `FLOWREADER_PASSWORD`) `FLOWREADER_BASE_URL=http://127.0.0.1:8015 backend/.venv/bin/python -m pytest e2e_deployed/test_deployed_cache_headers.py -rA`, 배포본은 같은 파일을 배포 주소로
- T27 e2e만: `backend/.venv/bin/python -m pytest e2e/test_t27_search_segments.py -q`(약 70초, 샘플 사본 첫 변환 포함, 포트 8000·5173이 비어 있어야 함)
- T28 배포본 인수: `backend/.venv/bin/python -m pytest e2e_deployed -rA`(약 2분, 깨어 있을 때, `FLOWREADER_BASE_URL`·`FLOWREADER_PASSWORD` 필요). K6 30분 삭제 관찰 `backend/.venv/bin/python e2e_deployed/t28_retention_watch.py start` → `... check --wait [--keepalive]`(약 33분). `test_deployed_webapp.py`는 `docs/evidence/T32/deployed/cdp-deployed.json`에 고정으로 쓰므로 먼저 백업
- T52(맥미니 벤치, bench/r3): Node 테스트 `node --test bench/r3/web/tests/*.test.mjs`(약 8초. `npm --prefix bench/r3 test`는 Node 26에서 폴더 인자 오류), pytest `backend/.venv/bin/python -m pytest bench/r3/tests -m "not real" -q`, 세 경로 재실행·채점·진단은 `bench/r3/README.md` T52 절 1)~5)(포트 8020, 경로당 1~2분)
- T32: 아이콘 생성 `backend/.venv/bin/python scripts/build_app_icons.py`, e2e만 `backend/.venv/bin/python -m pytest e2e/test_t32_webapp.py -q`(약 25초, 포트 8014), 백엔드 `backend/.venv/bin/python -m pytest backend/tests/test_static_webapp.py -q`, 배포본 웹앱 확인 `backend/.venv/bin/python -m pytest e2e_deployed/test_deployed_webapp.py -rA`
- T53: e2e만 `backend/.venv/bin/python -m pytest e2e/test_t53_warmup.py -q`(약 2분 30초, 시작 때 프런트 빌드 1회, 포트 8016·8017. 전체 e2e 전에도 두 포트를 비운다), 백엔드 `backend/.venv/bin/python -m pytest backend/tests/test_warmup.py -q`(약 16초, real 2건 포함), 배포 실측 `backend/.venv/bin/python e2e_deployed/t53_wake_measure.py init --set <묶음>` → `run --set <묶음> --wait --network <이름>`(한 회씩, 원인 측정 `diag-a` 3회·C8 재측정 `c8-2` 10회) → `report --set <묶음>` → `close --set <묶음>`(DEC-405~407·424·427. 측정 기간에는 `e2e_deployed` 전체를 돌리지 않는다)
- T54: e2e만 `backend/.venv/bin/python -m pytest e2e/test_t54_prefetch.py -q`(약 50초, 포트 8000·5173), 서버 없는 반례만 `-k "mock and not delay"`, 백엔드 `backend/.venv/bin/python -m pytest backend/tests/test_prefetch.py -m "not real" -q`, 로그 집계 `backend/.venv/bin/python scripts/prefetch_stats.py <로그>`(테스트 `scripts/test_prefetch_stats.py`), C6 본 측정 `backend/.venv/bin/python e2e/t54_wait_sim.py`(단독 실행, 포트 8019, CPU·스레드 4, 읽기 시간만 35분, `docs/evidence/T54/e2e/c6/`에 `rows.jsonl`이 있으면 멈춤), 배포본 로그 수집 `backend/.venv/bin/python e2e_deployed/t54_collect_log.py <읽은 사본.pdf>`(승인 뒤, 읽기 직후. DEC-435). `e2e`와 `e2e_deployed`는 한 pytest 명령에 함께 넣지 않는다(수집 오류)
- T40: e2e만 `backend/.venv/bin/python -m pytest e2e/test_t40_reuse.py -q`(10건, 약 2분 45초, 포트 8013, 프런트 빌드 2회 포함. 커밋 383a55d가 없는 얕은 복제에서는 C2·C3 1건을 건너뜀)
- T42: e2e만 `backend/.venv/bin/python -m pytest e2e/test_t42_offline.py -q`(24건, 약 4분, 시작 때 프런트 빌드, 포트 8018·8019. 전체 e2e 전에도 두 포트를 비운다), 단위 `npm --prefix frontend test -- src/app/offline.test.ts src/app/sw.test.ts src/app/Offline.test.tsx src/ui/OfflineNotices.test.tsx`, 배포본 `backend/.venv/bin/python -m pytest e2e_deployed/test_deployed_offline.py -rA`(업로드·변환 0)
- 메모리가 작은 기기(WSL2 7.7GB)에서 전체 e2e: 한 번에 돌리면 변환 서버 둘과 Chrome이 겹쳐 여유 메모리가 200MB대까지 떨어진다. 파일별로 나눠 `systemd-run --user --scope -p MemoryMax=3000M -p MemorySwapMax=0 nice -n 15 backend/.venv/bin/python -m pytest <파일>`로 돌린다. `test_t25_auth_retention.py`(`q_r2_auth_1 and not unset` / `unset or notice` / `q_r2_retention`)와 `test_t53_warmup.py`(`only_after_login` / `not only_after_login`)는 `-k`로 나눠 서버가 하나씩만 뜨게 한다. `test_t17_upload_notice.py`는 혼자 돌리면 첫 테스트가 실패하므로(순서 의존, T40 전부터, 서버 준비 로그 파일이 그 사이 생김) `e2e/test_smoke.py e2e/test_t17_upload_notice.py`로 함께 돌린다. rc 143은 상한에 걸린 것이며 판정이 아니다

## 9. 디자인 라운드와 디자인 검토

외부 디자이너 진입점은 `docs/design/README.md`, 구현된 디자인 기준은 `docs/design/DESIGN.md`, 라운드 명세는 `docs/design/rounds/DR-NN-*.md`다(DEC-115).

- Planner 호출 조건: 승인된 디자인 라운드(`docs/design/rounds/DR-NN-*.md`, 상태 `승인`)를 구현할 때. 지시서는 라운드 파일을 범위로 삼고, 라운드의 "디자인 검토 체크리스트"를 완료 조건 "디자인 검토"로 옮긴다
- Generator: 화면 모양(CSS·마크업·아이콘·문구)을 바꾸는 작업이면 `docs/design/DESIGN.md`와 지시서가 가리키는 라운드 파일도 읽는다. 두 문서에 없는 디자인 값을 새로 정하지 않는다.
- **디자인 검토**: 디자인 라운드를 구현한 작업은 완료 조건에 "디자인 검토"가 있다. 사람(PO)이 라운드의 체크리스트로 확인하는 항목이라 Evaluator는 NOT TESTED로 남긴다. PO가 결과를 알려 주면 Orchestrator가 `PROGRESS.md` 평가 기록에 `디자인 검토: PASS|FAIL (검토자, 일자, 환경)`을 적는다. PASS 기록 전에는 `done`이 아니다. FAIL이면 4번 재작업 루프를 따른다.
- **디자인 문서 갱신**: 디자인 라운드 작업을 `done`으로 바꾼 직후 Orchestrator가 `docs/design/DESIGN.md`(구현된 값, §0 현재 상태와 인계, 변경 이력)와 라운드 파일의 상태(`적용됨 (Txx)`)를 갱신한다.
- 디자인 변경은 라운드 파일과 DEC 없이 코드에 넣지 않는다(작업 루프 밖 PR 포함). `docs/design/DESIGN.md`에는 `main`에 구현된 값만 쓰고, 제안 값은 라운드 파일에만 둔다.

| 단계 | 누가 | 무엇을 |
|---|---|---|
| 지시서 | Planner | 라운드의 체크리스트를 완료 조건 `디자인 검토(사람 확인, PO)`로 옮김 |
| 평가 | Evaluator | 자동으로 잴 수 있는 항목은 판정, 사람 검토는 `NOT TESTED (사람 확인)` |
| 검토 | PO | 390px(필요하면 실기기)에서 체크리스트 확인, 결과를 Orchestrator에 전달 |
| 기록 | Orchestrator | `PROGRESS.md` 평가 기록에 `디자인 검토: PASS|FAIL (검토자, 일자, 환경)` |
| 완료 | Orchestrator | 전체 PASS일 때만 `done` → DESIGN.md·라운드 상태 갱신 |

기존 규칙(NOT TESTED가 하나라도 있으면 `done` 아님)을 그대로 쓰므로 새 상태 값이 필요 없다. 디자인 검토 대기도 §2의 사람 확인 대기 규칙(DEC-116)을 따른다.

## 10. CLAUDE.md에서 옮긴 규칙 세부

CLAUDE.md에는 한 줄 요약만 남기고 원문을 여기에 그대로 둔다(DEC-133). 아키텍처 요약:

요약: 브라우저(React+PDF.js) ↔ FastAPI(`POST /api/documents`, `POST .../segments`, assets, log). 파서에는 **요청 구간만 담은 임시 PDF**를 넘긴다. 캐시 키는 `(documentId, parserVersion, start, end)`. 변환 로그(JSONL)가 검증 근거다.

개발 규칙
- **WIP=1**: `docs/PROGRESS.md`에서 `in_progress`는 한 번에 하나. 완료 전 다른 작업 착수는 `docs/HARNESS.md`의 사람 확인 대기 전환 조건에서만 허용한다.
- 작업 시작·종료 시 `PROGRESS.md`를 갱신한다.
- 모든 Must는 `PLAN.md`의 작업과 `QUALITY.md`의 검증 ID에 연결되어 있어야 한다. 연결 없는 기능 추가 금지.
- 불필요한 기능·과도한 아키텍처 금지 (DB, 큐, 인증, 배포 구성 등 없음). PRD의 후속 구상은 구현하지 않는다. (R2 예외, DEC-145·146: Railway 서비스 1개 배포와 공유 비밀번호 1개는 허용. DB·큐·계정·영구 볼륨은 여전히 없음.)
- PRD와 충돌하거나 애매하면 임의로 판단하지 말고 `DECISION.md`에 기록하고, 가장 엄격한 해석을 따른다.

의사결정 기록 규칙 (PRD 작성자는 다른 교육생이다. 이 문서가 PRD 보완 요청서가 된다)
- 이 프로젝트는 다른 교육생이 쓴 PRD를 기반으로 한다. **PRD를 수정하지 않는다.** 모호·누락·충돌은 임의로 정하고 끝내지 말고 `docs/DECISION.md`에 기록한다.
- **기록 대상**: PRD에 없는 기능·요구사항 / 여러 가지로 해석되는 요구사항 / 서로 충돌하는 요구사항 / 누락된 예외 처리·사용자 행동 / 개발자·Claude Code가 임의로 정한 기능·구현 방식 / 기술적 제약으로 바꾼 요구사항 / PRD 작성자 확인이 필요한 사항. 단순 코드 오류·일반 디버깅은 기록하지 않는다.
- **형식**: `DEC-nnn`(다음 번호를 이어서) 항목마다 Related Requirement · Issue · Options · Decision · Reason · Impact · Status 7개를 모두 쓴다. Status는 `확인 대기` / `승인` / `수정 필요`. `승인`은 사람이 명시적으로 승인한 것만(괄호에 승인자·일자). 목록 표와 부록 B(PRD 작성자 답변표)도 함께 갱신한다.
- **진행**: 진행에 필요하면 합리적 가정으로 **임시 구현**하고 기록한다. **핵심 기능·보안·비용에 중대한 영향을 주는 사항은 임의로 확정하지 않는다** — 임시안과 위험을 적고 사용자에게 올린다.
- **시점**: 결정을 내린 작업 안에서. 작업을 `done`으로 바꾸기 전에 그 작업에서 생긴 결정이 모두 기록되어 있어야 한다 (Orchestrator가 확인). Claude Code가 임의로 판단한 사항도 기록한다.
- **보고**: 작업 완료 보고에 이번에 새로 생긴 `확인 대기` 항목을 ID와 한 줄로 알린다.
- `scripts/init_check.py`가 DECISION.md의 형식(필드 누락·Status 값·목록과 본문 일치·ID 중복)을 점검한다.
- 외부 LLM API를 호출하지 않는다. 누락된 내용을 생성해 채우지 않는다.

변환 규칙
- **전체 PDF 선변환 금지.** 첫 구간은 1–5쪽만 실제 변환한다. 다음 구간은 사용자가 누르거나, 현재 구간을 정한 비율(70%, DEC-378)만큼 읽었을 때 바로 다음 한 구간만 변환한다(6–10쪽, 마지막은 11쪽). 두 구간 이상 앞선 준비는 하지 않는다(R3-013, DEC-377·385·386).
- 파일 열기·총 쪽수 조회(`open`)는 변환이 아니다. 별도 이벤트로 센다.
- 같은 세션 되읽기·북마크 저장·목록 열기·설정 변경·원본 왕복은 추가 변환 0회.

검증 규칙
- **Real과 Mock을 구분한다.** 제품 인수는 실제 샘플 PDF + 실제 파서 + 실제 브라우저(R)만 인정. Mock(M)은 통과해도 인수 증거가 아니며, `done` 조건이 아니다.
- 11쪽 예제 PDF(`samples/sample-11p.pdf`)와 독립 정답표(`samples/sample-11p.answer.json`)가 있다(T01 완료). 정답표는 **파서 실행 전에 작성**하고, 파서 출력으로 정답표를 고치지 않는다.
- 합격 판정은 정답표 대조와 파서 로그(요청 범위·실제 처리 쪽·캐시 적중)로 한다. 화면이 맞아 보이는 것은 증거가 아니다.
- 390px 세로 화면 본문 가로 넘침 0px. 24px·2.0배 등 모든 글꼴·크기·줄 간격 조합에서 잘림·겹침 없음. 360px·실기기는 별도 기록, 수행하지 않았으면 "미수행"으로 쓴다.
- 시연·검증에는 자체 제작했거나 사용 권한이 있는 PDF만 쓴다. 로그에는 문서 ID와 처리 쪽수만 남기고 PDF 원문은 담지 않는다.
- 상태(준비 중·완료·실패)는 색이 아닌 글자로 표시하고 선택한 언어로 보조기기에 알린다. 언어 전환은 UI 문구에만 적용하고 PDF 본문은 원문 그대로.
- 테스트가 실패하거나 단계를 건너뛰었다면 그대로 보고한다.
