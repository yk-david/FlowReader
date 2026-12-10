// UI-003~005 단위 테스트(가짜 저장소·DOM = M). 인수 증거 아님. 실제 조합 검증은 e2e(R).
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, expect, test } from "vitest";
import { SettingsProvider } from "./SettingsContext";
import { ReadingSettings } from "./ReadingSettings";
import { captureAnchor, restoreAnchor } from "./anchor";
import { FONT_STACKS, readingVars, stepSize } from "./readingStyle";
import { DICTS } from "../i18n";
import type { StorageLike } from "./settings";

afterEach(cleanup);

function mem(init: Record<string, string> = {}): StorageLike & { m: Map<string, string> } {
  const m = new Map(Object.entries(init));
  return { m, getItem: (k) => m.get(k) ?? null, setItem: (k, v) => void m.set(k, v) };
}
function mount(store: StorageLike) {
  return render(
    <SettingsProvider storage={store}>
      <ReadingSettings />
    </SettingsProvider>,
  );
}

test("q_ui004_1 mock: stepSize moves 2px and stops at 16 and 24", () => {
  expect(stepSize(18, -1)).toBe(16);
  expect(stepSize(16, -1)).toBe(16);
  expect(stepSize(22, 1)).toBe(24);
  expect(stepSize(24, 1)).toBe(24);
});

test("q_ui003_1 mock: readingVars maps font, size and line height", () => {
  const v = readingVars({ font: "serif", fontSizePx: 24, lineHeight: 2.0 });
  expect(v).toEqual({ "--reader-font": FONT_STACKS.serif, "--reader-size": "24px", "--reader-lh": "2" });
});

