// T36 벤치 페이지 본체: 자동화 계약 `window.flowBench`(DEC-292)와 손으로 쓰는 화면.
// convert({url,start,end,docId}) 필수(T52: 선택 includeRaw → 결과에 엔진 원본 JSON 문자열 rawDocument),
// init()/checkFile({url})/stats()/downloadInfo() 선택.
// 결과 JSON = {engine, engineVersion, settings, documentId, startPage, endPage, inputPages, processedPages,
//              noTextPages, blocks: Block[], assets, timings, cacheHit, error?}  (bench/r3/README.md 계약)
// 외부 주소 호출 0, 외부 LLM 0. 입력 PDF는 같은 출처(/samples/, /extra/) 또는 파일 선택만.

import { documentIdOf, mapEngineError, RangeMismatch, toSegment } from "./adapter.js";
import { adapterRecord, gpuRunFlags, mapModelEngineError, MODEL_SNAPSHOT, ORT_FILES, ORT_VERSION, ortThreads, parsePath,
  pathFields, PATHS, PDFJS_FILES, RASTER_SCALE, renumberPages, stage } from "./paths.js";
import { openPdf, RASTER_OPTIONS, renderPage } from "./raster.js";

export const ENGINE = "docling.rs-wasm";
export const MAX_UPLOAD_BYTES = 30 * 1024 * 1024; // 31,457,280 B: 제품 상한(backend/app/upload_limit.py)과 같은 값
const ENGINE_FILES = ["docling_wasm.js", "docling_wasm_bg.wasm"];
const VENDOR = new URL("./vendor/docling.rs-wasm/", location.href);
const VENDOR_ROOT = new URL("./vendor/", location.href);
const MODELS = new URL("/models/", location.href); // 같은 출처(run_quality.py가 bench/r3/models/를 붙임, DEC-306)

const $ = (id) => document.getElementById(id);

// ---------------------------------------------------------------- Worker
function makeClient(url) {
  const c = { worker: null, ready: null, createdAt: null, seq: 0, pending: new Map() };
  c.start = () => {
    if (!c.worker) {
      c.createdAt = performance.now();
      c.worker = new Worker(url, { type: "module" });
      c.ready = new Promise((resolve, reject) => {
        c.worker.addEventListener("error", (e) => reject(new Error(`worker_error ${e.message || ""}`)), { once: true });
        c.worker.addEventListener("message", function onReady(ev) {
          if (ev.data && ev.data.ready) {
            c.worker.removeEventListener("message", onReady);
            resolve(performance.now() - c.createdAt);
          }
        });
      });
      c.worker.addEventListener("message", (ev) => {
        const { id, ok, value, error } = ev.data || {};
        if (id === undefined || !c.pending.has(id)) return;
        const p = c.pending.get(id);
        c.pending.delete(id);
        if (ok) p.resolve(value);
        else p.reject(new Error(error));
      });
    }
    return c.ready;
  };
  c.call = async (op, payload = {}, transfer = []) => {
    const workerStartMs = await c.start();
    const id = ++c.seq;
    const value = await new Promise((resolve, reject) => {
      c.pending.set(id, { resolve, reject });
      c.worker.postMessage({ id, op, ...payload }, transfer);
    });
    return { value, workerStartMs };
  };
  c.stop = () => {
    if (c.worker) c.worker.terminate();
    for (const p of c.pending.values()) p.reject(new Error("worker_terminated"));
    c.pending.clear();
    c.worker = null;
    c.ready = null;
  };
  return c;
}

const nomodelWorker = makeClient(new URL("./worker.js", import.meta.url));
const call = nomodelWorker.call;
let modelWorker = null; // 모델 경로를 고르고 "모델 내려받기"를 눌렀을 때만 만든다

// ---------------------------------------------------------------- 상태
const counters = { convertCalls: 0, cacheHits: 0, engineInits: 0, precheckRejects: 0, modelDownloads: 0,
  modelLoads: 0 };
// key `${documentId}|${engineVersion}|${path}|${modelSha256}|${start}|${end}` → 결과(읽기 전용 사본 원본)
const cache = new Map();
const knownTotal = new Map(); // documentId → 총 쪽수(엔진이 끝을 잘랐을 때만 알게 된 값)
let engineInfo = null;
const requestedPath = parsePath(location.search); // 모르는 값이면 null(selectPath가 거절)
let currentPath = requestedPath || "nomodel";
let model = null; // {path, ok, model, modelSha256, bytes, backend, session, ...} 내려받고 세션을 만든 뒤에만

