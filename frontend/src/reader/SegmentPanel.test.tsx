// M: 구간 패널 한 줄 요약(DR-06, T31 K1·K2·K3)의 마크업과 남은 쪽 계산만 확인한다(인수 증거가 아니다. 실제 샘플·화면은 e2e R).
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test } from "vitest";
import type { Segment } from "../api/types";
import { DOC } from "../fixtures";
import { SettingsProvider } from "../settings/SettingsContext";
import { remainingPages, SegmentPanel } from "./SegmentPanel";
import { INITIAL, pendingSlots, type Session } from "./session";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(cleanup);

const seg = (s: number, e: number): Segment => ({ documentId: DOC.documentId, startPage: s, endPage: e, status: "done", cacheHit: false, noTextPages: [], blocks: [] });
const sess = (total: number, segments: Segment[]): Session => ({ ...INITIAL, phase: "ready", document: { ...DOC, totalPages: total }, segment: segments[0] ?? null, segments });

function panel(lang: "ko" | "en", total: number, segments: Segment[], readPage = 1) {
  const store = new Map<string, string>([["flowreader.lang", lang]]);
  const storage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v) };
  render(
    <SettingsProvider storage={storage}>
      <SegmentPanel session={sess(total, segments)} readPage={readPage} onRequest={() => {}} />
    </SettingsProvider>,
  );
  return screen.getByTestId("segment-panel");
}
const text = (id: string) => screen.getByTestId(id).textContent;
const directP = (root: HTMLElement) => Array.from(root.children).filter((e) => e.tagName === "P");

describe("t31_k2 remainingPages (M)", () => {
  test("t31_k2 mock: 11-page sample states 1–5 → 6, 1–10 → 1, 1–11 → 0, 1–5·11 → 5", () => {
    expect(remainingPages([seg(1, 5)], 11)).toBe(6);
    expect(remainingPages([seg(1, 5), seg(6, 10)], 11)).toBe(1);
    expect(remainingPages([seg(1, 5), seg(6, 10), seg(11, 11)], 11)).toBe(0);
    expect(remainingPages([seg(1, 5), seg(11, 11)], 11)).toBe(5);
  });
  test("t31_k2 mock: 51-page fake document with 1–15 ready → 36", () => {
    expect(remainingPages([seg(1, 5), seg(6, 10), seg(11, 15)], 51)).toBe(36);
  });
  test("t31_k2 mock: duplicated or overlapping segments are counted once; never below 0", () => {
    expect(remainingPages([seg(1, 5), seg(1, 5)], 11)).toBe(6);
    expect(remainingPages([seg(1, 5), seg(3, 7)], 11)).toBe(4);
    expect(remainingPages([seg(1, 5)], 3)).toBe(0); // 총 쪽수보다 넓은 입력도 0에서 자른다
    expect(remainingPages([], 0)).toBe(0);
  });
  test("t31_k2 mock: K > 0 ⇔ pendingSlots is not empty (boundary pages 1·5·11·51)", () => {
    const cases: [number, Segment[]][] = [
      [1, []],
      [1, [seg(1, 1)]],
      [5, [seg(1, 5)]],
      [11, [seg(1, 5)]],
      [11, [seg(1, 5), seg(6, 10)]],
      [11, [seg(1, 5), seg(11, 11)]],
      [11, [seg(1, 5), seg(6, 10), seg(11, 11)]],
      [51, [seg(1, 5)]],
      [51, [seg(1, 5), seg(51, 51)]],
      [51, Array.from({ length: 11 }, (_, i) => seg(i * 5 + 1, Math.min(i * 5 + 5, 51)))],
    ];
    for (const [total, segs] of cases) {
      const k = remainingPages(segs, total);
      expect(k > 0, `${total}:${segs.map((g) => `${g.startPage}-${g.endPage}`).join(",")}`).toBe(pendingSlots(segs, total).length > 0);
    }
  });
});

