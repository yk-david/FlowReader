// M: 가짜 api로 북마크 추가·해제·목록·이동·미준비 구간 요청을 확인한다(인수 증거 아님, 인수는 e2e R).
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { menuItem } from "../settings/menuTestUtils";
import { afterEach, beforeEach, expect, test } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { Block, Segment } from "../api/types";
import { bookmarkKey } from "../bookmarks/bookmarks";
import { DOC } from "../fixtures";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = () => {};
});
afterEach(cleanup);

const id = (p: number) => `${DOC.documentId}:p${p}:b0`;
const mk = (s: number, e: number): Segment => {
  const blocks: Block[] = [];
  for (let p = s; p <= e; p++) blocks.push({ blockId: id(p), kind: "paragraph", readingOrder: p - s, page: p, bbox: [0, 0, 1, 1], text: `${p}쪽 문단` });
  blocks.push({ blockId: `${DOC.documentId}:p${s}:b1`, kind: "heading", readingOrder: 99, page: s, bbox: [0, 0, 1, 1], text: `제목 ${s}` });
  return { documentId: DOC.documentId, startPage: s, endPage: e, status: "done", cacheHit: false, noTextPages: [], blocks };
};

async function setup(opts: { fail?: boolean; reopen?: boolean } = {}) {
  const calls: string[] = [];
  const api: Api = {
    uploadDocument: async () => DOC,
    requestSegment: async (_i, s, e) => {
      calls.push(`${s}-${e}`);
      if (opts.fail) throw new ApiError("parse_failed");
      return mk(s, e);
    },
  };
  render(
    <SettingsProvider>
      <AppShell api={api} />
    </SettingsProvider>,
  );
  const pick = async () => {
    await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf", { type: "application/pdf" })] } }));
    await act(async () => {});
  };
  await pick();
  return { calls, pick };
}
const click = async (el: HTMLElement) => act(async () => fireEvent.click(el));
// T16(DEC-097): 문단 버튼 대신 문단을 선택하면 뜨는 막대의 버튼을 쓴다. 선택은 Range로 만들고 selectionchange 디바운스(150ms)를 기다린다.
const selectNode = async (el: Element) => {
  const r = document.createRange();
  r.selectNodeContents(el);
  const s = window.getSelection()!;
  s.removeAllRanges();
  s.addRange(r);
  document.dispatchEvent(new Event("selectionchange"));
  await act(async () => {
    await new Promise((res) => setTimeout(res, 200));
  });
};
const para = (p: number) => document.querySelector(`[data-testid="reader-body"] p[data-block-id="${id(p)}"]`)!;
const selectP = (p: number) => selectNode(para(p));
const action = () => screen.getByTestId("bookmark-selection-action");
const toggleFor = async (p: number) => {
  await selectP(p);
  await click(action());
};
const markFor = (p: number) => document.querySelector<HTMLElement>(`[data-testid="bookmark-mark"][data-for-block="${id(p)}"]`);
const live = () => screen.getByTestId("live-region").textContent;
const stored = () => JSON.parse(localStorage.getItem(bookmarkKey(DOC.documentId)) ?? "[]");
// T23(DR-03 §4): 목록은 하단 독 북마크 칸(`bookmark-toggle`)으로 여는 시트 안에 있다. 선택 중에는 독이 선택 막대로 교체되고
// 시트가 열려 있으면 막대가 숨으므로(D-7), 선택을 풀고 목록을 열고, 막대를 쓰기 전에는 시트를 닫는다.
const openList = async () => {
  await click(screen.getByTestId("bookmark-toggle"));
  expect(screen.getByTestId("sheet-bookmarks")).toBeTruthy();
};
const closeList = async () => click(screen.getByTestId("sheet-close"));
const unselect = async () => {
  window.getSelection()!.removeAllRanges();
  document.dispatchEvent(new Event("selectionchange"));
  await act(async () => {
    await new Promise((res) => setTimeout(res, 200));
  });
};
const count = () => screen.getByTestId("dock-bookmarks-count").textContent; // 독 북마크 칸의 개수 글자(구 `bookmark.list`)