function cacheKey(documentId, start, end) {
  const sha = currentPath === "nomodel" ? "-" : model ? model.modelSha256 : "?";
  return `${documentId}|${engineInfo ? engineInfo.engineVersion : "?"}|${currentPath}|${sha}|${start}|${end}`;
}

function modelSettings() {
  const s = model && model.session ? model.session : {};
  return {
    path: currentPath,
    pipeline: "DigitalConverter + Heron layout session only (no OCR/TableFormer/detector, DEC-302)",
    to: "json",
    engineInput: "whole file bytes (text layer) + add_page(requested pages only) rasters",
    raster: { library: "pdfjs-dist", version: rasterVersion, scale: RASTER_SCALE, thread: "main (canvas)",
      ...RASTER_OPTIONS },
    ort: { version: ORT_VERSION, build: PATHS[currentPath].ortBuild, executionProviders: s.executionProviders || null,
      numThreads: s.numThreads ?? null, simd: s.simd || null, proxy: s.proxy ?? null,
      graphOptimizationLevel: "all", webgpuSessionError: s.webgpuSessionError || null,
      adapter: s.adapter || null, sessionLog: s.sessionLog || [] },
    modelSnapshot: MODEL_SNAPSHOT,
    pageNumbering: "engine numbers add_page order 1..n; remapped to requested pages (DEC draft)",
    worker: "module Web Worker (engine + ORT), raster on main thread",
    crossOriginIsolated: self.crossOriginIsolated === true,
    labelMap: "DEC-021 same as server adapter",
    ...pathFields(currentPath, { backend: model ? model.backend : undefined }),
  };
}
let rasterVersion = null;

function settings() {
  if (currentPath !== "nomodel") return modelSettings();
  return {
    ...pathFields("nomodel"),
    mode: "no-model (PDF text layer only)",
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
    ...pathFields(currentPath, { backend: model ? model.backend : undefined }),
    ...gpuRunFlags(currentPath, model ? model.backend : PATHS[currentPath].backend,
      model ? model.isFallbackAdapter : null),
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
    stages: [],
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
    a.download = `${currentPath}__${result.startPage}-${result.endPage}.json`;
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

/**
 * `rawSink`(선택, T52 C2): 엔진이 실제로 돌았을 때 엔진 원본 DoclingDocument JSON 문자열(어댑터·쪽 번호 환산 전,
 * JSON.parse에 넘긴 그대로)을 `rawSink.json`에 담는다. 결과 객체·캐시에는 넣지 않는다.
 */
async function convertBytes(bytes, start, end, timings, rawSink = null, opts = {}) {
  const noCache = opts.noCache === true; // T38 측정 모드: 구간 결과 캐시를 보지도 채우지도 않는다(기본 끔은 measure-page.js)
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
  if (engineInfo && !noCache) {
    const hit = cache.get(cacheKey(documentId, start, effEnd)) || cache.get(cacheKey(documentId, start, end));
    if (hit) {
      counters.cacheHits += 1;
      const r = structuredClone(hit);
      r.cacheHit = true;
      r.stagesFrom = "cache (stages of the original conversion)";
      r.timings = { ...timings, cacheMs: performance.now() - t0 };
      setStatus(`캐시 적중 ${r.startPage}–${r.endPage}쪽`);
      await showFirstParagraph(r);
      r.timings.firstParagraphMs = performance.now() - t0;
      showResult(r);
      return r;
    }
  }

  if (currentPath !== "nomodel") return convertModel(bytes, documentId, start, end, timings, rawSink, noCache);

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
    r.stages = [stage("engineConvert", "rule", value.convertMs)];
    showResult(r);
    return r;
  }
  if (rawSink) rawSink.json = value.json;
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
    skippedPictureChildren: seg.skippedPictureChildren,
    blocks: seg.blocks,
    assets: seg.assets,
    timings,
    // C8(DEC-305): 모델 없는 경로는 규칙 단계만(엔진 텍스트층 변환 + 형식 어댑터)
    stages: [stage("engineConvert", "rule", value.convertMs), stage("adapter", "rule", timings.adapterMs)],
  };
  if (seg.noTextPages.length === seg.processedPages.length) {
    // 서버와 같은 판정: 구간 전 쪽에 텍스트층이 없으면 no_text_layer(엔진이 결과를 냈어도 블록 없음)
    result.error = { code: "no_text_layer" };
  }
  const t1 = performance.now();
  await showFirstParagraph(result);
  timings.firstParagraphMs = performance.now() - t1;
  if (!result.error && !noCache) {
    cache.set(cacheKey(documentId, start, realEnd), structuredClone({ ...result, timings: {} }));
    if (realEnd !== end) cache.set(cacheKey(documentId, start, end), structuredClone({ ...result, timings: {} }));
  }
  setStatus(result.error ? `실패 ${result.error.code}` : `완료 ${start}–${realEnd}쪽, 블록 ${seg.blocks.length}개`);
  showResult(result);
  return result;
}

