// T37 경로 정의·쪽 번호 환산·단계 표기 단위 테스트(mock, 가짜 DoclingDocument). 인수 증거 아님.
// 실행: npm --prefix bench/r3 test
import assert from "node:assert/strict";
import test from "node:test";
import { RangeMismatch } from "../adapter.js";
import { adapterRecord, gpuRunFlags, mapModelEngineError, MODEL_SNAPSHOT, ORT_FILES, ortThreads, parsePath, pathFields,
  PATHS, renumberPages, stage } from "../paths.js";

test("mock: path values and approved model hashes (DEC-298)", () => {
  assert.deepEqual(Object.keys(PATHS), ["nomodel", "int8-cpu", "fp32-webgpu"]);
  assert.equal(PATHS["int8-cpu"].modelSha256, "c6d2a3a6db5ce6b2b7565195bceab58ef0b53389413323588e4038dcd90c70be");
  assert.equal(PATHS["int8-cpu"].modelBytes, 68695321);
  assert.equal(PATHS["fp32-webgpu"].modelSha256, "2150792a080e2f63894cc6f0d4208a6d531c191d4804b8f35a694ca455874680");
  assert.equal(PATHS["fp32-webgpu"].modelBytes, 172208540);
  assert.equal(MODEL_SNAPSHOT, "models-v1-df257987d1fc");
  assert.equal(PATHS["int8-cpu"].backend, "wasm");
  assert.equal(PATHS["fp32-webgpu"].backend, "webgpu");
  // DEC-297: ORT 파일 6개(빌드당 3개), JSEP 빌드 없음
  const all = Object.values(ORT_FILES).flat();
  assert.equal(all.length, 6);
  assert.ok(all.every((f) => !f.includes("jsep")));
});

test("mock: ?path= parsing (unknown value is rejected, not silently replaced)", () => {
  assert.equal(parsePath(""), "nomodel");
  assert.equal(parsePath("?path=int8-cpu"), "int8-cpu");
  assert.equal(parsePath("?path=fp32-webgpu"), "fp32-webgpu");
  assert.equal(parsePath("?path=gpu"), null);
  assert.equal(parsePath("?path=__proto__"), null);
});

test("mock: ORT threads min(hardwareConcurrency, 8) only when cross-origin isolated (DEC-297)", () => {
  assert.equal(ortThreads(true, 16), 8);
  assert.equal(ortThreads(true, 4), 4);
  assert.equal(ortThreads(false, 16), 1);
  assert.equal(ortThreads(true, undefined), 1);
});

test("mock: result path fields (DEC-305)", () => {
  assert.deepEqual(pathFields("nomodel"), { path: "nomodel", backend: "wasm", model: null, modelSha256: null,
    modelSnapshot: null });
  assert.deepEqual(pathFields("fp32-webgpu", { backend: "wasm" }), { path: "fp32-webgpu", backend: "wasm",
    model: "layout_heron.onnx", modelSha256: PATHS["fp32-webgpu"].modelSha256, modelSnapshot: MODEL_SNAPSHOT });
});

test("mock: stage kinds are rule|model only", () => {
  assert.deepEqual(stage("layoutInference", "model", 12.345), { name: "layoutInference", kind: "model", ms: 12.3 });
  assert.deepEqual(stage("adapter", "rule", undefined), { name: "adapter", kind: "rule", ms: null });
  assert.throws(() => stage("x", "ml", 1));
});

test("mock: DigitalConverter text-layer error maps to no_text_layer, others follow T36 map", () => {
  assert.equal(mapModelEngineError("PDF has no usable embedded text layer (scanned/image-only?) — use the OCR pipeline"),
    "no_text_layer");
  assert.equal(mapModelEngineError("the file is damaged"), "corrupt_pdf");
  assert.equal(mapModelEngineError("something else"), "parse_failed");
});

function seqDoc(n, extra = {}) {
  const pages = {};
  for (let i = 1; i <= n; i++) pages[String(i)] = { page_no: i, size: { width: 595.28, height: 841.89 } };
  const texts = [];
  for (let i = 1; i <= n; i++) {
    texts.push({ self_ref: `#/texts/${i - 1}`, label: "text", text: `t${i}`,
      prov: [{ page_no: i, bbox: { l: 1, t: 2, r: 3, b: 1, coord_origin: "BOTTOMLEFT" } }] });
  }
  return { pages, texts, pictures: [{ self_ref: "#/pictures/0", label: "picture", prov: [{ page_no: n, bbox: {} }] }],
    tables: [], groups: [], ...extra };
}

