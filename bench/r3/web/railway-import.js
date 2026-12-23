// T38 'Railway 결과 붙여넣기'의 순수 함수(브라우저·Node 공용, DOM 없음, DEC-369).
// bench/r3/railway_measure.py의 `records_from_snippet`·`import_head`·`records_from_import`를 그대로 옮긴 것이다.
// 같은 입력이면 같은 기록이어야 한다: 공용 입력·기대 파일 bench/r3/tests/fixtures/t38-bookmarklet-*.json을
// pytest와 Node 테스트(⑤)가 함께 쓴다. 한쪽을 고치면 다른 쪽과 기대 파일을 같이 고친다.
// 북마클릿 결과에서 읽는 것은 시간 항목 {metric,start,end,ms}, 구간 항목 {kind:"seg",start,end,cacheHit},
// 회차 전송량 {kind:"bytes",total}뿐이고 그 밖 키(본문 등)는 버린다.

import { cleanCommit, cleanLabel, CONNECTIONS, SCHEMA_VERSION } from "./measure.js";

export const SNIPPET_BASES = Object.freeze(["bookmarklet", "inspector-console"]);
export const SESSION_TIMEOUT = "session_timeout";
export const SAMPLE_DOC = "sample-11p";
export const FIRST_SEG = Object.freeze([1, 5]);
export const NEXT_SEG = Object.freeze([6, 10]);
export const SERVER_STATES = Object.freeze(["after-wake", "ready"]);
// Railway 측정 환경은 iphone-safari뿐이다(DEC-367: iphone-webapp Railway 미수행). 양식도 이 값만 고른다.
export const IMPORT_ENV_IDS = Object.freeze(["iphone-safari"]);
export const DEFAULT_PARSER_VERSION = "docling-2.157.0"; // railway_measure.py import --parser-version 기본값과 같다
export const IMPORT_FORM_KEYS = Object.freeze(["envId", "state", "rep", "runId", "device", "os", "browserVersion",
  "connection", "brightness", "battery", "powerSaveOff", "commit", "parserVersion", "at", "basis", "sessionTimeout"]);

const isObj = (e) => e !== null && typeof e === "object" && !Array.isArray(e);
const get = (o, k) => (o[k] === undefined ? null : o[k]); // Python dict.get
// Python isinstance(x, (int, float))와 같게(bool도 int로 본다). 기록 모양 검사는 보내기 전에 따로 한다.
const pyNumber = (x) => typeof x === "number" || typeof x === "boolean";
const pyInt = (x) => typeof x === "number" && Number.isInteger(x); // isinstance(x, int) and not bool
const segKey = (s, e) => JSON.stringify([s, e]);

/** railway_measure.records_from_snippet와 같다. head = importHead 결과. */
export function recordsFromSnippet(entries, head, rep, state, basis = "inspector-console", sessionTimeout = false) {
  if (!SNIPPET_BASES.includes(basis)) throw new Error(`basis must be one of ${SNIPPET_BASES.join(", ")}`);
  const hits = new Map();
  let total = null;
  for (const e of entries) {
    if (isObj(e) && e.kind === "seg") hits.set(segKey(get(e, "start"), get(e, "end")), get(e, "cacheHit"));
    if (isObj(e) && e.kind === "bytes" && pyInt(e.total)) total = e.total;
  }
  const hitOf = (s, en) => {
    const h = hits.get(segKey(s, en));
    return typeof h === "boolean" ? h : null;
  };
  const out = [];
  for (const e of entries) {
    if (!isObj(e) || !["first", "next"].includes(e.metric)) continue;
    const start = get(e, "start");
    const end = get(e, "end");
    const ms = get(e, "ms");
    out.push({ ...head, metric: e.metric, start, end, ms, rep, serverState: state, basis, cacheHit: hitOf(start, end),
      ok: pyNumber(ms), bytes: { total } });
  }
  if (sessionTimeout) {
    const done = new Set(out.filter((r) => r.ok).map((r) => r.metric));
    for (const [metric, [s, en]] of [["first", FIRST_SEG], ["next", NEXT_SEG]]) {
      if (done.has(metric)) continue;
      out.push({ ...head, metric, start: s, end: en, ms: null, rep, serverState: state, basis, cacheHit: hitOf(s, en),
        ok: false, error: SESSION_TIMEOUT, bytes: { total } });
    }
  }
  return out;
}

