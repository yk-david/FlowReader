// T38 측정 모드 순수 함수·벤치 전용 SW 단위 테스트(mock: 가짜 결과·가짜 Cache Storage). 인수 증거 아님.
// 실행: npm --prefix bench/r3 test
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import * as M from "../measure.js";
import { ORT_FILES, PATHS, PDFJS_FILES } from "../paths.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const WEB = path.resolve(here, "..");

const UA_IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
  + "Version/26.1 Mobile/15E148 Safari/604.1";
const UA_LINUX_CHROME = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 "
  + "Safari/537.36";
const UA_MAC_SAFARI = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
  + "Version/26.0 Safari/605.1.15";
const H64 = "a".repeat(64);

function plan(extra = {}) {
  return { planId: "0123456789abcdef", path: "nomodel", doc: "sample-11p", runs: 5, cache: false, relaunch: "reload",
    ...extra };
}

function ctx(p = plan(), extra = {}) {
  let n = 0;
  return {
    plan: p,
    env: M.envRecord({ ua: UA_LINUX_CHROME, standalone: false, envId: null, device: "WSL2 desktop", servedFrom: "wsl2",
      connection: "wired", tunnel: false, isolated: true, cores: 16, memoryGb: 8, battery: null }),
    build: { commit: "a24a44c", engineVersion: "2.100.1", ortVersion: null, modelSha256: null, parserVersion: null },
    backend: "wasm",
    seq: () => ++n,
    at: () => "2026-12-17T01:02:03.456Z",
    ...extra,
  };
}

function runInput(extra = {}) {
  return {
    runIndex: 2,
    assetDownloadMs: 812.345, engineInitMs: 140.01, firstParagraphMs: 2100.5, nextSegmentMs: 1500, reopenMs: 12.3,
    appBytes: 61234, extraBytes: 4_000_000, modelBytes: 0,
    firstHash: H64, nextHash: "b".repeat(64), reopenHash: H64,
    firstCounts: { blocks: 40, paragraphs: 30, figures: 2, captions: 2 },
    nextCounts: { blocks: 38, paragraphs: 30, figures: 1, captions: 1 },
    reopenCounts: { blocks: 40, paragraphs: 30, figures: 2, captions: 2 },
    firstConversions: 1, nextConversions: 1, firstDocumentRequests: 0, nextDocumentRequests: 0,
    firstCacheHit: false, nextCacheHit: false, reopenConvertCalls: 0, reopenNetworkRequests: 0,
    reopenDocumentRequests: 0, modelRequestsBeforeStart: 0, sizeShown: true, connectionNoticeShown: true,
    errors: {},
    ...extra,
  };
}

test("mock: T38 C1 measure params default to 5 runs, no segment cache, reload relaunch; commit required", () => {
  const p = M.parseMeasureParams("?commit=a24a44c");
  assert.deepEqual([p.path, p.doc, p.runs, p.scenario, p.relaunch, p.cache, p.servedFrom, p.connection, p.errors],
    ["nomodel", "sample-11p", 5, "run", "reload", false, "wsl2", "unknown", []]);
  assert.equal(p.minConversions, 30);
  assert.equal(p.minMs, 300000);
  assert.deepEqual(M.parseMeasureParams("").errors, ["commit_required"]);
  const q = M.parseMeasureParams("?path=fp32-webgpu&doc=en-a&runs=7&scenario=sustained&relaunch=manual&cache=1"
    + "&commit=A24A44C&device=iPhone%2018%20Pro%20Max&overload_at=10&env_id=iphone-webapp&connection=wifi"
    + "&power_save_off=1");
  assert.deepEqual([q.path, q.doc, q.runs, q.scenario, q.relaunch, q.cache, q.commit, q.device, q.overloadAt, q.envId,
    q.connection, q.powerSaveOff, q.errors],
  ["fp32-webgpu", "en-a", 7, "sustained", "manual", true, "a24a44c", "iPhone 18 Pro Max", 10, "iphone-webapp", "wifi",
    true, []]);
});

test("mock: T38 C1 unknown path/doc/runs/env are rejected, not silently replaced", () => {
  const p = M.parseMeasureParams({ path: "gpu", doc: "../secret.pdf", runs: "0", scenario: "x", relaunch: "y",
    commit: "a24a44c", served_from: "laptop", connection: "5g", env_id: "android", device: "<script>" });
  assert.deepEqual(p.errors.sort(), ["device_invalid", "runs_out_of_range", "unknown_connection", "unknown_doc",
    "unknown_env_id", "unknown_path", "unknown_relaunch", "unknown_scenario", "unknown_served_from"]);
  assert.deepEqual(M.parseMeasureParams({ runs: "51", commit: "a24a44c" }).errors, ["runs_out_of_range"]);
  assert.deepEqual(M.parseMeasureParams({ doc: "__proto__", commit: "a24a44c" }).errors, ["unknown_doc"]);
  assert.deepEqual(M.parseMeasureParams({ commit: "xyz" }).errors, ["commit_required"]);
});

