import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { ApiError, assetUrl, defaultApi, isOffline, type Api } from "../api/client";
import type { DocumentInfo, Segment } from "../api/types";
import { defaultLibrary, docInfo, type Library, type StoredSegment } from "../library/store";
import { FIRST_END, FIRST_START, INITIAL, reduce } from "./session";

/** 업로드 상한 30 MiB(서버 `MAX_UPLOAD_BYTES`와 같은 값, DEC-104·109). 이하 허용, +1바이트부터 거절. */
export const MAX_UPLOAD_BYTES = 30 * 1024 * 1024;

/** 화면에 없는 구간의 일반 요청. `cachedOnly`를 넘기지 않으면 서버는 `skipped`를 주지 않는다(DEC-451). */
const convertSegment = (api: Api, documentId: string, start: number, end: number) => api.requestSegment(documentId, start, end) as Promise<Segment>;

/**
 * T25(DEC-156 (3)): 구간 요청이 `document_not_found`(서버 보관 만료)면 들고 있는 File을 한 번 다시 올리고
 * (같은 바이트 → 같은 documentId인지 확인) 같은 구간을 한 번 재시도한다. 재시도 실패나 다른 documentId는 그대로 오류.
 */
export async function requestSegmentWithReupload(
  api: Api,
  file: File | null,
  documentId: string,
  start: number,
  end: number,
  onForgotten?: () => void,
): Promise<Segment> {
  try {
    return await convertSegment(api, documentId, start, end);
  } catch (e) {
    if (!(e instanceof ApiError) || e.code !== "document_not_found") throw e;
    onForgotten?.();
    if (!file) throw e;
  }
  const again = await api.uploadDocument(file);
  if (again.documentId !== documentId) throw new ApiError("document_not_found");
  return convertSegment(api, documentId, start, end);
}

const NO_SRCS: ReadonlyMap<string, string> = new Map();

/** 저장 구간 → 화면 Segment(서버 응답 모양). 서버 캐시 적중이 아니므로 cacheHit는 false. */
const fromStored = (g: StoredSegment): Segment => ({ documentId: g.documentId, startPage: g.startPage, endPage: g.endPage, status: "done", cacheHit: false, noTextPages: g.noTextPages, blocks: g.blocks });

/** 목록에서 열기 결과: 저장 구간으로 바로 읽기(restored) / 저장 구간이 없어 업로드부터(uploaded) / 기록을 읽지 못함(missing) / 그 사이 다른 문서를 엶(stale). */
export type OpenSavedResult = "restored" | "uploaded" | "missing" | "stale";

/**
 * 파일 선택 → 업로드(변환 아님) → 첫 구간 [1–5] 요청. 이후 구간 요청은 `requestMore`(한 번에 하나). 화면 상태는 메모리에 둔다.
 * T26(DEC-158): 연 PDF와 준비된 구간·그림 바이트는 `library`(IndexedDB)에 자동 저장하고, `openSaved`로 목록에서 다시 연다.
 */
