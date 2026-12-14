import { useCallback, useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";
import { createPortal } from "react-dom";
import { useT } from "../i18n";
import type { Entry } from "../original/roundtrip";
import { CloseIcon, ExternalIcon } from "../ui/icons";
import { scrollbarWidth } from "../ui/scrollLock";

/** 앨범의 그림 하나. 본문에 이미 그려진 그림과 같은 `src`(assetUrl)를 쓴다(새 요청 0, DR-05 §6). */
export interface AlbumFigure {
  blockId: string;
  page: number;
  src: string;
  alt: string;
  caption: string | null;
}

/** 확대 배율 순환(DR-05 §5): 100 → 160 → 220 → 100. 100%는 스테이지 안에 비율을 유지해 다 들어가는 크기다(DEC-206). */
export const ZOOMS = [100, 160, 220] as const;
export type Zoom = (typeof ZOOMS)[number];
export const nextZoom = (z: Zoom): Zoom => ZOOMS[(ZOOMS.indexOf(z) + 1) % ZOOMS.length];

/** 열려 있는 동안 문서 스크롤을 잠그는 루트 속성(styles.css `:root[data-lightbox="open"]`). */
export const LOCK_ATTR = "data-lightbox";
/** 열 때 일반 스크롤바가 폭을 차지했으면 함께 다는 루트 속성. styles.css가 이때만 스크롤바 자리를 남긴다(T30 재개 1, DEC-251).
 *  오버레이·숨김 스크롤바에서 자리를 남기면 본문이 좁아져 재줄바꿈·scrollY 이동이 생긴다(시트 잠금 DEC-249와 같은 방식). */
export const LOCK_GUTTER_ATTR = "data-lightbox-gutter";

/** 현재 그림이 앨범에서 빠졌을 때 갈 곳(DEC-206): 같은 자리의 다음 그림, 없으면 이전(마지막) 그림, 하나도 없으면 null(닫기). */
export function fallbackIndex(lastIndex: number, total: number): number | null {
  if (total <= 0) return null;
  return Math.min(Math.max(lastIndex, 0), total - 1);
}

/** 스테이지 안에 비율을 유지해 다 들어가는 표시 폭(contain, 작은 그림은 맞춰 키움). 크기를 모르면 null. */
export function fitWidth(stage: { w: number; h: number }, natural: { w: number; h: number }): number | null {
  if (!(stage.w > 0 && stage.h > 0 && natural.w > 0 && natural.h > 0)) return null;
  return natural.w * Math.min(stage.w / natural.w, stage.h / natural.h);
}

interface Props {
  figures: AlbumFigure[];
  startId: string;
  /** 대화상자가 닫힌 뒤 한 번 부른다. `restoreFocus`가 true면 연 트리거로 초점을 돌려야 한다. */
  onClose: (restoreFocus: boolean) => void;
  onOpenOriginal?: (entry: Entry) => void;
}

/**
 * 본문 그림 라이트박스(앨범 뷰, DR-05 §4·§5, R2-011). 네이티브 `<dialog>`를 `showModal()`로 연다(Top Layer·바깥 inert·Escape).
 * `document.body`로 포털해 안 C 탭 영역(`main[data-testid="screen-reader"]`) 밖에 둔다. 안쪽 요소에는 `data-block-id`·`data-kind`·`data-page`를 달지 않는다(DEC-206).
 */
export function FigureLightbox({ figures, startId, onClose, onOpenOriginal }: Props) {
  const t = useT();
  const dialog = useRef<HTMLDialogElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const img = useRef<HTMLImageElement>(null);
  const prevBtn = useRef<HTMLButtonElement>(null);
  const nextBtn = useRef<HTMLButtonElement>(null);
  const [currentId, setCurrentId] = useState(startId);
  const [zoom, setZoom] = useState<Zoom>(100);
  const [stageSize, setStageSize] = useState({ w: 0, h: 0 });
  const [natural, setNatural] = useState({ w: 0, h: 0 });
  const lastIndex = useRef(0);
  const restore = useRef(true); // 닫힘 뒤 초점 복귀 여부(원본 연결은 false)
  const after = useRef<(() => void) | null>(null); // 닫힘 뒤 할 일(원본 연결)
  const closedOnce = useRef(false);
  const refocus = useRef<RefObject<HTMLButtonElement | null> | null>(null); // 넘긴 뒤 초점을 옮길 버튼

  const found = figures.findIndex((f) => f.blockId === currentId);
  if (found >= 0) lastIndex.current = found;
  const idx = found >= 0 ? found : fallbackIndex(lastIndex.current, figures.length);
  const cur = idx === null ? null : figures[idx];

  const requestClose = useCallback((withFocus: boolean, then?: () => void) => {
    restore.current = withFocus;
    after.current = then ?? null;
    const d = dialog.current;
    if (d?.open) d.close();
  }, []);

  // 열기: showModal + 문서 스크롤 잠금. 닫기 이벤트(✕·빈 영역·Escape·원본 연결 공통)에서 부모에 알린다.
  useLayoutEffect(() => {
    const d = dialog.current;
    if (!d) return;
    const root = document.documentElement;
    // 속성을 달기 전에 잰다(잠근 뒤에는 overflow: hidden이라 스크롤바가 사라진다)
    if (scrollbarWidth() > 0) root.setAttribute(LOCK_GUTTER_ATTR, "");
    else root.removeAttribute(LOCK_GUTTER_ATTR);
    root.setAttribute(LOCK_ATTR, "open");
    if (!d.open) {
      if (typeof d.showModal === "function") d.showModal();
      else d.setAttribute("open", "");
    }
    const onCloseEvt = () => {
      // 다시 연 뒤에 도착한 이전 close 이벤트(StrictMode의 effect 재실행)는 무시한다
      if (d.open || closedOnce.current) return;
      root.removeAttribute(LOCK_ATTR);
      root.removeAttribute(LOCK_GUTTER_ATTR);
      closedOnce.current = true;
      const then = after.current;
      onClose(restore.current);
      then?.();
    };
    d.addEventListener("close", onCloseEvt);
    return () => {
      d.removeEventListener("close", onCloseEvt);
      root.removeAttribute(LOCK_ATTR);
      root.removeAttribute(LOCK_GUTTER_ATTR);
      if (d.open) d.close();
    };
    // 마운트 1회. onClose는 닫힘 시점의 최신 값을 쓰지 않아도 된다(부모가 상태만 지운다).
  }, []);

  // 현재 그림이 앨범에서 빠지면 같은 자리(다음, 없으면 이전) 그림으로, 하나도 없으면 닫는다(DEC-206)
  useEffect(() => {
    if (found >= 0) return;
    if (cur) setCurrentId(cur.blockId);
    else requestClose(true);
  }, [found, cur, requestClose]);

  // 스테이지 크기(100% 기준 계산용)
  useLayoutEffect(() => {
    const s = stage.current;
    if (!s) return;
    const measure = () => setStageSize((p) => (p.w === s.clientWidth && p.h === s.clientHeight ? p : { w: s.clientWidth, h: s.clientHeight }));
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(measure);
    ro.observe(s);
    return () => ro.disconnect();
  }, []);

  // 그림이 바뀌면 원래 크기를 다시 읽는다(본문에서 이미 받은 이미지라 보통 즉시 complete)
  const src = cur?.src;
  useLayoutEffect(() => {
    const i = img.current;
    if (i && i.complete && i.naturalWidth > 0) setNatural({ w: i.naturalWidth, h: i.naturalHeight });
    else setNatural({ w: 0, h: 0 });
  }, [src]);

  const go = useCallback(
    (delta: -1 | 1) => {
      if (idx === null) return;
      const to = idx + delta;
      if (to < 0 || to >= figures.length) return;
      setCurrentId(figures[to].blockId);
      setZoom(100);
      if (stage.current) {
        stage.current.scrollTop = 0;
        stage.current.scrollLeft = 0;
      }
      // 경계에 닿아 누른 버튼이 비활성이 되면 초점이 대화상자 밖(body)으로 빠진다: 렌더 뒤 반대쪽 버튼으로 옮긴다(T30 DEC 초안)
      const edge = delta < 0 ? to === 0 : to === figures.length - 1;
      const pressed = delta < 0 ? prevBtn.current : nextBtn.current;
      refocus.current = edge && document.activeElement === pressed ? (delta < 0 ? nextBtn : prevBtn) : null;
    },
    [idx, figures],
  );
  useLayoutEffect(() => {
    const r = refocus.current;
    refocus.current = null;
    if (r?.current && !r.current.disabled) r.current.focus({ preventScroll: true });
  }, [idx]);

  // ← →: 초점이 어디에 있든(비활성 버튼에서 빠진 경우 포함) 열린 동안 앨범을 넘긴다
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        go(-1);
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        go(1);
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [go]);

  const fit = fitWidth(stageSize, natural);
  const imgStyle = fit === null ? { maxWidth: "100%", maxHeight: "100%" } : { width: `${(fit * zoom) / 100}px`, maxWidth: "none", height: "auto" };
  const total = figures.length;
  const zoomed = zoom !== 100;

  return createPortal(
    <dialog ref={dialog} className="fig-lightbox" data-testid="lightbox" aria-label={t("lightbox.aria")} data-zoom={zoom}>
      <div className="lb-top">
        <p className="lb-info">
          <span data-testid="lightbox-counter">{idx === null ? "" : `${idx + 1} / ${total}`}</span>
          <span className="lb-page" data-testid="lightbox-page">
            {cur ? t("reader.page", { page: String(cur.page) }) : ""}
          </span>
        </p>
        <button type="button" className="lb-btn lb-close" data-testid="lightbox-close" aria-label={t("lightbox.close")} onClick={() => requestClose(true)}>
          <CloseIcon />
        </button>
      </div>
      <div
        ref={stage}
        className="lb-stage"
        data-testid="lightbox-stage"
        data-zoomed={zoomed ? "true" : "false"}
        onClick={(e) => {
          if (e.target === e.currentTarget) requestClose(true); // 빈 영역(그림·버튼 밖)
        }}
      >
        {cur && (
          <img
            ref={img}
            key={cur.blockId}
            className="lb-img"
            data-testid="lightbox-image"
            src={cur.src}
            alt={cur.alt}
            style={imgStyle}
            onLoad={(e) => setNatural({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight })}
            onClick={() => setZoom(nextZoom)}
          />
        )}
      </div>
      <div className="lb-bottom">
        {cur?.caption && (
          <p className="lb-caption" data-testid="lightbox-caption">
            {cur.caption}
          </p>
        )}
        <div className="lb-controls">
          <button ref={prevBtn} type="button" className="lb-btn" data-testid="lightbox-prev" aria-label={t("lightbox.prev")} disabled={idx === null || idx <= 0} onClick={() => go(-1)}>
            ‹
          </button>
          <button type="button" className="lb-btn lb-zoom" data-testid="lightbox-zoom" aria-label={t("lightbox.zoomAria", { zoom: String(zoom) })} onClick={() => setZoom(nextZoom)}>
            {`${zoom}%`}
          </button>
          {onOpenOriginal && cur && (
            <button
              type="button"
              className="lb-btn lb-original"
              data-testid="lightbox-original"
              onClick={() => {
                const entry: Entry = { page: cur.page, blockId: cur.blockId, kind: "figure" };
                requestClose(false, () => onOpenOriginal(entry));
              }}
            >
              {t("lightbox.originalShort", { page: String(cur.page) })}
              <ExternalIcon />
            </button>
          )}
          <button ref={nextBtn} type="button" className="lb-btn" data-testid="lightbox-next" aria-label={t("lightbox.next")} disabled={idx === null || idx >= total - 1} onClick={() => go(1)}>
            ›
          </button>
        </div>
      </div>
    </dialog>,
    document.body,
  );
}
