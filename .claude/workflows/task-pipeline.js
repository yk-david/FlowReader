export const meta = {
  name: 'task-pipeline',
  description: 'FlowReader 작업 하나를 Generator(frontend·backend) → Evaluator 3종 병렬 → 취합 판정 → FAIL 재작업 루프로 진행한다. 공용 기록은 쓰지 않고 구조화된 결과만 반환한다. 승인 필요·DEC 기록 필요(Generator dec_drafts, DEC-359)·Planner 필요·누적 전체 FAIL 3회면 멈춰 반환한다.',
  whenToUse: '사용자가 해당 작업 ID의 task-pipeline 실행 또는 재개를 명시 지시했거나 확인 질문에 동의했을 때만(DEC-119). 호출 전에 공용 기록 해시를 남기고, 반환 뒤에는 CLAUDE.md가 불러오는 docs/HARNESS.md의 반환 상태별 처리와 1회 기록을 따른다. args: {task_id: "T20", generators?: [{role: "generator-frontend"|"generator-backend", scope: "담당 파일·완료 조건", contract?: "공유 API·오류 계약"}], parallel?: true, integration_owner?: "generator-frontend"|"generator-backend", rework?: {"generator-frontend"?: [{id, fix_request, evidence?}] 또는 "Evaluator 원문"} (평가 FAIL 이력이 있을 때만: prior_fail_rounds ≥ 1과 recheck 필수, 없으면 INVALID_ARGS), prior_fail_rounds?: 0, verify_only?: false, recheck?: {"evaluator-static"?: {fail_items?: [], owned_fail_items?: [], regression?: [], changed_files?: []}, ...}} (owned_fail_items: 그 역할이 직전 라운드에 FAIL·NOT TESTED·CONFLICT로 남겨 다시 판정해야 하는 ID. 없으면 fail_items 전체를 그 역할 몫으로 본다)',
  phases: [
    { title: 'Generate', detail: 'generator-frontend · generator-backend 구현 또는 재작업' },
    { title: 'Integrate', detail: 'integration_owner 하나가 양쪽 구현 뒤 통합 확인' },
    { title: 'Evaluate', detail: 'evaluator-static · evaluator-unit · evaluator-e2e 병렬' },
    { title: 'Solo', detail: '보류 항목이 있는 역할만 단독 재호출 1회' },
    { title: 'Verdict', detail: 'FAIL 우선 · CONFLICT · PARTIAL · PASS 취합' },
  ],
}

// ---------------------------------------------------------------- 고정 상수 (args로 바꿀 수 없음)
const GENERATORS = ['generator-frontend', 'generator-backend']
const EVALUATORS = ['evaluator-static', 'evaluator-unit', 'evaluator-e2e']
const FAIL_LIMIT = 3
const VERDICTS = ['PASS', 'FAIL', 'NOT TESTED']
const RM = ['R', 'M']
const KNOWN_ARGS = ['task_id', 'generators', 'parallel', 'integration_owner', 'rework', 'prior_fail_rounds', 'verify_only', 'recheck']

// 모든 프롬프트 끝에 붙는 고정 문구. 작업별 내용이 들어가지 않는다.
const WRITE_BAN = [
  '[기록 금지] `docs/PROGRESS.md`·`docs/QUALITY.md`·`docs/COMPOUND.md`·`docs/DECISION.md`·`docs/tasks/*`·`CLAUDE.md`를 쓰지 마라. 결과·보고·DEC 초안·교훈은 응답으로만 돌려준다. 다른 역할을 호출하지 마라.',
  '[응답 형식] 응답의 마지막에 네 역할 정의의 "응답 끝 JSON 블록" 형식대로 ```json 코드 블록 하나를 두고, 그 뒤에는 아무것도 쓰지 마라: {task_id, role, items:[{id, verdict:"PASS"|"FAIL"|"NOT TESTED", rm:"R"|"M", evidence, fix_request?}], held:[], needs_approval:[], needs_planner:null|"사유", compound_line?}. Generator는 dec_drafts:[{title, decision}]도 반드시 둔다(이번에 코드·문서에 넣은 새 결정 전부, 없으면 []). 블록이 없거나 형식이 틀리면 이 응답은 판정 근거로 쓰이지 않는다.',
].join('\n')

// ---------------------------------------------------------------- 순수 함수
const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)
const asText = (v) => (typeof v === 'string' ? v : v == null ? '' : JSON.stringify(v))

function extractJson(raw) {
  const text = asText(raw)
  const re = /```json\s*\n([\s\S]*?)```/g
  let m
  let last = null
  while ((m = re.exec(text)) !== null) last = m[1]
  if (last === null) return { ok: false, error: '응답 끝 JSON 블록 없음' }
  try {
    return { ok: true, value: JSON.parse(last) }
  } catch (e) {
    return { ok: false, error: `JSON 파싱 실패: ${String(e && e.message ? e.message : e)}` }
  }
}

