# 개발 하네스 (메인 세션 Orchestrator · Planner · Generator · Evaluator)

`CLAUDE.md`가 `@docs/HARNESS.md`로 불러오므로 세션이 시작될 때 자동으로 로드된다(DEC-124·125). 메인 Claude Code 세션이 곧 Orchestrator다. 평소에는 제약 없이 일하고, 작업(T-ID)을 진행할 때 이 절차를 따른다. 이 문서와 `docs/PLAN.md`가 다르면 PLAN이 우선하며 차이를 사용자에게 알린다.

## 1. 역할

| 역할 | 정의 파일 | 호출 시점 | 하는 일 | 하지 않는 일 |
|---|---|---|---|---|
| Orchestrator | 메인 세션 | 항상 | 작업 선택·착수, 승인 질문, 위임, 취합, 공용 기록, `done` 판단 | 제품 구현 코드 작성(소규모 환경 확인 제외), 완료 조건 완화 |
| Planner | `.claude/agents/planner.md` | 추가 설계가 필요할 때만 | 작업 정의·분할, `docs/tasks/<ID>.md` 지시서, 새 DEC | 구현 코드 수정, 완료 조건 완화, `done` 처리 |
| Generator | `generator-frontend.md`·`generator-backend.md` | 모든 작업 | `PLAN.md` 작업 정의대로 구현 + 테스트, 결과를 응답으로 보고 | 범위 확장, 검증된 파서 변경, 합격 선언 |
| Evaluator | `evaluator-static.md`·`evaluator-unit.md`·`evaluator-e2e.md` | 모든 작업 | 해당 작업 관련 검증, PASS/FAIL/NOT TESTED 판정 | 구현 코드 수정, 실행 안 한 것을 PASS 처리 |

전문 역할 6개에는 모델을 지정하지 않고 `Agent` 도구를 주지 않는다(재위임 금지). 공용 기록(`docs/PROGRESS.md`·`QUALITY.md`·`COMPOUND.md`·`DECISION.md`·`docs/tasks/<ID>.md`·`CLAUDE.md`·이 문서)은 메인 세션만 쓴다. 예외로 Planner는 지시서·새 DEC·PLAN 작업 정의를 쓴다.

## 2. 작업 흐름 (Planner → Generator → Evaluator, WIP=1)
0. **정본**: `PLAN.md`의 작업 순서와 완료 조건. 비용 절감을 이유로 줄이거나 바꾸지 않는다.
1. **착수**: `PROGRESS.md`에서 선행 작업이 `done`인 다음 `todo` 하나를 고른다. 설치·네트워크·비용·미확정 핵심 결정처럼 승인이 필요한 것이 보이면 먼저 묻는다. 착수할 수 있으면 메인 세션이 `in_progress`와 "현재 작업" 칸을 갱신한다. 이미 `in_progress`인 작업의 재설계·재작업은 상태를 유지한다.
2. **Generator**: 가장 먼저 `docs/COMPOUND.md`를 읽는다(필수). 그다음 `PLAN.md`의 해당 작업, `QUALITY.md`의 해당 ID, `ARCHITECTURE.md`의 해당 절, 관련 DEC만 읽고 구현한다. 지시서가 있으면 그 범위를 따른다. 승인 필요 항목을 발견하면 멈추고 보고한다.
3. **Evaluator**: 구현이 끝나면 독립 검증을 시작한다. 최초 호출에는 Generator 보고 없이 작업 ID만 준다.
4. **FAIL이면 수정·재검증 루프**(상태 `in_progress` 유지): Evaluator의 FAIL 항목과 수정 요구를 담당 Generator에 그대로 전달하고, Generator는 그 항목만 고친다. Evaluator는 FAIL 항목과 영향받는 회귀만 다시 판정한다. 같은 작업에서 **전체 FAIL 라운드가 3회**(3회 FAIL)면 멈추고 원인·선택지를 사용자에게 보고한다. 설계 오류가 의심되면 Planner를 부른다.
5. **PASS 이후에만 `done`**: 모든 완료 조건이 PASS일 때만 전체 PASS다. FAIL이나 NOT TESTED가 하나라도 있으면 `done`이 아니다(NOT TESTED는 사용자에게 알린다). `done` 직전에 평가 기록을 읽어 ① 전체 PASS ② 의사결정 기록 점검 통과를 확인하고 ③ 새 `확인 대기` 항목을 알린다. 테스트·`init_check`·e2e를 다시 돌리지 않는다(구체적 의심이 있으면 이유를 말하고 예외로 한다).
6. `done` 직후 1로 돌아간다. 완료 전에는 다음 작업을 시작하지 않는다. 유일한 예외는 아래 사람 확인 대기 전환이다.

