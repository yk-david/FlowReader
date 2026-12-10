import type { DictKey } from "../i18n";
import type { DocumentInfo, Segment } from "./types";

/** 서버 오류 코드(ARCHITECTURE §5) + 클라이언트가 만든 `network`. 화면에는 코드로 사전을 찾아 쓴다(서버 message는 쓰지 않는다). */
export class ApiError extends Error {
  readonly code: string;
  constructor(code: string) {
    super(code);
    this.code = code;
  }
}

const ERROR_KEYS: Record<string, DictKey> = {
  unsupported_file: "error.unsupported_file",
  file_too_large: "error.file_too_large",
  corrupt_pdf: "error.corrupt_pdf",
  encrypted_pdf: "error.encrypted_pdf",
  document_not_found: "error.document_not_found",
  range_invalid: "error.range_invalid",
  parse_failed: "error.parse_failed",
  no_text_layer: "error.no_text_layer",
  network: "error.network",
};

/** 오류 코드 → 사전 키. 모르는 코드(internal_error, not_found, http_<상태> 등)는 일반 문구. */
export function errorKey(code: string): DictKey {
  return ERROR_KEYS[code] ?? "error.generic";
}

type FetchFn = typeof fetch;

async function call(fetchFn: FetchFn, url: string, init?: RequestInit): Promise<unknown> {
  let res: Response;
  try {
    res = await fetchFn(url, init);
  } catch {
    throw new ApiError("network");
  }
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  const b = body as { error?: { code?: unknown }; status?: unknown } | null;
  // 구간 변환 실패는 4xx/5xx + status:"failed" Segment 본문(DEC-048), 그 밖의 오류는 {error:{code}}
  if (b && typeof b.error?.code === "string") throw new ApiError(b.error.code);
  if (!res.ok) throw new ApiError(`http_${res.status}`);
  if (b && b.status === "failed") throw new ApiError("parse_failed");
  return body;
}

export interface Api {
  uploadDocument(file: File): Promise<DocumentInfo>;
  requestSegment(documentId: string, startPage: number, endPage: number): Promise<Segment>;
}

export function createApi(fetchFn: FetchFn = (...a) => fetch(...a)): Api {
  return {
    async uploadDocument(file) {
      const form = new FormData();
      form.append("file", file);
      return (await call(fetchFn, "/api/documents", { method: "POST", body: form })) as DocumentInfo;
    },
    async requestSegment(documentId, startPage, endPage) {
      return (await call(fetchFn, `/api/documents/${encodeURIComponent(documentId)}/segments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ startPage, endPage }),
      })) as Segment;
    },
  };
}

export function assetUrl(documentId: string, assetId: string): string {
  return `/api/documents/${encodeURIComponent(documentId)}/assets/${encodeURIComponent(assetId)}`;
}
