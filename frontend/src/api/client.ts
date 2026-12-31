import type { DictKey } from "../i18n";
import type { DocumentInfo, PrefetchResult, Segment, SegmentNotCached, SessionInfo, WarmupInfo } from "./types";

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
  auth_required: "error.auth_required", // T25: 비밀번호가 설정된 배포본에서 쿠키가 없거나 틀림(DEC-155)
  auth_failed: "auth.failed", // T25: 비밀번호 불일치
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

/** T53(DEC-384): 서버가 깨어나는 동안의 일시 오류. 세션 확인과 서버 준비 호출만 다시 시도한다(업로드·구간 요청은 그대로). */
const TRANSIENT = new Set(["network", "http_502", "http_503", "http_504"]);
export const RETRY_DELAYS_MS = [1000, 2000, 4000, 8000, 16000];
export const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));
export const isOffline = () => navigator.onLine === false;

/** 일시 오류면 1·2·4·8·16초 뒤 다시(최대 5번). 오프라인이거나 `stopped()`면 더 시도하지 않고 마지막 오류를 던진다. */
export async function retryTransient<T>(attempt: () => Promise<T>, stopped: () => boolean): Promise<T> {
  for (let i = 0; ; i++) {
    try {
      return await attempt();
    } catch (e) {
      const again = e instanceof ApiError && TRANSIENT.has(e.code) && i < RETRY_DELAYS_MS.length;
      if (!again || stopped() || isOffline()) throw e;
      await sleep(RETRY_DELAYS_MS[i]);
      if (stopped() || isOffline()) throw e;
    }
  }
}

export interface Api {
  uploadDocument(file: File): Promise<DocumentInfo>;
  /** `cachedOnly`(T40, DEC-451)는 화면에 이미 있는 구간의 되읽기용: 서버에 저장된 결과만 확인하고, 없으면 변환 없이 `skipped`가 온다. 넘기지 않으면 본문에 넣지 않고 `skipped`도 오지 않는다. */
  requestSegment(documentId: string, startPage: number, endPage: number, cachedOnly?: true): Promise<Segment | SegmentNotCached>;
  /** T54(DEC-385): 같은 구간 API에 `purpose:"prefetch"`. 서버 캐시만 채우고 본문 블록은 돌려주지 않는다. 없으면(테스트용 가짜 api) 미리 준비를 하지 않는다. */
  prefetchSegment?(documentId: string, startPage: number, endPage: number, signal?: AbortSignal): Promise<PrefetchResult>;
  /** T25(DEC-155): 공개 `GET /api/session`. 없으면(테스트용 가짜 api) 접근 제한이 없는 것으로 본다. */
  getSession?(): Promise<SessionInfo>;
  /** T25(DEC-155): `POST /api/session` → 204. 불일치는 ApiError("auth_failed"). */
  login?(password: string): Promise<void>;
  /** T53(DEC-383): `POST /api/warmup`. 변환기 준비를 시작시키고 바로 돌아온다. 없으면(테스트용 가짜 api) 준비를 시도하지 않는다. */
  startWarmup?(): Promise<WarmupInfo>;
  /** T53(DEC-383): `GET /api/warmup`. 상태 조회만(준비를 시작하지 않음). */
  getWarmup?(): Promise<WarmupInfo>;
}

export function createApi(fetchFn: FetchFn = (...a) => fetch(...a)): Api {
  return {
    async uploadDocument(file) {
      const form = new FormData();
      form.append("file", file);
      return (await call(fetchFn, "/api/documents", { method: "POST", body: form })) as DocumentInfo;
    },
    async requestSegment(documentId, startPage, endPage, cachedOnly) {
      return (await call(fetchFn, `/api/documents/${encodeURIComponent(documentId)}/segments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ startPage, endPage, cachedOnly }), // undefined면 JSON에 들어가지 않는다
      })) as Segment | SegmentNotCached;
    },
    async prefetchSegment(documentId, startPage, endPage, signal) {
      return (await call(fetchFn, `/api/documents/${encodeURIComponent(documentId)}/segments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ startPage, endPage, purpose: "prefetch" }),
        signal,
      })) as PrefetchResult;
    },
    async getSession() {
      return (await call(fetchFn, "/api/session")) as SessionInfo;
    },
    async login(password) {
      await call(fetchFn, "/api/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password }),
      });
    },
    async startWarmup() {
      return (await call(fetchFn, "/api/warmup", { method: "POST" })) as WarmupInfo;
    },
    async getWarmup() {
      return (await call(fetchFn, "/api/warmup")) as WarmupInfo;
    },
  };
}

/** 앱 기본 api(실제 fetch). AppShell과 useOpenDocument가 같은 객체를 쓴다. */
export const defaultApi: Api = createApi();

export function assetUrl(documentId: string, assetId: string): string {
  return `/api/documents/${encodeURIComponent(documentId)}/assets/${encodeURIComponent(assetId)}`;
}
