// T38 측정 모드 화면·순서 제어(벤치 전용, 제품과 무관). measure.html이 불러온다.
// 다섯 시점(PRD3 K5): 최초 자산 다운로드 / 앱 재실행 후 엔진 초기화 / 첫 문단(첫 5쪽, 실행 초기화 포함) /
// 다음 구간(6–10, 요청→첫 문단, 미리 읽기 없음) / 저장 구간 재열기(재실행 뒤 저장소에서 본문 표시, 변환·문서 요청 0).
// 회차마다: 저장소 비움 → 새로 열기(A: 자산 다운로드·첫 문단·다음 구간·저장) → 재실행(B: 재열기·엔진 초기화·전송).
// 지속 실행(PRD3 K7): 같은 5쪽 전 표본 → 30회 이상·5분 이상 연속 변환(숨김·과부하 중단과 복구) → 같은 5쪽 후 표본.
// 결과는 시간·바이트·건수·해시만 수집 엔드포인트로 보낸다(measure.js sanitizeRecord). 외부 주소 호출 0.

import { sha256Hex } from "./adapter.js";
import { measureHooks as H } from "./bench.js";
import * as M from "./measure.js";
import { ORT_FILES, ORT_VERSION, PATHS, PDFJS_FILES } from "./paths.js";

const $ = (id) => document.getElementById(id);
const enc = new TextEncoder();
const now = () => performance.now();
const INPUT_PREFIX = "/__flowbench/input/";

// 회차 종료(DEC-362·366 ①): 누른 뒤에는 진행 중이던 단계가 상태를 저장·전송·새로고침하지 않는다(종료 처리만 force로 쓴다).
let ended = null; // 종료 코드(session_timeout | tunnel_lost)
let liveState = null; // 지금 돌고 있는 단계가 쓰는 상태 객체(seq를 이어 쓰기 위해)
let liveRun = null; // 진행 중 회차에서 모은 값(runRecords의 m)
let liveSustained = null; // 진행 중 지속 실행 값(sustainedSummaryRecord의 s)
let liveMem = null;
let inflightSend = null; // B 단계가 회차 기록을 보내는 중이면 그 약속
let lastSentRun = 0; // 기록을 다 보낸 마지막 회차 번호

// ---------------------------------------------------------------- 상태(localStorage, 텍스트·바이트 없음)
function loadState() {
  try {
    return JSON.parse(localStorage.getItem(M.STATE_KEY) || "null");
  } catch {
    return null;
  }
}
function saveState(s, force = false) {
  if (ended && !force) return;
  localStorage.setItem(M.STATE_KEY, JSON.stringify(s));
  showPhase(s);
}
function clearState() {
  localStorage.removeItem(M.STATE_KEY);
  localStorage.removeItem(M.SUSTAINED_ACTIVE_KEY);
  showPhase(null);
}
function pending() {
  try {
    return JSON.parse(localStorage.getItem(M.PENDING_KEY) || "[]");
  } catch {
    return [];
  }
}
function setPending(list) {
  localStorage.setItem(M.PENDING_KEY, JSON.stringify(list));
  const el = $("pending-count");
  if (el) el.textContent = String(list.length);
}

// ---------------------------------------------------------------- 표시
function say(text) {
  const el = $("measure-status");
  if (el) el.textContent = text;
}
function showPhase(s) {
  const phase = s ? s.phase : "idle";
  document.documentElement.dataset.measurePhase = phase;
  const el = $("measure-phase");
  if (el) el.textContent = s ? `${phase} · ${s.plan.scenario} · ${s.runIndex || 1}/${s.plan.runs}` : "대기";
}
function logRow(text) {
  const ol = $("measure-log");
  if (!ol) return;
  const li = document.createElement("li");
  li.textContent = text;
  ol.append(li);
}
const fmt = (x) => (Number.isFinite(x) ? `${Math.round(x)} ms` : "—");

// ---------------------------------------------------------------- Service Worker·저장소
async function ensureServiceWorker() {
  if (!("serviceWorker" in navigator) || !self.caches) {
    throw Object.assign(new Error("service worker unavailable"), { code: "service_worker_unavailable" });
  }
  await navigator.serviceWorker.register("./sw.js", { scope: "./" });
  await navigator.serviceWorker.ready;
  if (!navigator.serviceWorker.controller) {
    await new Promise((resolve, reject) => {
      const t = setTimeout(() => reject(Object.assign(new Error("sw not controlling"), { code: "sw_not_controlling" })),
        15000);
      navigator.serviceWorker.addEventListener("controllerchange", () => {
        clearTimeout(t);
        resolve();
      }, { once: true });
    });
  }
}

async function swStats() {
  const c = await caches.open(M.CACHE_META);
  const r = await c.match(M.SW_STATS_KEY);
  return r ? r.json() : { network: {}, stored: {} };
}

async function stageInput(doc) {
  const resp = await fetch(M.DOCS[doc], { cache: "no-store" });
  if (!resp.ok) throw Object.assign(new Error(`input ${resp.status}`), { code: "input_not_found" });
  const c = await caches.open(M.CACHE_INPUT);
  await c.put(`${INPUT_PREFIX}${doc}`, resp);
}

async function readInput(doc) {
  const c = await caches.open(M.CACHE_INPUT);
  const r = await c.match(`${INPUT_PREFIX}${doc}`);
  if (!r) throw Object.assign(new Error("input not staged"), { code: "input_not_staged" });
  return new Uint8Array(await r.arrayBuffer());
}

function segKey(plan, s, e, tag = "") {
  return `${M.SEGMENT_KEY_PREFIX}${plan.doc}/${plan.path}/${s}-${e}${tag ? `/${tag}` : ""}`;
}

