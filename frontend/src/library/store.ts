// T26(R2-002, DEC-148·158): 연 PDF·준비된 구간·그림 바이트를 이 기기 브라우저(IndexedDB)에 저장한다.
// 새 패키지 없이 브라우저 API를 직접 쓴다. 모든 함수는 예외 대신 결과값({ok:false})을 돌려준다(저장 실패는 읽기를 막지 않는다, DEC-158 (7)).
import type { Block, DocumentInfo } from "../api/types";

export const DB_NAME = "flowreader";
export const DB_VERSION = 1;
/** 저장한 구간 값(blocks·noTextPages)의 형식 번호(T40, DEC-388). 형식을 바꾸면 올린다. 다른 번호의 구간은 지우지 않고 쓰지 않는다. */
export const SEGMENT_SCHEMA_VERSION = 1;
export const STORES = { documents: "documents", segments: "segments", assets: "assets" } as const;

/** `documents` 값(키 = documentId). */
export interface StoredDoc {
  documentId: string;
  fileName: string;
  totalPages: number;
  parserVersion: string;
  lastOpenedAt: string; // ISO
  pdf: Blob;
  size: number;
}

/** `segments` 값(키 = [documentId, parserVersion, startPage, endPage]). 키 성분도 함께 돌려준다. */
export interface StoredSegment {
  documentId: string;
  parserVersion: string;
  startPage: number;
  endPage: number;
  blocks: Block[];
  noTextPages: number[];
  savedAt: string;
}

/** 저장소가 구간에 붙이는 형식 번호. T40 전에 저장한 값에는 없고 1로 읽는다. */
type Versioned = { schemaVersion?: number };
const readable = (v: Versioned) => (v.schemaVersion ?? 1) === SEGMENT_SCHEMA_VERSION;

/** 목록 한 줄: PDF Blob 없이 메타데이터와 준비된 구간(현재 저장된 parserVersion 무관, 무효화 뒤 남은 것만). */
export interface LibraryEntry {
  documentId: string;
  fileName: string;
  totalPages: number;
  parserVersion: string;
  lastOpenedAt: string;
  size: number;
  ready: { start: number; end: number }[];
}

export type Result<T> = { ok: true; value: T } | { ok: false; error: string };
const ok = <T,>(value: T): Result<T> => ({ ok: true, value });
/** 실패 이름: DOMException·Error의 name(예: QuotaExceededError). 원문 메시지는 남기지 않는다. */
const fail = (e: unknown): Result<never> => {
  const name = e && typeof e === "object" && typeof (e as { name?: unknown }).name === "string" ? (e as { name: string }).name : "";
  return { ok: false, error: name || "Error" };
};

export interface LibraryStore {
  /** 문서 기록을 넣거나 갱신한다. `created`는 이 documentId의 기록이 없었는지(처음 저장). 기존 기록이면 PDF Blob은 그대로 두고 메타데이터만 바꾼다. */
  putDocument(doc: StoredDoc): Promise<Result<{ created: boolean }>>;
  getDocument(documentId: string): Promise<Result<StoredDoc | null>>;
  /** 마지막 연 시각만 바꾼다(목록에서 열기). 기록이 없으면 아무것도 하지 않는다. */
  touchDocument(documentId: string, lastOpenedAt: string): Promise<Result<void>>;
  /** 구간 결과와 그 구간 그림 바이트를 한 트랜잭션에 쓴다(둘 중 하나만 남지 않게). 커밋된 뒤에만 ok다. */
  putSegment(seg: StoredSegment, assets: { assetId: string; blob: Blob }[]): Promise<Result<void>>;
  /** 이 문서·파서 버전의 구간 중 지금 형식(SEGMENT_SCHEMA_VERSION)으로 읽을 수 있는 것만. */
  getSegments(documentId: string, parserVersion: string): Promise<Result<StoredSegment[]>>;
  getAssets(documentId: string, parserVersion: string): Promise<Result<Map<string, Blob>>>;
  /** 마지막 연 시각 내림차순(DEC-158 (3)). */
  list(): Promise<Result<LibraryEntry[]>>;
  /** 그 문서의 documents·segments·assets만 지운다. 북마크(localStorage)는 건드리지 않는다(DEC-158 (6)). */
  remove(documentId: string): Promise<Result<void>>;
  /** parserVersion이 다른 segments·assets를 지운다. documents(PDF)는 남긴다(DEC-158 (5)). */
  invalidate(parserVersion: string): Promise<Result<{ segments: number; assets: number }>>;
}

