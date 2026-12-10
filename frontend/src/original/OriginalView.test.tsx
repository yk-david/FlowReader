// M: PDF.js 렌더는 가짜 엔진으로 대체한다(인수 증거가 아니다. 실제 렌더는 e2e R).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import { SettingsProvider } from "../settings/SettingsContext";
import type { PdfEngine, PdfHandle } from "./engine";
import { OriginalView } from "./OriginalView";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(cleanup);

const file = new File(["%PDF"], "a.pdf", { type: "application/pdf" });

function fakeEngine(opts: { numPages?: number; loadFails?: boolean; renderFailsOnce?: boolean } = {}) {
  const log = { loads: 0, destroys: 0, renders: [] as { page: number; width: number }[] };
  let failed = false;
  const engine: PdfEngine = {
    async load() {
      log.loads++;
      if (opts.loadFails) throw new Error("bad pdf");
      const h: PdfHandle = {
        numPages: opts.numPages ?? 11,
        render(page, _c, width) {
          log.renders.push({ page, width });
          const bad = opts.renderFailsOnce && !failed && (failed = true);
          return { done: bad ? Promise.reject(new Error("render")) : Promise.resolve({ page, cssWidth: width, cssHeight: width * 1.4 }), cancel() {} };
        },
        destroy() {
          log.destroys++;
        },
      };
      return h;
    },
  };
  return { engine, log };
}

function view(engine: PdfEngine, page = 4, total = 11, f: File | null = file, onBack = () => {}) {
  return render(
    <SettingsProvider>
      <OriginalView file={f} page={page} total={total} engine={engine} onBack={onBack} />
    </SettingsProvider>,
  );
}
const flush = () => act(async () => {});

test("q_fr001_2 mock: renders the requested page, shows its number, and the back button calls onBack", async () => {
  const { engine, log } = fakeEngine();
  let backs = 0;
  view(engine, 4, 11, file, () => backs++);
  await flush();
  expect(screen.getByTestId("original-page").textContent).toBe("원본 4쪽 (총 11쪽)");
  expect(log.renders.at(-1)?.page).toBe(4);
  expect(screen.getByTestId("original-canvas").getAttribute("data-rendered-page")).toBe("4");
  fireEvent.click(screen.getByTestId("back-to-reader"));
  expect(backs).toBe(1);
  expect(screen.getByTestId("back-to-reader").textContent).toBe("읽기로 돌아가기");
});

test("q_fr001_2 mock: zoom steps change the render width and the buttons stop at the limits", async () => {
  const { engine, log } = fakeEngine();
  view(engine);
  await flush();
  const base = log.renders.at(-1)!.width;
  expect((screen.getByTestId("zoom-out") as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByTestId("zoom-in"));
  await flush();
  expect(screen.getByTestId("zoom-level").textContent).toBe("125%");
  expect(log.renders.at(-1)!.width).toBeCloseTo(base * 1.25);
  for (let i = 0; i < 5; i++) fireEvent.click(screen.getByTestId("zoom-in"));
  await flush();
  expect(screen.getByTestId("zoom-level").textContent).toBe("400%");
  expect((screen.getByTestId("zoom-in") as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByTestId("zoom-fit"));
  await flush();
  expect(screen.getByTestId("zoom-level").textContent).toBe("100%");
  expect(log.renders.at(-1)!.width).toBeCloseTo(base);
});

test("q_fr001_2 mock: invalid page numbers show a message and never load or render", async () => {
  for (const [page, total] of [[0, 11], [12, 11], [3, 0]] as const) {
    cleanup();
    const { engine, log } = fakeEngine();
    view(engine, page, total);
    await flush();
    expect(screen.getByTestId("original-error").dataset.kind).toBe("bad-page");
    expect(log.loads).toBe(0);
    expect(screen.queryByTestId("original-canvas")).toBeNull();
    expect(screen.getByTestId("back-to-reader")).toBeTruthy();
  }
});

test("q_fr001_2 mock: a page past the local file's own page count is a bad page with the file's total", async () => {
  const { engine } = fakeEngine({ numPages: 3 });
  view(engine, 4, 11);
  await flush();
  expect(screen.getByTestId("original-error").dataset.kind).toBe("bad-page");
  expect(screen.getByTestId("original-error").textContent).toContain("총 3쪽");
});

test("q_fr001_2 mock: load failure and render failure show messages with a retry that works", async () => {
  const bad = fakeEngine({ loadFails: true });
  view(bad.engine);
  await flush();
  expect(screen.getByTestId("original-error").dataset.kind).toBe("load");
  expect(screen.getByTestId("original-error").textContent).toContain("원본 PDF를 열지 못했습니다");
  cleanup();

  const once = fakeEngine({ renderFailsOnce: true });
  view(once.engine);
  await flush();
  expect(screen.getByTestId("original-error").dataset.kind).toBe("render");
  expect(screen.getByTestId("original-error").textContent).toContain("원본 4쪽을 표시하지 못했습니다");
  fireEvent.click(screen.getByTestId("original-retry"));
  await flush();
  expect(screen.queryByTestId("original-error")).toBeNull();
  expect(screen.getByTestId("original-canvas").getAttribute("data-rendered-page")).toBe("4");
});

test("q_fr001_2 mock: without a local file the view says so and still offers the way back", async () => {
  const { engine, log } = fakeEngine();
  view(engine, 1, 11, null);
  await flush();
  expect(screen.getByTestId("original-error").dataset.kind).toBe("no-file");
  expect(log.loads).toBe(0);
  expect(screen.getByTestId("back-to-reader")).toBeTruthy();
});

test("q_fr001_2 mock: the handle is destroyed on unmount", async () => {
  const { engine, log } = fakeEngine();
  view(engine);
  await flush();
  cleanup();
  expect(log.destroys).toBe(log.loads);
});