test("q_fr004_1 mock: only paragraphs get a bookmark button; add twice shows one list item; remove clears it", async () => {
  await setup();
  expect(document.querySelectorAll('[data-testid="bookmark-toggle-block"]').length).toBe(0); // 문단마다 버튼 0(T16)
  for (let p = 1; p <= 5; p++) {
    await selectP(p); // 북마크 가능한 문단 5개(제목 제외) 모두 선택 시 막대 대상이 된다
    expect(screen.getByTestId("bookmark-selection-target").textContent).toBe(`${p}쪽 · ${p}쪽 문단`);
    expect(action().getAttribute("aria-pressed")).toBe("false");
  }
  await selectNode(document.querySelector('[data-testid="reader-body"] h3')!); // 제목은 대상이 아님
  expect(screen.queryByTestId("bookmark-selection-action")).toBeNull();
  await toggleFor(4);
  await selectP(4);
  expect(action().getAttribute("aria-pressed")).toBe("true");
  expect(action().textContent).toBe("북마크 해제"); // 색이 아니라 글자
  expect(live()).toBe("4쪽 북마크를 추가했습니다.");
  await unselect();
  await openList();
  expect(screen.getAllByTestId("bookmark-item")).toHaveLength(1);
  expect(screen.getByTestId("bookmark-go").textContent).toBe("4쪽 · 4쪽 문단");
  expect(count()).toBe("북마크 1");
  await closeList();
  await selectP(4);
  await click(action()); // 같은 문단을 다시 선택하면 해제 버튼이라 두 건이 되지 않는다
  await openList();
  expect(screen.queryAllByTestId("bookmark-item")).toHaveLength(0);
  expect(screen.getByTestId("bookmark-empty").textContent).toBe("저장한 북마크가 없습니다.");
  expect(live()).toBe("4쪽 북마크를 해제했습니다.");
  expect(stored()).toEqual([]);
});

test("q_fr004_1 mock: remove from the list", async () => {
  await setup();
  await toggleFor(2);
  await toggleFor(4);
  await openList();
  expect(screen.getAllByTestId("bookmark-item").map((e) => e.dataset.page)).toEqual(["2", "4"]);
  await click(screen.getAllByTestId("bookmark-item-remove")[0]);
  expect(screen.getAllByTestId("bookmark-item").map((e) => e.dataset.page)).toEqual(["4"]);
  await closeList();
  await selectP(2);
  expect(action().getAttribute("aria-pressed")).toBe("false");
  expect(markFor(2)).toBeNull();
  expect(stored().map((b: { page: number }) => b.page)).toEqual([4]);
});

test("q_fr004_2 mock: after reopening the same document the list is restored; stored by blockId, independent of font settings", async () => {
  const first = await setup();
  await toggleFor(4);
  expect(first.calls).toEqual(["1-5"]); // 추가에는 변환 요청이 없다
  cleanup();
  const second = await setup(); // 같은 documentId로 다시 열기
  await openList();
  expect(screen.getAllByTestId("bookmark-item")).toHaveLength(1);
  expect(screen.getAllByTestId("bookmark-item")[0].dataset.blockId).toBe(id(4));
  await closeList();
  await selectP(4);
  expect(action().getAttribute("aria-pressed")).toBe("true");
  expect(markFor(4)).not.toBeNull();
  expect(second.calls).toEqual(["1-5"]); // 목록 열기도 요청 0
});

test("q_fr004_2 mock: another document's list does not show these bookmarks", async () => {
  localStorage.setItem(bookmarkKey("otherdoc"), JSON.stringify([{ documentId: "otherdoc", page: 2, blockId: "otherdoc:p2:b0", textPreview: "x", createdAt: "t" }]));
  await setup();
  await openList();
  expect(screen.queryAllByTestId("bookmark-item")).toHaveLength(0);
});

