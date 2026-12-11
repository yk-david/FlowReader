// M(jsdom): 쪽 머리 버튼(T15)·북마크 표식 마크업(T16, DEC-097). 인수 증거 아님, 인수는 e2e R.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { segmentFixture } from "../fixtures";
import { SettingsProvider } from "../settings/SettingsContext";
import { ReaderView } from "./ReaderView";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(cleanup);

function draw(lang: "ko" | "en", marked: string[] = []) {
  localStorage.setItem("flowreader.lang", lang);
  const open = vi.fn();
  const toggle = vi.fn();
  render(
    <SettingsProvider>
      <ReaderView segment={segmentFixture()} onOpenOriginal={open} bookmarked={new Set(marked)} onToggleBookmark={toggle} />
    </SettingsProvider>,
  );
  return { open, toggle };
}

test("q_ui_pageentry_1 mock: one page button per text page inside the page head; none on the no-text page; kind and label", () => {
  const { open } = draw("ko");
  const heads = [...document.querySelectorAll(".reader section.page")];
  expect(heads.map((s) => s.getAttribute("data-page"))).toEqual(["1", "2", "3", "4"]);
  const pageBtns = (s: Element) => s.querySelectorAll('[data-entry-kind="page"]');
  expect(heads.map((s) => pageBtns(s).length)).toEqual([1, 1, 0, 1]);
  for (const s of heads) if (pageBtns(s).length) expect(s.querySelector(".page-head")!.contains(pageBtns(s)[0])).toBe(true);
  expect(heads[2].querySelectorAll('[data-entry-kind="no-text"]').length).toBe(1);
  const b = pageBtns(heads[1])[0] as HTMLElement;
  expect(b.textContent).toBe("원본 2쪽 보기");
  expect(b.getAttribute("aria-label")).toBeNull();
  expect(b.hasAttribute("data-for-block")).toBe(false);
  fireEvent.click(b);
  expect(open).toHaveBeenCalledWith({ page: 2, blockId: null, kind: "page" });
  expect(screen.getAllByTestId("page-mark").map((e) => e.textContent)).toEqual(["1쪽", "2쪽", "3쪽", "4쪽"]);
});

test("q_ui_pageentry_1 mock: page button label follows the language (en)", () => {
  draw("en");
  expect(document.querySelector('section.page[data-page="4"] [data-entry-kind="page"]')!.textContent).toBe("View original page 4");
});

test.each([["ko", "북마크됨: 넷째 쪽 문단 (누르면 해제)", "북마크됨"], ["en", "Bookmarked: 넷째 쪽 문단 (press to remove)", "Bookmarked"]] as const)("q_ui_selbm_1 mock: no per-paragraph toggle; marked paragraph has a badge mark with aria-label, decorative icon, visible badge text (DEC-141) (%s)", (lang, label, badge) => {
  const { toggle } = draw(lang, ["d:p4:b0"]);
  expect(screen.queryAllByTestId("bookmark-toggle-block")).toHaveLength(0); // T16: 문단마다 버튼 0
  const marks = screen.getAllByTestId("bookmark-mark");
  expect(marks).toHaveLength(1); // 북마크 수 = 표식 수
  const m = marks[0];
  expect(m.getAttribute("data-for-block")).toBe("d:p4:b0");
  expect(m.getAttribute("aria-label")).toBe(label);
  expect(m.textContent).toBe(badge); // DEC-141(DR-03 §4): DEC-097의 "보이는 글자 없음"을 배지 글자 `북마크됨`/`Bookmarked`로 대체
  expect(m.getAttribute("aria-label")!.startsWith(badge)).toBe(true); // 접근성 이름이 보이는 글자를 포함(WCAG 2.5.3)
  expect(m.nextElementSibling!.getAttribute("data-block-id")).toBe("d:p4:b0"); // 문단 바로 앞 형제
  const svg = m.querySelector("svg")!;
  expect(svg.getAttribute("aria-hidden")).toBe("true");
  expect(svg.getAttribute("focusable")).toBe("false");
  expect(svg.querySelector("title")).toBeNull();
  expect(svg.getAttribute("data-filled")).toBe("true");
  fireEvent.click(m);
  expect(toggle).toHaveBeenCalledTimes(1);
  expect(toggle.mock.calls[0][0].blockId).toBe("d:p4:b0");
});
