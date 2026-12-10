// 설정 변경 중 읽던 블록 유지 (DEC-084). 변경 직전 상단 블록과 그 화면 위치를 기억하고, 변경 뒤 같은 위치로 보정한다.
import { READER_BODY } from "../original/roundtrip";

export interface Anchor {
  blockId: string;
  top: number;
}

function blocks(root: ParentNode): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>(`${READER_BODY} [data-block-id]`)];
}

/** 뷰포트 상단에 걸친 첫 블록(topBlock과 같은 정의)과 그 상단 위치. */
export function captureAnchor(root: ParentNode): Anchor | null {
  for (const el of blocks(root)) {
    const r = el.getBoundingClientRect();
    if (r.bottom > 1) return { blockId: el.dataset.blockId!, top: r.top };
  }
  return null;
}

/** 같은 블록의 상단이 기억한 위치가 되도록 스크롤한다. 블록이 없으면 아무것도 하지 않는다. */
export function restoreAnchor(root: ParentNode, a: Anchor, scrollBy: (dy: number) => void): void {
  const el = blocks(root).find((e) => e.dataset.blockId === a.blockId);
  if (!el) return;
  const dy = el.getBoundingClientRect().top - a.top;
  if (Math.abs(dy) >= 0.5) scrollBy(dy);
}
