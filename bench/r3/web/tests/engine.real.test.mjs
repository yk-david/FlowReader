// T36 real: 실제 docling.rs-wasm 2.100.1(같은 wasm 파일, Node에서 initSync) + 실제 샘플 PDF로 어댑터를 확인한다.
// 브라우저·Worker 경로가 아니다(그건 run_quality.py가 시스템 Chrome으로 본다). 엔진 초기화는 파일당 1회.
// 실행: npm --prefix bench/r3 test   (약 1초, 엔진 파일은 node_modules에서 읽음, 내려받기 0)
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { documentIdOf, mapEngineError, toSegment } from "../adapter.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const R3 = path.resolve(here, "..", "..");
const ROOT = path.resolve(R3, "..", "..");
const ENGINE = path.join(R3, "node_modules", "docling.rs-wasm", "web");
const engine = await import(path.join(ENGINE, "docling_wasm.js"));
engine.initSync({ module: fs.readFileSync(path.join(ENGINE, "docling_wasm_bg.wasm")) });
const sample = new Uint8Array(fs.readFileSync(path.join(ROOT, "samples", "sample-11p.pdf")));
const docId = await documentIdOf(sample);

function run(bytes, start, end) {
  return JSON.parse(engine.convert_with_options(bytes, "input.pdf", JSON.stringify({ to: "json", pages: `${start}-${end}` })));
}

test("real: engine version is the approved 2.100.1", () => {
  assert.equal(engine.version(), "2.100.1");
});

for (const [s, e, want] of [[1, 5, [1, 2, 3, 4, 5]], [6, 10, [6, 7, 8, 9, 10]], [11, 15, [11]]]) {
  test(`real: pages ${s}-${e} -> processed ${want.join(",")} only, blocks inside range`, async () => {
    const seg = await toSegment(run(sample, s, e), { documentId: docId, start: s, end: e });
    assert.deepEqual(seg.processedPages, want);
    assert.equal(seg.inputPages, want.length);
    assert.ok(seg.blocks.length > 0);
    assert.ok(seg.blocks.every((b) => want.includes(b.page)));
    assert.ok(seg.blocks.every((b) => b.bbox.every((v) => v >= 0 && v <= 1)));
    assert.deepEqual(seg.blocks.map((b) => b.readingOrder), seg.blocks.map((_, i) => i));
  });
}

test("real: same request twice gives identical blocks (C6 determinism, engine level)", async () => {
  const a = await toSegment(run(sample, 1, 5), { documentId: docId, start: 1, end: 5 });
  const b = await toSegment(run(sample, 1, 5), { documentId: docId, start: 1, end: 5 });
  assert.equal(JSON.stringify(a.blocks), JSON.stringify(b.blocks));
});

test("real: partial no-text PDF reports page 3 in noTextPages", async () => {
  const bytes = new Uint8Array(fs.readFileSync(path.join(ROOT, "samples", "r3", "k3", "partial-notext-5p.pdf")));
  const seg = await toSegment(run(bytes, 1, 5), { documentId: await documentIdOf(bytes), start: 1, end: 5 });
  assert.deepEqual(seg.noTextPages, [3]);
  assert.ok(seg.blocks.every((b) => b.page !== 3));
});

test("real: invalid inputs map to product error codes", () => {
  const code = (name, s = 1, e = 5) => {
    try {
      run(new Uint8Array(fs.readFileSync(path.join(ROOT, "samples", "invalid", name))), s, e);
      return "ok";
    } catch (err) {
      return mapEngineError(String(err && err.message || err));
    }
  };
  assert.equal(code("no-text-layer.pdf"), "no_text_layer");
  assert.equal(code("corrupt.pdf"), "corrupt_pdf");
  assert.equal(code("not-a-pdf.pdf"), "corrupt_pdf");
  // 엔진은 암호화 PDF를 손상 PDF와 구분하지 못한다(기록, DEC 초안)
  assert.equal(code("encrypted.pdf"), "corrupt_pdf");
});
