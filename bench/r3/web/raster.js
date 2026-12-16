// T37 쪽 래스터화(메인 스레드 canvas, DEC-299): pdf.js 6.5.438로 요청 구간 쪽만 scale 2.0으로 그린다.
// pdf.js는 모델 경로에서 처음 변환할 때만 읽는다(같은 출처 vendor, 외부 주소 0).

const PDFJS = new URL("./vendor/pdfjs-dist/", import.meta.url);
let pdfjs = null;

async function lib() {
  if (!pdfjs) {
    pdfjs = await import(new URL("build/pdf.min.mjs", PDFJS).href);
    pdfjs.GlobalWorkerOptions.workerSrc = new URL("build/pdf.worker.min.mjs", PDFJS).href;
  }
  return pdfjs;
}

export const RASTER_OPTIONS = Object.freeze({
  cMapPacked: true, isEvalSupported: false, enableXfa: false, useSystemFonts: false,
  background: "#ffffff (canvas filled before render)", size: "floor(viewport.width|height)",
});

/** PDF 바이트로 문서를 연다. 호출자는 끝나면 `destroy()`를 부른다. */
export async function openPdf(bytes) {
  const p = await lib();
  const task = p.getDocument({
    data: bytes.slice(), // pdf.js가 버퍼를 워커로 넘기므로 사본을 준다
    cMapUrl: new URL("cmaps/", PDFJS).href, cMapPacked: true,
    standardFontDataUrl: new URL("standard_fonts/", PDFJS).href,
    wasmUrl: new URL("wasm/", PDFJS).href, iccUrl: new URL("iccs/", PDFJS).href,
    isEvalSupported: false, enableXfa: false, useSystemFonts: false,
  });
  const doc = await task.promise;
  return { numPages: doc.numPages, version: p.version, doc, destroy: () => task.destroy() };
}

/** 한 쪽(1-기준)을 그려 RGBA를 돌려준다. sizePt는 엔진 쪽 크기와 대조하는 PDF 점 단위 크기. */
export async function renderPage(pdf, pageNo, scale) {
  const page = await pdf.doc.getPage(pageNo);
  const vp = page.getViewport({ scale });
  const width = Math.floor(vp.width);
  const height = Math.floor(vp.height);
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d", { willReadFrequently: true, alpha: false });
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, width, height);
  await page.render({ canvasContext: ctx, canvas, viewport: vp }).promise;
  const img = ctx.getImageData(0, 0, width, height);
  const base = page.getViewport({ scale: 1 });
  page.cleanup();
  canvas.width = 0;
  canvas.height = 0;
  return { rgba: img.data.buffer, width, height, sizePt: { width: base.width, height: base.height } };
}
