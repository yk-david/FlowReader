// M(T11a): 지연 응답 mock으로 대기 표시(PreparingIndicator)의 표시·소멸·위치·알림 중복 없음을 확인한다. 인수 증거 아님.
// jsdom은 CSS 애니메이션·matchMedia를 평가하지 못하므로 움직임·reduced-motion·레이아웃은 e2e(R, e2e/test_t11a_preparing.py)에서 판정한다.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { menuItem } from "../settings/menuTestUtils";
import { afterEach, beforeEach, expect, test } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { Block, Segment } from "../api/types";
import { bookmarkKey } from "../bookmarks/bookmarks";
import { DOC } from "../fixtures";
import { PreparingIndicator } from "../reader/PreparingIndicator";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = () => {};
});
afterEach(cleanup);

const mk = (s: number, e: number): Segment => {
  const blocks: Block[] = [];
  for (let p = s; p <= e; p++) blocks.push({ blockId: `${DOC.documentId}:p${p}:b0`, kind: "paragraph", readingOrder: p - s, page: p, bbox: [0, 0, 1, 1], text: `${p}쪽 문단` });
  return { documentId: DOC.documentId, startPage: s, endPage: e, status: "done", cacheHit: false, noTextPages: [], blocks };
};

interface Gate {
  resolve: (s: Segment) => void;
  reject: (e: unknown) => void;
  range: string;
}

/** 업로드와 모든 구간 요청을 수동으로 풀 수 있게 하는 api. `hold`가 true인 요청만 지연한다. */
function gatedApi(hold: (s: number, e: number) => boolean, holdUpload = false) {
  const gates: Gate[] = [];
  const api: Api = {
    uploadDocument: () =>
      holdUpload
        ? new Promise((resolve, reject) => gates.push({ resolve: () => resolve(DOC), reject, range: "upload" }))
        : Promise.resolve(DOC),
    requestSegment: (_i, s, e) =>
      hold(s, e) ? new Promise<Segment>((resolve, reject) => gates.push({ resolve, reject, range: `${s}-${e}` })) : Promise.resolve(mk(s, e)),
  };
  return { api, gates };
}

const renderApp = (api: Api) =>
  render(
    <SettingsProvider>
      <AppShell api={api} />
    </SettingsProvider>,
  );
const pickFile = async () => {
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf", { type: "application/pdf" })] } }));
};
const settle = async () => act(async () => {});
const click = async (id: string) => act(async () => fireEvent.click(screen.getByTestId(id)));
const indicators = () => screen.queryAllByTestId("preparing-indicator");
const live = () => screen.getByTestId("live-region").textContent;
const seed = (page: number) =>
  localStorage.setItem(bookmarkKey(DOC.documentId), JSON.stringify([{ documentId: DOC.documentId, page, blockId: `${DOC.documentId}:p${page}:b0`, textPreview: `${page}쪽 문단`, createdAt: "t" }]));

test("q_nf_a11y_1 mock: component alone shows text and an aria-hidden bar, no progressbar/percent/live", () => {
  render(<PreparingIndicator text="6–10쪽 준비 중" testId="x" />);
  const root = screen.getByTestId("preparing-indicator");
  expect(screen.getByTestId("x").textContent).toBe("6–10쪽 준비 중");
  expect(screen.getByTestId("preparing-bar").getAttribute("aria-hidden")).toBe("true");
  expect(root.querySelector('[role="progressbar"], [aria-valuenow], [aria-live], [role="status"]')).toBeNull();
  expect(root.textContent).not.toContain("%");
});