export function useOpenDocument(api: Api = defaultApi, library: Library = defaultLibrary) {
  const [session, dispatch] = useReducer(reduce, INITIAL);
  const run = useRef(0);
  // --- T26 저장 상태(현재 문서 하나 기준, 새 문서를 열면 초기화) ---
  const [saveFailed, setSaveFailed] = useState(false); // 저장 실패 안내는 문서마다 1회(DEC-158 (7))
  const [assetSrcs, setAssetSrcs] = useState<ReadonlyMap<string, string>>(NO_SRCS); // 저장 그림 assetId → Blob URL
  const blobUrls = useRef<string[]>([]);
  const savedStarts = useRef(new Set<number>()); // 이미 저장했거나 저장 중인 구간 시작 쪽
  const pdfSaved = useRef<Promise<boolean>>(Promise.resolve(false)); // PDF 기록이 있어야 구간을 쓴다(목록에 없는 고아 구간 방지)
  const stopSaving = useRef<string | null>(null); // 읽는 중 목록에서 지운 문서: 이 세션에서는 다시 저장하지 않는다
  const persistAsked = useRef(false); // persist 요청은 페이지 수명당 최대 1회(새 문서 기록을 처음 만들 때)
  const revoke = () => {
    for (const u of blobUrls.current) URL.revokeObjectURL(u);
    blobUrls.current = [];
  };
  useEffect(() => revoke, []); // 앱을 닫으면(언마운트) 해제
  const resetSaving = () => {
    revoke();
    setAssetSrcs(NO_SRCS);
    setSaveFailed(false);
    savedStarts.current = new Set();
    pdfSaved.current = Promise.resolve(false);
    stopSaving.current = null;
  };
  const markFailed = (id: number) => {
    if (id === run.current) setSaveFailed(true);
  };
  const savePdf = (id: number, file: File, doc: DocumentInfo) => {
    if (!library.enabled) return;
    pdfSaved.current = (async () => {
      const r = await library.store.putDocument({ ...doc, lastOpenedAt: library.now(), pdf: file, size: file.size });
      if (!r.ok) {
        markFailed(id);
        return false;
      }
      if (r.value.created && !persistAsked.current) {
        persistAsked.current = true;
        await library.persist(); // 결과는 화면 밖 상태로만(DEC-158 (9))
      }
      return true;
    })();
  };
  const saveSegment = async (id: number, doc: DocumentInfo, seg: Segment) => {
    if (!library.enabled || savedStarts.current.has(seg.startPage) || stopSaving.current === doc.documentId) return;
    savedStarts.current.add(seg.startPage);
    const unmark = () => {
      if (id === run.current) savedStarts.current.delete(seg.startPage);
    };
    if (!(await pdfSaved.current)) return unmark();
    let assets: { assetId: string; blob: Blob }[];
    try {
      const ids = [...new Set(seg.blocks.flatMap((b) => (b.kind === "figure" && b.assetId ? [b.assetId] : [])))];
      assets = await Promise.all(ids.map(async (assetId) => ({ assetId, blob: await library.fetchBlob(assetUrl(doc.documentId, assetId)) })));
    } catch {
      unmark();
      return markFailed(id); // 그림을 못 받으면 그 구간은 저장하지 않는다(다시 열 때 서버에 요청)
    }
    if (id !== run.current || stopSaving.current === doc.documentId) return unmark();
    const stored: StoredSegment = { documentId: doc.documentId, parserVersion: doc.parserVersion, startPage: seg.startPage, endPage: seg.endPage, blocks: seg.blocks, noTextPages: seg.noTextPages, savedAt: library.now() };
    const r = await library.store.putSegment(stored, assets);
    if (!r.ok) {
      unmark();
      markFailed(id);
    }
  };
  const busy = useRef(false); // 구간 요청 진행 중(같은 요청을 두 번 보내지 않는다, DEC-071)
  const latest = useRef(session); // 요청 콜백이 현재 File·준비된 구간을 읽는다(재업로드·되읽기 판단, T25)
  latest.current = session;
  // 서버가 이 문서를 잊은 것(document_not_found)을 안 시점에 이미 화면에 있던 구간의 시작 쪽.
  // 이 구간들의 되읽기는 서버에 묻지 않고 메모리 블록을 쓴다: 재업로드 뒤 서버 캐시가 비어 있어 물으면 재변환되기 때문(DEC-156 (3) 재변환 0).
  // 저장 목록에서 다시 열 때 저장소가 불러온 구간도 처음부터 여기에 든다(T40, DEC-445): 서버에 문서만 있고 결과가 없으면 물을 때 재변환된다.
  const memoryOnly = useRef(new Set<number>());
  const forget = () => {
    for (const g of latest.current.segments) memoryOnly.current.add(g.startPage);
  };

  const open = useCallback(
    async (file: File) => {
      const id = ++run.current;
      busy.current = false;
      memoryOnly.current = new Set();
      resetSaving();
      dispatch({ type: "pick", file });
      if (file.size > MAX_UPLOAD_BYTES) {
        // DEC-109: 서버 413은 큰 본문에서 연결 종료로 보일 수 있어 선택 직후 보내지 않고 같은 오류로 처리한다. 서버 검사는 그대로(이중 방어).
        dispatch({ type: "failed", code: "file_too_large" });
        return;
      }
      try {
        const document = await api.uploadDocument(file);
        if (id !== run.current) return;
        dispatch({ type: "uploaded", document });
        savePdf(id, file, document);
        const segment = await requestSegmentWithReupload(api, file, document.documentId, FIRST_START, FIRST_END);
        if (id !== run.current) return;
        dispatch({ type: "segment", segment });
        void saveSegment(id, document, segment);
      } catch (e) {
        if (id !== run.current) return;
        dispatch({ type: "failed", code: e instanceof ApiError ? e.code : "network" });
      }
    },
    // 저장 함수들은 ref·setState만 쓴다
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [api, library],
  );

  /** 구간 [start–end] 요청(다음 구간·구간 이동·재시도). 성공하면 true. 이미 요청 중이면 아무것도 보내지 않고 false. */
  const requestMore = useCallback(
    async (documentId: string, start: number, end: number): Promise<boolean> => {
      if (busy.current) return false;
      busy.current = true;
      const id = run.current;
      const { file, segments, document: doc } = latest.current;
      // 되읽기(이미 준비된 구간): 서버에 저장된 결과만 확인하고, 결과가 없거나(DEC-450) 서버가 문서를 잊었으면(DEC-156 (3)) 재업로드·재변환 없이 메모리 블록을 그대로 쓴다
      const held = segments.find((g) => g.startPage === start);
      dispatch({ type: "more-start", start, end });
      try {
        let segment: Segment;
        if (held && (memoryOnly.current.has(start) || isOffline())) segment = held; // 오프라인에서는 물을 수 없으니 화면의 결과를 쓴다(T42)
        else if (held) {
          try {
            const found = await api.requestSegment(documentId, start, end, true);
            segment = found.status === "skipped" ? held : found;
          } catch (e) {
            if (!(e instanceof ApiError) || e.code !== "document_not_found") throw e;
            forget();
            segment = held;
          }
        } else segment = await requestSegmentWithReupload(api, file, documentId, start, end, forget);
        if (id !== run.current) return false;
        dispatch({ type: "more-done", segment });
        if (doc) void saveSegment(id, doc, segment);
        return true;
      } catch (e) {
        if (id === run.current) dispatch({ type: "more-failed", code: e instanceof ApiError ? e.code : "network" });
        return false;
      } finally {
        if (id === run.current) busy.current = false;
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [api, library],
  );

  /**
   * T26·T40: 목록에서 저장 문서를 연다. 저장된 구간이 하나라도 있으면(1–5쪽이 아니어도) 서버 요청 없이 저장 구간·그림(Blob URL)으로 바로 읽기 상태가 되고,
   * 하나도 없으면(무효화·저장 실패) 저장 PDF로 일반 열기(업로드 → 1–5쪽)를 한다. `parserVersion`은 시작 때 받은 서버 값(없으면 저장 값).
   */
  const openSaved = useCallback(
    async (documentId: string, parserVersion: string | null): Promise<OpenSavedResult> => {
      const id = ++run.current;
      busy.current = false;
      memoryOnly.current = new Set();
      const got = await library.store.getDocument(documentId);
      if (id !== run.current) return "stale";
      if (!got.ok || !got.value) return "missing";
      const d = got.value;
      const version = parserVersion ?? d.parserVersion;
      const file = new File([d.pdf], d.fileName, { type: "application/pdf" });
      const segs = await library.store.getSegments(documentId, version);
      const stored = segs.ok ? segs.value : [];
      if (stored.length === 0) {
        if (id !== run.current) return "stale";
        void open(file); // 저장 구간 없음: 1–5쪽만 새로 변환(같은 바이트 → 같은 documentId·북마크)
        return "uploaded";
      }
      const assets = await library.store.getAssets(documentId, version);
      if (id !== run.current) return "stale";
      resetSaving();
      const srcs = new Map<string, string>();
      const used = new Set(stored.flatMap((g) => g.blocks.map((b) => b.assetId))); // 불러온 구간의 그림만(쓰지 않는 구간의 그림은 섞지 않는다)
      if (assets.ok) for (const [assetId, blob] of assets.value) if (used.has(assetId)) srcs.set(assetId, URL.createObjectURL(blob));
      blobUrls.current = [...srcs.values()];
      setAssetSrcs(srcs);
      savedStarts.current = new Set(stored.map((g) => g.startPage));
      memoryOnly.current = new Set(savedStarts.current);
      pdfSaved.current = Promise.resolve(true);
      dispatch({ type: "restore", file, document: docInfo(d, version), segments: stored.map(fromStored) });
      void library.store.touchDocument(documentId, library.now()).then((r) => {
        if (!r.ok) markFailed(id);
      });
      return "restored";
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [library, open],
  );

  /** 읽는 중인 문서를 목록에서 지웠으면 이 세션에서는 더 저장하지 않는다(지운 뒤 구간만 다시 쌓이지 않게). */
  const forgetSaved = useCallback((documentId: string) => {
    if (latest.current.document?.documentId === documentId) stopSaving.current = documentId;
  }, []);

  return { session, open, requestMore, openSaved, forgetSaved, saveFailed, assetSrcs };
}
