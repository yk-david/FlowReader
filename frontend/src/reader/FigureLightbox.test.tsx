// M(jsdom): T30 · DR-05 본문 그림 라이트박스(앨범 뷰). 인수 증거 아님 — 인수는 e2e/test_dr05_open_lightbox.py(R).
// jsdom에는 <dialog>의 showModal·close가 없어 아래에서 최소 동작(open 속성 + close 이벤트)만 채운다. Top Layer·inert·Escape 기본 동작은 e2e에서 본다.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeAll, beforeEach, expect, test, vi } from "vitest";
import type { Block, Segment } from "../api/types";
import { DICTS } from "../i18n";
import { SettingsProvider } from "../settings/SettingsContext";
import { fallbackIndex, fitWidth, LOCK_ATTR, LOCK_GUTTER_ATTR, nextZoom } from "./FigureLightbox";
import { ReaderView } from "./ReaderView";

const D = "doc0000000000001";
const b = (blockId: string, kind: Block["kind"], page: number, extra: Partial<Block> = {}): Block => ({ blockId, kind, readingOrder: 0, page, bbox: [0, 0, 1, 1], ...extra });

/** 2쪽 그림(캡션 있음), 4쪽 그림(캡션 없음), 6쪽 그림 없음 블록(assetId 없음), 8쪽 그림. */
function seg(figs: "two" | "three" | "one" = "two"): Segment {
  const blocks: Block[] = [
    b("d:p1:b0", "paragraph", 1, { text: "첫 문단" }),
    b("d:p2:b0", "figure", 2, { assetId: "a2", captionBlockId: "d:p2:b1" }),
    b("d:p2:b1", "caption", 2, { text: "그림 1. 설명", figureBlockId: "d:p2:b0" }),
  ];
  if (figs !== "one") blocks.push(b("d:p4:b0", "figure", 4, { assetId: "a4" }), b("d:p4:b1", "paragraph", 4, { text: "넷째 쪽 문단" }));
  if (figs === "three") blocks.push(b("d:p6:b0", "figure", 6, {}), b("d:p8:b0", "figure", 8, { assetId: "a8" }));
  return { documentId: D, startPage: 1, endPage: figs === "three" ? 10 : 5, status: "done", cacheHit: false, noTextPages: [], blocks };
}

beforeAll(() => {
  const P = HTMLDialogElement.prototype as unknown as { showModal?: () => void; close?: () => void };
  if (!P.showModal)
    P.showModal = function (this: HTMLDialogElement) {
      this.setAttribute("open", "");
    };
  if (!P.close)
    P.close = function (this: HTMLDialogElement) {
      if (!this.hasAttribute("open")) return;
      this.removeAttribute("open");
      this.dispatchEvent(new Event("close"));
    };
});
beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(cleanup);

function draw(lang: "ko" | "en" = "ko", s: Segment = seg(), withOriginal = true) {
  localStorage.setItem("flowreader.lang", lang);
  const open = vi.fn();
  const r = render(
    <SettingsProvider>
      <ReaderView segment={s} onOpenOriginal={withOriginal ? open : undefined} />
    </SettingsProvider>,
  );
  const rerender = (n: Segment) =>
    r.rerender(
      <SettingsProvider>
        <ReaderView segment={n} onOpenOriginal={withOriginal ? open : undefined} />
      </SettingsProvider>,
    );
  return { open, rerender };
}

const trigger = (id: string) => document.querySelector<HTMLButtonElement>(`[data-testid="fig-trigger"][data-for-block="${id}"]`)!;
const box = () => document.querySelector<HTMLDialogElement>('[data-testid="lightbox"]');
const txt = (t: string) => screen.getByTestId(t).textContent;

