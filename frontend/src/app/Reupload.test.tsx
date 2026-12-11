// M: 가짜 api로 T25 만료 뒤 재업로드 1회·같은 구간 재시도 1회·되읽기 메모리 표시(DEC-156 (3))를 확인한다(인수 증거 아님, 인수는 e2e R).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { Block, DocumentInfo, Segment } from "../api/types";
import { DOC } from "../fixtures";
import { requestSegmentWithReupload } from "../reader/useOpenDocument";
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

/** 가짜 서버: `known`이 false면 문서를 잊은 상태(보관 만료). 업로드하면 다시 안다. */
function fakeServer(opts: { reuploadId?: string; forgetAgain?: boolean } = {}) {
  const st = { known: true };
  const calls: string[] = [];
  const api: Api = {
    uploadDocument: async (): Promise<DocumentInfo> => {
      calls.push("upload");
      const first = !calls.slice(0, -1).includes("upload");
      st.known = !opts.forgetAgain || first;
      return first || !opts.reuploadId ? DOC : { ...DOC, documentId: opts.reuploadId };
    },
    requestSegment: async (_id, s, e) => {
      calls.push(`${s}-${e}`);
      if (!st.known) throw new ApiError("document_not_found");
      return mk(s, e);
    },
  };
  return { api, calls, st };
}

async function openDoc(api: Api) {
  render(
    <SettingsProvider>
      <AppShell api={api} />
    </SettingsProvider>,
  );
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf", { type: "application/pdf" })] } }));
  await act(async () => {});
}
const click = async (id: string) => act(async () => fireEvent.click(screen.getByTestId(id)));
const text = (id: string) => screen.getByTestId(id).textContent;

test("q_r2_retention_1 mock: next segment after expiry re-uploads the held file once and retries the same range once", async () => {
  const { api, calls, st } = await (async () => {
    const f = fakeServer();
    await openDoc(f.api);
    return f;
  })();
  st.known = false; // 30분 보관 만료
  await click("next-segment");
  expect(calls).toEqual(["upload", "1-5", "6-10", "upload", "6-10"]);
  expect(text("segment-status")).toBe("1–10쪽 준비 완료");
  expect(screen.queryByTestId("segment-more-error")).toBeNull();
  expect(document.querySelectorAll('[data-block-id="d:p6:b0"]').length).toBe(1);
  expect(document.querySelectorAll('[data-block-id="d:p1:b0"]').length).toBe(1);
  void api;
});

test("q_r2_retention_1 mock: re-reading a ready segment after expiry keeps memory blocks with no re-upload", async () => {
  const { api, calls, st } = fakeServer();
  await openDoc(api);
  st.known = false;
  fireEvent.change(screen.getByTestId("segment-select"), { target: { value: "1" } });
  await click("segment-go");
  expect(calls).toEqual(["upload", "1-5", "1-5"]); // 되읽기 조회 1회, 재업로드 0
  expect(screen.queryByTestId("segment-more-error")).toBeNull();
  expect(text("segment-status")).toBe("1–5쪽 준비 완료");
  expect(document.querySelectorAll('[data-block-id="d:p1:b0"]').length).toBe(1);
  expect(screen.getByTestId("live-region").textContent).toBe("1–5쪽 준비 완료");
});

test("q_r2_retention_1 mock: after a re-upload, re-reading segments shown before expiry asks nothing (server cache is empty -> no re-conversion)", async () => {
  const { api, calls, st } = fakeServer();
  await openDoc(api);
  st.known = false;
  await click("next-segment"); // 6-10: 404 -> 재업로드 -> 재시도
  fireEvent.change(screen.getByTestId("segment-select"), { target: { value: "1" } });
  await click("segment-go");
  expect(calls).toEqual(["upload", "1-5", "6-10", "upload", "6-10"]); // 1-5 되읽기 요청 0
  expect(document.querySelectorAll('[data-block-id="d:p1:b0"]').length).toBe(1);
  expect(screen.getByTestId("live-region").textContent).toBe("1–5쪽 준비 완료");
  fireEvent.change(screen.getByTestId("segment-select"), { target: { value: "6" } });
  await click("segment-go");
  expect(calls).toEqual(["upload", "1-5", "6-10", "upload", "6-10", "6-10"]); // 재업로드 뒤 받은 구간은 서버 캐시 조회
  await click("next-segment");
  expect(calls.slice(-1)).toEqual(["11-11"]);
});

test("q_r2_retention_1 mock: a new file pick clears the memory-only marks", async () => {
  const { api, calls, st } = fakeServer();
  await openDoc(api);
  st.known = false;
  fireEvent.change(screen.getByTestId("segment-select"), { target: { value: "1" } });
  await click("segment-go"); // 404 -> 메모리
  st.known = true;
  fireEvent.click(screen.getByRole("button", { name: "문서 열기" }));
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf", { type: "application/pdf" })] } }));
  await act(async () => {});
  fireEvent.change(screen.getByTestId("segment-select"), { target: { value: "1" } });
  await click("segment-go");
  expect(calls).toEqual(["upload", "1-5", "1-5", "upload", "1-5", "1-5"]);
});

test("q_r2_retention_1 mock: if the retry also fails, the existing failure text shows and nothing more is sent", async () => {
  const { api, calls, st } = fakeServer({ forgetAgain: true });
  await openDoc(api);
  st.known = false;
  await click("next-segment");
  expect(calls).toEqual(["upload", "1-5", "6-10", "upload", "6-10"]); // 재업로드 1회·재시도 1회만
  expect(screen.getByTestId("segment-more-error").dataset.code).toBe("document_not_found");
  expect(text("segment-more-error")).toContain("6–10쪽 준비 실패");
  expect(document.querySelectorAll('[data-block-id="d:p1:b0"]').length).toBe(1);
});

test("q_r2_retention_1 mock: a re-upload that returns a different documentId is not retried", async () => {
  const { api, calls, st } = fakeServer({ reuploadId: "other0000000001" });
  await openDoc(api);
  st.known = false;
  await click("next-segment");
  expect(calls).toEqual(["upload", "1-5", "6-10", "upload"]);
  expect(screen.getByTestId("segment-more-error").dataset.code).toBe("document_not_found");
});

test("q_r2_retention_1 mock: other errors do not trigger a re-upload", async () => {
  const calls: string[] = [];
  const api: Api = {
    uploadDocument: async () => (calls.push("upload"), DOC),
    requestSegment: async (_i, s, e) => {
      calls.push(`${s}-${e}`);
      if (s === 6) throw new ApiError("parse_failed");
      return mk(s, e);
    },
  };
  await openDoc(api);
  await click("next-segment");
  expect(calls).toEqual(["upload", "1-5", "6-10"]);
});

test("q_r2_retention_1 mock: helper without a held file rethrows document_not_found", async () => {
  const calls: string[] = [];
  const api: Api = {
    uploadDocument: async () => (calls.push("upload"), DOC),
    requestSegment: async () => (calls.push("seg"), Promise.reject(new ApiError("document_not_found"))),
  };
  await expect(requestSegmentWithReupload(api, null, DOC.documentId, 6, 10)).rejects.toMatchObject({ code: "document_not_found" });
  expect(calls).toEqual(["seg"]);
});