/** 모델 경로 실패 결과(단계 기록 포함). */
function modelFail(documentId, start, end, code, extra, timings, stages) {
  setStatus(`실패 ${code}`);
  const r = errorResult(documentId, start, end, code, extra, timings);
  r.stages = stages;
  showResult(r);
  return r;
}

/**
 * 모델 경로 변환(DEC-302): 엔진 생성자가 텍스트층을 읽고(규칙), 요청 구간 쪽만 pdf.js로 그려(규칙)
 * add_page에 넣으면 엔진이 레이아웃 세션을 부르고(모델) 쪽을 조립한다(규칙). 출력 쪽 번호는 원본 쪽으로 바꾼다.
 */
async function convertModel(bytes, documentId, start, end, timings, rawSink = null, noCache = false) {
  const stages = [];
  if (!model || !model.ok || model.path !== currentPath || !modelWorker) {
    return errorResult(documentId, start, end, "model_not_loaded", { path: currentPath }, timings);
  }
  setStatus(`변환 중 ${start}–${end}쪽 (${PATHS[currentPath].label})`);
  counters.convertCalls += 1;
  const copy = bytes.slice().buffer;
  const b = await modelWorker.call("begin", { bytes: copy }, [copy]);
  timings.workerStartMs = b.workerStartMs;
  timings.textLayerMs = b.value.textLayerMs;
  stages.push(stage("textLayerParse", "rule", b.value.textLayerMs));
  if (b.value.engineError) {
    const code = mapModelEngineError(b.value.engineError);
    return modelFail(documentId, start, end, code, { engineMessage: b.value.engineError }, timings, stages);
  }
  const pageCount = b.value.pageCount;
  if (start > pageCount) {
    await modelWorker.call("abort");
    return modelFail(documentId, start, end, "range_invalid", { pageCount }, timings, stages);
  }
  const realEnd = Math.min(end, pageCount);
  const sizes = {};
  let pdf = null;
  let rasterMs = 0;
  try {
    const r0 = performance.now();
    pdf = await openPdf(bytes);
    rasterVersion = pdf.version;
    rasterMs += performance.now() - r0;
    if (pdf.numPages !== pageCount) {
      sizes.numPagesMismatch = { pdfjs: pdf.numPages, engine: pageCount };
    }
    for (let p = start; p <= realEnd; p++) {
      const r1 = performance.now();
      const img = await renderPage(pdf, p, RASTER_SCALE);
      rasterMs += performance.now() - r1;
      sizes[p] = img.sizePt;
      setStatus(`변환 중 ${p}쪽 (${start}–${realEnd})`);
      const a = await modelWorker.call("addPage", { page: p, rgba: img.rgba, width: img.width, height: img.height,
        scale: RASTER_SCALE }, [img.rgba]).catch((e) => {
        throw Object.assign(e, { code: "model_page_failed", page: p });
      });
      if (a.value.engineError) {
        await modelWorker.call("abort");
        stages.push(stage("rasterize", "rule", rasterMs));
        const code = mapModelEngineError(a.value.engineError);
        return modelFail(documentId, start, end, code === "parse_failed" ? "model_page_failed" : code,
          { engineMessage: a.value.engineError, page: p }, timings, stages);
      }
    }
  } catch (e) {
    await modelWorker.call("abort").catch(() => {});
    stages.push(stage("rasterize", "rule", rasterMs));
    return modelFail(documentId, start, end, e.code || "raster_failed",
      { engineMessage: String(e.message || e).slice(0, 300), ...(e.page ? { page: e.page } : {}) }, timings, stages);
  } finally {
    if (pdf) pdf.destroy();
  }
  timings.rasterMs = rasterMs;
  stages.push(stage("rasterize", "rule", rasterMs));
  const f = (await modelWorker.call("finish")).value;
  const inf = f.inference;
  timings.inferMs = inf.inferMs;
  timings.pageAssemblyMs = inf.pageAssemblyMs;
  timings.finishMs = f.finishMs;
  stages.push(stage("layoutInference", "model", inf.inferMs, inf.outputSha256),
    stage("pageAssembly", "rule", inf.pageAssemblyMs),
    stage("documentAssembly", "rule", f.finishMs));
  const inference = { runs: inf.runs, outputSha256: inf.outputSha256, perRunSha256: inf.perRunSha256,
    outputDims: inf.outputDims, requestedPages: f.requested };
  if (f.engineError) {
    const code = mapModelEngineError(f.engineError);
    return modelFail(documentId, start, end, code, { engineMessage: f.engineError, inference }, timings, stages);
  }
  if (rawSink) rawSink.json = f.json;
  const tAd = performance.now();
  let seg;
  let sizeMismatches = [];
  try {
    const renum = renumberPages(JSON.parse(f.json), f.requested, sizes);
    sizeMismatches = renum.sizeMismatches;
    seg = await toSegment(renum.doc, { documentId, start, end });
  } catch (e) {
    const code = e instanceof RangeMismatch ? e.code : "adapter_failed";
    const extra = e instanceof RangeMismatch ? { detail: e.detail } : { engineMessage: String(e.message).slice(0, 300) };
    return modelFail(documentId, start, end, code, { ...extra, inference }, timings, stages);
  }
  timings.adapterMs = performance.now() - tAd;
  stages.push(stage("adapter", "rule", timings.adapterMs));
  if (realEnd < end) knownTotal.set(documentId, realEnd);
  const result = {
    ...baseResult(documentId, start, realEnd),
    inputPages: seg.inputPages,
    processedPages: seg.processedPages,
    noTextPages: seg.noTextPages,
    provPages: seg.provPages,
    skippedItems: seg.skippedItems,
    skippedPictureChildren: seg.skippedPictureChildren,
    blocks: seg.blocks,
    assets: seg.assets,
    timings,
    stages,
    inference,
    rasterPages: f.requested,
    sizeMismatches,
    pdfjsNumPagesMismatch: sizes.numPagesMismatch || null,
  };
  if (seg.noTextPages.length === seg.processedPages.length) result.error = { code: "no_text_layer" };
  const t1 = performance.now();
  await showFirstParagraph(result);
  timings.firstParagraphMs = performance.now() - t1;
  if (!result.error && !noCache) {
    cache.set(cacheKey(documentId, start, realEnd), structuredClone({ ...result, timings: {} }));
    if (realEnd !== end) cache.set(cacheKey(documentId, start, end), structuredClone({ ...result, timings: {} }));
  }
  setStatus(result.error ? `실패 ${result.error.code}` : `완료 ${start}–${realEnd}쪽, 블록 ${seg.blocks.length}개`);
  showResult(result);
  return result;
}

