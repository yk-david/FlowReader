import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { useT } from "../i18n";
import { BackIcon } from "../ui/icons";
import { TAP_MOVE_PX, useImmersiveChrome } from "../ui/useImmersiveChrome";
import type { PdfEngine, PdfHandle } from "./engine";
import { validPage } from "./roundtrip";

/** 배율(%) 단계. 100 = 화면 너비에 맞춤(DEC-066). */
export const ZOOMS = [100, 125, 150, 200, 300, 400] as const;
const FALLBACK_WIDTH = 360;

interface Props {
  file: File | null;
  page: number;
  total: number; // 서버가 알려 준 총 쪽수
  engine: PdfEngine;
  onBack: () => void;
  banner?: ReactNode; // 상단 1줄 바로 아래(오프라인 배너, T42). 상단이 숨으면 함께 숨는다
}

/** 탭 토글을 받는 원본 캔버스 스테이지(DR-03 §5 "원본 캔버스 빈 영역 1회 탭", T24). */
const STAGE = '[data-testid="original-view"] .orig-scroll';

/**
 * 원본 보기: 로컬 File의 한 쪽을 PDF.js로 그린다. `<` `>`는 같은 PDF의 다른 쪽을 다시 그릴 뿐 서버 요청이 없다(DEC-076).
 * DR-03 3단계(T24): 상단 1줄(읽기로 돌아가기·쪽 표시·맞춤) + 캔버스 스테이지 + 하단 플로팅 필(쪽 이동 | 확대·축소).
 * 로컬 파일이 있을 때만 상·하단 바를 화면에 고정하고 캔버스 1회 탭으로 숨긴다. 파일이 없으면 상단 1줄을 흐름 안에 두고(숨김 없음) 쪽 표시는 비우며, 쓸 수 없는 필·맞춤은 그리지 않는다(DR-04, T29).
 */
