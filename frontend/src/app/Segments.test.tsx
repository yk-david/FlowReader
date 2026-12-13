// M: 가짜 api로 다음 구간·구간 이동·실패·재시도·알림을 확인한다(인수 증거 아님, 인수는 e2e R).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { menuItem } from "../settings/menuTestUtils";
import { afterEach, beforeEach, expect, test } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { Block, Segment } from "../api/types";
import { DOC } from "../fixtures";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = () => {};
});
afterEach(cleanup);

const mk = (s: number, e: number): Segment => {
  const blocks: Block[] = [{ blockId: `d:p${s}:b0`, kind: "paragraph", readingOrder: s, page: s, bbox: [0, 0, 1, 1], text: `본문 ${s}쪽` }];
  return { documentId: DOC.documentId, startPage: s, endPage: e, status: "done", cacheHit: false, noTextPages: [], blocks };
};

async function setup(failFirst = false) {
  const calls: string[] = [];
  let fail = failFirst;
  const api: Api = {
    uploadDocument: async () => DOC,
    requestSegment: async (_id, s, e) => {
      calls.push(`${s}-${e}`);
      if (s === 6 && fail) {
        fail = false;
        throw new ApiError("parse_failed");
      }
      return mk(s, e);
    },
  };
  render(
    <SettingsProvider>
      <AppShell api={api} />
    </SettingsProvider>,
  );
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf", { type: "application/pdf" })] } }));
  await act(async () => {});
  return { calls };
}
const text = (id: string) => screen.getByTestId(id).textContent;
const click = async (id: string) => act(async () => fireEvent.click(screen.getByTestId(id)));
// T23(DEC-140): 구간 선택+이동(segment-select·segment-go)은 하단 독 구간 칸 → 시트의 구간 칩 1회 클릭으로 바뀌었다(같은 요청·스크롤, D-5)
const moveTo = async (start: number) => {
  await click("dock-segments");
  expect(screen.getByTestId("sheet-segments")).toBeTruthy();
  await act(async () => fireEvent.click(document.querySelector<HTMLElement>(`[data-testid="segment-chip"][data-start="${start}"]`)!));
  expect(screen.queryByTestId("sheet-segments")).toBeNull(); // 칩을 누르면 시트는 닫힌다
};

test("q_fr003_1 mock: first segment shows ready range, reading position and pending ranges separately", async () => {
  await setup();
  expect(text("segment-status")).toBe("1–5쪽 준비 완료");
  expect(text("reading-position")).toBe("읽은 위치 1쪽");
  expect(text("segment-pending")).toBe("남은 6쪽은 필요할 때 준비");
  expect(text("next-segment")).toBe("다음 구간 읽기 · 6–10쪽");
});

test("q_fr003_1 mock: next twice requests 6-10 then 11 only, then no next button", async () => {
  const { calls } = await setup();
  await click("next-segment");
  expect(text("segment-status")).toBe("1–10쪽 준비 완료");
  expect(text("segment-pending")).toBe("남은 1쪽은 필요할 때 준비");
  expect(screen.getByTestId("live-region").textContent).toBe("6–10쪽 준비 완료");
  await click("next-segment");
  expect(calls).toEqual(["1-5", "6-10", "11-11"]);
  expect(screen.queryByTestId("next-segment")).toBeNull();
  expect(text("segment-all-ready")).toBe("마지막 구간까지 준비되었습니다.");
});

test("q_fr003_3_q_fr003_4 mock (DEC-029·030): move to [11] requests only 11; moving back to a ready segment asks the server again; [6-10] stays pending", async () => {
  const { calls } = await setup();
  await moveTo(11);
  expect(calls).toEqual(["1-5", "11-11"]);
  expect(text("segment-status")).toBe("1–5쪽 준비 완료, 11쪽 준비 완료"); // DEC-215: 준비 범위 + 총 11쪽 + 남은 5쪽으로 대기 = 6–10쪽
  expect(text("segment-pending")).toBe("남은 5쪽은 필요할 때 준비");
  // T27(DEC-159 (6), DEC-030 ① 대체): 다음 = 읽던 쪽(jsdom은 배치가 없어 읽은 위치 1쪽 유지) 창 뒤 첫 미준비 창 = 6–10
  expect(text("reading-position")).toBe("읽은 위치 1쪽");
  expect(text("next-segment")).toBe("다음 구간 읽기 · 6–10쪽");
  await moveTo(1);
  expect(calls).toEqual(["1-5", "11-11", "1-5"]); // 되읽기도 서버 조회(캐시 적중 기록용)
  expect(document.querySelectorAll('[data-testid="reader-body"] section.page[data-page="1"]').length).toBe(1); // 중복 없음
  expect(document.querySelectorAll('[data-block-id="d:p11:b0"]').length).toBe(1);
});

test("q_fr003_4 mock: failure keeps earlier text, announces failed text, retry sends the same range and adds no duplicates", async () => {
  const { calls } = await setup(true);
  await click("next-segment");
  expect(text("segment-more-error")).toContain("6–10쪽 준비 실패");
  expect(screen.getByTestId("live-region").textContent).toContain("6–10쪽 준비 실패");
  expect(screen.getByTestId("segment-more-error").dataset.code).toBe("parse_failed");
  expect(document.querySelectorAll('[data-block-id="d:p1:b0"]').length).toBe(1); // 앞 구간 읽기 유지
  expect(text("segment-status")).toBe("1–5쪽 준비 완료");
  await click("segment-retry");
  expect(calls).toEqual(["1-5", "6-10", "6-10"]);
  expect(screen.queryByTestId("segment-more-error")).toBeNull();
  expect(document.querySelectorAll('[data-block-id="d:p6:b0"]').length).toBe(1);
  expect(text("segment-status")).toBe("1–10쪽 준비 완료");
});

test("q_fr003_1 mock: double click on next sends one request; busy state shows text", async () => {
  let resolve!: (s: Segment) => void;
  const calls: string[] = [];
  const api: Api = {
    uploadDocument: async () => DOC,
    requestSegment: (_i, s, e) => (calls.push(`${s}-${e}`), s === 1 ? Promise.resolve(mk(1, 5)) : new Promise<Segment>((r) => (resolve = r))),
  };
  render(<SettingsProvider><AppShell api={api} /></SettingsProvider>);
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf")] } }));
  await act(async () => {});
  const btn = screen.getByTestId("next-segment");
  await act(async () => {
    fireEvent.click(btn);
    fireEvent.click(btn);
  });
  expect(calls).toEqual(["1-5", "6-10"]);
  expect(text("segment-more-status")).toBe("6–10쪽 준비 중");
  expect(screen.getByTestId("live-region").textContent).toBe("6–10쪽 준비 중");
  expect((screen.getByTestId("next-segment") as HTMLButtonElement).disabled).toBe(true);
  await act(async () => resolve(mk(6, 10)));
  expect(screen.getByTestId("live-region").textContent).toBe("6–10쪽 준비 완료");
});

test("q_ui002_1 mock: English panel text and live region", async () => {
  await setup();
  await act(async () => fireEvent.click(menuItem("English")));
  expect(text("segment-status")).toBe("Pages 1–5 ready");
  expect(text("reading-position")).toBe("Reading p.1");
  expect(text("segment-pending")).toBe("6 more pages load on demand");
  expect(text("next-segment")).toBe("Read next segment · Pages 6–10");
});
