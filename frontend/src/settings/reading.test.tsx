// UI-003~005 단위 테스트(가짜 저장소·DOM = M). 인수 증거 아님. 실제 조합 검증은 e2e(R).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import type { Api } from "../api/client";
import { AppShell } from "../app/AppShell";
import { DOC, segmentFixture } from "../fixtures";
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
// T23(DR-03 §4 ③): 읽기 설정은 하단 독 `가 설정` 칸으로 여는 시트 안 내용이다. 이 단위 테스트는 시트 안 내용(ReadingSettings)만
// 바로 그린다(독 칸·시트 열기는 아래 C-14 테스트와 e2e). 그래서 예전의 토글 클릭(패널 열기) 단계가 없다.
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
  fireEvent.click(screen.getByRole("button", { name: "세리프" }));
  expect(store.m.get("flowreader.font")).toBe("serif");
  expect([...store.m.keys()]).toEqual(["flowreader.font"]);
});

test("q_ui_selbm_1 mock: panel open/close and the selection bar switch in the same commit, and remount starts closed (C-14)", async () => {
  // T23: 패널 = 읽기 설정 시트(하단 독 `reading-settings-toggle`로 연다). 시트가 열려 있으면 선택 막대를 그리지 않는다(D-7).
  // 같은 sheet 상태에서 둘을 함께 그리므로 한 입력(열기·닫기)에서 같은 커밋으로 바뀌어야 한다.
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = () => {};
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  const api: Api = { uploadDocument: async () => DOC, requestSegment: async () => segmentFixture() };
  render(
    <SettingsProvider storage={mem()}>
      <AppShell api={api} pdf={{ load: async () => ({ numPages: 11, render: () => ({ done: new Promise(() => {}), cancel() {} }), destroy() {} }) }} />
    </SettingsProvider>,
  );
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf")] } }));
  await act(async () => {});
  const toggle = screen.getByTestId("reading-settings-toggle");
  fireEvent.click(toggle);
  // 시트를 연 채로 문단을 선택한다(선택 대상은 있지만 막대는 숨김)
  const r = document.createRange();
  r.selectNodeContents(document.querySelector('[data-testid="reader-body"] p[data-kind="paragraph"]')!);
  window.getSelection()!.removeAllRanges();
  window.getSelection()!.addRange(r);
  document.dispatchEvent(new Event("selectionchange"));
  await act(async () => {
    await new Promise((res) => setTimeout(res, 200));
  });
  expect(screen.getByTestId("reading-settings-panel")).toBeTruthy();
  expect(screen.queryByTestId("bookmark-selection-bar")).toBeNull();
  expect(toggle.getAttribute("aria-expanded")).toBe("true");
  // act가 effect까지 비우므로 DOM 변경 기록을 순서대로 되짚어 패널·막대가 함께 있던 순간을 찾는다
  const recs: MutationRecord[] = [];
  const mo = new MutationObserver((rs) => recs.push(...rs));
  mo.observe(document.body, { subtree: true, childList: true });
  const has = (n: Node, id: string) => n instanceof Element && (n.matches(`[data-testid="${id}"]`) || !!n.querySelector(`[data-testid="${id}"]`));
  let panel = true;
  let bar = false;
  const both: number[] = [];
  const replay = () => {
    for (const rec of [...recs.splice(0), ...mo.takeRecords()]) {
      for (const n of rec.removedNodes) {
        if (has(n, "reading-settings-panel")) panel = false;
        if (has(n, "bookmark-selection-bar")) bar = false;
      }
      for (const n of rec.addedNodes) {
        if (has(n, "reading-settings-panel")) panel = true;
        if (has(n, "bookmark-selection-bar")) bar = true;
      }
      if (panel && bar) both.push(1);
    }
  };
  fireEvent.click(screen.getByTestId("sheet-done")); // 닫기 = 막대 표시가 같은 커밋
  replay();
  expect(screen.queryByTestId("reading-settings-panel")).toBeNull();
  expect(screen.getByTestId("bookmark-selection-bar")).toBeTruthy();
  expect([panel, bar]).toEqual([false, true]);
  // 선택을 풀고 다시 연다: 열기와 막대 숨김이 같은 커밋
  window.getSelection()!.removeAllRanges();
  document.dispatchEvent(new Event("selectionchange"));
  await act(async () => {
    await new Promise((res) => setTimeout(res, 200));
  });
  replay();
  expect(screen.queryByTestId("bookmark-selection-bar")).toBeNull();
  fireEvent.click(screen.getByTestId("reading-settings-toggle"));
  replay();
  expect(screen.getByTestId("reading-settings-panel")).toBeTruthy();
  expect(screen.getByTestId("reading-settings-toggle").getAttribute("aria-expanded")).toBe("true");
  expect(both).toEqual([]);
  mo.disconnect();
  // 시트를 연 채 화면 전환(원본 보기) 뒤 읽기로 돌아오면 시트는 닫힘, 독 칸은 닫힘 상태
  await act(async () => fireEvent.click(screen.getByTestId("dock-original")));
  expect(screen.getByTestId("screen-original")).toBeTruthy();
  await act(async () => fireEvent.click(screen.getByTestId("back-to-reader")));
  expect(screen.queryByTestId("reading-settings-panel")).toBeNull();
  expect(screen.getByTestId("reading-settings-toggle").getAttribute("aria-expanded")).toBe("false");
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
