// M: public/sw.js를 가짜 전역에서 실행해 저장·응답 규칙(PRD3 K18·K19, DEC-455)을 확인한다. 실제 브라우저 동작은 e2e/test_t42_offline.py(R).
import { beforeEach, expect, test } from "vitest";
import source from "../../public/sw.js?raw";

const ORIGIN = "https://app.test";
const FILES = { "/index.html": "sha256-i", "/assets/a.js": "sha256-a", "/pdfjs/cmaps/H.bcmap": "sha256-h", "/manifest.webmanifest": "sha256-m" };
type Handler = (e: unknown) => void;

class FakeCaches {
  stores = new Map<string, Map<string, Response>>();
  put: (path: string) => void = () => {};
  has = async (n: string) => this.stores.has(n);
  keys = async () => [...this.stores.keys()];
  delete = async (n: string) => this.stores.delete(n);
  open = async (n: string) => {
    if (!this.stores.has(n)) this.stores.set(n, new Map());
    const m = this.stores.get(n)!;
    return { keys: async () => [...m.keys()].map((p) => ({ url: ORIGIN + p })), put: async (p: string, r: Response) => (this.put(p), void m.set(p, r)) };
  };
  match = async (p: string, { cacheName }: { cacheName: string }) => this.stores.get(cacheName)?.get(p);
}

let caches: FakeCaches;
let asked: [string, RequestInit][];
let answer: (path: string) => Response | Promise<Response>;
beforeEach(() => {
  caches = new FakeCaches();
  asked = [];
  answer = (p) => new Response("x", { headers: { "content-type": p === "/index.html" ? "text/html; charset=utf-8" : "text/javascript" } });
});

function load(build: { version: string; off: boolean; files: Record<string, string> }) {
  const on: Record<string, Handler> = {};
  const calls: string[] = [];
  const self = {
    location: { origin: ORIGIN },
    addEventListener: (t: string, h: Handler) => (on[t] = h),
    skipWaiting: async () => void calls.push("skipWaiting"),
    registration: { unregister: async () => void calls.push("unregister") },
    clients: { claim: async () => void calls.push("claim"), matchAll: async () => [{ url: ORIGIN + "/", navigate: (u: string) => void calls.push(`navigate ${u}`) }] },
  };
  const fetch = async (r: string | { url: string }, init: RequestInit = {}) => {
    const path = typeof r === "string" ? r : new URL(r.url).pathname;
    asked.push([path, init]);
    return answer(path);
  };
  const code = source.replace("/*__BUILD__*/ null", JSON.stringify(build));
  new Function("self", "caches", "fetch", code)(self, caches, fetch);
  const wait = async (type: string, extra: object = {}) => {
    const jobs: Promise<unknown>[] = [];
    on[type]({ waitUntil: (p: Promise<unknown>) => jobs.push(p), ...extra });
    await Promise.all(jobs);
  };
  /** 가로챘으면 응답, 가로채지 않았으면 null */
  const request = async (path: string, init: { method?: string; mode?: string; origin?: string } = {}) => {
    let out: Promise<Response> | null = null;
    on.fetch({ request: { url: (init.origin ?? ORIGIN) + path, method: init.method ?? "GET", mode: init.mode ?? "cors" }, respondWith: (p: Promise<Response>) => (out = Promise.resolve(p)) });
    return out as Promise<Response> | null;
  };
  const message = async (type: string) => {
    const got: boolean[] = [];
    await wait("message", { data: { type }, ports: [{ postMessage: (m: { complete: boolean }) => got.push(m.complete) }] });
    return got[0];
  };
  return { wait, request, message, calls };
}
const A = { version: "a", off: false, files: FILES };
const nameOf = (v: string) => `flowreader-app-${v}`;

test("q_r3_offline_2 mock: install stores exactly the build list, checks every file by hash and sends no cookies", async () => {
  await load(A).wait("install");
  expect([...caches.stores.get(nameOf("a"))!.keys()].sort()).toEqual(Object.keys(FILES).sort());
  expect(Object.fromEntries(asked.map(([p, i]) => [p, i.integrity]))).toEqual(FILES);
  expect(asked.every(([, i]) => i.credentials === "omit")).toBe(true);
  expect(Object.fromEntries(asked.map(([p, i]) => [p, i.cache]))["/assets/a.js"]).toBe("default");
  expect(Object.fromEntries(asked.map(([p, i]) => [p, i.cache]))["/index.html"]).toBe("no-cache");
});

