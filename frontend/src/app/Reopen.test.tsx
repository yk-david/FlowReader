// M: 가짜 api + 메모리 저장소로 T40(DEC-388·444·445) 다시 열기를 확인한다: 첫 구간 없이 열기, 다시 연 문서의 칩 요청 0, 늦은 응답 버림, 버전 확인 실패 때 삭제 0.
// 인수 증거 아님 — 실제 서버·Docling·IndexedDB는 e2e/test_t40_reuse.py(R)가 판정한다.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { Block, DocumentInfo, Segment } from "../api/types";
import { bookmarkKey } from "../bookmarks/bookmarks";
import { createBrowserLibrary, createMemoryStore, SEGMENT_SCHEMA_VERSION, type Library } from "../library/store";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";

const A: DocumentInfo = { documentId: "docA000000000001", fileName: "a.pdf", totalPages: 11, parserVersion: "v1" };
const B: DocumentInfo = { documentId: "docB000000000001", fileName: "b.pdf", totalPages: 11, parserVersion: "v1" };

let scrolled: Element[] = [];
beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  scrolled = [];
  Element.prototype.scrollIntoView = function () {
    scrolled.push(this);
  };
  URL.createObjectURL = vi.fn(() => "blob:test/x");
  URL.revokeObjectURL = vi.fn();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const mk = (d: DocumentInfo, s: number, e: number): Segment => {
  const blocks: Block[] = [];
  for (let p = s; p <= e; p++) blocks.push({ blockId: `${d.documentId}:p${p}:b0`, kind: "paragraph", readingOrder: p, page: p, bbox: [0, 0, 1, 1], text: `${d.fileName} 본문 ${p}쪽` });
  return { documentId: d.documentId, startPage: s, endPage: e, status: "done", cacheHit: false, noTextPages: [], blocks };
};

/** 가짜 서버. `hold`를 켜면 구간 응답을 붙잡아 두고 `held`로 보낸다. `fail`이면 구간 요청이 실패한다. `noResult`면 결과만 확인하는 되읽기에 `not_cached`로 답한다. */
function fakeServer(known: string[] = []) {
  const st = { known: new Set(known), calls: [] as string[], cachedOnly: [] as (true | undefined)[], noResult: false, hold: false, fail: null as string | null, held: [] as (() => void)[] };
  const api: Api = {
    uploadDocument: async (f) => {
      st.calls.push(`upload ${f.name}`);
      const d = f.name === "b.pdf" ? B : A;
      st.known.add(d.documentId);
      return d;
    },
    requestSegment: async (id, s, e, cachedOnly) => {
      st.calls.push(`${s}-${e}`);
      st.cachedOnly.push(cachedOnly);
      if (st.fail) throw new ApiError(st.fail);
      if (!st.known.has(id)) throw new ApiError("document_not_found");
      if (st.hold) await new Promise<void>((r) => st.held.push(r));
      if (cachedOnly && st.noResult) return { documentId: id, startPage: s, endPage: e, status: "skipped", reason: "not_cached" };
      return mk(id === B.documentId ? B : A, s, e);
    },
  };
  return { api, st };
}

/** 저장소에 문서와 구간을 바로 넣은 기기. */
async function device(saved: [DocumentInfo, number[]][]) {
  const mem = createMemoryStore();
  for (const [d, starts] of saved) {
    await mem.store.putDocument({ ...d, lastOpenedAt: "2026-12-31T00:00:00.000Z", pdf: new Blob(["%PDF"]), size: 4 });
    for (const s of starts) {
      const g = mk(d, s, Math.min(s + 4, 11));
      await mem.store.putSegment({ documentId: d.documentId, parserVersion: d.parserVersion, startPage: g.startPage, endPage: g.endPage, blocks: g.blocks, noTextPages: [], savedAt: "2026-12-31T00:00:00.000Z" }, []);
    }
  }
  const library: Library = { enabled: true, store: mem.store, fetchBlob: async () => new Blob(["x"]), parserVersion: async () => "v1", persist: async () => "denied", now: () => "2026-12-31T01:00:00.000Z" };
  return { mem, library };
}