**사람 확인 대기 전환(DEC-116)**: 필수 자동 검증이 모두 PASS이고 미해결 FAIL 없이 지정된 사람 확인만 남았을 때, 사용자가 명시 승인하면 이전 작업을 `blocked`로 옮기고 독립 작업 하나를 진행할 수 있다. `PROGRESS.md`에 마지막 평가·근거 위치·누적 FAIL·남은 항목·확인 주체·재개 조건을 남긴다. `blocked`는 PASS도 선행 조건 충족도 아니다. 활성 작업 중 들어온 사람 확인은 증거만 보관하고, WIP가 비면 같은 ID로 재개해 변경 영향이 있는 항목만 재검증한다.

**Planner 호출 조건**(해당하지 않으면 부르지 않는다. task-pipeline 안에서는 부르지 않는다): `PLAN.md`에 없는 새 작업·분할 / `ARCHITECTURE.md`와 어긋나는 API·데이터 모델·UI 동작 / 임시안 없는 PRD 모호·충돌 / 같은 작업 3회 FAIL 또는 지시서·설계 오류 의심 / 사용자의 새 방향.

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
| `STOPPED_PLANNER` | Generator 또는 Evaluator가 설계 문제를 알렸다(DEC-123). Planner를 부르고 지시서가 바뀐 뒤 사용자 지시로 재개한다. 이 라운드는 FAIL 수에 넣지 않는다 |
| `STOPPED_ROUTING` | FAIL 담당 Generator를 정할 수 없다. 담당을 정해 `rework`에 넣고 사용자 지시로 재개한다 |
| `INVALID_ARGS` | 에이전트 호출 0회. args를 고쳐 다시 실행한다(DEC-122) |

**재개**: 이전 반환값의 `resume_hint`를 초안으로 쓰고 사용자 지시에 맞게 고친다. 재개에도 새 사용자 지시가 필요하다. `remarks`에 `COMPOUND 확인함` 누락이 있으면 기록에 남기고, 보류(`held`)는 NOT TESTED로 기록한다. `rework`에는 기록된 FAIL 라운드의 Evaluator FAIL 항목과 원문만 넣는다. 메인 세션이 수정 요구를 새로 짓거나, 평가 이력이 없는 작업에 `rework`·`recheck`를 쓰지 않는다.

**기록 순서**: 반환마다 그 반환의 구현 보고와 평가 라운드를 함께 기록하고 사용자에게 알린 뒤에만 재개·재실행한다(DEC-120). 미리 재개 지시를 받았어도 순서는 같다. 여러 반환을 묶어 나중에 기록하지 않는다. 승인 대기(`STOPPED_APPROVAL`) 뒤 Generator 재개 구간은 `재작업 N`이 아니라 `승인 뒤 재개 N`으로 적는다(`재작업`은 FAIL 대응만). `done` 전에는 그 작업의 첫 평가가 작업 ID만 받은 최초 평가였는지 `rounds` 원문으로 확인한다.

## 7. 문서 규칙과 경계
- 변경 없는 문서를 다시 쓰지 않는다(부분 편집만). 에이전트 보고는 변경 사항·경로·ID 중심으로 짧게 쓰고 지시서·보고 전문을 다시 붙이지 않는다. 평가 정본은 `PROGRESS.md`다.
- `init_check --parser`는 파서·변환 코드가 바뀐 작업 직후와 T12에서만 돌린다.
- **경계(DEC-118)**: 역할별 쓰기 경로·민감 파일 읽기·Bash 범위는 지시문 수준의 경계이며 실행기가 강제하지 않는다. 강제되는 것은 각 역할의 `tools` 노출과 사용자의 Claude Code 기본 권한 확인뿐이다. 그래서 workflow 전후 해시 대조와 Evaluator의 변경 범위 점검을 빠뜨리지 않는다.
