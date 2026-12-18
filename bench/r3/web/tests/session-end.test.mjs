// T38 측정 모드 '회차 종료' 기록 단위 테스트(mock: 가짜 회차 값). 인수 증거 아님.
// 지시서 G4·G5: 15분 규칙으로 회차를 끝내면 진행 중 반복의 끝난 시점은 그대로, 끝나지 않은 시점과 남은 계획 반복은
// ok:false + session_timeout(터널 끊김은 tunnel_lost)으로 남고, 지속 실행은 요약 한 건에 그 코드가 붙는다.
// 실행: node --test bench/r3/web/tests/session-end.test.mjs
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import * as M from "../measure.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const R3 = path.resolve(here, "..", "..");
const PY = path.join(R3, "..", "..", "backend", ".venv", "bin", "python");
const UA_IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
  + "Version/26.1 Mobile/15E148 Safari/604.1";
const H64 = "a".repeat(64);
const RUN_METRICS = ["download", "first", "next", "reopen", "init", "transfer"];

function ctx(planExtra = {}) {
  let n = 0;
  return {
    plan: { planId: "c0ffee00c0ffee00", path: "int8-cpu", doc: "sample-11p", runs: 5, cache: false, relaunch: "manual",
      ...planExtra },
    env: M.envRecord({ ua: UA_IPHONE, standalone: false, envId: null, device: "iPhone 18 Pro Max", servedFrom: "wsl2",
      connection: "wifi", tunnel: true, isolated: true, cores: 6, memoryGb: null, battery: { level: 0.8, charging: false },
      brightness: "50pct", powerSaveOff: true }),
    build: { commit: "905bca5", engineVersion: "2.100.1", ortVersion: "1.30.0", modelSha256: H64, parserVersion: null },
    backend: "wasm",
    seq: () => ++n,
    at: () => "2026-12-18T01:02:03.456Z",
  };
}

const view = (recs) => recs.map((r) => [r.rep, r.metric, r.ok, r.error, r.ms]);
const timeout = (rep, metrics) => metrics.map((m) => [rep, m, false, "session_timeout", null]);

test("mock: T38 G4 session end before a run starts: that run and the remaining planned runs are session_timeout", () => {
  const recs = M.sessionEndRecords(ctx(), { runIndex: 4, current: null, reason: "session_timeout" });
  assert.deepEqual(view(recs), [...timeout(4, RUN_METRICS), ...timeout(5, RUN_METRICS)]);
  for (const r of recs) assert.deepEqual(M.validateRecord(r), [], `${r.rep} ${r.metric}`);
  assert.deepEqual(recs.map((r) => r.seq), recs.map((_, i) => i + 1));
});

test("mock: T38 G4 session end in phase A keeps finished points, times out the rest of that run and later runs", () => {
  const current = { runIndex: 3, errors: {}, assetDownloadMs: 812.3, firstParagraphMs: 2100.5, firstHash: H64,
    firstCounts: { blocks: 4, paragraphs: 3, figures: 0, captions: 0 }, firstConversions: 1, firstDocumentRequests: 0,
    firstCacheHit: false, appBytes: 100, extraBytes: 2000, modelBytes: 30000 };
  const recs = M.sessionEndRecords(ctx(), { runIndex: 3, current, reason: "session_timeout" });
  assert.deepEqual(view(recs), [
    [3, "download", true, null, 812.3], [3, "first", true, null, 2100.5],
    ...timeout(3, ["next", "reopen", "init", "transfer"]),
    ...timeout(4, RUN_METRICS), ...timeout(5, RUN_METRICS),
  ]);
  // 끝난 시점의 값(해시·건수·바이트)은 runRecords 그대로
  assert.equal(recs[1].blocksSha256, H64);
  assert.equal(recs[0].bytes.total, 32100);
  for (const r of recs) assert.deepEqual(M.validateRecord(r), [], `${r.rep} ${r.metric}`);
});

test("mock: T38 G4 session end in phase B: A results (incl. transfer) kept, reopen/init timed out; real errors kept", () => {
  const current = { runIndex: 5, errors: { next_segment: "convert_failed" }, aDone: true, assetDownloadMs: 800,
    firstParagraphMs: 2000, appBytes: 1, extraBytes: 2, modelBytes: 3, sizeShown: true, connectionNoticeShown: true,
    modelRequestsBeforeStart: 0, reopenMs: 12 };
  const recs = M.sessionEndRecords(ctx(), { runIndex: 5, current, reason: "tunnel_lost" });
  assert.deepEqual(view(recs), [
    [5, "download", true, null, 800], [5, "first", true, null, 2000], [5, "next", false, "convert_failed", null],
    [5, "reopen", true, null, 12], [5, "init", false, "tunnel_lost", null], [5, "transfer", true, null, null],
  ]);
  for (const r of recs) assert.deepEqual(M.validateRecord(r), [], r.metric);
});

