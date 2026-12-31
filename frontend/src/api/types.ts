// ARCHITECTURE §4 데이터 모델(JSON, camelCase)
export interface DocumentInfo {
  documentId: string;
  fileName: string;
  totalPages: number;
  parserVersion: string;
}

export type BlockKind = "heading" | "paragraph" | "figure" | "caption";

export interface Block {
  blockId: string;
  kind: BlockKind;
  readingOrder: number;
  page: number;
  bbox: [number, number, number, number];
  text?: string;
  assetId?: string;
  captionBlockId?: string;
  figureBlockId?: string;
}

export interface Segment {
  documentId: string;
  startPage: number;
  endPage: number;
  status: "done" | "failed";
  cacheHit: boolean;
  noTextPages: number[];
  blocks: Block[];
  error?: { code: string; message: string };
}

// T40(DEC-451): 구간 API `cachedOnly:true`에 결과가 없을 때의 응답. 변환하지 않았고 본문 블록이 없다
export interface SegmentNotCached {
  documentId: string;
  startPage: number;
  endPage: number;
  status: "skipped";
  reason: "not_cached";
}

// T25(DEC-155): GET /api/session
export interface SessionInfo {
  authRequired: boolean;
  authenticated: boolean;
}

// T53(DEC-383): /api/warmup. POST는 idle을 돌려주지 않는다. converterBuilds·events는 GET에만 있다(검증·측정용, 화면은 쓰지 않는다)
export type ServerWarmState = "idle" | "warming" | "ready" | "failed" | "disabled";
export interface WarmupInfo {
  state: ServerWarmState;
  elapsedMs: number | null;
}

// T54(DEC-385): 구간 API `purpose:"prefetch"` 응답. 본문 블록은 없다. 변환 실패는 사용자 요청과 같은 오류(HTTP 상태 + status:"failed")로 온다
export interface PrefetchResult {
  documentId: string;
  startPage: number;
  endPage: number;
  status: "done" | "skipped";
  cacheHit?: boolean;
  reason?: "disabled" | "not_adjacent" | "busy";
}
