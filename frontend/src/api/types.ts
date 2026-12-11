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
