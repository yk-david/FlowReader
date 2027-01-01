// T27 미준비 쪽 텍스트층 읽기(DEC-149): 브라우저가 들고 있는 로컬 File을 PDF.js로 읽는다. 변환이 아니다(서버 요청·parse 0).
// 읽은 쪽 글자는 문서별 메모리에만 둔다(저장·전송 없음).
import { PDFJS_DATA } from "../original/pdfjsEngine";

/** 쪽 글자 읽기 엔진. 실제 구현은 PDF.js, 테스트는 가짜(M)로 바꿔 넣는다. */
export interface TextLayerSource {
  /** 요청한 쪽들만 읽어 쪽 → 글자를 돌려준다. */
  read(file: File, pages: number[]): Promise<Map<number, string>>;
}

interface TextItemLike {
  str?: string;
  hasEOL?: boolean;
}

/** PDF.js getTextContent 항목 → 한 쪽 글자. 줄 끝은 공백 한 칸. */
export function joinItems(items: TextItemLike[]): string {
  return items.map((i) => (i.str ?? "") + (i.hasEOL ? " " : "")).join("");
}

export const pdfjsTextLayer: TextLayerSource = {
  async read(file, pages) {
    const pdfjs = await import("pdfjs-dist");
    const worker = (await import("pdfjs-dist/build/pdf.worker.min.mjs?url")).default;
    pdfjs.GlobalWorkerOptions.workerSrc = worker;
    const task = pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()), ...PDFJS_DATA });
    try {
      const doc = await task.promise;
      const out = new Map<number, string>();
      for (const p of pages) {
        if (p < 1 || p > doc.numPages) continue;
        const page = await doc.getPage(p);
        const tc = await page.getTextContent();
        out.set(p, joinItems(tc.items as TextItemLike[]));
      }
      return out;
    } finally {
      void task.destroy();
    }
  },
};

/** 문서별 메모리 보관: 이미 읽은 쪽은 다시 읽지 않는다. 문서가 바뀌면 이전 문서 글자는 버린다. */
export function createTextLayerCache(source: TextLayerSource) {
  let docId: string | null = null;
  let pagesMemo = new Map<number, string>();
  let reads = 0; // 실제 읽기 호출 수(테스트·증거용)
  return {
    async get(documentId: string, file: File, pages: number[]): Promise<Map<number, string>> {
      if (docId !== documentId) {
        docId = documentId;
        pagesMemo = new Map();
      }
      const memo = pagesMemo;
      const missing = pages.filter((p) => !memo.has(p));
      if (missing.length) {
        reads++;
        const got = await source.read(file, missing);
        for (const p of missing) memo.set(p, got.get(p) ?? "");
      }
      return new Map(pages.map((p) => [p, memo.get(p) ?? ""]));
    },
    get reads() {
      return reads;
    },
  };
}
export type TextLayerCache = ReturnType<typeof createTextLayerCache>;
