import { Fragment, useCallback, useState, type CSSProperties } from "react";
import { assetUrl } from "../api/client";
import type { Block, Segment } from "../api/types";
import { useT } from "../i18n";
import type { Entry } from "../original/roundtrip";
import { ConvertNotice } from "../ui/OfflineNotices";
import { ExpandIcon, ExternalIcon, RibbonIcon } from "../ui/icons";
import { readingVars } from "../settings/readingStyle";
import { useSettings } from "../settings/SettingsContext";
import { FigureLightbox, type AlbumFigure } from "./FigureLightbox";
import { rangeLabel } from "./labels";
import { buildPages, type Item, type PageGroup } from "./model";
import { PreparingIndicator } from "./PreparingIndicator";
import type { Range, WindowState } from "./session";

/** 준비된 창 사이의 빈칸 하나(T27, DEC-150·159 (7)). */
export interface Gap {
  range: Range;
  state: WindowState; // pending | loading | failed
  blocked?: boolean; // 오프라인이라 "이 구간 변환"을 보내지 않음(T42)
}

/**
 * 빈칸(요청 대기): "N–M쪽 준비 안 됨" + "이 구간 변환" 버튼. 스크롤·화면 진입만으로는 요청하지 않는다(버튼을 눌러야만).
 * 기존 `.notext` 상자 모양을 그대로 쓴다(DEC-160). 그 창을 요청 중이면 버튼 대신 기존 대기 표시(T11a, 알림은 앱 셸 한 곳).
 * `data-block-id`가 없어 읽던 블록·북마크·정답표 대조에 끼지 않는다.
 */
function GapBox({ gap, busy, onLoad }: { gap: Gap; busy: boolean; onLoad?: (start: number, end: number) => void }) {
  const t = useT();
  const { start, end } = gap.range;
  const label = rangeLabel(t, start, end);
  const textId = `segment-gap-${start}`;
  return (
    <div className="notext" data-testid="segment-gap" data-start={start} data-end={end} data-state={gap.state}>
      <p id={textId}>{t("segment.gap", { range: label })}</p>
      {gap.state === "loading" ? (
        <PreparingIndicator testId="segment-gap-status" text={t("segment.preparing", { range: label })} />
      ) : (
        onLoad && (
          <button type="button" data-testid="segment-gap-load" aria-describedby={textId} disabled={busy} onClick={() => onLoad(start, end)}>
            {t("segment.gapLoad")}
          </button>
        )
      )}
      {gap.blocked && <ConvertNotice kind="Segment" />}
    </div>
  );
}

type OpenOriginal = (entry: Entry) => void;

/** 원본 쪽 보기 진입 버튼. 블록 요소 밖(바로 뒤 형제)에 둬서 블록 텍스트·구조를 바꾸지 않는다(DEC-065). */
function OriginalButton({ entry, label, kind, onOpen }: { entry: Entry; label: string; kind: "figure" | "page" | "no-text"; onOpen: OpenOriginal }) {
  return (
    <button type="button" className="orig-btn" data-testid="open-original" data-entry-kind={kind} data-for-block={entry.blockId ?? undefined} data-page={entry.page} onClick={() => onOpen(entry)}>
      {label}
      {kind === "page" && <ExternalIcon />}
    </button>
  );
}

const preview = (s?: string) => (s ?? "").replace(/\s+/g, " ").trim().slice(0, 30);

/**
 * 그림 카드. 로드 실패 상태는 ReaderView가 갖는다(앨범에서 빼기 위해, DR-05 §8).
 * 그림은 확대 트리거 버튼(`.fig-trigger`) 안에 두고 우하단에 장식 배지(⤢)를 둔다. 실패하면 트리거·배지 없이 오류 문구만(DR-05 §4).
 * `figure`·`img`·`figcaption`·`data-*` 구조와 출처 칩(바로 뒤 형제)은 그대로다.
 */
/** 그림 src: 저장 그림(Blob URL, T26)이 있으면 그것, 없으면 서버 주소. */
const figureSrc = (documentId: string, assetId: string, saved?: ReadonlyMap<string, string>) => saved?.get(assetId) ?? assetUrl(documentId, assetId);