/** railway_measure.import_head와 같다. 선택 값(browserVersion·brightness·battery·powerSaveOff)은 없으면 null. */
export function importHead(form) {
  for (const k of ["runId", "envId", "device", "os", "connection", "commit", "parserVersion"]) {
    if (form[k] === undefined) throw new Error(`form.${k} missing`);
  }
  const bat = get(form, "battery");
  const battery = bat === null ? null : { level: get(bat, "level"), charging: get(bat, "charging") };
  const head = {
    schema: SCHEMA_VERSION, runId: form.runId,
    env: { envId: form.envId, device: form.device, os: form.os, browser: "Safari",
      browserVersion: get(form, "browserVersion"),
      displayMode: form.envId === "iphone-webapp" ? "standalone" : "browser",
      servedFrom: "railway", connection: form.connection, tunnel: false,
      brightness: get(form, "brightness"), battery, powerSaveOff: get(form, "powerSaveOff") },
    build: { commit: form.commit, engineVersion: form.parserVersion, parserVersion: form.parserVersion },
    path: "railway", backend: "server", doc: SAMPLE_DOC, // evidencePath는 수집 서버가 채운다
  };
  if (get(form, "at") !== null) head.at = form.at;
  return head;
}

/** railway_measure.records_from_import와 같다: 스니펫 출력 + 회차 값 → POST /api/results로 보낼 기록(seq 0..). */
export function recordsFromImport(entries, form) {
  if (!Array.isArray(entries)) throw new Error("snippet output must be a JSON array");
  for (const k of ["rep", "state"]) if (form[k] === undefined) throw new Error(`form.${k} missing`);
  const head = importHead(form);
  const recs = recordsFromSnippet(entries, head, form.rep, form.state, form.basis || "bookmarklet",
    !!form.sessionTimeout);
  return recs.map((r, i) => ({ ...r, seq: i }));
}

/** 붙여넣은 텍스트 → 결과 배열. JSON 배열이 아니면 {error}. */
export function parseSnippet(text) {
  let v;
  try {
    v = JSON.parse(String(text ?? "").trim());
  } catch {
    return { error: "snippet_not_json" };
  }
  if (!Array.isArray(v)) return { error: "snippet_not_array" };
  return { entries: v };
}

/** 초 단위 UTC ISO 시각(railway_measure.now_iso와 같은 모양). */
export function nowIso(date = new Date()) {
  return date.toISOString().replace(/\.\d{3}Z$/, "Z");
}

const RUN_ID = /^[A-Za-z0-9_-]{1,64}$/;
const triBool = (v) => (v === "yes" || v === "1" || v === true ? true : v === "no" || v === "0" || v === false ? false : null);

/**
 * 양식 입력 값(문자열) → 회차 값(form, IMPORT_FORM_KEYS). 틀린 값은 조용히 고치지 않고 errors에 필드 이름으로 돌려준다.
 * battery_pct는 0~100(%) → battery.level 0~1, charging은 yes/no/빈 값, power_save_off는 1/0/빈 값.
 */
export function formFromFields(f, at = nowIso()) {
  const errors = [];
  const s = (k) => String(f[k] ?? "").trim();
  const envId = s("env_id") || IMPORT_ENV_IDS[0];
  if (!IMPORT_ENV_IDS.includes(envId)) errors.push("env_id");
  const state = s("state");
  if (!SERVER_STATES.includes(state)) errors.push("state");
  const rep = Number(s("rep"));
  if (!Number.isInteger(rep) || rep < 1 || rep > 1000) errors.push("rep");
  const runId = s("run_id");
  if (!RUN_ID.test(runId)) errors.push("run_id");
  const device = cleanLabel(s("device"));
  if (!device) errors.push("device");
  const os = cleanLabel(s("os"));
  if (!os) errors.push("os");
  const browserVersion = s("browser_version") ? cleanLabel(s("browser_version")) : null;
  if (s("browser_version") && !browserVersion) errors.push("browser_version");
  const connection = s("connection");
  if (!CONNECTIONS.includes(connection)) errors.push("connection");
  const brightness = s("brightness") ? cleanLabel(s("brightness")) : null;
  if (s("brightness") && !brightness) errors.push("brightness");
  let level = null;
  if (s("battery_pct")) {
    const p = Number(s("battery_pct"));
    if (!Number.isFinite(p) || p < 0 || p > 100) errors.push("battery_pct");
    else level = Math.round(p * 10) / 1000;
  }
  const charging = triBool(s("charging"));
  const battery = level === null && charging === null ? null : { level, charging };
  const commit = cleanCommit(s("commit"));
  if (!commit) errors.push("commit");
  const parserVersion = cleanLabel(s("parser_version") || DEFAULT_PARSER_VERSION);
  if (!parserVersion) errors.push("parser_version");
  const form = { envId, state, rep, runId, device, os, browserVersion, connection, brightness, battery,
    powerSaveOff: triBool(s("power_save_off")), commit, parserVersion, at, basis: "bookmarklet",
    sessionTimeout: f.session_timeout === true || s("session_timeout") === "1" };
  return { form, errors };
}
