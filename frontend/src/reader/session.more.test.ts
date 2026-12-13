// M: 구간 상태·다음 구간 계산(순수 로직). 인수 증거 아님.
import { describe, expect, test } from "vitest";
import type { Segment } from "../api/types";
import { DOC, segmentFixture } from "../fixtures";
import { INITIAL, mergeSegments, nextRange, pendingSlots, readyRanges, reduce, slots, type Session } from "./session";

const file = new File(["x"], "a.pdf");
const seg = (s: number, e: number, ids: string[] = []): Segment => ({
  documentId: DOC.documentId, startPage: s, endPage: e, status: "done", cacheHit: false, noTextPages: [],
  blocks: ids.map((id, i) => ({ blockId: id, kind: "paragraph", readingOrder: i, page: s, bbox: [0, 0, 1, 1], text: id })),
});
function ready(): Session {
  let s = reduce(INITIAL, { type: "pick", file });
  s = reduce(s, { type: "uploaded", document: DOC });
  return reduce(s, { type: "segment", segment: segmentFixture() });
}

describe("segment slots", () => {
  test("q_fr003_1 mock: 11 pages -> [1-5],[6-10],[11]; next = ready end + 1; none after the last", () => {
    expect(slots(11)).toEqual([{ start: 1, end: 5 }, { start: 6, end: 10 }, { start: 11, end: 11 }]);
    expect(nextRange([seg(1, 5)], 11, 1)).toEqual({ start: 6, end: 10 });
    expect(nextRange([seg(1, 5), seg(6, 10)], 11, 1)).toEqual({ start: 11, end: 11 });
    expect(nextRange([seg(1, 5), seg(6, 10), seg(11, 11)], 11, 1)).toBeNull();
  });
  test("q_fr003_4 mock (DEC-030): after jumping to [11] the next is none and [6-10] stays pending", () => {
    const g = [seg(1, 5), seg(11, 11)];
    // T27(DEC-159 (6)): 다음 구간은 읽던 쪽 기준. 점프한 [11]을 읽는 중이면 뒤에 미준비 창이 없어 none(DEC-030 결과와 같음)
    expect(nextRange(g, 11, 11)).toBeNull();
    expect(pendingSlots(g, 11)).toEqual([{ start: 6, end: 10 }]);
    expect(readyRanges(g)).toEqual([{ start: 1, end: 5 }, { start: 11, end: 11 }]);
    expect(readyRanges([seg(1, 5), seg(6, 10)])).toEqual([{ start: 1, end: 10 }]);
  });
});

describe("more reducer", () => {
  test("q_fr003_1 mock: more-start -> loading, more-done adds the segment once and keeps order", () => {
    let s = reduce(ready(), { type: "more-start", start: 6, end: 10 });
    expect(s.more).toMatchObject({ start: 6, end: 10, state: "loading" });
    s = reduce(s, { type: "more-done", segment: seg(6, 10, ["a"]) });
    expect(s.segments.map((g) => g.startPage)).toEqual([1, 6]);
    expect(s.more?.state).toBe("done");
  });
  test("q_fr003_4 mock: a failure keeps earlier segments; a retry result is inserted once; duplicate blockIds merge away", () => {
    let s = reduce(ready(), { type: "more-start", start: 6, end: 10 });
    s = reduce(s, { type: "more-failed", code: "parse_failed" });
    expect(s.more).toMatchObject({ state: "failed", errorCode: "parse_failed" });
    expect(s.segments.map((g) => g.startPage)).toEqual([1]);
    s = reduce(s, { type: "more-start", start: 6, end: 10 });
    s = reduce(s, { type: "more-done", segment: seg(6, 10, ["a", "b"]) });
    s = reduce(s, { type: "more-start", start: 6, end: 10 }); // 되읽기: 같은 시작 쪽은 교체
    s = reduce(s, { type: "more-done", segment: seg(6, 10, ["a", "b"]) });
    expect(s.segments.map((g) => g.startPage)).toEqual([1, 6]);
    expect(mergeSegments([seg(6, 10, ["a", "b"]), seg(6, 10, ["a", "b"])]).blocks.length).toBe(4); // buildPages가 중복 제거
  });
  test("q_fr003_4 mock: no second start while loading; ignored outside ready", () => {
    const s = reduce(ready(), { type: "more-start", start: 6, end: 10 });
    expect(reduce(s, { type: "more-start", start: 11, end: 11 })).toBe(s);
    expect(reduce(INITIAL, { type: "more-start", start: 6, end: 10 })).toBe(INITIAL);
  });
});
