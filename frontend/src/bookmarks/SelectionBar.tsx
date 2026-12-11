import { useEffect, useRef, type CSSProperties } from "react";
import { useT } from "../i18n";
import { RibbonIcon } from "../ui/icons";
import type { SelectionTarget } from "./useSelectionTarget";

export const BAR_HEIGHT = 54; // 하단 독과 같은 높이(DR-03 §4, `--dock-h`)
const BOTTOM_OFFSET = 12; // 하단 독 자리(bottom: 12px + safe-area)에 1:1 교체(DR-03 §4, T23)
const preview = (s: string) => s.replace(/\s+/g, " ").trim().slice(0, 30);

/** 첫 줄이 하단 막대 자리와 겹치고 상단 자리와는 겹치지 않을 때만 상단으로 뒤집는다(DEC-098). */
function shouldFlip(t: SelectionTarget): { flip: boolean; top: number } {
  const vh = window.innerHeight;
  // 선택 중에는 상단 바가 숨김 잠금으로 표시되므로(안 C) 전환 중 위치 대신 배치 높이(52px)를 쓴다
  const headerBottom = document.querySelector<HTMLElement>(".app-top")?.offsetHeight ?? 0;
  const topY = headerBottom + 8;
  const hits = (a: number, b: number) => t.top < b && t.bottom > a;
  const bottomHit = hits(vh - BOTTOM_OFFSET - BAR_HEIGHT, vh - BOTTOM_OFFSET);
  const topHit = hits(topY, topY + BAR_HEIGHT);
  return { flip: bottomHit && !topHit, top: topY };
}

/** 본문 선택 시 하단 독 자리에 뜨는 북마크 막대(독과 1:1 교체). 알림 영역이 아니다(결과는 기존 알림 영역이 1회 알림). 시트가 열려 있으면 숨긴다(T23 D-7). */
export function SelectionBar({ target, marked, hidden, onToggle }: { target: SelectionTarget | null; marked: boolean; hidden: boolean; onToggle: () => void }) {
  const t = useT();
  const ref = useRef<HTMLDivElement>(null);
  const lastTouch = useRef(0);
  const act = useRef(onToggle);
  act.current = onToggle;
  const show = !!target && !hidden;

  // 막대를 눌러도 선택이 풀리지 않게 한다. touchstart는 passive가 아닌 원시 리스너여야 preventDefault가 동작한다.
  // touchstart를 막으면 브라우저가 click을 만들지 않으므로 touchend에서 버튼이면 직접 실행한다(click은 마우스·키보드).
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const stop = (e: Event) => {
      if (e.cancelable) e.preventDefault();
    };
    const onTouchEnd = (e: TouchEvent) => {
      if ((e.target as Element | null)?.closest('[data-testid="bookmark-selection-action"]') && e.cancelable) {
        e.preventDefault();
        lastTouch.current = Date.now();
        act.current();
      }
    };
    el.addEventListener("pointerdown", stop);
    el.addEventListener("mousedown", stop);
    el.addEventListener("touchstart", stop, { passive: false });
    el.addEventListener("touchend", onTouchEnd, { passive: false });
    return () => {
      el.removeEventListener("pointerdown", stop);
      el.removeEventListener("mousedown", stop);
      el.removeEventListener("touchstart", stop);
      el.removeEventListener("touchend", onTouchEnd);
    };
  }, [show]);

  if (!show || !target) return null;
  const { flip, top } = shouldFlip(target);
  const style: CSSProperties = flip ? { top, bottom: "auto" } : {};
  const label = t(marked ? "bookmark.remove" : "bookmark.add");
  return (
    <div ref={ref} className="selection-bar" role="group" aria-label={t("bookmark.bar.aria")} data-testid="bookmark-selection-bar" data-position={flip ? "top" : "bottom"} data-for-block={target.blockId ?? undefined} style={style}>
      {target.blockId ? (
        <>
          <span className="selection-target" data-testid="bookmark-selection-target">
            {t("bookmark.item", { page: String(target.page), preview: preview(target.text) })}
          </span>
          <button
            type="button"
            className="selection-action"
            data-testid="bookmark-selection-action"
            aria-pressed={marked}
            onClick={() => {
              if (Date.now() - lastTouch.current < 600) return; // touchend가 이미 처리함
              onToggle();
            }}
          >
            <RibbonIcon filled={marked} />
            {label}
          </button>
        </>
      ) : (
        <span className="selection-hint" data-testid="bookmark-selection-hint">
          {t("bookmark.bar.hint")}
        </span>
      )}
    </div>
  );
}
