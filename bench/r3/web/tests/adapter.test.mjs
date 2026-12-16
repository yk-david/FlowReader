// T36 C8·C11 보조: 형식 어댑터 단위 테스트(mock, 가짜 DoclingDocument). 인수 증거 아님.
// 실행: npm --prefix bench/r3 test
import assert from "node:assert/strict";
import test from "node:test";
import { iterateItems, LABEL_KIND, mapEngineError, normBbox, RangeMismatch, toSegment } from "../adapter.js";

const PNG_1x2 =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAACCAYAAACZgbYnAAAAEElEQVR4nGNgYGD4z8DAAAAEBAEAx2PT7wAAAABJRU5ErkJggg==";

function doc({ pages = [3, 4], texts = [], pictures = [], groups = [], body } = {}) {
  return {
    pages: Object.fromEntries(pages.map((p) => [String(p), { page_no: p, size: { width: 200, height: 100 } }])),
    texts,
    pictures,
    groups,
    tables: [],
    body: body || { self_ref: "#/body", children: [...texts, ...pictures].map((x) => ({ $ref: x.self_ref })) },
  };
}
const prov = (page, l = 20, t = 90, r = 120, b = 70) => [{ page_no: page, bbox: { l, t, r, b, coord_origin: "BOTTOMLEFT" } }];
const text = (i, label, page, s, extra = {}) => ({ self_ref: `#/texts/${i}`, label, text: s, prov: prov(page), content_layer: "body", ...extra });

test("mock: label map equals server adapter _LABEL_KIND (DEC-021)", () => {
  assert.deepEqual({ ...LABEL_KIND }, {
    section_header: "heading", title: "heading", text: "paragraph", paragraph: "paragraph",
    list_item: "paragraph", caption: "caption", picture: "figure",
  });
});

test("mock: bbox bottom-left origin is flipped to top-left 0..1 and clamped", () => {
  assert.deepEqual(normBbox({ l: 20, t: 90, r: 120, b: 70, coord_origin: "BOTTOMLEFT" }, 200, 100), [0.1, 0.1, 0.6, 0.3]);
  assert.deepEqual(normBbox({ l: -5, t: 10, r: 250, b: 30, coord_origin: "TOPLEFT" }, 200, 100), [0, 0.1, 1, 0.3]);
  assert.equal(normBbox({ l: 0, t: 0, r: 1, b: 1 }, 0, 100), null);
});

test("mock: blocks use product ids, page-local numbering, segment reading order, skip unknown/empty", async () => {
  const texts = [
    text(0, "section_header", 3, " 1. 제목 "),
    text(1, "text", 3, "본문 하나"),
    text(2, "page_header", 3, "머리글"),
    text(3, "text", 3, "   "),
    text(4, "list_item", 4, "항목"),
  ];
  const seg = await toSegment(doc({ texts }), { documentId: "abc", start: 3, end: 4 });
  assert.deepEqual(seg.blocks.map((b) => [b.blockId, b.kind, b.readingOrder, b.page, b.text]), [
    ["abc:p3:b0", "heading", 0, 3, "1. 제목"],
    ["abc:p3:b1", "paragraph", 1, 3, "본문 하나"],
    ["abc:p4:b0", "paragraph", 2, 4, "항목"],
  ]);
  assert.equal(seg.skippedItems, 2);
  assert.equal(seg.inputPages, 2);
  assert.deepEqual(seg.processedPages, [3, 4]);
  assert.deepEqual(seg.noTextPages, []);
});

test("mock: iterate like docling iterate_items (groups not yielded, furniture skipped, picture children skipped)", () => {
  const t0 = text(0, "text", 3, "a");
  const t1 = text(1, "list_item", 3, "b", { parent: { $ref: "#/groups/0" } });
  const t2 = text(2, "page_footer", 3, "f", { content_layer: "furniture" });
  const t3 = text(3, "text", 3, "inside picture");
  const p0 = { self_ref: "#/pictures/0", label: "picture", prov: prov(3), children: [{ $ref: "#/texts/3" }], captions: [] };
  const g0 = { self_ref: "#/groups/0", label: "list", children: [{ $ref: "#/texts/1" }] };
  const d = doc({
    texts: [t0, t1, t2, t3], pictures: [p0], groups: [g0],
    body: { self_ref: "#/body", children: [{ $ref: "#/texts/0" }, { $ref: "#/groups/0" }, { $ref: "#/texts/2" }, { $ref: "#/pictures/0" }] },
  });
  assert.deepEqual([...iterateItems(d)].map((x) => x.self_ref), ["#/texts/0", "#/texts/1", "#/pictures/0"]);
});

test("mock: figure gets asset p{page}f{n} with png size and sha256, caption linked by captions ref only", async () => {
  const cap = text(0, "caption", 4, "그림 1. 설명");
  const para = text(1, "text", 4, "앞 문단");
  const pic = { self_ref: "#/pictures/0", label: "picture", prov: prov(4), captions: [{ $ref: "#/texts/0" }],
    image: { uri: `data:image/png;base64,${PNG_1x2}` } };
  const d = doc({ texts: [cap, para], pictures: [pic],
    body: { self_ref: "#/body", children: [{ $ref: "#/texts/1" }, { $ref: "#/pictures/0" }, { $ref: "#/texts/0" }] } });
  const seg = await toSegment(d, { documentId: "d", start: 3, end: 4 });
  const fig = seg.blocks.find((b) => b.kind === "figure");
  const c = seg.blocks.find((b) => b.kind === "caption");
  assert.equal(fig.assetId, "p4f0");
  assert.equal(fig.captionBlockId, c.blockId);
  assert.equal(c.figureBlockId, fig.blockId);
  assert.equal(seg.assets.length, 1);
  assert.deepEqual([seg.assets[0].width, seg.assets[0].height], [1, 2]);
  assert.match(seg.assets[0].sha256, /^[0-9a-f]{64}$/);
  assert.deepEqual(seg.noTextPages, [3]);
});

test("mock: engine pages outside requested range -> RangeMismatch (stop and report)", async () => {
  await assert.rejects(toSegment(doc({ pages: [2, 3], texts: [text(0, "text", 3, "x")] }), { documentId: "d", start: 3, end: 4 }),
    (e) => e instanceof RangeMismatch && e.code === "range_mismatch");
  await assert.rejects(toSegment(doc({ pages: [], texts: [] }), { documentId: "d", start: 3, end: 4 }), RangeMismatch);
});

test("mock: engine error messages map to product error codes", () => {
  assert.equal(mapEngineError("parse error: PDF has no embedded text layer (scanned/image-only?)"), "no_text_layer");
  assert.equal(mapEngineError("parse error: pdf: not a readable PDF: the file is damaged or not a PDF"), "corrupt_pdf");
  assert.equal(mapEngineError("parse error: pdf: pdfium error: page range 20-25 is outside the document (11 page(s))"), "range_invalid");
  assert.equal(mapEngineError("pages: range 5-3 is inverted (first <= last)"), "range_invalid");
  assert.equal(mapEngineError("something else"), "parse_failed");
});
