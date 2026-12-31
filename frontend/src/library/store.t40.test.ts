// M: T40(DEC-388) 저장 규칙. jsdom에 IndexedDB가 없어 트랜잭션(커밋 전에는 안 보임, 중단하면 되돌림)만 흉내 낸 작은 가짜로 실제 `createIdbStore` 코드를 돌린다.
// 메모리 구현도 같은 단언으로 확인한다. 인수 증거 아님 — 실제 IndexedDB는 e2e/test_t40_reuse.py(R)가 판정한다.
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Block } from "../api/types";
import { createIdbStore, createMemoryStore, DB_VERSION, SEGMENT_SCHEMA_VERSION, type LibraryStore, type StoredDoc, type StoredSegment } from "./store";

type Rec = { key: unknown; value: unknown };
type Fail = null | "throw" | "async";

function fakeIdb() {
  const data: Record<string, Map<string, Rec>> = { documents: new Map(), segments: new Map(), assets: new Map() };
  const state = { failAssetPut: null as Fail, opened: [] as number[] };
  const inRange = (key: unknown, range?: unknown) => {
    const id = (range as { id?: string } | undefined)?.id;
    return range === undefined || (id !== undefined ? (key as string[])[0] === id : JSON.stringify(key) === JSON.stringify(range));
  };
  const transaction = (names: string[]) => {
    const staged = Object.fromEntries(names.map((n) => [n, new Map(data[n])]));
    let pending = 0;
    let over = false;
    const tx: Record<string, unknown> = { error: null };
    const call = (name: string) => (tx[name] as (() => void) | undefined)?.();
    const settle = () =>
      setTimeout(() => {
        if (over || pending > 0) return;
        over = true;
        for (const n of names) data[n] = staged[n];
        call("oncomplete");
      }, 0);
    tx.abort = () => {
      if (over) throw new DOMException("over", "InvalidStateError");
      over = true;
      setTimeout(() => call("onabort"), 0);
    };
    const request = (work: () => unknown, error?: DOMException) => {
      const r: Record<string, unknown> = {};
      pending++;
      setTimeout(() => {
        pending--;
        if (over) return;
        if (error) {
          over = true;
          tx.error = error;
          r.error = error;
          (r.onerror as (() => void) | undefined)?.();
          call("onabort");
          return;
        }
        r.result = work();
        (r.onsuccess as (() => void) | undefined)?.();
        settle();
      }, 0);
      return r;
    };
    tx.objectStore = (n: string) => {
      const rows = () => [...staged[n].values()].sort((a, b) => (JSON.stringify(a.key) < JSON.stringify(b.key) ? -1 : 1));
      return {
        put: (value: unknown, key?: unknown) => {
          const quota = new DOMException("full", "QuotaExceededError");
          if (n === "assets" && state.failAssetPut === "throw") throw quota;
          const k = key ?? (value as StoredDoc).documentId;
          return request(() => void staged[n].set(JSON.stringify(k), { key: k, value }), n === "assets" && state.failAssetPut === "async" ? quota : undefined);
        },
        get: (key: unknown) => request(() => staged[n].get(JSON.stringify(key))?.value),
        getAll: (range?: unknown) => request(() => rows().filter((r) => inRange(r.key, range)).map((r) => r.value)),
        getAllKeys: (range?: unknown) => request(() => rows().filter((r) => inRange(r.key, range)).map((r) => r.key)),
        delete: (range: unknown) => request(() => [...staged[n]].forEach(([k, r]) => inRange(r.key, range) && staged[n].delete(k))),
      };
    };
    settle();
    return tx;
  };
  const factory = {
    open: (_name: string, version: number) => {
      state.opened.push(version);
      const r: Record<string, unknown> = { result: { transaction, close() {} } };
      setTimeout(() => (r.onsuccess as () => void)(), 0);
      return r;
    },
  } as unknown as IDBFactory;
  const raw = (n: string) => [...data[n].values()];
  const inject = (n: string, key: unknown, value: unknown) => data[n].set(JSON.stringify(key), { key, value });
  return { factory, state, raw, inject };
}

beforeEach(() => vi.stubGlobal("IDBKeyRange", { bound: (from: string[]) => ({ id: from[0] }) }));
afterEach(() => vi.unstubAllGlobals());

const block = (id: string, v: string, page: number): Block => ({ blockId: `${id}:${v}:p${page}`, kind: "figure", readingOrder: page, page, bbox: [0, 0, 1, 1], assetId: `p${page}f0` });
const seg = (id: string, start: number, v = "v1"): StoredSegment => ({ documentId: id, parserVersion: v, startPage: start, endPage: start + 4, blocks: [block(id, v, start)], noTextPages: [], savedAt: "2026-12-31T00:00:00.000Z" });
const doc = (id: string, v = "v1"): StoredDoc => ({ documentId: id, fileName: `${id}.pdf`, totalPages: 11, parserVersion: v, lastOpenedAt: "2026-12-31T00:00:00.000Z", pdf: new Blob(["%PDF"]), size: 4 });
const img = (text: string) => new Blob([text], { type: "image/png" });
const put = (s: LibraryStore, id: string, start: number, v = "v1") => s.putSegment(seg(id, start, v), [{ assetId: `p${start}f0`, blob: img(`${id}/${v}/${start}`) }]);