const byRecent = (a: { lastOpenedAt: string }, b: { lastOpenedAt: string }) => (a.lastOpenedAt < b.lastOpenedAt ? 1 : a.lastOpenedAt > b.lastOpenedAt ? -1 : 0);

/** 같은 문서의 구간 시작·끝 → 이어 붙은 범위(목록의 "준비: 1–10쪽"). */
export function mergeRanges(segs: { startPage: number; endPage: number }[]): { start: number; end: number }[] {
  const sorted = [...segs].sort((a, b) => a.startPage - b.startPage);
  const out: { start: number; end: number }[] = [];
  for (const g of sorted) {
    const last = out[out.length - 1];
    if (last && g.startPage <= last.end + 1) last.end = Math.max(last.end, g.endPage);
    else out.push({ start: g.startPage, end: g.endPage });
  }
  return out;
}

// ---------------------------------------------------------------- IndexedDB 구현

type SegKey = [string, string, number, number];
type AssetKey = [string, string, string];

function req<T>(r: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error ?? new Error("request_failed"));
  });
}

function done(tx: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error ?? new Error("transaction_failed"));
    tx.onabort = () => reject(tx.error ?? new Error("transaction_aborted"));
  });
}

/** 한 문서의 키 범위: [id] ~ [id, []] (배열은 문자열·숫자보다 뒤에 정렬된다). */
const docRange = (documentId: string) => IDBKeyRange.bound([documentId], [documentId, []]);

