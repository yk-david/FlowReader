// M(jsdom): T27 재작업 2(K14) 바텀시트가 열린 동안 뒤 본문 스크롤 잠금. 인수 증거 아님 — 인수는 e2e/test_t27_search_segments.py(R)와 PO 실기기.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, expect, test } from "vitest";
import { SettingsProvider } from "../settings/SettingsContext";
import { BottomSheet } from "./BottomSheet";
import { lockScroll, SCROLL_LOCK_ATTR, SCROLL_LOCK_GUTTER, scrollLockCount } from "./scrollLock";

const root = () => document.documentElement;

function touchmove(target: Element) {
  const e = new Event("touchmove", { bubbles: true, cancelable: true });
  target.dispatchEvent(e);
  return e.defaultPrevented;
}

afterEach(() => {
  cleanup();
  root().removeAttribute("data-lightbox");
  window.scrollTo(0, 0);
});

function Sheet({ onClose = () => {} }: { onClose?: () => void }) {
  return (
    <SettingsProvider storage={null}>
      <BottomSheet testId="sheet-search" label="search" onClose={onClose}>
        <ul data-testid="list">
          <li>a</li>
        </ul>
      </BottomSheet>
    </SettingsProvider>
  );
}

test("t27_k14_sheet_open_locks_document_scroll_and_close_releases_keeping_position (mock)", () => {
  window.scrollTo(0, 1234);
  Object.defineProperty(window, "scrollY", { configurable: true, value: 1234 });
  const { unmount } = render(<Sheet />);
  // 열림: 루트 잠금 속성(overflow: hidden) + 횟수 1, 스크롤 위치는 그대로
  expect(root().hasAttribute(SCROLL_LOCK_ATTR)).toBe(true);
  expect(scrollLockCount()).toBe(1);
  expect(window.scrollY).toBe(1234);
  // 백드롭에서 시작한 터치 이동은 막고, 시트 안(목록) 터치 이동은 막지 않는다
  expect(touchmove(screen.getByTestId("sheet-backdrop"))).toBe(true);
  expect(touchmove(document.body)).toBe(true);
  expect(touchmove(screen.getByTestId("list"))).toBe(false);
  unmount();
  // 닫힘: 잠금 해제, 위치 그대로(잠금이 문서 위치를 바꾸지 않으므로 맨 위로 튀지 않음), 터치 가드 해제
  expect(root().hasAttribute(SCROLL_LOCK_ATTR)).toBe(false);
  expect(scrollLockCount()).toBe(0);
  expect(window.scrollY).toBe(1234);
  expect(touchmove(document.body)).toBe(false);
  Object.defineProperty(window, "scrollY", { configurable: true, value: 0 });
});

test("t27_k14_sheet_css_contains_overscroll_and_root_lock_rule (mock)", () => {
  const css = readFileSync(resolve(import.meta.dirname, "../styles.css"), "utf-8");
  expect(css).toMatch(/:root\[data-scroll-lock\]\s*\{[^}]*overflow:\s*hidden/);
  expect(css).toMatch(/\n\.sheet \{[^}]*overscroll-behavior:\s*contain/);
});

test("t27_k14_nested_locks_release_only_at_last_and_do_not_touch_lightbox_lock (mock)", () => {
  const a = lockScroll();
  const b = lockScroll();
  root().setAttribute("data-lightbox", "open"); // 라이트박스 잠금(별도 속성)
  a();
  a(); // 같은 해제를 두 번 불러도 한 번만 센다
  expect(scrollLockCount()).toBe(1);
  expect(root().hasAttribute(SCROLL_LOCK_ATTR)).toBe(true);
  b();
  expect(scrollLockCount()).toBe(0);
  expect(root().hasAttribute(SCROLL_LOCK_ATTR)).toBe(false);
  expect(root().getAttribute("data-lightbox")).toBe("open"); // 시트 해제가 라이트박스 잠금을 풀지 않는다
});

test("t27_k14_sheet_close_button_and_backdrop_release_lock (mock)", () => {
  let open = true;
  const { rerender } = render(<Sheet onClose={() => (open = false)} />);
  fireEvent.click(screen.getByTestId("sheet-backdrop"));
  expect(open).toBe(false);
  rerender(<SettingsProvider storage={null}>{null}</SettingsProvider>);
  expect(root().hasAttribute(SCROLL_LOCK_ATTR)).toBe(false);
});

// T27 재개 1(T28 라운드 1 K9, DEC-249): 스크롤바 자리는 잠그기 직전 일반 스크롤바가 폭을 차지했을 때만 남긴다
function withClientWidth(w: number, fn: () => void) {
  const d = Object.getOwnPropertyDescriptor(Element.prototype, "clientWidth")!;
  Object.defineProperty(root(), "clientWidth", { configurable: true, get: () => w });
  try {
    fn();
  } finally {
    delete (root() as unknown as Record<string, unknown>).clientWidth;
    expect(Object.getOwnPropertyDescriptor(Element.prototype, "clientWidth")).toEqual(d);
  }
}

test("t27_k14_overlay_or_hidden_scrollbar_lock_reserves_no_gutter (mock)", () => {
  withClientWidth(window.innerWidth, () => {
    const release = lockScroll();
    expect(root().getAttribute(SCROLL_LOCK_ATTR)).toBe("");
    release();
    expect(root().hasAttribute(SCROLL_LOCK_ATTR)).toBe(false);
  });
});

test("t27_k14_classic_scrollbar_lock_reserves_gutter (mock)", () => {
  withClientWidth(window.innerWidth - 15, () => {
    const release = lockScroll();
    expect(root().getAttribute(SCROLL_LOCK_ATTR)).toBe(SCROLL_LOCK_GUTTER);
    // 중첩 잠금은 첫 잠금의 값을 바꾸지 않는다(잠긴 뒤에는 스크롤바가 없어 다시 재면 틀린다)
    const inner = lockScroll();
    expect(root().getAttribute(SCROLL_LOCK_ATTR)).toBe(SCROLL_LOCK_GUTTER);
    inner();
    release();
    expect(root().hasAttribute(SCROLL_LOCK_ATTR)).toBe(false);
  });
});

test("t27_k14_css_reserves_gutter_only_for_gutter_value (mock)", () => {
  const css = readFileSync(resolve(import.meta.dirname, "../styles.css"), "utf-8");
  const base = css.match(/:root\[data-scroll-lock\]\s*\{([^}]*)\}/);
  expect(base?.[1]).toMatch(/overflow:\s*hidden/);
  expect(base?.[1]).not.toMatch(/scrollbar-gutter/);
  expect(css).toMatch(/:root\[data-scroll-lock="gutter"\]\s*\{[^}]*scrollbar-gutter:\s*stable/);
});
