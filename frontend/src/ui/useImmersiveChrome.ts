import { useCallback, useEffect, useRef, useState } from "react";

/**
 * 안 C 하이브리드 몰입형 크롬(DR-03 §5, T23). 읽기 화면의 상단 바·하단 독을 읽는 동안 숨긴다.
 * 판정은 DOM과 분리한 순수 함수(아래)로 하고, 훅은 브라우저 이벤트를 이 함수들에 넘기기만 한다(Vitest로 임계값을 단언).
 */
export const HIDE_DOWN_PX = 24; // 연속 아래 스크롤 >= 24px → 숨김
export const SHOW_UP_PX = 75; // 연속 위 스크롤 >= 75px → 복귀(40px는 무시)
export const TOP_REVEAL_PX = 12; // y <= 12 → 복귀
export const BOTTOM_REVEAL_PX = 24; // maxScroll - y <= 24 → 복귀
export const TAP_AFTER_SELECTION_MS = 180; // 선택 해제 후 180ms 이내 클릭은 무시
export const PROGRAM_LOCK_MS = 300; // 프로그램 스크롤(원본 복귀·북마크·구간 이동) 뒤 300ms 숨김 잠금
/** 탭 토글에서 제외하는 조작 요소(DR-03 §5). */
export const TAP_EXCLUDE = 'button, a, input, select, label, [role="dialog"]';
/** 원본 캔버스 탭(T24 D-2, 임시값): 누른 곳에서 이 거리(px)를 넘게 움직인 뒤의 클릭(끌기·스크롤)은 탭으로 세지 않는다. 읽기 화면은 쓰지 않는다. */
export const TAP_MOVE_PX = 10;

export interface ChromeState {
  hidden: boolean;
  lastY: number; // 마지막으로 본 스크롤 위치(clamp 뒤)
  acc: number; // 현재 방향의 연속 누적(아래 +, 위 -). 방향이 바뀌면 0부터
  programUntil: number; // 이 시각 전까지 숨김 잠금(프로그램 스크롤)
  selectionClearedAt: number; // 마지막 선택 해제 시각
}

/** 숨김을 막는 잠금 3종(프로그램 스크롤 잠금은 상태의 시각으로 본다). */
export interface ChromeLocks {
  sheet: boolean; // 바텀시트 열림
  selection: boolean; // 선택 막대 활성
  focusWithin: boolean; // 상·하단 바 안에 키보드 초점
}

export const NO_LOCKS: ChromeLocks = { sheet: false, selection: false, focusWithin: false };

export function initialChrome(y = 0): ChromeState {
  return { hidden: false, lastY: Math.max(0, y), acc: 0, programUntil: -Infinity, selectionClearedAt: -Infinity };
}

export function isLocked(s: ChromeState, locks: ChromeLocks, now: number): boolean {
  return locks.sheet || locks.selection || locks.focusWithin || now < s.programUntil;
}

const shown = (s: ChromeState): ChromeState => (s.hidden || s.acc !== 0 ? { ...s, hidden: false, acc: 0 } : s);

/** 사용자 스크롤 한 번. 오버스크롤은 [0, maxScroll]로 clamp한다. */
export function scrolled(s: ChromeState, y: number, maxScroll: number, now: number, locks: ChromeLocks): ChromeState {
  const max = Math.max(0, maxScroll);
  const cy = Math.min(Math.max(y, 0), max);
  const dy = cy - s.lastY;
  let acc = s.acc;
  if (dy > 0) acc = acc < 0 ? dy : acc + dy;
  else if (dy < 0) acc = acc > 0 ? dy : acc + dy;
  const next: ChromeState = { ...s, lastY: cy, acc };
  if (cy <= TOP_REVEAL_PX || max - cy <= BOTTOM_REVEAL_PX) return { ...next, hidden: false, acc: 0 };
  if (isLocked(s, locks, now)) return { ...next, hidden: false, acc: 0 };
  if (!s.hidden && acc >= HIDE_DOWN_PX) return { ...next, hidden: true, acc: 0 };
  if (s.hidden && acc <= -SHOW_UP_PX) return { ...next, hidden: false, acc: 0 };
  return next;
}

export interface Tap {
  excluded: boolean; // 조작 요소(TAP_EXCLUDE) 위의 클릭
  selectionCollapsed: boolean; // 클릭 시점에 선택이 없음
  now: number;
}

/** 본문 빈 영역 1회 탭: 표시/숨김 토글. 잠금 중에는 숨기지 않는다. */
export function tapped(s: ChromeState, tap: Tap, locks: ChromeLocks): ChromeState {
  if (tap.excluded || !tap.selectionCollapsed) return s;
  if (tap.now - s.selectionClearedAt <= TAP_AFTER_SELECTION_MS) return s;
  if (s.hidden) return shown(s);
  if (isLocked(s, locks, tap.now)) return s;
  return { ...s, hidden: true, acc: 0 };
}

/** 선택이 풀린(또는 선택이 있는 상태에서 누르기 시작한) 시각을 기록한다. */
export function selectionCleared(s: ChromeState, now: number): ChromeState {
  return { ...s, selectionClearedAt: now };
}

/** 미니 배지 탭·잠금 시작: 즉시 복귀. */
export function revealed(s: ChromeState): ChromeState {
  return shown(s);
}

/** 프로그램 스크롤 직전: 복귀하고 300ms 동안 숨김을 잠근다. */
export function programScroll(s: ChromeState, now: number): ChromeState {
  return { ...s, hidden: false, acc: 0, programUntil: now + PROGRAM_LOCK_MS };
}

