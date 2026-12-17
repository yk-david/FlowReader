"""T38 결과 수집·집계·Railway 측정 도구 단위 테스트(M). 실제 Railway·브라우저 호출 0.

- serve.py: 허용 키 검사(C1·C8), POST /api/results(127.0.0.1 임시 포트, 같은 프로세스), 저장 파일 내용.
- aggregate.py: 같은 원자료 → 같은 출력(C6), 중앙값·최댓값·목표 대조·미달·표본 부족·기기/Railway 비.
- railway_measure.py: 호출 수 상한(DEC-331, C7), 비밀번호 감싸개(C9), 사본·documentId 정규화·C6a 비교(DEC-274).
"""

import hashlib
import http.client
import json
import threading

import pytest

import aggregate
import railway_measure as rm
import serve
from server_baseline import blocks_sha256


def rec(**kw):
    base = {
        "schema": "t38-v1", "runId": "run-1", "seq": 0, "at": "2026-12-17T01:02:03Z",
        "env": {"envId": "wsl2-chrome", "device": "WSL2 PC", "os": "Linux 6.18", "browser": "Chrome",
                "browserVersion": "143.0.1", "displayMode": "browser", "servedFrom": "wsl2",
                "connection": "wired", "tunnel": False},
        "build": {"commit": "a24a44c", "engineVersion": "docling.rs-wasm 2.100.1"},
        "path": "nomodel", "doc": "sample-11p", "start": 1, "end": 5, "metric": "first", "rep": 1,
        "ms": 1000.0, "ok": True, "basis": "bench-performance-now", "cacheHit": False,
        "bytes": {"total": 10}, "counts": {"blocks": 39, "conversions": 1},
    }
    for k, v in kw.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            base[k] = {**base[k], **v}
        else:
            base[k] = v
    return base


# ---------- serve.py 허용 키 ----------

def test_t38_c1_mock_valid_record_passes_and_is_normalized():
    out = serve.validate_result(rec())
    assert out["env"]["envId"] == "wsl2-chrome" and out["ms"] == 1000.0
    assert serve.canonical_line(out) == serve.canonical_line(serve.validate_result(json.loads(serve.canonical_line(out))))


@pytest.mark.parametrize("bad, code, key", [
    (rec(text="본문 문단"), "key_not_allowed", "text"),
    (rec(env={"userAgent": "x"}), "key_not_allowed", "env.userAgent"),
    (rec(counts={"blockText": 1}), "key_not_allowed", "counts.blockText"),
    (rec(doc="sample-11p.pdf"), "value_not_allowed", "doc"),  # 파일명 불가
    (rec(doc="My Paper"), "value_not_allowed", "doc"),
    (rec(env={"device": "이 문단은 본문에서 복사한 긴 문장입니다 " * 3}), "value_not_allowed", "env.device"),
    (rec(env={"device": "a" * 61}), "value_not_allowed", "env.device"),
    (rec(env={"device": "paper.PDF"}), "value_not_allowed", "env.device"),  # 어느 문자열이든 .pdf로 끝나면 거절
    (rec(blocksSha256="%PDF-1.4 binary"), "value_not_allowed", "blocksSha256"),
    (rec(error="Error: something happened"), "value_not_allowed", "error"),
    (rec(ms=-1), "value_not_allowed", "ms"),
    (rec(ms=True), "value_not_allowed", "ms"),
    (rec(start=5, end=1), "value_not_allowed", "end"),
    (rec(path="other"), "value_not_allowed", "path"),
    (rec(evidencePath="docs/evidence/T38/../../etc"), "value_not_allowed", "evidencePath"),
    (rec(schema="t37"), "value_not_allowed", "schema"),
    ({k: v for k, v in rec().items() if k != "env"}, "missing_key", "env"),
    (rec(build={"commit": None}), "value_not_allowed", "build.commit"),
    ([1, 2], "invalid_json", ""),
])
def test_t38_c1_mock_rejects_keys_and_values_outside_allowlist(bad, code, key):
    with pytest.raises(serve.ResultRejected) as ei:
        serve.validate_result(bad)
    assert (ei.value.code, ei.value.key) == (code, key)


