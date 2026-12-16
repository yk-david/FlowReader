// T36 벤치 페이지 본체: 자동화 계약 `window.flowBench`(DEC-292)와 손으로 쓰는 화면.
// convert({url,start,end,docId}) 필수, init()/checkFile({url})/stats()/downloadInfo() 선택.
// 결과 JSON = {engine, engineVersion, settings, documentId, startPage, endPage, inputPages, processedPages,
//              noTextPages, blocks: Block[], assets, timings, cacheHit, error?}  (bench/r3/README.md 계약)
// 외부 주소 호출 0, 외부 LLM 0. 입력 PDF는 같은 출처(/samples/, /extra/) 또는 파일 선택만.

import { documentIdOf, mapEngineError, RangeMismatch, toSegment } from "./adapter.js";

export const ENGINE = "docling.rs-wasm";
export const MAX_UPLOAD_BYTES = 30 * 1024 * 1024; // 31,457,280 B: 제품 상한(backend/app/upload_limit.py)과 같은 값
const ENGINE_FILES = ["docling_wasm.js", "docling_wasm_bg.wasm"];
const VENDOR = new URL("./vendor/docling.rs-wasm/", location.href);

const $ = (id) => document.getElementById(id);

// ---------------------------------------------------------------- Worker
let worker = null;
let workerReady = null;
let workerCreatedAt = null;
let seq = 0;
const pending = new Map();

function getWorker() {
  if (!worker) {
    workerCreatedAt = performance.now();
    worker = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
    workerReady = new Promise((resolve, reject) => {
      worker.addEventListener("error", (e) => reject(new Error(`worker_error ${e.message || ""}`)), { once: true });
      worker.addEventListener("message", function onReady(ev) {
        if (ev.data && ev.data.ready) {
          worker.removeEventListener("message", onReady);
          resolve(performance.now() - workerCreatedAt);
        }
      });
    });
    worker.addEventListener("message", (ev) => {
      const { id, ok, value, error } = ev.data || {};
      if (id === undefined || !pending.has(id)) return;
      const p = pending.get(id);
      pending.delete(id);
      if (ok) p.resolve(value);
      else p.reject(new Error(error));
    });
  }
  return workerReady;
}

async function call(op, payload = {}, transfer = []) {
  const workerStartMs = await getWorker();
  const id = ++seq;
  const value = await new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    worker.postMessage({ id, op, ...payload }, transfer);
  });
  return { value, workerStartMs };
}

// ---------------------------------------------------------------- 상태
const counters = { convertCalls: 0, cacheHits: 0, engineInits: 0, precheckRejects: 0 };
const cache = new Map(); // key `${documentId}|${engineVersion}|${start}|${end}` → 결과(읽기 전용 사본 원본)
const knownTotal = new Map(); // documentId → 총 쪽수(엔진이 끝을 잘랐을 때만 알게 된 값)
let engineInfo = null;

function cacheKey(documentId, start, end) {
  return `${documentId}|${engineInfo ? engineInfo.engineVersion : "?"}|${start}|${end}`;
}

function settings() {
  return {
    path: "no-model (PDF text layer only)",
    to: "json",
    pagesOption: "A-B (engine convert_with_options, DEC-286)",
    engineInput: "whole file bytes + pages option",
    worker: "module Web Worker",
    crossOriginIsolated: self.crossOriginIsolated === true,
    sharedMemory: engineInfo ? engineInfo.sharedMemory : null,
    labelMap: "DEC-021 same as server adapter",
  };
}

function baseResult(documentId, start, end) {
  return {
    engine: ENGINE,
    engineVersion: engineInfo ? engineInfo.engineVersion : null,
    settings: settings(),
    documentId,
    startPage: start,
    endPage: end,
    inputPages: 0,
    processedPages: [],
    noTextPages: [],
    blocks: [],
    assets: [],
    timings: {},
    cacheHit: false,
  };
}

function errorResult(documentId, start, end, code, extra = {}, timings = {}) {
  return { ...baseResult(documentId, start, end), timings, error: { code, ...extra } };
}

// ---------------------------------------------------------------- 표시
function setStatus(text) {
  const el = $("status");
  if (el) el.textContent = text;
}

function nextPaint() {
  return new Promise((resolve) => {
    let done = false;
    const finish = () => {
      if (!done) {
        done = true;
        resolve();
      }
    };
    requestAnimationFrame(() => requestAnimationFrame(finish));
    setTimeout(finish, 500); // 숨은 탭에서 rAF가 멈출 때의 상한
  });
}

async function showFirstParagraph(result) {
  const el = $("first-paragraph");
  const first = result.blocks.find((b) => b.kind === "paragraph" && b.text);
  if (el) {
    el.textContent = first ? first.text : "";
    el.dataset.blockId = first ? first.blockId : "";
  }
  await nextPaint();
  return !!first;
}

