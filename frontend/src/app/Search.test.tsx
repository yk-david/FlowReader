// M: T27 검색 시트·결과 이동·미리보기 창 요청·이동 실패 안내·빈칸(가짜 api·가짜 텍스트층). 인수 증거 아님(인수는 e2e R).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import type { Api } from "../api/client";
import type { Block, Segment } from "../api/types";
import { DOC } from "../fixtures";
import type { TextLayerSource } from "../search/textLayer";
import { menuItem } from "../settings/menuTestUtils";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";

let scrolled: HTMLElement[] = [];
beforeEach(() => {
  localStorage.clear();
  scrolled = [];
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = function (this: HTMLElement) {
    scrolled.push(this);
  };
});
afterEach(cleanup);

const P = (page: number, i: number, text: string): Block => ({ blockId: `d:p${page}:b${i}`, kind: "paragraph", readingOrder: i, page, bbox: [0, 0, 1, 1], text });
const mk = (s: number, e: number, blocks: Block[]): Segment => ({ documentId: DOC.documentId, startPage: s, endPage: e, status: "done", cacheHit: false, noTextPages: [], blocks });
const SEGS: Record<number, Segment> = {
  1: mk(1, 5, [P(1, 0, "첫 쪽 문단"), P(4, 0, "첫차가 다리를 건널 때 강물 위로 빛이 번지는 이른 시간"), P(4, 1, "넷째 쪽 둘째 문단")]),
  6: mk(6, 10, [P(6, 0, "여섯째 쪽"), P(8, 0, "앞 문단"), P(8, 1, "연한 칸은 주로 언덕 위 주택가였다.")]),
  11: mk(11, 11, [P(11, 0, "마지막 쪽")]),
};

async function setup(opts: { pages?: Record<number, string>; seg6?: Segment } = {}) {
  const calls: string[] = [];
  const bodies: string[] = [];
  const reads: number[][] = [];
  const api: Api = {
    uploadDocument: async (f) => (bodies.push(f.name), DOC),
    requestSegment: async (id, s, e) => {
      calls.push(`${s}-${e}`);
      bodies.push(`${id}:${s}:${e}`);
      return s === 6 && opts.seg6 ? opts.seg6 : SEGS[s];
    },
  };
  const pages = opts.pages ?? { 6: "여섯째 쪽", 7: "", 8: "앞 문단 연한 칸은 주로 언덕 위\n주택가였다.", 9: "", 10: "", 11: "마지막 쪽" };
  const textLayer: TextLayerSource = { read: async (_f, ps) => (reads.push(ps), new Map(ps.map((p) => [p, pages[p] ?? ""]))) };
  render(
    <SettingsProvider>
      <AppShell api={api} textLayer={textLayer} />
    </SettingsProvider>,
  );
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf", { type: "application/pdf" })] } }));
  await act(async () => {});
  return { calls, bodies, reads };
}
const live = () => screen.getByTestId("live-region").textContent;
const click = async (el: Element) => act(async () => fireEvent.click(el));
async function searchFor(q: string) {
  if (!screen.queryByTestId("sheet-search")) await click(screen.getByTestId("search-open"));
  await act(async () => fireEvent.change(screen.getByTestId("search-input"), { target: { value: q } }));
  await act(async () => fireEvent.submit(screen.getByTestId("search-input").closest("form")!));
  await act(async () => {});
}
const results = () => [...document.querySelectorAll<HTMLElement>('[data-testid="search-result"]')].map((e) => `${e.dataset.kind}:${e.dataset.page}`);

