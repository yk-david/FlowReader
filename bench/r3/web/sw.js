// T38 벤치 전용 Service Worker(제품과 무관, 배포하지 않음). 측정 페이지(measure.html)만 등록한다.
// - 앱 본체(같은 출처 정적 파일)·엔진 자산(/vendor/)·모델(/models/)을 "벤치 저장소"(Cache Storage)에 두고
//   있으면 저장소에서, 없으면 네트워크에서 받아 저장한다(앱 재실행 뒤 엔진 초기화·재열기를 네트워크 없이 재기 위함).
// - 입력 PDF(/samples/, /extra/)와 수집 엔드포인트(/api/)는 저장하지 않고 그대로 통과시킨다.
// - 네트워크로 나간 GET 요청을 분류별로 센다(건수·바이트). 바이트는 응답 Content-Length(압축 전송 기준),
//   없으면 본문 길이. 통계는 Cache Storage(flowbench-meta-v1)에 JSON으로 남겨 페이지가 직접 읽는다.
// 클래식 SW(모듈 아님)다. 분류 규칙은 measure.js classifyPath와 같다(테스트가 둘을 대조한다).

const CACHE_ASSETS = "flowbench-assets-v1";
const CACHE_META = "flowbench-meta-v1";
const STATS_KEY = "/__flowbench/sw-stats";
const CATEGORIES = ["app", "assets", "model", "document", "api", "external"];
const STORED = new Set(["app", "assets", "model"]);

function classify(url, origin) {
  const u = new URL(url);
  if (u.origin !== origin) return "external";
  const p = u.pathname;
  if (p.startsWith("/vendor/")) return "assets";
  if (p.startsWith("/models/")) return "model";
  if (p.startsWith("/samples/") || p.startsWith("/extra/")) return "document";
  if (p.startsWith("/api/")) return "api";
  return "app";
}

// cache.put 실패(저장 한도 등)는 받기 실패(asset_fetch_failed·model_fetch_failed)와 구분해 센다(measure.js와 같은 코드).
const STORE_ERROR_HEADER = "x-flowbench-error";
const STORE_ERROR_CODES = ["cache_put_quota_exceeded", "cache_put_failed"];

function storeErrorCode(err) {
  return err && err.name === "QuotaExceededError" ? "cache_put_quota_exceeded" : "cache_put_failed";
}

function emptyStats() {
  const network = {};
  const stored = {};
  for (const c of CATEGORIES) {
    network[c] = { requests: 0, bytes: 0 };
    stored[c] = { requests: 0 };
  }
  const storeFailures = {};
  for (const code of STORE_ERROR_CODES) storeFailures[code] = 0;
  return { network, stored, storeFailures };
}

let stats = null;
let loading = null;
let writing = Promise.resolve();

function loadStats() {
  if (stats) return Promise.resolve(stats);
  if (!loading) {
    loading = (async () => {
      try {
        const c = await caches.open(CACHE_META);
        const r = await c.match(STATS_KEY);
        stats = r ? await r.json() : emptyStats();
      } catch {
        stats = emptyStats();
      }
      for (const c of CATEGORIES) {
        stats.network[c] = stats.network[c] || { requests: 0, bytes: 0 };
        stats.stored[c] = stats.stored[c] || { requests: 0 };
      }
      stats.storeFailures = stats.storeFailures || {};
      for (const code of STORE_ERROR_CODES) stats.storeFailures[code] = stats.storeFailures[code] || 0;
      return stats;
    })();
  }
  return loading;
}

function saveStats() {
  const body = JSON.stringify(stats);
  writing = writing.then(async () => {
    const c = await caches.open(CACHE_META);
    await c.put(STATS_KEY, new Response(body, { headers: { "Content-Type": "application/json" } }));
  }).catch(() => {});
  return writing;
}

async function count(kind, category, bytes) {
  await loadStats();
  if (kind === "network") {
    stats.network[category].requests += 1;
    stats.network[category].bytes += bytes;
  } else if (kind === "storeFailure") {
    stats.storeFailures[category] = (stats.storeFailures[category] || 0) + 1; // category 자리에 오류 코드
  } else {
    stats.stored[category].requests += 1;
  }
  await saveStats();
}

async function bodyBytes(resp) {
  const len = Number(resp.headers.get("content-length"));
  if (Number.isFinite(len) && len > 0) return len;
  try {
    return (await resp.clone().arrayBuffer()).byteLength;
  } catch {
    return 0;
  }
}

async function handle(request, origin) {
  const category = classify(request.url, origin);
  if (STORED.has(category)) {
    const cache = await caches.open(CACHE_ASSETS);
    const navigate = request.mode === "navigate";
    const hit = await cache.match(request, { ignoreVary: true, ignoreSearch: navigate });
    if (hit) {
      await count("stored", category);
      return hit;
    }
    const resp = await fetch(request);
    if (!(resp.ok && resp.status === 200)) {
      await count("network", category, await bodyBytes(resp));
      return resp;
    }
    // 받은 응답을 저장소에 끝까지 쓴 뒤 저장본을 돌려준다(큰 모델을 메모리에 두 벌 두지 않고,
    // 페이지가 다 받았을 때 저장도 끝나 있게 한다: 최초 다운로드 시간 = 받기 + 저장)
    const len = Number(resp.headers.get("content-length"));
    const key = navigate ? new URL(request.url).pathname : request;
    try {
      await cache.put(key, resp);
    } catch (err) {
      // 저장 한도 등으로 쓰지 못했다: 네트워크 바이트는 센 뒤 507 + 오류 코드 머리글로 돌려준다
      // (페이지가 받기 실패와 구분한다. 본문은 cache.put이 이미 읽었으므로 다시 보내지 않는다).
      const code = storeErrorCode(err);
      await count("network", category, Number.isFinite(len) && len > 0 ? len : 0);
      await count("storeFailure", code);
      return new Response(null, { status: 507, statusText: "Insufficient Storage",
        headers: { [STORE_ERROR_HEADER]: code } });
    }
    const stored = await cache.match(key, { ignoreVary: true });
    const bytes = Number.isFinite(len) && len > 0 ? len : (await stored.clone().arrayBuffer()).byteLength;
    await count("network", category, bytes);
    return stored;
  }
  const resp = await fetch(request);
  await count("network", category, await bodyBytes(resp));
  return resp;
}

function onFetch(event) {
  const req = event.request;
  if (req.method !== "GET") return; // HEAD(내려받기 전 크기 확인)·POST(결과 전송)는 손대지 않는다
  event.respondWith(handle(req, self.location.origin));
}

function onMessage(event) {
  const op = event.data && event.data.op;
  if (op === "reset-stats") {
    stats = emptyStats();
    event.waitUntil(saveStats());
  }
}

if (typeof self !== "undefined" && typeof self.addEventListener === "function") {
  self.addEventListener("install", () => self.skipWaiting());
  self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
  self.addEventListener("fetch", onFetch);
  self.addEventListener("message", onMessage);
}

// Node 단위 테스트용(vm 컨텍스트에서 읽는다). 브라우저에서는 쓰지 않는다.
self.__flowbenchSW = { classify, handle, emptyStats, storeErrorCode, CATEGORIES, CACHE_ASSETS, CACHE_META, STATS_KEY,
  STORE_ERROR_HEADER, STORE_ERROR_CODES,
  resetForTest: () => { stats = null; loading = null; writing = Promise.resolve(); } };