test.each(["ko", "en"] as const)("t30_k4 mock: figure is wrapped by a trigger button with the openAria label and a decorative badge; figure structure unchanged (%s)", (lang) => {
  draw(lang);
  const figs = [...document.querySelectorAll("figure.fig")];
  expect(figs).toHaveLength(2);
  for (const f of figs) {
    const t = f.querySelector<HTMLButtonElement>('[data-testid="fig-trigger"]')!;
    expect(t.tagName).toBe("BUTTON");
    expect(t.type).toBe("button");
    expect(t.classList.contains("fig-trigger")).toBe(true);
    expect(t.dataset.forBlock).toBe(f.getAttribute("data-block-id"));
    expect(t.getAttribute("aria-label")).toBe(DICTS[lang]["lightbox.openAria"].replace("{page}", f.getAttribute("data-page")!));
    expect(t.querySelector("img")!.getAttribute("src")).toMatch(new RegExp(`^/api/documents/${D}/assets/a[24]$`));
    const badge = t.querySelector(".fig-expand-badge")!;
    expect(badge.getAttribute("aria-hidden")).toBe("true");
    expect(badge.querySelector("svg")!.getAttribute("aria-hidden")).toBe("true");
    expect(f.getAttribute("data-kind")).toBe("figure");
    expect(f.nextElementSibling!.getAttribute("data-testid")).toBe("open-original"); // 출처 칩은 그대로 바로 뒤 형제
  }
  expect(figs[0].lastElementChild!.tagName).toBe("FIGCAPTION"); // figure의 마지막 자식은 figcaption
  expect(box()).toBeNull(); // 닫힌 동안 dialog 없음
});

test("t30_k4 mock: a failed image has no trigger/badge, only the error text, and leaves the album", () => {
  draw();
  fireEvent.error(trigger("d:p2:b0").querySelector("img")!);
  const f = document.querySelector('figure[data-block-id="d:p2:b0"]')!;
  expect(f.querySelector('[data-testid="fig-trigger"]')).toBeNull();
  expect(f.querySelector(".fig-expand-badge")).toBeNull();
  expect(f.querySelector('[data-testid="figure-error"]')!.textContent).toBe("그림을 불러오지 못했습니다.");
  fireEvent.click(trigger("d:p4:b0"));
  expect(txt("lightbox-counter")).toBe("1 / 1");
});

test.each(["ko", "en"] as const)("t30_k5 mock: trigger click opens the dialog at 100%% with counter in document order, page text and DR §7 labels (%s)", (lang) => {
  draw(lang);
  fireEvent.click(trigger("d:p4:b0"));
  const d = box()!;
  expect(d.tagName).toBe("DIALOG");
  expect(d.open).toBe(true);
  expect(d.getAttribute("aria-label")).toBe(DICTS[lang]["lightbox.aria"]);
  expect(d.parentElement).toBe(document.body); // 포털: 안 C 탭 영역(main) 밖
  expect(d.querySelector("[data-block-id], [data-kind], [data-page]")).toBeNull();
  expect(txt("lightbox-counter")).toBe("2 / 2");
  expect(txt("lightbox-page")).toBe(DICTS[lang]["reader.page"].replace("{page}", "4"));
  expect(txt("lightbox-zoom")).toBe("100%");
  const L = DICTS[lang];
  expect(screen.getByTestId("lightbox-close").getAttribute("aria-label")).toBe(L["lightbox.close"]);
  expect(screen.getByTestId("lightbox-prev").getAttribute("aria-label")).toBe(L["lightbox.prev"]);
  expect(screen.getByTestId("lightbox-next").getAttribute("aria-label")).toBe(L["lightbox.next"]);
  expect(screen.getByTestId("lightbox-zoom").getAttribute("aria-label")).toBe(L["lightbox.zoomAria"].replace("{zoom}", "100"));
  expect(screen.getByTestId("lightbox-original").textContent).toBe(L["lightbox.originalShort"].replace("{page}", "4"));
  expect(screen.getByTestId("lightbox-original").querySelector("svg")!.getAttribute("aria-hidden")).toBe("true");
  expect(screen.getByTestId("lightbox-image").getAttribute("src")).toBe(trigger("d:p4:b0").querySelector("img")!.getAttribute("src")); // 같은 URL
  expect(document.documentElement.getAttribute("data-lightbox")).toBe("open"); // 문서 스크롤 잠금
  expect(screen.queryByTestId("lightbox-caption")).toBeNull(); // 4쪽 그림은 캡션 없음
});

