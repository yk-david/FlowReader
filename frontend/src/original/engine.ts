// 원본 쪽 그리기 엔진의 모양. 실제 구현은 PDF.js(pdfjsEngine.ts), 테스트는 가짜(M)로 바꿔 넣는다.

export interface RenderResult {
  page: number; // 엔진이 실제로 그린 쪽 번호(1부터)
  cssWidth: number;
  cssHeight: number;
}

export interface RenderJob {
  done: Promise<RenderResult>;
  cancel(): void;
}

export interface PdfHandle {
  numPages: number;
  /** cssWidth(CSS px)에 맞춰 canvas에 그린다. 해상도는 엔진이 정한다. */
  render(page: number, canvas: HTMLCanvasElement, cssWidth: number): RenderJob;
  destroy(): void;
}

export interface PdfEngine {
  /** 브라우저가 보관 중인 로컬 File을 연다(서버에서 원본을 받지 않는다, DEC-006). */
  load(file: File): Promise<PdfHandle>;
}
