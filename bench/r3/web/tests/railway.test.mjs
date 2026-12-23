// T38 Railway 북마클릿·결과 붙여넣기 단위 테스트(mock: 가짜 화면·가짜 fetch·공용 기대 파일). 인수 증거 아님.
// 지시서 G5 Node 테스트 ①~⑤(완료 조건 C12 (1)~(4)의 Node 몫). iOS 동작 확인은 사람 확인(PO) 몫이다.
// 실행: node --test bench/r3/web/tests/railway.test.mjs
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import * as B from "../bookmarklet.js";
import * as M from "../measure.js";
import * as I from "../railway-import.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const WEB = path.resolve(here, "..");
const R3 = path.resolve(WEB, "..");
const ROOT = path.resolve(R3, "..", "..");
const PY = path.join(ROOT, "backend", ".venv", "bin", "python");
const FIX = path.join(R3, "tests", "fixtures");
const ORIGIN = "https://flowreader-test.example"; // 가짜 운영 출처(실제 주소 아님)
const PARA_SEL = '[data-testid="reader-body"] [data-block-id][data-kind="paragraph"]';
const BODY_TEXT = "본문 문단 비밀 텍스트";
const FILE_NAME = "personal-secret.pdf";

const fixtures = () => fs.readdirSync(FIX).filter((f) => /^t38-bookmarklet-.*\.json$/.test(f)).sort()
  .map((f) => ({ name: f, ...JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8")) }));

/** MEASURE.md §5.3 "계측 정의(스니펫 원문)" 코드 블록(북마클릿의 사건 정의 대조 기준). */
function measureSnippet() {
  const md = fs.readFileSync(path.join(R3, "MEASURE.md"), "utf8");
  const at = md.indexOf("**계측 정의(스니펫 원문)**");
  assert.ok(at > 0, "MEASURE.md §5.3 스니펫 절 없음");
  const m = md.slice(at).match(/```js\n([\s\S]*?)\n```/);
  assert.ok(m, "스니펫 코드 블록 없음");
  return m[1];
}

// ---------------------------------------------------------------- 가짜 운영 앱 화면
function fakePage(origin) {
  const log = { listeners: [], fetches: [], timers: [], forbidden: [] };
  const clock = { t: 1000 };
  const paragraphs = [{ page: 1, h: 0 }, { page: 2, h: 0 }, { page: 7, h: 0 }];
  const resources = [];
  const nodes = [];
  let rafQ = [];
  const el = (tag) => {
    const n = { tagName: tag.toUpperCase(), id: "", style: { cssText: "" }, children: [], textContent: "", value: "",
      attrs: {} };
    n.setAttribute = (k, v) => { n.attrs[k] = v; };
    n.append = (...c) => { n.children.push(...c); };
    n.remove = () => { const i = nodes.indexOf(n); if (i >= 0) nodes.splice(i, 1); };
    return n;
  };
  // 파일 입력: 파일 이름·값을 읽으면 기록한다(북마클릿은 읽으면 안 된다)
  const fileInput = {
    matches: (s) => s === '[data-testid="file-input"]',
    closest: () => null,
    get files() { log.forbidden.push("files"); return [{ name: FILE_NAME }]; },
    get value() { log.forbidden.push("value"); return `C:\\fakepath\\${FILE_NAME}`; },
  };
  const nextButton = { matches: () => false, closest: (s) => (s === '[data-testid="next-segment"]' ? nextButton : null) };
  const otherButton = { matches: () => false, closest: () => null };
  const document = {
    addEventListener: (type, fn, capture) => log.listeners.push({ type, fn, capture }),
    querySelectorAll: (sel) => {
      assert.equal(sel, PARA_SEL);
      return paragraphs.map((p) => ({ dataset: { page: String(p.page) }, getBoundingClientRect: () => ({ height: p.h }),
        get textContent() { log.forbidden.push("textContent"); return BODY_TEXT; } }));
    },
    getElementById: (id) => nodes.find((n) => n.id === id) || null,
    createElement: el,
    body: { append: (...c) => nodes.push(...c) },
    execCommand: () => true,
    get cookie() { log.forbidden.push("cookie"); return "session=secret"; },
  };
  const pageFetch = async (url) => {
    log.fetches.push(String(url));
    const u = String(url);
    if (u.endsWith("/segments")) {
      const seg = log.fetches.filter((x) => x.endsWith("/segments")).length === 1 ? [1, 5] : [6, 10];
      return new Response(JSON.stringify({ documentId: "d", startPage: seg[0], endPage: seg[1], cacheHit: false,
        blocks: [{ blockId: "d:1", kind: "paragraph", page: seg[0], text: BODY_TEXT }] }));
    }
    return new Response(JSON.stringify({ documentId: "d", fileName: FILE_NAME }));
  };
  const sandbox = {
    location: { origin },
    document,
    fetch: pageFetch,
    performance: { now: () => clock.t, getEntriesByType: (type) => (type === "resource" ? resources : []) },
    requestAnimationFrame: (f) => { rafQ.push(f); return rafQ.length; },
    setTimeout: (f, ms) => { log.timers.push({ f, ms }); return log.timers.length; },
    navigator: { clipboard: { writeText: async () => {} } },
    console: { log: () => {} },
    get localStorage() { log.forbidden.push("localStorage"); return {}; },
    get sessionStorage() { log.forbidden.push("sessionStorage"); return {}; },
  };
  const ctx = vm.createContext(sandbox);
  const g = vm.runInContext("globalThis", ctx);
  sandbox.window = g;
  const flush = () => new Promise((r) => setImmediate(r));
  return {
    ctx, g, log, clock, paragraphs, resources, nodes,
    run: (code) => vm.runInContext(code, ctx),
    frame: () => { const q = rafQ; rafQ = []; for (const f of q) f(); },
    dispatch: (type, target) => { for (const l of log.listeners) if (l.type === type) l.fn({ target }); },
    fileInput, nextButton, otherButton, flush,
    // 제품이 하는 것처럼 전역 fetch를 그때 찾아 부른다(client.ts `(...a) => fetch(...a)`)
    appFetch: (url) => vm.runInContext("fetch", ctx)(url),
  };
}

/** PO 한 반복: 걸기 → 파일 선택 → 1–5쪽 표시 → '다음 구간' → 6–10쪽 표시 → 전송량. arm·finish는 계측 코드별로 다르다. */
async function scriptedRun(page, arm, finish) {
  page.resources.push({ startTime: 500, transferSize: 99999, encodedBodySize: 99999 }); // 걸기 전(제외)
  arm();
  page.clock.t = 1100;
  page.dispatch("click", page.otherButton); // 다른 클릭은 무시
  page.dispatch("change", page.fileInput);
  await page.appFetch("/api/documents");
  page.resources.push({ startTime: 1200, transferSize: 4000, encodedBodySize: 3000 });
  await page.appFetch("/api/documents/d/segments");
  await page.flush();
  page.clock.t = 1500;
  page.frame(); // 아직 높이 0
  page.paragraphs[0].h = 20;
  page.clock.t = 2000.06;
  page.frame(); // 1–5쪽 표시: first = 900.1
  page.clock.t = 3000;
  page.dispatch("click", page.nextButton);
  page.resources.push({ startTime: 3100, transferSize: 0, encodedBodySize: 700 });
  await page.appFetch("/api/documents/d/segments");
  await page.flush();
  page.paragraphs[2].h = 18;
  page.clock.t = 3456.78;
  page.frame(); // 6–10쪽 표시: next = 456.8
  page.frame();
  finish();
  await page.flush();
  return JSON.parse(JSON.stringify(page.g.__t38));
}

const EXPECTED_ITEMS = [
  { kind: "seg", start: 1, end: 5, cacheHit: false },
  { metric: "first", start: 1, end: 5, ms: 900.1 },
  { kind: "seg", start: 6, end: 10, cacheHit: false },
  { metric: "next", start: 6, end: 10, ms: 456.8 },
  { kind: "bytes", total: 4700 },
];

// ---------------------------------------------------------------- ①
test("mock: T38 C12 ① bookmarklet string loads no external script/resource and has no foreign http(s) literal", () => {
  const url = B.bookmarkletUrl(ORIGIN);
  assert.ok(url.startsWith("javascript:"));
  assert.doesNotMatch(url, /[\s#]/, "인코딩 안 된 공백·줄바꿈·# 없음");
  const code = B.decodeBookmarklet(url);
  new Function(code); // 문법이 맞다
  for (const bad of [/<script/i, /\bsrc\s*=/i, /\.src\b/, /\bimport\s*\(/, /\bimportScripts\b/, /\bXMLHttpRequest\b/,
    /\bsendBeacon\b/, /\bWebSocket\b/, /\bEventSource\b/, /new\s+Image\b/, /\beval\s*\(/, /\bFunction\s*\(/,
    /\bfetch\s*\(/, /\bwindow\.open\b/, /\blocation\s*=/, /\blocation\.(href|assign|replace)\b/,
    /localStorage|sessionStorage|indexedDB|caches\b|cookie/, /\.files\b|innerText|innerHTML|outerHTML/]) {
    assert.doesNotMatch(code, bad, String(bad));
  }
  // fetch는 운영 앱이 부르는 것을 감쌀 뿐(스스로 부르지 않음): 읽기(of = w.fetch)와 바꾸기(w.fetch = ...)만
  assert.deepEqual(code.match(/\bfetch\b/g), ["fetch", "fetch"]);
  assert.match(code, /var of = w\.fetch;/);
  assert.match(code, /w\.fetch = async function/);
  // http(s) 리터럴은 박힌 운영 출처 하나뿐
  assert.deepEqual([...new Set(code.match(/https?:\/\/[^\s"'`)]*/g))], [ORIGIN]);
  // 원본 파일에는 운영 주소가 없다(C9: 입력 칸으로만)
  const src = fs.readFileSync(path.join(WEB, "bookmarklet.js"), "utf8");
  assert.doesNotMatch(src, /railway\.app|up\.railway|flowreader-[a-z0-9-]+\.(app|dev|com)/i);
});

test("mock: T38 C12 ① origin input: https only (loopback http for rehearsal), origin only, bad input rejected", () => {
  assert.equal(B.normalizeOrigin("https://app.example/path?q=1#x"), "https://app.example");
  assert.equal(B.normalizeOrigin(" https://app.example:8443/ "), "https://app.example:8443");
  assert.equal(B.normalizeOrigin("http://127.0.0.1:8000"), "http://127.0.0.1:8000");
  for (const bad of ["http://app.example", "javascript:alert(1)", "ftp://app.example", "app.example", "",
    "https://user:pw@app.example", null]) {
    assert.equal(B.normalizeOrigin(bad), null, String(bad));
  }
  assert.throws(() => B.bookmarkletUrl("http://app.example"), /origin/);
  // 출처 문자열은 JSON 문자열로만 박힌다(코드 주입 불가)
  assert.match(B.bookmarkletCode("https://app.example"), /\)\("https:\/\/app\.example"\)$/);
});

test("mock: T38 C9 bench web files carry no production address", () => {
  for (const f of fs.readdirSync(WEB).filter((x) => /\.(js|html|json)$/.test(x))) {
    const t = fs.readFileSync(path.join(WEB, f), "utf8");
    assert.doesNotMatch(t, /railway\.app|up\.railway/i, f);
  }
});

// ---------------------------------------------------------------- ②
test("mock: T38 C12 ② on a non-production origin the bookmarklet touches nothing (no listener/global/DOM/network)", () => {
  for (const other of ["https://other.example", "http://flowreader-test.example", "https://flowreader-test.example:8443",
    "https://flowreader-test.example.evil.test", "null"]) {
    const touched = [];
    const trap = (name) => ({ get() { touched.push(name); return undefined; }, configurable: true });
    const locTouched = [];
    const sandbox = {};
    for (const n of ["document", "window", "fetch", "XMLHttpRequest", "navigator", "performance", "requestAnimationFrame",
      "setTimeout", "setInterval", "localStorage", "sessionStorage", "Image", "console", "__t38", "__t38bytes"]) {
      Object.defineProperty(sandbox, n, trap(n));
    }
    sandbox.location = new Proxy({ origin: other }, { get(t, k) { locTouched.push(k); return t[k]; },
      set(t, k) { locTouched.push(`set:${String(k)}`); return true; } });
    const ctx = vm.createContext(sandbox);
    const before = Object.getOwnPropertyNames(vm.runInContext("globalThis", ctx)).sort();
    const out = vm.runInContext(B.decodeBookmarklet(B.bookmarkletUrl(ORIGIN)), ctx);
    const after = Object.getOwnPropertyNames(vm.runInContext("globalThis", ctx)).sort();
    assert.equal(out, undefined, "void: 페이지를 바꾸지 않음");
    assert.deepEqual(touched, [], `${other}: 전역 접근 0`);
    assert.deepEqual(locTouched, ["origin"], `${other}: location.origin만 읽음`);
    assert.deepEqual(after, before, `${other}: 전역 추가 0`);
  }
});

test("mock: T38 C12 ② the same fake page with a foreign origin gets no listener, fetch wrap, global or node", async () => {
  const page = fakePage("https://other.example");
  const fetch0 = page.run("fetch");
  page.run(B.decodeBookmarklet(B.bookmarkletUrl(ORIGIN)));
  assert.equal(page.log.listeners.length, 0);
  assert.equal(page.run("fetch"), fetch0);
  assert.equal(page.run("typeof __t38"), "undefined");
  assert.equal(page.nodes.length, 0);
  assert.equal(page.log.timers.length, 0);
  await page.appFetch("/api/documents/d/segments");
  assert.deepEqual(page.log.fetches, ["/api/documents/d/segments"]);
});

// ---------------------------------------------------------------- ③ ④
test("mock: T38 C12 ③ on the production origin the bookmarklet records the same items as the MEASURE §5.3 snippet", async () => {
  const code = B.decodeBookmarklet(B.bookmarkletUrl(ORIGIN));
  const bm = fakePage(ORIGIN);
  const fetch0 = bm.run("fetch");
  const bmItems = await scriptedRun(bm, () => {
    bm.run(code);
    // 처음 누르기: 확인 표시 하나, 1초 안에 사라지는 타이머 하나
    assert.equal(bm.nodes.length, 1);
    assert.equal(bm.log.timers.length, 1);
    assert.ok(bm.log.timers[0].ms <= 1000);
    bm.log.timers[0].f();
    assert.equal(bm.nodes.length, 0, "측정 중 화면 요소 0");
  }, () => bm.run(code));
  const sn = fakePage(ORIGIN);
  const snItems = await scriptedRun(sn, () => sn.run(measureSnippet()), () => sn.run("__t38bytes()"));
  assert.deepEqual(snItems, EXPECTED_ITEMS);
  assert.deepEqual(bmItems, snItems);
  // 같은 사건: 캡처 단계의 change·click 리스너 하나씩
  assert.deepEqual(bm.log.listeners.map((l) => [l.type, l.capture]), sn.log.listeners.map((l) => [l.type, l.capture]));
  assert.deepEqual(bm.log.listeners.map((l) => l.type), ["change", "click"]);
  // fetch는 감쌌지만 요청은 운영 앱이 한 것뿐(북마클릿이 스스로 보낸 요청 0)
  assert.notEqual(bm.run("fetch"), fetch0);
  assert.deepEqual(bm.log.fetches, ["/api/documents", "/api/documents/d/segments", "/api/documents/d/segments"]);
  // 두 번째 누르기: 결과 창(JSON 그대로 + 복사·닫기), 자동 전송 없음
  assert.equal(bm.nodes.length, 1);
  const box = bm.nodes[0];
  const [ta, copy, close] = box.children;
  assert.equal(ta.tagName, "TEXTAREA");
  assert.equal(ta.readOnly, true);
  assert.deepEqual(JSON.parse(ta.value), EXPECTED_ITEMS);
  assert.equal(copy.textContent, "복사");
  close.onclick();
  assert.equal(bm.nodes.length, 0);
});

test("mock: T38 C12 ④ result has only allowed item keys, no body text / file name / storage / cookie reads", async () => {
  const code = B.decodeBookmarklet(B.bookmarkletUrl(ORIGIN));
  const page = fakePage(ORIGIN);
  const items = await scriptedRun(page, () => page.run(code), () => page.run(code));
  const allowed = { time: ["end", "metric", "ms", "start"], seg: ["cacheHit", "end", "kind", "start"],
    bytes: ["kind", "total"] };
  for (const it of items) {
    const kind = it.metric ? "time" : it.kind;
    assert.deepEqual(Object.keys(it).sort(), allowed[kind], JSON.stringify(it));
  }
  const text = page.nodes[0].children[0].value;
  for (const s of [BODY_TEXT, FILE_NAME, ".pdf", "fakepath", "secret", "documentId", "blocks"]) {
    assert.ok(!text.includes(s), s);
  }
  assert.deepEqual(page.log.forbidden, [], "파일 이름·값·본문·저장소·쿠키 읽기 0");
  // 붙여넣기 변환 결과가 허용 키 검사(사본)를 통과한다
  const form = fixtures()[0].input.form;
  for (const r of I.recordsFromImport(items, form)) assert.deepEqual(M.validateRecord(r), [], r.metric);
});

// ---------------------------------------------------------------- ⑤
test("mock: T38 C12 ⑤ paste-form conversion equals the shared expected files (records_from_import)", () => {
  const fx = fixtures();
  assert.ok(fx.length >= 3, "공용 기대 파일 3개 이상");
  for (const f of fx) {
    const got = JSON.parse(JSON.stringify(I.recordsFromImport(f.input.snippet, f.input.form)));
    assert.deepEqual(got, f.expected, f.name);
    for (const r of got) {
      assert.deepEqual(M.validateRecord(r), [], `${f.name} seq ${r.seq}`);
      assert.equal(r.basis, "bookmarklet");
    }
  }
});

test("mock: T38 C12 ⑤ form fields map to the same 회차 values as the shared files", () => {
  const fields = {
    "t38-bookmarklet-ready.json": { state: "ready", rep: "2", run_id: "rw-r-safari-1", device: "iPhone 18 Pro Max",
      os: "iOS 26.2", browser_version: "26.2", connection: "wifi", brightness: "50pct", battery_pct: "82",
      charging: "no", power_save_off: "1", commit: "905bca5", parser_version: "docling-2.157.0" },
    "t38-bookmarklet-after-wake.json": { state: "after-wake", rep: "1", run_id: "rw-r-safari-1",
      device: "iPhone 18 Pro Max", os: "iOS 26.2", browser_version: "", connection: "wifi", brightness: "",
      battery_pct: "50", charging: "yes", power_save_off: "", commit: "905bca5", parser_version: "docling-2.157.0" },
    "t38-bookmarklet-timeout.json": { state: "ready", rep: "3", run_id: "rw-r-safari-2", device: "iPhone 18 Pro Max",
      os: "iOS 26.2", browser_version: "26.2", connection: "cellular", brightness: "50pct", battery_pct: "",
      charging: "", power_save_off: "1", commit: "905bca5", parser_version: "docling-2.157.0", session_timeout: true },
  };
  for (const f of fixtures()) {
    const { form, errors } = I.formFromFields(fields[f.name], f.input.form.at);
    assert.deepEqual(errors, [], f.name);
    assert.deepEqual(form, { envId: "iphone-safari", ...f.input.form }, f.name);
    assert.deepEqual(Object.keys(form).sort(), [...I.IMPORT_FORM_KEYS].sort());
    assert.deepEqual(JSON.parse(JSON.stringify(I.recordsFromImport(f.input.snippet, form))), f.expected, f.name);
  }
  const { errors } = I.formFromFields({ state: "asleep", rep: "0", run_id: "bad id", device: "", os: "아이폰",
    connection: "lte", battery_pct: "120", commit: "xyz", brightness: "50 %" });
  assert.deepEqual(errors.sort(), ["battery_pct", "brightness", "commit", "connection", "device", "os", "rep", "run_id",
    "state"]);
  assert.equal(I.parseSnippet("{}").error, "snippet_not_array");
  assert.equal(I.parseSnippet("not json").error, "snippet_not_json");
  assert.match(I.nowIso(new Date("2026-12-18T10:02:30.500Z")), /^2026-12-18T10:02:30Z$/);
});

test("mock: T38 C12 ⑤ JS conversion equals Python records_from_import on edge inputs and passes serve.validate_result "
  + "(skip if backend venv is missing)", (t) => {
  if (!fs.existsSync(PY)) {
    t.skip("backend/.venv/bin/python 없음");
    return;
  }
  const form = { ...fixtures()[0].input.form };
  const cases = [
    // 시간 없는 next, 같은 구간 seg 두 번(마지막 값), bytes 마지막 유효값, 정수 아닌 bytes·bool bytes 무시
    { entries: [{ kind: "seg", start: 1, end: 5, cacheHit: true }, { kind: "seg", start: 1, end: 5, cacheHit: false },
      { metric: "first", start: 1, end: 5, ms: 10 }, { metric: "next", start: 6, end: 10 },
      { kind: "bytes", total: 5 }, { kind: "bytes", total: 5.5 }, { kind: "bytes", total: true }, "x", null, 3],
    form: { ...form, sessionTimeout: false } },
    // 회차 종료: 끝난 first만, next는 session_timeout(seg cacheHit가 bool 아님 → null)
    { entries: [{ kind: "seg", start: 6, end: 10, cacheHit: "no" }, { metric: "first", start: 1, end: 5, ms: 7.5 }],
      form: { ...form, sessionTimeout: true } },
    // 아무것도 못 함 + 회차 종료: first·next 모두 session_timeout, bytes 없음 → total null
    { entries: [], form: { ...form, sessionTimeout: true, battery: null, at: null } },
    // inspector-console 기준(이력)도 같은 변환
    { entries: [{ metric: "next", start: 6, end: 10, ms: 1 }], form: { ...form, basis: "inspector-console" } },
  ];
  const js = cases.map((c) => JSON.parse(JSON.stringify(I.recordsFromImport(c.entries, c.form))));
  const pyCode = "import sys, json; sys.path.insert(0, sys.argv[1]); import railway_measure as rm, serve\n"
    + "cases = json.load(sys.stdin); out = []\n"
    + "for c in cases:\n"
    + "    recs = rm.records_from_import(c['entries'], c['form'])\n"
    + "    errs = []\n"
    + "    for r in recs:\n"
    + "        try: serve.validate_result(r)\n"
    + "        except serve.ResultRejected as e: errs.append([r['metric'], e.code, e.key])\n"
    + "    out.append({'recs': recs, 'errs': errs})\n"
    + "print(json.dumps(out))";
  const res = spawnSync(PY, ["-I", "-c", pyCode, R3], { input: JSON.stringify(cases), encoding: "utf8" });
  assert.equal(res.status, 0, res.stderr);
  const py = JSON.parse(res.stdout);
  for (let i = 0; i < cases.length; i++) {
    assert.deepEqual(js[i], py[i].recs, `case ${i}`);
    assert.deepEqual(py[i].errs, [], `case ${i} serve.validate_result`);
    for (const r of js[i]) assert.deepEqual(M.validateRecord(r), [], `case ${i} ${r.metric}`);
  }
  assert.ok(js[0].every((r) => r.bytes.total === 5) && js[0][0].cacheHit === false);
  assert.deepEqual(js[1].map((r) => [r.metric, r.ok, r.error ?? null, r.cacheHit]),
    [["first", true, null, null], ["next", false, "session_timeout", null]]);
  assert.deepEqual(js[2].map((r) => [r.metric, r.error, r.bytes.total]),
    [["first", "session_timeout", null], ["next", "session_timeout", null]]);
});