/**
 * `includeRaw`(선택, 기본 끔, T52): 참이면 결과에 `rawDocument`(엔진 원본 DoclingDocument JSON 문자열, 이 호출에서
 * 엔진이 돌지 않았으면(캐시 적중·사전 검사 거절·엔진 오류) null)를 붙인다. 끄면 결과 모양은 T37과 같다.
 */
async function convert({ url, start, end, docId, includeRaw = false } = {}) {
  const t0 = performance.now();
  const timings = {};
  const rawSink = includeRaw === true ? { json: null } : null;
  let bytes;
  try {
    bytes = await fetchBytes(url);
  } catch (e) {
    const r = errorResult(null, Number(start), Number(end), e.code || "input_fetch_failed", { input: docId || url });
    if (rawSink) r.rawDocument = null;
    return r;
  }
  timings.fetchPdfMs = performance.now() - t0;
  const r = await convertBytes(bytes, start, end, timings, rawSink);
  r.timings.totalMs = performance.now() - t0;
  if (rawSink) r.rawDocument = typeof rawSink.json === "string" ? rawSink.json : null;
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
  const out = {
    engine: ENGINE,
    engineVersion: manifest ? manifest.version : null,
    integrity: manifest ? manifest.integrity : null,
    bytes: files.reduce((s, f) => s + f.transferBytes, 0),
    rawBytes: files.reduce((s, f) => s + (f.rawBytes || 0), 0),
    needsNetwork: !loaded,
    models: 0,
    files,
    note: "bytes = HEAD content-length (gzip if served compressed); page files and vendor.json not included",
    path: currentPath,
  };
  const P = PATHS[currentPath];
  if (P && P.model) {
    // 모델 경로: ORT·pdf.js 파일은 HEAD로 전송 크기를 묻고, 모델 파일은 요청하지 않는다(버튼 전 모델 요청 0, DEC-304).
    const pathFiles = [];
    const heads = [...ORT_FILES[P.ortBuild].map((n) => `onnxruntime-web/${n}`), ...PDFJS_FILES.map((n) => `pdfjs-dist/${n}`)];
    for (const rel of heads) {
      const r = await fetch(new URL(rel, VENDOR_ROOT).href, { method: "HEAD", cache: "no-store" });
      pathFiles.push({ name: rel, status: r.status, transferBytes: Number(r.headers.get("content-length") || 0),
        encoding: r.headers.get("content-encoding") });
    }
    const modelLoaded = !!(model && model.ok && model.path === currentPath);
    Object.assign(out, {
      models: 1,
      model: { name: P.model, rawBytes: P.modelBytes, sha256: P.modelSha256, snapshot: MODEL_SNAPSHOT,
        url: new URL(P.model, MODELS).pathname, downloaded: modelLoaded, autoDownload: false },
      pathFiles,
      pathFilesBytes: pathFiles.reduce((s, f) => s + f.transferBytes, 0),
      // 모델 크기는 압축 전 원본 바이트(서버가 gzip으로 보내면 실제 전송은 더 작을 수 있다, 실측은 run_quality)
      totalBytesEstimate: out.bytes + pathFiles.reduce((s, f) => s + f.transferBytes, 0) + P.modelBytes,
      needsNetwork: !loaded || !modelLoaded,
    });
  }
  return out;
}

