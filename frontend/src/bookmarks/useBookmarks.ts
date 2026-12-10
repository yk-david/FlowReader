import { useCallback, useEffect, useState } from "react";
import { addBookmark, getBrowserStorage, loadBookmarks, removeBookmark, saveBookmarks, type Bookmark } from "./bookmarks";

/** 현재 PDF의 북마크(문서별 localStorage, DEC-072). documentId가 바뀌면 그 문서의 목록으로 바뀐다. 저장 불가이면 메모리 상태만 쓴다. */
export function useBookmarks(documentId: string | null) {
  const [items, setItems] = useState<Bookmark[]>([]);
  const [saveFailed, setSaveFailed] = useState(false);

  useEffect(() => {
    setItems(documentId ? loadBookmarks(getBrowserStorage(), documentId) : []);
    setSaveFailed(false);
  }, [documentId]);

  const commit = useCallback(
    (next: Bookmark[]) => {
      setItems(next);
      if (documentId) setSaveFailed(!saveBookmarks(getBrowserStorage(), documentId, next));
    },
    [documentId],
  );

  const add = useCallback(
    (b: { page: number; blockId: string; text?: string }) => {
      if (documentId) commit(addBookmark(items, { ...b, documentId }));
    },
    [documentId, items, commit],
  );
  const remove = useCallback((blockId: string) => commit(removeBookmark(items, blockId)), [items, commit]);

  return { items, add, remove, saveFailed };
}