test("t30_k5 mock: caption text is the figcaption text; opening clears a text selection", () => {
  draw();
  const p = document.querySelector('p[data-block-id="d:p1:b0"]')!;
  const r = document.createRange();
  r.selectNodeContents(p);
  getSelection()!.addRange(r);
  expect(getSelection()!.isCollapsed).toBe(false);
  fireEvent.click(trigger("d:p2:b0"));
  expect(getSelection()!.rangeCount === 0 || getSelection()!.isCollapsed).toBe(true);
  expect(txt("lightbox-caption")).toBe("그림 1. 설명");
});

test("t30_k6 mock: zoom cycles 100 -> 160 -> 220 -> 100 by the zoom button and by tapping the image; labels follow", () => {
  draw();
  fireEvent.click(trigger("d:p2:b0"));
  const z = screen.getByTestId("lightbox-zoom");
  const seen: string[] = [];
  for (let i = 0; i < 3; i++) {
    fireEvent.click(z);
    seen.push(`${z.textContent}|${z.getAttribute("aria-label")}`);
  }
  expect(seen).toEqual(["160%|확대 배율 160% (눌러서 변경)", "220%|확대 배율 220% (눌러서 변경)", "100%|확대 배율 100% (눌러서 변경)"]);
  const img = screen.getByTestId("lightbox-image");
  const byTap: string[] = [];
  for (let i = 0; i < 3; i++) {
    fireEvent.click(img);
    byTap.push(z.textContent!);
  }
  expect(byTap).toEqual(["160%", "220%", "100%"]);
  expect(box()!.open).toBe(true); // 그림 탭은 닫지 않는다
  expect([nextZoom(100), nextZoom(160), nextZoom(220)]).toEqual([160, 220, 100]);
});

test("t30_k6 mock: 100% is contain-fit inside the stage (small images scale up), 160/220 are 1.6x/2.2x of it", () => {
  expect(fitWidth({ w: 390, h: 684 }, { w: 236, h: 141 })).toBeCloseTo(390);
  expect(fitWidth({ w: 390, h: 200 }, { w: 400, h: 400 })).toBeCloseTo(200);
  expect(fitWidth({ w: 0, h: 684 }, { w: 236, h: 141 })).toBeNull();
});

test("t30_k7 mock: prev/next buttons and ArrowLeft/ArrowRight walk the album, reset zoom to 100, disable at the edges", () => {
  draw("ko", seg("three"));
  fireEvent.click(trigger("d:p2:b0"));
  const prev = screen.getByTestId("lightbox-prev") as HTMLButtonElement;
  const next = screen.getByTestId("lightbox-next") as HTMLButtonElement;
  expect(txt("lightbox-counter")).toBe("1 / 3"); // assetId 없는 6쪽 그림은 앨범에서 빠진다
  expect(prev.disabled).toBe(true);
  expect(next.disabled).toBe(false);
  fireEvent.click(screen.getByTestId("lightbox-zoom"));
  fireEvent.click(next);
  expect([txt("lightbox-counter"), txt("lightbox-page"), txt("lightbox-zoom")]).toEqual(["2 / 3", "4쪽", "100%"]);
  fireEvent.click(screen.getByTestId("lightbox-zoom"));
  fireEvent.keyDown(document.activeElement ?? document.body, { key: "ArrowRight" });
  expect([txt("lightbox-counter"), txt("lightbox-page"), txt("lightbox-zoom")]).toEqual(["3 / 3", "8쪽", "100%"]);
  expect(next.disabled).toBe(true);
  expect(prev.disabled).toBe(false);
  fireEvent.keyDown(document.body, { key: "ArrowLeft" });
  expect(txt("lightbox-counter")).toBe("2 / 3");
  fireEvent.click(prev);
  expect(txt("lightbox-counter")).toBe("1 / 3");
  fireEvent.keyDown(document.body, { key: "ArrowLeft" }); // 첫 그림에서 더 가지 않는다
  expect(txt("lightbox-counter")).toBe("1 / 3");
});

