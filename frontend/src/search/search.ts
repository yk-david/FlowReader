// T27 본문 검색(DEC-149·159): 준비 블록 정확 검색 + 미준비 쪽 텍스트층 미리보기. 순수 함수(서버 요청 없음, 검색어는 어디에도 보내지 않는다).
import type { Block } from "../api/types";
import { compact, display, normalize } from "./normalize";

/** 결과 종류별 상한(DEC-159 (3)). 넘으면 "더 있음". */
export const RESULT_LIMIT = 50;
/** 문맥: 일치 앞뒤 약 40자(DEC-238). */
export const CONTEXT_CHARS = 40;

export interface SearchHit {
  kind: "exact" | "preview";
  page: number;
  blockId: string | null; // 미리보기는 블록이 없다(변환 전)
  context: string;
}

export interface SearchResult {
  exact: SearchHit[];
  preview: SearchHit[];
  moreExact: boolean;
  morePreview: boolean;
}

const SEARCHABLE = new Set<Block["kind"]>(["heading", "paragraph", "caption"]);

/** 보이는 글자 shown에서 [from, to) 주변 문맥. 잘린 쪽에는 …를 붙인다. */
function around(shown: string, from: number, to: number): string {
  const a = Math.max(0, from - CONTEXT_CHARS);
  const b = Math.min(shown.length, to + CONTEXT_CHARS);
  return `${a > 0 ? "…" : ""}${shown.slice(a, b)}${b < shown.length ? "…" : ""}`;
}

/** 정규화 일치 위치(보이는 글자 기준 [from, to)). 없으면 null. 소문자화로 길이가 달라지면 문맥은 처음부터 보인다. */
export function matchAt(text: string, query: string): [number, number] | null {
  const shown = display(text);
  const key = shown.toLowerCase();
  const q = normalize(query);
  if (!q) return null;
  const i = key.indexOf(q);
  if (i < 0) return null;
  return key.length === shown.length ? [i, i + q.length] : [0, 0];
}

/** 공백 무시 일치 위치(보이는 글자 기준). 없으면 null. */
export function compactMatchAt(text: string, query: string): [number, number] | null {
  const shown = display(text);
  const q = compact(query);
  if (!q) return null;
  const pos: number[] = []; // compact 글자 i → shown 위치
  let key = "";
  for (let i = 0; i < shown.length; i++) {
    if (shown[i] === " ") continue;
    key += shown[i].toLowerCase();
    pos.push(i);
  }
  const i = key.indexOf(q);
  if (i < 0) return null;
  if (key.length !== pos.length) return [0, 0];
  return [pos[i], pos[i + q.length - 1] + 1];
}

/** 준비 블록 정확 검색: 제목·문단·캡션, 블록당 1건, 쪽 순(같은 쪽은 입력 순서). blockId 중복은 한 번만. */
export function searchBlocks(blocks: Block[], query: string): { hits: SearchHit[]; more: boolean } {
  const seen = new Set<string>();
  const all: SearchHit[] = [];
  for (const b of blocks) {
    if (seen.has(b.blockId) || !SEARCHABLE.has(b.kind) || !b.text) continue;
    seen.add(b.blockId);
    const m = matchAt(b.text, query);
    if (m) all.push({ kind: "exact", page: b.page, blockId: b.blockId, context: around(display(b.text), m[0], m[1]) });
  }
  all.sort((x, y) => x.page - y.page); // 안정 정렬
  return { hits: all.slice(0, RESULT_LIMIT), more: all.length > RESULT_LIMIT };
}

/** 미준비 쪽 텍스트층 미리보기: 쪽당 1건(첫 일치), 쪽 순. */
export function searchPages(pages: ReadonlyMap<number, string>, query: string): { hits: SearchHit[]; more: boolean } {
  const all: SearchHit[] = [];
  for (const page of [...pages.keys()].sort((a, b) => a - b)) {
    const text = pages.get(page) ?? "";
    const m = compactMatchAt(text, query);
    if (m) all.push({ kind: "preview", page, blockId: null, context: around(display(text), m[0], m[1]) });
  }
  return { hits: all.slice(0, RESULT_LIMIT), more: all.length > RESULT_LIMIT };
}

/** 정확 결과 다음 미리보기(DEC-159 (3)). */
export function runSearch(blocks: Block[], pages: ReadonlyMap<number, string>, query: string): SearchResult {
  const e = searchBlocks(blocks, query);
  const p = searchPages(pages, query);
  return { exact: e.hits, preview: p.hits, moreExact: e.more, morePreview: p.more };
}

/** 이동 대상 블록 찾기(DEC-159 (5)): 그 쪽 블록 중 같은 정규화로 처음 일치 → 공백 무시 일치 → 없으면 null. */
export function findTarget<T extends { page: number; text: string }>(items: T[], page: number, query: string): T | null {
  const onPage = items.filter((x) => x.page === page);
  return onPage.find((x) => matchAt(x.text, query)) ?? onPage.find((x) => compactMatchAt(x.text, query)) ?? null;
}
