// T37 경로 정의와 모델 경로 전용 순수 함수(브라우저·Node 공용, DOM 없음).
// 경로: nomodel(T36과 같음) / int8-cpu(Heron INT8 + ONNX Runtime Web wasm EP) / fp32-webgpu(Heron FP32 + native WebGPU EP)
// 모델 파일은 같은 출처 `/models/`(run_quality.py가 bench/r3/models/를 붙임, DEC-306)에서만 읽고, 버튼을 눌러야 받는다(DEC-304).
// 승인 값: DEC-297(ORT 1.30.0), DEC-298(스냅샷 models-v1-df257987d1fc), DEC-299(pdf.js scale 2.0), DEC-302(레이아웃 세션만).

import { mapEngineError, RangeMismatch } from "./adapter.js";

export const MODEL_SNAPSHOT = "models-v1-df257987d1fc";
export const ORT_VERSION = "1.30.0";
export const RASTER_SCALE = 2.0; // 엔진 RENDER_SCALE과 같은 값(pdf.js {scale: 2}, DEC-299)
export const LAYOUT_INPUT = Object.freeze({ name: "pixel_values", dims: [1, 3, 640, 640] });
export const LAYOUT_OUTPUTS = Object.freeze({ logits: "logits", boxes: "pred_boxes" });

export const PATHS = Object.freeze({
  nomodel: Object.freeze({ path: "nomodel", backend: "wasm", model: null, modelSha256: null, modelBytes: 0,
    ortBuild: null, label: "모델 없음(텍스트층만)" }),
  "int8-cpu": Object.freeze({ path: "int8-cpu", backend: "wasm", model: "layout_heron_int8.onnx",
    modelSha256: "c6d2a3a6db5ce6b2b7565195bceab58ef0b53389413323588e4038dcd90c70be", modelBytes: 68695321,
    ortBuild: "ort.wasm.min.mjs", label: "Heron INT8 · CPU(wasm)" }),
  "fp32-webgpu": Object.freeze({ path: "fp32-webgpu", backend: "webgpu", model: "layout_heron.onnx",
    modelSha256: "2150792a080e2f63894cc6f0d4208a6d531c191d4804b8f35a694ca455874680", modelBytes: 172208540,
    ortBuild: "ort.webgpu.min.mjs", label: "Heron FP32 · WebGPU" }),
});

// ORT 빌드별로 실제로 읽는 파일(DEC-297 "ORT 파일 6개"). 모델 경로를 고르기 전에는 하나도 읽지 않는다.
export const ORT_FILES = Object.freeze({
  "ort.wasm.min.mjs": ["ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"],
  "ort.webgpu.min.mjs": ["ort.webgpu.min.mjs", "ort-wasm-simd-threaded.asyncify.mjs",
    "ort-wasm-simd-threaded.asyncify.wasm"],
});
export const PDFJS_FILES = Object.freeze(["build/pdf.min.mjs", "build/pdf.worker.min.mjs"]);

/** `?path=` 값 → 경로 이름. 모르는 값이면 null(조용히 바꾸지 않는다). 값이 없으면 nomodel. */
export function parsePath(search) {
  const v = new URLSearchParams(search || "").get("path");
  if (v === null || v === "") return "nomodel";
  return Object.hasOwn(PATHS, v) ? v : null;
}

/** DEC-297: crossOriginIsolated면 min(hardwareConcurrency, 8), 아니면 1. */
export function ortThreads(crossOriginIsolated, hardwareConcurrency) {
  if (!crossOriginIsolated) return 1;
  const n = Number(hardwareConcurrency) || 1;
  return Math.max(1, Math.min(n, 8));
}

/** 모델 경로의 엔진 생성자(DigitalConverter) 오류 문구 → 제품 코드. 그 밖은 T36 규칙(mapEngineError) 그대로. */
export function mapModelEngineError(message) {
  if (/no usable embedded text layer/i.test(String(message || ""))) return "no_text_layer";
  return mapEngineError(message);
}

/**
 * `stages` 항목 하나(DEC-305). ms는 소수 1자리. 모델 단계는 추론 출력 해시 `outputSha256`(DEC-311·315)을
 * 함께 실을 수 있다(문자열일 때만, 규칙 단계에는 붙이지 않는다).
 */
export function stage(name, kind, ms, outputSha256 = null) {
  if (kind !== "rule" && kind !== "model") throw new Error(`stage kind ${kind}`);
  const s = { name, kind, ms: Number.isFinite(ms) ? Math.round(ms * 10) / 10 : null };
  if (kind === "model" && typeof outputSha256 === "string" && outputSha256) s.outputSha256 = outputSha256;
  return s;
}

