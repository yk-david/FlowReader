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
