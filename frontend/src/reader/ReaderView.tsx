import { Fragment, useState, type CSSProperties } from "react";
import { assetUrl } from "../api/client";
import type { Block, Segment } from "../api/types";
import { useT } from "../i18n";
import type { Entry } from "../original/roundtrip";
import { RibbonIcon } from "../ui/icons";
import { readingVars } from "../settings/readingStyle";
import { useSettings } from "../settings/SettingsContext";
import { buildPages, type Item } from "./model";

type OpenOriginal = (entry: Entry) => void;

/** 원본 쪽 보기 진입 버튼. 블록 요소 밖(바로 뒤 형제)에 둬서 블록 텍스트·구조를 바꾸지 않는다(DEC-065). */
function OriginalButton({ entry, label, kind, onOpen }: { entry: Entry; label: string; kind: "figure" | "page" | "no-text"; onOpen: OpenOriginal }) {
  return (
    <button type="button" className="orig-btn" data-testid="open-original" data-entry-kind={kind} data-for-block={entry.blockId ?? undefined} data-page={entry.page} onClick={() => onOpen(entry)}>
      {label}
    </button>
  );
}

const preview = (s?: string) => (s ?? "").replace(/\s+/g, " ").trim().slice(0, 30);

function Figure({ documentId, item, onOpen }: { documentId: string; item: Extract<Item, { type: "figure" }>; onOpen?: OpenOriginal }) {
  const t = useT();
  const [failed, setFailed] = useState(false);
  const { block, caption } = item;
  return (
    <>
    <figure className="fig" data-block-id={block.blockId} data-kind="figure" data-page={block.page}>
      {block.assetId && !failed ? (
        <img src={assetUrl(documentId, block.assetId)} alt={t("reader.figure.alt", { page: String(block.page) })} onError={() => setFailed(true)} />
      ) : (
        <p className="fig-error" data-testid="figure-error">
          {t("reader.figure.error")}
        </p>
      )}
      {caption && (
        <figcaption data-block-id={caption.blockId} data-kind="caption" data-page={caption.page}>
          {caption.text}
        </figcaption>
      )}
    </figure>
    {onOpen && <OriginalButton entry={{ page: block.page, blockId: block.blockId, kind: "figure" }} label={t("reader.original.figure", { page: String(block.page) })} kind="figure" onOpen={onOpen} />}
    </>
  );
}

/** 한 열 본문. 블록마다 원본 쪽을 `data-page`로 달고, 쪽이 시작되는 곳에 "N쪽" 표시를 둔다(DEC-062). */
export function ReaderView({ segment, onOpenOriginal, bookmarked, onToggleBookmark }: { segment: Segment; onOpenOriginal?: OpenOriginal; bookmarked?: ReadonlySet<string>; onToggleBookmark?: (block: Pick<Block, "blockId" | "page" | "text">) => void }) {
  const t = useT();
  const pages = buildPages(segment);
  const { settings } = useSettings();
  return (
    <div className="reader" data-testid="reader-body" style={readingVars(settings) as CSSProperties}>
      {pages.map((g) => (
        <section key={g.page} className="page" data-page={g.page} aria-label={t("reader.page", { page: String(g.page) })}>
          <div className="page-head">
            <p className="page-mark" data-testid="page-mark">
              {t("reader.page", { page: String(g.page) })}
            </p>
            {!g.noText && onOpenOriginal && <OriginalButton entry={{ page: g.page, blockId: null, kind: "page" }} label={t("reader.original.page", { page: String(g.page) })} kind="page" onOpen={onOpenOriginal} />}
          </div>
          {g.noText && (
            <p className="notext" data-testid="no-text-notice">
              {t("reader.noText")}
            </p>
          )}
          {g.noText && onOpenOriginal && <OriginalButton entry={{ page: g.page, blockId: null, kind: "no-text" }} label={t("reader.original.page", { page: String(g.page) })} kind="no-text" onOpen={onOpenOriginal} />}
          {g.items.map((it) => {
            const b = it.block;
            if (it.type === "figure") return <Figure key={b.blockId} documentId={segment.documentId} item={it} onOpen={onOpenOriginal} />;
            if (it.type === "heading")
              return (
                <h3 key={b.blockId} data-block-id={b.blockId} data-kind="heading" data-page={b.page}>
                  {b.text}
                </h3>
              );
            const marked = bookmarked?.has(b.blockId) ?? false;
            // 북마크된 문단 바로 앞에 아이콘 표식만 둔다(보이는 글자 없음, 사용자 결정 DEC-097). 문단 <p>는 그대로.
            const mark =
              onToggleBookmark && marked && it.type === "paragraph" ? (
                <button type="button" className="bm-mark" data-testid="bookmark-mark" data-for-block={b.blockId} aria-label={t("bookmark.mark.aria", { preview: preview(b.text) })} onClick={() => onToggleBookmark(b)}>
                  <RibbonIcon filled />
                </button>
              ) : null;
            return (
              <Fragment key={b.blockId}>
                {mark}
                <p className={it.type === "caption" ? "caption" : undefined} data-block-id={b.blockId} data-kind={it.type} data-page={b.page}>
                  {b.text}
                </p>
              </Fragment>
            );
          })}
        </section>
      ))}
    </div>
  );
}