async function saveSegment(key, result) {
  const c = await caches.open(M.CACHE_SEGMENTS);
  const body = JSON.stringify({ documentId: result.documentId, startPage: result.startPage, endPage: result.endPage,
    blocks: result.blocks, assets: result.assets });
  await c.put(key, new Response(body, { headers: { "Content-Type": "application/json" } }));
}

async function loadSegment(key) {
  const c = await caches.open(M.CACHE_SEGMENTS);
  const r = await c.match(key);
  return r ? r.json() : null;
}

/** 자산 하나 받기. SW가 저장하지 못하면(507 + 오류 코드 머리글) 받기 실패와 다른 코드로 던진다. */
async function fetchAsset(u) {
  const r = await fetch(u);
  if (r.status === 507) {
    const code = r.headers.get(M.STORE_ERROR_HEADER);
    throw Object.assign(new Error(`asset store ${code}`),
      { code: M.STORE_ERROR_CODES.includes(code) ? code : "cache_put_failed" });
  }
  if (!r.ok) throw Object.assign(new Error(`asset ${r.status}`), { code: "asset_fetch_failed" });
  await r.arrayBuffer();
}

/** 저장소 사용량(navigator.storage.estimate). 못 재면 null. */
async function storageEstimate() {
  try {
    if (!navigator.storage || !navigator.storage.estimate) return null;
    const e = await navigator.storage.estimate();
    return { usage: Number.isFinite(e.usage) ? e.usage : null, quota: Number.isFinite(e.quota) ? e.quota : null };
  } catch {
    return null;
  }
}

async function clearStores() {
  await caches.delete(M.CACHE_ASSETS);
  await caches.delete(M.CACHE_SEGMENTS);
}

const hashBlocks = (blocks) => sha256Hex(enc.encode(M.blocksCanonical(blocks)));

// ---------------------------------------------------------------- 엔진·변환
async function prepareEngine(plan) {
  if (plan.path === "nomodel") return { ok: true };
  const r = await H.downloadModel({ path: plan.path });
  if (!r.ok) throw Object.assign(new Error(r.code), { code: r.code || "model_load_failed" });
  return r;
}

async function convert(plan, bytes, [s, e]) {
  return H.convertBytes(bytes, s, e, {}, null, { noCache: !plan.cache });
}

