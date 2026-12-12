// M: 가짜 api + 메모리 저장소(같은 인터페이스)로 T26 저장·목록·목록에서 열기·재업로드·삭제·무효화·저장 실패를 확인한다.
// 인수 증거 아님 — 실제 IndexedDB·서버·Docling은 e2e/test_t26_library.py(R)가 판정한다.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { Block, DocumentInfo, Segment } from "../api/types";
import { bookmarkKey } from "../bookmarks/bookmarks";
import { createMemoryStore, type Library } from "../library/store";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";

const DOC_A: DocumentInfo = { documentId: "docA000000000001", fileName: "a.pdf", totalPages: 11, parserVersion: "v1" };
const DOC_B: DocumentInfo = { documentId: "docB000000000001", fileName: "b.pdf", totalPages: 3, parserVersion: "v1" };

let urlN = 0;
beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = () => {};
  urlN = 0;
  URL.createObjectURL = vi.fn(() => `blob:test/${++urlN}`);
  URL.revokeObjectURL = vi.fn();
});
afterEach(cleanup);

/** 구간: 쪽마다 문단 1개, 2쪽·7쪽에 그림 1개. */
const mk = (doc: DocumentInfo, s: number, e: number): Segment => {
  const blocks: Block[] = [];
  for (let p = s; p <= e; p++) {
    blocks.push({ blockId: `${doc.documentId}:p${p}:b0`, kind: "paragraph", readingOrder: p * 10, page: p, bbox: [0, 0, 1, 1], text: `${doc.fileName} 본문 ${p}쪽` });
    if (p === 2 || p === 7) blocks.push({ blockId: `${doc.documentId}:p${p}:b1`, kind: "figure", readingOrder: p * 10 + 1, page: p, bbox: [0, 0, 1, 1], assetId: `p${p}f0` });
  }
  return { documentId: doc.documentId, startPage: s, endPage: e, status: "done", cacheHit: false, noTextPages: [], blocks };
};

/** 가짜 서버: 업로드한 문서만 안다(`known`). 파일 이름으로 문서를 고른다. */
function fakeServer() {
  const known = new Set<string>();
  const calls: string[] = [];
  const uploads: File[] = [];
  const api: Api = {
    uploadDocument: async (file) => {
      calls.push(`upload ${file.name}`);
      uploads.push(file);
      const d = file.name === "b.pdf" ? DOC_B : DOC_A;
      known.add(d.documentId);
      return d;
    },
    requestSegment: async (id, s, e) => {
      calls.push(`${s}-${e}`);
      if (!known.has(id)) throw new ApiError("document_not_found");
      const d = id === DOC_B.documentId ? DOC_B : DOC_A;
      return mk(d, s, Math.min(e, d.totalPages));
    },
  };
  return { api, calls, known, uploads };
}

function fakeLibrary(opts: { failWrites?: boolean; parserVersion?: string | null } = {}) {
  const mem = createMemoryStore({ failWrites: opts.failWrites });
  const fetched: string[] = [];
  let tick = 0;
  const persist = vi.fn(async () => "denied" as const);
  const library: Library = {
    enabled: true,
    store: mem.store,
    fetchBlob: async (url) => {
      fetched.push(url);
      return new Blob([url], { type: "image/png" });
    },
    parserVersion: async () => (opts.parserVersion === undefined ? "v1" : opts.parserVersion),
    persist,
    now: () => new Date(Date.UTC(2026, 11, 13, 3, 0, ++tick)).toISOString(), // 매번 1초씩 늦게(최근순 확인)
  };
  return { library, mem, fetched, persist };
}

const settle = async () => {
  for (let i = 0; i < 5; i++) await act(async () => {});
};
const file = (name: string, body = "%PDF-1.7 bytes") => new File([body], name, { type: "application/pdf" });
const live = () => screen.getByTestId("live-region").textContent;
const click = async (el: HTMLElement) => {
  await act(async () => fireEvent.click(el));
  await settle();
};

function mount(api: Api, library: Library) {
  render(
    <SettingsProvider>
      <AppShell api={api} library={library} />
    </SettingsProvider>,
  );
}
async function pick(f: File) {
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [f] } }));
  await settle();
}
const goOpen = async () => click(screen.getByTestId("reader-back"));
const items = () => screen.queryAllByTestId("library-item");

