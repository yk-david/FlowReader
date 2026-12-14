// M: 저장소 모듈 단위 테스트. jsdom에는 IndexedDB가 없고 fake-indexeddb도 설치하지 않았다(새 패키지 0) →
// 동작은 같은 인터페이스의 메모리 구현으로, IndexedDB 구현은 열기 실패 경로만 가짜 IDBFactory로 확인한다. 실제 IndexedDB 저장은 e2e(R)가 판정한다.
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Block } from "../api/types";
import { createFetchBlob, createIdbStore, createMemoryStore, defaultLibrary, type ImageLike, getPersistState, mergeRanges, requestPersist, resetPersistStateForTest, type StoredDoc, type StoredSegment } from "./store";

const pdf = (n = 4) => new Blob(["%PDF".padEnd(n, "x")], { type: "application/pdf" });
const doc = (id: string, at: string, over: Partial<StoredDoc> = {}): StoredDoc => ({ documentId: id, fileName: `${id}.pdf`, totalPages: 11, parserVersion: "v1", lastOpenedAt: at, pdf: pdf(), size: 4, ...over });
const blk: Block = { blockId: "d:p1:b0", kind: "paragraph", readingOrder: 0, page: 1, bbox: [0, 0, 1, 1], text: "x" };
const seg = (id: string, s: number, e: number, v = "v1"): StoredSegment => ({ documentId: id, parserVersion: v, startPage: s, endPage: e, blocks: [blk], noTextPages: [], savedAt: "2026-12-13T00:00:00.000Z" });
const img = () => new Blob([new Uint8Array([137, 80, 78, 71])], { type: "image/png" });

afterEach(() => {
  resetPersistStateForTest();
  delete document.documentElement.dataset.storagePersist;
});

describe("memory store (M, same interface as IndexedDB store)", () => {
  test("q_r2_lib_1 mock: first put creates the record, a second put of the same id keeps the PDF blob and only updates metadata", async () => {
    const { store, docs } = createMemoryStore();
    const first = doc("a", "2026-12-13T01:00:00.000Z");
    expect(await store.putDocument(first)).toEqual({ ok: true, value: { created: true } });
    const other = pdf(9);
    expect(await store.putDocument({ ...first, pdf: other, size: 9, lastOpenedAt: "2026-12-13T02:00:00.000Z" })).toEqual({ ok: true, value: { created: false } });
    expect(docs.get("a")!.pdf).toBe(first.pdf);
    expect(docs.get("a")!.size).toBe(4);
    expect(docs.get("a")!.lastOpenedAt).toBe("2026-12-13T02:00:00.000Z");
  });

  test("q_r2_lib_1 mock: list is most recent first with merged ready ranges of the stored parser version", async () => {
    const { store } = createMemoryStore();
    await store.putDocument(doc("a", "2026-12-13T01:00:00.000Z"));
    await store.putDocument(doc("b", "2026-12-13T03:00:00.000Z", { totalPages: 3 }));
    await store.putSegment(seg("a", 1, 5), [{ assetId: "p2f0", blob: img() }]);
    await store.putSegment(seg("a", 6, 10), []);
    const r = await store.list();
    expect(r.ok && r.value.map((e) => [e.documentId, e.ready])).toEqual([
      ["b", []],
      ["a", [{ start: 1, end: 10 }]],
    ]);
    const segs = await store.getSegments("a", "v1");
    expect(segs.ok && segs.value.map((g) => g.startPage)).toEqual([1, 6]);
    const assets = await store.getAssets("a", "v1");
    expect(assets.ok && [...assets.value.keys()]).toEqual(["p2f0"]);
  });

  test("q_r2_lib_2 mock: remove deletes only that document's records", async () => {
    const { store, docs, segs, assets } = createMemoryStore();
    await store.putDocument(doc("a", "2026-12-13T01:00:00.000Z"));
    await store.putDocument(doc("b", "2026-12-13T02:00:00.000Z"));
    await store.putSegment(seg("a", 1, 5), [{ assetId: "p2f0", blob: img() }]);
    await store.putSegment(seg("b", 1, 3), [{ assetId: "p1f0", blob: img() }]);
    expect((await store.remove("a")).ok).toBe(true);
    expect([...docs.keys()]).toEqual(["b"]);
    expect([...segs.values()].map((g) => g.documentId)).toEqual(["b"]);
    expect([...assets.values()].map((g) => g.documentId)).toEqual(["b"]);
  });

  test("q_r2_lib_2 mock: invalidate removes segments and assets of another parser version and keeps documents", async () => {
    const { store, docs, segs, assets } = createMemoryStore();
    await store.putDocument(doc("a", "2026-12-13T01:00:00.000Z", { parserVersion: "old" }));
    await store.putSegment(seg("a", 1, 5, "old"), [{ assetId: "p2f0", blob: img() }]);
    await store.putSegment(seg("a", 6, 10, "new"), []);
    expect(await store.invalidate("new")).toEqual({ ok: true, value: { segments: 1, assets: 1 } });
    expect(docs.size).toBe(1);
    expect(docs.get("a")!.parserVersion).toBe("new");
    expect([...segs.values()].map((g) => g.parserVersion)).toEqual(["new"]);
    expect(assets.size).toBe(0);
  });

  test("q_r2_lib_2 mock: write failure is a result value, not an exception", async () => {
    const { store } = createMemoryStore({ failWrites: true });
    await expect(store.putDocument(doc("a", "x"))).resolves.toEqual({ ok: false, error: "QuotaExceededError" });
    await expect(store.putSegment(seg("a", 1, 5), [])).resolves.toMatchObject({ ok: false });
  });
});

