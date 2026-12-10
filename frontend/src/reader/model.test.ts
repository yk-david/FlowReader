// M: 블록 렌더 규칙(가짜 응답, ARCHITECTURE §4 모양)
import { describe, expect, test } from "vitest";
import { segmentFixture } from "../fixtures";
import { buildPages } from "./model";

describe("buildPages", () => {
  test("q_fr002_3 mock: figure and its caption become one pair; the caption is not repeated", () => {
    const pages = buildPages(segmentFixture());
    const p2 = pages.find((p) => p.page === 2)!;
    expect(p2.items).toHaveLength(1);
    const it = p2.items[0];
    expect(it.type).toBe("figure");
    if (it.type === "figure") expect(it.caption?.text).toBe("그림 1. 설명");
  });
  test("q_fr002_2 mock: blocks keep reading order, grouped by original page ascending; noTextPages get their own page entry", () => {
    const pages = buildPages(segmentFixture());
    expect(pages.map((p) => p.page)).toEqual([1, 2, 3, 4]);
    expect(pages.find((p) => p.page === 3)).toMatchObject({ items: [], noText: true });
    expect(pages.find((p) => p.page === 1)!.items.map((i) => i.type)).toEqual(["heading", "paragraph"]);
  });
  test("q_fr003_3 mock: duplicate blockIds are dropped (client-side dedupe)", () => {
    const seg = segmentFixture();
    seg.blocks = [...seg.blocks, seg.blocks[1]];
    const total = buildPages(seg).reduce((n, p) => n + p.items.length, 0);
    expect(total).toBe(4); // heading, paragraph, figure(+caption), paragraph
  });
  test("q_fr002_3 mock: a caption without a figure stays as a plain caption; a figure without caption has none", () => {
    const seg = segmentFixture();
    seg.blocks = seg.blocks.filter((b) => b.kind !== "figure");
    const cap = buildPages(seg).find((p) => p.page === 2)!.items[0];
    expect(cap.type).toBe("caption");
    const seg2 = segmentFixture();
    seg2.blocks = seg2.blocks.filter((b) => b.kind !== "caption");
    const fig = buildPages(seg2).find((p) => p.page === 2)!.items[0];
    expect(fig.type === "figure" && fig.caption).toBe(null);
  });
});