/** 실행 환경(C5 증거): WebGPU API·어댑터 정보. 모델 요청 0. */
async function envInfo() {
  const info = { userAgent: navigator.userAgent, crossOriginIsolated: self.crossOriginIsolated === true,
    hardwareConcurrency: navigator.hardwareConcurrency, deviceMemory: navigator.deviceMemory ?? null,
    ortThreads: ortThreads(self.crossOriginIsolated === true, navigator.hardwareConcurrency),
    requestedPath: requestedPath, webgpu: { api: !!navigator.gpu, adapter: null, error: null } };
  if (navigator.gpu) {
    try {
      const a = await navigator.gpu.requestAdapter();
      // DEC-315 계약: {isFallbackAdapter, info:{vendor, architecture, device, description}}
      if (a) info.webgpu.adapter = adapterRecord(a);
    } catch (e) {
      info.webgpu.error = String(e.message || e).slice(0, 300);
    }
  }
  return info;
}

/** WebGPU 경로를 쓸 수 있는지(어댑터까지). 안 되면 미지원 코드(DEC-300·303). */
async function webgpuCheck() {
  if (!navigator.gpu) return { available: false, reason: "webgpu_unavailable" };
  let a = null;
  try {
    a = await navigator.gpu.requestAdapter();
  } catch (e) {
    return { available: false, reason: "no_adapter", detail: String(e.message || e).slice(0, 300) };
  }
  if (!a) return { available: false, reason: "no_adapter" };
  const i = a.info || {};
  const fb = typeof i.isFallbackAdapter === "boolean" ? i.isFallbackAdapter
    : typeof a.isFallbackAdapter === "boolean" ? a.isFallbackAdapter : null;
  return { available: true, isFallbackAdapter: fb };
}

