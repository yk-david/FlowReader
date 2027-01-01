// T42(R3-004, DEC-268·279·455) 서비스 워커: 앱을 켜는 데 필요한 정적 파일만 기기에 준비한다.
// `/api/*`는 가로채지도 저장하지도 않는다(인증·문서 응답 0). 아래 BUILD는 빌드 때 vite.config.ts가 채운다:
// { version, off, files: { "/경로": "sha256-…" } }. `off`가 참이면 스스로 등록을 풀고 자기 캐시만 지운다(해제 수단).
const BUILD = /*__BUILD__*/ null;
const PREFIX = "flowreader-app-";
const CACHE = PREFIX + BUILD.version;
const PARALLEL = 4; // HTTP/1.1의 연결 6개를 다 쓰지 않아 파일 열기와 구간 요청이 막히지 않게 한다

let job = null; // 진행 중인 준비 { controller }
let cancelled = false; // 설치가 시작되기 전에 온 취소도 잊지 않는다

const isHtml = (res) => (res.headers.get("content-type") ?? "").startsWith("text/html");

async function store(cache, path, signal) {
  // 서버는 없는 파일에도 200 index.html을 준다. 내용 해시(integrity)와 형식을 둘 다 본다
  const res = await fetch(path, { signal, integrity: BUILD.files[path], credentials: "omit", cache: path.startsWith("/assets/") ? "default" : "no-cache" });
  if (!res.ok || res.redirected || isHtml(res) !== (path === "/index.html")) throw new Error("bad_asset");
  await cache.put(path, res);
}

async function missing() {
  if (!(await caches.has(CACHE))) return Object.keys(BUILD.files); // 묻기만 해도 open은 빈 캐시를 다시 만든다(해제·업데이트로 지운 뒤)
  const have = new Set((await (await caches.open(CACHE)).keys()).map((r) => new URL(r.url).pathname));
  return Object.keys(BUILD.files).filter((p) => !have.has(p));
}

/** 빠진 파일을 모두 받는다. 하나라도 실패하거나 취소되면 나머지를 멈추고 던진다. */
async function prepare() {
  const controller = new AbortController();
  job = { controller };
  try {
    const cache = await caches.open(CACHE);
    const queue = await missing();
    const take = async () => {
      try {
        while (queue.length) await store(cache, queue.pop(), controller.signal);
      } catch (e) {
        queue.length = 0;
        controller.abort();
        throw e;
      }
    };
    const failed = (await Promise.allSettled(Array.from({ length: PARALLEL }, take))).find((r) => r.status === "rejected");
    if (failed) throw failed.reason;
    if (controller.signal.aborted) throw new Error("cancelled");
  } finally {
    job = null;
  }
}

self.addEventListener("install", (e) => {
  if (BUILD.off) return e.waitUntil(self.skipWaiting());
  // 실패하면 이 버전은 버려지고 이전 버전이 계속 맡는다. 새 버전은 이전 화면이 모두 닫히거나 "apply"를 받을 때까지 기다린다
  const setup = async () => {
    if (cancelled) throw new Error("cancelled");
    try {
      await prepare();
    } catch (err) {
      await caches.delete(CACHE);
      throw err;
    }
  };
  e.waitUntil(setup());
});

self.addEventListener("activate", (e) => {
  const tidy = async () => {
    for (const k of await caches.keys()) if (k.startsWith(PREFIX) && (BUILD.off || k !== CACHE)) await caches.delete(k);
    if (BUILD.off) await self.registration.unregister();
    else await self.clients.claim();
  };
  const done = tidy();
  e.waitUntil(done);
  // 해제: 옛 화면이 깨져 있을 수 있어 열린 화면을 새로 불러온다. 이동은 활성화가 끝나야 진행되므로 기다리지 않는다
  if (BUILD.off) void done.then(async () => (await self.clients.matchAll({ type: "window" })).forEach((c) => void c.navigate(c.url)));
});

async function page(request) {
  // 파일이 일부 지워졌으면 옛 index.html이 없는 파일을 찾다 빈 화면이 될 수 있어 서버 것을 먼저 쓴다
  if ((await missing()).length) {
    try {
      return await fetch(request);
    } catch {
      /* 연결 없음: 남은 파일로 시도 */
    }
  }
  return (await caches.match("/index.html", { cacheName: CACHE, ignoreVary: true })) ?? fetch(request);
}

self.addEventListener("fetch", (e) => {
  const { request } = e;
  const { origin, pathname } = new URL(request.url);
  if (BUILD.off || request.method !== "GET" || origin !== self.location.origin || /^\/api(\/|$)/.test(pathname)) return;
  if (pathname !== "/index.html" && pathname in BUILD.files) {
    e.respondWith(caches.match(pathname, { cacheName: CACHE, ignoreVary: true }).then((hit) => hit ?? fetch(request)));
  } else if (request.mode === "navigate") e.respondWith(page(request));
});

self.addEventListener("message", (e) => {
  const reply = (complete) => e.ports[0]?.postMessage({ complete });
  const type = e.data?.type;
  if (type === "apply") void self.skipWaiting();
  else if (type === "cancel") {
    cancelled = true;
    job?.controller.abort();
  }
  else if (type === "status") e.waitUntil(missing().then((m) => reply(m.length === 0)));
  else if (type === "prepare") e.waitUntil(prepare().then(() => reply(true), () => reply(false)));
});