// 고정 스키마 검사. 하나라도 어긋나면 그 역할 응답 전체를 판정 근거에서 뺀다.
function validate(json, taskId, role) {
  if (!isObj(json)) return 'JSON이 객체가 아님'
  if (json.task_id !== taskId) return `task_id 불일치(${asText(json.task_id)})`
  if (json.role !== role) return `role 불일치(${asText(json.role)})`
  if (!Array.isArray(json.items)) return 'items 배열 없음'
  for (const it of json.items) {
    if (!isObj(it) || typeof it.id !== 'string' || !it.id) return 'items[].id 누락'
    if (!VERDICTS.includes(it.verdict)) return `items[${it.id}].verdict 값 오류`
    if (!RM.includes(it.rm)) return `items[${it.id}].rm 값 오류`
  }
  if (!Array.isArray(json.held)) return 'held 배열 없음'
  if (!Array.isArray(json.needs_approval)) return 'needs_approval 배열 없음'
  if (!(json.needs_planner === null || typeof json.needs_planner === 'string')) return 'needs_planner는 null 또는 문자열'
  // DEC-359: Generator는 새 결정 초안을 dec_drafts로 따로 낸다(없으면 []). 평가 전에 메인 세션이 기록하게 하려는 신호다.
  if (GENERATORS.includes(role)) {
    if (!Array.isArray(json.dec_drafts)) return 'dec_drafts 배열 없음(새 결정이 없으면 [])'
    for (const d of json.dec_drafts) if (!(typeof d === 'string' ? d : isObj(d) && typeof d.title === 'string' && d.title)) return 'dec_drafts[] 항목은 {title, decision} 또는 문자열'
  }
  return null
}

function heldIds(held) {
  return held.map((h) => (isObj(h) ? asText(h.id) : asText(h))).filter(Boolean)
}

// 에이전트 호출: 허용된 역할 이름과 label·phase만 넘긴다(모델·격리·작업 위치 등 추가 인자 없음).
async function call(role, prompt, label, phaseName) {
  if (!GENERATORS.includes(role) && !EVALUATORS.includes(role)) throw new Error(`허용되지 않은 역할: ${role}`)
  let raw = null
  let error = null
  try {
    raw = await agent(prompt, { agentType: role, label, phase: phaseName })
  } catch (e) {
    error = `호출 오류: ${String(e && e.message ? e.message : e)}`
  }
  const res = { role, label, raw: raw == null ? null : asText(raw), json: null, valid: false, error }
  if (!error) {
    if (raw == null || asText(raw) === '') res.error = '결과 없이 끝남'
    else {
      const p = extractJson(raw)
      if (!p.ok) res.error = p.error
      else {
        res.json = p.value
        const bad = validate(p.value, args_task_id(), role)
        if (bad) res.error = bad
        else res.valid = true
      }
    }
  }
  return res
}