/** 경로 고르기(모델 받기 전). 모델 요청 0. 다른 경로로 바꾸면 받은 모델과 캐시 구분은 경로·모델 해시로 한다. */
async function selectPath({ path } = {}) {
  const want = path === undefined ? currentPath : path;
  if (!Object.hasOwn(PATHS, String(want))) return { path: want, available: false, reason: "unknown_path" };
  if (want !== currentPath) {
    currentPath = want;
    if (model && model.path !== want) {
      model = null;
      if (modelWorker) modelWorker.stop();
      modelWorker = null;
    }
  }
  const sel = $("path");
  if (sel) sel.value = currentPath;
  const out = { path: currentPath, ...pathFields(currentPath), modelLoaded: !!(model && model.ok) };
  if (currentPath === "fp32-webgpu") Object.assign(out, await webgpuCheck());
  else out.available = true;
  showPathInfo();
  return out;
}

async function sha256Buffer(buf) {
  const h = new Uint8Array(await crypto.subtle.digest("SHA-256", buf));
  return [...h].map((x) => x.toString(16).padStart(2, "0")).join("");
}

/**
 * "모델 내려받기" 버튼과 같은 동작: 같은 출처 `/models/`에서 받아 SHA-256을 대조하고 레이아웃 세션을 만든다.
 * 성공 {ok:true, model, modelSha256, bytes, backend, ...}, 실패 {ok:false, code}. 자동 호출 0(버튼·자동화만).
 */
async function downloadModel({ path } = {}) {
  if (path !== undefined && path !== currentPath) {
    const sel = await selectPath({ path });
    if (sel.reason === "unknown_path") return { ok: false, code: "unknown_path", path };
  }
  const P = PATHS[currentPath];
  if (!P.model) return { ok: true, path: currentPath, model: null, modelSha256: null, bytes: 0, backend: "wasm" };
  if (model && model.ok && model.path === currentPath) return { ...model, reused: true };
  const t0 = performance.now();
  if (P.backend === "webgpu") {
    const g = await webgpuCheck();
    if (!g.available) {
      setModelStatus(`미지원: ${g.reason}`);
      return { ok: false, code: g.reason, path: currentPath, model: P.model, downloaded: false };
    }
  }
  setModelStatus(`내려받는 중: ${P.model} (${P.modelBytes.toLocaleString()} B)`);
  let buf;
  try {
    const resp = await fetch(new URL(P.model, MODELS).href, { cache: "no-store" });
    if (!resp.ok) {
      setModelStatus(`실패: model_not_found ${resp.status}`);
      return { ok: false, code: "model_not_found", status: resp.status, path: currentPath, model: P.model };
    }
    buf = await resp.arrayBuffer();
  } catch (e) {
    setModelStatus("실패: model_fetch_failed");
    return { ok: false, code: "model_fetch_failed", message: String(e.message || e).slice(0, 300), path: currentPath };
  }
  counters.modelDownloads += 1;
  const downloadMs = performance.now() - t0;
  const t1 = performance.now();
  const sha = await sha256Buffer(buf);
  const hashMs = performance.now() - t1;
  if (sha !== P.modelSha256 || buf.byteLength !== P.modelBytes) {
    setModelStatus("실패: model_hash_mismatch");
    return { ok: false, code: "model_hash_mismatch", path: currentPath, model: P.model, modelSha256: sha,
      bytes: buf.byteLength };
  }
  setModelStatus("세션 만드는 중");
  if (modelWorker) modelWorker.stop();
  modelWorker = makeClient(new URL("./model-worker.js", import.meta.url));
  const threads = ortThreads(self.crossOriginIsolated === true, navigator.hardwareConcurrency);
  const bytes = buf.byteLength;
  let lm;
  try {
    lm = (await modelWorker.call("loadModel", { path: currentPath, build: P.ortBuild, backend: P.backend, threads,
      modelBuffer: buf }, [buf])).value;
  } catch (e) {
    setModelStatus("실패: session_failed");
    return { ok: false, code: "session_failed", message: String(e.message || e).slice(0, 300), path: currentPath };
  }
  if (lm.init && !lm.init.reused) counters.engineInits += 1;
  if (lm.init) engineInfo = { ...(engineInfo || {}), engineVersion: lm.init.engineVersion };
  if (!lm.ok) {
    modelWorker.stop();
    modelWorker = null;
    setModelStatus(`실패: ${lm.code}`);
    return { ok: false, code: lm.code, message: lm.message || null, path: currentPath, model: P.model,
      modelSha256: sha, bytes, session: lm.info };
  }
  counters.modelLoads += 1;
  model = { ok: true, path: currentPath, model: P.model, modelSha256: sha, modelSnapshot: MODEL_SNAPSHOT, bytes,
    backend: lm.info.backend, requestedBackend: P.backend,
    webgpuFallbackToWasm: P.backend === "webgpu" && lm.info.backend !== "webgpu",
    isFallbackAdapter: lm.info.adapter ? lm.info.adapter.isFallbackAdapter : null,
    adapter: lm.info.adapter, session: lm.info,
    timings: { downloadMs, hashMs, sessionCreateMs: lm.info.sessionCreateMs, totalMs: performance.now() - t0 } };
  setModelStatus(`준비됨: ${P.model} · ${model.backend}` + (model.webgpuFallbackToWasm ? " (WebGPU 실패 → wasm)" : "")
    + (model.isFallbackAdapter ? " · 대체(소프트웨어) 어댑터, 성능 무의미(DEC-316)" : ""));
  showPathInfo();
  return { ...model };
}

