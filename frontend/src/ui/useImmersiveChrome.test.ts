// M(T23 K2): 안 C 판정 함수의 임계값을 각각 따로 단언한다. 실제 스크롤·탭·선택은 e2e(R, e2e/test_dr03_immersive.py).
import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test } from "vitest";
import {
  BOTTOM_REVEAL_PX,
  HIDE_DOWN_PX,
  NO_LOCKS,
  PROGRAM_LOCK_MS,
  SHOW_UP_PX,
  TAP_AFTER_SELECTION_MS,
  TAP_EXCLUDE,
  TAP_MOVE_PX,
  TOP_REVEAL_PX,
  initialChrome,
  isExcludedTarget,
  movedBeyond,
  programScroll,
  revealed,
  scrolled,
  selectionCleared,
  tapped,
  useImmersiveChrome,
  type ChromeLocks,
  type ChromeState,
} from "./useImmersiveChrome";

const MAX = 5000; // 충분히 긴 문서(최상단·최하단 복귀 구간 밖에서 시험)
const START = 1000;
const at = (y = START) => initialChrome(y);
/** 같은 시각에 y를 차례로 지나간다. */
const run = (s: ChromeState, ys: number[], locks: ChromeLocks = NO_LOCKS, now = 10_000) => ys.reduce((acc, y) => scrolled(acc, y, MAX, now, locks), s);
const hiddenAt = () => run(at(), [START + 30]); // 숨김 상태 만들기
const tap = (now = 10_000, over: Partial<{ excluded: boolean; selectionCollapsed: boolean }> = {}) => ({ excluded: false, selectionCollapsed: true, now, ...over });

