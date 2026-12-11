// M(T22): 머리글 팝오버 트리거·패널의 속성과 상태만 확인한다(인수 증거 아님).
// jsdom은 popover 열기(showPopover·popovertarget 호출)를 구현하지 않으므로 실제 열림·닫힘·잘림은 e2e(R, e2e/test_dr03_immersive.py)에서 판정한다.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import App from "../App";
import { DICTS } from "../i18n";
import { menuItem } from "./menuTestUtils";

beforeEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
  window.matchMedia = ((q: string) => ({ matches: q === "", addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(cleanup);

test("q_ui_design_1 mock (T22 K2·K3): two triggers target native popover=auto panels holding the existing groups", () => {
  render(<App />);
  const top = document.querySelector(".app-top") as HTMLElement;
  const theme = screen.getByTestId("theme-menu-trigger");
  const lang = screen.getByTestId("lang-menu-trigger");
  expect(top.contains(theme) && top.contains(lang)).toBe(true);
  expect(theme.textContent).toBe("화면 모드");
  expect(lang.textContent).toBe("언어");
  for (const [trigger, id, group] of [
    [theme, "theme-menu", "theme-group"],
    [lang, "lang-menu", "lang-group"],
  ] as const) {
    expect(trigger.getAttribute("popovertarget")).toBe(id);
    const panel = document.getElementById(id) as HTMLElement;
    expect(panel.getAttribute("popover")).toBe("auto");
    const g = within(panel).getByTestId(group);
    expect(g.getAttribute("role")).toBe("group");
  }
  expect(screen.getByTestId("theme-group").querySelectorAll("button[data-value]").length).toBe(3);
  expect(screen.getByTestId("lang-group").querySelectorAll("button[data-value]").length).toBe(2);
  // role="menu"·aria-haspopup 사용 0 (DR-03 §6)
  expect(document.querySelectorAll('[role="menu"], [role="menuitem"], [aria-haspopup]').length).toBe(0);
});

test("q_ui001_1 q_ui002_1 mock (T22 K3): current item has aria-pressed=true and the only check icon; choice moves both", () => {
  render(<App />);
  const pressed = (group: string) =>
    Array.from(screen.getByTestId(group).querySelectorAll("button")).map((b) => [b.dataset.value, b.getAttribute("aria-pressed"), b.querySelectorAll("svg[aria-hidden='true']").length]);
  expect(pressed("theme-group")).toEqual([
    ["system", "true", 1],
    ["light", "false", 0],
    ["dark", "false", 0],
  ]);
  expect(pressed("lang-group")).toEqual([
    ["ko", "true", 1],
    ["en", "false", 0],
  ]);
  fireEvent.click(menuItem("어둡게"));
  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(pressed("theme-group")).toEqual([
    ["system", "false", 0],
    ["light", "false", 0],
    ["dark", "true", 1],
  ]);
  fireEvent.click(menuItem("English"));
  expect(document.documentElement.lang).toBe("en");
  expect(screen.getByTestId("theme-menu-trigger").textContent).toBe("Appearance");
  expect(screen.getByTestId("lang-menu-trigger").textContent).toBe("Language");
  expect(pressed("lang-group")).toEqual([
    ["ko", "false", 0],
    ["en", "true", 1],
  ]);
  // 언어 버튼의 lang 속성 유지
  expect(screen.getByTestId("lang-group").querySelector('[data-value="ko"]')?.getAttribute("lang")).toBe("ko");
});

test("q_ui002_1 unit (T22 K7): five new keys carry the DR-03 §7 text in ko and en", () => {
  const want = {
    "header.themeMenu": ["화면 모드", "Appearance"],
    "header.langMenu": ["언어", "Language"],
    "open.headline": ["PDF를 한 열로 편하게", "Read PDFs in one clean column"],
    "open.chip.limit": ["PDF 전용 · 최대 30MB", "PDF only · up to 30 MB"],
    "open.chip.chunk": ["5쪽씩 빠른 변환", "Fast 5-page chunks"],
  } as const;
  for (const [k, [ko, en]] of Object.entries(want)) {
    expect(DICTS.ko[k as keyof typeof DICTS.ko]).toBe(ko);
    expect(DICTS.en[k as keyof typeof DICTS.en]).toBe(en);
  }
});

test("q_ui_notice_1 mock (T22 K5·K6): open card has headline, two text chips, primary button and the notice inside a box; no drag-and-drop", () => {
  render(<App />);
  const card = document.querySelector(".open-card") as HTMLElement;
  expect(within(card).getByText("PDF를 한 열로 편하게")).toBeTruthy();
  expect(within(card).getByTestId("choose-file")).toBeTruthy();
  expect(screen.getByTestId("open-chip-limit").textContent).toBe("PDF 전용 · 최대 30MB");
  expect(screen.getByTestId("open-chip-chunk").textContent).toBe("5쪽씩 빠른 변환");
  const notice = screen.getByTestId("open-retention-notice");
  expect(notice.closest(".open-notice-box")).not.toBeNull();
  expect(notice.getAttribute("role")).toBeNull();
  expect(notice.getAttribute("aria-live")).toBeNull();
  expect(document.querySelectorAll('[role="status"]').length).toBe(1);
  expect(document.querySelector(".open-art")?.getAttribute("aria-hidden")).toBe("true");
  expect(screen.getByRole("heading", { level: 2, name: "문서 열기" })).toBeTruthy(); // D-3: h2 유지
});