export function createIdbStore(factory: IDBFactory): LibraryStore {
  let conn: Promise<IDBDatabase> | null = null;
  const open = (): Promise<IDBDatabase> => {
    if (conn) return conn;
    conn = new Promise<IDBDatabase>((resolve, reject) => {
      let r: IDBOpenDBRequest;
      try {
        r = factory.open(DB_NAME, DB_VERSION);
      } catch (e) {
        reject(e);
        return;
      }
      r.onupgradeneeded = () => {
        const db = r.result;
        if (!db.objectStoreNames.contains(STORES.documents)) db.createObjectStore(STORES.documents, { keyPath: "documentId" });
        if (!db.objectStoreNames.contains(STORES.segments)) db.createObjectStore(STORES.segments); // 키 [documentId, parserVersion, start, end]
        if (!db.objectStoreNames.contains(STORES.assets)) db.createObjectStore(STORES.assets); // 키 [documentId, parserVersion, assetId], 값 Blob
      };
      r.onsuccess = () => {
        const db = r.result;
        db.onversionchange = () => {
          db.close();
          conn = null;
        };
        resolve(db);
      };
      r.onerror = () => reject(r.error ?? new Error("open_failed"));
      r.onblocked = () => reject(new Error("open_blocked"));
    });
    conn.catch(() => {
      conn = null; // 다음 호출에서 다시 연다
    });
    return conn;
  };
  // 트랜잭션 하나로 일을 하고 완료까지 기다린다. 예외·중단은 결과값 실패로 바꾼다.
  async function run<T>(names: string[], mode: IDBTransactionMode, work: (tx: IDBTransaction) => Promise<T> | T): Promise<Result<T>> {
    try {
      const db = await open();
      const tx = db.transaction(names, mode);
      const finished = done(tx);
      let value: T;
      try {
        value = await work(tx);
      } catch (e) {
        try {
          tx.abort();
        } catch {
          /* 이미 끝난 트랜잭션 */
        }
        finished.catch(() => {});
        throw e;
      }
      await finished;
      return ok(value);
    } catch (e) {
      return fail(e);
    }
  }

  return {
    putDocument: (doc) =>
      run([STORES.documents], "readwrite", async (tx) => {
        const s = tx.objectStore(STORES.documents);
        const prev = (await req(s.get(doc.documentId))) as StoredDoc | undefined;
        // 같은 문서(같은 바이트 = 같은 ID)면 PDF를 다시 쓰지 않는다
        s.put(prev ? { ...prev, fileName: doc.fileName, totalPages: doc.totalPages, parserVersion: doc.parserVersion, lastOpenedAt: doc.lastOpenedAt } : doc);
        return { created: !prev };
      }),
    getDocument: (id) => run([STORES.documents], "readonly", async (tx) => ((await req(tx.objectStore(STORES.documents).get(id))) as StoredDoc | undefined) ?? null),
    touchDocument: (id, at) =>
      run([STORES.documents], "readwrite", async (tx) => {
        const s = tx.objectStore(STORES.documents);
        const prev = (await req(s.get(id))) as StoredDoc | undefined;
        if (prev) s.put({ ...prev, lastOpenedAt: at });
      }),
    putSegment: (seg, assets) =>
      run([STORES.segments, STORES.assets], "readwrite", (tx) => {
        const key: SegKey = [seg.documentId, seg.parserVersion, seg.startPage, seg.endPage];
        tx.objectStore(STORES.segments).put({ blocks: seg.blocks, noTextPages: seg.noTextPages, savedAt: seg.savedAt, schemaVersion: SEGMENT_SCHEMA_VERSION }, key);
        const a = tx.objectStore(STORES.assets);
        for (const x of assets) a.put(x.blob, [seg.documentId, seg.parserVersion, x.assetId] as AssetKey);
      }),
    getSegments: (id, version) =>
      run([STORES.segments], "readonly", async (tx) => {
        const s = tx.objectStore(STORES.segments);
        const range = docRange(id);
        const [keys, vals] = await Promise.all([req(s.getAllKeys(range)), req(s.getAll(range))]);
        const out: StoredSegment[] = [];
        keys.forEach((k, i) => {
          const [documentId, parserVersion, startPage, endPage] = k as SegKey;
          const v = vals[i] as Pick<StoredSegment, "blocks" | "noTextPages" | "savedAt"> & Versioned;
          if (parserVersion === version && readable(v)) out.push({ documentId, parserVersion, startPage, endPage, blocks: v.blocks, noTextPages: v.noTextPages, savedAt: v.savedAt });
        });
        return out.sort((a, b) => a.startPage - b.startPage);
      }),
    getAssets: (id, version) =>
      run([STORES.assets], "readonly", async (tx) => {
        const s = tx.objectStore(STORES.assets);
        const range = docRange(id);
        const [keys, vals] = await Promise.all([req(s.getAllKeys(range)), req(s.getAll(range))]);
        const out = new Map<string, Blob>();
        keys.forEach((k, i) => {
          const [, parserVersion, assetId] = k as AssetKey;
          if (parserVersion === version) out.set(assetId, vals[i] as Blob);
        });
        return out;
      }),
    list: () =>
      run([STORES.documents, STORES.segments], "readonly", async (tx) => {
        const docs = (await req(tx.objectStore(STORES.documents).getAll())) as StoredDoc[];
        const s = tx.objectStore(STORES.segments);
        const [keys, vals] = await Promise.all([req(s.getAllKeys()), req(s.getAll())]);
        const segKeys = (keys as SegKey[]).filter((_, i) => readable(vals[i] as Versioned)); // 쓰지 않을 구간은 준비 범위에 넣지 않는다
        return docs
          .map((d): LibraryEntry => ({
            documentId: d.documentId,
            fileName: d.fileName,
            totalPages: d.totalPages,
            parserVersion: d.parserVersion,
            lastOpenedAt: d.lastOpenedAt,
            size: d.size,
            ready: mergeRanges(segKeys.filter((k) => k[0] === d.documentId && k[1] === d.parserVersion).map((k) => ({ startPage: k[2], endPage: k[3] }))),
          }))
          .sort(byRecent);
      }),
    remove: (id) =>
      run([STORES.documents, STORES.segments, STORES.assets], "readwrite", (tx) => {
        tx.objectStore(STORES.documents).delete(id);
        tx.objectStore(STORES.segments).delete(docRange(id));
        tx.objectStore(STORES.assets).delete(docRange(id));
      }),
    invalidate: (version) =>
      run([STORES.documents, STORES.segments, STORES.assets], "readwrite", async (tx) => {
        let segments = 0;
        let assets = 0;
        const s = tx.objectStore(STORES.segments);
        for (const k of (await req(s.getAllKeys())) as SegKey[])
          if (k[1] !== version) {
            s.delete(k);
            segments++;
          }
        const a = tx.objectStore(STORES.assets);
        for (const k of (await req(a.getAllKeys())) as AssetKey[])
          if (k[1] !== version) {
            a.delete(k);
            assets++;
          }
        // 문서 기록의 parserVersion을 현재 값으로 맞춘다(PDF는 그대로, 준비 구간은 0부터)
        const d = tx.objectStore(STORES.documents);
        for (const doc of (await req(d.getAll())) as StoredDoc[]) if (doc.parserVersion !== version) d.put({ ...doc, parserVersion: version });
        return { segments, assets };
      }),
  };
}