function withWatchdog(promise, ms) {
  promise.catch(() => {});
  let timer;
  const timeout = new Promise((resolve) => {
    timer = setTimeout(() => resolve({ watchdog: true }), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

function isStandalone() {
  return (self.matchMedia && matchMedia("(display-mode: standalone)").matches) || navigator.standalone === true;
}

async function battery() {
  try {
    if (!navigator.getBattery) return null;
    const b = await navigator.getBattery();
    return { level: b.level, charging: b.charging };
  } catch {
    return null;
  }
}

async function envNow(plan) {
  return M.envRecord({
    ua: navigator.userAgent, standalone: isStandalone(), envId: plan.envId, device: plan.device,
    servedFrom: plan.servedFrom, connection: plan.connection, tunnel: M.isTunnel(location.hostname),
    isolated: self.crossOriginIsolated === true, cores: navigator.hardwareConcurrency,
    memoryGb: navigator.deviceMemory, battery: await battery(), brightness: plan.brightness,
    powerSaveOff: plan.powerSaveOff,
  });
}

function buildNow(plan) {
  const m = H.currentModel();
  const P = PATHS[plan.path];
  return { commit: plan.commit, engineVersion: plan.engineVersion, ortVersion: P.model ? ORT_VERSION : null,
    modelSha256: P.model ? (m && m.modelSha256) || P.modelSha256 : null, parserVersion: null };
}

function backendNow(plan) {
  const m = H.currentModel();
  if (plan.path === "nomodel") return "wasm";
  return m && m.ok ? m.backend : PATHS[plan.path].backend;
}

/** 기록 공통 문맥. seq는 상태에 남겨 새로고침 뒤에도 이어진다. */
async function context(state) {
  return {
    plan: state.plan, env: await envNow(state.plan), build: buildNow(state.plan), backend: backendNow(state.plan),
    seq: () => {
      state.seq = (state.seq || 0) + 1;
      return state.seq;
    },
    at: () => new Date().toISOString(),
  };
}

/** K6: WebGPU 경로에서 어댑터·모델 로드·실제 실행·출력 확인. */
async function webgpuNow(result) {
  let adapter = null;
  try {
    const info = await H.envInfo();
    adapter = info.webgpu.adapter;
  } catch {
    adapter = null;
  }
  const m = H.currentModel();
  const label = adapter ? M.cleanLabel(`${adapter.info.vendor || ""} ${adapter.info.architecture || ""}`.trim()) : null;
  const ran = M.webgpuRan(result);
  const outputOk = !!(result && !result.error && Array.isArray(result.blocks) && result.blocks.length > 0);
  let reason = null;
  if (!ran) {
    if (!navigator.gpu) reason = "webgpu_unavailable";
    else if (!adapter) reason = "no_adapter";
    else if (m && m.ok && m.backend !== "webgpu") reason = "webgpu_fell_back_to_wasm";
    else if (result && result.error) reason = result.error.code;
    else reason = "webgpu_not_run";
  }
  return { available: !!adapter, adapter: label, fallback: adapter ? adapter.isFallbackAdapter : null,
    modelLoaded: !!(m && m.ok), ran, outputOk, reason };
}

// ---------------------------------------------------------------- 전송
let serverSpec = null; // GET /api/results/schema의 fields(정본). 못 받으면 measure.js 사본

async function loadServerSpec() {
  try {
    const r = await fetch(M.SCHEMA_ENDPOINT, { cache: "no-store" });
    if (!r.ok) return { ok: false, code: `schema_http_${r.status}` };
    const j = await r.json();
    if (j.schema !== M.SCHEMA_VERSION || !j.fields) return { ok: false, code: "schema_mismatch" };
    serverSpec = j.fields;
    return { ok: true };
  } catch {
    return { ok: false, code: "schema_unreachable" };
  }
}

async function send(record, force = false) {
  if (ended && !force) return { ok: false, code: "session_ended" };
  let clean;
  try {
    clean = M.sanitizeRecord(record, serverSpec || M.RESULT_SPEC);
  } catch (e) {
    return { ok: false, code: e.code || "record_rejected", problems: e.problems };
  }
  try {
    const resp = await fetch(M.RESULTS_ENDPOINT, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(clean), cache: "no-store" });
    if (!resp.ok) throw Object.assign(new Error(`send ${resp.status}`), { code: `send_http_${resp.status}` });
    return { ok: true };
  } catch (e) {
    setPending([...pending(), clean]);
    return { ok: false, code: e.code || "send_failed" };
  }
}

async function sendAll(records, force = false) {
  let failed = 0;
  let code = null;
  for (const r of records) {
    const out = await send(r, force);
    if (!out.ok) {
      failed += 1;
      code = code || out.code;
    }
  }
  return { ok: failed === 0, failed, code };
}

async function resend() {
  const list = pending();
  const left = [];
  for (const r of list) {
    try {
      const resp = await fetch(M.RESULTS_ENDPOINT, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(r), cache: "no-store" });
      if (!resp.ok) left.push(r);
    } catch {
      left.push(r);
    }
  }
  setPending(left);
  return { sent: list.length - left.length, left: left.length };
}

// ---------------------------------------------------------------- 다섯 시점 회차
function relaunch(state) {
  if (ended) return;
  saveState(state);
  if (state.plan.relaunch === "manual") {
    say("앱(탭)을 완전히 종료한 뒤 다시 여세요. 다시 열면 측정이 이어집니다.");
    return;
  }
  location.reload();
}

async function phaseClear(state) {
  if (ended) return;
  liveState = state;
  liveRun = null;
  say(`회차 ${state.runIndex}: 저장소 비우는 중`);
  const before = await storageEstimate();
  await clearStores();
  const after = await storageEstimate();
  // 회차 사이 정리가 실제 사용량을 줄였는지 확인할 값(서버 스키마에 칸이 있을 때만 download 기록에 넣는다)
  state.storage = { usageBefore: before ? before.usage : null, usageAfter: after ? after.usage : null,
    quota: after ? after.quota : (before ? before.quota : null) };
  logRow(`회차 ${state.runIndex} 정리: 저장소 사용량 ${before ? before.usage : "—"} → ${after ? after.usage : "—"} B`);
  state.snap = await swStats();
  state.phase = "A";
  saveState(state);
  if (ended) return;
  location.reload(); // 앱 본체도 빈 저장소에서 다시 받는다(앱 본체 바이트)
}

/** 구간 하나를 재고 건수·해시·요청 수를 모은다. 실패 구간은 ms null + 오류 코드. */
async function measureSegment(plan, bytes, seg, prep) {
  const out = { ms: null, error: null, result: null };
  const s0 = await swStats();
  const c0 = H.stats();
  const t0 = now();
  try {
    if (prep) await prep();
    const r = await convert(plan, bytes(), seg);
    out.result = r;
    if (r.error) out.error = r.error.code;
    else out.ms = now() - t0;
  } catch (e) {
    out.error = e.code || "convert_failed";
  }
  const s1 = await swStats();
  // 모델·자산을 저장소에 쓰지 못해 실패했으면 받기 실패 코드 대신 저장 실패 코드를 남긴다
  if (out.error) out.error = M.storeFailureCode(s0, s1) || out.error;
  const d = M.statsDelta(s0, s1);
  out.conversions = H.stats().convertCalls - c0.convertCalls;
  out.documentRequests = d.document.requests;
  out.cacheHit = out.result ? !!out.result.cacheHit : null;
  if (out.result && !out.result.error) {
    out.hash = await hashBlocks(out.result.blocks);
    out.counts = M.blockCounts(out.result.blocks);
  }
  return out;
}

async function phaseA(state) {
  const { plan } = state;
  const m = { runIndex: state.runIndex, errors: {} };
  liveState = state;
  liveRun = m;
  say(`회차 ${state.runIndex}: 최초 자산 다운로드`);
  const list = M.assetList(plan.path, PATHS, ORT_FILES, PDFJS_FILES);
  const t0 = now();
  try {
    await Promise.all(list.map(fetchAsset));
    m.assetDownloadMs = now() - t0;
  } catch (e) {
    m.errors.asset_download = M.storeFailureCode(state.snap, await swStats()) || e.code || "asset_fetch_failed";
  }

  // 첫 5쪽: 기기에 있는 파일을 고른 것과 같은 자리(입력 저장소에서 읽기, 문서 네트워크 요청 0)부터 첫 문단 표시까지.
  // 실행 초기화(워커·엔진, 모델 경로는 모델 읽기·세션 생성)를 포함한다. 최초 자산 다운로드는 위에서 따로 쟀다.
  say(`회차 ${state.runIndex}: 첫 ${M.FIRST_SEGMENT.join("–")}쪽`);
  let bytes = null;
  const first = await measureSegment(plan, () => bytes, M.FIRST_SEGMENT, async () => {
    bytes = await readInput(plan.doc);
    await prepareEngine(plan);
  });
  Object.assign(m, { firstParagraphMs: first.ms, firstHash: first.hash ?? null, firstCounts: first.counts || null,
    firstConversions: first.conversions, firstDocumentRequests: first.documentRequests, firstCacheHit: first.cacheHit });
  if (first.error) m.errors.first_paragraph = first.error;

  let next = null;
  if (bytes) {
    say(`회차 ${state.runIndex}: 다음 ${M.NEXT_SEGMENT.join("–")}쪽`);
    next = await measureSegment(plan, () => bytes, M.NEXT_SEGMENT, null);
    Object.assign(m, { nextSegmentMs: next.ms, nextHash: next.hash ?? null, nextCounts: next.counts || null,
      nextConversions: next.conversions, nextDocumentRequests: next.documentRequests, nextCacheHit: next.cacheHit });
    if (next.error) m.errors.next_segment = next.error;
  } else {
    m.errors.next_segment = "skipped_after_first_failure";
  }
  // 앱 본체 중 브라우저가 늦게 읽을 수 있는 매니페스트도 이 회차에 저장해 둔다(재열기 때 네트워크 요청 0을 흐리지 않게)
  await fetch("./bench-manifest.json").then((r) => r.arrayBuffer()).catch(() => {});
  if (first.hash) await saveSegment(segKey(plan, ...M.FIRST_SEGMENT), first.result);
  if (next && next.hash) await saveSegment(segKey(plan, ...M.NEXT_SEGMENT), next.result);
  if (plan.path === "fp32-webgpu") m.webgpu = await webgpuNow(first.result);
  const d = M.statsDelta(state.snap, await swStats());
  m.appBytes = d.app.bytes;
  m.extraBytes = d.assets.bytes;
  m.modelBytes = d.model.bytes;
  m.backend = backendNow(plan);
  m.aDone = true; // A 단계 끝(전송량까지 계산함). 회차 종료가 transfer를 끝난 시점으로 본다
  state.partial = m;
  state.phase = "B";
  logRow(`회차 ${state.runIndex} A: 자산 ${fmt(m.assetDownloadMs)}, 첫 문단 ${fmt(m.firstParagraphMs)}, ` +
    `다음 구간 ${fmt(m.nextSegmentMs)}`);
  relaunch(state);
}

async function phaseB(state) {
  const { plan } = state;
  const m = state.partial || { runIndex: state.runIndex, errors: {} };
  m.errors = m.errors || {};
  liveState = state;
  liveRun = m;
  // 저장 구간 재열기: 재실행 뒤 목록에서 문서를 고른 자리부터 저장한 본문(첫 문단) 표시까지. 변환·문서 요청 0이어야 한다.
  say(`회차 ${state.runIndex}: 저장 구간 재열기`);
  const c0 = H.stats();
  const s0 = await swStats();
  let t0 = now();
  try {
    const seg = await loadSegment(segKey(plan, ...M.FIRST_SEGMENT));
    if (!seg) throw Object.assign(new Error("no saved segment"), { code: "segment_not_saved" });
    await H.showFirstParagraph(seg);
    m.reopenMs = now() - t0;
    m.reopenHash = await hashBlocks(seg.blocks);
    m.reopenCounts = M.blockCounts(seg.blocks);
  } catch (e) {
    m.errors.reopen = e.code || "reopen_failed";
  }
  const d = M.statsDelta(s0, await swStats());
  m.reopenConvertCalls = H.stats().convertCalls - c0.convertCalls;
  m.reopenNetworkRequests = M.CATEGORIES.reduce((n, c) => n + d[c].requests, 0);
  m.reopenDocumentRequests = d.document.requests;

  // 앱 재실행 뒤 엔진 초기화: 워커 시작 + 엔진(저장소의 WASM) 초기화. 모델 경로는 저장소의 모델 읽기·SHA-256 확인·세션 생성까지.
  say(`회차 ${state.runIndex}: 재실행 후 엔진 초기화`);
  t0 = now();
  try {
    if (plan.path === "nomodel") await H.init();
    else await prepareEngine(plan);
    m.engineInitMs = now() - t0;
  } catch (e) {
    m.errors.engine_init = e.code || "engine_init_failed";
  }
  m.modelRequestsBeforeStart = plan.modelRequestsBeforeStart;
  m.sizeShown = plan.sizeShown;
  m.connectionNoticeShown = plan.connectionNoticeShown;
  const ctx = await context(state);
  ctx.backend = m.backend || ctx.backend;
  const records = M.runRecords(ctx, m);
  const storage = M.storageField(serverSpec, state.storage);
  if (storage) for (const r of records) if (r.metric === "download") r.storage = storage;
  if (ended) return undefined;
  // 보내기 시작한 회차는 회차 종료가 눌려도 끝까지 보낸다(force). 다 보낸 회차 번호는 같은 약속 안에서 남긴다
  inflightSend = sendAll(records, true).then((r) => {
    lastSentRun = state.runIndex;
    return r;
  });
  const sent = await inflightSend;
  inflightSend = null;
  if (ended) return undefined;
  logRow(`회차 ${state.runIndex} B: 재열기 ${fmt(m.reopenMs)}, 엔진 초기화 ${fmt(m.engineInitMs)}, ` +
    `전송 ${sent.ok ? "완료" : `실패 ${sent.failed}건(${sent.code})`}`);
  state.results = [...(state.results || []), { runIndex: state.runIndex, sent: sent.ok, failed: sent.failed,
    code: sent.code || null }];
  delete state.partial;
  if (state.runIndex < plan.runs) {
    state.runIndex += 1;
    state.phase = "clear";
    saveState(state);
    return phaseClear(state);
  }
  state.phase = "done";
  saveState(state);
  say(`측정 끝: ${plan.runs}회, 전송 실패 회차 ${state.results.filter((r) => !r.sent).length}`);
  return undefined;
}

// ---------------------------------------------------------------- 지속 실행(K7)
const hidden = { since: null, totalMs: 0, pendingRecovery: 0, interruptions: 0 };

function markHidden() {
  if (hidden.since !== null) return;
  hidden.since = now();
  hidden.interruptions += 1;
  hidden.pendingRecovery += 1;
}

function markVisible() {
  if (hidden.since === null) return;
  hidden.totalMs += now() - hidden.since;
  hidden.since = null;
}

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden") markHidden();
  else markVisible();
});

