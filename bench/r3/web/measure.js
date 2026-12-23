// T38 측정 모드의 순수 함수(브라우저·Node 공용, DOM 없음). 화면·순서 제어는 measure-page.js, 자산 저장은 sw.js.
// 수집 엔드포인트(bench/r3/serve.py `POST /api/results`)로 보내는 기록은 시간·바이트·건수·해시·짧은 코드만 담는다.
// 블록 텍스트·파일 이름·PDF 바이트·URL은 기록에 넣지 않는다(sanitizeRecord가 허용 키·값 모양 밖이면 거절한다).

export const RESULTS_ENDPOINT = "/api/results";
export const SCHEMA_ENDPOINT = "/api/results/schema";

export const MEASURE_PATHS = Object.freeze(["nomodel", "int8-cpu", "fp32-webgpu"]);
// 시험 문서 ID → 같은 출처 경로(기록에는 ID만, 경로·파일 이름은 넣지 않는다). 모두 10쪽 이상(1–5, 6–10).
export const DOCS = Object.freeze({
  "sample-11p": "/samples/sample-11p.pdf",
  "ko-a": "/samples/r3/ko-a.pdf",
  "ko-b": "/samples/r3/ko-b.pdf",
  "ko-c": "/samples/r3/ko-c.pdf",
  "en-a": "/samples/r3/en-a.pdf",
  "en-b": "/samples/r3/en-b.pdf",
  "en-c": "/samples/r3/en-c.pdf",
});
export const FIRST_SEGMENT = Object.freeze([1, 5]);
export const NEXT_SEGMENT = Object.freeze([6, 10]);
export const DEFAULT_RUNS = 5; // PRD3 K5 "경로별 최소 5회"
export const MAX_RUNS = 50;
// PRD3 K7
export const SUSTAINED_MIN_CONVERSIONS = 30;
export const SUSTAINED_MIN_MS = 5 * 60 * 1000;
export const SUSTAINED_SAMPLE_RUNS = 5; // 5분 전후 "동일 5쪽" 표본 수(각각)
export const GROWTH_LIMIT_PCT = 50;
export const WATCHDOG_MS = 120_000; // 변환 하나가 이보다 길면 과부하로 보고 워커를 끊고 다시 시작한다
// 연속 처리는 변환 수·활성 시간 두 하한을 모두 채워야 끝난다(횟수 상한으로 5분 전에 끝내지 않는다, T38 재작업 1).
// 빠른 경로(nomodel 약 30 ms/회)는 5분에 수천 회라, 변환별 기록은 연속 구간 앞 SUSTAINED_RECORD_LIMIT회만 보내고
// 그 뒤 성공 변환은 요약(runs·elapsedS·중앙값)에만 넣는다. 실패 변환은 언제나 보낸다.
export const SUSTAINED_RECORD_LIMIT = 400;
// 실패가 이만큼 쌓이면 연속 처리를 멈추고 요약에 오류로 남긴다(빠른 실패가 5분 동안 수천 건 기록되는 것을 막는다).
export const SUSTAINED_FAILURE_LIMIT = 30;

// Cache Storage 이름(sw.js와 같은 값). 자산(앱 본체·엔진·모델) / 입력 PDF(기기에 있는 파일 역할) / 저장 구간 / SW 통계
export const CACHE_ASSETS = "flowbench-assets-v1";
export const CACHE_INPUT = "flowbench-input-v1";
export const CACHE_SEGMENTS = "flowbench-segments-v1";
export const CACHE_META = "flowbench-meta-v1";
export const SW_STATS_KEY = "/__flowbench/sw-stats";
export const SEGMENT_KEY_PREFIX = "/__flowbench/segments/";
export const STATE_KEY = "flowbench.t38.measure";
export const PENDING_KEY = "flowbench.t38.pending";
export const SUSTAINED_ACTIVE_KEY = "flowbench.t38.sustained-active";

export const CATEGORIES = Object.freeze(["app", "assets", "model", "document", "api", "external"]);

/** 같은 출처 URL 경로 → 전송 분류(sw.js의 classify와 같은 규칙). */
export function classifyPath(pathname, sameOrigin = true) {
  if (!sameOrigin) return "external";
  const p = String(pathname || "/");
  if (p.startsWith("/vendor/")) return "assets";
  if (p.startsWith("/models/")) return "model";
  if (p.startsWith("/samples/") || p.startsWith("/extra/")) return "document";
  if (p.startsWith("/api/")) return "api";
  return "app";
}

// ---------------------------------------------------------------- 매개변수
const HEX = /^[0-9a-f]+$/;
const LABEL = /^[A-Za-z0-9 ._()+/-]{1,60}$/; // serve.py _LABEL과 같다(짧은 영문 식별자만, 문장 불가)

export function cleanLabel(v) {
  const s = String(v ?? "").trim();
  return LABEL.test(s) && !s.includes("..") ? s : null;
}

export function cleanCommit(v) {
  const s = String(v ?? "").trim().toLowerCase();
  return s.length >= 7 && s.length <= 40 && HEX.test(s) ? s : null;
}

