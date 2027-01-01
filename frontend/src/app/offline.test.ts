// M: 가짜 서비스 워커로 "오프라인 읽기 준비" 상태 판정(DEC-279·411, DR-07 §5)을 확인한다. 인수 증거 아님(인수는 e2e/test_t42_offline.py R).
import { afterEach, expect, test, vi } from "vitest";
import { createOfflineSetup, storageWiped, type Readiness } from "./offline";
import { FakeContainer } from "./offlineTestUtils";

afterEach(() => vi.unstubAllGlobals());
const settle = () => new Promise((r) => setTimeout(r, 20)); // MessageChannel 답까지

function make(sw: FakeContainer, wiped = false) {
  const seen: (Readiness | null)[] = [];
  const reload = vi.fn();
  const setup = createOfflineSetup(sw.asContainer, (s) => seen.push(s), Promise.resolve(wiped), reload);
  return { setup, reload, seen, now: () => seen.at(-1) };
}

test("q_r3_offline_2 mock: first setup is preparing until the worker is active and holds every file", async () => {
  const sw = new FakeContainer();
  const { setup, seen, now } = make(sw);
  await setup.start(true);
  expect(sw.registered).toEqual([["/sw.js", { scope: "/", updateViaCache: "none" }]]);
  await settle();
  expect(now()).toBe("preparing");
  sw.reg!.finish();
  await settle();
  expect(now()).toBe("ready");
  expect(seen).not.toContain("failed");
  sw.reg!.active!.complete = false; // 준비했던 파일이 지워짐
  await setup.refresh();
  expect(now()).toBe("notReady");
});

test("q_r3_offline_2 mock: without confirmed access nothing is registered; only an existing setup is reported", async () => {
  const none = new FakeContainer();
  const a = make(none);
  await a.setup.start(false);
  expect(none.registered).toEqual([]);
  expect(a.now()).toBeNull();
  const done = new FakeContainer().prepared();
  const b = make(done);
  await b.setup.start(false);
  await settle();
  expect(done.registered).toEqual([]);
  expect(done.reg!.updates).toBe(0);
  expect(b.now()).toBe("ready");
});

test("q_r3_offline_2 mock: dec_411 cancelling the first setup shows not set up (not failed) and nothing restarts it until retry", async () => {
  const sw = new FakeContainer();
  const { setup, seen, now } = make(sw);
  await setup.start(true);
  const w = sw.reg!.installing!;
  setup.cancel();
  expect(w.sent).toContain("cancel");
  sw.reg!.drop();
  await settle();
  expect(now()).toBe("notReady");
  await setup.start(true); // 같은 실행에서 다시 로그인·연결 확인
  await settle();
  expect(sw.registered).toHaveLength(1);
  expect(now()).toBe("notReady");
  expect(seen).not.toContain("failed");
  await setup.retry();
  await settle();
  expect(sw.registered).toHaveLength(2);
  expect(now()).toBe("preparing");
  sw.reg!.finish();
  await settle();
  expect(now()).toBe("ready");
});

test("q_r3_offline_2 mock: dec_411 cancelling an update keeps ready, and an update the browser starts by itself is stopped at once", async () => {
  const sw = new FakeContainer().prepared();
  const { setup, seen, now } = make(sw);
  await setup.start(true);
  sw.reg!.find();
  await settle();
  expect(now()).toBe("preparing");
  setup.cancel();
  sw.reg!.drop();
  await settle();
  expect(now()).toBe("ready");
  const again = sw.reg!.find();
  expect(again.sent).toEqual(["cancel"]);
  sw.reg!.drop();
  await settle();
  expect(now()).toBe("ready");
  expect(seen).not.toContain("failed");
});

test("q_r3_offline_2 mock: cancel after everything arrived changes nothing", async () => {
  const sw = new FakeContainer();
  const { setup, now } = make(sw);
  await setup.start(true);
  sw.reg!.finish();
  setup.cancel();
  await settle();
  expect(now()).toBe("ready");
  expect(sw.reg!.active!.sent).not.toContain("cancel");
});