/** 화면이 숨겨지면(비활성화) 새 변환을 시작하지 않고 기다린다(중단). 다시 보이면 이어 간다(복구). */
async function waitVisible() {
  while (document.visibilityState === "hidden") {
    await new Promise((r) => setTimeout(r, 250));
  }
  markVisible();
}

function memorySampler() {
  const s = { max: null, source: "unmeasured", stop: false, running: null };
  const useUa = self.crossOriginIsolated === true && typeof performance.measureUserAgentSpecificMemory === "function";
  if (useUa) {
    s.source = "measureUserAgentSpecificMemory";
    s.running = (async () => {
      while (!s.stop) {
        try {
          const r = await performance.measureUserAgentSpecificMemory();
          s.max = Math.max(s.max || 0, r.bytes);
        } catch {
          return;
        }
        await new Promise((r) => setTimeout(r, 2000));
      }
    })();
  } else if (performance.memory && Number.isFinite(performance.memory.usedJSHeapSize)) {
    s.source = "performance.memory";
  }
  s.sample = () => {
    if (s.source === "performance.memory") s.max = Math.max(s.max || 0, performance.memory.usedJSHeapSize);
  };
  return s;
}

async function prefetchAssets(plan) {
  for (const u of M.assetList(plan.path, PATHS, ORT_FILES, PDFJS_FILES)) await fetchAsset(u);
}

