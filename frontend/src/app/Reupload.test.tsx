// M: 가짜 api로 T25 만료 뒤 재업로드 1회·같은 구간 재시도 1회·되읽기 메모리 표시(DEC-156 (3))를 확인한다(인수 증거 아님, 인수는 e2e R).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import { ApiError, createApi, type Api } from "../api/client";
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
// T23(DEC-140): 구간 선택+이동(segment-select·segment-go)은 하단 독 구간 칸 → 시트의 구간 칩 1회 클릭으로 바뀌었다(같은 요청·스크롤, D-5)
const moveTo = async (start: number) => {
  await click("dock-segments");
  await act(async () => fireEvent.click(document.querySelector<HTMLElement>(`[data-testid="segment-chip"][data-start="${start}"]`)!));
};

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
  await moveTo(1);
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
  await moveTo(1);
  expect(calls).toEqual(["upload", "1-5", "6-10", "upload", "6-10"]); // 1-5 되읽기 요청 0
  expect(document.querySelectorAll('[data-block-id="d:p1:b0"]').length).toBe(1);
  expect(screen.getByTestId("live-region").textContent).toBe("1–5쪽 준비 완료");
  await moveTo(6);
  expect(calls).toEqual(["upload", "1-5", "6-10", "upload", "6-10", "6-10"]); // 재업로드 뒤 받은 구간은 서버 캐시 조회
  await click("next-segment");
  expect(calls.slice(-1)).toEqual(["11-11"]);
});

test("q_r2_retention_1 mock: a new file pick clears the memory-only marks", async () => {
  const { api, calls, st } = fakeServer();
  await openDoc(api);
  st.known = false;
  await moveTo(1); // 404 -> 메모리
  st.known = true;
  fireEvent.click(screen.getByTestId("reader-back")); // T23: 읽기 화면의 문서 열기 이동은 상단 읽기 바의 ← 버튼(D-1)
  await act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "s.pdf", { type: "application/pdf" })] } }));
  await act(async () => {});
  await moveTo(1);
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

// ---- T40 C17(DEC-450·451·453): 화면에 있는 구간의 되읽기는 저장된 결과만 확인한다. 앱이 쓰는 그대로 createApi → trackApi를 거쳐 나간 요청 본문을 본다.
/** 가짜 fetch 서버. `results`가 서버에 있는 구간 결과이고, 일반 요청만 변환한다(`parses`). 응답마다 본문 글자에 서버 판(`rev`)을 붙여 어느 결과가 보이는지 구분한다. */
function fetchServer() {
  const st = { known: true, rev: 1, offline: false, results: new Map<number, Segment>(), parses: [] as number[], sent: [] as unknown[] };
  const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });
  const convert = (s: number, e: number) => {
    const g = mk(s, e);
    g.blocks[0].text = `본문 ${s}쪽 r${st.rev}`;
    st.results.set(s, g);
    return g;
  };
  const api = createApi((async (url: string, init?: RequestInit) => {
    if (url === "/api/documents") {
      st.sent.push("upload");
      st.known = true;
      return json(201, DOC);
    }
    const b = JSON.parse(init!.body as string) as { startPage: number; endPage: number; cachedOnly?: boolean };
    st.sent.push(b);
    if (st.offline) throw new TypeError("Failed to fetch");
    if (!st.known) return json(404, { error: { code: "document_not_found", message: "x" } });
    const hit = st.results.get(b.startPage);
    if (hit) return json(200, { ...hit, cacheHit: true });
    if (b.cachedOnly) return json(200, { documentId: DOC.documentId, startPage: b.startPage, endPage: b.endPage, status: "skipped", reason: "not_cached" });
    st.parses.push(b.startPage);
    return json(200, convert(b.startPage, b.endPage));
  }) as unknown as typeof fetch);
  /** 서버가 문서를 잊은 뒤 다른 기기가 같은 파일을 열었다: 문서와 1–5쪽 결과만 있다. */
  const otherDevice = () => {
    st.rev++;
    st.results.clear();
    convert(1, 5);
  };
  return { api: { uploadDocument: api.uploadDocument, requestSegment: api.requestSegment } as Api, st, otherDevice, convert };
}
const shown = () => [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].map((e) => e.textContent);
const reread = (s: number, e: number) => ({ startPage: s, endPage: e, cachedOnly: true });

test("q_fr003_3 mock: t40_c17 a ready chip whose result the server no longer has keeps the screen, converts nothing, and asks again next time", async () => {
  const { api, st, otherDevice, convert } = fetchServer();
  await openDoc(api);
  await click("next-segment");
  expect(st.sent).toEqual(["upload", { startPage: 1, endPage: 5 }, { startPage: 6, endPage: 10 }]); // 화면에 없는 구간의 본문은 그대로
  otherDevice();
  st.sent.length = st.parses.length = 0;
  for (let i = 1; i <= 2; i++) {
    await moveTo(6);
    expect(st.sent).toEqual(Array(i).fill(reread(6, 10)));
    expect(st.parses).toEqual([]);
    expect(shown()).toEqual(["본문 1쪽 r1", "본문 6쪽 r1"]);
    expect(text("segment-status")).toBe("1–10쪽 준비 완료");
    expect(screen.getByTestId("live-region").textContent).toBe("6–10쪽 준비 완료");
    expect(screen.queryByTestId("segment-more-error")).toBeNull();
  }
  await moveTo(1); // 서버에 결과가 있으면 받은 결과를 쓴다
  expect(shown()).toEqual(["본문 1쪽 r2", "본문 6쪽 r1"]);
  convert(6, 10); // 그 사이 서버에 결과가 생김
  await moveTo(6);
  expect(shown()).toEqual(["본문 1쪽 r2", "본문 6쪽 r2"]);
  expect(st.sent.slice(2)).toEqual([reread(1, 5), reread(6, 10)]);
  await click("next-segment");
  expect(st.sent.slice(-1)).toEqual([{ startPage: 11, endPage: 11 }]);
  expect(st.parses).toEqual([11]);
});

test("q_fr003_3 mock: t40_c17 a re-read that fails on the network is retried as cachedOnly too, with no upload and no conversion", async () => {
  const { api, st, otherDevice } = fetchServer();
  await openDoc(api);
  await click("next-segment");
  otherDevice();
  st.sent.length = st.parses.length = 0;
  st.offline = true;
  await moveTo(6);
  expect(screen.getByTestId("segment-more-error").dataset.code).toBe("network");
  st.offline = false;
  await click("segment-retry");
  expect(st.sent).toEqual([reread(6, 10), reread(6, 10)]);
  expect(st.parses).toEqual([]);
  expect(screen.queryByTestId("segment-more-error")).toBeNull();
  expect(shown()).toEqual(["본문 1쪽 r1", "본문 6쪽 r1"]);
});

test("q_r2_retention_1 mock: t40_c17 a re-read answered 404 is remembered and not asked again; a missing window still re-uploads with plain bodies", async () => {
  const { api, st } = fetchServer();
  await openDoc(api);
  st.sent.length = 0;
  st.known = false;
  st.results.clear();
  await moveTo(1);
  await moveTo(1);
  expect(st.sent).toEqual([reread(1, 5)]);
  await click("next-segment");
  expect(st.sent.slice(1)).toEqual([{ startPage: 6, endPage: 10 }, "upload", { startPage: 6, endPage: 10 }]);
  await moveTo(1);
  expect(st.sent.length).toBe(4);
  expect(shown()).toEqual(["본문 1쪽 r1", "본문 6쪽 r1"]);
});