// ---------------------------------------------------------------- 메모리 구현(Vitest용 M, fake-indexeddb 없음)

/** 같은 인터페이스의 메모리 구현. `failWrites`가 참이면 쓰기가 실패한다(저장 실패 주입, M). */
export function createMemoryStore(opts: { failWrites?: boolean; failReads?: boolean } = {}) {
  const docs = new Map<string, StoredDoc>();
  const segs = new Map<string, StoredSegment & Versioned>();
  const assets = new Map<string, { documentId: string; parserVersion: string; assetId: string; blob: Blob }>();
  const state = { failWrites: !!opts.failWrites, failReads: !!opts.failReads, writes: 0 };
  const w = <T,>(f: () => T): Promise<Result<T>> => {
    if (state.failWrites) return Promise.resolve({ ok: false, error: "QuotaExceededError" });
    state.writes++;
    return Promise.resolve(ok(f()));
  };
  const r = <T,>(f: () => T): Promise<Result<T>> => Promise.resolve(state.failReads ? { ok: false, error: "UnknownError" } : ok(f()));
  const store: LibraryStore = {
    putDocument: (doc) =>
      w(() => {
        const prev = docs.get(doc.documentId);
        docs.set(doc.documentId, prev ? { ...prev, fileName: doc.fileName, totalPages: doc.totalPages, parserVersion: doc.parserVersion, lastOpenedAt: doc.lastOpenedAt } : { ...doc });
        return { created: !prev };
      }),
    getDocument: (id) => r(() => docs.get(id) ?? null),
    touchDocument: (id, at) =>
      w(() => {
        const prev = docs.get(id);
        if (prev) docs.set(id, { ...prev, lastOpenedAt: at });
      }),
    putSegment: (seg, list) =>
      w(() => {
        segs.set(JSON.stringify([seg.documentId, seg.parserVersion, seg.startPage, seg.endPage]), { ...seg, schemaVersion: SEGMENT_SCHEMA_VERSION });
        for (const x of list) assets.set(JSON.stringify([seg.documentId, seg.parserVersion, x.assetId]), { documentId: seg.documentId, parserVersion: seg.parserVersion, assetId: x.assetId, blob: x.blob });
      }),
    getSegments: (id, version) => r(() => [...segs.values()].filter((g) => g.documentId === id && g.parserVersion === version && readable(g)).sort((a, b) => a.startPage - b.startPage)),
    getAssets: (id, version) => r(() => new Map([...assets.values()].filter((a) => a.documentId === id && a.parserVersion === version).map((a) => [a.assetId, a.blob] as const))),
    list: () =>
      r(() =>
        [...docs.values()]
          .map((d): LibraryEntry => ({
            documentId: d.documentId,
            fileName: d.fileName,
            totalPages: d.totalPages,
            parserVersion: d.parserVersion,
            lastOpenedAt: d.lastOpenedAt,
            size: d.size,
            ready: mergeRanges([...segs.values()].filter((g) => g.documentId === d.documentId && g.parserVersion === d.parserVersion && readable(g))),
          }))
          .sort(byRecent),
      ),
    remove: (id) =>
      w(() => {
        docs.delete(id);
        for (const [k, g] of segs) if (g.documentId === id) segs.delete(k);
        for (const [k, a] of assets) if (a.documentId === id) assets.delete(k);
      }),
    invalidate: (version) =>
      w(() => {
        let s = 0;
        let a = 0;
        for (const [k, g] of segs)
          if (g.parserVersion !== version) {
            segs.delete(k);
            s++;
          }
        for (const [k, x] of assets)
          if (x.parserVersion !== version) {
            assets.delete(k);
            a++;
          }
        for (const [k, d] of docs) if (d.parserVersion !== version) docs.set(k, { ...d, parserVersion: version });
        return { segments: s, assets: a };
      }),
  };
  return { store, docs, segs, assets, state };
}