describe("IndexedDB store failure paths (M, fake IDBFactory)", () => {
  test("q_r2_lib_2 mock: open() throwing turns every call into {ok:false} without throwing", async () => {
    const factory = { open: () => { throw new DOMException("blocked", "SecurityError"); } } as unknown as IDBFactory;
    const store = createIdbStore(factory);
    for (const r of await Promise.all([store.putDocument(doc("a", "x")), store.getDocument("a"), store.list(), store.remove("a"), store.invalidate("v"), store.putSegment(seg("a", 1, 5), []), store.getSegments("a", "v"), store.getAssets("a", "v"), store.touchDocument("a", "x")]))
      expect(r).toEqual({ ok: false, error: "SecurityError" });
  });

  test("q_r2_lib_2 mock: open request error event is a failed result and the next call tries to open again", async () => {
    let opens = 0;
    const factory = {
      open: () => {
        opens++;
        const r: Record<string, unknown> = { error: new DOMException("quota", "QuotaExceededError") };
        setTimeout(() => (r.onerror as () => void)?.(), 0);
        return r;
      },
    } as unknown as IDBFactory;
    const store = createIdbStore(factory);
    expect(await store.list()).toEqual({ ok: false, error: "QuotaExceededError" });
    expect(await store.list()).toEqual({ ok: false, error: "QuotaExceededError" });
    expect(opens).toBe(2);
  });

  test("q_r2_lib_2 unit: jsdom has no indexedDB, so the default library is disabled (no list, no saving)", () => {
    expect(typeof indexedDB).toBe("undefined");
    expect(defaultLibrary.enabled).toBe(false);
  });
});

describe("persist request (DEC-158 (9))", () => {
  test("q_r2_lib_1 mock: already persisted -> granted without calling persist()", async () => {
    const persist = vi.fn(async () => true);
    expect(await requestPersist({ persisted: async () => true, persist })).toBe("granted");
    expect(persist).not.toHaveBeenCalled();
    expect(getPersistState()).toBe("granted");
    expect(document.documentElement.dataset.storagePersist).toBe("granted");
  });
  test("q_r2_lib_1 mock: persist() true -> granted, false -> denied, missing or throwing -> unsupported", async () => {
    const persist = vi.fn(async () => true);
    expect(await requestPersist({ persisted: async () => false, persist })).toBe("granted");
    expect(persist).toHaveBeenCalledTimes(1);
    expect(await requestPersist({ persisted: async () => false, persist: async () => false })).toBe("denied");
    expect(document.documentElement.dataset.storagePersist).toBe("denied");
    expect(await requestPersist(undefined)).toBe("unsupported");
    expect(await requestPersist({})).toBe("unsupported");
    expect(await requestPersist({ persist: async () => { throw new Error("x"); } })).toBe("unsupported");
    expect(getPersistState()).toBe("unsupported");
  });
});