async function runSustained(state) {
  const { plan } = state;
  localStorage.setItem(M.SUSTAINED_ACTIVE_KEY, plan.planId);
  const s = { conversionMs: [], beforeMs: [], afterMs: [], loopConversions: 0, crashes: 0, wrongSaves: 0,
    overloadInterruptions: 0, overloadRecoveries: 0, hiddenRecoveries: 0, unexpectedReloads: 0, error: null };
  liveState = state;
  liveSustained = s;
  const bat0 = await battery();
  s.batteryStart = bat0 ? bat0.level : null;
  const mem = memorySampler();
  liveMem = mem;
  let bytes;
  const refHash = new Map();
  let rep = 0;
  let lastCtx = null;
  const prep0 = await swStats();
  // PRD3 §8.2 전송량: 요약은 이 시점(자산 준비 전)부터의 SW 네트워크 바이트. 새로고침 뒤 중단 요약도 같은 기준을 쓴다.
  state.sustainedStats0 = prep0;
  saveState(state);
  try {
    say("지속 실행: 자산 준비");
    await prefetchAssets(plan);
    bytes = await readInput(plan.doc);
    await prepareEngine(plan);
  } catch (e) {
    s.error = M.storeFailureCode(prep0, await swStats()) || e.code || "prepare_failed";
  }
  let failures = 0;

  /**
   * 변환 하나: 워치독(과부하) → 워커를 끊고 다시 시작 → 같은 구간 재시도. 성공이면 ms.
   * 기록은 loopN이 없으면(전후 표본) 늘 보내고, 연속 구간은 sustainedShouldSend(앞 400회 + 실패)일 때만 보낸다.
   */
  async function one(seg, tag, forceOverload = false, loopN = null) {
    await waitVisible();
    const st0 = await swStats(); // 이 변환의 전송량 기준(시간 측정 밖)
    const hiddenBefore = hidden.interruptions;
    const t0 = now();
    let r;
    try {
      r = await withWatchdog(convert(plan, bytes, seg), forceOverload ? 1 : M.WATCHDOG_MS);
    } catch (e) {
      s.crashes += 1; // 워커 오류·종료처럼 결과 없이 끝난 변환
      r = { error: { code: e.code || "convert_crashed" } };
    }
    if (r && r.watchdog) {
      s.overloadInterruptions += 1;
      say(`과부하 중단(${seg.join("–")}쪽): 워커를 끊고 다시 시작`);
      H.resetEngine();
      try {
        await prepareEngine(plan);
        r = await withWatchdog(convert(plan, bytes, seg), M.WATCHDOG_MS);
        if (r && !r.watchdog && !r.error) s.overloadRecoveries += 1;
      } catch (e) {
        r = { error: { code: e.code || "recover_failed" } };
      }
    }
    // 변환 도중 숨김이 끼면 그 시간은 처리 지연이 아니므로 시간 표본에서 뺀다(횟수·실패·저장 검사는 그대로)
    const overlapped = hidden.interruptions !== hiddenBefore;
    const ms = now() - t0;
    mem.sample();
    let ok = !!(r && !r.watchdog && !r.error);
    let hash = null;
    let counts = null;
    let saveErr = null;
    if (ok) {
      if (hidden.pendingRecovery > 0) {
        s.hiddenRecoveries += hidden.pendingRecovery;
        hidden.pendingRecovery = 0;
      }
      hash = await hashBlocks(r.blocks);
      counts = M.blockCounts(r.blocks);
      // 저장 키는 구간별 하나를 덮어쓴다(수천 회 연속 처리에서 저장소가 회차 수만큼 커지지 않게). 오저장 검사는 그대로.
      const key = segKey(plan, seg[0], seg[1], `sustained-${tag}`);
      try {
        await saveSegment(key, r);
      } catch (e) {
        saveErr = M.storeErrorCode(e); // 저장소에 쓰지 못함(한도 등): 오저장이 아니라 저장 실패로 이 변환을 실패 처리
      }
      if (saveErr) {
        ok = false;
      } else {
        const back = await loadSegment(key);
        const hb = back ? await hashBlocks(back.blocks) : null;
        const ref = refHash.get(seg.join("-"));
        if (!ref) refHash.set(seg.join("-"), hash);
        if (hb !== hash || (ref && ref !== hash)) s.wrongSaves += 1;
      }
    }
    rep += 1;
    if (!ok) failures += 1;
    const err = ok ? null : saveErr
      || (r && r.watchdog ? "overload_not_recovered" : (r && r.error && r.error.code) || "failed");
    if (loopN === null || M.sustainedShouldSend(loopN, ok)) {
      const bytes = M.bytesFromDelta(M.statsDelta(st0, await swStats())); // 변환·재시도·저장 확인 동안 받은 바이트
      lastCtx = await context(state);
      await send(M.sustainedRecord(lastCtx, { rep, seg, ms: ok && !overlapped ? ms : null, ok, error: err, hash,
        counts, bytes }));
    }
    saveState(state);
    return ok && !overlapped ? ms : null;
  }

  if (!s.error) {
    for (let i = 0; i < M.SUSTAINED_SAMPLE_RUNS && !ended; i++) {
      say(`지속 실행: 이전 표본 ${i + 1}/${M.SUSTAINED_SAMPLE_RUNS}`);
      const ms = await one(M.FIRST_SEGMENT, `before-${i}`);
      if (ms !== null) s.beforeMs.push(ms);
    }
    const loopStart = now();
    const hiddenAtStart = hidden.totalMs;
    let n = 0;
    for (;;) {
      if (ended) break;
      const active = now() - loopStart - (hidden.totalMs - hiddenAtStart);
      if (M.sustainedDone(n, active, plan.minConversions, plan.minMs)) break;
      const seg = M.sustainedSegment(n);
      n += 1;
      say(`지속 실행: 연속 ${n}회째 (${seg.join("–")}쪽, ${Math.round(active / 1000)}초)`);
      const ms = await one(seg, "loop", plan.overloadAt === n, n);
      if (ms !== null) s.conversionMs.push(ms);
      s.loopConversions = n; // 회차 종료가 그때까지의 값으로 요약을 보낼 수 있게
      s.elapsedMs = now() - loopStart - (hidden.totalMs - hiddenAtStart);
      if (failures >= M.SUSTAINED_FAILURE_LIMIT) {
        s.error = "sustained_failure_limit";
        break;
      }
    }
    s.loopConversions = n;
    s.elapsedMs = now() - loopStart - (hidden.totalMs - hiddenAtStart);
    for (let i = 0; i < M.SUSTAINED_SAMPLE_RUNS && !s.error && !ended; i++) {
      say(`지속 실행: 이후 표본 ${i + 1}/${M.SUSTAINED_SAMPLE_RUNS}`);
      const ms = await one(M.FIRST_SEGMENT, `after-${i}`);
      if (ms !== null) s.afterMs.push(ms);
    }
  }
  mem.stop = true;
  if (ended) return;
  if (mem.running) await Promise.race([mem.running, new Promise((r) => setTimeout(r, 3000))]);
  const bat1 = await battery();
  Object.assign(s, { hiddenInterruptions: hidden.interruptions, maxMemoryBytes: mem.max,
    batteryStart: bat0 ? bat0.level : null, batteryEnd: bat1 ? bat1.level : null,
    bytes: M.bytesFromDelta(M.statsDelta(prep0, await swStats())) });
  localStorage.removeItem(M.SUSTAINED_ACTIVE_KEY);
  liveSustained = null; // 요약을 이 경로가 보낸다(회차 종료가 같은 실행의 요약을 다시 보내지 않게)
  const sent = await send(M.sustainedSummaryRecord(await context(state), s));
  state.phase = "done";
  state.results = [{ runIndex: 1, sent: sent.ok, code: sent.code || null }];
  saveState(state);
  logRow(`지속 실행: 연속 ${s.loopConversions}회, 시간 표본 ${s.conversionMs.length}, 증가율 ` +
    `${M.growthPct(s.beforeMs, s.afterMs)}%, 메모리 ${mem.source}, 전송 ${sent.ok ? "완료" : `실패(${sent.code})`}`);
  say("지속 실행 끝");
}