// ---------------------------------------------------------------- args 검사
const A = isObj(args) ? args : {}
function args_task_id() {
  return A.task_id
}
const remarks = []
const argErrors = []
if (typeof A.task_id !== 'string' || !/^T\d+[a-z]?$/.test(A.task_id)) argErrors.push('task_id가 필요하다(예: "T20")')
for (const k of Object.keys(A)) if (!KNOWN_ARGS.includes(k)) remarks.push(`무시한 args 키: ${k} (역할 목록·FAIL 상한·모델은 args로 바꿀 수 없다)`)
const genSpecs = Array.isArray(A.generators) ? A.generators : []
if (A.generators !== undefined && !Array.isArray(A.generators)) argErrors.push('generators는 배열이어야 한다')
const seen = new Set()
for (const g of genSpecs) {
  if (!isObj(g) || !GENERATORS.includes(g.role)) argErrors.push(`generators[].role은 ${GENERATORS.join('·')} 중 하나여야 한다`)
  else if (seen.has(g.role)) argErrors.push(`generators에 ${g.role}가 중복됨`)
  else seen.add(g.role)
}
const parallelGen = A.parallel !== false
const integrationOwner = A.integration_owner == null ? null : A.integration_owner
if (integrationOwner !== null && !GENERATORS.includes(integrationOwner)) argErrors.push('integration_owner는 generator-frontend 또는 generator-backend')
const priorFail = A.prior_fail_rounds == null ? 0 : A.prior_fail_rounds
if (!Number.isInteger(priorFail) || priorFail < 0) argErrors.push('prior_fail_rounds는 0 이상의 정수')
const verifyOnly = A.verify_only === true
const reworkArg = A.rework == null ? null : A.rework
if (reworkArg !== null) {
  if (!isObj(reworkArg)) argErrors.push('rework는 {"generator-…": [...] 또는 "원문"} 객체')
  else for (const k of Object.keys(reworkArg)) if (!GENERATORS.includes(k)) argErrors.push(`rework 키 ${k}는 허용 역할이 아님`)
}
const recheckArg = A.recheck == null ? null : A.recheck
if (recheckArg !== null) {
  if (!isObj(recheckArg)) argErrors.push('recheck는 역할별 객체')
  else for (const k of Object.keys(recheckArg)) if (!EVALUATORS.includes(k)) argErrors.push(`recheck 키 ${k}는 허용 역할이 아님`)
}
if (verifyOnly && reworkArg) argErrors.push('verify_only와 rework를 함께 쓸 수 없다')
// 평가 이력 없는 rework 금지(DEC-129 초안): rework는 기록된 FAIL 평가 라운드 뒤에만 온다.
// 그 신호는 prior_fail_rounds ≥ 1과 비어 있지 않은 recheck 둘 다다. 하나라도 없으면 최초 평가가
// 재검증 프롬프트로 바뀌지 않도록 에이전트 호출 없이 INVALID_ARGS로 멈춘다(generators 동반 여부와 무관).
if (reworkArg !== null) {
  if (!(Number.isInteger(priorFail) && priorFail >= 1)) argErrors.push('rework는 평가 FAIL 이력이 있을 때만 쓴다: prior_fail_rounds ≥ 1이 필요하다(평가 이력 없는 작업은 generators로 최초 실행)')
  if (!(isObj(recheckArg) && Object.keys(recheckArg).length > 0)) argErrors.push('rework는 이전 FAIL 라운드의 resume_hint.recheck와 함께만 쓴다(평가 이력 없는 작업은 generators로 최초 실행)')
}
if (!verifyOnly && !reworkArg && genSpecs.length === 0) argErrors.push('verify_only가 아니면 generators 또는 rework가 필요하다')

const TASK = A.task_id
const rounds = []
const heldAll = []
const pendingApprovals = []
const decDrafts = []
let failRoundsThisRun = 0

function finish(status, resumeHint) {
  return {
    task_id: TASK,
    status,
    rounds,
    fail_rounds_this_run: failRoundsThisRun,
    fail_rounds_total: (Number.isInteger(priorFail) ? priorFail : 0) + failRoundsThisRun,
    pending_approvals: pendingApprovals,
    dec_drafts: decDrafts,
    held: heldAll,
    remarks,
    resume_hint: resumeHint === undefined ? null : resumeHint,
  }
}

if (argErrors.length) {
  remarks.push(...argErrors)
  return finish('INVALID_ARGS', null)
}
if (priorFail >= FAIL_LIMIT) {
  remarks.push(`누적 전체 FAIL ${priorFail}회 — 상한 ${FAIL_LIMIT}회에 이미 도달해 호출하지 않음`)
  return finish('STOPPED_FAIL_LIMIT', null)
}

// ---------------------------------------------------------------- 프롬프트
const scopeOf = (role) => {
  const g = genSpecs.find((x) => x.role === role)
  return g ? g : null
}

function genPrompt(role, previous) {
  const g = scopeOf(role)
  const parts = [`작업 ID: ${TASK}`, `역할: ${role}`, '', '[담당 범위·완료 조건]', asText(g && g.scope) || '(전달 없음 — docs/tasks/<작업ID>.md의 배정을 따른다)']
  if (g && g.contract) parts.push('', '[공유 계약]', asText(g.contract))
  if (integrationOwner) parts.push('', `[통합 확인 담당] ${integrationOwner} (양쪽 구현 뒤 따로 호출된다. 이번 호출에서는 실제 서버를 함께 띄우지 마라)`)
  if (previous) parts.push('', '[앞 Generator 응답 원문 — 순차 모드]', previous)
  parts.push('', '이 작업에서 네 몫을 구현하라. 응답 본문에 "COMPOUND 확인함" 줄을 써라.', '', WRITE_BAN)
  return parts.join('\n')
}

function reworkPrompt(role, failItems, n) {
  const g = scopeOf(role)
  const body = typeof failItems === 'string' ? failItems : JSON.stringify(failItems, null, 2)
  return [
    `작업 ID: ${TASK}`,
    `역할: ${role}`,
    `재작업 ${n}`,
    '',
    '[담당 범위]',
    asText(g && g.scope) || '(전달 없음 — docs/tasks/<작업ID>.md의 배정을 따른다)',
    '',
    '[고칠 FAIL 항목과 수정 요구사항 — Evaluator 원문]',
    body,
    '',
    '위 FAIL 항목만 고쳐라. 이미 PASS인 부분과 범위를 건드리지 마라. 테스트를 약하게 바꾸지 마라. 응답에 `재작업 N` 절(고친 항목·변경 파일·다시 돌린 명령과 결과), FAIL별 해결·규칙 초안, "COMPOUND 확인함" 줄을 써라.',
    '',
    WRITE_BAN,
  ].join('\n')
}