test("q_r2_lib_1 mock: opening saves the PDF once, each ready segment with its figure bytes, and asks persist once", async () => {
  const srv = fakeServer();
  const lib = fakeLibrary();
  mount(srv.api, lib.library);
  await settle();
  const f = file("a.pdf");
  await pick(f);
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  expect([...lib.mem.docs.values()].map((d) => [d.documentId, d.size, d.pdf === f])).toEqual([[DOC_A.documentId, f.size, true]]);
  expect([...lib.mem.segs.values()].map((g) => [g.startPage, g.endPage, g.parserVersion, g.blocks.length])).toEqual([[1, 5, "v1", 6]]);
  expect([...lib.mem.assets.values()].map((a) => a.assetId)).toEqual(["p2f0"]);
  expect(lib.fetched).toEqual([`/api/documents/${DOC_A.documentId}/assets/p2f0`]);
  expect(lib.persist).toHaveBeenCalledTimes(1);
  await click(screen.getByTestId("next-segment"));
  expect([...lib.mem.segs.values()].map((g) => g.startPage)).toEqual([1, 6]);
  expect(lib.mem.assets.size).toBe(2);
  // 같은 문서를 다시 골라도 PDF 기록은 하나, persist 재요청 0, 구간은 다시 쓰지 않는다(같은 키)
  await goOpen();
  await pick(file("a.pdf"));
  expect(lib.mem.docs.size).toBe(1);
  expect(lib.persist).toHaveBeenCalledTimes(1);
  expect(screen.queryByTestId("library-save-error")).toBeNull();
});

test("q_r2_lib_1 mock: list shows file name, total pages, ready ranges and last opened time, most recent first", async () => {
  const srv = fakeServer();
  const lib = fakeLibrary();
  mount(srv.api, lib.library);
  await settle();
  expect(screen.queryByTestId("library")).toBeNull(); // 비어 있으면 목록 카드 없음
  expect(screen.getByTestId("open-device-notice").textContent).toBe(
    "연 PDF와 변환 결과는 다시 열 수 있도록 이 기기의 브라우저에 저장됩니다. 오래 사용하지 않거나 기기 저장 공간이 부족하면 브라우저가 지울 수 있으며, 목록에서 직접 삭제할 수 있습니다.",
  );
  await pick(file("a.pdf"));
  await click(screen.getByTestId("next-segment"));
  await goOpen();
  expect(items().length).toBe(1);
  expect(screen.getByTestId("library-open").textContent).toBe("a.pdf");
  expect(screen.getByTestId("library-open").getAttribute("aria-label")).toBe("열기 · a.pdf");
  expect(screen.getByTestId("library-delete").getAttribute("aria-label")).toBe("삭제 · a.pdf");
  const meta = screen.getByTestId("library-meta").textContent!;
  expect(meta.startsWith("총 11쪽 · 준비: 1–10쪽 · 마지막으로 연 시각 ")).toBe(true);
  expect(meta).toMatch(/2026\. 12\. 13\./);
  await pick(file("b.pdf"));
  await goOpen();
  expect(items().map((e) => e.dataset.documentId)).toEqual([DOC_B.documentId, DOC_A.documentId]);
  expect(screen.getAllByTestId("library-meta")[0].textContent!.startsWith("총 3쪽 · 준비: 1–3쪽")).toBe(true);
});

test("q_r2_lib_1 mock: opening from the list shows stored segments with zero server calls and Blob URL figures", async () => {
  const lib = fakeLibrary();
  {
    const srv = fakeServer();
    mount(srv.api, lib.library);
    await settle();
    await pick(file("a.pdf"));
    await click(screen.getByTestId("next-segment"));
    cleanup();
  }
  // 새로 시작(서버도 새로: 문서를 모름)
  const srv = fakeServer();
  mount(srv.api, lib.library);
  await settle();
  await click(screen.getByTestId("library-open"));
  expect(srv.calls).toEqual([]);
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  expect(screen.getByTestId("segment-status").textContent).toBe("1–10쪽 준비 완료");
  expect(document.querySelectorAll('[data-testid="reader-body"] [data-block-id]').length).toBe(12);
  const srcs = [...document.querySelectorAll<HTMLImageElement>('[data-testid="reader-body"] img')].map((i) => i.getAttribute("src"));
  expect(srcs.length).toBe(2);
  expect(srcs.every((s) => s!.startsWith("blob:test/"))).toBe(true);
  expect(screen.queryByTestId("library-save-error")).toBeNull();
});

test("q_r2_lib_3 mock: a not-ready segment after reopening re-uploads the stored PDF once and retries the same range once", async () => {
  const lib = fakeLibrary();
  const body = "%PDF-1.7 stored bytes";
  {
    const srv = fakeServer();
    mount(srv.api, lib.library);
    await settle();
    await pick(file("a.pdf", body));
    await click(screen.getByTestId("next-segment"));
    cleanup();
  }
  const srv = fakeServer();
  mount(srv.api, lib.library);
  await settle();
  await click(screen.getByTestId("library-open"));
  await click(screen.getByTestId("next-segment"));
  expect(srv.calls).toEqual(["11-11", "upload a.pdf", "11-11"]);
  expect(srv.uploads[0].size).toBe(new Blob([body]).size);
  expect(await srv.uploads[0].text()).toBe(body);
  expect(screen.getByTestId("segment-status").textContent).toBe("1–11쪽 준비 완료");
  await settle();
  expect([...lib.mem.segs.values()].map((g) => g.startPage).sort((a, b) => a - b)).toEqual([1, 6, 11]);
});