// ---------------------------------------------------------------- 저장소 유지 요청(DEC-158 (9))

export type PersistState = "granted" | "denied" | "unsupported";
/** 화면 밖 상태: `<html data-storage-persist>`와 이 값으로만 남긴다(e2e·Vitest가 읽음). 요청 전에는 null. */
let persistState: PersistState | null = null;
export const getPersistState = () => persistState;
export const resetPersistStateForTest = () => {
  persistState = null;
};

type StorageManagerLike = { persisted?: () => Promise<boolean>; persist?: () => Promise<boolean> };

/** `navigator.storage.persist()`를 요청한다. 이미 `persisted()`가 참이면 요청하지 않고 granted. 미지원·예외는 unsupported(조용히 넘어감). */
export async function requestPersist(storage: StorageManagerLike | undefined = typeof navigator !== "undefined" ? (navigator.storage as StorageManagerLike | undefined) : undefined): Promise<PersistState> {
  let st: PersistState;
  try {
    if (!storage || typeof storage.persist !== "function") st = "unsupported";
    else if (typeof storage.persisted === "function" && (await storage.persisted())) st = "granted";
    else st = (await storage.persist()) ? "granted" : "denied";
  } catch {
    st = "unsupported";
  }
  persistState = st;
  if (typeof document !== "undefined") document.documentElement.dataset.storagePersist = st;
  return st;
}

// ---------------------------------------------------------------- 앱이 쓰는 묶음

/** 저장소 + 저장에 필요한 부수 기능(그림 바이트 받기·서버 파서 버전·persist). 테스트는 가짜로 바꿔 넣는다. */
export interface Library {
  enabled: boolean;
  store: LibraryStore;
  /** 그림 바이트를 받는다(이미 보인 그림, 같은 주소). */
  fetchBlob(url: string): Promise<Blob>;
  /** `/api/health`의 parserVersion. 실패면 null(무효화 건너뜀). */
  parserVersion(): Promise<string | null>;
  persist(): Promise<PersistState>;
  now(): string;
}

