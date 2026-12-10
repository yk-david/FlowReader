// M(가짜 응답): ARCHITECTURE §4 모양의 fixture. 실제 서버·파서 출력이 아니다.
import type { Block, DocumentInfo, Segment } from "./api/types";

export const DOC: DocumentInfo = { documentId: "doc0000000000001", fileName: "sample.pdf", totalPages: 11, parserVersion: "docling-test" };

let n = 0;
export function block(kind: Block["kind"], page: number, extra: Partial<Block> = {}): Block {
  const i = n++;
  return { blockId: `${DOC.documentId}:p${page}:b${i}`, kind, readingOrder: i, page, bbox: [0.1, 0.1, 0.5, 0.2], text: kind === "figure" ? undefined : `text-${i}`, ...extra };
}

export function segmentFixture(): Segment {
  n = 0;
  const h = block("heading", 1, { blockId: "d:p1:b0", text: "제목" });
  const p1 = block("paragraph", 1, { blockId: "d:p1:b1", text: "첫 문단" });
  const fig = block("figure", 2, { blockId: "d:p2:b0", assetId: "p2f0", captionBlockId: "d:p2:b1" });
  const cap = block("caption", 2, { blockId: "d:p2:b1", text: "그림 1. 설명", figureBlockId: "d:p2:b0" });
  const p3 = block("paragraph", 4, { blockId: "d:p4:b0", text: "넷째 쪽 문단" });
  return { documentId: DOC.documentId, startPage: 1, endPage: 5, status: "done", cacheHit: false, noTextPages: [3], blocks: [h, p1, fig, cap, p3] };
}
