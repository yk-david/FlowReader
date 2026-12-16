// T36 벤치 Web Worker: docling.rs-wasm(모델 없는 경로)을 초기화하고 요청 구간만 변환한다.
// 엔진 파일은 `npm --prefix bench/r3 run vendor`가 node_modules에서 web/vendor/로 복사한다(내려받기 0).
// 외부 주소 호출 0: 같은 출처의 vendor 파일만 읽는다.

const ENGINE_DIR = new URL("./vendor/docling.rs-wasm/", self.location.href);
let engine = null; // {mod, info}
let loading = null;

async function ensureEngine() {
  if (engine) return { reused: true, ...engine.info };
  if (!loading) {
    loading = (async () => {
      const t0 = performance.now();
      const mod = await import(new URL("docling_wasm.js", ENGINE_DIR).href);
      const t1 = performance.now();
      const resp = await fetch(new URL("docling_wasm_bg.wasm", ENGINE_DIR).href, { cache: "no-store" });
      if (!resp.ok) throw new Error(`engine_fetch_failed ${resp.status}`);
      const buf = await resp.arrayBuffer();
      const t2 = performance.now();
      const out = await mod.default({ module_or_path: buf });
      const t3 = performance.now();
      const mem = out && out.memory;
      const info = {
        engineVersion: mod.version(),
        supportedExtensions: JSON.parse(mod.supported_extensions()),
        wasmBytes: buf.byteLength,
        sharedMemory: !!(mem && typeof SharedArrayBuffer !== "undefined" && mem.buffer instanceof SharedArrayBuffer),
        workerCrossOriginIsolated: self.crossOriginIsolated === true,
        hardwareConcurrency: self.navigator && self.navigator.hardwareConcurrency,
        timings: { glueLoadMs: t1 - t0, wasmDownloadMs: t2 - t1, wasmInstantiateMs: t3 - t2 },
      };
      engine = { mod, info };
      return { reused: false, ...info };
    })();
    loading.catch(() => {
      loading = null;
    });
  }
  return loading;
}

self.onmessage = async (ev) => {
  const { id, op } = ev.data || {};
  try {
    if (op === "init") {
      self.postMessage({ id, ok: true, value: await ensureEngine() });
    } else if (op === "convert") {
      const init = await ensureEngine();
      const { bytes, start, end } = ev.data;
      const options = { to: "json", pages: `${start}-${end}` };
      const t0 = performance.now();
      let json = null;
      let engineError = null;
      try {
        json = engine.mod.convert_with_options(new Uint8Array(bytes), "input.pdf", JSON.stringify(options));
      } catch (e) {
        engineError = String((e && e.message) || e).slice(0, 300);
      }
      const t1 = performance.now();
      self.postMessage({ id, ok: true, value: { json, engineError, options, init, convertMs: t1 - t0 } });
    } else {
      throw new Error(`unknown op ${op}`);
    }
  } catch (e) {
    self.postMessage({ id, ok: false, error: String((e && e.message) || e).slice(0, 300) });
  }
};

self.postMessage({ ready: true });
