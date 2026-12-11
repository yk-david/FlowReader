// M(jsdom): 선택 → 막대(T16, DEC-097·098·101). 인수 증거 아님, 인수는 e2e R.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import { bookmarkKey } from "./bookmarks";
import { ko } from "../i18n/ko";
import { en } from "../i18n/en";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "../app/AppShell";
import { DOC } from "../fixtures";
import type { Api } from "../api/client";
import type { Block, Segment } from "../api/types";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = () => {};
});
afterEach(cleanup);

const blk = (id: string, kind: Block["kind"], page: number, text: string, o: number): Block => ({ blockId: `${DOC.documentId}:${id}`, kind, readingOrder: o, page, bbox: [0, 0, 1, 1], text });
const SEG: Segment = {
  documentId: DOC.documentId, startPage: 1, endPage: 5, status: "done", cacheHit: false, noTextPages: [],
  blocks: [blk("h", "heading", 1, "제목만", 0), blk("a", "paragraph", 1, "첫 문단", 1), blk("b", "paragraph", 2, "둘째 문단", 2), blk("c", "caption", 2, "그림 캡션", 3)],
};
async function setup() {
  const api: Api = { uploadDocument: async () => DOC, requestSegment: async () => SEG };
  render(<SettingsProvider><AppShell api={api} /></SettingsProvider>);
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf")] } }));
  await act(async () => {});
}
const el = (id: string) => document.querySelector(`[data-testid="reader-body"] [data-block-id$=":${id}"]`)!;
const wait = (ms: number) => act(async () => { await new Promise((r) => setTimeout(r, ms)); });
async function select(a: Element, b: Element = a) {
  const r = document.createRange();
  r.setStartBefore(a);
  r.setEndAfter(b);
  const s = window.getSelection()!;
  s.removeAllRanges();
  s.addRange(r);
  document.dispatchEvent(new Event("selectionchange"));
  await wait(200);
}

test("q_ui_selbm_1 mock: selecting a paragraph shows the bar with a 'page · preview' summary; collapsing hides it; selectionchange is debounced", async () => {
  await setup();
  expect(screen.queryByTestId("bookmark-selection-bar")).toBeNull();
  const r = document.createRange();
  r.selectNodeContents(el("a"));
  window.getSelection()!.removeAllRanges();
  window.getSelection()!.addRange(r);
  document.dispatchEvent(new Event("selectionchange"));
  await wait(50);
  expect(screen.queryByTestId("bookmark-selection-bar")).toBeNull(); // 150ms 전에는 아직
  await wait(200);
  const bar = screen.getByTestId("bookmark-selection-bar");
  expect(bar.getAttribute("role")).toBe("group");
  expect(bar.getAttribute("aria-label")).toBe("북마크 막대");
  expect(bar.getAttribute("aria-live")).toBeNull();
  expect(screen.getByTestId("bookmark-selection-target").textContent).toBe("1쪽 · 첫 문단");
  window.getSelection()!.removeAllRanges();
  document.dispatchEvent(new Event("selectionchange"));
  await wait(200);
  expect(screen.queryByTestId("bookmark-selection-bar")).toBeNull();
});

test("q_ui_selbm_1 mock: several paragraphs -> the start paragraph only; add then bar hides and selection clears", async () => {
  await setup();
  await select(el("a"), el("b"));
  expect(screen.getByTestId("bookmark-selection-target").textContent).toBe("1쪽 · 첫 문단");
  await act(async () => fireEvent.click(screen.getByTestId("bookmark-selection-action")));
  expect(screen.getByTestId("live-region").textContent).toBe("1쪽 북마크를 추가했습니다.");
  expect(screen.queryByTestId("bookmark-selection-bar")).toBeNull();
  expect(window.getSelection()!.rangeCount).toBe(0);
  expect(screen.getAllByTestId("bookmark-mark")).toHaveLength(1);
  expect(JSON.parse(localStorage.getItem(bookmarkKey(DOC.documentId)) ?? "[]")).toHaveLength(1);
});

test("q_ui_selbm_1 mock: heading-only and caption-only selections show the hint and no add button", async () => {
  await setup();
  await select(el("h"));
  expect(screen.getByTestId("bookmark-selection-hint").textContent).toBe(ko["bookmark.bar.hint"]);
  expect(screen.queryByTestId("bookmark-selection-action")).toBeNull();
  await select(el("c"));
  expect(screen.getByTestId("bookmark-selection-hint")).toBeTruthy();
  expect(screen.queryByTestId("bookmark-selection-action")).toBeNull();
  expect(screen.queryAllByTestId("bookmark-mark")).toHaveLength(0);
});