/**
 * 측정 계획 매개변수(URL 검색 문자열 또는 객체). 모르는 경로·문서·범위 밖 반복 수는 오류 목록으로 돌려준다
 * (조용히 바꾸지 않는다). 캐시(같은 세션 구간 결과 재사용)는 기본 끔.
 */
export function parseMeasureParams(input) {
  const g = typeof input === "string" || input === undefined || input === null
    ? ((q) => (k) => q.get(k))(new URLSearchParams(input || ""))
    : (k) => (input[k] === undefined || input[k] === null ? null : String(input[k]));
  const errors = [];
  const path = g("path") ?? "nomodel";
  if (!MEASURE_PATHS.includes(path)) errors.push("unknown_path");
  const doc = g("doc") ?? "sample-11p";
  if (!Object.hasOwn(DOCS, doc)) errors.push("unknown_doc");
  const runsRaw = g("runs");
  const runs = runsRaw === null || runsRaw === "" ? DEFAULT_RUNS : Number(runsRaw);
  if (!Number.isInteger(runs) || runs < 1 || runs > MAX_RUNS) errors.push("runs_out_of_range");
  const scenario = g("scenario") ?? "run";
  if (!["run", "sustained"].includes(scenario)) errors.push("unknown_scenario");
  const relaunch = g("relaunch") ?? "reload";
  if (!["reload", "manual"].includes(relaunch)) errors.push("unknown_relaunch");
  const cacheRaw = g("cache");
  const cache = cacheRaw === "1" || cacheRaw === "true";
  const overloadRaw = g("overload_at");
  const overloadAt = overloadRaw === null || overloadRaw === "" ? null : Number(overloadRaw);
  if (overloadAt !== null && (!Number.isInteger(overloadAt) || overloadAt < 1)) errors.push("overload_at_invalid");
  const minMsRaw = g("min_ms");
  const minMs = minMsRaw === null || minMsRaw === "" ? SUSTAINED_MIN_MS : Number(minMsRaw);
  if (!Number.isFinite(minMs) || minMs < 0) errors.push("min_ms_invalid");
  const minConvRaw = g("min_conversions");
  const minConversions = minConvRaw === null || minConvRaw === "" ? SUSTAINED_MIN_CONVERSIONS : Number(minConvRaw);
  if (!Number.isInteger(minConversions) || minConversions < 1) errors.push("min_conversions_invalid");
  const commit = cleanCommit(g("commit"));
  if (!commit) errors.push("commit_required"); // build.commit은 수집 서버 필수 값(PRD3 §8.2 커밋)
  const servedFrom = g("served_from") || "wsl2"; // DEC-332: 지금 서빙 기기는 WSL2
  if (!SERVED_FROM.includes(servedFrom)) errors.push("unknown_served_from");
  const connection = g("connection") || "unknown";
  if (!CONNECTIONS.includes(connection)) errors.push("unknown_connection");
  const envId = g("env_id") || null;
  if (envId !== null && !ENV_IDS.includes(envId)) errors.push("unknown_env_id");
  const deviceRaw = g("device");
  const device = deviceRaw ? cleanLabel(deviceRaw) : null;
  if (deviceRaw && !device) errors.push("device_invalid");
  const brightnessRaw = g("brightness");
  const brightness = brightnessRaw ? cleanLabel(brightnessRaw) : null;
  if (brightnessRaw && !brightness) errors.push("brightness_invalid");
  const pso = g("power_save_off");
  const powerSaveOff = pso === "1" || pso === "true" ? true : pso === "0" || pso === "false" ? false : null;
  return { path, doc, runs, scenario, relaunch, cache, overloadAt, minMs, minConversions, commit, device, connection,
    servedFrom, envId, brightness, powerSaveOff, errors };
}

// ---------------------------------------------------------------- 통계
export function median(xs) {
  const v = (xs || []).filter((x) => Number.isFinite(x)).sort((a, b) => a - b);
  if (!v.length) return null;
  const m = Math.floor(v.length / 2);
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
}

export function maxOf(xs) {
  const v = (xs || []).filter((x) => Number.isFinite(x));
  return v.length ? Math.max(...v) : null;
}

/** PRD3 K7: (이후 중앙값 ÷ 이전 중앙값 − 1) × 100. 어느 쪽이든 값이 없으면 null. */
export function growthPct(before, after) {
  const b = median(before);
  const a = median(after);
  if (b === null || a === null || b <= 0) return null;
  return Math.round(((a / b) - 1) * 100 * 10) / 10;
}

export function roundMs(x) {
  return Number.isFinite(x) ? Math.round(x * 10) / 10 : null;
}

/** SW 통계 두 시점의 차이(분류별 {requests, bytes}). */
export function statsDelta(before, after) {
  const out = {};
  for (const c of CATEGORIES) {
    const b = (before && before.network && before.network[c]) || { requests: 0, bytes: 0 };
    const a = (after && after.network && after.network[c]) || { requests: 0, bytes: 0 };
    out[c] = { requests: (a.requests || 0) - (b.requests || 0), bytes: (a.bytes || 0) - (b.bytes || 0) };
  }
  return out;
}