function integrationPrompt(role) {
  return [
    `작업 ID: ${TASK}`,
    `역할: ${role} (통합 확인 담당)`,
    '',
    '양쪽 Generator 구현이 끝났다. 실제 서버·브라우저가 필요한 공용 통합 확인만 실행하고 결과를 보고하라. 구현 범위를 넓히지 마라. 포트 8000·5173이 점유돼 있으면 기존 서버를 끄지 말고 보고하라.',
    '',
    WRITE_BAN,
  ].join('\n')
}

// 최초 평가: 작업 ID와 고정 문구만. Generator 보고·변경 목록을 넣지 않는다.
function initialEvalPrompt() {
  return `작업 ID: ${TASK}\n\n${WRITE_BAN}`
}

function recheckEvalPrompt(role, rc) {
  const r = isObj(rc) ? rc : {}
  return [
    `작업 ID: ${TASK}`,
    '[재검증 라운드]',
    `FAIL 항목: ${JSON.stringify(r.fail_items || [])}`,
    `영향 회귀 대상: ${JSON.stringify(r.regression || [])}`,
    `변경 파일: ${JSON.stringify(r.changed_files || [])}`,
    '',
    'FAIL 항목 중 네 몫은 모두 다시 실행하라. 영향 회귀 대상 중 네 몫은 다시 실행하거나, 실행하지 않고 PASS를 유지하려면 그 항목을 items에 다시 넣고 evidence에 이전 라운드 증거 위치와 영향 없음 근거를 적어라. 빠진 회귀 대상은 NOT TESTED로 처리된다.',
    '',
    WRITE_BAN,
  ].join('\n')
}

function soloPrompt(role, ids) {
  return [
    `작업 ID: ${TASK}`,
    '[단독 재호출]',
    `병렬 단계에서 네가 보류한 항목: ${JSON.stringify(ids)}`,
    '',
    '지금은 다른 평가 역할이 돌지 않는다. 보류한 항목만 실행해 판정하라. 여전히 실행할 수 없으면 held에 다시 적어라(NOT TESTED로 처리된다).',
    '',
    WRITE_BAN,
  ].join('\n')
}

// ---------------------------------------------------------------- 단계
function approvalsOf(results) {
  const out = []
  for (const r of results) if (r.valid) for (const a of r.json.needs_approval) out.push({ role: r.role, label: r.label, item: asText(a) })
  return out
}

// DEC-359: Generator·통합 응답의 dec_drafts를 모은다. 응답이 무효(dec_drafts 누락 포함)면 초안 유무를 알 수 없으므로
// 표시 항목을 넣어 평가 전에 멈추게 한다(메인 세션이 보고 원문에서 결정을 확인한다).
function draftsOf(results, n) {
  const out = []
  for (const r of results) {
    if (!r) continue
    if (!r.valid) out.push({ round: n, role: r.role, label: r.label, draft: `응답 무효(${r.error}) — 보고 원문에서 DEC 초안 확인 필요` })
    else for (const d of r.json.dec_drafts) out.push({ round: n, role: r.role, label: r.label, draft: d })
  }
  return out
}

// needs_planner가 문자열인 응답. 어느 역할(label)이 무슨 사유로 요청했는지 남긴다.
function plannersOf(results) {
  return results.filter((r) => r && r.valid && r.json.needs_planner).map((r) => ({ role: r.role, label: r.label, reason: r.json.needs_planner }))
}

