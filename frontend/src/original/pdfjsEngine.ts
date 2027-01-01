import type { PdfEngine, PdfHandle, RenderJob } from "./engine";

/** canvas 한 장의 최대 화소 수(모바일 브라우저 한계를 피하려는 상한, DEC-066). */
export const MAX_CANVAS_PIXELS = 16_000_000;

/** 화면 배율(dpr)을 올리되 canvas 화소 수가 상한을 넘지 않게 줄인다. 1 미만으로는 내리지 않는다. */
export function outputScale(dpr: number, cssWidth: number, cssHeight: number): number {
  const cap = Math.sqrt(MAX_CANVAS_PIXELS / Math.max(1, cssWidth * cssHeight));
  return Math.max(1, Math.min(dpr || 1, cap));
}

/** 글꼴을 담지 않은 PDF(특히 한중일)에 필요한 cMap·표준 글꼴. 빌드가 같은 출처에 낸다(vite.config.ts, T42). */
export const PDFJS_DATA = { cMapUrl: "/pdfjs/cmaps/", standardFontDataUrl: "/pdfjs/standard_fonts/" } as const;

// PDF.js는 원본 보기에 들어갈 때 처음 불러온다(첫 화면 번들에서 뺀다). 워커는 같은 출처의 번들 파일이다(외부 CDN 없음).
export const pdfjsEngine: PdfEngine = {
  async load(file: File): Promise<PdfHandle> {
    const pdfjs = await import("pdfjs-dist");
    const worker = (await import("pdfjs-dist/build/pdf.worker.min.mjs?url")).default;
    pdfjs.GlobalWorkerOptions.workerSrc = worker;
    const data = new Uint8Array(await file.arrayBuffer());
    const task = pdfjs.getDocument({ data, ...PDFJS_DATA });
    const doc = await task.promise;
    return {
      numPages: doc.numPages,
      render(pageNo, canvas, cssWidth): RenderJob {
        let cancelled = false;
        let cancelRender: (() => void) | null = null;
        const done = (async () => {
          const page = await doc.getPage(pageNo);
          const base = page.getViewport({ scale: 1 });
          const viewport = page.getViewport({ scale: cssWidth / base.width });
          const k = outputScale(window.devicePixelRatio, viewport.width, viewport.height);
          if (cancelled) throw new Error("cancelled");
          canvas.width = Math.floor(viewport.width * k);
          canvas.height = Math.floor(viewport.height * k);
          canvas.style.width = `${viewport.width}px`;
          canvas.style.height = `${viewport.height}px`;
          const rt = page.render({ canvas, viewport, transform: k === 1 ? undefined : [k, 0, 0, k, 0, 0] });
          cancelRender = () => rt.cancel();
          if (cancelled) rt.cancel();
          await rt.promise;
          return { page: page.pageNumber, cssWidth: viewport.width, cssHeight: viewport.height };
        })();
        return {
          done,
          cancel() {
            cancelled = true;
            cancelRender?.();
          },
        };
      },
      destroy() {
        void task.destroy();
      },
    };
  },
};