function showResult(result) {
  const pre = $("result");
  if (!pre) return;
  const summary = {
    documentId: result.documentId,
    range: [result.startPage, result.endPage],
    inputPages: result.inputPages,
    processedPages: result.processedPages,
    noTextPages: result.noTextPages,
    blocks: result.blocks.length,
    kinds: result.blocks.reduce((m, b) => ((m[b.kind] = (m[b.kind] || 0) + 1), m), {}),
    assets: result.assets.length,
    cacheHit: result.cacheHit,
    error: result.error || null,
    timings: result.timings,
  };
  pre.textContent = JSON.stringify(summary, null, 1);
  const a = $("download");
  if (a) {
    if (a.href) URL.revokeObjectURL(a.href);
    a.href = URL.createObjectURL(new Blob([JSON.stringify(result, null, 1)], { type: "application/json" }));
    a.download = `wasm-nomodel__${result.startPage}-${result.endPage}.json`;
    a.hidden = false;
  }
}

// ---------------------------------------------------------------- 입력
async function fetchBytes(url) {
  const resp = await fetch(url, { cache: "no-store" });
  if (!resp.ok) throw Object.assign(new Error(`fetch ${resp.status}`), { code: "input_not_found" });
  return new Uint8Array(await resp.arrayBuffer());
}

/** 제품 열기 순서(DEC-104): 크기(file_too_large) → 시그니처(unsupported_file). 엔진 호출 전 검사. */
export function precheck(bytes) {
  if (bytes.byteLength > MAX_UPLOAD_BYTES) return "file_too_large";
  const head = new TextDecoder("latin1").decode(bytes.subarray(0, 1024));
  if (!bytes.byteLength || !head.includes("%PDF-")) return "unsupported_file";
  return null;
}

// ---------------------------------------------------------------- 계약 함수
async function init() {
  const t0 = performance.now();
  const { value, workerStartMs } = await call("init");
  if (!value.reused) counters.engineInits += 1;
  engineInfo = value;
  return {
    engine: ENGINE,
    engineVersion: value.engineVersion,
    supportedExtensions: value.supportedExtensions,
    sharedMemory: value.sharedMemory,
    crossOriginIsolated: self.crossOriginIsolated === true,
    workerCrossOriginIsolated: value.workerCrossOriginIsolated,
    hardwareConcurrency: value.hardwareConcurrency,
    reused: value.reused,
    timings: { workerStartMs, ...value.timings, initTotalMs: performance.now() - t0 },
  };
}

async function convertBytes(bytes, start, end, timings) {
  const t0 = performance.now();
  start = Number(start);
  end = Number(end);
  const reject = precheck(bytes);
  if (reject) {
    counters.precheckRejects += 1;
    return errorResult(null, start, end, reject, {}, timings);
  }
  const documentId = await documentIdOf(bytes);
  if (!Number.isInteger(start) || !Number.isInteger(end) || start < 1 || end < start) {
    return errorResult(documentId, start, end, "range_invalid", {}, timings);
  }
  const total = knownTotal.get(documentId);
  const effEnd = total ? Math.min(end, total) : end;
  if (engineInfo) {
    const hit = cache.get(cacheKey(documentId, start, effEnd)) || cache.get(cacheKey(documentId, start, end));
    if (hit) {
      counters.cacheHits += 1;
      const r = structuredClone(hit);
      r.cacheHit = true;
      r.timings = { ...timings, cacheMs: performance.now() - t0 };
      setStatus(`캐시 적중 ${r.startPage}–${r.endPage}쪽`);
      await showFirstParagraph(r);
      r.timings.firstParagraphMs = performance.now() - t0;
      showResult(r);
      return r;
    }
  }

  setStatus(`변환 중 ${start}–${end}쪽`);
  counters.convertCalls += 1;
  const copy = bytes.slice().buffer; // 원본은 캐시 판정·재시도용으로 남긴다
  const { value, workerStartMs } = await call("convert", { bytes: copy, start, end }, [copy]);
  if (!value.init.reused) counters.engineInits += 1;
  engineInfo = value.init;
  const tConv = performance.now();
  timings.workerStartMs = workerStartMs;
  if (!value.init.reused) Object.assign(timings, value.init.timings);
  timings.convertMs = value.convertMs;

  if (value.engineError) {
    const code = mapEngineError(value.engineError);
    setStatus(`실패 ${code}`);
    const r = errorResult(documentId, start, end, code, { engineMessage: value.engineError }, timings);
    showResult(r);
    return r;
  }
  let seg;
  try {
    seg = await toSegment(JSON.parse(value.json), { documentId, start, end });
  } catch (e) {
    const code = e instanceof RangeMismatch ? e.code : "adapter_failed";
    const extra = e instanceof RangeMismatch ? { detail: e.detail } : { engineMessage: String(e.message).slice(0, 300) };
    setStatus(`실패 ${code}`);
    const r = errorResult(documentId, start, end, code, extra, timings);
    showResult(r);
    return r;
  }
  timings.adapterMs = performance.now() - tConv;
  const realEnd = seg.processedPages[seg.processedPages.length - 1];
  if (realEnd < end) knownTotal.set(documentId, realEnd);
  const result = {
    ...baseResult(documentId, start, realEnd),
    inputPages: seg.inputPages,
    processedPages: seg.processedPages,
    noTextPages: seg.noTextPages,
    provPages: seg.provPages,
    skippedItems: seg.skippedItems,
    blocks: seg.blocks,
    assets: seg.assets,
    timings,
  };
  if (seg.noTextPages.length === seg.processedPages.length) {
    // 서버와 같은 판정: 구간 전 쪽에 텍스트층이 없으면 no_text_layer(엔진이 결과를 냈어도 블록 없음)
    result.error = { code: "no_text_layer" };
  }
  const t1 = performance.now();
  await showFirstParagraph(result);
  timings.firstParagraphMs = performance.now() - t1;
  if (!result.error) {
    cache.set(cacheKey(documentId, start, realEnd), structuredClone({ ...result, timings: {} }));
    if (realEnd !== end) cache.set(cacheKey(documentId, start, end), structuredClone({ ...result, timings: {} }));
  }
  setStatus(result.error ? `실패 ${result.error.code}` : `완료 ${start}–${realEnd}쪽, 블록 ${seg.blocks.length}개`);
  showResult(result);
  return result;
}

