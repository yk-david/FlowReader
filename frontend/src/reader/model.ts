import type { Block, Segment } from "../api/types";

/** 화면에 그릴 항목. 그림과 그 캡션은 한 쌍(figure)으로 묶는다. */
export type Item =
  | { type: "heading"; block: Block }
  | { type: "paragraph"; block: Block }
  | { type: "figure"; block: Block; caption: Block | null }
  | { type: "caption"; block: Block }; // 짝 그림이 없는 캡션

export interface PageGroup {
  page: number;
  items: Item[];
  noText: boolean; // 이 쪽은 텍스트층이 없다(noTextPages)
}

/** Segment → 쪽별 그룹. blockId 중복은 제거하고(ARCHITECTURE §5), 쪽 번호 오름차순, 구간 안 읽기 순서를 유지한다. */
export function buildPages(seg: Segment): PageGroup[] {
  const seen = new Set<string>();
  const blocks: Block[] = [];
  for (const b of seg.blocks) {
    if (seen.has(b.blockId)) continue;
    seen.add(b.blockId);
    blocks.push(b);
  }
  const byId = new Map(blocks.map((b) => [b.blockId, b]));
  const used = new Set<string>(); // 그림에 붙어 이미 그려진 캡션
  const groups = new Map<number, PageGroup>();
  const group = (page: number): PageGroup => {
    let g = groups.get(page);
    if (!g) groups.set(page, (g = { page, items: [], noText: false }));
    return g;
  };
  for (const b of blocks) {
    if (used.has(b.blockId)) continue;
    const g = group(b.page);
    if (b.kind === "figure") {
      const cap = b.captionBlockId ? (byId.get(b.captionBlockId) ?? null) : null;
      if (cap && cap.kind === "caption") used.add(cap.blockId);
      g.items.push({ type: "figure", block: b, caption: cap && cap.kind === "caption" ? cap : null });
    } else {
      g.items.push({ type: b.kind, block: b });
    }
  }
  for (const p of seg.noTextPages) group(p).noText = true;
  return [...groups.values()].sort((a, b) => a.page - b.page);
}