test("q_r2_lib_2 mock: delete removes only that document's records, keeps bookmarks, announces once and shows the empty text", async () => {
  const srv = fakeServer();
  const lib = fakeLibrary();
  mount(srv.api, lib.library);
  await settle();
  await pick(file("a.pdf"));
  await goOpen();
  await pick(file("b.pdf"));
  await goOpen();
  localStorage.setItem(bookmarkKey(DOC_A.documentId), "[]");
  expect(items().map((e) => e.dataset.documentId)).toEqual([DOC_B.documentId, DOC_A.documentId]);
  const del = screen.getAllByTestId("library-delete")[1];
  expect(del.getAttribute("aria-label")).toBe("삭제 · a.pdf");
  await click(del);
  expect(items().map((e) => e.dataset.documentId)).toEqual([DOC_B.documentId]);
  expect([...lib.mem.docs.keys()]).toEqual([DOC_B.documentId]);
  expect([...lib.mem.segs.values()].every((g) => g.documentId === DOC_B.documentId)).toBe(true);
  expect([...lib.mem.assets.values()].every((g) => g.documentId === DOC_B.documentId)).toBe(true);
  expect(localStorage.getItem(bookmarkKey(DOC_A.documentId))).toBe("[]");
  expect(live()).toBe("a.pdf 저장본을 이 기기에서 삭제했습니다.");
  expect(document.querySelectorAll("[role=status]").length).toBe(1);
  await click(screen.getByTestId("library-delete"));
  expect(items().length).toBe(0);
  expect(screen.getByTestId("library-empty").textContent).toBe("아직 이 기기에 저장된 PDF가 없습니다.");
  expect(lib.mem.docs.size).toBe(0);
});

test("q_r2_lib_2 mock: start-up invalidation drops other-version segments and figures, keeps the PDF, and reopening converts 1-5 only", async () => {
  const lib = fakeLibrary();
  {
    const srv = fakeServer();
    mount(srv.api, lib.library);
    await settle();
    await pick(file("a.pdf"));
    await click(screen.getByTestId("next-segment"));
    cleanup();
  }
  const lib2: Library = { ...lib.library, parserVersion: async () => "v2" };
  const srv = fakeServer();
  mount(srv.api, lib2);
  await settle();
  expect(lib.mem.segs.size).toBe(0);
  expect(lib.mem.assets.size).toBe(0);
  expect(lib.mem.docs.size).toBe(1);
  expect(screen.getByTestId("library-meta").textContent!.includes("준비")).toBe(false);
  await click(screen.getByTestId("library-open"));
  expect(srv.calls).toEqual(["upload a.pdf", "1-5"]);
  expect(screen.getByTestId("segment-status").textContent).toBe("1–5쪽 준비 완료");
});

test("q_r2_lib_2 mock: storage write failure shows library.saveFailed once and reading and the next segment continue", async () => {
  const srv = fakeServer();
  const lib = fakeLibrary({ failWrites: true });
  mount(srv.api, lib.library);
  await settle();
  await pick(file("a.pdf"));
  expect(screen.getAllByTestId("library-save-error").map((e) => e.textContent)).toEqual(["이 기기에 저장하지 못했습니다. 지금 읽기는 계속할 수 있지만 목록에서 다시 열지 못할 수 있습니다."]);
  expect(screen.getByTestId("library-save-error").getAttribute("role")).toBeNull();
  await click(screen.getByTestId("next-segment"));
  expect(screen.getByTestId("segment-status").textContent).toBe("1–10쪽 준비 완료");
  expect(screen.getAllByTestId("library-save-error").length).toBe(1);
  expect(lib.persist).not.toHaveBeenCalled();
});

test("q_r2_lib_1 mock: opening another document from the list revokes the previous Blob URLs", async () => {
  const lib = fakeLibrary();
  {
    const srv = fakeServer();
    mount(srv.api, lib.library);
    await settle();
    await pick(file("a.pdf"));
    await goOpen();
    await pick(file("b.pdf"));
    cleanup();
  }
  const srv = fakeServer();
  mount(srv.api, lib.library);
  await settle();
  const openA = () => screen.getAllByTestId("library-open").find((b) => b.textContent === "a.pdf")!;
  await click(openA());
  expect(URL.createObjectURL).toHaveBeenCalledTimes(1); // a.pdf 1–5쪽 그림 1개
  await goOpen();
  await click(screen.getAllByTestId("library-open").find((b) => b.textContent === "b.pdf")!);
  expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:test/1");
  expect(document.querySelector('[data-testid="reader-body"]')!.textContent).not.toContain("a.pdf 본문");
  expect(srv.calls).toEqual([]);
});

test("q_r2_lib_1 mock: without IndexedDB (library disabled) the open screen has no list and no device notice", async () => {
  const srv = fakeServer();
  render(
    <SettingsProvider>
      <AppShell api={srv.api} />
    </SettingsProvider>,
  );
  await settle();
  expect(screen.queryByTestId("library")).toBeNull();
  expect(screen.queryByTestId("open-device-notice")).toBeNull();
  expect(screen.getByTestId("open-retention-notice")).toBeTruthy();
});