/** 지속 실행 도중 페이지가 다시 열렸다(강제 탭 종료·새로고침): 중단 요약을 보낸다. */
async function reportUnexpectedReload(state) {
  localStorage.removeItem(M.SUSTAINED_ACTIVE_KEY);
  // 전송량: 중단된 실행의 시작 통계(state.sustainedStats0)부터 다시 열린 지금까지(다시 받은 앱 본체 포함). 기준이 없으면 null
  const bytes = state.sustainedStats0 ? M.bytesFromDelta(M.statsDelta(state.sustainedStats0, await swStats())) : null;
  const sent = await send(M.sustainedSummaryRecord(await context(state), { unexpectedReloads: 1,
    error: "unexpected_reload", bytes }));
  state.phase = "done";
  state.results = [{ runIndex: 1, sent: sent.ok, code: sent.code || null }];
  saveState(state);
  say("지속 실행 중 페이지가 다시 열렸습니다(중단 기록 전송)");
}

// ---------------------------------------------------------------- 회차 종료(DEC-362·366 ①)
/**
 * 15분 규칙(session_timeout)·터널 끊김(tunnel_lost)으로 회차를 끝낸다. 진행 중 회차의 끝난 시점은 그대로 보내고,
 * 끝나지 않은 시점과 남은 계획 회차는 ok:false + 종료 코드로 보낸다. 지속 실행은 그때까지의 값으로 요약 한 건.
 * 이미 기록을 다 보낸 회차는 다시 보내지 않는다. 끝나면 상태는 done(ended = 코드)이고, 새 측정은 새로고침 뒤에 시작한다.
 */
