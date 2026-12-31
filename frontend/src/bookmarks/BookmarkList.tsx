import { useT } from "../i18n";
import { PreparingIndicator } from "../reader/PreparingIndicator";
import { ConvertNotice } from "../ui/OfflineNotices";
import type { Bookmark } from "./bookmarks";

interface Props {
  items: Bookmark[];
  saveFailed: boolean;
  busy: boolean; // 구간 요청 중에는 이동을 막는다(DEC-071·074)
  waiting?: boolean; // 북마크 선택으로 미준비 구간을 요청하는 중: 목록 안 대기 표시(DEC-078·080)
  waitRange?: string; // 요청 중인 구간 라벨(예: "6–10쪽")
  blockedId?: string; // 오프라인이라 이동하지 못한 북마크의 blockId(T42)
  onSelect: (b: Bookmark) => void;
  onRemove: (b: Bookmark) => void;
}

/** 현재 PDF의 북마크 목록(DEC-073). T23: 북마크 시트 안에 놓이며, 위에 선택 안내 배너(`bookmark.guide`)를 둔다. 접고 펴기는 독 칸(`bookmark-toggle`)이 한다. 상태는 색이 아닌 글자. */
export function BookmarkList({ items, saveFailed, busy, waiting = false, waitRange = "", blockedId, onSelect, onRemove }: Props) {
  const t = useT();
  return (
    <section className="bookmark-panel" data-testid="bookmark-panel" aria-label={t("bookmark.panel.aria")}>
      <p className="bm-guide" data-testid="bookmark-guide">
        {t("bookmark.guide")}
      </p>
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
                {blockedId === b.blockId && <ConvertNotice kind="Segment" reveal />}
              </li>
            ))}
          </ul>
        )}
        {/* 시트는 아래에 붙어 있어 내용이 늘면 위로 자란다: 대기 표시 자리를 항상 예약해 표시 전후 목록 위치를 그대로 둔다(DEC-081과 같은 방식, T23) */}
        <div className="panel-end-slot" data-testid="bookmark-wait-slot" aria-hidden={waiting ? undefined : "true"}>
          {waiting && <PreparingIndicator testId="bookmark-wait-status" text={t("segment.preparing", { range: waitRange })} />}
        </div>
      </div>
    </section>
  );
}