describe("t31_k1 summary line markup (M)", () => {
  test("t31_k1_k2_k3 mock (ko, 1–5): one p.seg-summary holds position · pending in order, no aria-label, two direct p", () => {
    const root = panel("ko", 11, [seg(1, 5)]);
    const pos = screen.getByTestId("reading-position");
    const pend = screen.getByTestId("segment-pending");
    const line = pos.parentElement!;
    expect(line.tagName).toBe("P");
    expect(line.className).toBe("seg-summary");
    expect(line.parentElement).toBe(root);
    expect(pend.parentElement).toBe(line);
    expect(pos.tagName).toBe("SPAN");
    expect(pend.tagName).toBe("SPAN");
    const kids = Array.from(line.children);
    expect(kids.length).toBe(3);
    expect(kids[0]).toBe(pos);
    expect(kids[1].tagName).toBe("SPAN");
    expect(kids[1].getAttribute("aria-hidden")).toBe("true");
    expect(kids[1].textContent).toBe(" · ");
    expect(kids[2]).toBe(pend);
    for (const e of [line, ...kids]) expect(e.hasAttribute("aria-label")).toBe(false);
    expect(text("segment-status")).toBe("1–5쪽 준비 완료");
    expect(text("reading-position")).toBe("읽은 위치 1쪽");
    expect(text("segment-pending")).toBe("남은 6쪽은 필요할 때 준비");
    expect(line.textContent).toBe("읽은 위치 1쪽 · 남은 6쪽은 필요할 때 준비");
    expect(directP(root).length).toBe(2);
  });
  test("t31_k1_k2 mock (ko, 1–10): one page left uses the singular key text", () => {
    panel("ko", 11, [seg(1, 5), seg(6, 10)], 10);
    expect(text("segment-status")).toBe("1–10쪽 준비 완료");
    expect(text("reading-position")).toBe("읽은 위치 10쪽");
    expect(text("segment-pending")).toBe("남은 1쪽은 필요할 때 준비");
  });
  test("t31_k1_k2 mock (ko, 1–11): no separator, no pending span; three direct p (status·summary·all-ready)", () => {
    const root = panel("ko", 11, [seg(1, 5), seg(6, 10), seg(11, 11)], 11);
    const line = screen.getByTestId("reading-position").parentElement!;
    expect(line.className).toBe("seg-summary");
    expect(line.children.length).toBe(1);
    expect(line.querySelector('[aria-hidden="true"]')).toBeNull();
    expect(screen.queryByTestId("segment-pending")).toBeNull();
    expect(line.textContent).toBe("읽은 위치 11쪽");
    const ps = directP(root);
    expect(ps.length).toBe(3);
    expect(ps.map((p) => p.getAttribute("data-testid") ?? p.className)).toEqual(["segment-status", "seg-summary", "segment-all-ready"]);
  });
  test("t31_k2 mock (ko, 1–5·11): five pages left, coexists with segment-all-ready (DEC-213 (d))", () => {
    // T27(DEC-159 (6)): 다음 구간은 읽던 쪽 기준. 11쪽을 읽는 중이면 뒤에 미준비 창이 없어 완료 글자, 앞쪽(6–10)이 남았으므로 "뒤쪽 구간" 문구(DEC-237)
    panel("ko", 11, [seg(1, 5), seg(11, 11)], 11);
    expect(text("segment-status")).toBe("1–5쪽 준비 완료, 11쪽 준비 완료");
    expect(text("segment-pending")).toBe("남은 5쪽은 필요할 때 준비");
    expect(text("segment-all-ready")).toBe("뒤쪽 구간이 모두 준비되었습니다.");
    expect(screen.queryByTestId("next-segment")).toBeNull();
  });
  test("t31_k2_k3 mock (ko, 51 pages, 1–15 ready, readPage 14)", () => {
    panel("ko", 51, [seg(1, 5), seg(6, 10), seg(11, 15)], 14);
    expect(text("segment-status")).toBe("1–15쪽 준비 완료");
    expect(text("reading-position")).toBe("읽은 위치 14쪽");
    expect(text("segment-pending")).toBe("남은 36쪽은 필요할 때 준비");
    expect(screen.getByTestId("reading-position").parentElement!.textContent).toBe("읽은 위치 14쪽 · 남은 36쪽은 필요할 때 준비");
  });
  test("t31_k1_k2_k3 mock (en): 1–5 plural, 1–10 singular (DEC-214), 1–11 position only", () => {
    panel("en", 11, [seg(1, 5)]);
    expect(text("reading-position")).toBe("Reading p.1");
    expect(text("segment-pending")).toBe("6 more pages load on demand");
    expect(screen.getByTestId("reading-position").parentElement!.textContent).toBe("Reading p.1 · 6 more pages load on demand");
    cleanup();
    panel("en", 11, [seg(1, 5), seg(6, 10)], 10);
    expect(text("segment-pending")).toBe("1 more page loads on demand");
    cleanup();
    panel("en", 11, [seg(1, 5), seg(6, 10), seg(11, 11)], 11);
    expect(text("reading-position")).toBe("Reading p.11");
    expect(screen.queryByTestId("segment-pending")).toBeNull();
  });
  test("t31_k4 mock: segment-status stays the first direct child and segment-end-slot the last", () => {
    const root = panel("ko", 11, [seg(1, 5)]);
    expect(root.firstElementChild!.getAttribute("data-testid")).toBe("segment-status");
    expect(root.lastElementChild!.getAttribute("data-testid")).toBe("segment-end-slot");
  });
});