test("t30_k7 mock: when the pressed nav button becomes disabled at the edge, focus moves to the other nav button (stays in the dialog)", () => {
  draw();
  fireEvent.click(trigger("d:p2:b0"));
  const prev = screen.getByTestId("lightbox-prev") as HTMLButtonElement;
  const next = screen.getByTestId("lightbox-next") as HTMLButtonElement;
  next.focus();
  fireEvent.click(next);
  expect(next.disabled).toBe(true);
  expect(document.activeElement).toBe(prev);
  fireEvent.click(prev);
  expect(prev.disabled).toBe(true);
  expect(document.activeElement).toBe(next);
});

test("t30_k7 mock: a single figure disables both prev and next", () => {
  draw("ko", seg("one"));
  fireEvent.click(trigger("d:p2:b0"));
  expect(txt("lightbox-counter")).toBe("1 / 1");
  expect((screen.getByTestId("lightbox-prev") as HTMLButtonElement).disabled).toBe(true);
  expect((screen.getByTestId("lightbox-next") as HTMLButtonElement).disabled).toBe(true);
});

test("t30_k7 mock: album grows when a segment is added while open; current figure kept by blockId", () => {
  const { rerender } = draw("ko", seg("two"));
  fireEvent.click(trigger("d:p4:b0"));
  expect(txt("lightbox-counter")).toBe("2 / 2");
  act(() => rerender(seg("three")));
  expect(txt("lightbox-counter")).toBe("2 / 3");
  expect(txt("lightbox-page")).toBe("4쪽");
  expect((screen.getByTestId("lightbox-next") as HTMLButtonElement).disabled).toBe(false);
});

test("t30_k7 mock: when the current figure leaves the album the next one (else previous) is shown; none left closes", () => {
  expect(fallbackIndex(1, 2)).toBe(1);
  expect(fallbackIndex(2, 2)).toBe(1);
  expect(fallbackIndex(0, 0)).toBeNull();
  draw("ko", seg("two"));
  fireEvent.click(trigger("d:p2:b0"));
  fireEvent.error(trigger("d:p2:b0").querySelector("img")!); // 열린 동안 현재 그림이 실패
  expect(txt("lightbox-counter")).toBe("1 / 1");
  expect(txt("lightbox-page")).toBe("4쪽");
  fireEvent.error(trigger("d:p4:b0").querySelector("img")!);
  expect(box()).toBeNull();
});

test.each(["close", "stage", "escape"] as const)("t30_k8 mock: closing by %s returns focus to the trigger that opened it (also after navigating)", (how) => {
  draw();
  const opener = trigger("d:p2:b0");
  fireEvent.click(opener);
  fireEvent.click(screen.getByTestId("lightbox-next")); // 넘긴 뒤 닫아도 처음 연 트리거로
  expect(txt("lightbox-counter")).toBe("2 / 2");
  const spy = vi.spyOn(opener, "focus");
  if (how === "close") fireEvent.click(screen.getByTestId("lightbox-close"));
  else if (how === "stage") fireEvent.click(screen.getByTestId("lightbox-stage"));
  else act(() => box()!.close()); // 네이티브 Escape(cancel → close)와 같은 close 이벤트 경로
  expect(box()).toBeNull();
  expect(document.activeElement).toBe(opener);
  expect(spy).toHaveBeenCalledWith({ preventScroll: true });
  expect(document.documentElement.hasAttribute("data-lightbox")).toBe(false); // 잠금 해제
});

test("t30_k8 mock: clicking the image or a control does not close", () => {
  draw();
  fireEvent.click(trigger("d:p2:b0"));
  fireEvent.click(screen.getByTestId("lightbox-image"));
  fireEvent.click(screen.getByTestId("lightbox-zoom"));
  fireEvent.click(screen.getByTestId("lightbox-next"));
  fireEvent.click(screen.getByTestId("lightbox-prev"));
  fireEvent.click(screen.getByTestId("lightbox-counter"));
  expect(box()!.open).toBe(true);
});