describe("dr03_t23_k2 mock: useImmersiveChrome thresholds (DR-03 §5)", () => {
  test("constants are the DR-03 values", () => {
    expect([HIDE_DOWN_PX, SHOW_UP_PX, TOP_REVEAL_PX, BOTTOM_REVEAL_PX, TAP_AFTER_SELECTION_MS, PROGRAM_LOCK_MS]).toEqual([24, 75, 12, 24, 180, 300]);
    expect(TAP_EXCLUDE).toBe('button, a, input, select, label, [role="dialog"]');
  });

  test("down 23px keeps the chrome shown", () => {
    expect(run(at(), [START + 23]).hidden).toBe(false);
    expect(run(at(), [START + 10, START + 23]).hidden).toBe(false); // 여러 번에 나눠도 누적 23
  });

  test("down 24px hides the chrome", () => {
    expect(run(at(), [START + 24]).hidden).toBe(true);
    expect(run(at(), [START + 12, START + 24]).hidden).toBe(true); // 연속 누적 24
  });

  test("direction change resets the opposite accumulation to 0", () => {
    // 아래 20 → 위 5 → 아래 20: 아래 누적은 20부터 다시(합 35가 아님) → 숨기지 않음
    const s = run(at(), [START + 20, START + 15, START + 35]);
    expect(s.hidden).toBe(false);
    expect(s.acc).toBe(20);
    // 숨김 상태에서 위 50 → 아래 10 → 위 50: 위 누적은 50부터 다시 → 복귀하지 않음
    const h = run(hiddenAt(), [START - 20, START - 10, START - 60]);
    expect(h.hidden).toBe(true);
    expect(h.acc).toBe(-50);
  });

  test("overscroll is clamped to [0, maxScroll]", () => {
    const s = scrolled(at(MAX - 100), MAX + 300, MAX, 0, NO_LOCKS); // 고무줄 스크롤로 max를 넘는 값
    expect(s.lastY).toBe(MAX);
    const t = scrolled(at(100), -80, MAX, 0, NO_LOCKS);
    expect(t.lastY).toBe(0);
  });

  test("up 40px is ignored while hidden", () => {
    const s = run(hiddenAt(), [START + 30 - 40]);
    expect(s.hidden).toBe(true);
  });

  test("up 75px reveals while hidden (74px does not)", () => {
    expect(run(hiddenAt(), [START + 30 - 74]).hidden).toBe(true);
    expect(run(hiddenAt(), [START + 30 - 75]).hidden).toBe(false);
    expect(run(hiddenAt(), [START + 30 - 40, START + 30 - 75]).hidden).toBe(false); // 40 다음 35 더: 연속 위 75
  });

  test("y <= 12 reveals (top)", () => {
    // 위 75 규칙과 섞이지 않게 숨김 상태에서 y=20부터 조금씩(누적 위 < 75) 올린다
    const h: ChromeState = { ...initialChrome(20), hidden: true };
    expect(scrolled(h, 13, MAX, 0, NO_LOCKS).hidden).toBe(true); // 13은 숨김 유지
    expect(scrolled(h, 12, MAX, 0, NO_LOCKS).hidden).toBe(false); // 12는 복귀
  });

  test("maxScroll - y <= 24 reveals (bottom)", () => {
    const h: ChromeState = { ...initialChrome(MAX - 30), hidden: true };
    expect(scrolled(h, MAX - 25, MAX, 0, NO_LOCKS).hidden).toBe(true);
    expect(scrolled(h, MAX - 24, MAX, 0, NO_LOCKS).hidden).toBe(false);
  });

  test("tap on an empty body area toggles shown -> hidden -> shown", () => {
    const a = tapped(at(), tap(), NO_LOCKS);
    expect(a.hidden).toBe(true);
    expect(tapped(a, tap(), NO_LOCKS).hidden).toBe(false);
  });

  test("tap on a control (button, a, input, select, label, dialog) does not toggle", () => {
    expect(tapped(at(), tap(10_000, { excluded: true }), NO_LOCKS).hidden).toBe(false);
    expect(tapped(hiddenAt(), tap(10_000, { excluded: true }), NO_LOCKS).hidden).toBe(true);
    document.body.innerHTML =
      '<div id="r"><p id="p">글</p><button id="b"><span id="bs">x</span></button><a id="a" href="#">a</a><input id="i"><select id="s"></select><label id="l">l</label><div role="dialog"><p id="dp">d</p></div></div>';
    const q = (id: string) => document.getElementById(id);
    expect(isExcludedTarget(q("p"))).toBe(false);
    expect(isExcludedTarget(q("r"))).toBe(false);
    for (const id of ["b", "bs", "a", "i", "s", "l", "dp"]) expect(isExcludedTarget(q(id)), id).toBe(true);
  });

  test("tap while text is selected is ignored", () => {
    expect(tapped(at(), tap(10_000, { selectionCollapsed: false }), NO_LOCKS).hidden).toBe(false);
    expect(tapped(hiddenAt(), tap(10_000, { selectionCollapsed: false }), NO_LOCKS).hidden).toBe(true);
  });

  test("tap 179ms after the selection is cleared is ignored; 181ms after it toggles", () => {
    const s = selectionCleared(at(), 1000);
    expect(tapped(s, tap(1179), NO_LOCKS).hidden).toBe(false);
    expect(tapped(s, tap(1181), NO_LOCKS).hidden).toBe(true);
  });

  test("mini badge tap reveals at once", () => {
    const h = hiddenAt();
    expect(h.hidden).toBe(true);
    expect(revealed(h).hidden).toBe(false);
  });

  test("lock: open sheet prevents hiding (scroll and tap)", () => {
    const locks = { ...NO_LOCKS, sheet: true };
    expect(run(at(), [START + 200], locks).hidden).toBe(false);
    expect(tapped(at(), tap(), locks).hidden).toBe(false);
  });

  test("lock: active selection bar prevents hiding", () => {
    const locks = { ...NO_LOCKS, selection: true };
    expect(run(at(), [START + 200], locks).hidden).toBe(false);
    expect(tapped(at(), tap(), locks).hidden).toBe(false);
  });

  test("lock: keyboard focus inside a bar (:focus-within) prevents hiding", () => {
    const locks = { ...NO_LOCKS, focusWithin: true };
    expect(run(at(), [START + 200], locks).hidden).toBe(false);
    expect(tapped(at(), tap(), locks).hidden).toBe(false);
  });

  test("lock: program scroll keeps the chrome shown for 300ms (299ms locked, 301ms released)", () => {
    const p = programScroll(hiddenAt(), 1000);
    expect(p.hidden).toBe(false); // 프로그램 스크롤 = 복귀
    const at299 = scrolled(p, START + 400, MAX, 1299, NO_LOCKS); // 착지 스크롤(큰 이동)도 잠금 중이면 숨기지 않음
    expect(at299.hidden).toBe(false);
    expect(at299.acc).toBe(0);
    const at301 = scrolled(at299, START + 430, MAX, 1301, NO_LOCKS); // 잠금 해제 뒤 아래 30
    expect(at301.hidden).toBe(true);
  });
});

