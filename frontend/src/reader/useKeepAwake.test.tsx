// M: 가짜 시계로 T54 C14(DEC-431) 읽는 동안 깨워 두기의 시점과 0회 조건을 앱 전체에서 확인한다.
import { act, cleanup, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import { ApiError } from "../api/client";
import { createMemoryStore, type Library } from "../library/store";
import { click, DOC_X, env, fakeApi, installEnv, pick, renderApp, restoreEnv, scrollTo, show, tick } from "./prefetchTestUtils";
import { trackApi, type ServerContact } from "./useKeepAwake";

const MIN = 60_000;
beforeEach(installEnv);
afterEach(() => {
  cleanup();
  restoreEnv();
});
const touch = (type = "pointerdown") => act(async () => void window.dispatchEvent(new Event(type)));

async function opened(o: Parameters<typeof fakeApi>[0] = {}) {
  const f = fakeApi(o);
  await renderApp(f.api);
  await pick();
  return f;
}

test("q_r3_prefetch_1 mock c14: one GET 4 minutes after the last response, then every 4 minutes while reading; no POST, segment or upload added", async () => {
  const f = await opened();
  const before = f.calls.filter((c) => c !== "ping");
  await tick(3000); // 토스트가 사라진 뒤의 화면과 비교한다
  await tick(2000);
  const shown = document.querySelector(".app")!.innerHTML;
  await tick(4 * MIN - 6000);
  expect(f.pings()).toBe(0);
  await tick(1000);
  expect(f.pings()).toBe(1);
  await tick(4 * MIN - 1000);
  expect(f.pings()).toBe(1);
  await tick(1000);
  expect(f.pings()).toBe(2);
  expect(f.calls.filter((c) => c !== "ping")).toEqual(before);
  expect(document.querySelector(".app")!.innerHTML).toBe(shown);
});

test("q_r3_prefetch_1 mock c14: any successful response restarts the 4 minutes", async () => {
  const f = await opened();
  await tick(3 * MIN);
  await scrollTo(4000); // 미리 준비 요청이 성공한다
  expect(f.prefetches()).toHaveLength(1);
  await tick(3 * MIN);
  expect(f.pings()).toBe(0);
  await tick(MIN);
  expect(f.pings()).toBe(1);
});

test("q_r3_prefetch_1 mock c14: hidden at 4 minutes -> none; back within 5 minutes -> one; back after 5 minutes -> none until a user request succeeds", async () => {
  const f = await opened();
  await show("hidden");
  await tick(4.5 * MIN);
  expect(f.pings()).toBe(0);
  await show("visible");
  expect(f.pings()).toBe(1);

  await show("hidden");
  await tick(5 * MIN + 1000);
  await show("visible");
  await touch();
  await tick(20 * MIN);
  expect(f.pings()).toBe(1);
  await click("next-segment");
  await tick(4 * MIN);
  expect(f.pings()).toBe(2);
});

test("q_r3_prefetch_1 mock c14: offline -> none", async () => {
  const f = await opened();
  env.online = false;
  await tick(30 * MIN);
  expect(f.pings()).toBe(0);
});

test("q_r3_prefetch_1 mock c14: original view and open screen -> none", async () => {
  const f = await opened();
  await click("dock-original");
  await tick(30 * MIN);
  expect(f.pings()).toBe(0);
  cleanup();
  const g = await opened();
  await click("reader-back");
  await tick(30 * MIN);
  expect(g.pings()).toBe(0);
});

test("q_r3_prefetch_1 mock c14: every window on screen -> none", async () => {
  const f = await opened({ doc: { ...DOC_X, totalPages: 7 } });
  await click("next-segment");
  expect(screen.getByTestId("segment-status").textContent).toBe("1–7쪽 준비 완료");
  await tick(30 * MIN);
  expect(f.pings()).toBe(0);
});

test("q_r3_prefetch_1 mock c14: 10 minutes without scroll or press stops it; reading keeps it going", async () => {
  const f = await opened();
  await tick(8 * MIN);
  expect(f.pings()).toBe(2);
  await tick(30 * MIN); // 12분째: 조작 없음
  expect(f.pings()).toBe(2);
  cleanup();
  const g = await opened();
  for (let i = 0; i < 6; i++) {
    await tick(4 * MIN);
    await touch(i % 2 ? "scroll" : "keydown");
  }
  expect(g.pings()).toBe(6);
});

test.each(["!network", "!auth_required", "!http_502"] as const)("q_r3_prefetch_1 mock c14: %s is not retried or shown and pauses until the next user success", async (step) => {
  const f = await opened({ ping: [step, "ok"] });
  await tick(3000);
  await tick(2000);
  const shown = document.querySelector(".app")!.innerHTML;
  await tick(4 * MIN - 5000);
  expect(f.pings()).toBe(1);
  expect(document.querySelector(".app")!.innerHTML).toBe(shown);
  expect(screen.queryByTestId("screen-auth")).toBeNull();
  await touch();
  await show("hidden");
  await show("visible");
  await scrollTo(4000); // 미리 준비 성공은 사용자 요청이 아니다
  expect(f.prefetches()).toHaveLength(1);
  await tick(9 * MIN);
  expect(f.pings()).toBe(1);
  await click("next-segment");
  await tick(4 * MIN);
  expect(f.pings()).toBe(2);
});

test.each(["ok", "fail"] as const)("q_r3_prefetch_1 mock c14: while a GET is unanswered, leaving and re-entering the reader sends no second GET (%s)", async (end) => {
  const f = fakeApi();
  const answer: ((ok: boolean) => void)[] = [];
  let sent = 0;
  f.api.getWarmup = () => {
    sent++;
    return new Promise((res, rej) => answer.push((ok) => (ok ? res({ state: "ready", elapsedMs: null }) : rej(new ApiError("network")))));
  };
  await renderApp(f.api);
  await pick();
  await tick(4 * MIN);
  expect(sent).toBe(1);
  for (let i = 0; i < 4; i++) {
    await click("dock-original");
    await tick(2000);
    await click("back-to-reader");
    await tick(2000);
    await show("hidden");
    await show("visible");
    expect(sent).toBe(1);
  }
  await act(async () => answer[0](end === "ok"));
  await tick(4 * MIN - 1000);
  expect(sent).toBe(1);
  await tick(1000);
  expect(sent).toBe(end === "ok" ? 2 : 1); // 성공이면 그 응답 뒤 4분에 이어지고, 실패면 멈춘다
  if (end === "ok") return;
  await click("next-segment");
  await tick(4 * MIN);
  expect(sent).toBe(2);
});

test("q_r3_prefetch_1 mock c14: saved document with no successful upload or segment request on this page -> none until one succeeds", async () => {
  const library: Library = { enabled: true, store: createMemoryStore().store, parserVersion: async () => "v1", fetchBlob: async () => new Blob(["x"]), persist: async () => "unsupported", now: () => new Date().toISOString() };
  await renderApp(fakeApi().api, library);
  await pick();
  await tick(1000);
  cleanup();
  const f = fakeApi({ session: async () => ({ authRequired: false, authenticated: true }) }); // 세션 응답은 성공하지만 문서가 서버에 있다는 근거는 아니다
  await renderApp(f.api, library);
  await tick(100);
  await click("library-open");
  await tick(100);
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  const before = f.pings();
  for (let i = 0; i < 5; i++) {
    await tick(4 * MIN);
    await touch();
  }
  expect(f.calls.filter((c) => c === "upload" || c.startsWith("user"))).toEqual([]);
  expect(f.pings() - before).toBe(0);
  await click("next-segment");
  await tick(4 * MIN);
  expect(f.pings() - before).toBe(1);
});

test("q_r3_prefetch_1 mock c14: tracked api keeps values, errors and missing functions, and only counts successes", async () => {
  const f = fakeApi();
  const c: ServerContact = { lastAt: null, paused: true, pinging: false, docs: new Set(), listener: null };
  const bare = trackApi({ uploadDocument: f.api.uploadDocument, requestSegment: f.api.requestSegment }, c);
  expect([bare.prefetchSegment, bare.getSession, bare.login, bare.startWarmup, bare.getWarmup]).toEqual([undefined, undefined, undefined, undefined, undefined]);
  f.ctl.failUser = "parse_failed";
  await expect(bare.requestSegment("docX", 1, 5)).rejects.toMatchObject({ code: "parse_failed" });
  expect([c.lastAt, c.paused, c.docs.size]).toEqual([null, true, 0]);
  expect(await bare.uploadDocument(new File([], "x.pdf"))).toEqual(DOC_X);
  expect([c.lastAt, c.paused, [...c.docs]]).toEqual([Date.now(), false, ["docX"]]);
  f.ctl.failUser = "document_not_found"; // 서버가 문서를 잊음: 지킬 것이 없다
  await expect(bare.requestSegment("docX", 1, 5)).rejects.toBeInstanceOf(ApiError);
  expect(c.docs.size).toBe(0);
});

test("q_fr003_3 mock: t40_c17 tracked api passes cachedOnly through and counts a not_cached answer as a user success for that document", async () => {
  const args: unknown[][] = [];
  const miss = { documentId: "docX", startPage: 6, endPage: 10, status: "skipped" as const, reason: "not_cached" as const };
  const c: ServerContact = { lastAt: null, paused: true, pinging: false, docs: new Set(), listener: null };
  const tracked = trackApi({ uploadDocument: async () => DOC_X, requestSegment: async (...a) => (args.push(a), miss) }, c);
  expect(await tracked.requestSegment("docX", 6, 10, true)).toBe(miss);
  expect([c.lastAt, c.paused, [...c.docs]]).toEqual([Date.now(), false, ["docX"]]);
  await tracked.requestSegment("docX", 6, 10);
  expect(args.map((a) => a[3])).toEqual([true, undefined]);
});

test("q_r3_prefetch_1 mock: t40_c17 a not_cached answer restarts the 4 minutes and ends a pause like any re-read", async () => {
  const f = await opened({ ping: ["!network", "ok"] });
  const convert = f.api.requestSegment;
  f.api.requestSegment = async (id, s, e, cachedOnly) => (cachedOnly ? (f.calls.push(`reread ${s}-${e}`), { documentId: id, startPage: s, endPage: e, status: "skipped", reason: "not_cached" }) : convert(id, s, e));
  await tick(4 * MIN);
  expect(f.pings()).toBe(1); // 실패해 멈춤
  await click("dock-segments");
  await act(async () => document.querySelector<HTMLElement>('[data-testid="segment-chip"][data-start="1"]')!.click());
  await tick();
  expect(f.calls.filter((x) => x.startsWith("reread"))).toEqual(["reread 1-5"]);
  await tick(4 * MIN - 1000);
  expect(f.pings()).toBe(1);
  await tick(1000);
  expect(f.pings()).toBe(2);
});