test("mock: T38 G4 fp32-webgpu session end: webgpu point kept only when measured", () => {
  const c = ctx({ path: "fp32-webgpu", runs: 1 });
  const w = { available: true, adapter: "apple metal-3", fallback: false, modelLoaded: true, ran: true, outputOk: true };
  const kept = M.sessionEndRecords(c, { runIndex: 1, current: { runIndex: 1, errors: {}, webgpu: w },
    reason: "session_timeout" });
  assert.deepEqual(kept.find((r) => r.metric === "webgpu").ok, true);
  const cut = M.sessionEndRecords(c, { runIndex: 1, current: { runIndex: 1, errors: {} }, reason: "session_timeout" });
  assert.deepEqual(view(cut.filter((r) => r.metric === "webgpu")), timeout(1, ["webgpu"]));
  assert.throws(() => M.sessionEndRecords(c, { runIndex: 1, reason: "other" }), /reason/);
});

test("mock: T38 G4 session end after the last planned run sends nothing more", () => {
  assert.deepEqual(M.sessionEndRecords(ctx({ runs: 5 }), { runIndex: 6, current: null, reason: "session_timeout" }), []);
});

test("mock: T38 G4 sustained session end -> one summary record with the code and the values so far", () => {
  const rec = M.sessionEndSummaryRecord(ctx({ scenario: "sustained" }), { loopConversions: 12, elapsedMs: 123456,
    beforeMs: [30, 31, 32, 33, 34], conversionMs: [30, 40], hiddenInterruptions: 1, hiddenRecoveries: 1,
    bytes: { app: 1, extra: 2, model: 3, total: 6 } }, "session_timeout");
  assert.equal(rec.metric, "sustained-summary");
  assert.deepEqual([rec.ok, rec.error, rec.sustained.runs, rec.sustained.elapsedS, rec.bytes.total],
    [false, "session_timeout", 12, 123.5, 6]);
  assert.deepEqual(M.validateRecord(rec), []);
  assert.throws(() => M.sessionEndSummaryRecord(ctx(), {}, "user_cancel"), /reason/);
});

test("mock: T38 G4 aggregate counts session-end records as failures, not n, and the summary as a failed run "
  + "(skip if backend venv is missing)", (t) => {
  if (!fs.existsSync(PY)) {
    t.skip("backend/.venv/bin/python 없음");
    return;
  }
  const c = ctx({ runs: 2 });
  const recs = [
    ...M.sessionEndRecords(c, { runIndex: 1, current: { runIndex: 1, errors: {}, assetDownloadMs: 900,
      firstParagraphMs: 2000, appBytes: 1, extraBytes: 2, modelBytes: 3 }, reason: "session_timeout" }),
    M.sessionEndSummaryRecord(c, { loopConversions: 3, elapsedMs: 60000 }, "session_timeout"),
  ];
  const dir = fs.mkdtempSync(path.join(fs.realpathSync(os.tmpdir()), "t38-end-"));
  try {
    fs.writeFileSync(path.join(dir, "iphone-safari.jsonl"), recs.map((r) => JSON.stringify(r)).join("\n") + "\n");
    const out = spawnSync(PY, ["-I", "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import aggregate; "
      + "from pathlib import Path; a = aggregate.aggregate(Path(sys.argv[2])); "
      + "rows = [r for r in a['timing'] if not r['placeholder'] and r['envId'] == 'iphone-safari']; "
      + "sus = [r for r in a['sustained'] if not r['placeholder'] and r['envId'] == 'iphone-safari']; "
      + "print(json.dumps({'rejected': a['rejectedLines'], 'rows': [[r['metric'], r['n'], r['failures'], r['errors']] "
      + "for r in rows], 'sus': [[r['verdict'], r['error']] for r in sus]}))", R3, dir], { encoding: "utf8" });
    assert.equal(out.status, 0, out.stderr);
    const a = JSON.parse(out.stdout);
    assert.equal(a.rejected, 0);
    const byMetric = Object.fromEntries(a.rows.map(([m, n, f, e]) => [m, { n, f, e }]));
    assert.deepEqual(byMetric.first, { n: 1, f: 1, e: ["session_timeout"] });
    assert.deepEqual(byMetric.next, { n: 0, f: 2, e: ["session_timeout"] });
    assert.deepEqual(byMetric.reopen, { n: 0, f: 2, e: ["session_timeout"] });
    assert.equal(a.sus.length, 1);
    assert.equal(a.sus[0][1], "session_timeout");
    assert.notEqual(a.sus[0][0], "충족");
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});
