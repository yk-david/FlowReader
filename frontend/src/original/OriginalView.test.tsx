// M: PDF.js 렌더는 가짜 엔진으로 대체한다(인수 증거가 아니다. 실제 렌더는 e2e R).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import { ko } from "../i18n/ko";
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
  expect(screen.getByTestId("original-page").textContent).toBe("원본 4/11쪽"); // T24(DEC-151): 상단 1줄 짧은 쪽 표시 original.pageShort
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

test("q_fr001_2 mock: after zooming, completion belongs only to the latest request's drawing (C-12)", async () => {
  // 그리기 완료를 테스트가 직접 정한다: 이전 배율의 완료가 새 canvas의 완료 표식·로딩 해제로 이어지면 안 된다
  const jobs: { page: number; width: number; resolve: () => void; cancelled: boolean }[] = [];
  const engine: PdfEngine = {
    async load() {
      return {
        numPages: 11,
        render(page, _c, width) {
          let resolve = () => {};
          const done = new Promise<{ page: number; cssWidth: number; cssHeight: number }>((r) => (resolve = () => r({ page, cssWidth: width, cssHeight: width * 1.4 })));
          const job = { page, width, resolve, cancelled: false };
          jobs.push(job);
          return { done, cancel: () => void (job.cancelled = true) };
        },
        destroy() {},
      };
    },
  };
  view(engine);
  await flush();
  const rp = () => screen.getByTestId("original-canvas").getAttribute("data-rendered-page");
  expect(rp()).toBe("");
  await act(async () => jobs.at(-1)!.resolve());
  expect(rp()).toBe("4");
  expect(screen.queryByTestId("original-loading")).toBeNull();
  const base = jobs.at(-1)!.width;
  const c100 = screen.getByTestId("original-canvas");
  // act가 effect까지 비우므로, 새 canvas가 DOM에 들어간 커밋의 완료 표식은 기록(attributeOldValue)으로 본다
  const recs: MutationRecord[] = [];
  const mo = new MutationObserver((r) => recs.push(...r));
  mo.observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["data-rendered-page"], attributeOldValue: true });
  // 125% → 150%: 새 canvas는 처음 보이는 순간부터 완료 표식이 비어 있고 로딩 중이다
  fireEvent.click(screen.getByTestId("zoom-in"));
  expect(screen.getByTestId("original-canvas")).not.toBe(c100);
  expect(rp()).toBe("");
  expect(screen.getByTestId("original-loading")).toBeTruthy();
  await flush();
  const j125 = jobs.at(-1)!;
  fireEvent.click(screen.getByTestId("zoom-in"));
  expect(rp()).toBe("");
  await flush();
  const j150 = jobs.at(-1)!;
  expect(j125.cancelled).toBe(true);
  expect(j150.width).toBeCloseTo(base * 1.5);
  await act(async () => j125.resolve()); // 취소된 이전 작업의 늦은 완료는 무시
  expect(rp()).toBe("");
  expect(screen.getByTestId("original-loading")).toBeTruthy();
  await act(async () => j150.resolve());
  expect(rp()).toBe("4");
  expect(screen.queryByTestId("original-loading")).toBeNull();
  recs.push(...mo.takeRecords());
  mo.disconnect();
  // 새로 들어간 canvas마다 삽입 시점의 표식 = 그 canvas의 첫 속성 변경 전 값(없으면 현재 값). 모두 비어 있어야 한다
  const added = recs.flatMap((r) => [...r.addedNodes]).filter((n): n is HTMLCanvasElement => n instanceof HTMLCanvasElement);
  expect(added.length).toBe(2);
  const atInsert = added.map((c) => recs.find((r) => r.type === "attributes" && r.target === c)?.oldValue ?? c.getAttribute("data-rendered-page"));
  expect(atInsert).toEqual(["", ""]);
});

test("q_fr001_2 mock: the handle is destroyed on unmount", async () => {
  const { engine, log } = fakeEngine();
  view(engine);
  await flush();
  cleanup();
  expect(log.destroys).toBe(log.loads);
});

// ---- T24 (DR-03 3단계): 상단 1줄·플로팅 필·캔버스 탭 토글 (M, 실제 화면은 e2e/test_dr03_immersive.py R) ----
const chromeOf = () => screen.getByTestId("original-view").dataset.chrome;

test("dr03_t24_k1_k2 mock: top line has back, short page text (the only live region) and Fit; the pill has prev/next and zoom with names, page digits hidden from AT", async () => {
  const { engine } = fakeEngine();
  view(engine, 4, 11);
  await flush();
  const top = document.querySelector<HTMLElement>(".orig-top")!;
  const pill = screen.getByTestId("original-pill");
  expect(top.contains(screen.getByTestId("back-to-reader"))).toBe(true);
  expect(top.contains(screen.getByTestId("original-page"))).toBe(true);
  expect(top.contains(screen.getByTestId("zoom-fit"))).toBe(true);
  expect(screen.getByTestId("zoom-fit").textContent).toBe("맞춤"); // original.fitShort
  expect(screen.getByRole("button", { name: "화면에 맞춤" })).toBe(screen.getByTestId("zoom-fit")); // 접근성 이름은 기존 original.zoomFit(보이는 글자 포함)
  for (const [id, name] of [["page-prev", "이전 쪽"], ["page-next", "다음 쪽"], ["zoom-out", "축소"], ["zoom-in", "확대"]] as const) {
    expect(pill.contains(screen.getByTestId(id))).toBe(true);
    expect(screen.getByRole("button", { name })).toBe(screen.getByTestId(id));
  }
  expect(screen.getByTestId("original-pill-page").textContent).toBe("4/11");
  expect(screen.getByTestId("original-pill-page").getAttribute("aria-hidden")).toBe("true"); // D-1: 알림은 상단 하나
  expect(pill.contains(screen.getByTestId("zoom-level"))).toBe(true);
  expect(document.querySelectorAll("[aria-live]").length).toBe(1);
  expect(top.querySelector('[data-testid="theme-menu-trigger"], [data-testid="lang-menu-trigger"], [data-testid="theme-group"], [data-testid="lang-group"]')).toBeNull(); // Q-D
  expect(screen.getByTestId("original-view").dataset.bars).toBe("fixed");
});

