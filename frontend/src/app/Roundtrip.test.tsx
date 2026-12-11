// M: 가짜 api·가짜 PDF 엔진. 왕복 중 구간 상태가 유지되고 서버 요청이 늘지 않는지(인수 증거 아님, 인수는 e2e R).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { menuItem } from "../settings/menuTestUtils";
import { afterEach, beforeEach, expect, test } from "vitest";
import type { Api } from "../api/client";
import { DOC, segmentFixture } from "../fixtures";
import type { PdfEngine } from "../original/engine";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";

let scrolled: { id: string | null; page: string | null }[] = [];
beforeEach(() => {
  localStorage.clear();
  scrolled = [];
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  Element.prototype.scrollIntoView = function (this: Element) {
    scrolled.push({ id: this.getAttribute("data-block-id"), page: this.getAttribute("data-page") });
  };
});
afterEach(cleanup);

const engine: PdfEngine = {
  async load() {
    return { numPages: 11, render: (page, _c, w) => ({ done: Promise.resolve({ page, cssWidth: w, cssHeight: w }), cancel() {} }), destroy() {} };
  },
};

async function openReader() {
  const calls: string[] = [];
  const api: Api = {
    uploadDocument: async () => (calls.push("upload"), DOC),
    requestSegment: async (_i, s, e) => (calls.push(`segment ${s}-${e}`), segmentFixture()),
  };
  render(
    <SettingsProvider>
      <AppShell api={api} pdf={engine} />
    </SettingsProvider>,
  );
  await act(async () => {
    fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "sample.pdf", { type: "application/pdf" })] } });
  });
  await act(async () => {});
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  return calls;
}
const flush = () => act(async () => {});

test("q_fr001_2 mock: figure source opens the figure's page; back returns to the same figure with no new requests", async () => {
  const calls = await openReader();
  const before = [...calls];
  const btn = screen.getByRole("button", { name: "그림 출처 · 원본 2쪽 보기" });
  expect(btn.getAttribute("data-for-block")).toBe("d:p2:b0");
  fireEvent.click(btn);
  await flush();
  expect(screen.getByTestId("screen-original")).toBeTruthy();
  expect(screen.getByTestId("original-page").textContent).toBe("원본 2쪽 (총 11쪽)");
  expect(screen.getByTestId("original-canvas").getAttribute("data-rendered-page")).toBe("2");
  fireEvent.click(screen.getByTestId("back-to-reader"));
  await flush();
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  expect(scrolled).toEqual([{ id: "d:p2:b0", page: "2" }]);
  expect(screen.getByTestId("segment-status").textContent).toBe("1–5쪽 준비 완료"); // 구간 상태 유지
  expect(calls).toEqual(before); // 서버 요청 증가 0
  expect(calls).toEqual(["upload", "segment 1-5"]);
});

test("q_fr002_4 mock: page-head, figure and no-text-page entries exist (no paragraph/heading/caption buttons) and each opens its own page", async () => {
  await openReader();
  const labelled = screen.getAllByTestId("open-original");
  const byKind = (k: string) => labelled.filter((b) => b.getAttribute("data-entry-kind") === k);
  expect(byKind("page").length).toBe(3); // 텍스트층 있는 쪽 1·2·4쪽(3쪽은 noText) 각 1개 (T15, DEC-091)
  expect(byKind("page").map((b) => b.getAttribute("data-page"))).toEqual(["1", "2", "4"]);
  for (const k of ["paragraph", "heading", "caption"]) expect(byKind(k).length).toBe(0);
  expect(byKind("figure").length).toBe(1);
  expect(byKind("no-text").length).toBe(1); // noTextPages=[3]
  fireEvent.click(byKind("page").find((b) => b.getAttribute("data-page") === "4")!);
  await flush();
  expect(screen.getByTestId("original-page").textContent).toBe("원본 4쪽 (총 11쪽)");
  fireEvent.click(screen.getByTestId("back-to-reader"));
  await flush();
  fireEvent.click(byKind("no-text")[0]);
  await flush();
  expect(screen.getByTestId("original-page").textContent).toBe("원본 3쪽 (총 11쪽)");
  fireEvent.click(screen.getByTestId("back-to-reader"));
  await flush();
  expect(scrolled.at(-1)).toEqual({ id: null, page: "3" }); // 쪽 구분으로 복귀
});