/** 누른 곳(down)과 클릭한 곳(up)의 거리가 tolerance(px)를 넘으면 끌기다(T24 D-2). 누른 곳을 모르면 끌기가 아니다. */
export function movedBeyond(down: { x: number; y: number } | null, up: { x: number; y: number }, tolerance: number): boolean {
  if (!down) return false;
  return Math.hypot(up.x - down.x, up.y - down.y) > tolerance;
}

/** 탭 대상이 조작 요소인가. */
export function isExcludedTarget(target: EventTarget | null): boolean {
  return target instanceof Element && target.closest(TAP_EXCLUDE) !== null;
}

/** 상·하단 바(`[data-chrome-bar]`) 안에 키보드 초점(:focus-visible)이 있는가. */
export function barHasKeyboardFocus(doc: Document = document): boolean {
  const a = doc.activeElement;
  if (!(a instanceof Element) || !a.closest("[data-chrome-bar]")) return false;
  try {
    return a.matches(":focus-visible");
  } catch {
    return false;
  }
}

const now = () => (typeof performance !== "undefined" ? performance.now() : Date.now());

/**
 * 브라우저 연결. `enabled`가 false면(읽기 화면이 아님·문서 없음) 항상 표시.
 * `tapRoot`: 탭 토글을 받을 영역(읽기 본문 영역) 선택자. 그 밖(시트 백드롭·머리글 등)의 클릭은 토글하지 않는다.
 * `scroll`(기본 true): 스크롤 방향 숨김·복귀를 쓴다. 원본 보기는 탭 토글만 쓴다(T24, DR-03 §5 스크롤 규칙은 읽기 화면만).
 * `dragTolerancePx`(기본 없음): 주면 누른 곳에서 그만큼 넘게 움직인 클릭은 탭이 아니다(원본 캔버스, T24 D-2). 읽기 화면은 주지 않는다.
 */
export function useImmersiveChrome({
  enabled,
  sheet,
  selection,
  tapRoot,
  scroll = true,
  dragTolerancePx,
}: {
  enabled: boolean;
  sheet: boolean;
  selection: boolean;
  tapRoot: string;
  scroll?: boolean;
  dragTolerancePx?: number;
}) {
  const state = useRef<ChromeState>(initialChrome());
  const [hidden, setHidden] = useState(false);
  const locks = useRef<ChromeLocks>(NO_LOCKS);
  locks.current = { sheet, selection, focusWithin: false };

  const commit = useCallback((next: ChromeState) => {
    state.current = next;
    setHidden(next.hidden);
  }, []);
  const currentLocks = (): ChromeLocks => ({ ...locks.current, focusWithin: barHasKeyboardFocus() });

  // 잠금이 시작되면 즉시 복귀(숨기지 않음)
  useEffect(() => {
    if (enabled && (sheet || selection)) commit(revealed(state.current));
  }, [enabled, sheet, selection, commit]);

  useEffect(() => {
    if (!enabled) {
      commit(initialChrome(window.scrollY));
      return;
    }
    state.current = { ...state.current, lastY: Math.max(0, window.scrollY), acc: 0 };
    let selected = !(window.getSelection()?.isCollapsed ?? true);
    let down: { x: number; y: number } | null = null; // 마지막 누른 곳(끌기 판정용)
    const onScroll = () => {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      commit(scrolled(state.current, window.scrollY, max, now(), currentLocks()));
    };
    const onSelection = () => {
      const has = !(window.getSelection()?.isCollapsed ?? true);
      if (selected && !has) commit(selectionCleared(state.current, now()));
      selected = has;
    };
    // 선택이 있는 채로 누르기 시작하면 그 누름이 선택을 푼다: 이어지는 click은 토글하지 않는다
    const onPointerDown = (e: PointerEvent) => {
      down = { x: e.clientX, y: e.clientY };
      if (!(window.getSelection()?.isCollapsed ?? true)) commit(selectionCleared(state.current, now()));
    };
    const onClick = (e: MouseEvent) => {
      const t = e.target;
      if (!(t instanceof Element) || !t.closest(tapRoot)) return;
      if (dragTolerancePx !== undefined && movedBeyond(down, { x: e.clientX, y: e.clientY }, dragTolerancePx)) return; // 끌기·스크롤 뒤 클릭
      down = null;
      const tap: Tap = { excluded: isExcludedTarget(t), selectionCollapsed: window.getSelection()?.isCollapsed ?? true, now: now() };
      commit(tapped(state.current, tap, currentLocks()));
    };
    // 키보드 초점이 바 안으로 들어오면 숨김 해제(:focus-within, DR-03 §6)
    const onFocusIn = () => {
      if (barHasKeyboardFocus()) commit(revealed(state.current));
    };
    if (scroll) window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("selectionchange", onSelection);
    document.addEventListener("pointerdown", onPointerDown, true);
    document.addEventListener("click", onClick);
    document.addEventListener("focusin", onFocusIn);
    return () => {
      window.removeEventListener("scroll", onScroll);
      document.removeEventListener("selectionchange", onSelection);
      document.removeEventListener("pointerdown", onPointerDown, true);
      document.removeEventListener("click", onClick);
      document.removeEventListener("focusin", onFocusIn);
    };
  }, [enabled, tapRoot, scroll, dragTolerancePx, commit]);

  const reveal = useCallback(() => commit(revealed(state.current)), [commit]);
  const markProgramScroll = useCallback(() => commit(programScroll(state.current, now())), [commit]);
  /** 본문 위에 무엇이 끼어들어 스크롤 값만 바뀐 뒤: 지금 위치를 기준으로 삼는다. 사용자의 스크롤로 세지 않아 바가 숨거나 나타나지 않는다(T42). */
  const rebase = useCallback(() => {
    state.current = { ...state.current, lastY: Math.max(0, window.scrollY), acc: 0 };
  }, []);
  return { hidden: enabled && hidden, reveal, markProgramScroll, rebase };
}