/** 두 구현을 같은 단언으로. `inject`는 저장된 구간 값을 그대로 넣는다(형식 번호 바꾸기용). */
const impls: [string, () => { store: LibraryStore; inject: (g: StoredSegment, schemaVersion?: number) => void; segCount: () => number }][] = [
  [
    "IndexedDB code on a fake factory",
    () => {
      const idb = fakeIdb();
      return {
        store: createIdbStore(idb.factory),
        inject: (g, schemaVersion) => idb.inject("segments", [g.documentId, g.parserVersion, g.startPage, g.endPage], { blocks: g.blocks, noTextPages: g.noTextPages, savedAt: g.savedAt, ...(schemaVersion === undefined ? {} : { schemaVersion }) }),
        segCount: () => idb.raw("segments").length,
      };
    },
  ],
  [
    "memory",
    () => {
      const mem = createMemoryStore();
      return { store: mem.store, inject: (g, schemaVersion) => mem.segs.set(JSON.stringify([g.documentId, g.parserVersion, g.startPage, g.endPage]), { ...g, schemaVersion }), segCount: () => mem.segs.size };
    },
  ],
];

describe.each(impls)("q_r3_store_1 mock: %s", (_name, make) => {
  test("t40_c1 segments and figures of other documents, versions and ranges never mix", async () => {
    const { store } = make();
    for (const id of ["a", "ab", "b"]) for (const v of ["v1", "v2"]) for (const s of [1, 6]) expect((await put(store, id, s, v)).ok).toBe(true);
    for (const id of ["a", "ab", "b"])
      for (const v of ["v1", "v2"]) {
        const segs = await store.getSegments(id, v);
        expect(segs.ok && segs.value.map((g) => [g.documentId, g.parserVersion, g.startPage, g.endPage, g.blocks.map((b) => b.blockId)])).toEqual([1, 6].map((s) => [id, v, s, s + 4, [`${id}:${v}:p${s}`]]));
        const assets = await store.getAssets(id, v);
        expect(assets.ok && (await Promise.all([...assets.value].map(async ([k, b]) => [k, await b.text()])))).toEqual([1, 6].map((s) => [`p${s}f0`, `${id}/${v}/${s}`]));
      }
  });

  test("t40_c1 a value without schemaVersion reads as 1; another version is neither read, listed as ready, nor deleted", async () => {
    const { store, inject, segCount } = make();
    await store.putDocument(doc("a"));
    inject(seg("a", 1));
    inject(seg("a", 6), SEGMENT_SCHEMA_VERSION + 1);
    const segs = await store.getSegments("a", "v1");
    expect(segs.ok && segs.value.map((g) => g.startPage)).toEqual([1]);
    const list = await store.list();
    expect(list.ok && list.value[0].ready).toEqual([{ start: 1, end: 5 }]);
    expect(await store.invalidate("v1")).toEqual({ ok: true, value: { segments: 0, assets: 0 } });
    expect(segCount()).toBe(2);
    await put(store, "a", 6); // 새로 받은 구간은 같은 자리를 지금 형식으로 바꾼다
    const again = await store.getSegments("a", "v1");
    expect(again.ok && again.value.map((g) => g.startPage)).toEqual([1, 6]);
    expect(segCount()).toBe(2);
  });
});

test("q_r3_store_1 mock: t40_c1 a saved segment value carries the schema version and the database version stays 1", async () => {
  const idb = fakeIdb();
  await put(createIdbStore(idb.factory), "a", 1);
  expect(idb.raw("segments")).toEqual([{ key: ["a", "v1", 1, 5], value: { blocks: seg("a", 1).blocks, noTextPages: [], savedAt: "2026-12-31T00:00:00.000Z", schemaVersion: 1 } }]);
  expect(idb.raw("assets").map((r) => r.key)).toEqual([["a", "v1", "p1f0"]]);
  expect([DB_VERSION, SEGMENT_SCHEMA_VERSION, idb.state.opened]).toEqual([1, 1, [1]]);
});

test.each<Fail>(["throw", "async"])("q_r3_store_1 mock: t40_c6 a figure write that fails (%s) leaves neither the segment nor its figures and keeps saved ones", async (how) => {
  const idb = fakeIdb();
  const store = createIdbStore(idb.factory);
  await store.putDocument(doc("a"));
  await put(store, "a", 1);
  const before = [idb.raw("segments"), idb.raw("assets")];
  idb.state.failAssetPut = how;
  expect(await put(store, "a", 6)).toEqual({ ok: false, error: "QuotaExceededError" });
  expect([idb.raw("segments"), idb.raw("assets")]).toEqual(before);
  // 되돌리지 않은 트랜잭션은 실패를 돌려준 뒤에 늦게 커밋된다. 가짜는 요청과 커밋에 타이머를 하나씩 쓰므로 그보다 넉넉히 기다렸다가 다시 본다(C19)
  for (let i = 0; i < 10; i++) await new Promise((r) => setTimeout(r, 0));
  expect([idb.raw("segments"), idb.raw("assets")]).toEqual(before);
  const list = await store.list();
  expect(list.ok && list.value[0].ready).toEqual([{ start: 1, end: 5 }]);
  idb.state.failAssetPut = null;
  expect((await put(store, "a", 6)).ok).toBe(true);
  expect(idb.raw("segments").length).toBe(2);
});