test("q_r2_lib_1 unit: mergeRanges joins adjacent segments and keeps gaps", () => {
  expect(mergeRanges([{ startPage: 6, endPage: 10 }, { startPage: 1, endPage: 5 }, { startPage: 11, endPage: 11 }])).toEqual([{ start: 1, end: 11 }]);
  expect(mergeRanges([{ startPage: 1, endPage: 5 }, { startPage: 11, endPage: 11 }])).toEqual([{ start: 1, end: 5 }, { start: 11, end: 11 }]);
  expect(mergeRanges([])).toEqual([]);
});

// T30 재개 1(DEC-252): 저장용 fetch 뒤 같은 주소를 Image로 다시 불러 붙잡는다(메모리 캐시 이미지 항목 복구, 서버 요청 0은 e2e R)
describe("t30_k12 library fetchBlob keeps the figure image cached (M)", () => {
  const A = (doc: string, a: string) => `/api/documents/${doc}/assets/${a}`;
  function fakes() {
    const images: ImageLike[] = [];
    const makeImage = () => {
      const im: ImageLike = { src: "", onload: null, onerror: null };
      images.push(im);
      return im;
    };
    const fetchFn = vi.fn(async (u: string) => new Response(u, { status: u.endsWith("bad") ? 404 : 200 }));
    return { images, makeImage, fetchFn };
  }
  const settle = async (images: ImageLike[], how: "load" | "error" = "load") => {
    for (let i = 0; i < 20 && images.length === 0; i++) await Promise.resolve();
    await new Promise((r) => setTimeout(r, 0));
    for (const im of images) (how === "load" ? im.onload : im.onerror)?.call(window, new Event(how));
  };

  test("after the fetch the same url is loaded by an Image, and fetchBlob waits for it", async () => {
    const { images, makeImage, fetchFn } = fakes();
    const f = createFetchBlob(fetchFn, makeImage);
    let done = false;
    const p = f.fetchBlob(A("d1", "p2f0")).then((b) => ((done = true), b));
    await new Promise((r) => setTimeout(r, 0));
    expect(fetchFn).toHaveBeenCalledWith(A("d1", "p2f0"));
    expect(images.map((i) => i.src)).toEqual([A("d1", "p2f0")]);
    expect(done).toBe(false); // Image가 끝날 때까지 기다린다
    await settle(images);
    expect(await (await p).text()).toBe(A("d1", "p2f0"));
    expect(f.keptUrls()).toEqual([A("d1", "p2f0")]); // 붙잡아 둔다(GC 뒤 항목이 사라지지 않게)
  });

  test("an image error still resolves with the blob", async () => {
    const { images, makeImage, fetchFn } = fakes();
    const f = createFetchBlob(fetchFn, makeImage);
    const p = f.fetchBlob(A("d1", "p4f0"));
    await settle(images, "error");
    expect((await p).size).toBeGreaterThan(0);
  });

  test("a failed fetch rejects and loads no Image", async () => {
    const { images, makeImage, fetchFn } = fakes();
    const f = createFetchBlob(fetchFn, makeImage);
    await expect(f.fetchBlob(A("d1", "bad"))).rejects.toThrow("http_404");
    expect(images).toHaveLength(0);
    expect(f.keptUrls()).toEqual([]);
  });

  test("only the latest document's images are kept", async () => {
    const { images, makeImage, fetchFn } = fakes();
    const f = createFetchBlob(fetchFn, makeImage);
    for (const u of [A("d1", "p2f0"), A("d1", "p4f0"), A("d2", "p2f0")]) {
      const p = f.fetchBlob(u);
      await settle(images);
      await p;
    }
    expect(f.keptUrls()).toEqual([A("d2", "p2f0")]);
  });
});