async function runGenerators(round, mode, failByRole) {
  phase('Generate')
  let roles
  if (mode === 'rework') roles = GENERATORS.filter((r) => failByRole[r] !== undefined)
  else roles = genSpecs.map((g) => g.role)
  const results = []
  if (parallelGen) {
    const thunks = roles.map((role) => () =>
      call(role, mode === 'rework' ? reworkPrompt(role, failByRole[role], round.n) : genPrompt(role, null), `${role} #${round.n}`, 'Generate'))
    results.push(...(await parallel(thunks)))
  } else {
    let previous = null
    for (const role of roles) {
      const res = await call(role, mode === 'rework' ? reworkPrompt(role, failByRole[role], round.n) : genPrompt(role, previous), `${role} #${round.n}`, 'Generate')
      results.push(res)
      if (approvalsOf([res]).length || (res.valid && res.json.needs_planner)) break
      previous = res.raw
    }
  }
  round.generators.push(...results)
  for (const r of results) {
    if (!r.raw || !r.raw.includes('COMPOUND 확인함')) remarks.push(`#${round.n} ${r.role}: 응답에 "COMPOUND 확인함" 줄 없음`)
    if (!r.valid) remarks.push(`#${round.n} ${r.role}: ${r.error}`)
    else for (const h of r.json.held) heldAll.push({ round: round.n, role: r.role, held: h })
  }
  const appr = approvalsOf(results)
  if (appr.length) return { stop: 'STOPPED_APPROVAL', approvals: appr }
  const planner = results.filter((r) => r.valid && r.json.needs_planner)
  if (planner.length) return { stop: 'STOPPED_PLANNER', planner: planner.map((r) => ({ role: r.role, reason: r.json.needs_planner })) }

  if (integrationOwner && results.length) {
    phase('Integrate')
    const res = await call(integrationOwner, integrationPrompt(integrationOwner), `${integrationOwner} 통합 #${round.n}`, 'Integrate')
    round.generators.push(res)
    if (!res.valid) remarks.push(`#${round.n} 통합 확인 ${integrationOwner}: ${res.error}`)
    const a2 = approvalsOf([res])
    if (a2.length) return { stop: 'STOPPED_APPROVAL', approvals: a2 }
    if (res.valid && res.json.needs_planner) return { stop: 'STOPPED_PLANNER', planner: [{ role: res.role, reason: res.json.needs_planner }] }
  }
  // DEC-359: 승인·Planner 다음 순위. 통합 확인까지 끝낸 뒤 새 결정 초안이 하나라도 있으면 평가 전에 멈춘다.
  const drafts = draftsOf(round.generators, round.n)
  if (drafts.length) return { stop: 'STOPPED_DEC', drafts }
  return { stop: null }
}

async function runEvaluators(round, recheck) {
  phase('Evaluate')
  const thunks = EVALUATORS.map((role) => () =>
    call(role, recheck ? recheckEvalPrompt(role, recheck[role]) : initialEvalPrompt(), `${role} #${round.n}`, 'Evaluate'))
  const res = await parallel(thunks)
  const byRole = {}
  EVALUATORS.forEach((role, i) => {
    byRole[role] = res[i] || { role, label: `${role} #${round.n}`, raw: null, json: null, valid: false, error: '결과 없이 끝남' }
  })
  round.evaluators.push(...EVALUATORS.map((r) => byRole[r]))
  const appr = approvalsOf(EVALUATORS.map((r) => byRole[r]))
  if (appr.length) return { stop: 'STOPPED_APPROVAL', approvals: appr, byRole }
  // Planner 필요: 승인 필요 다음 우선순위. 단독 재호출·판정 없이 멈춘다(DEC-122 (5)).
  const pl = plannersOf(EVALUATORS.map((r) => byRole[r]))
  if (pl.length) return { stop: 'STOPPED_PLANNER', planner: pl, byRole }

  // 단독 실행 보류: 병렬 단계 뒤 그 역할만 한 번 단독으로 다시 부른다(순차).
  for (const role of EVALUATORS) {
    const r = byRole[role]
    if (!r.valid || r.json.held.length === 0) continue
    phase('Solo')
    const ids = heldIds(r.json.held)
    const solo = await call(role, soloPrompt(role, ids), `${role} 단독 #${round.n}`, 'Solo')
    round.evaluators.push(solo)
    if (!solo.valid) {
      remarks.push(`#${round.n} ${role} 단독 재호출: ${solo.error} — 보류 항목 NOT TESTED`)
      r.stillHeld = ids
      continue
    }
    const a2 = approvalsOf([solo])
    if (a2.length) return { stop: 'STOPPED_APPROVAL', approvals: a2, byRole }
    const pl2 = plannersOf([solo])
    if (pl2.length) return { stop: 'STOPPED_PLANNER', planner: pl2, byRole }
    r.soloItems = solo.json.items
    // 원래 보류 ID 중 단독 items로 판정되지 않은 것은 held에 남았든 조용히 빠졌든 모두 NOT TESTED로 남긴다.
    const judged = new Set(solo.json.items.map((it) => it.id))
    r.stillHeld = [...new Set([...ids.filter((id) => !judged.has(id)), ...heldIds(solo.json.held)])]
  }
  return { stop: null, byRole }
}