async function endSession(reason) {
  if (!M.SESSION_END_CODES.includes(reason)) return { ok: false, errors: ["bad_reason"] };
  if (ended) return { ok: false, errors: ["already_ended"] };
  const state = liveState || loadState();
  if (!state || state.phase === "done") return { ok: false, errors: ["no_measure_in_progress"] };
  ended = reason;
  if (inflightSend) await inflightSend.catch(() => {});
  if (!serverSpec) await loadServerSpec();
  const ctx = await context(state);
  let records = [];
  if (state.plan.scenario === "sustained") {
    if (liveSustained || localStorage.getItem(M.SUSTAINED_ACTIVE_KEY) === state.plan.planId) {
      const s = { ...(liveSustained || {}) };
      const bat1 = await battery();
      Object.assign(s, { hiddenInterruptions: hidden.interruptions, maxMemoryBytes: liveMem ? liveMem.max : null,
        batteryEnd: bat1 ? bat1.level : null,
        bytes: state.sustainedStats0 ? M.bytesFromDelta(M.statsDelta(state.sustainedStats0, await swStats())) : null });
      if (liveMem) liveMem.stop = true;
      records = [M.sessionEndSummaryRecord(ctx, s, reason)];
    }
    localStorage.removeItem(M.SUSTAINED_ACTIVE_KEY);
  } else {
    let runIndex = state.runIndex || 1;
    let current = null;
    if (lastSentRun >= runIndex) runIndex += 1; // 이 회차 기록은 B 단계가 이미 보냈다
    else if (state.phase === "A" || state.phase === "B") {
      const m = liveRun && liveRun.runIndex === runIndex ? liveRun : state.partial;
      if (m) {
        current = JSON.parse(JSON.stringify(m));
        if (!current.aDone && state.snap) { // A 단계 도중: 지금까지 받은 바이트(앱 본체·엔진·모델)
          const d = M.statsDelta(state.snap, await swStats());
          Object.assign(current, { appBytes: d.app.bytes, extraBytes: d.assets.bytes, modelBytes: d.model.bytes });
        }
        ctx.backend = current.backend || ctx.backend;
      }
    }
    records = M.sessionEndRecords(ctx, { runIndex, current, reason });
  }
  const sent = await sendAll(records, true);
  state.phase = "done";
  state.ended = reason;
  state.results = [...(state.results || []), { ended: reason, records: records.length, sent: sent.ok,
    failed: sent.failed, code: sent.code || null }];
  saveState(state, true);
  const msg = `회차 종료(${reason}): 기록 ${records.length}건 전송, 실패 ${sent.failed}건`
    + (sent.failed ? "(못 보낸 결과 다시 보내기)" : "");
  logRow(msg);
  say(msg);
  return { ok: true, records: records.length, failed: sent.failed };
}

// ---------------------------------------------------------------- 시작·재개
async function start(params) {
  if (ended) return { ok: false, errors: ["reload_after_session_end"] };
  const p = M.parseMeasureParams(params);
  if (p.errors.length) return { ok: false, errors: p.errors };
  const cur = loadState();
  if (cur && cur.phase !== "done") return { ok: false, errors: ["measure_in_progress"] };
  const envId = M.envIdOf(navigator.userAgent, isStandalone(), p.envId);
  if (!envId) return { ok: false, errors: ["unknown_env_id"] };
  if (p.path === "fp32-webgpu") {
    // DEC-349: WSL2 Chrome·소프트웨어(대체) WebGPU 어댑터에서는 fp32-webgpu를 판정 대상 실측으로 내지 않는다(미수행)
    let adapter = null;
    try {
      adapter = (await H.envInfo()).webgpu.adapter;
    } catch {
      adapter = null;
    }
    const block = M.webgpuPlanBlock(p.path, envId, adapter);
    if (block) return { ok: false, errors: [block] };
  }
  try {
    await ensureServiceWorker();
  } catch (e) {
    return { ok: false, errors: [e.code || "service_worker_unavailable"] };
  }
  const spec = await loadServerSpec();
  if (!spec.ok) return { ok: false, errors: [spec.code] };
  await showPreInfo(p.path); // 계획 경로의 다운로드 전 크기를 보인다(모델 요청 0, HEAD만)
  if (!preInfo || !preInfo.engineVersion) return { ok: false, errors: ["engine_files_missing"] };
  const plan = { ...p, planId: M.randomHex(16, () => crypto.getRandomValues(new Uint32Array(1))[0] / 2 ** 32) };
  delete plan.errors;
  plan.engineVersion = preInfo.engineVersion; // vendor.json 버전(DEC-286 승인 2.100.1). 실패 회차도 build에 넣는다
  const atStart = await swStats();
  // PRD3 K8 "선택 모델을 자동으로 받지 않는다": 이 페이지를 연 뒤 시작을 누르기 전까지 모델 네트워크 요청 수
  plan.modelRequestsBeforeStart = ((atStart.network.model || {}).requests || 0)
    - ((loadStats0.network.model || {}).requests || 0);
  plan.sizeShown = sizeShown;
  plan.connectionNoticeShown = sizeShown; // 같은 문장에 "연결 필요: 예/아니오"가 함께 나온다
  try {
    await stageInput(plan.doc);
  } catch (e) {
    return { ok: false, errors: [e.code || "input_not_found"] };
  }
  const state = { plan, runIndex: 1, seq: 0, phase: plan.scenario === "sustained" ? "sustained" : "clear",
    results: [] };
  saveState(state);
  await H.selectPath({ path: plan.path });
  if (plan.scenario === "sustained") {
    runSustained(state).catch((e) => say(`지속 실행 실패: ${e.code || e.message}`));
  } else {
    phaseClear(state).catch((e) => say(`실패: ${e.code || e.message}`));
  }
  return { ok: true, planId: plan.planId };
}