test("q_ui_cache_1 mock: changing language while in the original view keeps the same block and sends no requests", async () => {
  const calls = await openReader();
  fireEvent.click(screen.getByRole("button", { name: "그림 출처 · 원본 2쪽 보기" }));
  await flush();
  fireEvent.click(menuItem("English"));
  await flush();
  expect(screen.getByTestId("original-page").textContent).toBe("Original page 2 of 11");
  expect(screen.getByTestId("back-to-reader").textContent).toBe("Back to reading");
  fireEvent.click(screen.getByTestId("back-to-reader"));
  await flush();
  expect(scrolled).toEqual([{ id: "d:p2:b0", page: "2" }]);
  expect(screen.getByTestId("segment-status").textContent).toBe("Pages 1–5 ready");
  expect(calls).toEqual(["upload", "segment 1-5"]);
});

test("q_fr001_2 mock: the nav 'Original view' button opens the page of the block at the viewport top and back restores it", async () => {
  await openReader();
  // T23(DEC-140, D-2): 읽기 화면의 메뉴 진입은 세그먼트 트랙 대신 하단 독 `원본` 칸(같은 navTo("original"))
  expect(screen.queryByRole("navigation", { name: "화면 이동" })).toBeNull();
  // jsdom은 레이아웃이 없어 모든 rect.bottom이 0이다 → 상단 블록 없음 → 1쪽으로 연다
  fireEvent.click(screen.getByRole("button", { name: "원본 현재 쪽" }));
  await flush();
  expect(screen.getByTestId("original-page").textContent).toBe("원본 1쪽 (총 11쪽)");
  fireEvent.click(screen.getByRole("button", { name: "한 열 읽기" })); // 메뉴로 돌아와도 복귀 처리
  await flush();
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  expect(scrolled.length).toBe(1);
});

test("q_fr001_2 mock: opening the original before any document says no original is open", async () => {
  render(
    <SettingsProvider>
      <AppShell pdf={engine} />
    </SettingsProvider>,
  );
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  fireEvent.click(screen.getByRole("button", { name: "원본 보기" }));
  await flush();
  expect(screen.getByTestId("original-error").dataset.kind).toBe("no-file");
  fireEvent.click(screen.getByTestId("back-to-reader"));
  await flush();
  expect(screen.getByTestId("reader-empty")).toBeTruthy();
});

test("q_fr001_2 mock: paging in the original with > > then back returns to the entry page head (no reading block in jsdom); names follow the language; no new requests", async () => {
  const calls = await openReader();
  const para = screen.getAllByTestId("open-original").find((b) => b.getAttribute("data-entry-kind") === "page" && b.getAttribute("data-page") === "4")!;
  fireEvent.click(para);
  await flush();
  fireEvent.click(screen.getByTestId("page-next"));
  fireEvent.click(screen.getByTestId("page-next"));
  await flush();
  expect(screen.getByTestId("original-page").textContent).toBe("원본 6쪽 (총 11쪽)");
  expect(screen.getByRole("button", { name: "이전 쪽" })).toBe(screen.getByTestId("page-prev"));
  fireEvent.click(menuItem("English"));
  await flush();
  expect(screen.getByRole("button", { name: "Previous page" })).toBe(screen.getByTestId("page-prev"));
  expect(screen.getByRole("button", { name: "Next page" })).toBe(screen.getByTestId("page-next"));
  expect(screen.getByTestId("original-page").textContent).toBe("Original page 6 of 11");
  fireEvent.click(screen.getByTestId("back-to-reader"));
  await flush();
  expect(scrolled.at(-1)).toEqual({ id: null, page: "4" }); // 읽던 블록이 없어 쪽 구분(쪽 이동과 무관, DEC-093)
  expect(calls).toEqual(["upload", "segment 1-5"]);
});