test("q_r3_offline_2 mock: a download that breaks is failed, also during an update, and retry recovers", async () => {
  const sw = new FakeContainer();
  const first = make(sw);
  await first.setup.start(true);
  sw.reg!.drop();
  await settle();
  expect(first.now()).toBe("failed");
  await first.setup.retry();
  await settle();
  expect(first.now()).toBe("preparing");

  const upd = new FakeContainer().prepared();
  const b = make(upd);
  await b.setup.start(true);
  upd.reg!.find();
  upd.reg!.drop();
  await settle();
  expect(b.now()).toBe("failed");
  await b.setup.retry();
  await settle();
  expect(b.now()).toBe("ready"); // 이전 버전이 온전하다
});

test("q_r3_offline_2 mock: registration errors are failed only when nothing was set up before", async () => {
  const fresh = new FakeContainer();
  fresh.rejects = true;
  const a = make(fresh);
  await a.setup.start(true);
  expect(a.now()).toBe("failed");
  const kept = new FakeContainer().prepared();
  kept.rejects = true;
  const b = make(kept);
  await b.setup.start(true);
  await settle();
  expect(b.now()).toBe("ready");
});

test("q_r3_offline_2 mock: removed files are refilled by retry; offline or a failed refill is failed", async () => {
  const sw = new FakeContainer().prepared();
  const w = sw.reg!.active!;
  w.complete = false;
  const { setup, seen, now } = make(sw);
  await setup.start(true);
  await settle();
  expect(now()).toBe("notReady");
  sw.reg!.update = async () => Promise.reject(new TypeError("offline"));
  await setup.retry();
  expect(now()).toBe("failed");
  sw.reg!.update = async () => {};
  w.repaired = false;
  await setup.retry();
  expect(now()).toBe("failed");
  w.repaired = true;
  await setup.retry();
  await settle();
  expect(seen.slice(-2)).toEqual(["preparing", "ready"]);
});

test("q_r3_offline_2 mock: a wiped document store is not set up until retry", async () => {
  const sw = new FakeContainer().prepared();
  const { setup, now } = make(sw, true);
  await setup.start(true);
  await settle();
  expect(now()).toBe("notReady");
  await setup.retry();
  await settle();
  expect(now()).toBe("ready");
});

test("q_r3_offline_2 mock: apply now activates the waiting version and reloads once", async () => {
  const sw = new FakeContainer().prepared();
  const { setup, reload, now } = make(sw);
  await setup.start(true);
  sw.reg!.find();
  sw.reg!.finish();
  await settle();
  expect(now()).toBe("updateWaiting");
  expect(reload).not.toHaveBeenCalled();
  setup.applyNow();
  expect(sw.reg!.waiting!.sent).toContain("apply");
  sw.dispatchEvent(new Event("controllerchange"));
  sw.dispatchEvent(new Event("controllerchange"));
  expect(reload).toHaveBeenCalledTimes(1);
});

test("q_r3_offline_2 mock: reopening while files are still arriving shows preparing at once and queues no second setup", async () => {
  const sw = new FakeContainer().prepared();
  sw.reg!.find();
  const { setup, now } = make(sw);
  await setup.start(true);
  await settle();
  expect(now()).toBe("preparing");
  expect(sw.registered).toEqual([]);
  expect(sw.reg!.updates).toBe(0);
});

test("q_r3_offline_2 mock: the store counts as wiped only on a device that was set up", async () => {
  const sw = new FakeContainer();
  vi.stubGlobal("indexedDB", { databases: async () => [] });
  expect(await storageWiped(sw.asContainer)).toBe(false);
  sw.controller = {};
  expect(await storageWiped(sw.asContainer)).toBe(true);
  vi.stubGlobal("indexedDB", { databases: async () => [{ name: "flowreader" }] });
  expect(await storageWiped(sw.asContainer)).toBe(false);
  vi.stubGlobal("indexedDB", { databases: async () => Promise.reject(new Error("blocked")) });
  expect(await storageWiped(sw.asContainer)).toBe(false);
  expect(await storageWiped(undefined)).toBe(false);
});