// M(T24 K4): 원본 캔버스용 설정(스크롤 숨김 없음 + 끌기 제외)을 더해도 읽기 화면 설정(기본값)은 그대로다.
describe("dr03_t24_k4 mock: original canvas options (scroll off, drag tolerance) and unchanged reader defaults", () => {
  const setScrollY = (y: number) => Object.defineProperty(window, "scrollY", { configurable: true, value: y });
  const press = (el: Element, x: number) => el.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, clientX: x, clientY: 0 }));
  const click = (el: Element, x: number) => el.dispatchEvent(new MouseEvent("click", { bubbles: true, clientX: x, clientY: 0 }));
  let stage: HTMLDivElement;
  beforeEach(() => {
    stage = document.createElement("div");
    stage.id = "stage";
    document.body.appendChild(stage);
    setScrollY(0);
    Object.defineProperty(document.documentElement, "scrollHeight", { configurable: true, value: MAX });
  });
  afterEach(() => {
    cleanup();
    stage.remove();
    setScrollY(0);
  });

  test("TAP_MOVE_PX is 10 and movedBeyond counts only distances over it", () => {
    expect(TAP_MOVE_PX).toBe(10);
    expect(movedBeyond({ x: 0, y: 0 }, { x: 6, y: 8 }, TAP_MOVE_PX)).toBe(false); // 10px
    expect(movedBeyond({ x: 0, y: 0 }, { x: 11, y: 0 }, TAP_MOVE_PX)).toBe(true);
    expect(movedBeyond(null, { x: 500, y: 0 }, TAP_MOVE_PX)).toBe(false);
  });

  test("original options: scrolling never hides; a tap toggles; a click after a drag over 10px does not", () => {
    const { result } = renderHook(() => useImmersiveChrome({ enabled: true, sheet: false, selection: false, tapRoot: "#stage", scroll: false, dragTolerancePx: TAP_MOVE_PX }));
    act(() => {
      setScrollY(1000);
      window.dispatchEvent(new Event("scroll"));
    });
    expect(result.current.hidden).toBe(false); // 스크롤 방향 숨김은 읽기 화면만
    act(() => {
      press(stage, 100);
      click(stage, 111);
    });
    expect(result.current.hidden).toBe(false); // 끌기 뒤 클릭
    act(() => {
      press(stage, 100);
      click(stage, 104);
    });
    expect(result.current.hidden).toBe(true);
    act(() => click(stage, 0));
    expect(result.current.hidden).toBe(false);
  });

  test("reader defaults: scroll hiding still works and a click after pointer movement still toggles (no drag rule)", () => {
    const { result } = renderHook(() => useImmersiveChrome({ enabled: true, sheet: false, selection: false, tapRoot: "#stage" }));
    act(() => {
      setScrollY(1000);
      window.dispatchEvent(new Event("scroll"));
    });
    expect(result.current.hidden).toBe(true); // 아래 >= 24px
    act(() => {
      press(stage, 100);
      click(stage, 300);
    });
    expect(result.current.hidden).toBe(false); // 읽기 화면 탭 판정 불변(이동 거리 무관)
  });
});