// 판정 취합: FAIL > CONFLICT > PARTIAL > PASS
function judge(byRole, expected, roundNo) {
  const table = {}
  const missingRoles = []
  const notTested = []
  const add = (id, role, verdict, item) => {
    if (!table[id]) table[id] = []
    table[id].push({ role, verdict, item })
  }
  for (const role of EVALUATORS) {
    const r = byRole[role]
    if (!r || !r.valid) {
      missingRoles.push({ role, reason: r ? r.error : '응답 없음' })
      add(`${role}:응답`, role, 'NOT TESTED', { reason: r ? r.error : '응답 없음' })
      continue
    }
    const items = {}
    for (const it of r.json.items) items[it.id] = it
    for (const it of r.soloItems || []) items[it.id] = it
    for (const id of r.stillHeld || []) {
      items[id] = { id, verdict: 'NOT TESTED', rm: 'M', evidence: '보류 후 단독 재호출에서도 실행되지 않음' }
      heldAll.push({ round: roundNo, role, held: id })
    }
    for (const id of (expected && expected[role]) || []) if (!items[id]) items[id] = { id, verdict: 'NOT TESTED', rm: 'M', evidence: '재검증 응답에서 누락' }
    for (const id of Object.keys(items)) add(id, role, items[id].verdict, items[id])
  }
  const fails = []
  const conflicts = []
  for (const id of Object.keys(table)) {
    const vs = table[id]
    if (vs.some((v) => v.verdict === 'FAIL')) for (const v of vs.filter((x) => x.verdict === 'FAIL')) fails.push({ id, role: v.role, item: v.item })
    if (new Set(vs.map((v) => v.verdict)).size > 1) conflicts.push({ id, verdicts: vs.map((v) => ({ role: v.role, verdict: v.verdict })) })
    for (const v of vs) if (v.verdict === 'NOT TESTED') notTested.push({ id, role: v.role })
  }
  const total = Object.keys(table).length
  let verdict
  if (fails.length) verdict = 'FAIL'
  else if (conflicts.length) verdict = 'CONFLICT'
  else if (notTested.length || missingRoles.length || total === 0) verdict = 'PARTIAL'
  else verdict = 'PASS'
  if (total === 0) remarks.push('평가 항목이 하나도 없어 PASS로 볼 수 없음')
  return { verdict, fails, conflicts, notTested, missingRoles, table }
}

// FAIL 항목 담당 결정: [generator-…] 태그 > Generator가 하나뿐이면 그 역할 > 정할 수 없음
function routeFails(fails, ranRoles) {
  const byRole = {}
  const unrouted = []
  for (const f of fails) {
    const req = asText(f.item && f.item.fix_request)
    const m = /^\s*\[(generator-frontend|generator-backend)\]/.exec(req)
    let owner = m ? m[1] : null
    if (!owner && ranRoles.length === 1) owner = ranRoles[0]
    const entry = { id: f.id, from: f.role, fix_request: req || '(fix_request 없음 — evidence 참조)', evidence: asText(f.item && f.item.evidence) }
    if (!owner) unrouted.push(entry)
    else (byRole[owner] = byRole[owner] || []).push(entry)
  }
  return { byRole, unrouted }
}

function idsByRole(byRole, pick) {
  const out = {}
  for (const role of EVALUATORS) {
    const r = byRole[role]
    if (!r || !r.valid) continue
    out[role] = r.json.items.concat(r.soloItems || []).filter(pick).map((it) => it.id)
  }
  return out
}

function changedFiles(round) {
  const out = []
  for (const g of round.generators) if (g.valid && Array.isArray(g.json.changed_files)) for (const f of g.json.changed_files) if (!out.includes(asText(f))) out.push(asText(f))
  return out
}

// fail_items는 모든 역할 프롬프트에 보이는 FAIL 목록, owned_fail_items는 그 FAIL을 낸 역할의 몫(다시 판정 필수).
function buildRecheck(judged, byRole, files) {
  const prevPass = idsByRole(byRole, (it) => it.verdict === 'PASS')
  const uniq = (a) => a.filter((v, i) => a.indexOf(v) === i)
  const failIds = uniq(judged.fails.map((f) => f.id))
  const rc = {}
  for (const role of EVALUATORS) rc[role] = { fail_items: failIds, owned_fail_items: uniq(judged.fails.filter((f) => f.role === role).map((f) => f.id)), regression: prevPass[role] || [], changed_files: files }
  return rc
}

// 재검증 라운드에서 역할별로 응답에 반드시 있어야 하는 ID(C-15: 최초 뒤 모든 진입 경로 — 루프·재개 — 에 같은 기준).
// = 회귀 대상 ∪ 그 역할 몫의 FAIL·보완 항목. owned_fail_items가 없는 recheck(수동 작성 등)는 fail_items 전체를 그 역할 몫으로 본다(엄격 해석).
// '<evaluator>:응답' 같은 응답 누락 표시 ID는 항목이 아니므로 뺀다(그 역할의 응답 유효성은 judge가 따로 본다).
function expectedFrom(rc) {
  if (!isObj(rc)) return null
  const out = {}
  for (const role of EVALUATORS) {
    const r = isObj(rc[role]) ? rc[role] : {}
    const owned = Array.isArray(r.owned_fail_items) ? r.owned_fail_items : Array.isArray(r.fail_items) ? r.fail_items : []
    const reg = Array.isArray(r.regression) ? r.regression : []
    out[role] = reg.concat(owned).map(asText).filter((id, i, a) => id && !EVALUATORS.some((e) => id === `${e}:응답`) && a.indexOf(id) === i)
  }
  return out
}