test("q_ui004_1 mock: buttons disable at limits, reset restores 18 and saves only its own key", () => {
  const store = mem({ "flowreader.fontSizePx": "16" });
  mount(store);
  fireEvent.click(screen.getByTestId("reading-settings-toggle"));
  expect((screen.getByTestId("size-smaller") as HTMLButtonElement).disabled).toBe(true);
  expect((screen.getByTestId("size-larger") as HTMLButtonElement).disabled).toBe(false);
  fireEvent.click(screen.getByTestId("size-larger"));
  expect(screen.getByTestId("size-value").textContent).toBe("18px");
  for (let i = 0; i < 3; i++) fireEvent.click(screen.getByTestId("size-larger"));
  expect(screen.getByTestId("size-value").textContent).toBe("24px");
  expect((screen.getByTestId("size-larger") as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByTestId("size-reset"));
  expect(screen.getByTestId("size-value").textContent).toBe("18px");
  expect(store.m.get("flowreader.fontSizePx")).toBe("18");
  expect([...store.m.keys()]).toEqual(["flowreader.fontSizePx"]);
});

test("q_ui005_1 mock: line spacing choice and reset", () => {
  const store = mem();
  mount(store);
  fireEvent.click(screen.getByTestId("reading-settings-toggle"));
  const lh = screen.getByTestId("lh-group");
  expect(lh.querySelector('[data-value="1.6"]')!.getAttribute("aria-pressed")).toBe("true");
  fireEvent.click(lh.querySelector('[data-value="2"]')!);
  expect(store.m.get("flowreader.lineHeight")).toBe("2");
  fireEvent.click(screen.getByTestId("lh-reset"));
  expect(store.m.get("flowreader.lineHeight")).toBe("1.6");
});

test("q_ui003_1 mock: font choice stored under its own key", () => {
  const store = mem();
  mount(store);
  fireEvent.click(screen.getByTestId("reading-settings-toggle"));
  fireEvent.click(screen.getByRole("button", { name: "세리프" }));
  expect(store.m.get("flowreader.font")).toBe("serif");
  expect([...store.m.keys()]).toEqual(["flowreader.font"]);
});

test("q_ui_selbm_1 mock: panel open/close and the selection bar switch in the same commit, and remount starts closed (C-14)", () => {
  // AppShell과 같은 연결: 패널이 열렸다고 알리면 막대(자리 표시)를 그리지 않는다
  function Host({ show }: { show: boolean }) {
    const [panelOpen, setPanelOpen] = useState(false);
    return (
      <SettingsProvider storage={mem()}>
        {show && <ReadingSettings onOpenChange={setPanelOpen} />}
        {!panelOpen && <div data-testid="bar" />}
      </SettingsProvider>
    );
  }
  const { rerender } = render(<Host show />);
  // act가 effect까지 비우므로 DOM 변경 기록을 순서대로 되짚어 패널·막대가 함께 있던 순간을 찾는다
  const recs: MutationRecord[] = [];
  const mo = new MutationObserver((r) => recs.push(...r));
  mo.observe(document.body, { subtree: true, childList: true });
  const has = (n: Node, id: string) => n instanceof Element && (n.matches(`[data-testid="${id}"]`) || !!n.querySelector(`[data-testid="${id}"]`));
  let panel = false;
  let bar = true;
  const both: number[] = [];
  const replay = () => {
    for (const r of [...recs.splice(0), ...mo.takeRecords()]) {
      for (const n of r.removedNodes) {
        if (has(n, "reading-settings-panel")) panel = false;
        if (has(n, "bar")) bar = false;
      }
      for (const n of r.addedNodes) {
        if (has(n, "reading-settings-panel")) panel = true;
        if (has(n, "bar")) bar = true;
      }
      if (panel && bar) both.push(1);
    }
  };
  const toggle = screen.getByTestId("reading-settings-toggle");
  fireEvent.click(toggle);
  replay();
  expect(screen.getByTestId("reading-settings-panel")).toBeTruthy();
  expect(screen.queryByTestId("bar")).toBeNull();
  expect([panel, bar]).toEqual([true, false]);
  expect(toggle.getAttribute("aria-expanded")).toBe("true");
  fireEvent.click(toggle);
  replay();
  expect(screen.queryByTestId("reading-settings-panel")).toBeNull();
  expect(screen.getByTestId("bar")).toBeTruthy();
  expect(toggle.getAttribute("aria-expanded")).toBe("false");
  expect(both).toEqual([]);
  mo.disconnect();
  // 패널을 연 채 화면 전환(언마운트) 뒤 다시 마운트하면 패널은 닫힘, 막대 자리는 다시 보인다
  fireEvent.click(screen.getByTestId("reading-settings-toggle"));
  expect(screen.queryByTestId("bar")).toBeNull();
  rerender(<Host show={false} />);
  rerender(<Host show />);
  expect(screen.queryByTestId("reading-settings-panel")).toBeNull();
  expect(screen.getByTestId("reading-settings-toggle").getAttribute("aria-expanded")).toBe("false");
  expect(screen.getByTestId("bar")).toBeTruthy();
});

test("q_ui004_1 mock: dictionary has all reading keys in both languages", () => {
  for (const k of Object.keys(DICTS.ko).filter((k) => k.startsWith("reading."))) {
    expect(DICTS.en[k as keyof typeof DICTS.en]).toBeTruthy();
  }
  expect(Object.keys(DICTS.ko).filter((k) => k.startsWith("reading.")).length).toBe(12);
});

test("q_ui004_2 mock: restoreAnchor scrolls by the position difference of the same block", () => {
  document.body.innerHTML = '<div data-testid="reader-body"><p data-block-id="a"></p><p data-block-id="b"></p></div>';
  const [a, b] = Array.from(document.querySelectorAll("p"));
  const rect = (top: number, bottom: number) => () => ({ top, bottom }) as DOMRect;
  a.getBoundingClientRect = rect(-30, -5);
  b.getBoundingClientRect = rect(-5, 20);
  expect(captureAnchor(document)).toEqual({ blockId: "b", top: -5 });
  b.getBoundingClientRect = rect(95, 120); // 변경 뒤 레이아웃
  let moved = 0;
  restoreAnchor(document, { blockId: "b", top: -5 }, (dy) => (moved = dy));
  expect(moved).toBe(100);
  restoreAnchor(document, { blockId: "zz", top: 0 }, () => (moved = -1)); // 블록 없음: 보정 없음
  expect(moved).toBe(100);
});