test("q_nf_a11y_1 mock: open screen shows one indicator while uploading and while preparing the first segment, none after; announce once", async () => {
  const { api, gates } = gatedApi((s) => s === 1, true);
  renderApp(api);
  await pickFile();
  expect(indicators()).toHaveLength(1);
  expect(screen.getByTestId("preparing-indicator").contains(screen.getByTestId("open-status"))).toBe(true);
  expect(screen.getByTestId("preparing-bar")).toBeTruthy();
  const uploadText = screen.getByTestId("open-status").textContent;
  expect(live()).toBe(uploadText);
  await act(async () => gates[0].resolve(mk(1, 1))); // 업로드 완료 → 첫 구간 요청 중
  expect(indicators()).toHaveLength(1);
  expect(screen.getByTestId("open-status").textContent).toBe("1–5쪽 준비 중");
  expect(live()).toBe("1–5쪽 준비 중");
  expect(document.querySelectorAll('[role="status"], [aria-live]').length).toBe(1); // 알림 영역 한 곳뿐
  await act(async () => gates[1].resolve(mk(1, 5)));
  expect(indicators()).toHaveLength(0);
  expect(screen.queryByTestId("open-status")).toBeNull();
});

test("q_nf_a11y_1 mock: first segment failure removes the indicator and shows open-error", async () => {
  const { api, gates } = gatedApi((s) => s === 1);
  renderApp(api);
  await pickFile();
  await settle();
  expect(indicators()).toHaveLength(1);
  await act(async () => gates[0].reject(new ApiError("parse_failed")));
  expect(indicators()).toHaveLength(0);
  expect(screen.getByTestId("open-error").dataset.code).toBe("parse_failed");
});

test("q_fr003_1 mock: next segment shows one indicator at the end of the panel, buttons disabled, none after done", async () => {
  const { api, gates } = gatedApi((s) => s === 6);
  renderApp(api);
  await pickFile();
  await settle();
  expect(indicators()).toHaveLength(0);
  const panel = screen.getByTestId("segment-panel");
  const slot = screen.getByTestId("segment-end-slot"); // DEC-081: 자리는 항상 예약, 비어 있으면 숨김·글자 없음
  expect(panel.lastElementChild).toBe(slot);
  expect(slot.getAttribute("aria-hidden")).toBe("true");
  expect(slot.childElementCount).toBe(0);
  expect(slot.textContent).toBe("");
  await click("next-segment");
  expect(indicators()).toHaveLength(1);
  expect(panel.lastElementChild).toBe(slot); // 슬롯은 같은 요소, 패널 맨 끝
  expect(slot.lastElementChild).toBe(screen.getByTestId("preparing-indicator"));
  expect(slot.hasAttribute("aria-hidden")).toBe(false);
  expect(screen.getByTestId("segment-more-status").textContent).toBe("6–10쪽 준비 중");
  expect(screen.getByTestId("preparing-indicator").querySelector('[role="status"], [aria-live], [role="progressbar"]')).toBeNull();
  expect((screen.getByTestId("next-segment") as HTMLButtonElement).disabled).toBe(true);
  expect(live()).toBe("6–10쪽 준비 중");
  expect(screen.queryAllByTestId("bookmark-wait-status")).toHaveLength(0); // 목록 안 표시 없음
  await act(async () => gates[0].resolve(mk(6, 10)));
  expect(indicators()).toHaveLength(0);
  expect(screen.getByTestId("segment-end-slot")).toBe(slot);
  expect(slot.getAttribute("aria-hidden")).toBe("true");
  expect(slot.childElementCount).toBe(0);
});

test("q_fr003_4 mock: next segment failure removes the indicator, shows retry; retry shows it again then removes it", async () => {
  const { api, gates } = gatedApi((s) => s === 6);
  renderApp(api);
  await pickFile();
  await settle();
  await click("next-segment");
  await act(async () => gates[0].reject(new ApiError("parse_failed")));
  expect(indicators()).toHaveLength(0);
  expect(screen.getByTestId("segment-more-error").dataset.code).toBe("parse_failed");
  await click("segment-retry");
  expect(indicators()).toHaveLength(1);
  expect(screen.queryByTestId("segment-more-error")).toBeNull();
  await act(async () => gates[1].resolve(mk(6, 10)));
  expect(indicators()).toHaveLength(0);
});