window.flowBench = Object.freeze({ convert, init, checkFile, stats, downloadInfo, envInfo, selectPath, downloadModel });

/**
 * T38 과부하 복구: 진행 중인 워커를 끊는다(대기 중 호출은 worker_terminated로 끝남). 모델 경로는 받은 모델·세션도
 * 버리므로 다음 변환 전에 downloadModel()(벤치 저장소에서 다시 읽음)을 불러야 한다. 엔진 초기화 횟수는 다음 호출에서 센다.
 */
function resetEngine() {
  nomodelWorker.stop();
  if (modelWorker) modelWorker.stop();
  modelWorker = null;
  model = null;
  showPathInfo();
}

function currentModel() {
  return model ? { ...model } : null;
}

// T38 측정 모드(measure-page.js)용. window.flowBench 계약(DEC-292·303)은 그대로 둔다.
export const measureHooks = Object.freeze({ convertBytes, init, downloadModel, selectPath, envInfo, downloadInfo,
  stats, showFirstParagraph, resetEngine, currentModel, setStatus });

// ---------------------------------------------------------------- 손으로 쓰는 화면
function setModelStatus(text) {
  const el = $("model-status");
  if (el) el.textContent = text;
}

function showPathInfo() {
  const el = $("path-info");
  const btn = $("download-model");
  const P = PATHS[currentPath];
  if (el) {
    el.textContent = P.model
      ? `${P.label}: 모델 ${P.model} ${P.modelBytes.toLocaleString()} B(원본), 스냅샷 ${MODEL_SNAPSHOT}, ` +
        `연결 필요: ${model && model.ok && model.path === currentPath ? "아니오(이미 받음)" : "예(버튼을 눌러야 받음)"}`
      : `${P.label}: 모델 없음`;
  }
  if (btn) btn.disabled = !P.model || !!(model && model.ok && model.path === currentPath);
}

function wirePath() {
  const sel = $("path");
  if (sel) {
    sel.value = currentPath;
    sel.addEventListener("change", async () => {
      await selectPath({ path: sel.value });
      setModelStatus(PATHS[currentPath].model ? "모델 받지 않음" : "");
      showDownloadInfo();
    });
  }
  const btn = $("download-model");
  if (btn) btn.addEventListener("click", () => downloadModel({ path: currentPath }));
  if (requestedPath === null) setModelStatus(`알 수 없는 path 값: ${new URLSearchParams(location.search).get("path")}`);
  showPathInfo();
}

async function showDownloadInfo() {
  const el = $("download-info");
  if (!el) return;
  try {
    const d = await downloadInfo();
    const missing = d.files.some((f) => f.status !== 200);
    el.textContent = missing
      ? "엔진 파일 없음: npm --prefix bench/r3 run vendor 를 먼저 실행"
      : `엔진 ${d.engineVersion}: 내려받기 ${d.bytes.toLocaleString()} B(전송), 원본 ${d.rawBytes.toLocaleString()} B, ` +
        `모델 ${d.models}개, 연결 필요: ${d.needsNetwork ? "예(첫 실행)" : "아니오(이미 받음)"}` +
        (d.model ? `, 예상 합계 ${d.totalBytesEstimate.toLocaleString()} B(모델은 원본 크기)` : "");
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
wirePath();
showDownloadInfo();
