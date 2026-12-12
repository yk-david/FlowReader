import { useEffect, useState } from "react";
import { useT } from "../i18n";

export type SheetKind = "segments" | "bookmarks" | "settings";

/** 문서 스크롤 비율 0~1(T23 D-3). 스크롤할 거리가 없으면 0. */
export function scrollRatio(y: number, scrollHeight: number, innerHeight: number): number {
  const max = scrollHeight - innerHeight;
  if (max <= 0) return 0;
  return Math.min(1, Math.max(0, y / max));
}

/** 상단 2.5px 진행선(상시, 장식). */
function ReadProgress() {
  const [ratio, setRatio] = useState(0);
  useEffect(() => {
    let raf = 0;
    const update = () => {
      raf = 0;
      setRatio(scrollRatio(window.scrollY, document.documentElement.scrollHeight, window.innerHeight));
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  }, []);
  return <div className="read-progress" data-testid="read-progress" aria-hidden="true" style={{ width: `${ratio * 100}%` }} />;
}

interface Props {
  page: number; // 읽은 위치(뷰포트 상단 블록의 쪽)
  total: number;
  bookmarks: number;
  hidden: boolean; // 안 C 숨김 상태
  replaced: boolean; // 선택 막대가 독 자리를 쓰는 중(DR-03 §4, 1:1 교체)
  sheet: SheetKind | null;
  onSheet: (kind: SheetKind) => void;
  onOriginal: () => void;
  onReveal: () => void;
}

/** 한 열 읽기 하단 통합 독 4칸 + 숨김 시 우하단 미니 배지(DR-04 `{page}/{total}` 경량 칩) + 상단 진행선(DR-03 §4, DEC-140 testid). */
export function ReaderDock({ page, total, bookmarks, hidden, replaced, sheet, onSheet, onOriginal, onReveal }: Props) {
  const t = useT();
  const p = String(page);
  const n = String(total);
  return (
    <>
      <ReadProgress />
      {!replaced && (
        <div className="reader-dock" data-testid="reader-dock" data-chrome-bar="dock" data-hidden={hidden ? "true" : undefined}>
          <button type="button" className="dock-slot" data-testid="dock-segments" aria-expanded={sheet === "segments"} onClick={() => onSheet("segments")}>
            <span className="dock-main">{t("dock.pageOf", { page: p, total: n })}</span>{" "}
            <span className="dock-sub">{t("dock.segments")}</span>
          </button>
          <button type="button" className="dock-slot" data-testid="bookmark-toggle" aria-expanded={sheet === "bookmarks"} onClick={() => onSheet("bookmarks")}>
            <span className="dock-main" data-testid="dock-bookmarks-count">{t("dock.bookmarks", { n: String(bookmarks) })}</span>{" "}
            <span className="dock-sub">{t("dock.bookmarksSub")}</span>
          </button>
          <button type="button" className="dock-slot" data-testid="dock-original" onClick={onOriginal}>
            <span className="dock-main">{t("dock.original")}</span>{" "}
            <span className="dock-sub">{t("dock.originalSub")}</span>
          </button>
          <button type="button" className="dock-slot" data-testid="reading-settings-toggle" aria-expanded={sheet === "settings"} onClick={() => onSheet("settings")}>
            <span className="dock-main dock-glyph" aria-hidden="true">
              {t("dock.settingsGlyph")}
            </span>{" "}
            <span className="dock-sub">{t("dock.settings")}</span>
          </button>
        </div>
      )}
      {hidden && (
        <button type="button" className="dock-mini" data-testid="dock-mini" aria-label={t("dock.miniMenuAria", { page: p })} onClick={onReveal}>
          {/* DR-04 경량 칩: 보이는 글자는 사전 키 없이 {page}/{total}(원본 필 숫자와 같은 규칙, DEC-193·200). 버튼은 투명 44px 히트 영역 */}
          <span className="mini-menu-chip">{`${p}/${n}`}</span>
        </button>
      )}
    </>
  );
}