function Figure({ documentId, item, failed, onFail, onEnlarge, onOpen, saved }: { documentId: string; item: Extract<Item, { type: "figure" }>; failed: boolean; onFail: (blockId: string) => void; onEnlarge: (blockId: string) => void; onOpen?: OpenOriginal; saved?: ReadonlyMap<string, string> }) {
  const t = useT();
  const { block, caption } = item;
  return (
    <>
    <figure className="fig" data-block-id={block.blockId} data-kind="figure" data-page={block.page}>
      {block.assetId && !failed ? (
        <button type="button" className="fig-trigger" data-testid="fig-trigger" data-for-block={block.blockId} aria-label={t("lightbox.openAria", { page: String(block.page) })} onClick={() => onEnlarge(block.blockId)}>
          <img src={figureSrc(documentId, block.assetId, saved)} alt={t("reader.figure.alt", { page: String(block.page) })} onError={() => onFail(block.blockId)} />
          <span className="fig-expand-badge" aria-hidden="true">
            <ExpandIcon />
          </span>
        </button>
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

/** 앨범 = 준비된 모든 구간의 유효 그림(`assetId` 있음·로드 실패 아님)을 문서 순서로(DEC-206). */
function albumOf(pages: PageGroup[], documentId: string, failed: ReadonlySet<string>, alt: (page: number) => string, saved?: ReadonlyMap<string, string>): AlbumFigure[] {
  const out: AlbumFigure[] = [];
  for (const g of pages)
    for (const it of g.items)
      if (it.type === "figure" && it.block.assetId && !failed.has(it.block.blockId))
        out.push({ blockId: it.block.blockId, page: it.block.page, src: figureSrc(documentId, it.block.assetId, saved), alt: alt(it.block.page), caption: it.caption?.text ?? null });
  return out;
}

/** 한 열 본문. 블록마다 원본 쪽을 `data-page`로 달고, 쪽이 시작되는 곳에 "N쪽" 표시를 둔다(DEC-062). */
export function ReaderView({ segment, onOpenOriginal, bookmarked, onToggleBookmark, assetSrcs, gaps = [], gapBusy = false, onLoadGap }: { segment: Segment; onOpenOriginal?: OpenOriginal; bookmarked?: ReadonlySet<string>; onToggleBookmark?: (block: Pick<Block, "blockId" | "page" | "text">) => void; assetSrcs?: ReadonlyMap<string, string>; gaps?: Gap[]; gapBusy?: boolean; onLoadGap?: (start: number, end: number) => void }) {
  const t = useT();
  const pages = buildPages(segment);
  const { settings } = useSettings();
  const [failed, setFailed] = useState<ReadonlySet<string>>(() => new Set());
  const onFail = useCallback((id: string) => setFailed((s) => (s.has(id) ? s : new Set(s).add(id))), []);
  // 라이트박스: 연 트리거(초점 복귀 대상)와 처음 보여 줄 그림
  const [box, setBox] = useState<{ opener: string } | null>(null);
  const onEnlarge = useCallback((id: string) => {
    window.getSelection()?.removeAllRanges(); // 선택 막대를 내리고 독 자리를 돌려준다(DR-05 §6, DEC-206)
    setBox({ opener: id });
  }, []);
  const onBoxClose = useCallback(
    (restoreFocus: boolean) => {
      const opener = box?.opener;
      setBox(null);
      if (!restoreFocus || !opener) return;
      const el = [...document.querySelectorAll<HTMLElement>('[data-testid="fig-trigger"]')].find((e) => e.dataset.forBlock === opener);
      el?.focus({ preventScroll: true });
    },
    [box],
  );
  const album = box ? albumOf(pages, segment.documentId, failed, (page) => t("reader.figure.alt", { page: String(page) }), assetSrcs) : [];
  return (
    <div className="reader" data-testid="reader-body" style={readingVars(settings) as CSSProperties}>
      {pages.map((g, i) => (
        <Fragment key={g.page}>
        {/* 이 쪽 앞에 와야 할 빈칸(앞 쪽 그룹 뒤 ~ 이 쪽 앞의 미준비 창)을 쪽 순서대로 */}
        {gaps
          .filter((x) => x.range.end < g.page && (i === 0 || x.range.start > pages[i - 1].page))
          .map((x) => (
            <GapBox key={`gap-${x.range.start}`} gap={x} busy={gapBusy} onLoad={onLoadGap} />
          ))}
        <section className="page" data-page={g.page} aria-label={t("reader.page", { page: String(g.page) })}>
          {/* 쪽 구분선 헤더(DR-03 §4): [N쪽] 배지 + 1px 선 + "원본 N쪽 보기 ↗" */}
          <div className="page-head">
            <p className="page-mark" data-testid="page-mark">
              {t("reader.page", { page: String(g.page) })}
            </p>
            <span className="page-rule" aria-hidden="true" />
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
            if (it.type === "figure") return <Figure key={b.blockId} documentId={segment.documentId} item={it} failed={failed.has(b.blockId)} onFail={onFail} onEnlarge={onEnlarge} onOpen={onOpenOriginal} saved={assetSrcs} />;
            if (it.type === "heading")
              return (
                <h3 key={b.blockId} data-block-id={b.blockId} data-kind="heading" data-page={b.page}>
                  {b.text}
                </h3>
              );
            const marked = bookmarked?.has(b.blockId) ?? false;
            // 북마크된 문단 바로 앞(형제)에 위쪽 1줄 배지(리본 + "북마크됨")를 둔다. 누르면 해제. 왼쪽 3px 선은 CSS(.bm-mark, .bm-mark + p).
            // DR-03 §4·DEC-141: DEC-097의 "아이콘만"을 배지 글자로 대체. 문단 <p>의 글자·data-*는 그대로.
            const mark =
              onToggleBookmark && marked && it.type === "paragraph" ? (
                <button type="button" className="bm-mark" data-testid="bookmark-mark" data-for-block={b.blockId} aria-label={t("bookmark.mark.aria", { preview: preview(b.text) })} onClick={() => onToggleBookmark(b)}>
                  <span className="bm-badge">
                    <RibbonIcon filled />
                    {t("bookmark.markedBadge")}
                  </span>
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
        </Fragment>
      ))}
      {gaps
        .filter((x) => pages.length === 0 || x.range.start > pages[pages.length - 1].page)
        .map((x) => (
          <GapBox key={`gap-${x.range.start}`} gap={x} busy={gapBusy} onLoad={onLoadGap} />
        ))}
      {box && <FigureLightbox figures={album} startId={box.opener} onClose={onBoxClose} onOpenOriginal={onOpenOriginal} />}
    </div>
  );
}
