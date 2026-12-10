import { useState } from "react";
import { useT } from "../i18n";
import { PreparingIndicator } from "../reader/PreparingIndicator";
import type { Bookmark } from "./bookmarks";

interface Props {
  items: Bookmark[];
  saveFailed: boolean;
  busy: boolean; // 구간 요청 중에는 이동을 막는다(DEC-071·074)
  waiting?: boolean; // 북마크 선택으로 미준비 구간을 요청하는 중: 목록 안 대기 표시(DEC-078·080)
  waitRange?: string; // 요청 중인 구간 라벨(예: "6–10쪽")
  onSelect: (b: Bookmark) => void;
  onRemove: (b: Bookmark) => void;
}

/** 현재 PDF의 북마크 목록(접이식, DEC-073). 상태는 색이 아닌 글자. */
export function BookmarkList({ items, saveFailed, busy, waiting = false, waitRange = "", onSelect, onRemove }: Props) {
  const t = useT();
  const [open, setOpen] = useState(false);
  return (
    <section className="bookmark-panel" data-testid="bookmark-panel" aria-label={t("bookmark.panel.aria")}>
      <button type="button" data-testid="bookmark-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        {t("bookmark.list", { n: String(items.length) })}
      </button>
      {open && (
        <div data-testid="bookmark-list">
          {saveFailed && <p data-testid="bookmark-save-error">{t("bookmark.saveFailed")}</p>}
          {items.length === 0 ? (
            <p data-testid="bookmark-empty">{t("bookmark.empty")}</p>
          ) : (
            <ul>
              {items.map((b) => (
                <li key={b.blockId} data-testid="bookmark-item" data-block-id={b.blockId} data-page={b.page}>
                  <button type="button" className="bm-go" data-testid="bookmark-go" disabled={busy} onClick={() => onSelect(b)}>
                    {t("bookmark.item", { page: String(b.page), preview: b.textPreview })}
                  </button>
                  <button type="button" data-testid="bookmark-item-remove" aria-label={t("bookmark.itemRemoveAria", { page: String(b.page), preview: b.textPreview })} onClick={() => onRemove(b)}>
                    {t("bookmark.itemRemove")}
                  </button>
                </li>
              ))}
            </ul>
          )}
          {waiting && <PreparingIndicator testId="bookmark-wait-status" text={t("segment.preparing", { range: waitRange })} />}
        </div>
      )}
    </section>
  );
}
