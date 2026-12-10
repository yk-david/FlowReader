// 문단 북마크 모델·저장 (DEC-072). React에 의존하지 않는 순수 로직. 키는 blockId(DEC-051, 쪽 안 순번)라 글꼴·크기·줄 간격과 무관하다.
import { getBrowserStorage, KEY_PREFIX, type StorageLike } from "../settings/settings";

export interface Bookmark {
  documentId: string;
  page: number;
  blockId: string;
  textPreview: string;
  createdAt: string;
}

export const PREVIEW_LEN = 40;
export const bookmarkKey = (documentId: string) => `${KEY_PREFIX}bookmarks.${documentId}`;

export const makePreview = (text?: string) => (text ?? "").replace(/\s+/g, " ").trim().slice(0, PREVIEW_LEN);

/** blockId 끝의 `:b<쪽 안 순번>`. 형식이 다르면 0. */
const inPageIndex = (blockId: string) => Number(/:b(\d+)$/.exec(blockId)?.[1] ?? 0);

/** 쪽 오름차순, 같은 쪽은 쪽 안 순번 오름차순. */
export function sortBookmarks(list: Bookmark[]): Bookmark[] {
  return [...list].sort((a, b) => a.page - b.page || inPageIndex(a.blockId) - inPageIndex(b.blockId));
}

const valid = (v: unknown, documentId: string): v is Bookmark => {
  const o = v as Partial<Bookmark> | null;
  return !!o && typeof o === "object" && o.documentId === documentId && Number.isInteger(o.page) && typeof o.blockId === "string" && o.blockId !== "" && typeof o.textPreview === "string" && typeof o.createdAt === "string";
};

/** 문서의 북마크를 읽는다. 없거나 깨졌거나 읽기 예외이면 빈 목록, 항목 하나가 틀리면 그 항목만 버린다. 같은 blockId는 한 번만. */
export function loadBookmarks(storage: StorageLike | null, documentId: string): Bookmark[] {
  try {
    const raw = storage?.getItem(bookmarkKey(documentId));
    if (raw == null) return [];
    const arr: unknown = JSON.parse(raw);
    if (!Array.isArray(arr)) return [];
    const seen = new Set<string>();
    const out: Bookmark[] = [];
    for (const v of arr) {
      if (valid(v, documentId) && !seen.has(v.blockId)) {
        seen.add(v.blockId);
        out.push({ documentId: v.documentId, page: v.page, blockId: v.blockId, textPreview: v.textPreview, createdAt: v.createdAt });
      }
    }
    return sortBookmarks(out);
  } catch {
    return [];
  }
}

/** 목록을 그 문서의 키에 쓴다. 실패하면 false(화면 상태에는 이미 반영됨). */
export function saveBookmarks(storage: StorageLike | null, documentId: string, list: Bookmark[]): boolean {
  try {
    if (!storage) return false;
    storage.setItem(bookmarkKey(documentId), JSON.stringify(list));
    return true;
  } catch {
    return false;
  }
}

export function addBookmark(list: Bookmark[], b: { documentId: string; page: number; blockId: string; text?: string }, now = new Date()): Bookmark[] {
  if (list.some((x) => x.blockId === b.blockId)) return list; // 중복 추가 불가
  return sortBookmarks([...list, { documentId: b.documentId, page: b.page, blockId: b.blockId, textPreview: makePreview(b.text), createdAt: now.toISOString() }]);
}

export const removeBookmark = (list: Bookmark[], blockId: string): Bookmark[] => list.filter((x) => x.blockId !== blockId);

export { getBrowserStorage };