test("q_fr004_3 mock: selecting a ready-segment bookmark sends no request; unready bookmark requests only its 5-page slot", async () => {
  const { calls } = await setup();
  await toggleFor(4);
  localStorage.setItem(
    bookmarkKey(DOC.documentId),
    JSON.stringify([...stored(), { documentId: DOC.documentId, page: 8, blockId: id(8), textPreview: "8쪽 문단", createdAt: "t" }]),
  );
  cleanup();
  const s2 = await setup(); // 새 세션: 1-5만 준비
  await openList();
  expect(screen.getAllByTestId("bookmark-item").map((e) => e.dataset.page)).toEqual(["4", "8"]);
  await click(screen.getAllByTestId("bookmark-go")[0]); // 4쪽: 준비됨
  expect(s2.calls).toEqual(["1-5"]);
  expect(live()).toBe("4쪽 북마크로 이동했습니다.");
  expect(screen.queryByTestId("sheet-bookmarks")).toBeNull(); // 이동하면 시트가 닫힌다(T23)
  await openList();
  await click(screen.getAllByTestId("bookmark-go")[1]); // 8쪽: 6-10쪽만 요청
  expect(s2.calls).toEqual(["1-5", "6-10"]);
  expect(document.querySelectorAll(`[data-testid="reader-body"] [data-block-id="${id(8)}"]`).length).toBe(1);
  expect(within(screen.getByTestId("segment-panel")).getByTestId("segment-status").textContent).toBe("1–10쪽 준비 완료");
  expect(calls).toEqual(["1-5"]);
});

test("q_fr004_3 mock (DEC-030 ①): bookmark on page 11 requests [11] only and leaves 6-10 pending", async () => {
  localStorage.setItem(bookmarkKey(DOC.documentId), JSON.stringify([{ documentId: DOC.documentId, page: 11, blockId: id(11), textPreview: "11쪽 문단", createdAt: "t" }]));
  const { calls } = await setup();
  await openList();
  await click(screen.getByTestId("bookmark-go"));
  expect(calls).toEqual(["1-5", "11-11"]);
  expect(screen.getByTestId("segment-status").textContent).toBe("1–5쪽 준비 완료, 11쪽 준비 완료"); // DEC-215: 준비 범위 + 총 11쪽 + 남은 5쪽으로 대기 = 6–10쪽
  expect(screen.getByTestId("segment-pending").textContent).toBe("남은 5쪽은 필요할 때 준비");
});

test("q_fr004_3 mock: failed request keeps the bookmark, shows failure and does not move", async () => {
  localStorage.setItem(bookmarkKey(DOC.documentId), JSON.stringify([{ documentId: DOC.documentId, page: 8, blockId: id(8), textPreview: "8쪽 문단", createdAt: "t" }]));
  let n = 0;
  const api: Api = {
    uploadDocument: async () => DOC,
    requestSegment: async (_i, s, e) => {
      if (++n > 1) throw new ApiError("parse_failed");
      return mk(s, e);
    },
  };
  render(<SettingsProvider><AppShell api={api} /></SettingsProvider>);
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf")] } }));
  await act(async () => {});
  await openList();
  await click(screen.getByTestId("bookmark-go"));
  expect(screen.getByTestId("segment-more-error").textContent).toContain("6–10쪽 준비 실패");
  expect(screen.getAllByTestId("bookmark-item")).toHaveLength(1);
  expect(stored()).toHaveLength(1);
});

test("q_fr004_1 mock: unsaveable storage keeps in-memory bookmark and says so in text", async () => {
  await setup();
  const orig = Storage.prototype.setItem;
  Storage.prototype.setItem = () => {
    throw new Error("quota");
  };
  try {
    await toggleFor(4);
    await openList();
    expect(screen.getAllByTestId("bookmark-item")).toHaveLength(1);
    expect(screen.getByTestId("bookmark-save-error").textContent).toContain("저장하지 못했습니다");
  } finally {
    Storage.prototype.setItem = orig;
  }
});

test("q_ui002_1 mock: English bookmark texts and live region", async () => {
  await setup();
  await act(async () => fireEvent.click(menuItem("English")));
  await selectP(4);
  expect(action().textContent).toBe("Add bookmark");
  await click(action());
  expect(live()).toBe("Bookmark added on page 4.");
  await selectP(4);
  expect(action().textContent).toBe("Remove bookmark");
  expect(markFor(4)!.getAttribute("aria-label")).toBe("Bookmarked: 4쪽 문단 (press to remove)");
  await unselect();
  expect(count()).toBe("Bookmarks 1");
});