test("mock: T38 C1 every catalog doc is a same-origin sample path that exists", () => {
  const ROOT = path.resolve(WEB, "..", "..", "..");
  for (const [id, url] of Object.entries(M.DOCS)) {
    assert.match(url, /^\/samples\//, id);
    assert.ok(fs.existsSync(path.join(ROOT, url)), `${id} exists`);
  }
});

test("mock: T38 C4 median/max/growth follow PRD3 K7 formula", () => {
  assert.equal(M.median([5, 1, 3]), 3);
  assert.equal(M.median([4, 1, 3, 2]), 2.5);
  assert.equal(M.median([]), null);
  assert.equal(M.maxOf([1, 9, null, 3]), 9);
  assert.equal(M.growthPct([100, 100, 100], [150, 150, 140]), 50);
  assert.equal(M.growthPct([200, 200], [150, 150]), -25);
  assert.equal(M.growthPct([], [1]), null);
});

test("mock: T38 C4 sustained loop needs both 30 conversions and 5 active minutes", () => {
  assert.equal(M.sustainedDone(29, 10 * 60 * 1000), false);
  assert.equal(M.sustainedDone(30, 299_999), false);
  assert.equal(M.sustainedDone(30, 300_000), true);
  // 재작업 1(C4): 횟수 상한으로 5분 전에 끝나지 않는다(nomodel 400회·13.4초에 끝나던 문제)
  assert.equal(M.sustainedDone(400, 13_400), false);
  assert.equal(M.sustainedDone(100_000, 299_999), false);
  assert.equal(M.sustainedDone(9_000, 300_000), true);
  assert.equal(M.MAX_SUSTAINED_CONVERSIONS, undefined);
  assert.deepEqual([0, 1, 2, 3].map(M.sustainedSegment), [[1, 5], [6, 10], [1, 5], [6, 10]]);
});

test("mock: T38 C4 sustained per-conversion records: first 400 loop conversions always, later only failures", () => {
  assert.equal(M.SUSTAINED_RECORD_LIMIT, 400);
  assert.equal(M.sustainedShouldSend(1, true), true);
  assert.equal(M.sustainedShouldSend(400, true), true);
  assert.equal(M.sustainedShouldSend(401, true), false);
  assert.equal(M.sustainedShouldSend(5_000, false), true);
  assert.equal(M.SUSTAINED_FAILURE_LIMIT, 30);
});

test("mock: T38 DEC-349 fp32-webgpu is not measured on WSL2 Chrome or a software (fallback) adapter", () => {
  const hw = { isFallbackAdapter: false, info: { vendor: "apple", architecture: "metal-3" } };
  const swiftshader = { isFallbackAdapter: false, info: { vendor: "google", architecture: "swiftshader" } };
  const fallback = { isFallbackAdapter: null, info: { vendor: "x", architecture: "y", isFallbackAdapter: true } };
  assert.equal(M.softwareAdapter(hw), false);
  assert.equal(M.softwareAdapter(swiftshader), true);
  assert.equal(M.softwareAdapter(fallback), true);
  assert.equal(M.softwareAdapter({ isFallbackAdapter: true, info: {} }), true);
  assert.equal(M.softwareAdapter(null), false);
  assert.equal(M.webgpuPlanBlock("fp32-webgpu", "wsl2-chrome", hw), "fp32_webgpu_not_measured_wsl2");
  assert.equal(M.webgpuPlanBlock("fp32-webgpu", "mac-chrome", swiftshader), "webgpu_software_adapter");
  assert.equal(M.webgpuPlanBlock("fp32-webgpu", "mac-chrome", hw), null);
  assert.equal(M.webgpuPlanBlock("int8-cpu", "wsl2-chrome", swiftshader), null);
  assert.equal(M.webgpuPlanBlock("nomodel", "wsl2-chrome", null), null);
  for (const c of ["fp32_webgpu_not_measured_wsl2", "webgpu_software_adapter"]) assert.equal(M.normCode(c), c);
});

test("mock: T38 SW store failure codes and storage field only when the server schema has it", () => {
  assert.equal(M.storeErrorCode({ name: "QuotaExceededError" }), "cache_put_quota_exceeded");
  assert.equal(M.storeErrorCode(new TypeError("x")), "cache_put_failed");
  for (const c of M.STORE_ERROR_CODES) {
    assert.match(c, /^[a-z][a-z0-9_]{0,39}$/);
    assert.notEqual(c, "asset_fetch_failed");
    assert.notEqual(c, "model_fetch_failed");
  }
  assert.equal(M.storeFailureCode({ storeFailures: { cache_put_failed: 1 } }, { storeFailures: { cache_put_failed: 1 } }),
    null);
  assert.equal(M.storeFailureCode({}, { storeFailures: { cache_put_quota_exceeded: 1 } }), "cache_put_quota_exceeded");
  assert.equal(M.storeFailureCode(null, { storeFailures: { cache_put_failed: 2 } }), "cache_put_failed");
  const st = { usageBefore: 123456.7, usageAfter: 1000, quota: 5e9 };
  assert.equal(M.storageField(M.RESULT_SPEC, st), undefined, "copy has no storage field: nothing is added");
  const spec = { storage: { kind: "object", fields: { usageBeforeClearBytes: {}, usageAfterClearBytes: {} } } };
  assert.deepEqual(M.storageField(spec, st), { usageBeforeClearBytes: 123457, usageAfterClearBytes: 1000 });
  assert.equal(M.storageField(spec, null), undefined);
});

test("mock: T38 C5 asset list per path (model only on model paths) and transfer categories", () => {
  assert.deepEqual(M.assetList("nomodel", PATHS, ORT_FILES, PDFJS_FILES),
    ["/vendor/docling.rs-wasm/docling_wasm.js", "/vendor/docling.rs-wasm/docling_wasm_bg.wasm"]);
  const int8 = M.assetList("int8-cpu", PATHS, ORT_FILES, PDFJS_FILES);
  assert.equal(int8.at(-1), "/models/layout_heron_int8.onnx");
  assert.ok(int8.includes("/vendor/onnxruntime-web/ort.wasm.min.mjs"));
  assert.ok(int8.includes("/vendor/pdfjs-dist/build/pdf.min.mjs"));
  assert.equal(M.assetList("fp32-webgpu", PATHS, ORT_FILES, PDFJS_FILES).at(-1), "/models/layout_heron.onnx");
  assert.equal(M.classifyPath("/measure.html"), "app");
  assert.equal(M.classifyPath("/vendor/x.wasm"), "assets");
  assert.equal(M.classifyPath("/models/a.onnx"), "model");
  assert.equal(M.classifyPath("/samples/r3/en-a.pdf"), "document");
  assert.equal(M.classifyPath("/api/results"), "api");
  assert.equal(M.classifyPath("/x", false), "external");
  const d = M.statsDelta({ network: { app: { requests: 1, bytes: 10 } } },
    { network: { app: { requests: 4, bytes: 70 }, model: { requests: 1, bytes: 5 } } });
  assert.deepEqual(d.app, { requests: 3, bytes: 60 });
  assert.deepEqual(d.model, { requests: 1, bytes: 5 });
  assert.deepEqual(d.document, { requests: 0, bytes: 0 });
});

test("mock: T38 C8 env from UA: DEC-271 env id, os, browser+version, display mode, served_from, tunnel", () => {
  assert.deepEqual(M.parseUserAgent(UA_IPHONE), { os: "iOS 26.1", browser: "Safari 26.1" });
  assert.deepEqual(M.parseUserAgent(UA_LINUX_CHROME), { os: "Linux", browser: "Chrome 141" });
  assert.deepEqual(M.parseUserAgent(UA_MAC_SAFARI), { os: "macOS 10.15", browser: "Safari 26.0" });
  assert.equal(M.envIdOf(UA_IPHONE, false), "iphone-safari");
  assert.equal(M.envIdOf(UA_IPHONE, true), "iphone-webapp");
  assert.equal(M.envIdOf(UA_MAC_SAFARI, false), "mac-safari");
  assert.equal(M.envIdOf(UA_LINUX_CHROME, false), "wsl2-chrome");
  assert.equal(M.envIdOf("Mozilla/5.0 (Linux; Android 15) Chrome/141", false), null);
  assert.equal(M.envIdOf(UA_LINUX_CHROME, false, "mac-chrome"), "mac-chrome");
  assert.equal(M.envIdOf(UA_LINUX_CHROME, false, "android"), null);
  const e = M.envRecord({ ua: UA_IPHONE, standalone: true, device: "iPhone 18 Pro Max", servedFrom: "wsl2",
    connection: "wifi", tunnel: M.isTunnel("abc.trycloudflare.com"), isolated: true, cores: 6,
    battery: { level: 0.8, charging: false }, brightness: "50pct", powerSaveOff: true });
  assert.deepEqual(e, { envId: "iphone-webapp", device: "iPhone 18 Pro Max", os: "iOS 26.1", browser: "Safari",
    browserVersion: "26.1", displayMode: "standalone", servedFrom: "wsl2", connection: "wifi", tunnel: true,
    crossOriginIsolated: true, hardwareConcurrency: 6, deviceMemoryGb: null, battery: { level: 0.8, charging: false },
    brightness: "50pct", powerSaveOff: true });
  assert.equal(M.isTunnel("127.0.0.1"), false);
  assert.equal(M.defaultDevice(UA_LINUX_CHROME), "desktop");
  assert.equal(M.cleanLabel("아이폰"), null); // 서버 _LABEL과 같이 영문 식별자만
});

test("mock: T38 C1·C8 one run -> download/first/next/reopen/init/transfer records, all within allowlist", () => {
  const recs = M.runRecords(ctx(), runInput());
  assert.deepEqual(recs.map((r) => r.metric), ["download", "first", "next", "reopen", "init", "transfer"]);
  for (const r of recs) assert.deepEqual(M.validateRecord(r), [], r.metric);
  const by = Object.fromEntries(recs.map((r) => [r.metric, r]));
  assert.deepEqual([by.first.start, by.first.end, by.next.start, by.next.end], [1, 5, 6, 10]);
  assert.deepEqual(recs.map((r) => r.ms), [812.3, 2100.5, 1500, 12.3, 140, null]);
  assert.deepEqual(recs.map((r) => r.seq), [1, 2, 3, 4, 5, 6]);
  assert.ok(recs.every((r) => r.rep === 2 && r.ok && r.basis === "bench-performance-now" && r.runId === "0123456789abcdef"));
  assert.equal(by.first.cacheUsed, false);
  assert.equal(by.first.cacheHit, false);
  assert.equal(by.reopen.counts.conversions, 0);
  assert.equal(by.reopen.counts.documentRequests, 0);
  assert.deepEqual(by.download.bytes, { app: 61234, extra: 4000000, model: 0, total: 4061234 });
  assert.deepEqual(by.transfer.transfer, { sizeShownBeforeDownload: true, connectionNoticeShown: true,
    autoModelDownloads: 0 });
  for (const k of ["envId", "device", "os", "browser", "displayMode", "servedFrom", "connection"]) {
    assert.ok(by.first.env[k], k);
  }
  assert.equal(by.first.build.commit, "a24a44c");
  assert.equal(by.first.build.engineVersion, "2.100.1");
  // 실패 시점: ms null + ok false + 오류 코드 / 저장본 해시가 다르면 reopen이 wrong_save
  const f = M.runRecords(ctx(), runInput({ nextSegmentMs: null, errors: { next_segment: "Parse failed!" },
    reopenHash: "c".repeat(64) }));
  const fb = Object.fromEntries(f.map((r) => [r.metric, r]));
  assert.deepEqual([fb.next.ms, fb.next.ok, fb.next.error], [null, false, "parse_failed_"]);
  assert.deepEqual([fb.reopen.ok, fb.reopen.error], [false, "wrong_save"]);
  for (const r of f) assert.deepEqual(M.validateRecord(r), [], r.metric);
});

test("mock: T38 K6 fp32-webgpu run adds a webgpu record (ran only when really run on WebGPU)", () => {
  const p = plan({ path: "fp32-webgpu" });
  const c = ctx(p, { backend: "webgpu", build: { commit: "a24a44c", engineVersion: "2.100.1", ortVersion: "1.30.0",
    modelSha256: PATHS["fp32-webgpu"].modelSha256, parserVersion: null } });
  const recs = M.runRecords(c, runInput({ webgpu: { available: true, adapter: "apple metal-3", fallback: false,
    modelLoaded: true, ran: true, outputOk: true } }));
  const w = recs.at(-1);
  assert.equal(w.metric, "webgpu");
  assert.deepEqual(w.webgpu, { available: true, adapter: "apple metal-3", fallback: false, modelLoaded: true, ran: true,
    outputOk: true });
  assert.deepEqual(M.validateRecord(w), []);
  const no = M.runRecords(c, runInput({ webgpu: { available: false, adapter: null, fallback: null, modelLoaded: false,
    ran: false, outputOk: false, reason: "webgpu_unavailable" } })).at(-1);
  assert.deepEqual([no.ok, no.error], [false, "webgpu_unavailable"]);
  const ok = { backend: "webgpu", inference: { runs: 5, outputSha256: H64 }, blocks: [{}] };
  assert.equal(M.webgpuRan(ok), true);
  assert.equal(M.webgpuRan({ ...ok, backend: "wasm" }), false);
  assert.equal(M.webgpuRan({ ...ok, error: { code: "x" } }), false);
  assert.equal(M.webgpuRan({ ...ok, inference: { runs: 0, outputSha256: H64 } }), false);
  assert.equal(M.webgpuRan({ ...ok, blocks: [] }), false);
  assert.equal(M.webgpuRan(null), false);
});

test("mock: T38 C1 records carrying block text, file names, PDF bytes or unknown keys are rejected", () => {
  const base = M.runRecords(ctx(), runInput())[1];
  const bad = [
    { ...base, blocks: [{ text: "본문" }] },
    { ...base, fileName: "secret.pdf" },
    { ...base, pdf: "JVBERi0xLjQ=" },
    { ...base, counts: { ...base.counts, firstText: 1 } },
    { ...base, blocksSha256: "본문 문단 그대로" },
    { ...base, env: { ...base.env, device: "x".repeat(61) } },
    { ...base, env: { ...base.env, userAgent: UA_IPHONE } },
    { ...base, doc: "sample-11p.pdf" },
    { ...base, doc: "../samples/sample-11p" },
    { ...base, ms: "2100" },
    { ...base, error: "문단 텍스트가 들어간 오류 문구" },
    { ...base, build: { ...base.build, commit: null } },
  ];
  for (const r of bad) {
    assert.ok(M.validateRecord(r).length > 0, JSON.stringify(r).slice(0, 80));
    assert.throws(() => M.sanitizeRecord(r), /record_rejected/);
  }
  assert.deepEqual(M.sanitizeRecord(base), base);
  assert.equal(M.normCode("Model page failed: 3"), "model_page_failed__3");
  assert.equal(M.normCode("3d"), "other_error");
  assert.equal(M.normCode(null), null);
});

test("mock: T38 C4 sustained per-conversion and summary records (growth, memory, battery, interruptions)", () => {
  const c = ctx(plan({ path: "int8-cpu" }), { backend: "wasm" });
  const one = M.sustainedRecord(c, { rep: 7, seg: [6, 10], ms: 1234.56, ok: true, error: null, hash: H64,
    counts: { blocks: 3, paragraphs: 2, figures: 0, captions: 0 } });
  assert.deepEqual(M.validateRecord(one), []);
  assert.deepEqual([one.metric, one.rep, one.start, one.end, one.ms, one.cacheUsed, one.cacheHit, one.counts.conversions],
    ["sustained", 7, 6, 10, 1234.6, false, false, 1]);
  const s = M.sustainedSummaryRecord(c, {
    beforeMs: [100, 110, 90, 100, 105], afterMs: [120, 130, 125, 140, 118],
    conversionMs: Array.from({ length: 31 }, (_, i) => 100 + i), loopConversions: 31, crashes: 0, wrongSaves: 0,
    hiddenInterruptions: 1, hiddenRecoveries: 1, overloadInterruptions: 1, overloadRecoveries: 1, elapsedMs: 301000,
    maxMemoryBytes: 512e6, batteryStart: 0.9, batteryEnd: 0.85, unexpectedReloads: 0,
  });
  assert.deepEqual(M.validateRecord(s), []);
  assert.equal(s.metric, "sustained-summary");
  assert.deepEqual(s.sustained, { runs: 31, crashes: 0, reloads: 0, wrongSaves: 0, beforeMedianMs: 100,
    afterMedianMs: 125, increasePct: 25, elapsedS: 301, maxMemoryBytes: 512000000, batteryDelta: -0.05,
    thermal: "unmeasured", hiddenStopped: true, hiddenRecovered: true, overloadStopped: true,
    overloadRecovered: true });
  assert.equal(s.ms, 115);
  const aborted = M.sustainedSummaryRecord(c, { unexpectedReloads: 1, error: "unexpected_reload" });
  assert.deepEqual(M.validateRecord(aborted), []);
  assert.deepEqual([aborted.ok, aborted.error, aborted.sustained.reloads, aborted.sustained.increasePct,
    aborted.sustained.maxMemoryBytes, aborted.sustained.hiddenStopped], [false, "unexpected_reload", 1, null, null,
    null]);
});

test("mock: T38 C8 sustained records carry PRD3 §8.2 transfer bytes (app + extra + model, null when unknown)", () => {
  // SW 통계 차이 → 전송량. 구성은 runRecords(transfer)와 같다: app + assets(extra) + model. document·api는 넣지 않는다.
  const d = M.statsDelta({ network: { app: { requests: 1, bytes: 100 }, assets: { requests: 2, bytes: 1000 } } },
    { network: { app: { requests: 2, bytes: 350 }, assets: { requests: 2, bytes: 1000 },
      model: { requests: 1, bytes: 7000 }, document: { requests: 1, bytes: 99999 } } });
  assert.deepEqual(M.bytesFromDelta(d), { app: 250, extra: 0, model: 7000, total: 7250 });
  // 통계가 초기화돼 차이가 음수면 그 칸과 합계는 null(0으로 꾸미지 않는다)
  assert.deepEqual(M.bytesFromDelta({ app: { bytes: -5 }, assets: { bytes: 0 }, model: { bytes: 0 } }),
    { app: null, extra: 0, model: 0, total: null });
  assert.deepEqual(M.bytesFromDelta(null), { app: null, extra: null, model: null, total: null });
  const c = ctx(plan({ path: "int8-cpu" }));
  const one = M.sustainedRecord(c, { rep: 3, seg: [1, 5], ms: 900, ok: true, error: null, hash: H64,
    counts: { blocks: 3, paragraphs: 2, figures: 0, captions: 0 }, bytes: M.bytesFromDelta(d) });
  assert.deepEqual(M.validateRecord(one), []);
  assert.deepEqual(one.bytes, { app: 250, extra: 0, model: 7000, total: 7250 });
  // 실패 변환 기록도 전송량을 갖는다(0 바이트도 값)
  const failed = M.sustainedRecord(c, { rep: 4, seg: [6, 10], ms: null, ok: false, error: "cache_put_failed",
    bytes: { app: 0, extra: 0, model: 0, total: 0 } });
  assert.deepEqual(M.validateRecord(failed), []);
  assert.equal(failed.bytes.total, 0);
  const s = M.sustainedSummaryRecord(c, { loopConversions: 30, elapsedMs: 300000, bytes: { app: 0, extra: 5_498_329,
    model: 0, total: 5_498_329 } });
  assert.deepEqual(M.validateRecord(s), []);
  assert.equal(s.bytes.total, 5_498_329);
  const aborted = M.sustainedSummaryRecord(c, { unexpectedReloads: 1, error: "unexpected_reload",
    bytes: { app: 61234, extra: 0, model: 0, total: 61234 } });
  assert.deepEqual(M.validateRecord(aborted), []);
  assert.equal(aborted.bytes.total, 61234);
  // bytes를 주지 않으면 null로 남아 집계에서 누락으로 잡힌다(조용히 0이 되지 않음)
  assert.equal(M.sustainedRecord(c, { rep: 1, seg: [1, 5], ms: 1, ok: true }).bytes, null);
});

test("mock: T38 C8 aggregate §8.2 transfer missing 0 for a sustained-only run (skip if backend venv is missing)", (t) => {
  // 라운드 2 C8: 지속 실행 기록(sustained·sustained-summary)은 같은 runId의 transfer/download 기록이 없어 누락됐다.
  // 페이지가 쓰는 기록 생성 함수로 지속 실행 하나를 흉내 내 aggregate.py에 넣고, 전송량 누락 0·출처 own을 확인한다.
  const ROOT = path.resolve(WEB, "..", "..", "..");
  const py = path.join(ROOT, "backend", ".venv", "bin", "python");
  if (!fs.existsSync(py)) {
    t.skip("backend/.venv/bin/python 없음");
    return;
  }
  const c = ctx(plan({ planId: "feedfacecafebeef", path: "nomodel" }));
  const zero = { app: 0, extra: 0, model: 0, total: 0 };
  const recs = [];
  for (let i = 1; i <= 42; i++) {
    recs.push(M.sustainedRecord(c, { rep: i, seg: M.sustainedSegment(i), ms: 30 + i, ok: true, error: null,
      hash: H64, counts: { blocks: 3, paragraphs: 2, figures: 0, captions: 0 }, bytes: zero }));
  }
  recs.push(M.sustainedSummaryRecord(c, { loopConversions: 32, elapsedMs: 300500, beforeMs: [30, 31, 32, 33, 34],
    afterMs: [31, 32, 33, 34, 35], conversionMs: [30, 31], bytes: { app: 0, extra: 5_498_329, model: 0,
      total: 5_498_329 } }));
  // 반례: 같은 기록에서 bytes를 빼면(라운드 2 원자료 모양) 누락으로 잡혀야 한다
  const c2 = ctx(plan({ planId: "0badc0de0badc0de", path: "nomodel" }), {
    env: M.envRecord({ ua: UA_MAC_SAFARI, standalone: false, envId: null, device: "mac", servedFrom: "wsl2",
      connection: "wifi", tunnel: true, isolated: true, cores: 8, memoryGb: null, battery: null }) });
  const old = [M.sustainedRecord(c2, { rep: 1, seg: [1, 5], ms: 30, ok: true, error: null, hash: H64 }),
    M.sustainedSummaryRecord(c2, { loopConversions: 30, elapsedMs: 300000 })];
  const dir = fs.mkdtempSync(path.join(fs.realpathSync(os.tmpdir()), "t38-c8-"));
  try {
    fs.writeFileSync(path.join(dir, "wsl2-chrome.jsonl"), recs.map((r) => JSON.stringify(r)).join("\n") + "\n");
    fs.writeFileSync(path.join(dir, "mac-safari.jsonl"), old.map((r) => JSON.stringify(r)).join("\n") + "\n");
    const out = spawnSync(py, ["-I", "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import aggregate; "
      + "from pathlib import Path; a = aggregate.aggregate(Path(sys.argv[2])); "
      + "print(json.dumps({'rejected': a['rejectedLines'], 'env': [{'envId': e['envId'], 'records': e['records'], "
      + "'missing': e['missing']['전송량'], 'link': e['bytesLink']} for e in a['environments']]}))",
    path.join(ROOT, "bench", "r3"), dir], { encoding: "utf8" });
    assert.equal(out.status, 0, out.stderr);
    const a = JSON.parse(out.stdout);
    assert.equal(a.rejected, 0);
    const byEnv = Object.fromEntries(a.env.map((e) => [e.envId, e]));
    assert.deepEqual([byEnv["wsl2-chrome"].records, byEnv["wsl2-chrome"].missing], [43, 0]);
    assert.deepEqual(byEnv["wsl2-chrome"].link, { own: 43, rep: 0, run: 0, missing: 0 });
    assert.deepEqual([byEnv["mac-safari"].missing, byEnv["mac-safari"].link.missing], [2, 2]);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("mock: T38 blocks hash input is order-sensitive and covers text without sending it", () => {
  const a = [{ blockId: "p1-b1", kind: "paragraph", page: 1, text: "가" }, { blockId: "p1-b2", kind: "heading", page: 1,
    text: "나" }];
  assert.notEqual(M.blocksCanonical(a), M.blocksCanonical([a[1], a[0]]));
  assert.notEqual(M.blocksCanonical(a), M.blocksCanonical([{ ...a[0], text: "다" }, a[1]]));
  assert.deepEqual(M.blockCounts([{ kind: "paragraph" }, { kind: "figure" }, { kind: "caption" }, { kind: "heading" }]),
    { blocks: 4, paragraphs: 1, figures: 1, captions: 1 });
});

test("mock: T38 C1 allowlist copy equals serve.py RESULT_SCHEMA (skip if backend venv is missing)", (t) => {
  const ROOT = path.resolve(WEB, "..", "..", "..");
  const py = path.join(ROOT, "backend", ".venv", "bin", "python");
  if (!fs.existsSync(py)) {
    t.skip("backend/.venv/bin/python 없음");
    return;
  }
  const out = spawnSync(py, ["-I", "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import serve; "
    + "print(json.dumps({'v': serve.SCHEMA_VERSION, 'f': serve.schema_description()}))", path.join(ROOT, "bench", "r3")],
  { encoding: "utf8" });
  assert.equal(out.status, 0, out.stderr);
  const server = JSON.parse(out.stdout);
  assert.equal(server.v, M.SCHEMA_VERSION);
  assert.deepEqual(JSON.parse(JSON.stringify(M.RESULT_SPEC)), server.f);
  // 서버 표로도 같은 기록이 통과한다
  for (const r of M.runRecords(ctx(), runInput())) assert.deepEqual(M.validateRecord(r, server.f), [], r.metric);
});

// ---------------------------------------------------------------- 벤치 전용 SW(가짜 Cache Storage·fetch)
function fakeCaches() {
  const stores = new Map();
  const keyOf = (k) => (typeof k === "string" ? k : k.url).replace(/^https?:\/\/[^/]+/, "");
  const strip = (k) => keyOf(k).split("?")[0];
  return {
    stores,
    async open(name) {
      if (!stores.has(name)) stores.set(name, new Map());
      const m = stores.get(name);
      return {
        async match(k, opts = {}) {
          const want = opts.ignoreSearch ? strip(k) : keyOf(k);
          for (const [kk, v] of m) {
            if ((opts.ignoreSearch ? kk.split("?")[0] : kk) === want) return v.clone();
          }
          return undefined;
        },
        async put(k, resp) {
          const body = await resp.arrayBuffer();
          m.set(keyOf(k), new Response(body, { status: resp.status, headers: resp.headers }));
        },
      };
    },
    async delete(name) {
      return stores.delete(name);
    },
  };
}

function loadSW(fetchImpl) {
  const caches = fakeCaches();
  const listeners = {};
  const self = { location: { origin: "http://127.0.0.1:8020" }, addEventListener: (t, f) => (listeners[t] = f),
    skipWaiting: () => {}, clients: { claim: async () => {} } };
  const ctx = vm.createContext({ self, caches, fetch: fetchImpl, Response, URL, JSON, Number, Promise, Set });
  vm.runInContext(fs.readFileSync(path.join(WEB, "sw.js"), "utf8"), ctx);
  return { sw: self.__flowbenchSW, caches, listeners };
}

test("mock: T38 C5 SW classify matches measure.js classifyPath", () => {
  const { sw } = loadSW(async () => new Response(""));
  const o = "http://127.0.0.1:8020";
  for (const p of ["/measure.html", "/bench.js", "/vendor/a.wasm", "/models/m.onnx", "/samples/x.pdf", "/extra/y.pdf",
    "/api/results"]) {
    assert.equal(sw.classify(o + p, o), M.classifyPath(p), p);
  }
  assert.equal(sw.classify("https://example.com/x", o), "external");
  assert.deepEqual([...sw.CATEGORIES], M.CATEGORIES);
  assert.equal(sw.CACHE_ASSETS, M.CACHE_ASSETS);
  assert.equal(sw.CACHE_META, M.CACHE_META);
  assert.equal(sw.STATS_KEY, M.SW_STATS_KEY);
});

test("mock: T38 C5 SW stores app/assets/model once (second load from store), passes documents and api", async () => {
  const calls = [];
  const fetchImpl = async (req) => {
    calls.push(new URL(req.url).pathname);
    return new Response(new Uint8Array(100), { status: 200, headers: { "content-length": "40" } }); // 압축 전송 40 B
  };
  const { sw, caches } = loadSW(fetchImpl);
  const o = "http://127.0.0.1:8020";
  const req = (p, mode = "cors") => ({ url: o + p, mode, method: "GET" });
  for (const p of ["/vendor/docling.rs-wasm/docling_wasm_bg.wasm", "/models/layout_heron_int8.onnx", "/bench.js"]) {
    const r1 = await sw.handle(req(p), o);
    assert.equal((await r1.arrayBuffer()).byteLength, 100);
    await sw.handle(req(p), o);
  }
  await sw.handle(req("/measure.html?path=nomodel", "navigate"), o);
  await sw.handle(req("/measure.html?path=int8-cpu", "navigate"), o); // 같은 페이지(검색어 무시)
  await sw.handle(req("/samples/sample-11p.pdf"), o);
  await sw.handle(req("/samples/sample-11p.pdf"), o);
  assert.deepEqual(calls, ["/vendor/docling.rs-wasm/docling_wasm_bg.wasm", "/models/layout_heron_int8.onnx",
    "/bench.js", "/measure.html", "/samples/sample-11p.pdf", "/samples/sample-11p.pdf"]);
  const stats = await (await (await caches.open(M.CACHE_META)).match(M.SW_STATS_KEY)).json();
  assert.deepEqual(stats.network.assets, { requests: 1, bytes: 40 });
  assert.deepEqual(stats.network.model, { requests: 1, bytes: 40 });
  assert.deepEqual(stats.network.app, { requests: 2, bytes: 80 });
  assert.deepEqual(stats.network.document, { requests: 2, bytes: 80 });
  assert.equal(stats.stored.assets.requests, 1);
  assert.equal(stats.stored.app.requests, 2);
  assert.ok(!caches.stores.get(M.CACHE_ASSETS).has("/samples/sample-11p.pdf"), "documents are not stored");
  // 저장소를 비우면 다시 네트워크(다음 회차의 최초 다운로드)
  await caches.delete(M.CACHE_ASSETS);
  await sw.handle(req("/vendor/docling.rs-wasm/docling_wasm_bg.wasm"), o);
  assert.equal(calls.at(-1), "/vendor/docling.rs-wasm/docling_wasm_bg.wasm");
});

test("mock: T38 SW does not store error responses and ignores non-GET", async () => {
  const { sw, caches, listeners } = loadSW(async () => new Response("no", { status: 404 }));
  const o = "http://127.0.0.1:8020";
  const r = await sw.handle({ url: `${o}/models/missing.onnx`, mode: "cors", method: "GET" }, o);
  assert.equal(r.status, 404);
  assert.equal(await (await caches.open(M.CACHE_ASSETS)).match(`${o}/models/missing.onnx`), undefined);
  let responded = false;
  listeners.fetch({ request: { url: `${o}/api/results`, method: "POST" }, respondWith: () => (responded = true) });
  listeners.fetch({ request: { url: `${o}/vendor/x`, method: "HEAD" }, respondWith: () => (responded = true) });
  assert.equal(responded, false);
});

test("mock: T38 SW cache.put failure (quota) -> 507 with its own code, counted apart from fetch failures", async () => {
  const fetchImpl = async () => new Response(new Uint8Array(10), { status: 200, headers: { "content-length": "10" } });
  const { sw, caches } = loadSW(fetchImpl);
  const o = "http://127.0.0.1:8020";
  const realOpen = caches.open.bind(caches);
  caches.open = async (name) => {
    const c = await realOpen(name);
    if (name !== M.CACHE_ASSETS) return c;
    return { ...c, put: async () => {
      throw Object.assign(new Error("quota"), { name: "QuotaExceededError" });
    } };
  };
  const r = await sw.handle({ url: `${o}/models/layout_heron_int8.onnx`, mode: "cors", method: "GET" }, o);
  assert.equal(r.status, 507);
  assert.equal(r.headers.get(M.STORE_ERROR_HEADER), "cache_put_quota_exceeded");
  assert.equal(sw.STORE_ERROR_HEADER, M.STORE_ERROR_HEADER);
  assert.deepEqual([...sw.STORE_ERROR_CODES], [...M.STORE_ERROR_CODES]);
  const stats = await (await (await realOpen(M.CACHE_META)).match(M.SW_STATS_KEY)).json();
  assert.equal(stats.storeFailures.cache_put_quota_exceeded, 1);
  assert.equal(stats.storeFailures.cache_put_failed, 0);
  assert.deepEqual(stats.network.model, { requests: 1, bytes: 10 });
  assert.equal(M.storeFailureCode(sw.emptyStats(), stats), "cache_put_quota_exceeded");
  // 다른 예외는 cache_put_failed
  caches.open = async (name) => {
    const c = await realOpen(name);
    return name !== M.CACHE_ASSETS ? c : { ...c, put: async () => { throw new TypeError("x"); } };
  };
  const r2 = await sw.handle({ url: `${o}/vendor/a.wasm`, mode: "cors", method: "GET" }, o);
  assert.equal(r2.headers.get(M.STORE_ERROR_HEADER), "cache_put_failed");
});

test("mock: T38 standalone meta is bench-only (start_url measure.html, display standalone)", () => {
  const m = JSON.parse(fs.readFileSync(path.join(WEB, "bench-manifest.json"), "utf8"));
  assert.equal(m.display, "standalone");
  assert.equal(m.start_url, "./measure.html");
  assert.equal(m.scope, "./");
  const html = fs.readFileSync(path.join(WEB, "measure.html"), "utf8");
  assert.match(html, /rel="manifest" href="\.\/bench-manifest\.json"/);
  assert.doesNotMatch(html, /manifest\.webmanifest/); // 제품 매니페스트(frontend/public) 참조 없음
  assert.match(html, /src="\.\/measure-page\.js"/);
  // 외부 주소 0
  for (const f of ["measure.html", "measure-page.js", "measure.js", "sw.js", "bench-manifest.json"]) {
    assert.doesNotMatch(fs.readFileSync(path.join(WEB, f), "utf8"), /https?:\/\/(?!127\.0\.0\.1|[^/]*trycloudflare)/,
      f);
  }
});
