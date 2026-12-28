// T54(DEC-386): 읽은 비율. 화면 배치(쪽 구역 `section.page`)만 읽고 아무것도 바꾸지 않는다.
import { READER_BODY, topBlock } from "../original/roundtrip";
import { windowOf, type Range } from "./session";

/** 창의 읽은 비율 = (뷰포트 하단 − 첫 쪽 구역 상단) ÷ (마지막 쪽 구역 하단 − 첫 쪽 구역 상단), 0~1. 구역이 없거나 높이가 0(숨은 화면)이면 null. */
export function windowProgress(root: ParentNode, w: Range, viewportBottom: number): number | null {
  const sections = [...root.querySelectorAll<HTMLElement>(`${READER_BODY} section.page[data-page]`)].filter((e) => {
    const p = Number(e.dataset.page);
    return p >= w.start && p <= w.end;
  });
  if (sections.length === 0) return null;
  const top = sections[0].getBoundingClientRect().top;
  const height = sections[sections.length - 1].getBoundingClientRect().bottom - top;
  if (!(height > 0)) return null;
  return Math.min(1, Math.max(0, (viewportBottom - top) / height));
}

/** 현재 창(뷰포트 상단 블록이 속한 창)과 읽은 비율. 상단에 걸친 블록이 없으면(본문을 다 지나감) 마지막 읽은 위치의 쪽을 쓴다. */
export function currentProgress(root: ParentNode, total: number, readPage: number, viewportBottom: number): { window: Range; ratio: number } | null {
  const w = windowOf(topBlock(root)?.page ?? readPage, total);
  const ratio = windowProgress(root, w, viewportBottom);
  return ratio === null ? null : { window: w, ratio };
}