const settle = async () => {
  for (let i = 0; i < 5; i++) await act(async () => {});
};
const click = async (el: Element) => {
  await act(async () => fireEvent.click(el));
  await settle();
};
async function mount(api: Api, library: Library) {
  render(
    <SettingsProvider>
      <AppShell api={api} library={library} />
    </SettingsProvider>,
  );
  await settle();
}
const openItem = (d: DocumentInfo) => click(screen.getAllByTestId("library-open").find((b) => b.textContent === d.fileName)!);
const chip = async (start: number) => {
  await click(screen.getByTestId("dock-segments"));
  await click(document.querySelector(`[data-testid="segment-chip"][data-start="${start}"]`)!);
};
const ids = () => [...document.querySelectorAll<HTMLElement>('[data-testid="reader-body"] [data-block-id]')].map((e) => e.dataset.blockId);
const status = () => screen.getByTestId("segment-status").textContent;

test("q_r3_reuse_1 mock: t40_c9 a document without its first segment opens the saved ones with no request, and the gap requests 1-5 once", async () => {
  const { library } = await device([[A, [6, 11]]]);
  const { api, st } = fakeServer([A.documentId]);
  await mount(api, library);
  await openItem(A);
  expect(st.calls).toEqual([]);
  expect(status()).toBe("6–11쪽 준비 완료");
  expect(ids()).toEqual([6, 7, 8, 9, 10, 11].map((p) => `${A.documentId}:p${p}:b0`));
  const gap = screen.getByTestId("segment-gap");
  expect([gap.dataset.start, gap.dataset.end, gap.dataset.state]).toEqual(["1", "5", "pending"]);
  await click(screen.getByTestId("segment-gap-load"));
  expect(st.calls).toEqual(["1-5"]);
  expect(status()).toBe("1–11쪽 준비 완료");
});

test("q_r3_reuse_1 mock: t40_c9 a document with no saved segment still uploads and converts 1-5", async () => {
  const { library } = await device([[A, []]]);
  const { api, st } = fakeServer();
  await mount(api, library);
  await openItem(A);
  expect(st.calls).toEqual(["upload a.pdf", "1-5"]);
});

test("q_r3_store_1 mock: t40_c1 segments of another schema version are not used", async () => {
  const { library, mem } = await device([[A, [1, 6]]]);
  for (const [k, g] of mem.segs) if (g.startPage === 1) mem.segs.set(k, { ...g, schemaVersion: SEGMENT_SCHEMA_VERSION + 1 });
  const { api, st } = fakeServer();
  await mount(api, library);
  await openItem(A);
  expect(status()).toBe("6–10쪽 준비 완료");
  expect(st.calls).toEqual([]);
  expect(mem.segs.size).toBe(2);
});

test("q_r3_reuse_1 mock: t40_c13 ready chips of a reopened document send nothing while the server has the document but no result, segments fetched afterwards still ask", async () => {
  const { library } = await device([[A, [1, 6]]]);
  const { api, st } = fakeServer([A.documentId]);
  await mount(api, library);
  await openItem(A);
  for (const s of [6, 1]) {
    scrolled = [];
    await chip(s);
    expect(scrolled.map((e) => (e as HTMLElement).dataset.page)).toEqual([String(s)]);
  }
  expect(st.calls).toEqual([]);
  expect(ids().length).toBe(10);
  await chip(11);
  await chip(11); // 다시 연 뒤 새로 받은 구간은 현행대로 서버에 묻는다
  expect(st.calls).toEqual(["11-11", "11-11"]);
  expect(new Set(ids()).size).toBe(11);
  expect(ids().length).toBe(11);
});

test("q_r3_reuse_1 mock: t40_c13d after a new segment fails, ready chips send nothing and clear the failure; retry asks only for the failed one", async () => {
  const { library } = await device([[A, [1, 6]]]);
  const { api, st } = fakeServer([A.documentId]);
  await mount(api, library);
  await openItem(A);
  st.fail = "parse_failed";
  await chip(11);
  expect(screen.getByTestId("segment-more-error")).toBeTruthy();
  for (const s of [1, 6]) {
    await chip(s);
    expect(screen.queryByTestId("segment-more-error")).toBeNull();
    expect(screen.queryByTestId("segment-retry")).toBeNull(); // 불러온 구간은 요청하지 않으므로 실패도 "다시 시도"도 생기지 않는다
  }
  expect(st.calls).toEqual(["11-11"]);
  await chip(11);
  await click(screen.getByTestId("segment-retry"));
  expect(st.calls).toEqual(["11-11", "11-11", "11-11"]);
  expect(status()).toBe("1–10쪽 준비 완료");
});

