// M: T27 창 격자·다음 구간·빈칸·창 상태(순수 로직, DEC-150·159). 인수 증거 아님(인수는 e2e R).
import { describe, expect, test } from "vitest";
import type { Segment } from "../api/types";
import { DOC } from "../fixtures";
import { gapRanges, nextRange, windowOf, windows, windowState } from "./session";

const seg = (s: number, e: number): Segment => ({ documentId: DOC.documentId, startPage: s, endPage: e, status: "done", cacheHit: false, noTextPages: [], blocks: [] });

describe("t27 window grid (M)", () => {
  test("q_r2_seg_1 mock: windows(total) = [5k+1, min(5k+5, total)]", () => {
    expect(windows(11)).toEqual([{ start: 1, end: 5 }, { start: 6, end: 10 }, { start: 11, end: 11 }]);
    expect(windows(5)).toEqual([{ start: 1, end: 5 }]);
    expect(windows(3)).toEqual([{ start: 1, end: 3 }]);
    expect(windows(0)).toEqual([]);
    expect(windows(51).length).toBe(11);
    expect(windows(51)[10]).toEqual({ start: 51, end: 51 });
  });
  test("q_r2_seg_1 mock: windowOf(page) for boundary pages 1·5·6·10·11 and out-of-range input", () => {
    expect(windowOf(1, 11)).toEqual({ start: 1, end: 5 });
    expect(windowOf(5, 11)).toEqual({ start: 1, end: 5 });
    expect(windowOf(6, 11)).toEqual({ start: 6, end: 10 });
    expect(windowOf(10, 11)).toEqual({ start: 6, end: 10 });
    expect(windowOf(11, 11)).toEqual({ start: 11, end: 11 });
    expect(windowOf(0, 11)).toEqual({ start: 1, end: 5 });
    expect(windowOf(99, 11)).toEqual({ start: 11, end: 11 });
    expect(windowOf(8, 8)).toEqual({ start: 6, end: 8 });
  });
});

describe("t27_k3 next segment = first pending window after the reading window (M, DEC-159 (6))", () => {
  test("q_r2_seg_1 mock: sequential use gives the Q-FR003-1 result (1–5 → 6–10 → 11 → none)", () => {
    expect(nextRange([seg(1, 5)], 11, 3)).toEqual({ start: 6, end: 10 });
    expect(nextRange([seg(1, 5), seg(6, 10)], 11, 8)).toEqual({ start: 11, end: 11 });
    expect(nextRange([seg(1, 5), seg(6, 10), seg(11, 11)], 11, 11)).toBeNull();
  });
  test("q_r2_seg_1 mock: 1–5 and 11 ready, reading page 4 → 6–10; reading page 11 → none", () => {
    const g = [seg(1, 5), seg(11, 11)];
    expect(nextRange(g, 11, 4)).toEqual({ start: 6, end: 10 });
    expect(nextRange(g, 11, 1)).toEqual({ start: 6, end: 10 });
    expect(nextRange(g, 11, 11)).toBeNull();
  });
  test("q_r2_seg_1 mock: skips ready windows after the reading window (51 pages)", () => {
    const g = [seg(1, 5), seg(6, 10), seg(16, 20)];
    expect(nextRange(g, 51, 2)).toEqual({ start: 11, end: 15 });
    expect(nextRange(g, 51, 12)).toEqual({ start: 21, end: 25 });
    expect(nextRange([seg(1, 5), seg(51, 51)], 51, 51)).toBeNull();
  });
});

describe("t27_k1 gaps and window states (M)", () => {
  test("q_r2_seg_1 mock: gaps are pending windows before the last ready window only", () => {
    expect(gapRanges([seg(1, 5)], 11)).toEqual([]);
    expect(gapRanges([seg(1, 5), seg(11, 11)], 11)).toEqual([{ start: 6, end: 10 }]);
    expect(gapRanges([seg(1, 5), seg(6, 10), seg(11, 11)], 11)).toEqual([]);
    expect(gapRanges([seg(1, 5), seg(16, 20)], 51)).toEqual([{ start: 6, end: 10 }, { start: 11, end: 15 }]);
    expect(gapRanges([], 11)).toEqual([]);
  });
  test("q_r2_seg_1 mock: windowState ready / loading / failed / pending", () => {
    const r = { start: 6, end: 10 };
    expect(windowState({ segments: [seg(6, 10)], more: null }, r)).toBe("ready");
    expect(windowState({ segments: [], more: { start: 6, end: 10, state: "loading", errorCode: null } }, r)).toBe("loading");
    expect(windowState({ segments: [], more: { start: 6, end: 10, state: "failed", errorCode: "parse_failed" } }, r)).toBe("failed");
    expect(windowState({ segments: [], more: { start: 11, end: 11, state: "loading", errorCode: null } }, r)).toBe("pending");
    expect(windowState({ segments: [], more: null }, r)).toBe("pending");
  });
});