test("t27_k4_k8 mock: exact search (spacing variant) jumps to the block with no request; count announced once; query never sent", async () => {
  const { calls, bodies, reads } = await setup();
  const btn = screen.getByTestId("search-open");
  expect(btn.getAttribute("aria-label")).toBe("본문 검색");
  expect(btn.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
  await searchFor("  강물   위로 빛이 ");
  expect(results()).toEqual(["exact:4"]);
  expect(screen.getByTestId("search-status").textContent).toBe("정확 1건 · 미리보기 0건");
  expect(live()).toBe("정확 1건 · 미리보기 0건");
  expect(document.querySelectorAll('[role="status"]').length).toBe(1);
  expect(screen.getByTestId("search-go").textContent).toBe("정확 · 4쪽 · 첫차가 다리를 건널 때 강물 위로 빛이 번지는 이른 시간");
  expect(reads).toEqual([[6, 7, 8, 9, 10, 11]]); // 미준비 쪽만 텍스트층
  await click(screen.getByTestId("search-go"));
  expect(screen.queryByTestId("sheet-search")).toBeNull();
  expect(scrolled.at(-1)?.dataset.blockId).toBe("d:p4:b0");
  expect(live()).toBe("4쪽 검색 결과로 이동했습니다.");
  expect(calls).toEqual(["1-5"]); // 검색·이동 동안 구간 요청 0
  expect(bodies.some((x) => x.includes("강물"))).toBe(false);
  expect(document.activeElement).toBe(screen.getByTestId("search-open")); // 시트 닫힘 → 연 버튼으로 초점 복귀
});

test("t27_k5 mock: preview result for page 8 requests only 6–10, then lands on the matching block", async () => {
  const { calls } = await setup();
  await searchFor("언덕 위 주택가");
  expect(results()).toEqual(["preview:8"]);
  expect(screen.getByTestId("search-go").textContent).toContain("미리보기(근사치) · 8쪽 · ");
  expect(calls).toEqual(["1-5"]);
  await click(screen.getByTestId("search-go"));
  await act(async () => {});
  expect(calls).toEqual(["1-5", "6-10"]);
  expect(scrolled.at(-1)?.dataset.blockId).toBe("d:p8:b1");
  expect(live()).toBe("8쪽 검색 결과로 이동했습니다.");
});

test("t27_k6 mock (M injection): text layer has it but the converted blocks do not → page 8 divider + notFoundOnPage", async () => {
  const { calls } = await setup({ seg6: mk(6, 10, [P(6, 0, "여섯째 쪽"), P(8, 0, "다르게 변환된 문단")]) });
  await searchFor("언덕 위 주택가");
  await click(screen.getByTestId("search-go"));
  await act(async () => {});
  expect(calls).toEqual(["1-5", "6-10"]);
  const el = scrolled.at(-1)!;
  expect(el.tagName).toBe("SECTION");
  expect(el.dataset.page).toBe("8");
  expect(live()).toBe("정확한 위치를 찾지 못해 8쪽 처음으로 이동했습니다");
  await act(async () => fireEvent.click(menuItem("English")));
  expect(live()).toBe("Could not find the exact spot, so moved to the start of page 8");
});

test("t27_k7_k8 mock: too short, none, ESC closes, results stay in memory", async () => {
  await setup();
  await searchFor(" 가 ");
  expect(screen.getByTestId("search-status").textContent).toBe("두 글자 이상 입력해 주세요.");
  expect(live()).toBe("두 글자 이상 입력해 주세요.");
  expect(screen.queryByTestId("search-results")).toBeNull();
  await searchFor("없는구절");
  expect(live()).toBe("검색 결과가 없습니다.");
  const sheet = screen.getByTestId("sheet-search");
  expect(sheet.getAttribute("role")).toBe("dialog");
  expect(sheet.getAttribute("aria-label")).toBe("본문 검색");
  expect((screen.getByTestId("search-input") as HTMLInputElement).type).toBe("search");
  expect(screen.getByLabelText("검색어")).toBe(screen.getByTestId("search-input"));
  await act(async () => fireEvent.keyDown(document, { key: "Escape" }));
  expect(screen.queryByTestId("sheet-search")).toBeNull();
  expect(document.activeElement).toBe(screen.getByTestId("search-open"));
  await click(screen.getByTestId("search-open"));
  expect((screen.getByTestId("search-input") as HTMLInputElement).value).toBe("없는구절");
});

test("t27_k1_k3 mock: chip [11] leaves a 6–10 gap; gap button requests only 6–10; next and all-after-ready texts", async () => {
  const { calls } = await setup();
  await click(screen.getByTestId("dock-segments"));
  await click(document.querySelector('[data-testid="segment-chip"][data-start="11"]')!);
  expect(calls).toEqual(["1-5", "11-11"]);
  const gap = screen.getByTestId("segment-gap");
  expect([gap.dataset.start, gap.dataset.end]).toEqual(["6", "10"]);
  expect(gap.querySelector("p")!.textContent).toBe("6–10쪽 준비 안 됨");
  expect(screen.getByTestId("segment-gap-load").textContent).toBe("이 구간 변환");
  expect(gap.hasAttribute("data-block-id")).toBe(false);
  // 쪽 순서: 1–5 블록 → 빈칸 → 11쪽
  const order = [...screen.getByTestId("reader-body").querySelectorAll<HTMLElement>('section.page, [data-testid="segment-gap"]')].map((e) => e.dataset.page ?? `gap${e.dataset.start}`);
  expect(order).toEqual(["1", "4", "gap6", "11"]);
  expect(screen.getByTestId("next-segment").textContent).toBe("다음 구간 읽기 · 6–10쪽"); // 읽은 위치 1쪽 창 뒤 첫 미준비
  await click(screen.getByTestId("segment-gap-load"));
  expect(calls).toEqual(["1-5", "11-11", "6-10"]);
  expect(screen.queryByTestId("segment-gap")).toBeNull();
  expect(screen.getByTestId("segment-all-ready").textContent).toBe("마지막 구간까지 준비되었습니다.");
  const ids = [...screen.getByTestId("reader-body").querySelectorAll<HTMLElement>("[data-block-id]")].map((e) => e.dataset.blockId);
  expect(new Set(ids).size).toBe(ids.length);
  expect(ids).toEqual(["d:p1:b0", "d:p4:b0", "d:p4:b1", "d:p6:b0", "d:p8:b0", "d:p8:b1", "d:p11:b0"]);
});

test("t27_k1 mock: while the gap window loads, the gap shows the existing preparing indicator (text, no live region)", async () => {
  let release!: () => void;
  const calls: string[] = [];
  const api: Api = {
    uploadDocument: async () => DOC,
    requestSegment: (_i, s) => (calls.push(String(s)), s === 6 ? new Promise<Segment>((r) => (release = () => r(SEGS[6]))) : Promise.resolve(SEGS[s])),
  };
  render(<SettingsProvider><AppShell api={api} textLayer={{ read: async () => new Map() }} /></SettingsProvider>);
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf")] } }));
  await act(async () => {});
  await click(screen.getByTestId("dock-segments"));
  await click(document.querySelector('[data-testid="segment-chip"][data-start="11"]')!);
  await click(screen.getByTestId("segment-gap-load"));
  const gap = screen.getByTestId("segment-gap");
  expect(gap.dataset.state).toBe("loading");
  expect(screen.getByTestId("segment-gap-status").textContent).toBe("6–10쪽 준비 중");
  expect(gap.querySelector('[aria-live], [role="progressbar"]')).toBeNull();
  expect(screen.queryByTestId("segment-gap-load")).toBeNull();
  await act(async () => release());
  expect(screen.queryByTestId("segment-gap")).toBeNull();
  expect(calls).toEqual(["1", "11", "6"]);
});