// ---------------------------------------------------------------- 루프
let n = 0
let mode = verifyOnly ? 'verify_only' : reworkArg ? 'rework' : 'initial'
let failByRole = reworkArg
let recheck = verifyOnly ? recheckArg : reworkArg ? recheckArg || null : null
// 재개 경로: args.recheck에서 기대 ID를 만든다(루프 경로와 같은 expectedFrom 기준).
let expected = recheckArg ? expectedFrom(recheckArg) : null
let lastRanRoles = genSpecs.map((g) => g.role)

while (true) {
  n += 1
  const round = { n, kind: mode, generators: [], evaluators: [], verdict: null }
  rounds.push(round)

  if (mode !== 'verify_only') {
    const g = await runGenerators(round, mode, failByRole || {})
    if (g.stop === 'STOPPED_APPROVAL') {
      round.verdict = 'STOPPED_APPROVAL'
      pendingApprovals.push(...g.approvals)
      return finish('STOPPED_APPROVAL', {
        task_id: TASK, generators: genSpecs, parallel: parallelGen, integration_owner: integrationOwner,
        rework: mode === 'rework' ? failByRole : undefined, recheck: mode === 'rework' ? recheck || undefined : undefined,
        prior_fail_rounds: priorFail + failRoundsThisRun, verify_only: false,
        note: mode === 'rework' ? 'FAIL 평가 뒤 재작업 단계에서 멈춤: 승인 결과를 반영해 같은 rework·recheck로 다시 실행' : '평가 이력 없음: 승인 결과를 반영해 generators로만 다시 실행(rework·recheck 쓰지 않음)',
      })
    }
    if (g.stop === 'STOPPED_PLANNER') {
      round.verdict = 'STOPPED_PLANNER'
      remarks.push(...g.planner.map((p) => `Planner 필요(${p.role}): ${p.reason}`))
      return finish('STOPPED_PLANNER', {
        task_id: TASK, generators: genSpecs, parallel: parallelGen, integration_owner: integrationOwner,
        rework: mode === 'rework' ? failByRole : undefined, recheck: mode === 'rework' ? recheck || undefined : undefined,
        prior_fail_rounds: priorFail + failRoundsThisRun, verify_only: false,
        note: 'Planner 지시서 갱신 뒤 generators.scope를 새로 채워 실행',
      })
    }
    if (mode === 'rework') {
      lastRanRoles = GENERATORS.filter((r) => failByRole[r] !== undefined)
      if (!recheck) recheck = {}
      const files = changedFiles(round)
      const reworkIds = []
      for (const role of lastRanRoles) {
        const v = failByRole[role]
        if (Array.isArray(v)) for (const it of v) if (isObj(it) && it.id && !reworkIds.includes(asText(it.id))) reworkIds.push(asText(it.id))
      }
      for (const role of EVALUATORS) {
        const prev = recheck[role] || {}
        const fi = prev.fail_items && prev.fail_items.length ? prev.fail_items : reworkIds
        // 프롬프트용 fail_items는 채워도 소유 정보(owned_fail_items)는 그대로 넘겨 재개 hint에서 맡지 않은 역할에 기대 ID가 생기지 않게 한다.
        const owned = Array.isArray(prev.owned_fail_items) ? prev.owned_fail_items : Array.isArray(prev.fail_items) ? prev.fail_items : []
        recheck[role] = { fail_items: fi, owned_fail_items: owned, regression: prev.regression || [], changed_files: files.length ? files : prev.changed_files || [] }
      }
    }
    // DEC-359: 평가 전 멈춤. FAIL 라운드로 세지 않는다. 재개는 Generator를 다시 돌리지 않고 평가부터(verify_only).
    // 최초 구현에서 멈췄으면 recheck 없이(최초 평가는 작업 ID만), 재작업에서 멈췄으면 위에서 만든 recheck를 그대로 넘긴다.
    if (g.stop === 'STOPPED_DEC') {
      round.verdict = 'STOPPED_DEC'
      decDrafts.push(...g.drafts)
      return finish('STOPPED_DEC', {
        task_id: TASK, generators: genSpecs, prior_fail_rounds: priorFail + failRoundsThisRun, verify_only: true,
        recheck: mode === 'rework' ? recheck : undefined,
        note: mode === 'rework'
          ? '재작업 구현 완료, 평가 전 멈춤: 메인 세션이 dec_drafts를 DECISION.md에 기록한 뒤 사용자 확인을 받아 이 recheck로 평가만 실행'
          : '최초 구현 완료, 평가 전 멈춤: 메인 세션이 dec_drafts를 DECISION.md에 기록한 뒤 사용자 확인을 받아 평가만 실행(recheck 없음 = 작업 ID만 받는 최초 평가)',
      })
    }
  }

  const e = await runEvaluators(round, recheck)
  if (e.stop === 'STOPPED_APPROVAL') {
    round.verdict = 'STOPPED_APPROVAL'
    pendingApprovals.push(...e.approvals)
    return finish('STOPPED_APPROVAL', {
      task_id: TASK, generators: genSpecs, prior_fail_rounds: priorFail + failRoundsThisRun, verify_only: true,
      recheck: recheck || undefined, note: '승인 결과를 반영해 평가 단계부터 다시 실행',
    })
  }
  if (e.stop === 'STOPPED_PLANNER') {
    round.verdict = 'STOPPED_PLANNER'
    remarks.push(...e.planner.map((p) => `Planner 필요(${p.label}): ${p.reason}`))
    return finish('STOPPED_PLANNER', {
      task_id: TASK, generators: genSpecs, prior_fail_rounds: priorFail + failRoundsThisRun, verify_only: true,
      recheck: recheck || undefined,
      note: 'Evaluator가 Planner를 요청함. Planner 결과가 구현을 바꾸면 generators.scope 또는 rework를 새로 채워 실행, 아니면 평가 단계부터 다시 실행',
    })
  }

  phase('Verdict')
  const j = judge(e.byRole, expected, n)
  round.verdict = j.verdict
  round.summary = { fails: j.fails.map((f) => ({ id: f.id, role: f.role })), conflicts: j.conflicts, not_tested: j.notTested, missing_roles: j.missingRoles }
  log(`#${n} ${mode}: ${j.verdict} (FAIL ${j.fails.length} · CONFLICT ${j.conflicts.length} · NOT TESTED ${j.notTested.length})`)

  if (j.verdict === 'PASS') return finish('PASS', null)
  if (j.verdict === 'PARTIAL' || j.verdict === 'CONFLICT') {
    const rc = buildRecheck(j, e.byRole, changedFiles(round))
    // 보완 대상은 그 항목을 NOT TESTED로 남긴 역할, 또는 판정이 갈린 항목을 판정한 역할에만 넣는다.
    for (const role of EVALUATORS) {
      const mine = j.notTested.filter((x) => x.role === role).map((x) => x.id)
        .concat(j.conflicts.filter((c) => c.verdicts.some((v) => v.role === role)).map((c) => c.id))
      rc[role].fail_items = mine.filter((v, i, a) => a.indexOf(v) === i)
      rc[role].owned_fail_items = rc[role].fail_items
    }
    return finish(j.verdict, {
      task_id: TASK, generators: genSpecs, prior_fail_rounds: priorFail + failRoundsThisRun, verify_only: true, recheck: rc,
      note: j.verdict === 'CONFLICT' ? '판정이 다른 항목을 해당 역할에 재확인' : 'NOT TESTED·누락·보류 항목 보완 뒤 재검증',
    })
  }

  // FAIL
  failRoundsThisRun += 1
  const routed = routeFails(j.fails, lastRanRoles)
  const nextRecheck = buildRecheck(j, e.byRole, [])
  if (priorFail + failRoundsThisRun >= FAIL_LIMIT) {
    remarks.push(`누적 전체 FAIL ${priorFail + failRoundsThisRun}회 — 상한 도달, 사용자 보고 필요`)
    return finish('STOPPED_FAIL_LIMIT', {
      task_id: TASK, generators: genSpecs, rework: routed.byRole, unrouted: routed.unrouted,
      prior_fail_rounds: priorFail + failRoundsThisRun, recheck: nextRecheck, note: '자동 재개 금지: 사용자 결정 또는 Planner 호출 뒤에만',
    })
  }
  if (routed.unrouted.length) {
    remarks.push(`담당 Generator를 정할 수 없는 FAIL ${routed.unrouted.length}건`)
    return finish('STOPPED_ROUTING', {
      task_id: TASK, generators: genSpecs, rework: routed.byRole, unrouted: routed.unrouted,
      prior_fail_rounds: priorFail + failRoundsThisRun, recheck: nextRecheck, note: 'unrouted 항목의 담당을 rework에 배정한 뒤 실행',
    })
  }
  failByRole = routed.byRole
  recheck = nextRecheck
  expected = expectedFrom(nextRecheck)
  mode = 'rework'
}
