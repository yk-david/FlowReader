// 컴포넌트 단위 테스트(가짜 저장소·가짜 matchMedia = M). 인수 증거 아님.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { menuItem } from "../settings/menuTestUtils";
import { afterEach, beforeEach, expect, test } from "vitest";
import App from "../App";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";
import type { StorageLike } from "../settings/settings";

function setMedia(dark: boolean) {
  window.matchMedia = ((q: string) => ({
    matches: dark && q.includes("dark"),
    addEventListener() {},
    removeEventListener() {},
  })) as unknown as typeof window.matchMedia;
}
beforeEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
  setMedia(false);
});
afterEach(cleanup);

test("q_ui001_1 mock: no stored value follows device dark, manual choice applies at once and is stored", () => {
  setMedia(true);
  render(<App />);
  expect(document.documentElement.dataset.theme).toBe("dark");
  fireEvent.click(menuItem("밝게"));
  expect(document.documentElement.dataset.theme).toBe("light");
  expect(localStorage.getItem("flowreader.theme")).toBe("light");
  expect(localStorage.length).toBe(1);
});

test("q_ui002_1 mock: default ko, switch to en changes labels and live region at once", () => {
  render(<App />);
  expect(document.documentElement.lang).toBe("ko");
  expect(screen.getByRole("navigation", { name: "화면 이동" })).toBeTruthy();
  fireEvent.click(menuItem("English"));
  expect(document.documentElement.lang).toBe("en");
  expect(screen.getByRole("navigation", { name: "Switch screen" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Original" }));
  expect(screen.getByTestId("live-region").textContent).toBe("Original view screen");
  expect(localStorage.getItem("flowreader.lang")).toBe("en");
});

test("q_ui_indep_1 mock: blocked storage still applies the change to the screen", () => {
  const blocked: StorageLike = {
    getItem: () => null,
    setItem: () => {
      throw new Error("blocked");
    },
  };
  render(
    <SettingsProvider storage={blocked}>
      <AppShell />
    </SettingsProvider>,
  );
  fireEvent.click(menuItem("어둡게"));
  expect(document.documentElement.dataset.theme).toBe("dark");
  fireEvent.click(menuItem("English"));
  expect(document.documentElement.lang).toBe("en");
});

test("dr03_t22_k5 mock: en segment shows short labels Open/1-column/Original as accessible names; headings and announcements keep full names; ko unchanged", () => {
  render(<App />);
  const nav = () => [...document.querySelectorAll<HTMLButtonElement>(".nav button")];
  expect(nav().map((b) => b.textContent)).toEqual(["문서 열기", "한 열 읽기", "원본 보기"]);
  fireEvent.click(menuItem("English"));
  expect(nav().map((b) => b.textContent)).toEqual(["Open", "1-column", "Original"]);
  expect(nav().every((b) => b.getAttribute("aria-label") === null)).toBe(true);
  const en = screen.getByRole("button", { name: "1-column" });
  expect(en.dataset.screen).toBe("reader");
  expect(screen.getByRole("button", { name: "Open" }).dataset.screen).toBe("open");
  expect(screen.getByRole("button", { name: "Original" }).dataset.screen).toBe("original");
  // 화면 제목(h2)과 알림은 기존 전체 이름 그대로
  fireEvent.click(en);
  expect(screen.getByRole("heading", { level: 2 }).textContent).toBe("Single-column reading");
  expect(screen.getByTestId("live-region").textContent).toBe("Single-column reading screen");
});
