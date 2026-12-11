import { useCallback, useReducer, useRef } from "react";
import { ApiError, defaultApi, type Api } from "../api/client";
import type { Segment } from "../api/types";
import { FIRST_END, FIRST_START, INITIAL, reduce } from "./session";

/** 업로드 상한 30 MiB(서버 `MAX_UPLOAD_BYTES`와 같은 값, DEC-104·109). 이하 허용, +1바이트부터 거절. */
export const MAX_UPLOAD_BYTES = 30 * 1024 * 1024;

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
    return await api.requestSegment(documentId, start, end);
  } catch (e) {
    if (!(e instanceof ApiError) || e.code !== "document_not_found") throw e;
    onForgotten?.();
    if (!file) throw e;
  }
  const again = await api.uploadDocument(file);
  if (again.documentId !== documentId) throw new ApiError("document_not_found");
  return api.requestSegment(documentId, start, end);
}

/** 파일 선택 → 업로드(변환 아님) → 첫 구간 [1–5] 요청. 이후 구간 요청은 `requestMore`(한 번에 하나). 상태는 메모리에만 둔다. */
export function useOpenDocument(api: Api = defaultApi) {
  const [session, dispatch] = useReducer(reduce, INITIAL);
  const run = useRef(0);
  const busy = useRef(false); // 구간 요청 진행 중(같은 요청을 두 번 보내지 않는다, DEC-071)
  const latest = useRef(session); // 요청 콜백이 현재 File·준비된 구간을 읽는다(재업로드·되읽기 판단, T25)
  latest.current = session;
  // 서버가 이 문서를 잊은 것(document_not_found)을 안 시점에 이미 화면에 있던 구간의 시작 쪽.
  // 이 구간들의 되읽기는 서버에 묻지 않고 메모리 블록을 쓴다: 재업로드 뒤 서버 캐시가 비어 있어 물으면 재변환되기 때문(DEC-156 (3) 재변환 0).
  const memoryOnly = useRef(new Set<number>());
  const forget = () => {
    for (const g of latest.current.segments) memoryOnly.current.add(g.startPage);
  };

  const open = useCallback(
    async (file: File) => {
      const id = ++run.current;
      busy.current = false;
      memoryOnly.current = new Set();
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
        const segment = await requestSegmentWithReupload(api, file, document.documentId, FIRST_START, FIRST_END);
        if (id !== run.current) return;
        dispatch({ type: "segment", segment });
      } catch (e) {
        if (id !== run.current) return;
        dispatch({ type: "failed", code: e instanceof ApiError ? e.code : "network" });
      }
    },
    [api],
  );

  /** 구간 [start–end] 요청(다음 구간·구간 이동·재시도). 성공하면 true. 이미 요청 중이면 아무것도 보내지 않고 false. */
  const requestMore = useCallback(
    async (documentId: string, start: number, end: number): Promise<boolean> => {
      if (busy.current) return false;
      busy.current = true;
      const id = run.current;
      const { file, segments } = latest.current;
      // 되읽기(이미 준비된 구간): 서버가 문서를 잊었으면 재업로드·재변환 없이 메모리 블록을 그대로 쓴다(DEC-156 (3))
      const held = segments.find((g) => g.startPage === start);
      dispatch({ type: "more-start", start, end });
      try {
        let segment: Segment;
        if (held && memoryOnly.current.has(start)) segment = held;
        else if (held) {
          try {
            segment = await api.requestSegment(documentId, start, end);
          } catch (e) {
            if (!(e instanceof ApiError) || e.code !== "document_not_found") throw e;
            forget();
            segment = held;
          }
        } else segment = await requestSegmentWithReupload(api, file, documentId, start, end, forget);
        if (id !== run.current) return false;
        dispatch({ type: "more-done", segment });
        return true;
      } catch (e) {
        if (id === run.current) dispatch({ type: "more-failed", code: e instanceof ApiError ? e.code : "network" });
        return false;
      } finally {
        if (id === run.current) busy.current = false;
      }
    },
    [api],
  );

  return { session, open, requestMore };
}
