// T37 real(부분): 실제 docling.rs-wasm 2.100.1 DigitalConverter + 실제 Heron INT8(ONNX Runtime Web 1.30.0 wasm EP, Node)
// 로 엔진↔레이아웃 세션 연결 계약(run 입력·출력 모양)과 쪽 번호 환산을 확인한다.
// 쪽 그림은 실제 pdf.js 래스터가 아니라 흰 바탕(mock 래스터)이다: 브라우저 래스터·품질은 run_quality.py(시스템 Chrome)가 본다.
// 모델 파일이 없으면(Git 제외, `node bench/r3/web/tools/fetch-models.mjs`로 받음) 이 파일의 테스트는 건너뛴다(이유 표시).
// 실행: npm --prefix bench/r3 test   (모델 있으면 약 10초: 세션 1회 생성, 2쪽 × 2회 추론)
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { documentIdOf, toSegment } from "../adapter.js";
import { LAYOUT_INPUT, LAYOUT_OUTPUTS, PATHS, renumberPages } from "../paths.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const R3 = path.resolve(here, "..", "..");
const ROOT = path.resolve(R3, "..", "..");
const MODEL = path.join(R3, "models", PATHS["int8-cpu"].model);
const skip = fs.existsSync(MODEL) ? false : `모델 없음: ${path.relative(ROOT, MODEL)} (fetch-models.mjs로 받음)`;

let ctx = null;
async function setup() {
  if (ctx) return ctx;
  const ENGINE = path.join(R3, "node_modules", "docling.rs-wasm", "web");
  const engine = await import(path.join(ENGINE, "docling_wasm.js"));
  engine.initSync({ module: fs.readFileSync(path.join(ENGINE, "docling_wasm_bg.wasm")) });
  const ort = await import(path.join(R3, "node_modules", "onnxruntime-web", "dist", PATHS["int8-cpu"].ortBuild));
  ort.env.wasm.numThreads = 1; // Node에서는 스레드 워커를 쓰지 않는다
  const session = await ort.InferenceSession.create(fs.readFileSync(MODEL), { executionProviders: ["wasm"] });
  ctx = { engine, ort, session };
  return ctx;
}

async function convertBlank(bytes, pages) {
  const { engine, ort, session } = await setup();
  const calls = [];
  const layout = {
    run: async (x) => {
      calls.push({ isF32: x instanceof Float32Array, len: x.length });
      const out = await session.run({ [LAYOUT_INPUT.name]: new ort.Tensor("float32", x, LAYOUT_INPUT.dims) });
      return { logits: out[LAYOUT_OUTPUTS.logits], boxes: out[LAYOUT_OUTPUTS.boxes] };
    },
  };
  const conv = new engine.DigitalConverter(bytes);
  const w = 1190;
  const h = 1683;
  for (const p of pages) await conv.add_page(p - 1, new Uint8Array(w * h * 4).fill(255), w, h, 2.0, layout);
  return { json: JSON.parse(conv.finish("input.pdf", "json", "embedded")), calls };
}

test("real(mock raster): session I/O names and run(Float32Array 3x640x640) contract", { skip }, async () => {
  const { session } = await setup();
  assert.deepEqual(session.inputNames, [LAYOUT_INPUT.name]);
  assert.deepEqual([...session.outputNames].sort(), [LAYOUT_OUTPUTS.logits, LAYOUT_OUTPUTS.boxes].sort());
  const sample = new Uint8Array(fs.readFileSync(path.join(ROOT, "samples", "sample-11p.pdf")));
  const { calls } = await convertBlank(sample, [6]);
  assert.equal(calls.length, 1);
  assert.deepEqual(calls[0], { isF32: true, len: 3 * 640 * 640 });
});

test("real(mock raster): engine numbers add_page order 1..n; renumber gives requested pages 6,7", { skip }, async () => {
  const sample = new Uint8Array(fs.readFileSync(path.join(ROOT, "samples", "sample-11p.pdf")));
  const { json } = await convertBlank(sample, [6, 7]);
  assert.deepEqual(Object.keys(json.pages).sort(), ["1", "2"]); // 엔진 동작(실측) — 바뀌면 이 테스트가 알린다
  const { doc } = renumberPages(json, [6, 7]);
  const seg = await toSegment(doc, { documentId: await documentIdOf(sample), start: 6, end: 10 });
  assert.deepEqual(seg.processedPages, [6, 7]);
  assert.ok(seg.blocks.length > 0);
  assert.ok(seg.blocks.every((b) => b.page === 6 || b.page === 7));
  // 텍스트층은 원본 6쪽에서 온다(모델 없는 경로 6쪽 첫 글과 같은 글이 있어야 함)
  assert.ok(seg.blocks.some((b) => b.page === 6 && b.text && b.text.includes("요금")));
});