test("mock: renumberPages maps engine order 1..n to requested original pages, input untouched", () => {
  const doc = seqDoc(3);
  const { doc: out, sizeMismatches } = renumberPages(doc, [6, 7, 8]);
  assert.deepEqual(Object.keys(out.pages).sort(), ["6", "7", "8"]);
  assert.deepEqual(Object.values(out.pages).map((p) => p.page_no).sort(), [6, 7, 8]);
  assert.deepEqual(out.texts.map((t) => t.prov[0].page_no), [6, 7, 8]);
  assert.equal(out.pictures[0].prov[0].page_no, 8);
  assert.deepEqual(sizeMismatches, []);
  assert.deepEqual(doc.texts.map((t) => t.prov[0].page_no), [1, 2, 3]); // 원본 불변
});

test("mock: renumberPages stops (range_mismatch) when engine pages are not exactly 1..n", () => {
  assert.throws(() => renumberPages(seqDoc(2), [6, 7, 8]), (e) => e instanceof RangeMismatch && e.code === "range_mismatch");
  const gap = seqDoc(2);
  gap.pages = { 1: { page_no: 1 }, 3: { page_no: 3 } };
  assert.throws(() => renumberPages(gap, [6, 7]), RangeMismatch);
  const stray = seqDoc(2);
  stray.texts[0].prov[0].page_no = 5;
  assert.throws(() => renumberPages(stray, [6, 7]), RangeMismatch);
});

test("mock: page size difference over 0.5pt is recorded, not fatal", () => {
  const { sizeMismatches } = renumberPages(seqDoc(2), [1, 2], { 1: { width: 595.28, height: 841.89 },
    2: { width: 841.89, height: 595.28 } });
  assert.equal(sizeMismatches.length, 1);
  assert.equal(sizeMismatches[0].page, 2);
});

test("mock: model stage carries outputSha256, rule stage never (DEC-311, DEC-315)", () => {
  const h = "a".repeat(64);
  assert.deepEqual(stage("layoutInference", "model", 1, h), { name: "layoutInference", kind: "model", ms: 1, outputSha256: h });
  assert.deepEqual(stage("layoutInference", "model", 1, null), { name: "layoutInference", kind: "model", ms: 1 });
  assert.deepEqual(stage("adapter", "rule", 1, h), { name: "adapter", kind: "rule", ms: 1 });
});

test("mock: envInfo adapter record shape {isFallbackAdapter, info:{...}} (DEC-315)", () => {
  assert.equal(adapterRecord(null), null);
  assert.deepEqual(adapterRecord({ info: { vendor: "google", architecture: "swiftshader", device: "", description: "SwiftShader",
    isFallbackAdapter: true } }),
  { isFallbackAdapter: true, info: { vendor: "google", architecture: "swiftshader", device: "", description: "SwiftShader" } });
  // 옛 Chrome: adapter.isFallbackAdapter만 있음
  assert.equal(adapterRecord({ info: {}, isFallbackAdapter: false }).isFallbackAdapter, false);
  assert.equal(adapterRecord({}).isFallbackAdapter, null);
});

test("mock: fp32-webgpu result flags fallback and performance meaning (DEC-300, DEC-316)", () => {
  assert.deepEqual(gpuRunFlags("int8-cpu", "wasm", null), {});
  assert.deepEqual(gpuRunFlags("nomodel", "wasm", null), {});
  const sw = gpuRunFlags("fp32-webgpu", "webgpu", true);
  assert.equal(sw.fallbackAdapter, true);
  assert.equal(sw.performanceMeaningful, false);
  assert.match(sw.performanceNote, /DEC-316/);
  const hw = gpuRunFlags("fp32-webgpu", "webgpu", false);
  assert.deepEqual(hw, { fallbackAdapter: false, performanceMeaningful: true, performanceNote: null });
  assert.equal(gpuRunFlags("fp32-webgpu", "wasm", false).performanceMeaningful, false);
  assert.equal(gpuRunFlags("fp32-webgpu", "webgpu", undefined).performanceMeaningful, false);
});
