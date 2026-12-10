// unit(순수 로직, 가짜 저장소). 제품 인수 증거가 아니다(인수는 e2e R).
import { expect, test } from "vitest";
import { addBookmark, bookmarkKey, loadBookmarks, makePreview, removeBookmark, saveBookmarks, sortBookmarks, type Bookmark } from "./bookmarks";
import type { StorageLike } from "../settings/settings";

const mem = (): StorageLike & { data: Map<string, string> } => {
  const data = new Map<string, string>();
  return { data, getItem: (k) => data.get(k) ?? null, setItem: (k, v) => void data.set(k, v) };
};
const b = (page: number, n: number, doc = "D1") => ({ documentId: doc, page, blockId: `${doc}:p${page}:b${n}`, text: `본문 ${page}-${n}` });
const NOW = new Date("2026-12-10T00:00:00.000Z");

test("q_fr004_1 unit: add is idempotent per blockId and remove deletes it", () => {
  let l: Bookmark[] = [];
  l = addBookmark(l, b(4, 2), NOW);
  l = addBookmark(l, b(4, 2), NOW); // 두 번 눌러도 1건
  expect(l).toHaveLength(1);
  expect(l[0]).toEqual({ documentId: "D1", page: 4, blockId: "D1:p4:b2", textPreview: "본문 4-2", createdAt: "2026-12-10T00:00:00.000Z" });
  expect(removeBookmark(l, "D1:p4:b2")).toEqual([]);
});

test("q_fr004_1 unit: list order is page then in-page index, preview is whitespace-collapsed 40 chars", () => {
  let l: Bookmark[] = [];
  for (const [p, n] of [[7, 1], [4, 10], [4, 2]] as const) l = addBookmark(l, b(p, n), NOW);
  expect(l.map((x) => x.blockId)).toEqual(["D1:p4:b2", "D1:p4:b10", "D1:p7:b1"]);
  expect(sortBookmarks(l)).toEqual(l);
  expect(makePreview("  가  나\n다 " + "x".repeat(60))).toHaveLength(40);
  expect(makePreview(undefined)).toBe("");
});

test("q_fr004_2 unit: stored per document key; another document sees none; round trip restores same blockId", () => {
  const st = mem();
  expect(saveBookmarks(st, "D1", addBookmark([], b(4, 2), NOW))).toBe(true);
  expect(st.data.has(bookmarkKey("D1"))).toBe(true);
  expect(bookmarkKey("D1")).toBe("flowreader.bookmarks.D1");
  expect(loadBookmarks(st, "D2")).toEqual([]); // 다른 PDF 목록에 없음
  expect(loadBookmarks(st, "D1").map((x) => x.blockId)).toEqual(["D1:p4:b2"]); // 재열기 후 같은 blockId
  // 키는 렌더링 설정(글꼴·크기·줄 간격 키)과 독립: 설정 키를 바꿔도 북마크는 그대로
  st.setItem("flowreader.fontSizePx", "24");
  st.setItem("flowreader.lineHeight", "2");
  st.setItem("flowreader.font", "serif");
  expect(loadBookmarks(st, "D1").map((x) => x.blockId)).toEqual(["D1:p4:b2"]);
});

test("q_fr004_2 unit: broken stored values are dropped item by item, never throw", () => {
  const st = mem();
  st.data.set(bookmarkKey("D1"), "{not json");
  expect(loadBookmarks(st, "D1")).toEqual([]);
  st.data.set(bookmarkKey("D1"), JSON.stringify({ a: 1 }));
  expect(loadBookmarks(st, "D1")).toEqual([]);
  const ok = { documentId: "D1", page: 2, blockId: "D1:p2:b0", textPreview: "x", createdAt: "t" };
  st.data.set(bookmarkKey("D1"), JSON.stringify([ok, ok, { ...ok, page: "2" }, { ...ok, documentId: "D2", blockId: "z" }, null, 3]));
  expect(loadBookmarks(st, "D1")).toEqual([ok]); // 중복·타입 오류·다른 문서 항목 제거
});

test("q_fr004_1 unit: storage failures fall back (save returns false, load returns empty)", () => {
  const bad: StorageLike = {
    getItem() {
      throw new Error("denied");
    },
    setItem() {
      throw new Error("quota");
    },
  };
  expect(saveBookmarks(bad, "D1", [])).toBe(false);
  expect(saveBookmarks(null, "D1", [])).toBe(false);
  expect(loadBookmarks(bad, "D1")).toEqual([]);
  expect(loadBookmarks(null, "D1")).toEqual([]);
});