test("q_fr003_3 mock: t40_c13c a document opened from a file still asks the server when its ready chip is pressed", async () => {
  const { library } = await device([]);
  const { api, st } = fakeServer();
  await mount(api, library);
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "a.pdf", { type: "application/pdf" })] } }));
  await settle();
  await chip(1);
  expect(st.calls).toEqual(["upload a.pdf", "1-5", "1-5"]);
});

test("q_r3_store_1 mock: t40_c7 two taps send one request, and a late response after opening another document or the same one again is dropped", async () => {
  const { library, mem } = await device([
    [A, [1]],
    [B, [1]],
  ]);
  const { api, st } = fakeServer([A.documentId, B.documentId]);
  await mount(api, library);
  st.hold = true;
  for (const target of [B, A]) {
    st.calls.length = 0;
    await openItem(A);
    const next = screen.getByTestId("next-segment");
    await act(async () => {
      next.click();
      next.click();
    });
    expect(st.calls).toEqual(["6-10"]);
    await click(screen.getByTestId("reader-back"));
    await openItem(target);
    const shown = ids();
    await act(async () => st.held.pop()!());
    await settle();
    expect(ids()).toEqual(shown);
    expect(shown.every((i) => i!.startsWith(target.documentId))).toBe(true);
    expect(status()).toBe("1–5쪽 준비 완료");
    expect([...mem.segs.values()].map((g) => [g.documentId, g.startPage])).toEqual([
      [A.documentId, 1],
      [B.documentId, 1],
    ]);
    await click(screen.getByTestId("reader-back"));
  }
});

test("q_fr003_3 mock: t40_c17 a segment fetched after reopening asks for the saved result only and keeps the screen when the server has none", async () => {
  const { library } = await device([[A, [1]]]);
  const { api, st } = fakeServer([A.documentId]);
  await mount(api, library);
  await openItem(A);
  await click(screen.getByTestId("next-segment"));
  const before = ids();
  st.noResult = true; // 서버가 문서를 잊은 뒤 다른 기기가 같은 파일을 올림
  scrolled = [];
  await chip(6);
  expect(st.calls).toEqual(["6-10", "6-10"]);
  expect(st.cachedOnly).toEqual([undefined, true]);
  expect(scrolled.map((e) => (e as HTMLElement).dataset.page)).toEqual(["6"]);
  expect(ids()).toEqual(before);
  expect(status()).toBe("1–10쪽 준비 완료");
  expect(screen.queryByTestId("segment-more-error")).toBeNull();
  await chip(1); // 저장소가 불러온 구간은 묻지 않는다(DEC-445)
  expect(st.calls.length).toBe(2);
});

test("q_r3_store_1 mock: t40_c19 a late response of the previous document is dropped while the new document is itself waiting for the same range", async () => {
  const { library, mem } = await device([
    [A, [1]],
    [B, [1]],
  ]);
  const { api, st } = fakeServer([A.documentId, B.documentId]);
  await mount(api, library);
  st.hold = true;
  await openItem(A);
  await click(screen.getByTestId("next-segment"));
  await click(screen.getByTestId("reader-back"));
  await openItem(B);
  await click(screen.getByTestId("next-segment"));
  expect(st.calls).toEqual(["6-10", "6-10"]);
  const sixes = () => [...mem.segs.values()].filter((g) => g.startPage === 6).map((g) => [g.documentId, g.blocks[0].blockId]);
  await act(async () => st.held.shift()!()); // A의 응답
  await settle();
  expect(ids()).toEqual([1, 2, 3, 4, 5].map((p) => `${B.documentId}:p${p}:b0`));
  expect(screen.getByTestId("segment-more-status")).toBeTruthy(); // B는 아직 기다리는 중
  expect(sixes()).toEqual([]);
  await act(async () => st.held.shift()!());
  await settle();
  expect(ids()).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((p) => `${B.documentId}:p${p}:b0`));
  expect(sixes()).toEqual([[B.documentId, `${B.documentId}:p6:b0`]]);
});