test("t30_k9 mock: original button closes first and calls onOpenOriginal with the current figure (after navigating too)", () => {
  const { open } = draw();
  fireEvent.click(trigger("d:p2:b0"));
  fireEvent.click(screen.getByTestId("lightbox-next"));
  const order: string[] = [];
  open.mockImplementation(() => order.push(box()?.open ? "called-while-open" : "called-after-close"));
  fireEvent.click(screen.getByTestId("lightbox-original"));
  expect(box()).toBeNull();
  expect(open).toHaveBeenCalledTimes(1);
  expect(open).toHaveBeenCalledWith({ page: 4, blockId: "d:p4:b0", kind: "figure" });
  expect(order).toEqual(["called-after-close"]);
});

test("t30_k9 mock: without onOpenOriginal the original button is not rendered", () => {
  draw("ko", seg(), false);
  fireEvent.click(trigger("d:p2:b0"));
  expect(screen.queryByTestId("lightbox-original")).toBeNull();
  expect(screen.getByTestId("lightbox-zoom")).toBeTruthy();
});

// T30 재개 1(T28 라운드 1 K9 B, DEC-251): 스크롤바 자리는 열기 직전 일반 스크롤바가 폭을 차지했을 때만 남긴다(시트 DEC-249와 같은 방식)
function withClientWidth(w: number, fn: () => void) {
  const root = document.documentElement;
  Object.defineProperty(root, "clientWidth", { configurable: true, get: () => w });
  try {
    fn();
  } finally {
    delete (root as unknown as Record<string, unknown>).clientWidth;
  }
}

test("t30_k10 mock: overlay or hidden scrollbar (width 0) -> lock without gutter attribute; close removes both", () => {
  withClientWidth(window.innerWidth, () => {
    draw();
    fireEvent.click(trigger("d:p2:b0"));
    expect(document.documentElement.getAttribute(LOCK_ATTR)).toBe("open");
    expect(document.documentElement.hasAttribute(LOCK_GUTTER_ATTR)).toBe(false);
    fireEvent.click(screen.getByTestId("lightbox-close"));
    expect(document.documentElement.hasAttribute(LOCK_ATTR)).toBe(false);
    expect(document.documentElement.hasAttribute(LOCK_GUTTER_ATTR)).toBe(false);
  });
});

test("t30_k10 mock: classic scrollbar taking width -> gutter attribute while open; close (and unmount) removes it", () => {
  withClientWidth(window.innerWidth - 15, () => {
    draw();
    fireEvent.click(trigger("d:p2:b0"));
    expect(document.documentElement.getAttribute(LOCK_ATTR)).toBe("open");
    expect(document.documentElement.hasAttribute(LOCK_GUTTER_ATTR)).toBe(true);
    fireEvent.click(screen.getByTestId("lightbox-close"));
    expect(document.documentElement.hasAttribute(LOCK_GUTTER_ATTR)).toBe(false);
    fireEvent.click(trigger("d:p2:b0"));
    expect(document.documentElement.hasAttribute(LOCK_GUTTER_ATTR)).toBe(true);
    cleanup(); // 열린 채 언마운트
    expect(document.documentElement.hasAttribute(LOCK_ATTR)).toBe(false);
    expect(document.documentElement.hasAttribute(LOCK_GUTTER_ATTR)).toBe(false);
  });
});

test("t30_k10 mock: css reserves the scrollbar gutter only with the gutter attribute", () => {
  const css = readFileSync(resolve(import.meta.dirname, "../styles.css"), "utf-8");
  const base = css.match(/:root\[data-lightbox="open"\]\s*\{([^}]*)\}/);
  expect(base?.[1]).toMatch(/overflow:\s*hidden/);
  expect(base?.[1]).not.toMatch(/scrollbar-gutter/);
  expect(css).toMatch(/:root\[data-lightbox="open"\]\[data-lightbox-gutter\]\s*\{[^}]*scrollbar-gutter:\s*stable/);
});