test("q_fr003_3 mock: segment move shows one indicator in the panel only (none inside the bookmark list)", async () => {
  const { api, gates } = gatedApi((s) => s === 11);
  renderApp(api);
  await pickFile();
  await settle();
  // T23: 시트는 한 번에 하나라 구간 칩으로 이동한 뒤(시트 닫힘) 요청 중에 북마크 목록 시트를 펼친다(같은 의미: 목록이 펼쳐진 채 구간 이동 대기)
  await click("dock-segments");
  await act(async () => fireEvent.click(document.querySelector<HTMLElement>('[data-testid="segment-chip"][data-start="11"]')!));
  await click("bookmark-toggle");
  expect(screen.getByTestId("bookmark-list")).toBeTruthy();
  expect(indicators()).toHaveLength(1);
  expect(screen.getByTestId("segment-more-status").textContent).toBe("11쪽 준비 중");
  expect(screen.queryAllByTestId("bookmark-wait-status")).toHaveLength(0);
  await act(async () => gates[0].resolve(mk(11, 11)));
  expect(indicators()).toHaveLength(0);
});

test("q_fr004_3 mock: bookmark move to an unprepared segment shows panel-end + in-list indicators, one announcement, both gone after done", async () => {
  seed(11);
  const { api, gates } = gatedApi((s) => s === 11);
  renderApp(api);
  await pickFile();
  await settle();
  await click("bookmark-toggle");
  await click("bookmark-go");
  expect(indicators()).toHaveLength(2);
  expect(screen.getByTestId("segment-more-status").textContent).toBe("11쪽 준비 중");
  expect(screen.getByTestId("bookmark-wait-status").textContent).toBe("11쪽 준비 중");
  expect(screen.getByTestId("bookmark-list").contains(screen.getByTestId("bookmark-wait-status"))).toBe(true);
  expect(screen.getByTestId("bookmark-list").querySelector('[role="status"], [aria-live], [role="progressbar"]')).toBeNull();
  expect(document.querySelectorAll('[role="status"], [aria-live]').length).toBe(1);
  expect(live()).toBe("11쪽 준비 중");
  await act(async () => gates[0].resolve(mk(11, 11)));
  expect(indicators()).toHaveLength(0);
});

test("q_fr004_3 mock: bookmark move failure removes both indicators; collapsed list never shows the in-list indicator", async () => {
  seed(11);
  const { api, gates } = gatedApi((s) => s === 11);
  renderApp(api);
  await pickFile();
  await settle();
  await click("bookmark-toggle");
  await click("bookmark-go");
  await act(async () => gates[0].reject(new ApiError("parse_failed")));
  expect(indicators()).toHaveLength(0);
  expect(screen.getByTestId("segment-more-error").dataset.code).toBe("parse_failed");
  // 접힌 목록: 패널의 재시도(북마크 출처 아님)에서는 목록 안 표시가 없고 패널 끝 1개만 있다
  await click("segment-retry");
  expect(indicators()).toHaveLength(1);
  expect(screen.queryAllByTestId("bookmark-wait-status")).toHaveLength(0);
  await act(async () => gates[1].resolve(mk(11, 11)));
  expect(indicators()).toHaveLength(0);
});

test("q_fr004_3 mock: collapsed bookmark list renders no in-list indicator during a bookmark move", async () => {
  seed(11);
  const { api, gates } = gatedApi((s) => s === 11);
  renderApp(api);
  await pickFile();
  await settle();
  await click("bookmark-toggle"); // 펼침
  await click("bookmark-go");
  expect(indicators()).toHaveLength(2);
  await click("bookmark-toggle"); // 요청 중 접기
  expect(screen.queryByTestId("bookmark-wait-status")).toBeNull();
  expect(indicators()).toHaveLength(1);
  await act(async () => gates[0].resolve(mk(11, 11)));
  expect(indicators()).toHaveLength(0);
});

test("q_ui002_1 mock: English announce text during a request is the selected-language preparing text, once", async () => {
  const { api, gates } = gatedApi((s) => s === 6);
  renderApp(api);
  await pickFile();
  await settle();
  await act(async () => fireEvent.click(menuItem("English")));
  await click("next-segment");
  expect(screen.getByTestId("segment-more-status").textContent).toBe("Pages 6–10 preparing");
  expect(live()).toBe("Pages 6–10 preparing");
  expect(document.querySelectorAll('[role="status"], [aria-live]').length).toBe(1);
  await act(async () => gates[0].resolve(mk(6, 10)));
  expect(indicators()).toHaveLength(0);
});
