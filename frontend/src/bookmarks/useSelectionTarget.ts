import { useCallback, useEffect, useState } from "react";

/** 본문 선택이 가리키는 북마크 대상(DEC-097·098). `blockId`가 null이면 문단이 하나도 닿지 않은 선택(제목·캡션·그림만). */
export interface SelectionTarget {
  blockId: string | null;
  page: number;
  text: string;
  /** 선택 첫 줄의 뷰포트 상단·하단(막대와 겹침 판정용). 스크롤하면 갱신한다. */
  top: number;
  bottom: number;
}

export const SELECTION_DEBOUNCE_MS = 150;

function readTarget(): SelectionTarget | null {
  const sel = window.getSelection();
  if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return null;
  const body = document.querySelector('[data-testid="reader-body"]');
  if (!body) return null;
  const range = sel.getRangeAt(0);
  if (!body.contains(range.startContainer) || !body.contains(range.endContainer)) return null;
  const first = Array.from(body.querySelectorAll<HTMLElement>('p[data-kind="paragraph"]')).find((p) => range.intersectsNode(p));
  const rect = firstLineRect(range);
  if (!first) return { blockId: null, page: 0, text: "", top: rect.top, bottom: rect.bottom };
  return { blockId: first.dataset.blockId ?? null, page: Number(first.dataset.page ?? 0), text: first.textContent ?? "", top: rect.top, bottom: rect.bottom };
}

function firstLineRect(range: Range): { top: number; bottom: number } {
  // jsdom에는 Range 사각형 API가 없어 선택적으로 호출한다
  const r = range.getClientRects?.()[0] ?? range.getBoundingClientRect?.();
  return { top: r?.top ?? 0, bottom: r?.bottom ?? 0 };
}

/**
 * `selectionchange`를 150ms 지연해 읽는다. 선택이 접히거나 본문 밖이면 null.
 * 대상은 선택 범위가 닿는 문단 중 문서 순서 첫 번째(시작 문단)다. `enabled`가 false(읽기 화면이 아님)면 상태를 비운다.
 */
export function useSelectionTarget(enabled: boolean): { target: SelectionTarget | null; clear: () => void } {
  const [target, setTarget] = useState<SelectionTarget | null>(null);

  useEffect(() => {
    if (!enabled) {
      setTarget(null);
      return;
    }
    let timer: ReturnType<typeof setTimeout> | undefined;
    const onChange = () => {
      clearTimeout(timer);
      timer = setTimeout(() => setTarget(readTarget()), SELECTION_DEBOUNCE_MS);
    };
    document.addEventListener("selectionchange", onChange);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("selectionchange", onChange);
    };
  }, [enabled]);

  // 스크롤하면 첫 줄 위치만 다시 잰다(선택·대상은 그대로)
  const active = target !== null;
  useEffect(() => {
    if (!active) return;
    let raf = 0;
    const update = () => {
      raf = 0;
      const sel = window.getSelection();
      if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return;
      const r = firstLineRect(sel.getRangeAt(0));
      setTarget((t) => (t && (t.top !== r.top || t.bottom !== r.bottom) ? { ...t, top: r.top, bottom: r.bottom } : t));
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(update);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  }, [active]);

  const clear = useCallback(() => {
    window.getSelection()?.removeAllRanges();
    setTarget(null);
  }, []);

  return { target, clear };
}
