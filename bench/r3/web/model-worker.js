// T37 모델 경로 Web Worker: docling.rs-wasm DigitalConverter + Heron 레이아웃 세션(ONNX Runtime Web)만 쓴다(DEC-302).
// 인식(OCR)·텍스트 검출·TableFormer·그림 분류는 쓰지 않는다. 쪽 그림은 메인 스레드 pdf.js가 그려 보낸다(DEC-299).
// int8-cpu → ort.wasm.min.mjs(wasm EP), fp32-webgpu → ort.webgpu.min.mjs(native WebGPU EP, JSEP 아님, DEC-297).
// 외부 주소 호출 0: vendor 파일과 메인 스레드가 넘긴 모델 바이트만 쓴다.

const VENDOR = new URL("./vendor/", self.location.href);
const ENGINE_DIR = new URL("docling.rs-wasm/", VENDOR);
const ORT_DIR = new URL("onnxruntime-web/", VENDOR);
const INPUT = { name: "pixel_values", dims: [1, 3, 640, 640] };
const OUTPUTS = { logits: "logits", boxes: "pred_boxes" };
const LOG_CAP = 60;

let engine = null; // {mod, info}
let ort = null;
let ortBuild = null;
let session = null;
let sessionInfo = null;
let job = null; // 진행 중 구간 {conv, requested, runs, inferMs, digests, addPageMs, ...}

async function ensureEngine() {
  if (engine) return { reused: true, ...engine.info };
  const t0 = performance.now();
  const mod = await import(new URL("docling_wasm.js", ENGINE_DIR).href);
  const resp = await fetch(new URL("docling_wasm_bg.wasm", ENGINE_DIR).href, { cache: "no-store" });
  if (!resp.ok) throw new Error(`engine_fetch_failed ${resp.status}`);
  const buf = await resp.arrayBuffer();
  await mod.default({ module_or_path: buf });
  const info = { engineVersion: mod.version(), wasmBytes: buf.byteLength, initMs: performance.now() - t0,
    workerCrossOriginIsolated: self.crossOriginIsolated === true };
  engine = { mod, info };
  return { reused: false, ...info };
}

async function ensureOrt(build) {
  if (ort) {
    if (build !== ortBuild) throw new Error(`ort_build_mismatch ${ortBuild} != ${build}`);
    return ort;
  }
  ort = await import(new URL(build, ORT_DIR).href);
  ortBuild = build;
  ort.env.wasm.wasmPaths = ORT_DIR.href; // 같은 출처 vendor에서만 읽는다
  ort.env.wasm.proxy = false;
  return ort;
}

/** ORT가 세션을 만드는 동안 남기는 경고(노드 배치·폴백 문구 등)를 잡아 둔다(C7 "지원 연산·폴백 여부"). */
async function captureConsole(fn) {
  const lines = [];
  const orig = {};
  for (const k of ["log", "info", "warn", "error", "debug"]) {
    orig[k] = console[k];
    console[k] = (...a) => {
      if (lines.length < LOG_CAP) lines.push(`${k}: ${a.map((x) => String(x)).join(" ").slice(0, 300)}`);
      orig[k].apply(console, a);
    };
  }
  try {
    return { value: await fn(), lines };
  } catch (e) {
    e.logLines = lines;
    throw e;
  } finally {
    Object.assign(console, orig);
  }
}

function adapterInfoOf(adapter) {
  if (!adapter) return null;
  const i = adapter.info || {};
  const fb = typeof i.isFallbackAdapter === "boolean" ? i.isFallbackAdapter
    : typeof adapter.isFallbackAdapter === "boolean" ? adapter.isFallbackAdapter : null;
  return { vendor: i.vendor || "", architecture: i.architecture || "", device: i.device || "",
    description: i.description || "", isFallbackAdapter: fb,
    features: [...(adapter.features || [])].sort(),
    limits: adapter.limits ? { maxBufferSize: adapter.limits.maxBufferSize,
      maxStorageBufferBindingSize: adapter.limits.maxStorageBufferBindingSize,
      maxComputeWorkgroupStorageSize: adapter.limits.maxComputeWorkgroupStorageSize } : null };
}