def test_t38_c1_mock_schema_description_lists_every_allowed_key():
    d = serve.schema_description()
    assert set(d) == set(serve.RESULT_SCHEMA)
    assert set(d["env"]["fields"]) == set(serve.RESULT_SCHEMA["env"]["fields"])
    assert d["path"]["values"] == ["nomodel", "int8-cpu", "fp32-webgpu", "railway"]
    json.dumps(d)  # JSON으로 낼 수 있음


@pytest.fixture
def server(tmp_path):
    store = serve.ResultStore(tmp_path / "raw", limit=3)
    srv = serve.ThreadingHTTPServer(("127.0.0.1", 0), serve.make_handler(serve.default_mounts(), True, False, store))
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    yield srv.server_address[1], tmp_path / "raw"
    srv.shutdown()
    srv.server_close()


def post(port, body: bytes, path="/api/results"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("POST", path, body=body, headers={"Content-Type": "application/json"})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, json.loads(data) if data else None


def test_t38_c1_mock_post_results_stores_only_allowed_keys(server):
    port, raw = server
    st, body = post(port, json.dumps(rec()).encode())
    assert (st, body) == (201, {"ok": True, "stored": "wsl2-chrome.jsonl"})
    st, body = post(port, json.dumps(rec(text="문단 원문", rep=2)).encode())
    assert st == 400 and body == {"error": "key_not_allowed", "key": "text"}  # 값은 되돌려 보내지 않음
    st, _ = post(port, b"{not json")
    assert st == 400
    st, body = post(port, b"x" * (serve.MAX_RESULT_BYTES + 1))
    assert (st, body["error"]) == (413, "too_large")
    st, _ = post(port, json.dumps(rec()).encode(), path="/api/other")
    assert st == 404
    lines = (raw / "wsl2-chrome.jsonl").read_text().splitlines()
    assert len(lines) == 1
    stored = json.loads(lines[0])
    assert stored == serve.validate_result(rec())
    assert "문단" not in lines[0] and ".pdf" not in lines[0]
    # 스키마 조회
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", "/api/results/schema")
    r = c.getresponse()
    body = json.loads(r.read())
    assert r.status == 200 and body["schema"] == "t38-v1" and body["fields"] == serve.schema_description()
    c.close()


def test_t38_c1_mock_post_results_limit_per_process(server):
    port, raw = server
    for i in range(3):
        assert post(port, json.dumps(rec(rep=i)).encode())[0] == 201
    st, body = post(port, json.dumps(rec(rep=9)).encode())
    assert (st, body["error"]) == (429, "too_many_results")
    assert len((raw / "wsl2-chrome.jsonl").read_text().splitlines()) == 3


def test_t38_c9_mock_results_off_by_default_and_models_mount_opt_in():
    h = serve.make_handler(serve.default_mounts(), True, True)  # run_quality.py 방식: 수집 꺼짐
    assert h is not None
    assert ("/models/", serve.HERE / "models") not in serve.default_mounts()
    assert serve.default_mounts(models=True)[0] == ("/models/", serve.HERE / "models")
    assert serve.RESULTS_DIR_DEFAULT == serve.ROOT / "docs" / "evidence" / "T38" / "raw"


# ---------- aggregate.py ----------

def write_raw(dirpath, records):
    dirpath.mkdir(parents=True, exist_ok=True)
    by = {}
    for r in records:
        by.setdefault(r["env"]["envId"], []).append(serve.canonical_line(serve.validate_result(r)))
    for env, lines in by.items():
        (dirpath / f"{env}.jsonl").write_text("\n".join(lines) + "\n")


def sample_records():
    rs = []
    for i, ms in enumerate([5000, 5500, 6200, 4800, 7000]):  # 중앙값 5500 ≤ 6000, 최대 7000 ≤ 15000 → 충족
        rs.append(rec(rep=i, ms=float(ms)))
    for i, ms in enumerate([4000, 4400, 4200, 4100, 4300]):  # Railway 준비됨, 중앙값 4200 → 비 5500/4200=1.31 → 미달
        rs.append(rec(rep=i, ms=float(ms), path="railway", serverState="ready", basis="playwright-ui",
                      env={"servedFrom": "railway"}, build={"engineVersion": "docling-2.157.0"}))
    for i, ms in enumerate([5100, 5200, 5300, 5400, 16000]):  # 다음 구간: 중앙값 5300 > 5000, 최대 16000 → 미달
        rs.append(rec(rep=i, ms=float(ms), metric="next", start=6, end=10))
    for i in range(3):  # int8 3회 → 표본 부족
        rs.append(rec(rep=i, ms=100.0, path="int8-cpu"))
    for i in range(5):  # 재열기: 빠르지만 변환 1회 섞임 → 미달
        rs.append(rec(rep=i, ms=200.0, metric="reopen", counts={"conversions": 1 if i == 0 else 0,
                                                                  "documentRequests": 0}))
    rs.append(rec(rep=9, ms=None, ok=False, error="parse_failed"))
    rs.append(rec(metric="sustained-summary", ms=None, bytes=None, sustained={
        "runs": 30, "crashes": 0, "reloads": 0, "wrongSaves": 0, "beforeMedianMs": 1000.0, "afterMedianMs": 1600.0}))
    rs.append(rec(metric="transfer", ms=None, path="int8-cpu", bytes={"app": 5_000_000, "extra": 80_000_000},
                  transfer={"autoModelDownloads": 0, "sizeShownBeforeDownload": True}))
    rs.append(rec(metric="transfer", ms=None, path="fp32-webgpu", bytes={"app": 5_000_000, "extra": 210_000_000},
                  transfer={"autoModelDownloads": 0, "sizeShownBeforeDownload": True}))
    rs.append(rec(env={"envId": "iphone-safari", "device": "iPhone 18 Pro Max", "os": "iOS 26",
                       "browser": "Safari", "displayMode": "browser"}, ms=3000.0))
    return rs


def row(agg, **kw):
    hits = [r for r in agg["timing"] if all(r[k] == v for k, v in kw.items())]
    assert len(hits) == 1, (kw, hits)
    return hits[0]


def test_t38_c6_mock_aggregate_targets_misses_and_ratios(tmp_path):
    write_raw(tmp_path / "raw", sample_records())
    agg = aggregate.aggregate(tmp_path / "raw")
    first = row(agg, envId="wsl2-chrome", path="nomodel", metric="first")
    assert (first["n"], first["failures"], first["medianMs"], first["maxMs"]) == (5, 1, 5500.0, 7000.0)
    assert first["verdict"] == "충족" and first["errors"] == ["parse_failed"]
    assert (first["railwayMedianMs"], first["ratio"], first["ratioVerdict"]) == (4200.0, 1.31, "미달")
    nxt = row(agg, path="nomodel", metric="next")
    assert (nxt["medianMs"], nxt["maxMs"], nxt["verdict"]) == (5300.0, 16000.0, "미달")
    assert nxt["ratioVerdict"] == "미기록"  # Railway 다음 구간 원자료 없음
    assert row(agg, path="int8-cpu", metric="first")["verdict"] == "표본 부족"
    assert row(agg, path="int8-cpu", metric="first")["ratioVerdict"] == "표본 부족"
    reopen = row(agg, metric="reopen")
    assert (reopen["medianMs"], reopen["conversions"], reopen["verdict"]) == (200.0, 1, "미달")
    rail = row(agg, path="railway", metric="first")
    assert rail["ratio"] is None and rail["verdict"] == "충족"
    assert row(agg, envId="iphone-safari")["verdict"] == "표본 부족"
    s = agg["sustained"][0]
    assert (s["increasePct"], s["verdict"], s["thermal"]) == (60.0, "미달", "unmeasured")
    t = {r["path"]: r["verdict"] for r in agg["transfer"]}
    assert t == {"int8-cpu": "충족", "fp32-webgpu": "미달"}
    envs = {e["envId"]: e for e in agg["environments"]}
    assert envs["wsl2-chrome"]["missing"]["전송량"] == 1  # bytes 없는 기록(지속 실행 요약)이 누락으로 잡힘
    assert envs["iphone-safari"]["missing"]["기기"] == 0
    md = aggregate.render_md(agg)
    assert "미달" in md and "| wsl2-chrome | nomodel | sample-11p | 1–5 | first |" in md


def test_t38_c6_mock_aggregate_is_deterministic_and_skips_rejected_lines(tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw, sample_records())
    with (raw / "wsl2-chrome.jsonl").open("a") as fh:
        fh.write(json.dumps(rec(text="x")) + "\n")
    out1, out2 = tmp_path / "o1", tmp_path / "o2"
    assert aggregate.main(["--raw", str(raw), "--out", str(out1)]) == 0
    assert aggregate.main(["--raw", str(raw), "--out", str(out2)]) == 0
    for name in ("aggregate.json", "aggregate.md"):
        assert (out1 / name).read_bytes() == (out2 / name).read_bytes()
    agg = json.loads((out1 / "aggregate.json").read_text())
    assert agg["rejectedLines"] == 1
    # 입력 순서를 바꿔도(같은 기록 집합) 같은 표
    raw2 = tmp_path / "raw2"
    write_raw(raw2, list(reversed(sample_records())))
    with (raw2 / "wsl2-chrome.jsonl").open("a") as fh:
        fh.write(json.dumps(rec(text="x")) + "\n")
    a2 = aggregate.aggregate(raw2)
    assert a2["timing"] == agg["timing"] and a2["sustained"] == agg["sustained"]


def test_t38_c6_mock_median_even_count_and_empty_raw(tmp_path):
    write_raw(tmp_path / "raw", [rec(rep=i, ms=float(ms)) for i, ms in enumerate([1000, 2000, 3000, 4000, 5000, 9000])])
    r = row(aggregate.aggregate(tmp_path / "raw"), metric="first")
    assert (r["n"], r["medianMs"]) == (6, 3500.0)
    empty = aggregate.aggregate(tmp_path / "none")
    assert empty["records"] == 0 and empty["timing"] == []


# ---------- railway_measure.py ----------

def test_t38_c7_mock_ledger_caps_block_before_request(tmp_path):
    led = rm.Ledger(tmp_path / "ledger.json")
    assert led.caps == {"convert": 100, "upload": 50, "wake": 25}
    for _ in range(25):
        led.reserve("wsl2-chrome", "rep", upload=2, convert=4, wake=1)
    assert led.data["used"] == {"convert": 100, "upload": 50, "wake": 25}
    with pytest.raises(rm.BudgetExceeded):
        led.reserve("wsl2-chrome", "rep", upload=1)
    with pytest.raises(rm.BudgetExceeded):
        led.reserve("wsl2-chrome", "rep", convert=1)
    assert led.data["used"] == {"convert": 100, "upload": 50, "wake": 25}  # 넘는 예약은 하나도 더하지 않음
    led.release("wsl2-chrome", "cache hit", convert=1)
    led.reserve("wsl2-chrome", "rep", convert=1)
    again = rm.Ledger(tmp_path / "ledger.json")  # 파일에 바로 남음(프로세스가 바뀌어도 이어 셈)
    assert again.data["used"] == {"convert": 100, "upload": 50, "wake": 25}
    assert again.remaining("upload") == 0


def test_t38_c7_mock_ledger_partial_overflow_adds_nothing(tmp_path):
    led = rm.Ledger(tmp_path / "l.json")
    led.reserve("x", "a", convert=99, upload=10)
    with pytest.raises(rm.BudgetExceeded):
        led.reserve("x", "b", upload=1, convert=2)
    assert led.data["used"] == {"convert": 99, "upload": 10, "wake": 0}


def test_t38_c2_mock_ready_requires_recent_conversion_after_wake(tmp_path):
    led = rm.Ledger(tmp_path / "l.json")
    assert not led.warm()
    led.touch(wake=True)
    assert led.recently_awake() and not led.warm()  # 깨운 뒤 변환 전 = 변환기 초기화 전
    led.touch(conversion=True)
    assert led.warm()
    assert not led.warm(now=led.data["lastRequestAt"] + rm.AWAKE_WINDOW_S + 1)


def test_t38_c9_mock_secret_never_rendered(tmp_path):
    pw = tmp_path / "pw"
    pw.write_text("s3cr3t-value\n")
    s = rm.read_password(pw)
    assert s.reveal() == "s3cr3t-value"
    assert "s3cr3t" not in repr(s) + str(s) + f"{s}" + f"{s!r}"
    with pytest.raises(TypeError):
        import pickle
        pickle.dumps(s)
    with pytest.raises(SystemExit):
        rm.read_password(tmp_path / "missing")
    src = (rm.HERE / "railway_measure.py").read_text()
    assert "FLOWREADER_PASSWORD" not in src  # 환경 변수·기본값으로 받지 않음, ~/.flowreader_pw만


def test_t38_c9_mock_base_url_required_https_and_loopback_rehearsal(tmp_path, monkeypatch):
    monkeypatch.delenv("FLOWREADER_BASE_URL", raising=False)
    assert rm.main(["run", "--env", "wsl2-chrome", "--state", "ready", "--connection", "wired"]) == 2
    assert rm.main(["c6a", "--base-url", "http://example.com"]) == 2
    raw, led = rm.dirs_for("http://127.0.0.1:8000")
    assert "rehearsal" in str(raw) and "rehearsal" in str(led)
    raw, led = rm.dirs_for("https://x.up.railway.app")
    assert raw == rm.EVID / "raw" and led == rm.EVID / "railway" / "ledger.json"


def test_t38_c2_mock_unique_copy_changes_only_appended_bytes(tmp_path):
    a, b = rm.unique_copy(tmp_path, "r1"), rm.unique_copy(tmp_path, "r2")
    orig = rm.SAMPLE.read_bytes()
    for p in (a, b):
        data = p.read_bytes()
        assert data.startswith(orig) and data[len(orig):].startswith(b"\n% t38 ")
    assert hashlib.sha256(a.read_bytes()).digest() != hashlib.sha256(b.read_bytes()).digest()
    assert rm.SAMPLE.read_bytes() == orig


def test_t38_c6a_mock_normalized_copy_hash_equals_original_hash():
    orig_id, copy_id = "8a2ca2b63c367a1e", "0123456789abcdef"

    def blocks(did):
        return [{"blockId": f"{did}:p1:b0", "kind": "paragraph", "page": 1, "readingOrder": 0, "bbox": [0, 0, 1, 1],
                 "text": f"see {did}:p1:b0"},
                {"blockId": f"{did}:p2:b0", "kind": "figure", "page": 2, "readingOrder": 1, "bbox": [0, 0, 1, 1],
                 "assetId": "fig-p2-0", "captionBlockId": f"{did}:p2:b1"},
                {"blockId": f"{did}:p2:b1", "kind": "caption", "page": 2, "readingOrder": 2, "bbox": [0, 0, 1, 1],
                 "text": "Figure 1", "figureBlockId": f"{did}:p2:b0"}]

    norm = rm.normalize_doc_id(blocks(copy_id), copy_id, orig_id)
    assert norm[0]["text"] == f"see {copy_id}:p1:b0"  # 본문 글자는 바꾸지 않는다
    norm[0]["text"] = f"see {orig_id}:p1:b0"
    assert blocks_sha256(norm) == blocks_sha256(blocks(orig_id))
    assert rm.counts_of(norm) == {"blocks": 3, "paragraphs": 1, "figures": 1, "captions": 1}


def test_t38_c6a_mock_compare_same_different_and_missing():
    baseline = {"engineVersion": "docling-2.157.0", "results": [
        {"file": "sample-11p__1-5.json", "documentId": "d", "blocksSha256": "a" * 64,
         "assets": [{"sha256": "1" * 64}, {"sha256": "2" * 64}]},
        {"file": "sample-11p__6-10.json", "documentId": "d", "blocksSha256": "b" * 64, "assets": []},
        {"file": "sample-11p__11-11.json", "documentId": "d", "blocksSha256": "c" * 64, "assets": []}]}
    same = {"sample-11p__1-5.json": {"blocksSha256": "a" * 64, "assets": ["2" * 64, "1" * 64], "documentId": "d"},
            "sample-11p__6-10.json": {"blocksSha256": "b" * 64, "assets": None, "documentId": "d"},
            "sample-11p__11-11.json": {"blocksSha256": "c" * 64, "assets": [], "documentId": "d"}}
    r = rm.compare_c6a(same, baseline)
    by = {x["file"]: x for x in r["rows"]}
    assert r["same"] is True and by["sample-11p__6-10.json"]["assetsEqual"] is None
    assert by["sample-11p__1-5.json"]["assetsEqual"] is True
    diff = {**same, "sample-11p__11-11.json": {"blocksSha256": "f" * 64, "assets": [], "documentId": "d"}}
    r = rm.compare_c6a(diff, baseline)
    assert r["same"] is False and {x["file"]: x["status"] for x in r["rows"]} == {
        "sample-11p__1-5.json": "same", "sample-11p__6-10.json": "same", "sample-11p__11-11.json": "different"}
    assert rm.compare_c6a({"x.json": {"blocksSha256": "a"}}, baseline)["same"] is False
    assert rm.compare_c6a({}, baseline)["same"] is False


def test_t38_c6a_mock_measured_from_raw_requires_single_hash(tmp_path):
    raw = tmp_path / "raw"
    h1, h2 = "1" * 64, "2" * 64
    common = dict(path="railway", serverState="ready", basis="playwright-ui", env={"servedFrom": "railway"})
    write_raw(raw, [rec(rep=0, blocksSha256=h1, **common), rec(rep=1, blocksSha256=h1, **common),
                    rec(rep=0, metric="next", start=6, end=10, blocksSha256=h1, **common),
                    rec(rep=1, metric="next", start=6, end=10, blocksSha256=h2, **common),
                    rec(rep=2, blocksSha256=h2, cacheHit=True, basis="api-response", path="railway",
                        env={"servedFrom": "railway"})])
    m = rm.measured_from_raw(raw, "d")
    assert m["sample-11p__1-5.json"]["blocksSha256"] == h1  # 캐시 적중 기록은 쓰지 않음
    assert m["sample-11p__6-10.json"]["blocksSha256"].startswith("inconsistent:")


def test_t38_c6a_mock_latest_baseline_missing_returns_none(tmp_path):
    assert rm.latest_baseline(tmp_path / "nope.json") is None
    p = tmp_path / "m.json"
    p.write_text("{}")
    assert rm.latest_baseline(p) == p


def test_t38_c7_mock_seg_error_codes_are_allowed_values():
    assert rm.seg_error(None) == "segment_response_missing"
    assert rm.seg_error({"status": "done"}) is None
    assert rm.seg_error({"status": "failed", "error": {"code": "parse_failed"}}) == "parse_failed"
    assert rm.seg_error({"status": "failed", "error": {"code": "Weird Code!"}}) == "segment_failed"


def test_t38_c3_mock_snippet_import_maps_timing_and_cache_hit(tmp_path):
    head = {"schema": "t38-v1", "runId": "rw-1", "at": "2026-12-17T00:00:00Z",
            "env": {"envId": "iphone-safari", "device": "iPhone 18 Pro Max", "os": "iOS 26.2", "browser": "Safari",
                    "displayMode": "browser", "servedFrom": "railway", "connection": "wifi"},
            "build": {"commit": "a24a44c", "engineVersion": "docling-2.157.0"}, "path": "railway", "doc": "sample-11p"}
    entries = [{"kind": "seg", "start": 1, "end": 5, "cacheHit": False, "text": "버림"},
               {"metric": "first", "start": 1, "end": 5, "ms": 8123.4},
               {"metric": "next", "start": 6, "end": 10, "ms": 6000},
               {"metric": "other", "start": 1, "end": 1, "ms": 1}]
    recs = rm.records_from_snippet(entries, head, 2, "ready")
    assert [(r["metric"], r["cacheHit"], r["basis"]) for r in recs] == [
        ("first", False, "inspector-console"), ("next", None, "inspector-console")]
    for r in recs:
        out = serve.validate_result(r)
        assert "text" not in serve.canonical_line(out)


def test_t38_c2_mock_copies_are_distinct_and_named_without_source_names(tmp_path):
    ps = rm.make_copies(tmp_path, 3, "t1")
    assert [p.name for p in ps] == ["sample-11p-t1-01.pdf", "sample-11p-t1-02.pdf", "sample-11p-t1-03.pdf"]
    assert len({p.read_bytes() for p in ps}) == 3


def test_t38_c8_mock_measure_md_lists_every_allowed_key_and_record_items():
    md = (serve.HERE / "MEASURE.md").read_text(encoding="utf-8")

    def keys(fields, pre=""):
        for k, spec in fields.items():
            yield pre + k
            if spec["kind"] == "object":
                yield from keys(spec["fields"], pre + k + ".")

    missing = [k for k in keys(serve.RESULT_SCHEMA) if f"| `{k}` |" not in md]
    assert missing == []
    for item in ("기기", "OS", "브라우저", "실행 모드", "커밋", "엔진 버전", "연결 상태", "구간", "시간", "전송량", "증거 경로"):
        assert item in md
    assert "0b11d07d65a43a66da5f9a883a8defe8aa5da0d69b4cfcf461601cd32cbf7657" in md  # DEC-332 SHA256