test("q_r3_offline_2 mock: one bad file fails the whole install and leaves the previous version alone", async () => {
  await load(A).wait("install");
  const bad: [string, (p: string) => Response | Promise<Response>][] = [
    ["network", () => Promise.reject(new TypeError("offline"))],
    ["404", () => new Response("", { status: 404 })],
    ["missing file answered with index.html", () => new Response("<html>", { headers: { "content-type": "text/html" } })],
  ];
  const good = answer;
  for (const [, fail] of bad) {
    answer = (p) => (p === "/pdfjs/cmaps/H.bcmap" ? fail(p) : good(p));
    await expect(load({ ...A, version: "b" }).wait("install")).rejects.toThrow();
    expect(await caches.keys()).toEqual([nameOf("a")]);
  }
  answer = good;
  caches.put = () => {
    throw new DOMException("full", "QuotaExceededError");
  };
  await expect(load({ ...A, version: "b" }).wait("install")).rejects.toThrow();
  expect(await caches.keys()).toEqual([nameOf("a")]);
});

test("q_r3_offline_2 mock: a cancel that arrives before the install starts is not lost", async () => {
  const sw = load(A);
  await sw.message("cancel");
  await expect(sw.wait("install")).rejects.toThrow("cancelled");
  expect(asked).toEqual([]);
  expect(await caches.keys()).toEqual([]);
});

test("q_r3_offline_2 mock: /api and everything that is not an app file pass through untouched", async () => {
  const sw = load(A);
  await sw.wait("install");
  asked = [];
  for (const p of ["/api", "/api/session", "/api/warmup", "/api/health", "/api/documents/x/assets/p2f0"]) {
    expect(await sw.request(p)).toBeNull();
    expect(await sw.request(p, { mode: "navigate" })).toBeNull();
  }
  expect(await sw.request("/assets/a.js", { method: "POST" })).toBeNull();
  expect(await sw.request("/assets/a.js", { origin: "https://other.test" })).toBeNull();
  expect(await sw.request("/sw.js")).toBeNull();
  expect(await sw.request("/unknown.js")).toBeNull();
  expect(asked).toEqual([]);
  expect(await sw.request("/assets/a.js")).toBeInstanceOf(Response);
  expect(await sw.request("/", { mode: "navigate" })).toBeInstanceOf(Response);
  expect(asked).toEqual([]); // 준비한 것에서 답했다
});

test("q_r3_offline_2 mock: with files missing the page comes from the server first, then from what is left", async () => {
  const sw = load(A);
  await sw.wait("install");
  caches.stores.get(nameOf("a"))!.delete("/assets/a.js");
  expect(await sw.message("status")).toBe(false);
  asked = [];
  await sw.request("/", { mode: "navigate" });
  expect(asked.map(([p]) => p)).toEqual(["/"]);
  const good = answer;
  answer = () => Promise.reject(new TypeError("offline"));
  expect(await sw.request("/", { mode: "navigate" })).toBe(caches.stores.get(nameOf("a"))!.get("/index.html"));
  expect(await sw.message("prepare")).toBe(false);
  answer = good;
  asked = [];
  expect(await sw.message("prepare")).toBe(true);
  expect(asked.map(([p]) => p)).toEqual(["/assets/a.js"]); // 빠진 것만 받는다
  expect(await sw.message("status")).toBe(true);
});

test("q_r3_offline_2 mock: a new version waits, removes old app caches when active, and asking the old one does not bring its cache back", async () => {
  const old = load(A);
  await old.wait("install");
  await caches.open("someone-else");
  const next = load({ ...A, version: "b" });
  await next.wait("install");
  expect(next.calls).toEqual([]); // 스스로 전환하지 않는다
  await next.message("apply");
  expect(next.calls).toEqual(["skipWaiting"]);
  await next.wait("activate");
  expect(await caches.keys()).toEqual(["someone-else", nameOf("b")]);
  expect(await old.message("status")).toBe(false);
  expect(await caches.keys()).toEqual(["someone-else", nameOf("b")]);
});

test("q_r3_offline_2 mock: the release build takes over at once, clears app caches, unregisters and reloads open pages", async () => {
  await load(A).wait("install");
  await caches.open("someone-else");
  const off = load({ version: "z", off: true, files: {} });
  await off.wait("install");
  await off.wait("activate");
  await new Promise((r) => setTimeout(r, 0));
  expect(off.calls).toEqual(["skipWaiting", "unregister", `navigate ${ORIGIN}/`]);
  expect(await caches.keys()).toEqual(["someone-else"]);
  expect(await off.request("/", { mode: "navigate" })).toBeNull();
});