/** 저장·비교용 블록 해시 입력: 블록 배열을 순서 그대로 직렬화(해시만 내보낸다). */
export function blocksCanonical(blocks) {
  return JSON.stringify((blocks || []).map((b) => [b.blockId ?? null, b.kind ?? null, b.page ?? null, b.text ?? null,
    b.assetId ?? null, Array.isArray(b.bbox) ? b.bbox : null]));
}

// ---------------------------------------------------------------- 실행 환경
/** UA 문자열 → {os, browser}. 버전은 주.부까지. 모르면 "unknown". */
export function parseUserAgent(ua) {
  const s = String(ua || "");
  let os = "unknown";
  let m;
  if ((m = s.match(/(iPhone|iPad); CPU (?:iPhone )?OS (\d+)_(\d+)/))) os = `iOS ${m[2]}.${m[3]}`;
  else if ((m = s.match(/Android (\d+(?:\.\d+)?)/))) os = `Android ${m[1]}`;
  else if ((m = s.match(/Mac OS X (\d+)[._](\d+)/))) os = `macOS ${m[1]}.${m[2]}`;
  else if (/Windows NT/.test(s)) os = "Windows";
  else if (/Linux/.test(s)) os = "Linux";
  let browser = "unknown";
  if ((m = s.match(/CriOS\/(\d+)/))) browser = `Chrome iOS ${m[1]}`;
  else if ((m = s.match(/Edg\/(\d+)/))) browser = `Edge ${m[1]}`;
  else if ((m = s.match(/Chrome\/(\d+)/))) browser = `Chrome ${m[1]}`;
  else if ((m = s.match(/Version\/(\d+(?:\.\d+)?).*Safari\//))) browser = `Safari ${m[1]}`;
  else if (/Safari\//.test(s)) browser = "Safari";
  else if ((m = s.match(/Firefox\/(\d+)/))) browser = `Firefox ${m[1]}`;
  return { os, browser };
}

export function defaultDevice(ua) {
  const s = String(ua || "");
  if (/iPhone/.test(s)) return "iPhone";
  if (/iPad/.test(s)) return "iPad";
  if (/Android/.test(s)) return "Android";
  return "desktop";
}

/** 루프백이 아니면 터널로 연 것(DEC-332). */
export function isTunnel(hostname) {
  return !["127.0.0.1", "localhost", "[::1]", "::1"].includes(String(hostname));
}

// ---------------------------------------------------------------- 기록 허용 목록(serve.py RESULT_SCHEMA 사본)
// 정본은 bench/r3/serve.py `RESULT_SCHEMA`(generator-backend)다. 아래는 같은 표를 `GET /api/results/schema`와 같은
// 설명 형식({kind, required, nullable, values|pattern|min/max|fields})으로 옮긴 것이고, 페이지는 시작할 때 서버 표를 받아
// 그것으로 검사한다(사본과 서버가 다르면 서버 표가 이긴다). Node 테스트가 사본과 serve.py 표를 대조한다.
export const SCHEMA_VERSION = "t38-v1";
export const ENV_IDS = Object.freeze(["wsl2-chrome", "mac-safari", "mac-chrome", "iphone-safari", "iphone-webapp"]);
export const SERVED_FROM = Object.freeze(["wsl2", "macmini", "railway"]);
export const CONNECTIONS = Object.freeze(["wifi", "wired", "cellular", "unknown"]);
export const LABEL_PATTERN = "^[A-Za-z0-9 ._()+/-]{1,60}$";
const CODE_PATTERN = "^[a-z][a-z0-9_]{0,39}$";
const HEX64_PATTERN = "^[0-9a-f]{64}$";
const COMMIT_PATTERN = "^[0-9a-f]{7,40}$";
const MAXN = 1e12;

const f = (kind, extra = {}) => ({ kind, required: false, nullable: false, ...extra });
const req = (x) => ({ ...x, required: true });
const nul = (x) => ({ ...x, nullable: true });
const en = (values) => f("enum", { values: [...values] });
const re = (pattern) => f("re", { pattern });
const int = (min = 0, max = MAXN) => f("int", { min, max });
const num = (min = 0, max = MAXN) => f("num", { min, max });
const bool = () => f("bool");
const obj = (fields) => f("object", { fields });
const nints = (keys) => obj(Object.fromEntries(keys.map((k) => [k, nul(int())])));

export const RESULT_SPEC = Object.freeze({
  schema: req(en([SCHEMA_VERSION])),
  runId: req(re("^[A-Za-z0-9_-]{1,64}$")),
  seq: int(),
  at: re("^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}(\\.\\d{1,6})?(Z|[+-]\\d{2}:\\d{2})$"),
  env: req(obj({
    envId: req(en(ENV_IDS)), device: req(re(LABEL_PATTERN)), os: req(re(LABEL_PATTERN)),
    browser: req(re(LABEL_PATTERN)), browserVersion: nul(re(LABEL_PATTERN)),
    displayMode: req(en(["browser", "standalone"])), servedFrom: req(en(SERVED_FROM)),
    connection: req(en(CONNECTIONS)), tunnel: bool(), crossOriginIsolated: nul(bool()),
    hardwareConcurrency: nul(int()), deviceMemoryGb: nul(num()),
    battery: nul(obj({ level: nul(num(0, 1)), charging: nul(bool()) })),
    brightness: nul(re(LABEL_PATTERN)), powerSaveOff: nul(bool()),
  })),
  build: req(obj({
    commit: req(re(COMMIT_PATTERN)), engineVersion: req(re(LABEL_PATTERN)), ortVersion: nul(re(LABEL_PATTERN)),
    modelSha256: nul(re(HEX64_PATTERN)), parserVersion: nul(re(LABEL_PATTERN)),
  })),
  path: req(en(["nomodel", "int8-cpu", "fp32-webgpu", "railway"])),
  backend: nul(en(["wasm", "webgpu", "server"])),
  doc: req(re("^[a-z0-9][a-z0-9-]{0,39}$")),
  start: req(int(1, 100000)),
  end: req(int(1, 100000)),
  metric: req(en(["download", "init", "first", "next", "reopen", "wake", "sustained", "sustained-summary", "transfer",
    "webgpu"])),
  rep: int(),
  ms: nul(num()),
  basis: nul(en(["bench-performance-now", "playwright-ui", "api-response", "inspector-console", "bookmarklet"])),
  cacheUsed: nul(bool()),
  cacheHit: nul(bool()),
  serverState: nul(en(["ready", "after-wake"])),
  wakeAttempts: nul(int()),
  ok: req(bool()),
  error: nul(re(CODE_PATTERN)),
  blocksSha256: nul(re(HEX64_PATTERN)),
  counts: nul(nints(["blocks", "paragraphs", "figures", "captions", "conversions", "documentRequests",
    "segmentRequests", "uploads"])),
  bytes: nul(nints(["app", "extra", "model", "total"])),
  sustained: nul(obj({
    runs: nul(int()), crashes: nul(int()), reloads: nul(int()), wrongSaves: nul(int()), beforeMedianMs: nul(num()),
    afterMedianMs: nul(num()), increasePct: nul(num(-1e6, 1e6)), elapsedS: nul(num()), maxMemoryBytes: nul(int()),
    batteryDelta: nul(num(-1, 1)), thermal: nul(en(["nominal", "fair", "serious", "critical", "unmeasured"])),
    hiddenStopped: nul(bool()), hiddenRecovered: nul(bool()), overloadStopped: nul(bool()),
    overloadRecovered: nul(bool()),
  })),
  transfer: nul(obj({ sizeShownBeforeDownload: nul(bool()), connectionNoticeShown: nul(bool()),
    autoModelDownloads: nul(int()) })),
  webgpu: nul(obj({ available: nul(bool()), adapter: nul(re(LABEL_PATTERN)), fallback: nul(bool()),
    modelLoaded: nul(bool()), ran: nul(bool()), outputOk: nul(bool()) })),
  evidencePath: nul(re("^docs/evidence/T38/[A-Za-z0-9._/-]{1,120}$")),
});

function checkField(spec, v, key, problems) {
  if (v === null) {
    if (!spec.nullable) problems.push(`${key}: null not allowed`);
    return;
  }
  switch (spec.kind) {
    case "object":
      if (typeof v !== "object" || Array.isArray(v)) problems.push(`${key}: not an object`);
      else checkObject(spec.fields, v, `${key}.`, problems);
      return;
    case "bool":
      if (typeof v !== "boolean") problems.push(`${key}: not a boolean`);
      return;
    case "int":
    case "num":
      if (typeof v !== "number" || !Number.isFinite(v) || (spec.kind === "int" && !Number.isInteger(v))
        || v < spec.min || v > spec.max) problems.push(`${key}: number out of shape`);
      return;
    case "enum":
      if (typeof v !== "string" || !spec.values.includes(v)) problems.push(`${key}: not an allowed value`);
      return;
    case "re":
      if (typeof v !== "string" || !new RegExp(spec.pattern).test(v) || v.includes("..")) {
        problems.push(`${key}: pattern mismatch`);
      }
      return;
    default:
      problems.push(`${key}: unknown kind`);
  }
}

function checkObject(fields, o, prefix, problems) {
  for (const k of Object.keys(o)) if (!Object.hasOwn(fields, k)) problems.push(`${prefix}${k}: key not allowed`);
  for (const [k, spec] of Object.entries(fields)) {
    if (!Object.hasOwn(o, k) || o[k] === undefined) {
      if (spec.required) problems.push(`${prefix}${k}: missing`);
      continue;
    }
    checkField(spec, o[k], prefix + k, problems);
  }
}

/** 허용 키·값 모양 밖이면 문제 목록(빈 목록이면 보낼 수 있다). spec은 서버 표(`/api/results/schema`의 fields) 또는 사본. */
export function validateRecord(record, spec = RESULT_SPEC) {
  const problems = [];
  if (record === null || typeof record !== "object" || Array.isArray(record)) return ["record: not an object"];
  checkObject(spec, record, "", problems);
  if (Number.isInteger(record.start) && Number.isInteger(record.end) && record.end < record.start) {
    problems.push("end: before start");
  }
  return problems;
}

/** 보내기 전 마지막 관문: 문제가 있으면 던진다(일부만 지워 보내지 않는다). undefined 값은 키째 뺀다. */
export function sanitizeRecord(record, spec = RESULT_SPEC) {
  const clean = JSON.parse(JSON.stringify(record));
  const problems = validateRecord(clean, spec);
  if (problems.length) {
    const e = new Error(`record_rejected: ${problems.slice(0, 5).join("; ")}`);
    e.code = "record_rejected";
    e.problems = problems;
    throw e;
  }
  return clean;
}

// ---------------------------------------------------------------- 기록 만들기
/** 엔진·어댑터 오류 문구 → 서버 허용 코드 모양(^[a-z][a-z0-9_]{0,39}$). 모양이 안 되면 other_error. */
export function normCode(code) {
  if (code === null || code === undefined) return null;
  const s = String(code).toLowerCase().replace(/[^a-z0-9_]/g, "_").slice(0, 40);
  return /^[a-z][a-z0-9_]{0,39}$/.test(s) ? s : "other_error";
}

/** UA·표시 모드 → DEC-271 환경 ID. 맞는 것이 없으면 null(시작하지 않는다). override가 있으면 그 값(허용 값만). */
export function envIdOf(ua, standalone, override) {
  if (override) return ENV_IDS.includes(override) ? override : null;
  const { os, browser } = parseUserAgent(ua);
  if (os.startsWith("iOS") && /iPhone/.test(String(ua))) return standalone ? "iphone-webapp" : "iphone-safari";
  if (os.startsWith("macOS") && browser.startsWith("Safari")) return "mac-safari";
  if (os.startsWith("macOS") && browser.startsWith("Chrome")) return "mac-chrome";
  if (os === "Linux" && browser.startsWith("Chrome")) return "wsl2-chrome";
  return null;
}

export function envRecord({ ua, standalone, envId, device, servedFrom: served, connection, tunnel, isolated, cores,
  memoryGb, battery, brightness, powerSaveOff }) {
  const { os, browser } = parseUserAgent(ua);
  const [bName, bVer] = splitBrowser(browser);
  return {
    envId: envIdOf(ua, standalone, envId),
    device: device || defaultDevice(ua),
    os: cleanLabel(os) || "unknown",
    browser: bName,
    browserVersion: bVer,
    displayMode: standalone ? "standalone" : "browser",
    servedFrom: SERVED_FROM.includes(served) ? served : null,
    connection: CONNECTIONS.includes(connection) ? connection : "unknown",
    tunnel: !!tunnel,
    crossOriginIsolated: typeof isolated === "boolean" ? isolated : null,
    hardwareConcurrency: Number.isInteger(cores) ? cores : null,
    deviceMemoryGb: Number.isFinite(memoryGb) ? memoryGb : null,
    battery: battery ? { level: Number.isFinite(battery.level) ? battery.level : null,
      charging: typeof battery.charging === "boolean" ? battery.charging : null } : null,
    brightness: cleanLabel(brightness),
    powerSaveOff: typeof powerSaveOff === "boolean" ? powerSaveOff : null,
  };
}

function splitBrowser(b) {
  const m = String(b).match(/^(.*?)\s+(\d+(?:\.\d+)?)$/);
  return m ? [m[1], m[2]] : [String(b), null];
}

/** 블록 종류별 건수(본문은 보내지 않는다). */
export function blockCounts(blocks) {
  const c = { blocks: 0, paragraphs: 0, figures: 0, captions: 0 };
  for (const b of blocks || []) {
    c.blocks += 1;
    if (b.kind === "paragraph") c.paragraphs += 1;
    else if (b.kind === "figure") c.figures += 1;
    else if (b.kind === "caption") c.captions += 1;
  }
  return c;
}

/** K6 "실제 모델 로드·실행·출력 확인": WebGPU 백엔드로 추론이 1회 이상 돌고 블록이 나온 성공 결과일 때만 참. */
export function webgpuRan(result) {
  return !!(result && !result.error && result.backend === "webgpu" && result.inference
    && result.inference.runs > 0 && typeof result.inference.outputSha256 === "string"
    && Array.isArray(result.blocks) && result.blocks.length > 0);
}

const nint = (x) => (Number.isFinite(x) ? Math.round(x) : null);

/** 모든 기록의 공통 부분. ctx = {plan, env, build, seq(증가 함수), at(시각 함수)}. */
export function baseRecord(ctx, metric, { start, end, rep = null, ms = null, ok, error = null, extra = {} }) {
  const r = {
    schema: SCHEMA_VERSION,
    runId: ctx.plan.planId,
    seq: ctx.seq(),
    at: ctx.at(),
    env: ctx.env,
    build: ctx.build,
    path: ctx.plan.path,
    backend: ctx.backend || null,
    doc: ctx.plan.doc,
    start, end, metric,
    ms: roundMs(ms),
    basis: "bench-performance-now",
    ok: !!ok,
    error: normCode(error),
    ...extra,
  };
  if (rep !== null) r.rep = rep;
  return r;
}

/**
 * 다섯 시점 회차 하나 → 기록 목록: download, first, next, reopen, init, transfer (+ fp32-webgpu면 webgpu).
 * `m`은 measure-page.js가 모은 값(시간 ms·오류 코드·해시·건수·바이트). 실패 시점은 ms null + ok false + 오류 코드.
 */
export function runRecords(ctx, m) {
  const [fs, fe] = FIRST_SEGMENT;
  const [ns, ne] = NEXT_SEGMENT;
  const rep = m.runIndex;
  const e = m.errors || {};
  const bytes = { app: nint(m.appBytes), extra: nint(m.extraBytes), model: nint(m.modelBytes),
    total: [m.appBytes, m.extraBytes, m.modelBytes].every(Number.isFinite)
      ? Math.round(m.appBytes + m.extraBytes + m.modelBytes) : null };
  const cache = { cacheUsed: !!ctx.plan.cache };
  const out = [];
  out.push(baseRecord(ctx, "download", { start: fs, end: fe, rep, ms: m.assetDownloadMs, ok: !e.asset_download,
    error: e.asset_download, extra: { bytes } }));
  out.push(baseRecord(ctx, "first", { start: fs, end: fe, rep, ms: m.firstParagraphMs, ok: !e.first_paragraph,
    error: e.first_paragraph, extra: { ...cache, cacheHit: m.firstCacheHit ?? null, blocksSha256: m.firstHash ?? null,
      counts: { ...(m.firstCounts || {}), conversions: m.firstConversions ?? null,
        documentRequests: m.firstDocumentRequests ?? null } } }));
  out.push(baseRecord(ctx, "next", { start: ns, end: ne, rep, ms: m.nextSegmentMs, ok: !e.next_segment,
    error: e.next_segment, extra: { ...cache, cacheHit: m.nextCacheHit ?? null, blocksSha256: m.nextHash ?? null,
      counts: { ...(m.nextCounts || {}), conversions: m.nextConversions ?? null,
        documentRequests: m.nextDocumentRequests ?? null } } }));
  const wrong = m.firstHash && m.reopenHash && m.firstHash !== m.reopenHash;
  out.push(baseRecord(ctx, "reopen", { start: fs, end: fe, rep, ms: m.reopenMs, ok: !e.reopen && !wrong,
    error: e.reopen || (wrong ? "wrong_save" : null), extra: { cacheHit: null, blocksSha256: m.reopenHash ?? null,
      counts: { ...(m.reopenCounts || {}), conversions: m.reopenConvertCalls ?? null,
        documentRequests: m.reopenDocumentRequests ?? null, segmentRequests: m.reopenNetworkRequests ?? null } } }));
  out.push(baseRecord(ctx, "init", { start: fs, end: fe, rep, ms: m.engineInitMs, ok: !e.engine_init,
    error: e.engine_init }));
  out.push(baseRecord(ctx, "transfer", { start: fs, end: fe, rep, ok: !e.asset_download, error: e.asset_download,
    extra: { bytes, transfer: { sizeShownBeforeDownload: m.sizeShown ?? null,
      connectionNoticeShown: m.connectionNoticeShown ?? null, autoModelDownloads: m.modelRequestsBeforeStart ?? null } } }));
  if (ctx.plan.path === "fp32-webgpu") {
    const w = m.webgpu || {};
    out.push(baseRecord(ctx, "webgpu", { start: fs, end: fe, rep, ok: !!w.ran, error: w.ran ? null : (w.reason || null),
      extra: { webgpu: { available: w.available ?? null, adapter: w.adapter ?? null, fallback: w.fallback ?? null,
        modelLoaded: w.modelLoaded ?? null, ran: !!w.ran, outputOk: w.outputOk ?? null } } }));
  }
  return out;
}

/**
 * SW 네트워크 통계 차이(statsDelta) → PRD3 §8.2 전송량 {app, extra, model, total}.
 * 구성은 runRecords와 같다: 앱 본체(app) + 엔진·런타임(assets → extra) + 모델(model), total은 세 값의 합.
 * 값이 없거나 음수(통계가 초기화된 경우)면 그 칸은 null이고, 하나라도 null이면 total도 null(누락으로 집계).
 */
export function bytesFromDelta(d) {
  const pick = (c) => {
    const v = d && d[c] ? d[c].bytes : undefined;
    return Number.isFinite(v) && v >= 0 ? Math.round(v) : null;
  };
  const app = pick("app");
  const extra = pick("assets");
  const model = pick("model");
  return { app, extra, model, total: app !== null && extra !== null && model !== null ? app + extra + model : null };
}

/** 지속 실행 변환 하나(rep = 1부터 전체 순번). bytes = 그 변환(재시도·저장 확인 포함) 동안의 전송량(bytesFromDelta). */
export function sustainedRecord(ctx, { rep, seg, ms, ok, error, hash, counts, bytes = null }) {
  return baseRecord(ctx, "sustained", { start: seg[0], end: seg[1], rep, ms, ok, error,
    extra: { cacheUsed: !!ctx.plan.cache, cacheHit: false, blocksSha256: hash ?? null,
      counts: counts ? { ...counts, conversions: 1 } : { conversions: 1 }, bytes: bytes || null } });
}

/** 지속 실행 요약(PRD3 K7). s = measure-page.js가 모은 값. s.bytes = 실행 시작(자산 준비 전)부터 요약까지의 전송량. */
export function sustainedSummaryRecord(ctx, s) {
  const before = (s.beforeMs || []).filter(Number.isFinite);
  const after = (s.afterMs || []).filter(Number.isFinite);
  const bd = Number.isFinite(s.batteryStart) && Number.isFinite(s.batteryEnd)
    ? Math.round((s.batteryEnd - s.batteryStart) * 1000) / 1000 : null;
  return baseRecord(ctx, "sustained-summary", {
    start: FIRST_SEGMENT[0], end: FIRST_SEGMENT[1], ms: median((s.conversionMs || []).filter(Number.isFinite)),
    ok: !s.error, error: s.error || null,
    extra: { cacheUsed: !!ctx.plan.cache, bytes: s.bytes || null, sustained: {
      runs: s.loopConversions ?? 0, crashes: s.crashes ?? 0, reloads: s.unexpectedReloads ?? 0,
      wrongSaves: s.wrongSaves ?? 0, beforeMedianMs: roundMs(median(before)), afterMedianMs: roundMs(median(after)),
      increasePct: growthPct(before, after), elapsedS: Number.isFinite(s.elapsedMs)
        ? Math.round(s.elapsedMs / 100) / 10 : null,
      maxMemoryBytes: nint(s.maxMemoryBytes), batteryDelta: bd, thermal: "unmeasured",
      hiddenStopped: s.hiddenInterruptions > 0 ? true : (s.hiddenInterruptions === 0 ? false : null),
      hiddenRecovered: s.hiddenInterruptions > 0 ? s.hiddenRecoveries >= s.hiddenInterruptions : null,
      overloadStopped: s.overloadInterruptions > 0 ? true : (s.overloadInterruptions === 0 ? false : null),
      overloadRecovered: s.overloadInterruptions > 0 ? s.overloadRecoveries >= s.overloadInterruptions : null,
    } } });
}

// ---------------------------------------------------------------- 지속 실행 순서
/** 지속 실행 중간 구간 순환(1–5, 6–10, ...). n은 0부터. */
export function sustainedSegment(n) {
  return n % 2 === 0 ? [...FIRST_SEGMENT] : [...NEXT_SEGMENT];
}

/** 연속 처리를 끝낼지: 변환 수와 (숨김 시간을 뺀) 경과 시간 둘 다 하한을 넘었을 때만(횟수 상한 없음). */
export function sustainedDone(conversions, activeMs, minConversions = SUSTAINED_MIN_CONVERSIONS,
  minMs = SUSTAINED_MIN_MS) {
  return conversions >= minConversions && activeMs >= minMs;
}

/** 연속 구간 n번째(1부터) 변환 기록을 보낼지: 앞 SUSTAINED_RECORD_LIMIT회는 모두, 그 뒤는 실패만. */
export function sustainedShouldSend(n, ok, limit = SUSTAINED_RECORD_LIMIT) {
  return n <= limit || !ok;
}

// ---------------------------------------------------------------- 회차 종료(DEC-362·366 ①, 지시서 G4·G5)
// 15분 규칙으로 회차를 끝내거나 터널이 끊겼을 때 '회차 종료'가 보내는 오류 코드(서버 error 형식 안).
export const SESSION_END_CODES = Object.freeze(["session_timeout", "tunnel_lost"]);

/**
 * 다섯 시점 회차 하나의 시점별 "끝났는지". 끝남 = 시간 값이 있거나 실제 오류 코드가 이미 있음(실패도 끝난 결과).
 * transfer는 A 단계(다운로드·첫·다음·전송량 계산)가 끝났을 때(m.aDone), webgpu는 그 결과가 있을 때만 끝난 것이다.
 */
export function runPointsDone(m) {
  const e = (m && m.errors) || {};
  const has = (x) => Number.isFinite(x);
  return {
    download: has(m.assetDownloadMs) || !!e.asset_download,
    first: has(m.firstParagraphMs) || !!e.first_paragraph,
    next: has(m.nextSegmentMs) || !!e.next_segment,
    reopen: has(m.reopenMs) || !!e.reopen,
    init: has(m.engineInitMs) || !!e.engine_init,
    transfer: m.aDone === true,
    webgpu: !!m.webgpu,
  };
}

/**
 * '회차 종료' 기록(다섯 시점 시나리오). current = 진행 중 회차에서 모은 값(runRecords의 m, 없으면 그 회차는 시작 전).
 * 진행 중 회차의 끝난 시점은 runRecords 그대로, 끝나지 않은 시점과 runIndex 뒤 남은 계획 회차의 모든 시점은
 * `ms: null, ok: false, error: reason`. 회차 번호(rep)는 계획 순번 그대로다.
 */
export function sessionEndRecords(ctx, { runIndex, current = null, reason }) {
  if (!SESSION_END_CODES.includes(reason)) throw new Error(`reason must be one of ${SESSION_END_CODES.join(", ")}`);
  const out = [];
  const one = (m) => {
    const done = runPointsDone(m);
    for (const r of runRecords(ctx, m)) {
      out.push(done[r.metric] ? r : { ...r, ms: null, ok: false, error: reason });
    }
  };
  let i = runIndex;
  if (current) {
    one({ ...current, runIndex });
    i += 1;
  }
  for (; i <= ctx.plan.runs; i++) one({ runIndex: i, errors: {} });
  return out;
}

/** '회차 종료' 지속 실행 요약 한 건: 그때까지 모은 값 + 오류 코드(집계는 '실패 회차'로 분리한다, DEC-361). */
export function sessionEndSummaryRecord(ctx, s, reason) {
  if (!SESSION_END_CODES.includes(reason)) throw new Error(`reason must be one of ${SESSION_END_CODES.join(", ")}`);
  return sustainedSummaryRecord(ctx, { ...(s || {}), error: reason });
}

// ---------------------------------------------------------------- 저장소(벤치 Service Worker)
// sw.js가 Cache Storage에 쓰지 못하면(cache.put 실패, 저장 한도) 받기 실패와 구분되는 코드로 남긴다.
export const STORE_ERROR_HEADER = "x-flowbench-error";
export const STORE_ERROR_CODES = Object.freeze(["cache_put_quota_exceeded", "cache_put_failed"]);

/** cache.put 예외 → 오류 코드(sw.js와 같은 규칙). QuotaExceededError만 한도 초과로 본다. */
export function storeErrorCode(err) {
  return err && err.name === "QuotaExceededError" ? "cache_put_quota_exceeded" : "cache_put_failed";
}

/** SW 통계 두 시점 사이에 새로 생긴 저장 실패가 있으면 그 코드(한도 초과 우선), 없으면 null. */
export function storeFailureCode(before, after) {
  const b = (before && before.storeFailures) || {};
  const a = (after && after.storeFailures) || {};
  for (const code of STORE_ERROR_CODES) if ((a[code] || 0) > (b[code] || 0)) return code;
  return null;
}

/** 소프트웨어(대체) WebGPU 어댑터인지(DEC-349): isFallbackAdapter 참 또는 알려진 소프트웨어 렌더러 이름. */
export function softwareAdapter(adapter) {
  if (!adapter) return false;
  const i = adapter.info || {};
  if (adapter.isFallbackAdapter === true || i.isFallbackAdapter === true) return true;
  return /swiftshader|llvmpipe|lavapipe/i.test(`${i.vendor || ""} ${i.architecture || ""} ${i.device || ""} `
    + `${i.description || ""}`);
}

/**
 * fp32-webgpu 측정을 시작할 수 있는지(DEC-349). WSL2 Chrome은 미수행, 소프트웨어 어댑터도 판정 대상 실측이 아니므로
 * 시작하지 않는다. 그 밖 경로는 null(문제 없음).
 */
export function webgpuPlanBlock(path, envId, adapter) {
  if (path !== "fp32-webgpu") return null;
  if (envId === "wsl2-chrome") return "fp32_webgpu_not_measured_wsl2";
  if (softwareAdapter(adapter)) return "webgpu_software_adapter";
  return null;
}

/**
 * 회차 사이 저장소 정리 전후 사용량(navigator.storage.estimate). 서버 스키마에 `storage` 칸이 있을 때만 기록에 넣는다
 * (사본 RESULT_SPEC에는 없다: 스키마 변경은 serve.py와 같이 한다). spec에 없는 하위 키는 뺀다.
 */
export function storageField(spec, st) {
  const fs = spec && spec.storage && spec.storage.kind === "object" ? spec.storage.fields : null;
  if (!fs || !st) return undefined;
  const all = { usageBeforeClearBytes: nint(st.usageBefore), usageAfterClearBytes: nint(st.usageAfter),
    quotaBytes: nint(st.quota) };
  return Object.fromEntries(Object.entries(all).filter(([k]) => Object.hasOwn(fs, k)));
}

/** 자산 목록(asset_download에서 미리 받는 같은 출처 경로). 모델 경로는 ORT·pdf.js·모델 파일 포함. */
export function assetList(path, paths, ortFiles, pdfjsFiles) {
  const list = ["/vendor/docling.rs-wasm/docling_wasm.js", "/vendor/docling.rs-wasm/docling_wasm_bg.wasm"];
  const P = paths[path];
  if (P && P.model) {
    for (const f of ortFiles[P.ortBuild]) list.push(`/vendor/onnxruntime-web/${f}`);
    for (const f of pdfjsFiles) list.push(`/vendor/pdfjs-dist/${f}`);
    list.push(`/models/${P.model}`);
  }
  return list;
}

export function randomHex(n = 16, rand = Math.random) {
  let s = "";
  for (let i = 0; i < n; i++) s += Math.floor(rand() * 16).toString(16);
  return s;
}