async function resume() {
  const state = loadState();
  showPhase(state);
  if (!state || state.phase === "done") return undefined;
  await ensureServiceWorker();
  await loadServerSpec();
  await H.selectPath({ path: state.plan.path }); // ?path= 와 계획 경로가 다를 수 있다(타이머 밖, 모델 요청 0)
  if (state.phase === "clear") return phaseClear(state);
  if (state.phase === "A") return phaseA(state);
  if (state.phase === "B") return phaseB(state);
  if (state.phase === "sustained" && localStorage.getItem(M.SUSTAINED_ACTIVE_KEY) === state.plan.planId) {
    return reportUnexpectedReload(state);
  }
  return undefined;
}

// ---------------------------------------------------------------- 화면
let loadStats0 = { network: {} };
let preInfo = null;
let sizeShown = false; // 다운로드 전 크기·연결 필요 여부를 화면에 보였는지(PRD3 K8)

function formParams() {
  const f = $("measure-form");
  const v = (n) => (f.elements[n] ? f.elements[n].value : "");
  return { path: v("path"), doc: v("doc"), runs: v("runs"), scenario: v("scenario"), relaunch: v("relaunch"),
    device: v("device"), connection: v("connection"), commit: v("commit"), overload_at: v("overload_at"),
    served_from: v("served_from"), env_id: v("env_id"), brightness: v("brightness"),
    power_save_off: v("power_save_off"), cache: f.elements.cache && f.elements.cache.checked ? "1" : "0" };
}

async function showPreInfo(path) {
  const el = $("pre-download");
  sizeShown = false;
  try {
    await H.selectPath({ path });
    preInfo = await H.downloadInfo();
    if (el) {
      el.textContent = `엔진 ${preInfo.bytes.toLocaleString()} B(전송)` + (preInfo.model
        ? ` + 모델 ${preInfo.model.rawBytes.toLocaleString()} B(원본) + 실행 파일 ${preInfo.pathFilesBytes.toLocaleString()} B,`
          + ` 예상 합계 ${preInfo.totalBytesEstimate.toLocaleString()} B. 모델은 시작을 눌러야 받습니다.`
        : ". 모델 없음.") + ` 연결 필요: ${preInfo.needsNetwork ? "예" : "아니오"}`;
      sizeShown = preInfo.files.every((x) => x.status === 200);
    }
  } catch (e) {
    preInfo = null;
    if (el) el.textContent = `크기 확인 실패: ${e.message}`;
  }
}

function wire() {
  const f = $("measure-form");
  if (!f) return;
  const q = M.parseMeasureParams(location.search);
  for (const [k, v] of Object.entries({ path: q.path, doc: q.doc, runs: q.runs, scenario: q.scenario,
    relaunch: q.relaunch, device: q.device || M.defaultDevice(navigator.userAgent), connection: q.connection,
    commit: q.commit || "", overload_at: q.overloadAt ?? "", served_from: q.servedFrom, env_id: q.envId || "",
    brightness: q.brightness || "", power_save_off: q.powerSaveOff === null ? "" : (q.powerSaveOff ? "1" : "0") })) {
    if (f.elements[k] && v !== null && v !== undefined) f.elements[k].value = String(v);
  }
  if (f.elements.cache) f.elements.cache.checked = q.cache;
  f.elements.path.addEventListener("change", () => showPreInfo(f.elements.path.value));
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const r = await start(formParams());
    if (!r.ok) say(`시작 못 함: ${r.errors.join(", ")}`);
  });
  $("measure-cancel").addEventListener("click", async () => {
    clearState();
    await clearStores();
    say("취소하고 저장소를 비웠습니다");
  });
  $("measure-end").addEventListener("click", async () => {
    const reason = $("measure-end-reason").value;
    if (!confirm(`회차를 끝내고 끝나지 않은 몫을 ${reason}로 보낼까요?`)) return;
    const r = await endSession(reason);
    if (!r.ok) {
      say(`회차 종료 못 함: ${r.errors.join(", ")}`);
      return;
    }
    setTimeout(() => location.reload(), 1500); // 진행 중이던 변환을 끊는다(상태는 done으로 저장됨)
  });
  $("measure-resend").addEventListener("click", async () => {
    const r = await resend();
    say(`다시 보내기: 성공 ${r.sent}, 남음 ${r.left}`);
  });
  setPending(pending());
  const me = $("display-mode");
  if (me) me.textContent = isStandalone() ? "standalone(홈 화면 앱)" : "browser";
  const ei = $("env-id");
  if (ei) ei.textContent = M.envIdOf(navigator.userAgent, isStandalone(), null) || "판별 못 함(환경 ID를 고르세요)";
  const iso = $("isolation");
  if (iso) iso.textContent = self.crossOriginIsolated ? "예" : "아니오";
}

window.flowBenchMeasure = Object.freeze({
  start,
  state: () => loadState(),
  cancel: async () => {
    clearState();
    await clearStores();
  },
  pending,
  resend,
  endSession,
});

(async () => {
  wire();
  try {
    loadStats0 = await swStats(); // SW가 아직 제어하지 않아도 Cache Storage는 읽을 수 있다
  } catch {
    loadStats0 = { network: {} };
  }
  const st = loadState();
  if (!st || st.phase === "done") {
    const f = $("measure-form");
    await showPreInfo(f ? f.elements.path.value : "nomodel");
    showPhase(st);
    if (st && st.phase === "done") {
      say(`지난 측정 끝(${st.plan.scenario}, ${st.plan.runs}회${st.ended ? `, 회차 종료 ${st.ended}` : ""}). `
        + "새로 시작할 수 있습니다.");
    }
    return;
  }
  try {
    await resume();
  } catch (e) {
    say(`재개 실패: ${e.code || e.message}`);
  }
})();
