// 테스트 전용(M): T54 미리 준비·깨워 두기 테스트가 함께 쓰는 가짜 화면 배치·가짜 api. 제품 코드에서 불러오지 않는다.
import { act, fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { DocumentInfo, PrefetchResult, Segment } from "../api/types";
import { AppShell } from "../app/AppShell";
import type { Library } from "../library/store";
import type { PdfEngine } from "../original/engine";
import { SettingsProvider } from "../settings/SettingsContext";

export const PAGE_H = 1000; // 쪽 구역 하나의 가짜 높이. 창 하나 = 5000
export const VIEW_H = 800;
export const DOC_X: DocumentInfo = { documentId: "docX", fileName: "x.pdf", totalPages: 11, parserVersion: "v1" };

export const env = { online: true, visibility: "visible" as DocumentVisibilityState, y: 0 };

/** jsdom에는 배치가 없으므로 쪽 구역과 블록이 쪽마다 1000px로 쌓인 것처럼 답한다. 그 밖의 요소는 0. */
export function installEnv() {
  vi.useFakeTimers();
  localStorage.clear();
  Object.assign(env, { online: true, visibility: "visible", y: 0 });
  vi.spyOn(navigator, "onLine", "get").mockImplementation(() => env.online);
  vi.spyOn(document, "visibilityState", "get").mockImplementation(() => env.visibility);
  vi.spyOn(window, "innerHeight", "get").mockImplementation(() => VIEW_H);
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
    const page = Number(this.getAttribute("data-page"));
    if (!page || this.closest("[hidden]") || !this.closest('[data-testid="reader-body"]')) return new DOMRect(0, 0, 0, 0);
    const pages = [...document.querySelectorAll('[data-testid="reader-body"] section.page')].map((e) => Number(e.getAttribute("data-page")));
    return new DOMRect(0, pages.indexOf(page) * PAGE_H - env.y, 390, PAGE_H);
  });
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  Element.prototype.scrollIntoView = () => {};
}
export function restoreEnv() {
  vi.restoreAllMocks();
  vi.useRealTimers();
}

export const seg = (doc: DocumentInfo, s: number, e: number): Segment => ({
  documentId: doc.documentId,
  startPage: s,
  endPage: e,
  status: "done",
  cacheHit: false,
  noTextPages: [],
  blocks: Array.from({ length: e - s + 1 }, (_, i) => ({ blockId: `${doc.documentId}:p${s + i}:b0`, kind: "paragraph" as const, readingOrder: s + i, page: s + i, bbox: [0, 0, 1, 1] as [number, number, number, number], text: `${s + i}쪽 문단` })),
});

/** `"hold"`는 끊거나 `release()`할 때까지 답하지 않는다. `"!코드"`는 그 코드의 오류. */
export type PrefetchStep = "done" | "disabled" | "not_adjacent" | "busy" | "hold" | `!${string}`;

export function fakeApi(o: { doc?: DocumentInfo; prefetch?: PrefetchStep[]; ping?: ("ok" | `!${string}`)[]; session?: Api["getSession"] } = {}) {
  let doc = o.doc ?? DOC_X;
  const calls: string[] = [];
  const signals: AbortSignal[] = [];
  const steps = [...(o.prefetch ?? ["done"])];
  const pings = [...(o.ping ?? ["ok"])];
  const next = <T,>(l: T[]) => (l.length > 1 ? l.shift()! : l[0]);
  const held: (() => void)[] = [];
  const userHeld: (() => void)[] = [];
  const ctl = { holdUser: false, failUser: null as string | null, active: 0, maxActive: 0 };
  const api: Api = {
    uploadDocument: async () => (calls.push("upload"), doc),
    requestSegment: async (_id, s, e) => {
      calls.push(`user ${s}-${e}`);
      if (ctl.holdUser) await new Promise<void>((r) => userHeld.push(r));
      if (ctl.failUser) throw new ApiError(ctl.failUser);
      return seg(doc, s, Math.min(e, doc.totalPages));
    },
    prefetchSegment: async (id, s, e, signal): Promise<PrefetchResult> => {
      calls.push(`prefetch ${s}-${e}`);
      signals.push(signal!);
      ctl.maxActive = Math.max(ctl.maxActive, ++ctl.active);
      try {
        const step = next(steps);
        if (step === "hold")
          await new Promise<void>((r, x) => {
            held.push(r);
            signal!.addEventListener("abort", () => x(new ApiError("network")));
          });
        if (step.startsWith("!")) throw new ApiError(step.slice(1));
        const base = { documentId: id, startPage: s, endPage: e };
        if (step === "disabled" || step === "not_adjacent" || step === "busy") return { ...base, status: "skipped", reason: step };
        return { ...base, status: "done", cacheHit: false };
      } finally {
        ctl.active--;
      }
    },
    startWarmup: async () => (calls.push("warm-post"), { state: "ready", elapsedMs: null }),
    getWarmup: async () => {
      calls.push("ping");
      const p = next(pings);
      if (p.startsWith("!")) throw new ApiError(p.slice(1));
      return { state: "ready", elapsedMs: null };
    },
  };
  if (o.session) api.getSession = o.session;
  const only = (k: string) => calls.filter((c) => c.startsWith(k));
  return { api, calls, signals, held, userHeld, ctl, prefetches: () => only("prefetch"), pings: () => only("ping").length, users: () => only("user"), setDoc: (d: DocumentInfo) => (doc = d) };
}

const engine: PdfEngine = {
  async load() {
    return { numPages: 11, render: (page, _c, w) => ({ done: Promise.resolve({ page, cssWidth: w, cssHeight: w }), cancel() {} }), destroy() {} };
  },
};

export const tick = (ms = 0) => act(async () => void (await vi.advanceTimersByTimeAsync(ms)));
export const root = () => screen.getByTestId("app-root");
export async function renderApp(api: Api, library?: Library) {
  render(
    <SettingsProvider>
      <AppShell api={api} pdf={engine} library={library} />
    </SettingsProvider>,
  );
  await tick();
}
export async function pick(name = "x.pdf") {
  await act(async () => void fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], name, { type: "application/pdf" })] } }));
  await tick();
}
/** 스크롤 위치를 바꾸고 한 프레임을 보낸다. */
export async function scrollTo(y: number) {
  env.y = y;
  await act(async () => void window.dispatchEvent(new Event("scroll")));
  await tick(20);
}
export async function show(v: DocumentVisibilityState) {
  env.visibility = v;
  await act(async () => void document.dispatchEvent(new Event("visibilitychange")));
  await tick();
}
export async function click(testId: string) {
  await act(async () => {
    fireEvent.pointerDown(screen.getByTestId(testId)); // 실제 누르기처럼 pointerdown이 먼저 온다
    fireEvent.click(screen.getByTestId(testId));
  });
  await tick();
}
/** 읽은 비율이 `ratio`가 되는 스크롤 위치. `start`는 그 창 첫 쪽 앞에 화면에 있는 쪽 수, `pages`는 창의 쪽 수. */
export const yAt = (ratio: number, start = 0, pages = 5) => start * PAGE_H + ratio * pages * PAGE_H - VIEW_H;