test("dr03_t24_k4 mock: one tap on the canvas stage hides the top line and pill, another tap shows them; taps on buttons never toggle; entry is shown", async () => {
  const { engine } = fakeEngine();
  view(engine, 4, 11);
  await flush();
  expect(chromeOf()).toBe("shown"); // D-3: 들어오면 항상 표시
  fireEvent.click(screen.getByTestId("original-canvas"));
  expect(chromeOf()).toBe("hidden");
  fireEvent.click(screen.getByTestId("original-canvas"));
  expect(chromeOf()).toBe("shown");
  fireEvent.click(screen.getByRole("region", { name: "원본 4쪽 화면" })); // 캔버스 둘레 스테이지 빈 곳도 탭
  expect(chromeOf()).toBe("hidden");
  fireEvent.click(screen.getByRole("region", { name: "원본 4쪽 화면" }));
  for (const id of ["zoom-in", "page-next", "page-prev", "zoom-out", "back-to-reader"]) {
    fireEvent.click(screen.getByTestId(id));
    await flush();
    expect(chromeOf()).toBe("shown"); // 버튼 조작 중 표시 유지(D-3), 토글 0
  }
  fireEvent.click(screen.getByTestId("original-page"));
  fireEvent.click(screen.getByTestId("original-pill"));
  expect(chromeOf()).toBe("shown"); // 스테이지 밖(바 안의 글자·필 바탕)은 토글하지 않는다
});

test("dr03_t24_k4 mock: a click after the pointer moved more than 10px (drag/scroll on the canvas) is not a tap; 10px still is", async () => {
  const { engine } = fakeEngine();
  view(engine, 4, 11);
  await flush();
  const c = screen.getByTestId("original-canvas");
  const press = (x: number, y: number) => c.dispatchEvent(Object.assign(new MouseEvent("pointerdown", { bubbles: true, clientX: x, clientY: y })));
  press(100, 100);
  fireEvent.click(c, { clientX: 111, clientY: 100 });
  expect(chromeOf()).toBe("shown");
  press(100, 100);
  fireEvent.click(c, { clientX: 106, clientY: 108 }); // 거리 10px
  expect(chromeOf()).toBe("hidden");
});

test("dr03_t24 mock: without a local file the bars stay in the flow (no tap hiding) and the page text is empty instead of 'page 1 of 0'", async () => {
  const { engine } = fakeEngine();
  view(engine, 1, 0, null);
  await flush();
  expect(screen.getByTestId("original-view").dataset.bars).toBe("inline");
  expect(chromeOf()).toBeUndefined();
  expect(screen.getByTestId("original-page").textContent).toBe("");
  // T29 (DR-04 권장안 ①, DEC-095 같은 의미 수정): 빈 쪽 숫자 대신 필 자체가 없다("page 1 of 0" 노출 0)
  expect(screen.queryByTestId("original-pill-page")).toBeNull();
  expect(screen.queryByTestId("original-pill")).toBeNull();
  fireEvent.click(document.querySelector(".orig-scroll")!);
  expect(chromeOf()).toBeUndefined();
  expect(screen.getByTestId("original-error").dataset.kind).toBe("no-file");
});

test("t29_k5 dr04 mock: without a local file the pill and Fit are not rendered, so there is no active zoom or page button; back, empty page text and the no-file message stay", async () => {
  const { engine, log } = fakeEngine();
  view(engine, 1, 0, null);
  await flush();
  for (const id of ["original-pill", "original-pill-page", "zoom-fit", "zoom-in", "zoom-out", "zoom-level", "page-prev", "page-next"]) {
    expect(screen.queryByTestId(id), id).toBeNull();
  }
  expect(document.querySelectorAll(".orig-pill, .orig-fit").length).toBe(0);
  const active = Array.from(document.querySelectorAll<HTMLButtonElement>('[data-testid="original-view"] button')).filter((b) => !b.disabled);
  expect(active.map((b) => b.dataset.testid)).toEqual(["back-to-reader"]); // 쓸 수 있는 버튼은 돌아가기 하나
  expect(screen.getByTestId("original-error").dataset.kind).toBe("no-file");
  expect(screen.getByTestId("original-error").textContent).toBe(ko["original.noFile"]);
  expect(screen.getByTestId("original-page").textContent).toBe("");
  expect(screen.getByTestId("original-page").getAttribute("aria-live")).toBe("polite");
  expect(log.loads).toBe(0);
});

test("t29_k5 dr04 mock: with a local file the pill and Fit are still rendered with all their controls", async () => {
  const { engine } = fakeEngine();
  view(engine, 4, 11);
  await flush();
  for (const id of ["original-pill", "original-pill-page", "zoom-fit", "zoom-in", "zoom-out", "zoom-level", "page-prev", "page-next"]) {
    expect(screen.getByTestId(id), id).toBeTruthy();
  }
  expect(screen.getByTestId("original-pill-page").textContent).toBe("4/11");
});