/**
 * WebGPU 어댑터 → envInfo 기록 형식 `{isFallbackAdapter, info:{vendor, architecture, device, description}}`
 * (DEC-315 실행기 계약). isFallbackAdapter는 `adapter.info` 우선, 없으면 옛 `adapter.isFallbackAdapter`, 둘 다 없으면 null.
 */
export function adapterRecord(adapter) {
  if (!adapter) return null;
  const i = adapter.info || {};
  const fb = typeof i.isFallbackAdapter === "boolean" ? i.isFallbackAdapter
    : typeof adapter.isFallbackAdapter === "boolean" ? adapter.isFallbackAdapter : null;
  return { isFallbackAdapter: fb, info: { vendor: i.vendor || "", architecture: i.architecture || "",
    device: i.device || "", description: i.description || "" } };
}

/**
 * fp32-webgpu 결과의 대체 어댑터·성능 표시(DEC-300·316). 하드웨어 어댑터(isFallbackAdapter===false)에서
 * 실제 WebGPU로 돈 결과만 performanceMeaningful=true. 대체 어댑터·값 없음·wasm 폴백은 false(정확성 증거만).
 * 다른 경로는 빈 객체(T36 형식 그대로).
 */
export function gpuRunFlags(path, backend, isFallbackAdapter) {
  if (path !== "fp32-webgpu") return {};
  const fb = typeof isFallbackAdapter === "boolean" ? isFallbackAdapter : null;
  const meaningful = backend === "webgpu" && fb === false;
  let note = null;
  if (backend !== "webgpu") note = "webgpu session fell back to wasm: not a WebGPU run (DEC-302)";
  else if (fb === true) note = "fallback (software) adapter: correctness evidence only, timings not GPU performance (DEC-300, DEC-316)";
  else if (fb === null) note = "adapter fallback state unknown: timings not counted as GPU performance (DEC-300)";
  return { fallbackAdapter: fb, performanceMeaningful: meaningful, performanceNote: note };
}

const PROV_ARRAYS = ["texts", "pictures", "tables", "groups", "key_value_items", "form_items"];

/**
 * DigitalConverter.finish()의 쪽 번호를 원본 쪽 번호로 바꾼다.
 * 이 엔진은 add_page(index)에 원본 0-기준 쪽을 받아도 출력 page_no를 add_page 순서대로 1..n으로 매긴다
 * (실측: 6–7쪽 입력 → pages "1","2", 본문은 6·7쪽). `requested`는 add_page에 넣은 원본 쪽 번호(오름차순).
 * 출력 쪽 집합이 정확히 1..n이 아니거나 prov 쪽이 그 밖이면 RangeMismatch를 던진다(멈추고 보고, DEC-293 (5)와 같은 자리).
 * 쪽 크기(pt)가 pdf.js가 잰 크기와 0.5pt 넘게 다르면 멈추지 않고 `sizeMismatches`로 남긴다(CropBox·회전 차이일 수 있음).
 * {doc: 새 객체, sizeMismatches}를 돌려준다(입력은 바꾸지 않는다).
 */
export function renumberPages(doc, requested, sizes = null) {
  const out = structuredClone(doc);
  const keys = Object.values(out.pages || {}).map((p) => Number(p.page_no)).sort((a, b) => a - b);
  const want = requested.map((_, i) => i + 1);
  if (keys.length !== want.length || keys.some((k, i) => k !== want[i])) {
    throw new RangeMismatch({ enginePages: keys, requested, rule: "sequential 1..n" });
  }
  const map = new Map(want.map((k, i) => [k, requested[i]]));
  const pages = {};
  const sizeMismatches = [];
  for (const p of Object.values(out.pages)) {
    const orig = map.get(Number(p.page_no));
    if (sizes && sizes[orig] && p.size) {
      const s = sizes[orig];
      if (Math.abs(s.width - p.size.width) > 0.5 || Math.abs(s.height - p.size.height) > 0.5) {
        sizeMismatches.push({ page: orig, engineSize: p.size, rasterSize: s });
      }
    }
    pages[String(orig)] = { ...p, page_no: orig };
  }
  out.pages = pages;
  for (const key of PROV_ARRAYS) {
    for (const item of out[key] || []) {
      for (const pv of item.prov || []) {
        const orig = map.get(Number(pv.page_no));
        if (orig === undefined) {
          throw new RangeMismatch({ itemPage: pv.page_no, requested, rule: "prov page outside 1..n" });
        }
        pv.page_no = orig;
      }
    }
  }
  return { doc: out, sizeMismatches };
}

/** 경로 결과 필드(DEC-305: 최상위 + settings 사본). */
export function pathFields(path, extra = {}) {
  const p = PATHS[path];
  return { path: p.path, backend: extra.backend || p.backend, model: p.model, modelSha256: extra.modelSha256 ?? p.modelSha256,
    modelSnapshot: p.model ? MODEL_SNAPSHOT : null };
}