/** 그림 하나를 다시 받아 끝날 때까지 기다리는 최소 모양(브라우저 `Image`). 테스트는 가짜를 넣는다. */
export type ImageLike = Pick<HTMLImageElement, "src" | "onload" | "onerror">;

/** 주소에서 문서 부분(`/api/documents/<id>/`)만 뗀다. 다른 문서 그림을 붙잡지 않기 위한 키. */
const docPrefix = (url: string) => url.slice(0, url.indexOf("/assets/") + 1);

/**
 * 그림 바이트를 받는 함수를 만든다(T30 재개 1, DEC-252).
 * 본문 `<img>`가 먼저 받은 같은 주소를 `fetch`로 다시 받으면 Chrome 메모리 캐시의 이미지 항목이 그 응답으로 바뀌어,
 * 그 뒤 같은 주소의 새 `<img>`(라이트박스·원본 왕복 뒤 본문)가 다시 요청한다(디스크 캐시 응답이지만 요청은 생긴다).
 * 그래서 받은 직후 같은 주소를 `Image`로 한 번 더 불러(디스크 캐시, 서버 요청 0) 이미지 항목을 되돌리고,
 * 그 `Image`를 붙잡아 둔다(놓으면 GC 뒤 항목이 사라져 다시 요청한다). 붙잡는 것은 마지막으로 받은 문서의 그림만이다.
 */
export function createFetchBlob(fetchFn: (url: string) => Promise<Response> = (u) => fetch(u), makeImage: () => ImageLike = () => new Image()) {
  const kept = new Map<string, ImageLike>();
  const keep = (url: string) =>
    new Promise<void>((resolve) => {
      const prefix = docPrefix(url);
      for (const k of [...kept.keys()]) if (docPrefix(k) !== prefix) kept.delete(k);
      const im = makeImage();
      kept.set(url, im);
      im.onload = im.onerror = () => resolve();
      im.src = url;
    });
  const fetchBlob = async (url: string): Promise<Blob> => {
    const res = await fetchFn(url);
    if (!res.ok) throw new Error(`http_${res.status}`);
    const blob = await res.blob();
    await keep(url);
    return blob;
  };
  return { fetchBlob, keptUrls: () => [...kept.keys()] };
}

let sharedFetchBlob: ReturnType<typeof createFetchBlob> | null = null; // 브라우저 저장소에서 처음 쓸 때 만든다
const browserFetchBlob = (url: string): Promise<Blob> => (sharedFetchBlob ??= createFetchBlob()).fetchBlob(url);

const browserParserVersion = async (): Promise<string | null> => {
  try {
    const res = await fetch("/api/health");
    if (!res.ok) return null;
    const b = (await res.json()) as { parserVersion?: unknown };
    return typeof b.parserVersion === "string" ? b.parserVersion : null;
  } catch {
    return null;
  }
};

/** 저장 기능 꺼짐: IndexedDB가 없는 환경(jsdom 등). 목록·저장·안내 없이 1차와 같다. */
export const disabledLibrary: Library = {
  enabled: false,
  store: createMemoryStore().store,
  fetchBlob: () => Promise.reject(new Error("disabled")),
  parserVersion: () => Promise.resolve(null),
  persist: () => Promise.resolve("unsupported"),
  now: () => new Date().toISOString(),
};

export function createBrowserLibrary(factory: IDBFactory): Library {
  return { enabled: true, store: createIdbStore(factory), fetchBlob: browserFetchBlob, parserVersion: browserParserVersion, persist: () => requestPersist(), now: () => new Date().toISOString() };
}

export const defaultLibrary: Library = typeof indexedDB !== "undefined" ? createBrowserLibrary(indexedDB) : disabledLibrary;

/** 저장된 문서 메타데이터 → 서버 DocumentInfo 모양. */
export const docInfo = (d: StoredDoc, parserVersion = d.parserVersion): DocumentInfo => ({ documentId: d.documentId, fileName: d.fileName, totalPages: d.totalPages, parserVersion });