async function loadModel({ path, build, backend, threads, modelBuffer }) {
  const init = await ensureEngine();
  await ensureOrt(build);
  const info = { path, build, requestedBackend: backend, ortVersion: ort.env.versions ? ort.env.versions.web : null,
    numThreads: threads, simd: "always (ORT 1.30 ships SIMD-only wasm builds)", proxy: false,
    workerCrossOriginIsolated: self.crossOriginIsolated === true, adapter: null, webgpuSessionError: null };
  ort.env.wasm.numThreads = threads;
  ort.env.logLevel = "warning";
  let providers = ["wasm"];
  if (backend === "webgpu") {
    if (!self.navigator || !self.navigator.gpu) return { ok: false, code: "webgpu_unavailable", info, init };
    const adapter = await self.navigator.gpu.requestAdapter();
    if (!adapter) return { ok: false, code: "no_adapter", info, init };
    info.adapter = adapterInfoOf(adapter);
    ort.env.webgpu.adapter = adapter; // 기록한 어댑터와 ORT가 쓰는 어댑터를 같게 한다
    providers = ["webgpu"];
  }
  const bytes = new Uint8Array(modelBuffer);
  const t0 = performance.now();
  let created;
  try {
    created = await captureConsole(() => ort.InferenceSession.create(bytes, {
      executionProviders: providers, graphOptimizationLevel: "all", logSeverityLevel: 2 }));
    info.backend = backend;
  } catch (e) {
    if (backend !== "webgpu") {
      return { ok: false, code: "session_failed", message: String(e.message || e).slice(0, 300),
        sessionLog: e.logLines || [], info, init };
    }
    // DEC-302: WebGPU 세션이 시작되지 않으면 wasm으로 돌리되 그 사실을 남긴다(backend=wasm, 통과로 세지 않음)
    info.webgpuSessionError = String(e.message || e).slice(0, 300);
    created = await captureConsole(() => ort.InferenceSession.create(bytes, {
      executionProviders: ["wasm"], graphOptimizationLevel: "all", logSeverityLevel: 2 }));
    created.lines.unshift(...(e.logLines || []));
    info.backend = "wasm";
  }
  session = created.value;
  info.executionProviders = info.backend === "webgpu" ? ["webgpu"] : ["wasm"];
  info.sessionCreateMs = performance.now() - t0;
  info.inputNames = session.inputNames;
  info.outputNames = session.outputNames;
  info.sessionLog = created.lines;
  if (!info.inputNames.includes(INPUT.name) || !info.outputNames.includes(OUTPUTS.logits)
      || !info.outputNames.includes(OUTPUTS.boxes)) {
    return { ok: false, code: "model_io_mismatch", info, init };
  }
  sessionInfo = info;
  return { ok: true, info, init };
}

function toU8(t) {
  return new Uint8Array(t.data.buffer, t.data.byteOffset, t.data.byteLength);
}

/** 엔진이 부르는 레이아웃 세션: run(Float32Array 3×640×640) → {logits, boxes}(각 {data: Float32Array, dims}). */
function layoutSession(j) {
  return {
    run: async (pixels) => {
      const data = pixels instanceof Float32Array ? pixels : new Float32Array(pixels);
      const t0 = performance.now();
      const out = await session.run({ [INPUT.name]: new ort.Tensor("float32", data, INPUT.dims) });
      const ms = performance.now() - t0;
      const logits = out[OUTPUTS.logits];
      const boxes = out[OUTPUTS.boxes];
      j.inferMs += ms;
      j.runs += 1;
      const h = await crypto.subtle.digest("SHA-256", new Uint8Array([...toU8(logits), ...toU8(boxes)]));
      j.digests.push(new Uint8Array(h));
      j.outDims = { logits: logits.dims, boxes: boxes.dims };
      return { logits: { data: logits.data, dims: logits.dims }, boxes: { data: boxes.data, dims: boxes.dims } };
    },
  };
}

function hex(u8) {
  return [...u8].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function begin({ bytes }) {
  if (!session) throw new Error("model_not_loaded");
  const t0 = performance.now();
  let conv;
  try {
    conv = new engine.mod.DigitalConverter(new Uint8Array(bytes));
  } catch (e) {
    return { engineError: String((e && e.message) || e).slice(0, 300), textLayerMs: performance.now() - t0 };
  }
  job = { conv, requested: [], runs: 0, inferMs: 0, digests: [], addPageMs: 0, outDims: null };
  return { pageCount: conv.page_count(), textLayerMs: performance.now() - t0 };
}

async function addPage({ page, rgba, width, height, scale }) {
  const t0 = performance.now();
  try {
    await job.conv.add_page(page - 1, new Uint8Array(rgba), width, height, scale, layoutSession(job));
  } catch (e) {
    return { engineError: String((e && e.message) || e).slice(0, 300) };
  }
  job.addPageMs += performance.now() - t0;
  job.requested.push(page);
  return { ok: true };
}

async function finish() {
  const t0 = performance.now();
  const j = job;
  job = null;
  let json = null;
  let engineError = null;
  try {
    json = j.conv.finish("input.pdf", "json", "embedded");
  } catch (e) {
    engineError = String((e && e.message) || e).slice(0, 300);
  }
  const finishMs = performance.now() - t0;
  try {
    j.conv.free();
  } catch {
    /* finish가 이미 비웠다 */
  }
  const all = new Uint8Array(j.digests.length * 32);
  j.digests.forEach((d, i) => all.set(d, i * 32));
  const inferenceSha256 = j.digests.length ? hex(new Uint8Array(await crypto.subtle.digest("SHA-256", all))) : null;
  return { json, engineError, finishMs, inference: { runs: j.runs, inferMs: j.inferMs, addPageMs: j.addPageMs,
    pageAssemblyMs: Math.max(0, j.addPageMs - j.inferMs), outputSha256: inferenceSha256,
    perRunSha256: j.digests.map(hex), outputDims: j.outDims }, requested: j.requested, session: sessionInfo };
}

self.onmessage = async (ev) => {
  const { id, op } = ev.data || {};
  try {
    let value;
    if (op === "init") value = await ensureEngine();
    else if (op === "loadModel") value = await loadModel(ev.data);
    else if (op === "begin") value = await begin(ev.data);
    else if (op === "addPage") value = await addPage(ev.data);
    else if (op === "finish") value = await finish();
    else if (op === "abort") {
      if (job) {
        try {
          job.conv.free();
        } catch {
          /* 이미 비었음 */
        }
      }
      job = null;
      value = { ok: true };
    } else throw new Error(`unknown op ${op}`);
    self.postMessage({ id, ok: true, value });
  } catch (e) {
    self.postMessage({ id, ok: false, error: String((e && e.message) || e).slice(0, 300) });
  }
};

self.postMessage({ ready: true });
