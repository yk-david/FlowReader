// 원본 왕복의 순수 로직. 이동 전 읽던 블록·쪽을 기억하고, 복귀 때 그 자리로 되돌린다(DEC-031, DEC-065).

/** 진입 종류(DEC-093): 그림 출처 / 쪽 머리 버튼 / 텍스트층 없는 쪽 안내. 상단 메뉴 진입은 종류가 없다. */
export type EntryKind = "figure" | "page" | "no-text";

/** 원본 보기 진입 요청: 열 원본 쪽과 진입한 버튼의 블록(쪽 버튼·쪽 안내처럼 블록이 없으면 null). */
export interface Entry {
  page: number;
  blockId: string | null;
  kind?: EntryKind;
}

/** 복귀 지점: 진입 요청 + 진입 순간 뷰포트 상단에 걸쳐 있던(읽던) 블록. 메모리에만 둔다. */
export interface Trip extends Entry {
  readingBlockId: string | null;
}

export const READER_BODY = '[data-testid="reader-body"]';

/** 원본 쪽 번호가 올바른가: 1 이상 총 쪽수 이하의 정수. */
export function validPage(page: unknown, total: number): page is number {
  return typeof page === "number" && Number.isInteger(page) && page >= 1 && page <= total;
}

function blockEls(root: ParentNode): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>(`${READER_BODY} [data-block-id]`)];
}

/** 읽던 블록 = 뷰포트 상단에 걸친 첫 블록(아래 끝이 상단선보다 아래인 첫 `data-block-id` 요소). */
export function topBlock(root: ParentNode): { blockId: string; page: number } | null {
  for (const el of blockEls(root)) {
    if (el.getBoundingClientRect().bottom > 1) return { blockId: el.dataset.blockId!, page: Number(el.dataset.page) };
  }
  return null;
}

/** 진입 요청 → 복귀 지점. 진입 순간의 읽던 블록을 함께 기억한다. */
export function makeTrip(entry: Entry, root: ParentNode): Trip {
  return { ...entry, readingBlockId: topBlock(root)?.blockId ?? null };
}

/**
 * 복귀 요소(DEC-093). 그림 → 그 그림 블록 / 쪽 버튼 → 읽던 블록, 없으면 그 쪽 구분 /
 * 쪽 안내 → 그 쪽 구분, 없으면 읽던 블록 / 그 밖(상단 메뉴)은 진입 블록 → 쪽 구분(블록 없는 진입) → 읽던 블록.
 */
export function findReturnTarget(root: ParentNode, trip: Trip): HTMLElement | null {
  const els = blockEls(root);
  const byId = (id: string | null) => (id ? (els.find((e) => e.dataset.blockId === id) ?? null) : null);
  const section = () => root.querySelector<HTMLElement>(`${READER_BODY} section.page[data-page="${trip.page}"]`);
  if (trip.kind === "page") return byId(trip.readingBlockId) ?? section();
  if (trip.kind === "no-text") return section() ?? byId(trip.readingBlockId);
  return byId(trip.blockId) ?? (trip.blockId === null ? section() : null) ?? byId(trip.readingBlockId);
}