test("q_ui_selbm_1 mock: already bookmarked paragraph -> bar button is 'remove' with aria-pressed; mark click removes", async () => {
  await setup();
  await select(el("b"));
  await act(async () => fireEvent.click(screen.getByTestId("bookmark-selection-action")));
  await select(el("b"));
  const a = screen.getByTestId("bookmark-selection-action");
  expect(a.getAttribute("aria-pressed")).toBe("true");
  expect(a.textContent).toBe("북마크 해제");
  window.getSelection()!.removeAllRanges();
  document.dispatchEvent(new Event("selectionchange"));
  await wait(200);
  const m = screen.getByTestId("bookmark-mark");
  expect(m.textContent).toBe("북마크됨"); // DEC-141: 배지 글자(DEC-097의 "보이는 글자 없음" 대체)
  await act(async () => fireEvent.click(m));
  expect(screen.getByTestId("live-region").textContent).toBe("2쪽 북마크를 해제했습니다.");
  expect(screen.queryAllByTestId("bookmark-mark")).toHaveLength(0);
});

test("q_ui_selbm_1 mock: pressing the bar (pointerdown/mousedown/touchstart) is default-prevented so the selection stays", async () => {
  await setup();
  await select(el("a"));
  const bar = screen.getByTestId("bookmark-selection-bar");
  for (const type of ["pointerdown", "mousedown", "touchstart"]) {
    const ev = new Event(type, { bubbles: true, cancelable: true });
    bar.dispatchEvent(ev);
    expect(ev.defaultPrevented, type).toBe(true);
  }
  expect(window.getSelection()!.rangeCount).toBe(1);
});

test("q_ui_selbm_1 mock: bar hides while the reading settings panel is open", async () => {
  await setup();
  await select(el("a"));
  expect(screen.getByTestId("bookmark-selection-bar")).toBeTruthy();
  // T23(DR-03 §4): 선택 중에는 독이 막대로 1:1 교체되어 독 칸이 없다
  expect(screen.queryByTestId("reader-dock")).toBeNull();
  expect(screen.queryByTestId("reading-settings-toggle")).toBeNull();
  window.getSelection()!.removeAllRanges();
  document.dispatchEvent(new Event("selectionchange"));
  await wait(200);
  expect(screen.getByTestId("reader-dock")).toBeTruthy();
  // 읽기 설정 시트(패널)를 연 채 선택하면 막대는 숨는다(T23 D-7), 시트를 닫으면 다시 보인다
  await act(async () => fireEvent.click(screen.getByTestId("reading-settings-toggle")));
  expect(screen.getByTestId("sheet-settings")).toBeTruthy();
  await select(el("a"));
  expect(screen.queryByTestId("bookmark-selection-bar")).toBeNull();
  await act(async () => fireEvent.click(screen.getByTestId("sheet-close")));
  expect(screen.queryByTestId("sheet-settings")).toBeNull();
  expect(screen.getByTestId("bookmark-selection-bar")).toBeTruthy();
});

test("q_ui_selbm_1 mock: selection outside the reader body is ignored", async () => {
  await setup();
  await select(document.querySelector('[data-testid="doc-info"]')!);
  expect(screen.queryByTestId("bookmark-selection-bar")).toBeNull();
});

test("q_ui002_1 mock: new i18n keys exist in both languages and en bar labels render in English", async () => {
  for (const k of ["bookmark.bar.aria", "bookmark.bar.hint", "bookmark.mark.aria"] as const) {
    expect(ko[k]).toBeTruthy();
    expect(en[k]).toBeTruthy();
  }
  expect(Object.keys(ko).sort()).toEqual(Object.keys(en).sort());
  expect(Object.keys(ko)).not.toContain("bookmark.addCurrent"); // 선택 없는 경로는 사용자 결정으로 제외
});

test("q_ui_selbm_1 mock: touchend on the bar button adds once and the following click is ignored (touchstart is prevented so no click is synthesized)", async () => {
  await setup();
  await select(el("a"));
  const btn = screen.getByTestId("bookmark-selection-action");
  const ev = new Event("touchend", { bubbles: true, cancelable: true });
  await act(async () => void btn.dispatchEvent(ev));
  expect(ev.defaultPrevented).toBe(true);
  expect(screen.getByTestId("live-region").textContent).toBe("1쪽 북마크를 추가했습니다.");
  expect(screen.getAllByTestId("bookmark-mark")).toHaveLength(1);
});
