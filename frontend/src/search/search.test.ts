// M: T27 검색 정규화·정확 검색·미리보기·상한(K7, DEC-159 (2)(3)). 가짜 블록·쪽 글자(인수 증거 아님).
import { describe, expect, test } from "vitest";
import type { Block } from "../api/types";
import { compact, MIN_QUERY, normalize, tooShort } from "./normalize";
import { CONTEXT_CHARS, findTarget, RESULT_LIMIT, runSearch, searchBlocks, searchPages } from "./search";
import { createTextLayerCache, joinItems } from "./textLayer";

let n = 0;
const b = (page: number, text: string | undefined, kind: Block["kind"] = "paragraph", id?: string): Block => ({ blockId: id ?? `d:p${page}:b${n++}`, kind, readingOrder: n, page, bbox: [0, 0, 1, 1], text });

describe("t27_k7 normalize (M)", () => {
  test("q_r2_search_1 mock: NFC, collapsed whitespace, case-insensitive", () => {
    expect(normalize("  Flow\\t\\n  READER  ".replace(/\\t/g, "\t").replace(/\\n/g, "\n"))).toBe("flow reader");
    expect(normalize("é")).toBe("é"); // NFD → NFC
    expect(normalize("한가")).toBe(normalize("한가")); // 조합형 자모 → 완성형
    expect(compact("A  b\nC")).toBe("abc");
  });
  test("q_r2_search_1 mock: queries under 2 characters (after normalizing) are too short", () => {
    expect(MIN_QUERY).toBe(2);
    expect(tooShort("")).toBe(true);
    expect(tooShort("   ")).toBe(true);
    expect(tooShort(" 가 ")).toBe(true);
    expect(tooShort("가나")).toBe(false);
    expect(tooShort("a b")).toBe(false);
    expect(tooShort("😀")).toBe(true); // 코드 포인트 1개
  });
});

describe("t27_k7 exact search over ready blocks (M)", () => {
  test("q_r2_search_1 mock: heading·paragraph·caption, case and spacing variants match; figures are skipped", () => {
    const blocks = [b(1, "Docling Parser Notes", "heading"), b(2, "the  docling\nparser runs", "paragraph"), b(2, "그림 1. Docling 출력", "caption"), b(2, undefined, "figure")];
    const r = searchBlocks(blocks, "DOCLING   parser");
    expect(r.hits.map((h) => h.blockId)).toEqual([blocks[0].blockId, blocks[1].blockId]);
    expect(r.hits.every((h) => h.kind === "exact")).toBe(true);
    expect(searchBlocks(blocks, "docling").hits.length).toBe(3);
  });
  test("q_r2_search_1 mock: one hit per block, duplicate blockIds once, page order kept", () => {
    const x = b(4, "abc abc abc", "paragraph", "same");
    const r = searchBlocks([b(9, "abc"), x, x, b(1, "zabcz")], "abc");
    expect(r.hits.map((h) => h.page)).toEqual([1, 4, 9]);
  });
  test("q_r2_search_1 mock: context is about 40 chars on each side with ellipses", () => {
    const text = `${"가".repeat(60)}목표구절${"나".repeat(60)}`;
    const [h] = searchBlocks([b(3, text)], "목표구절").hits;
    expect(h.context).toBe(`…${"가".repeat(CONTEXT_CHARS)}목표구절${"나".repeat(CONTEXT_CHARS)}…`);
    const [s] = searchBlocks([b(3, "짧은 목표구절 문단")], "목표구절").hits;
    expect(s.context).toBe("짧은 목표구절 문단");
  });
  test("q_r2_search_1 mock: limit 50 and the more flag", () => {
    const many = Array.from({ length: 60 }, (_, i) => b(1 + (i % 11), `항목 ${i} 공통어`));
    const r = searchBlocks(many, "공통어");
    expect(RESULT_LIMIT).toBe(50);
    expect(r.hits.length).toBe(50);
    expect(r.more).toBe(true);
    const exact50 = searchBlocks(many.slice(0, 50), "공통어");
    expect(exact50.hits.length).toBe(50);
    expect(exact50.more).toBe(false);
  });
});

describe("t27_k7 text-layer preview (M)", () => {
  test("q_r2_search_2 mock: one preview per page even with several matches; page order; whitespace-insensitive", () => {
    const pages = new Map([
      [9, "언덕 위 주택가 그리고 언덕 위 주택가"],
      [8, "연한 칸은 주로 언덕 위\n주택가였다"],
      [7, "관계없는 쪽"],
    ]);
    const r = searchPages(pages, "언덕 위 주택가");
    expect(r.hits.map((h) => [h.page, h.kind, h.blockId])).toEqual([[8, "preview", null], [9, "preview", null]]);
    expect(searchPages(new Map([[8, "언덕위주택가"]]), "언덕 위 주택가").hits.length).toBe(1);
  });
  test("q_r2_search_2 mock: exact results come before preview results; each list has its own limit", () => {
    const pages = new Map(Array.from({ length: 55 }, (_, i) => [100 + i, "공통어"] as [number, string]));
    const r = runSearch([b(2, "공통어 문단")], pages, "공통어");
    expect(r.exact.length).toBe(1);
    expect(r.preview.length).toBe(50);
    expect(r.morePreview).toBe(true);
    expect(r.moreExact).toBe(false);
    expect([...r.exact, ...r.preview][0].kind).toBe("exact");
  });
  test("q_r2_search_2 mock: findTarget picks the first match on that page, then a whitespace-insensitive match, else null", () => {
    const items = [{ page: 7, text: "언덕 위 주택가" }, { page: 8, text: "앞 문단" }, { page: 8, text: "언덕위 주택가였다" }, { page: 8, text: "언덕 위 주택가 두 번째" }];
    expect(findTarget(items, 8, "언덕 위 주택가")).toBe(items[3]);
    expect(findTarget(items.slice(0, 3), 8, "언덕 위 주택가")).toBe(items[2]);
    expect(findTarget(items, 9, "언덕 위 주택가")).toBeNull();
  });
  test("q_r2_search_2 mock: joinItems turns line ends into one space; the cache reads only missing pages per document", async () => {
    expect(joinItems([{ str: "언덕 위", hasEOL: true }, { str: "주택가" }])).toBe("언덕 위 주택가");
    const calls: number[][] = [];
    const cache = createTextLayerCache({ read: async (_f, pages) => (calls.push(pages), new Map(pages.map((p) => [p, `p${p}`]))) });
    const f = new File(["%PDF"], "a.pdf");
    expect([...(await cache.get("doc1", f, [6, 7])).entries()]).toEqual([[6, "p6"], [7, "p7"]]);
    await cache.get("doc1", f, [6, 7, 8]);
    await cache.get("doc1", f, [6, 7, 8]);
    await cache.get("doc2", f, [6]);
    expect(calls).toEqual([[6, 7], [8], [6]]);
    expect(cache.reads).toBe(3);
  });
});