test("q_r3_store_1 mock: t40_c19 only figures of the loaded segments become Blob URLs when an unused segment's figures are still stored", async () => {
  const { library, mem } = await device([[A, []]]);
  const blobs = new Map<number, Blob>();
  for (const s of [1, 6]) {
    const g = mk(A, s, s + 4);
    g.blocks.push({ blockId: `${A.documentId}:p${s}:b1`, kind: "figure", readingOrder: 99, page: s, bbox: [0, 0, 1, 1], assetId: `p${s}f0` });
    blobs.set(s, new Blob([`figure ${s}`], { type: "image/png" }));
    await mem.store.putSegment({ documentId: A.documentId, parserVersion: "v1", startPage: s, endPage: s + 4, blocks: g.blocks, noTextPages: [], savedAt: "2026-12-31T00:00:00.000Z" }, [{ assetId: `p${s}f0`, blob: blobs.get(s)! }]);
  }
  for (const [k, g] of mem.segs) if (g.startPage === 1) mem.segs.set(k, { ...g, schemaVersion: SEGMENT_SCHEMA_VERSION + 1 });
  await mount(fakeServer().api, library);
  await openItem(A);
  expect(status()).toBe("6–10쪽 준비 완료");
  const made = vi.mocked(URL.createObjectURL).mock.calls.map((c) => c[0]);
  expect(made.length).toBe(1);
  expect(made[0]).toBe(blobs.get(6));
});

test("q_fr004_2 mock: t40_c4 bookmarks of a reopened document without its first segment go to the paragraph, or to the page when the block is gone", async () => {
  const at = "2026-12-31T00:00:00.000Z";
  localStorage.setItem(
    bookmarkKey(A.documentId),
    JSON.stringify([
      { documentId: A.documentId, page: 7, blockId: `${A.documentId}:p7:b0`, textPreview: "칠", createdAt: at },
      { documentId: A.documentId, page: 8, blockId: `${A.documentId}:p8:gone`, textPreview: "팔", createdAt: at },
    ]),
  );
  const { library } = await device([[A, [6, 11]]]);
  const { api, st } = fakeServer();
  await mount(api, library);
  await openItem(A);
  const go = async (page: number) => {
    scrolled = [];
    await click(screen.getByTestId("bookmark-toggle"));
    await click(document.querySelector(`[data-testid="bookmark-item"][data-page="${page}"] [data-testid="bookmark-go"]`)!);
    return scrolled.map((e) => [(e as HTMLElement).dataset.blockId, (e as HTMLElement).dataset.page]);
  };
  expect(await go(7)).toEqual([[`${A.documentId}:p7:b0`, "7"]]);
  expect(await go(8)).toEqual([[undefined, "8"]]);
  expect(st.calls).toEqual([]);
});

test.each([
  ["network error", () => Promise.reject(new TypeError("Failed to fetch"))],
  ["401", async () => new Response("{}", { status: 401 })],
  ["500", async () => new Response("x", { status: 500 })],
  ["200 without a version", async () => new Response("{}", { status: 200 })],
  ["200 that is not JSON", async () => new Response("<html>", { status: 200 })],
])("q_r3_store_1 mock: t40_c3 /api/health %s deletes nothing and the saved document still opens", async (_how, health) => {
  const { library, mem } = await device([[{ ...A, parserVersion: "old" }, [1, 6]]]);
  vi.stubGlobal("fetch", health);
  const browserVersion = createBrowserLibrary({} as IDBFactory).parserVersion; // 앱이 실제로 쓰는 `/api/health` 확인 함수
  const { api, st } = fakeServer();
  await mount(api, { ...library, parserVersion: browserVersion });
  expect([mem.docs.size, mem.segs.size]).toEqual([1, 2]);
  await openItem(A);
  expect(status()).toBe("1–10쪽 준비 완료");
  expect(st.calls).toEqual([]);
});
