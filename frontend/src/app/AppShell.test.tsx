// 컴포넌트 단위 테스트(가짜 저장소·가짜 matchMedia = M). 인수 증거 아님.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { menuItem } from "../settings/menuTestUtils";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Api } from "../api/client";
import { DOC, segmentFixture } from "../fixtures";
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

// ---- T23(DR-03 2단계): 읽기 화면 독·시트·토스트(M, jsdom). 실제 위치·크기·전환은 e2e(R, e2e/test_dr03_immersive.py) ----
async function openReaderDoc() {
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  Element.prototype.scrollIntoView = () => {};
  const api: Api = { uploadDocument: async () => DOC, requestSegment: async () => segmentFixture() };
  render(
    <SettingsProvider>
      <AppShell api={api} />
    </SettingsProvider>,
  );
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf")] } }));
  await act(async () => {});
}

test("dr03_t23_k5 mock: each dock slot opens its sheet (dialog, aria-modal=false, label in the chosen language); ESC, backdrop and close button close it and focus returns to the slot; at most one sheet", async () => {
  await openReaderDoc();
  expect(screen.queryByRole("navigation", { name: "화면 이동" })).toBeNull(); // 읽기 화면은 세그먼트 트랙 대신 읽기 바·독
  const kinds = [
    ["dock-segments", "sheet-segments", "구간 이동"],
    ["bookmark-toggle", "sheet-bookmarks", "북마크"],
    ["reading-settings-toggle", "sheet-settings", "읽기 설정"],
  ] as const;
  const closers: ((sheetId: string) => void)[] = [
    () => fireEvent.keyDown(document, { key: "Escape" }),
    () => fireEvent.click(screen.getByTestId("sheet-backdrop")),
    () => fireEvent.click(screen.getByTestId("sheet-close")),
  ];
  for (const [slot, sheetId, label] of kinds) {
    for (const close of closers) {
      await act(async () => fireEvent.click(screen.getByTestId(slot)));
      const sh = screen.getByTestId(sheetId);
      expect(sh.getAttribute("role")).toBe("dialog");
      expect(sh.getAttribute("aria-modal")).toBe("false");
      expect(sh.getAttribute("aria-label")).toBe(label);
      expect(screen.getByTestId(slot).getAttribute("aria-expanded")).toBe("true");
      expect(document.querySelectorAll('[role="dialog"]').length).toBe(1);
      await act(async () => close(sheetId));
      expect(screen.queryByTestId(sheetId)).toBeNull();
      expect(document.activeElement).toBe(screen.getByTestId(slot));
      expect(screen.getByTestId(slot).getAttribute("aria-expanded")).toBe("false");
    }
  }
  // 한 번에 하나: 다른 칸을 누르면 바뀐다(동시에 둘 0)
  await act(async () => fireEvent.click(screen.getByTestId("dock-segments")));
  await act(async () => fireEvent.click(screen.getByTestId("reading-settings-toggle")));
  expect(document.querySelectorAll('[role="dialog"]').length).toBe(1);
  expect(screen.getByTestId("sheet-settings")).toBeTruthy();
  await act(async () => fireEvent.click(menuItem("English")));
  expect(screen.getByTestId("sheet-settings").getAttribute("aria-label")).toBe("Reading settings");
  expect(screen.getByTestId("sheet-close").getAttribute("aria-label")).toBe("Close");
});

test("dr03_t23_k9 mock: settings sheet shows visible labels, reset-all restores only the three reading settings (theme and language unchanged), done closes", async () => {
  await openReaderDoc();
  await act(async () => fireEvent.click(screen.getByTestId("reading-settings-toggle")));
  const labels = [...document.querySelectorAll(".rs-label")].map((e) => e.textContent);
  expect(labels).toEqual(["글꼴", "글자 크기", "줄 간격"]);
  expect(screen.getByRole("group", { name: "글꼴" })).toBe(screen.getByTestId("font-group"));
  expect(screen.getByTestId("size-smaller").textContent).toBe("가−");
  expect(screen.getByTestId("size-larger").textContent).toBe("가+");
  fireEvent.click(menuItem("어둡게"));
  fireEvent.click(screen.getByRole("button", { name: "세리프", hidden: true }));
  fireEvent.click(screen.getByTestId("size-larger"));
  fireEvent.click(screen.getByTestId("lh-group").querySelector('[data-value="2"]')!);
  expect(localStorage.getItem("flowreader.fontSizePx")).toBe("20");
  await act(async () => fireEvent.click(screen.getByTestId("reading-reset-all")));
  expect(localStorage.getItem("flowreader.font")).toBe("sans");
  expect(localStorage.getItem("flowreader.fontSizePx")).toBe("18");
  expect(localStorage.getItem("flowreader.lineHeight")).toBe("1.6");
  expect(localStorage.getItem("flowreader.theme")).toBe("dark"); // 테마 불변
  expect(document.documentElement.lang).toBe("ko"); // 언어 불변
  expect(screen.getByTestId("size-reset")).toBeTruthy(); // 설정별 기본값 유지(DEC-142)
  expect(screen.getByTestId("lh-reset")).toBeTruthy();
  expect(screen.getByTestId("reading-reset-all").textContent).toBe("초기화");
  await act(async () => fireEvent.click(screen.getByTestId("sheet-done")));
  expect(screen.queryByTestId("sheet-settings")).toBeNull();
  expect(document.activeElement).toBe(screen.getByTestId("reading-settings-toggle"));
});

test("dr03_t23_k10 mock: toast mirrors the announcement, is aria-hidden, keeps one live region, and goes out after 2400ms", async () => {
  vi.useFakeTimers();
  try {
    await openReaderDoc();
    const toast = () => screen.queryByTestId("toast");
    expect(toast()!.textContent).toBe(screen.getByTestId("live-region").textContent);
    expect(toast()!.getAttribute("aria-hidden")).toBe("true");
    expect(toast()!.getAttribute("aria-live")).toBeNull();
    expect(document.querySelectorAll("[aria-live]").length).toBe(1);
    expect(document.querySelectorAll('[role="status"]').length).toBe(1);
    // 새 알림(북마크 추가)
    const p = document.querySelector('[data-testid="reader-body"] p[data-kind="paragraph"]')!;
    const r = document.createRange();
    r.selectNodeContents(p);
    window.getSelection()!.removeAllRanges();
    window.getSelection()!.addRange(r);
    document.dispatchEvent(new Event("selectionchange"));
    await act(async () => void vi.advanceTimersByTime(200));
    await act(async () => fireEvent.click(screen.getByTestId("bookmark-selection-action")));
    expect(screen.getByTestId("live-region").textContent).toBe("1쪽 북마크를 추가했습니다.");
    expect(toast()!.textContent).toBe("1쪽 북마크를 추가했습니다.");
    expect(toast()!.dataset.state).toBe("in");
    await act(async () => void vi.advanceTimersByTime(2399));
    expect(toast()!.dataset.state).toBe("in");
    await act(async () => void vi.advanceTimersByTime(2));
    expect(toast()!.dataset.state).toBe("out");
    await act(async () => void vi.advanceTimersByTime(250));
    expect(toast()).toBeNull();
    expect(screen.getByTestId("live-region").textContent).toBe("1쪽 북마크를 추가했습니다."); // 알림 영역 글자는 유지
  } finally {
    vi.useRealTimers();
  }
});