async function convert({ url, start, end, docId } = {}) {
  const t0 = performance.now();
  const timings = {};
  let bytes;
  try {
    bytes = await fetchBytes(url);
  } catch (e) {
    return errorResult(null, Number(start), Number(end), e.code || "input_fetch_failed", { input: docId || url });
  }
  timings.fetchPdfMs = performance.now() - t0;
  const r = await convertBytes(bytes, start, end, timings);
  r.timings.totalMs = performance.now() - t0;
  return r;
}

async function checkFile({ url } = {}) {
  const bytes = await fetchBytes(url);
  const code = precheck(bytes);
  return code ? { accepted: false, code, bytes: bytes.byteLength } : { accepted: true, bytes: bytes.byteLength };
}

function stats() {
  return { ...counters, cacheEntries: cache.size };
}

/** 내려받기 전 크기·연결 필요 여부(C5). HEAD로 압축 전송 크기를 묻는다(본문 받지 않음). */
async function downloadInfo() {
  const files = [];
  let manifest = null;
  try {
    const r = await fetch(new URL("vendor.json", VENDOR).href, { cache: "no-store" });
    if (r.ok) manifest = await r.json();
  } catch {
    manifest = null;
  }
  for (const name of ENGINE_FILES) {
    const r = await fetch(new URL(name, VENDOR).href, { method: "HEAD", cache: "no-store" });
    const enc = r.headers.get("content-encoding");
    const len = Number(r.headers.get("content-length") || 0);
    const meta = manifest && manifest.files ? manifest.files.find((f) => f.name === name) : null;
    files.push({ name, status: r.status, transferBytes: len, encoding: enc, rawBytes: meta ? meta.bytes : null,
      sha256: meta ? meta.sha256 : null });
  }
  const loaded = !!engineInfo;
  return {
    engine: ENGINE,
    engineVersion: manifest ? manifest.version : null,
    integrity: manifest ? manifest.integrity : null,
    bytes: files.reduce((s, f) => s + f.transferBytes, 0),
    rawBytes: files.reduce((s, f) => s + (f.rawBytes || 0), 0),
    needsNetwork: !loaded,
    models: 0,
    files,
    note: "bytes = HEAD content-length (gzip if served compressed); page files and vendor.json not included",
  };
}

window.flowBench = Object.freeze({ convert, init, checkFile, stats, downloadInfo });

// ---------------------------------------------------------------- 손으로 쓰는 화면
async function showDownloadInfo() {
  const el = $("download-info");
  if (!el) return;
  try {
    const d = await downloadInfo();
    const missing = d.files.some((f) => f.status !== 200);
    el.textContent = missing
      ? "엔진 파일 없음: npm --prefix bench/r3 run vendor 를 먼저 실행"
      : `엔진 ${d.engineVersion}: 내려받기 ${d.bytes.toLocaleString()} B(전송), 원본 ${d.rawBytes.toLocaleString()} B, ` +
        `모델 0개, 연결 필요: ${d.needsNetwork ? "예(첫 실행)" : "아니오(이미 받음)"}`;
  } catch (e) {
    el.textContent = `크기 확인 실패: ${e.message}`;
  }
}

function wireForm() {
  const form = $("form");
  if (!form) return;
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const file = $("file").files[0];
    if (!file) return setStatus("PDF를 고르세요");
    const t0 = performance.now();
    const bytes = new Uint8Array(await file.arrayBuffer());
    const r = await convertBytes(bytes, $("start").value, $("end").value, { fetchPdfMs: performance.now() - t0 });
    r.timings.totalMs = performance.now() - t0;
    showResult(r);
    showDownloadInfo();
  });
}

$("isolation") && ($("isolation").textContent = self.crossOriginIsolated ? "예" : "아니오");
wireForm();
showDownloadInfo();
