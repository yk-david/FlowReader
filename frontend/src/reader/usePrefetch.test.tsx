// M: 가짜 api·가짜 배치·가짜 시계로 T54 미리 준비 요청 조건과 시도 상한을 앱 전체에서 확인한다(DEC-377·378·386).
// 인수 증거 아님. 실제 서버·브라우저는 e2e/test_t54_prefetch.py(R)가 판정한다.
import { cleanup, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import { createMemoryStore, type Library } from "../library/store";
import { click, DOC_X, env, fakeApi, installEnv, pick, renderApp, restoreEnv, root, scrollTo, show, tick, yAt } from "./prefetchTestUtils";
import { BUSY_RETRY_MS } from "./usePrefetch";

beforeEach(installEnv);
afterEach(() => {
  cleanup();
  restoreEnv();
});

const status = () => [root().dataset.prefetch, root().dataset.prefetchRange];

test("q_r3_prefetch_1 mock: below 70% nothing is sent; at 70% exactly one request for the next window and no visible change", async () => {
  const f = fakeApi();
  await renderApp(f.api);
  await pick();
  expect(status()).toEqual(["idle", undefined]);
  await scrollTo(yAt(0.7) - 10);
  expect(f.prefetches()).toEqual([]);
  const before = document.body.textContent;
  await scrollTo(yAt(0.7));
  expect(f.prefetches()).toEqual(["prefetch 6-10"]);
  expect(status()).toEqual(["done", "6-10"]);
  expect(document.body.textContent).toBe(before); // 읽은 위치도 같은 4쪽: 글자 변화 0
  await scrollTo(yAt(0.9));
  await scrollTo(yAt(1));
  await tick(60_000);
  expect(f.prefetches()).toHaveLength(1);
  expect(f.users()).toEqual(["user 1-5"]);
});

test("q_r3_prefetch_1 mock: the result is not put on screen; the button still sends the normal user request", async () => {
  const f = fakeApi();
  await renderApp(f.api);
  await pick();
  await scrollTo(yAt(0.8));
  expect(screen.getByTestId("segment-status").textContent).toBe("1–5쪽 준비 완료");
  expect(document.querySelectorAll('[data-block-id^="docX:p6"]')).toHaveLength(0);
  await click("next-segment");
  expect(f.users()).toEqual(["user 1-5", "user 6-10"]);
  expect(screen.getByTestId("segment-status").textContent).toBe("1–10쪽 준비 완료");
});

test("q_r3_prefetch_1 mock: a prefetch in flight changes no button, indicator or announcement", async () => {
  const f = fakeApi({ prefetch: ["hold"] });
  await renderApp(f.api);
  await pick();
  await scrollTo(yAt(0.7) - 10);
  const before = document.querySelector(".app")!.innerHTML;
  await scrollTo(yAt(0.7));
  expect(status()).toEqual(["requesting", "6-10"]);
  expect(document.querySelector(".app")!.innerHTML).toBe(before);
  await click("next-segment"); // 진행 중에도 사용자 요청은 그대로 나간다
  expect(f.users()).toEqual(["user 1-5", "user 6-10"]);
  expect(f.signals[0].aborted).toBe(false);
});

test("q_r3_prefetch_1 mock: reading in order asks each following window once, never two ahead, never past the last, one at a time", async () => {
  const f = fakeApi();
  await renderApp(f.api);
  await pick();
  await scrollTo(yAt(1));
  await tick(60_000);
  expect(f.prefetches()).toEqual(["prefetch 6-10"]); // 6–10쪽을 열기 전에는 11쪽 0
  await click("next-segment");
  await scrollTo(yAt(0.6, 5));
  expect(f.prefetches()).toHaveLength(1);
  await scrollTo(yAt(0.7, 5));
  expect(f.prefetches()).toEqual(["prefetch 6-10", "prefetch 11-11"]);
  await click("next-segment");
  await scrollTo(yAt(1, 10, 1));
  await tick(60_000);
  expect(f.prefetches()).toHaveLength(2);
  expect(f.ctl.maxActive).toBe(1);
});

test("q_r3_prefetch_1 mock: next window already on screen -> nothing, not even the window after it", async () => {
  const f = fakeApi({ prefetch: ["!network"] });
  await renderApp(f.api);
  await pick();
  await click("next-segment");
  const n = f.prefetches().length;
  await scrollTo(yAt(1)); // 현재 창은 아직 1–5
  expect(f.prefetches()).toHaveLength(n);
  expect(n).toBe(0);
});

test("q_r3_prefetch_1 mock: a document with one window never asks", async () => {
  const f = fakeApi({ doc: { ...DOC_X, totalPages: 3 } });
  await renderApp(f.api);
  await pick();
  await scrollTo(yAt(1, 0, 3));
  expect(f.prefetches()).toEqual([]);
});

test("q_r3_prefetch_1 mock: hidden screen aborts the request in flight and sends nothing; coming back judges again within the cap", async () => {
  const f = fakeApi({ prefetch: ["hold"] });
  await renderApp(f.api);
  await pick();
  await scrollTo(yAt(0.8));
  await show("hidden");
  expect(f.signals[0].aborted).toBe(true);
  expect(status()).toEqual(["idle", undefined]);
  await scrollTo(yAt(0.9));
  await tick(60_000);
  expect(f.prefetches()).toHaveLength(1);
  for (let i = 0; i < 5; i++) {
    await show("visible");
    await show("hidden");
  }
  expect(f.prefetches()).toHaveLength(3); // 창마다 3회까지
});

test("q_r3_prefetch_1 mock: offline sends nothing", async () => {
  const f = fakeApi();
  await renderApp(f.api);
  await pick();
  env.online = false;
  await scrollTo(yAt(0.9));
  expect(f.prefetches()).toEqual([]);
  env.online = true;
  await scrollTo(yAt(0.95));
  expect(f.prefetches()).toHaveLength(1);
});

test("q_r3_prefetch_1 mock: original view sends nothing and keeps the request in flight; the open screen aborts it", async () => {
  const f = fakeApi({ prefetch: ["hold"] });
  await renderApp(f.api);
  await pick();
  await scrollTo(yAt(0.8));
  await click("dock-original");
  expect(screen.getByTestId("screen-original")).toBeTruthy();
  expect(f.signals[0].aborted).toBe(false);
  f.held[0]();
  await tick();
  await scrollTo(0);
  await tick(60_000);
  expect(f.prefetches()).toHaveLength(1);
  await click("back-to-reader");

  const g = fakeApi({ prefetch: ["hold"] });
  cleanup();
  env.y = 0;
  await renderApp(g.api);
  await pick();
  await scrollTo(yAt(0.8));
  await click("reader-back");
  expect(g.signals[0].aborted).toBe(true);
  await scrollTo(yAt(0.9));
  await tick(60_000);
  expect(g.prefetches()).toHaveLength(1);
});

test("q_r3_prefetch_1 mock: opening another document aborts the old request, ignores its late answer and starts new counts", async () => {
  const f = fakeApi({ prefetch: ["hold", "done"] });
  await renderApp(f.api);
  await pick();
  await scrollTo(yAt(0.8));
  await click("reader-back");
  f.setDoc({ ...DOC_X, documentId: "docY" });
  env.y = 0;
  await pick("y.pdf");
  expect(f.signals[0].aborted).toBe(true);
  await tick(60_000);
  expect(f.prefetches()).toHaveLength(1);
  expect(status()).toEqual(["idle", undefined]);
  await scrollTo(yAt(0.8));
  expect(f.prefetches()).toHaveLength(2);
  expect(status()).toEqual(["done", "6-10"]);
});

test("q_r3_prefetch_1 mock: a user request in progress holds prefetch back; it is judged again when that ends", async () => {
  const f = fakeApi();
  await renderApp(f.api);
  await pick();
  f.ctl.holdUser = true;
  await click("next-segment");
  await scrollTo(yAt(0.9));
  expect(f.prefetches()).toEqual([]);
  f.ctl.failUser = "parse_failed";
  f.userHeld[0]();
  await tick();
  expect(f.prefetches()).toEqual(["prefetch 6-10"]);
});

test("q_r3_prefetch_1 mock: busy is judged again only after 5 s and at most 3 times", async () => {
  const f = fakeApi({ prefetch: ["busy"] });
  await renderApp(f.api);
  await pick();
  await scrollTo(yAt(0.8));
  expect(status()).toEqual(["skipped", "6-10"]);
  await tick(BUSY_RETRY_MS - 100);
  await scrollTo(yAt(0.85));
  expect(f.prefetches()).toHaveLength(1);
  await tick(200);
  expect(f.prefetches()).toHaveLength(2);
  await tick(120_000);
  await scrollTo(yAt(0.9));
  expect(f.prefetches()).toHaveLength(3);
});

test.each(["!parse_failed", "!network", "!http_502"] as const)("q_r3_prefetch_1 mock: %s ends that window only, with no visible change", async (step) => {
  const f = fakeApi({ prefetch: [step, "done"] });
  await renderApp(f.api);
  await pick();
  await scrollTo(yAt(0.7) - 10);
  const before = document.querySelector(".app")!.innerHTML;
  await scrollTo(yAt(0.7));
  expect(status()).toEqual(["failed", "6-10"]);
  expect(document.querySelector(".app")!.innerHTML).toBe(before);
  await scrollTo(yAt(1));
  await tick(60_000);
  expect(f.prefetches()).toHaveLength(1);
  await click("next-segment");
  await scrollTo(yAt(0.8, 5));
  expect(f.prefetches()).toEqual(["prefetch 6-10", "prefetch 11-11"]);
});

test.each(["disabled", "not_adjacent", "!auth_required", "!document_not_found"] as const)("q_r3_prefetch_1 mock: %s stops prefetch for the document, without the password screen or a re-upload", async (step) => {
  const f = fakeApi({ prefetch: [step, "done"] });
  await renderApp(f.api);
  await pick();
  await scrollTo(yAt(0.8));
  expect(screen.queryByTestId("screen-auth")).toBeNull();
  await click("next-segment");
  await scrollTo(yAt(0.9, 5));
  await tick(60_000);
  expect(f.prefetches()).toEqual(["prefetch 6-10"]);
  expect(f.calls.filter((c) => c === "upload")).toHaveLength(1);
});

test("q_r3_prefetch_1 mock: nothing prefetched is written to the browser store", async () => {
  const { store } = createMemoryStore();
  const library: Library = { enabled: true, store, parserVersion: async () => "v1", fetchBlob: async () => new Blob(["x"]), persist: async () => "unsupported", now: () => "2026-12-28T00:00:00.000Z" };
  const f = fakeApi();
  await renderApp(f.api, library);
  await pick();
  await scrollTo(yAt(0.8));
  await tick(1000);
  const got = await store.getSegments("docX", "v1");
  expect(got.ok && got.value.map((g) => g.startPage)).toEqual([1]);
});