export function OriginalView({ file, page: entryPage, total, engine, onBack, banner }: Props) {
  const t = useT();
  const [page, setPage] = useState(entryPage); // 현재 보는 쪽: 진입한 쪽으로 시작해 `<` `>`로 바뀐다(복귀 지점은 AppShell의 trip이라 영향 없음)
  const [zoomIdx, setZoomIdx] = useState(0);
  const [handle, setHandle] = useState<PdfHandle | null>(null);
  const [loadErr, setLoadErr] = useState(false);
  const [renderErr, setRenderErr] = useState(false);
  // 그리기 완료는 그 요청(쪽·배율·너비·시도·문서)의 key와 함께 둔다: 새 canvas에 이전 요청의 완료가 붙지 않게 한다
  const [drawn, setDrawn] = useState<{ key: string; page: number } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [width, setWidth] = useState(0);
  const wrap = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const zoom = ZOOMS[zoomIdx];
  const renderKey = `${page}-${zoom}-${width}-${attempt}-${handle ? 1 : 0}`;
  const rendered = drawn?.key === renderKey ? drawn.page : null; // 최신 요청의 그리기가 끝났을 때만 완료
  const pageOk = validPage(page, total) && (handle === null || validPage(page, handle.numPages));
  const last = Math.min(total, handle?.numPages ?? total);
  const canNav = !!file && validPage(page, total) && pageOk;

  // 몰입 토글(DR-03 §5, T24 D-2·D-3): 탭만(스크롤 숨김 없음), 끌기 뒤 클릭 제외. 새로 들어오면 항상 표시(마운트마다 초기 상태)
  const fixedBars = !!file;
  const chrome = useImmersiveChrome({ enabled: fixedBars, sheet: false, selection: false, tapRoot: STAGE, scroll: false, dragTolerancePx: TAP_MOVE_PX });

  useEffect(() => setPage(entryPage), [entryPage]);
  const goPage = (p: number) => {
    setDrawn(null);
    setPage(p);
    if (wrap.current) {
      wrap.current.scrollTop = 0;
      wrap.current.scrollLeft = 0;
    }
  };

  useLayoutEffect(() => {
    const el = wrap.current;
    if (!el) return;
    setWidth(Math.floor(el.clientWidth));
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => setWidth(Math.floor(el.clientWidth)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // 로컬 File을 연다. 서버 요청 없음.
  useEffect(() => {
    if (!file || !validPage(page, total)) return;
    let stale = false;
    let h: PdfHandle | null = null;
    setLoadErr(false);
    setHandle(null);
    engine
      .load(file)
      .then((x) => {
        if (stale) x.destroy();
        else setHandle((h = x));
      })
      .catch(() => {
        if (!stale) setLoadErr(true);
      });
    return () => {
      stale = true;
      h?.destroy();
    };
    // page·total은 열기 조건일 뿐이라 다시 열지 않는다
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [file, engine, attempt]);

  // 쪽·배율·너비가 바뀌면 새 canvas(key)에 다시 그린다.
  useEffect(() => {
    if (!handle || !pageOk || !canvas.current) return;
    let stale = false;
    setDrawn(null);
    setRenderErr(false);
    const job = handle.render(page, canvas.current, (width || FALLBACK_WIDTH) * (zoom / 100));
    job.done
      .then((r) => {
        if (!stale) setDrawn({ key: renderKey, page: r.page });
      })
      .catch(() => {
        if (!stale) setRenderErr(true);
      });
    return () => {
      stale = true;
      job.cancel();
    };
  }, [handle, page, pageOk, zoom, width, attempt, renderKey]);

  const retry = () => {
    setRenderErr(false);
    setAttempt((n) => n + 1);
  };
  const vars = { page: String(page), total: String(total) };

  let status: React.ReactNode = null;
  if (!file) status = <p data-testid="original-error" data-kind="no-file">{t("original.noFile")}</p>;
  else if (!validPage(page, total) || (handle && !validPage(page, handle.numPages)))
    status = <p data-testid="original-error" data-kind="bad-page">{t("original.badPage", handle ? { ...vars, total: String(handle.numPages) } : vars)}</p>;
  else if (loadErr || renderErr)
    status = (
      <p data-testid="original-error" data-kind={loadErr ? "load" : "render"}>
        {t(loadErr ? "original.loadError" : "original.renderError", vars)}{" "}
        <button type="button" data-testid="original-retry" onClick={retry}>
          {t("original.retry")}
        </button>
      </p>
    );
  else if (rendered === null) status = <p data-testid="original-loading" role="status">{t("original.loading", vars)}</p>;

  const showCanvas = !!file && pageOk && !loadErr && !renderErr;
  return (
    <section
      className="original"
      data-testid="original-view"
      aria-label={t("screen.original")}
      data-bars={fixedBars ? "fixed" : "inline"}
      data-chrome={fixedBars ? (chrome.hidden ? "hidden" : "shown") : undefined}
      data-banner={banner ? "" : undefined}
    >
      {/* 상단 1줄(DR-03 §4): ← 읽기로 돌아가기 · 쪽 표시(알림은 여기 한 곳) · 맞춤. 테마·언어 메뉴 없음(DEC-152) */}
      <div className="orig-top" data-chrome-bar="top">
        <button type="button" className="reader-back orig-back" data-testid="back-to-reader" onClick={onBack}>
          <BackIcon />
          <span>{t("original.back")}</span>
        </button>
        <span className="orig-page" data-testid="original-page" aria-live="polite">
          {file ? t("original.pageShort", vars) : ""}
        </span>
        {file && (
          <button type="button" className="orig-fit" data-testid="zoom-fit" aria-label={t("original.zoomFit")} disabled={zoomIdx === 0} onClick={() => setZoomIdx(0)}>
            {t("original.fitShort")}
          </button>
        )}
      </div>
      {banner}
      {status}
      <div className="orig-scroll" ref={wrap} tabIndex={0} role="region" aria-label={t("original.canvas.aria", vars)}>
        {showCanvas && (
          <canvas
            key={renderKey}
            ref={canvas}
            data-testid="original-canvas"
            data-requested-page={page}
            data-rendered-page={rendered ?? ""}
            role="img"
            aria-label={t("original.canvas.aria", vars)}
          />
        )}
      </div>
      {/* 하단 플로팅 필(DR-03 §4): ‹ {p}/{total} › | − {zoom}% +. 쪽 숫자는 시각 표시(알림은 상단 original-page, T24 D-1) */}
      {/* 문서 없는 원본 화면(!file)에서는 쓸 수 없는 필·맞춤을 그리지 않는다(DR-04 권장안 ①, DEC-197) */}
      {file && (
        <div className="orig-pill" data-testid="original-pill" data-chrome-bar="bottom">
          <button type="button" className="pill-btn" data-testid="page-prev" aria-label={t("original.prev")} disabled={!canNav || page <= 1} onClick={() => goPage(page - 1)}>
            <span aria-hidden="true">‹</span>
          </button>
          <span className="pill-num" data-testid="original-pill-page" aria-hidden="true">
            {file ? `${page}/${total}` : ""}
          </span>
          <button type="button" className="pill-btn" data-testid="page-next" aria-label={t("original.next")} disabled={!canNav || page >= last} onClick={() => goPage(page + 1)}>
            <span aria-hidden="true">›</span>
          </button>
          <span className="pill-sep" aria-hidden="true" />
          <span className="orig-zoom" role="group" aria-label={t("original.zoom.aria")}>
            <button type="button" className="pill-btn" data-testid="zoom-out" aria-label={t("original.zoomOut")} disabled={zoomIdx === 0} onClick={() => setZoomIdx((i) => Math.max(0, i - 1))}>
              <span aria-hidden="true">−</span>
            </button>
            <span className="pill-num" data-testid="zoom-level">{zoom}%</span>
            <button type="button" className="pill-btn" data-testid="zoom-in" aria-label={t("original.zoomIn")} disabled={zoomIdx === ZOOMS.length - 1} onClick={() => setZoomIdx((i) => Math.min(ZOOMS.length - 1, i + 1))}>
              <span aria-hidden="true">+</span>
            </button>
          </span>
        </div>
      )}
    </section>
  );
}
