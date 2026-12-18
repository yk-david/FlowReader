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
    store = serve.ResultStore(tmp_path / "raw", limit=3, evidence_prefix=TEST_PREFIX)
    srv = serve.ThreadingHTTPServer(("127.0.0.1", 0), serve.make_handler(serve.default_mounts(), True, False, store))
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    yield srv.server_address[1], tmp_path / "raw"
    srv.shutdown()
    srv.server_close()


TEST_PREFIX = "docs/evidence/T38/test-raw"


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
    # 서버가 저장 파일 경로로 evidencePath를 채운다(PRD3 §8.2 증거 경로, C8)
    assert stored == {**serve.validate_result(rec()), "evidencePath": f"{TEST_PREFIX}/wsl2-chrome.jsonl"}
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
        "runs": 30, "crashes": 0, "reloads": 0, "wrongSaves": 0, "beforeMedianMs": 1000.0, "afterMedianMs": 1600.0,
        "elapsedS": 300.5}))
    # 전송량: 상한은 엔진·런타임 + 모델 합계와 대조(PRD3 K8 'INT8 포함')
    rs.append(rec(metric="transfer", ms=None, path="int8-cpu", bytes={"app": 5_000_000, "extra": 9_830_333,
                                                                       "model": 55_803_257},
                  transfer={"autoModelDownloads": 0, "sizeShownBeforeDownload": True}))
    rs.append(rec(metric="transfer", ms=None, path="int8-cpu", rep=2,  # extra만 보면 통과, 모델 포함 110 MB → 미달
                  bytes={"app": 5_000_000, "extra": 50_000_000, "model": 60_000_000},
                  transfer={"autoModelDownloads": 0, "sizeShownBeforeDownload": True}))
    rs.append(rec(metric="transfer", ms=None, path="fp32-webgpu", bytes={"app": 5_000_000, "extra": 12_769_008,
                                                                          "model": 190_000_000},
                  env={"envId": "mac-chrome", "device": "Mac mini", "os": "macOS 26"},
                  transfer={"autoModelDownloads": 0, "sizeShownBeforeDownload": True}))
    rs.append(rec(env={"envId": "iphone-safari", "device": "iPhone 18 Pro Max", "os": "iOS 26",
                       "browser": "Safari", "displayMode": "browser"}, ms=3000.0))
    return rs


def row(agg, **kw):
    hits = [r for r in agg["timing"] if all(r[k] == v for k, v in kw.items())]
    assert len(hits) == 1, (kw, hits)
    return hits[0]


# 갱신(2026-12-18) 뒤 실제 미수행 표(DEC-349·363·364·365·367)는 wsl2-chrome·mac-*·iPhone nomodel을 모두 미수행으로 만든다.
# 아래 판정 로직 테스트(목표·표본·지속 실행·전송량·DEC-349)는 원래 단언을 그대로 지키도록 그 테스트 동안만 표를 바꾼다.
# 실제 표의 동작은 test_t38_g7_* 테스트가 따로 확인한다.
DEC349_ONLY = {("wsl2-chrome", "fp32-webgpu"): "소프트웨어 WebGPU(SwiftShader), DEC-349"}


@pytest.fixture
def no_env_skips(monkeypatch):
    """판정 로직만 보기: 미수행 표를 비운다(DEC-363~367 환경 미수행 없이 목표 대조 로직 확인)."""
    monkeypatch.setattr(aggregate, "NOT_PERFORMED", {})


@pytest.fixture
def dec349_only(monkeypatch):
    """재작업 1 시점 표(DEC-349 하나)로 DEC-349 동작만 확인."""
    monkeypatch.setattr(aggregate, "NOT_PERFORMED", dict(DEC349_ONLY))


def test_t38_c6_mock_aggregate_targets_misses_and_ratios(tmp_path, no_env_skips):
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
    t = {(r["envId"], r["path"], r["extra"]): (r["added"], r["verdict"]) for r in agg["transfer"]}
    assert t == {("wsl2-chrome", "int8-cpu", 9_830_333): (65_633_590, "충족"),
                 ("wsl2-chrome", "int8-cpu", 50_000_000): (110_000_000, "미달"),
                 ("mac-chrome", "fp32-webgpu", 12_769_008): (202_769_008, "미달")}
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
    # 갱신(DEC-363~367): 원자료가 없어도 미수행 조합 행은 남는다. 원자료에서 온 행은 0이다.
    assert empty["records"] == 0 and [r for r in empty["timing"] if not r["placeholder"]] == []
    assert empty["timing"] and all(r["verdict"] == "미수행" and r["n"] == 0 for r in empty["timing"])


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


# ---------- 재작업 1 (라운드 1 C4·C5·C8, DEC-349·350, 통합 지적) ----------

def test_t38_c8_mock_store_fills_evidence_path_and_refuses_unknown_dir(tmp_path):
    with pytest.raises(ValueError):  # docs/evidence/T38 밖 폴더 + 접두사 없음 → 증거 경로를 채울 수 없어 기동 거절
        serve.ResultStore(tmp_path / "raw")
    with pytest.raises(ValueError):
        serve.ResultStore(tmp_path / "raw", evidence_prefix="docs/evidence/T38/../x")
    store = serve.ResultStore(tmp_path / "raw", evidence_prefix=TEST_PREFIX)
    target, clean = store.add(rec(evidencePath="docs/evidence/T38/elsewhere.jsonl"))  # 보낸 값은 덮어씀
    assert clean["evidencePath"] == f"{TEST_PREFIX}/wsl2-chrome.jsonl"
    _, clean2 = store.add(rec(env={"envId": "iphone-safari"}))  # 보내지 않아도 채움
    assert clean2["evidencePath"] == f"{TEST_PREFIX}/iphone-safari.jsonl"
    for line in target.read_text().splitlines():
        assert json.loads(line)["evidencePath"] == f"{TEST_PREFIX}/wsl2-chrome.jsonl"
    default = serve.ResultStore(serve.RESULTS_DIR_DEFAULT)  # 기본 폴더는 저장소 기준 경로로 자동(쓰기 없음)
    assert default.evidence_path("wsl2-chrome") == "docs/evidence/T38/raw/wsl2-chrome.jsonl"
    assert serve.main(["--port", "0", "--results-dir", str(tmp_path / "raw")]) == 2


def test_t38_c8_mock_aggregate_links_bytes_by_run_and_rep_and_counts_missing(tmp_path):
    common = dict(runId="run-a", path="int8-cpu", bytes=None)
    rs = [rec(metric="first", rep=1, **common), rec(metric="next", rep=1, start=6, end=10, **common),
          rec(metric="transfer", rep=1, ms=None, runId="run-a", path="int8-cpu",
              bytes={"app": 1, "extra": 2, "model": 3, "total": 6}),
          rec(metric="first", rep=2, **common),  # 회차 2의 전송량 기록 없음 → 같은 실행 연결
          rec(metric="sustained", rep=7, runId="run-s", path="nomodel", bytes=None),  # 전송량 기록 없는 실행 → 누락
          rec(metric="first", rep=1, runId="run-b", path="nomodel")]  # 자기 bytes.total
    write_raw(tmp_path / "raw", rs)
    env = aggregate.aggregate(tmp_path / "raw")["environments"][0]
    assert env["bytesLink"] == {"own": 2, "rep": 2, "run": 1, "missing": 1}
    assert env["missing"]["전송량"] == 1
    assert env["missing"]["증거 경로"] == len(rs)  # write_raw는 evidencePath를 넣지 않음 → 전부 누락으로 셈
    store = serve.ResultStore(tmp_path / "raw2", evidence_prefix=TEST_PREFIX)
    for r in rs:
        store.add(r)
    env2 = aggregate.aggregate(tmp_path / "raw2")["environments"][0]
    assert env2["missing"]["증거 경로"] == 0 and env2["values"]["증거 경로"] == [f"{TEST_PREFIX}/wsl2-chrome.jsonl"]


def summary(**s):
    base = {"runs": 30, "crashes": 0, "reloads": 0, "wrongSaves": 0, "beforeMedianMs": 100.0,
            "afterMedianMs": 110.0, "elapsedS": 300.0}
    return rec(metric="sustained-summary", ms=None, sustained={**base, **s})


def test_t38_c4_mock_sustained_needs_thirty_runs_and_five_active_minutes(tmp_path, no_env_skips):
    write_raw(tmp_path / "raw", [
        summary(runs=400, elapsedS=13.4, afterMedianMs=101.0),  # 400회 상한에 걸려 13초에 끝남 → 충족 아님
        summary(runs=30, elapsedS=300.0),
        summary(runs=31, elapsedS=None),
        summary(runs=29, elapsedS=400.0),
        summary(runs=60, elapsedS=310.0, afterMedianMs=160.0)])
    got = sorted((r["runs"], r["elapsedS"], r["verdict"]) for r in aggregate.aggregate(tmp_path / "raw")["sustained"])
    assert got == [(29, 400.0, "표본 부족"), (30, 300.0, "충족"), (31, None, "미기록"), (60, 310.0, "미달"),
                   (400, 13.4, "조건 미충족")]
    md = aggregate.render_md(aggregate.aggregate(tmp_path / "raw"))
    assert "| 400 | 13.4 |" in md and "조건 미충족" in md


def test_t38_c5_mock_transfer_limit_counts_engine_and_model_bytes(tmp_path, no_env_skips):
    t = dict(metric="transfer", ms=None, transfer={"autoModelDownloads": 0, "sizeShownBeforeDownload": True})
    write_raw(tmp_path / "raw", [
        rec(path="nomodel", bytes={"app": 1, "extra": 5_498_329, "model": 0}, **t),
        rec(path="nomodel", rep=2, bytes={"app": 1, "extra": 10_000_000, "model": 6_000_000}, **t),  # 16 MB > 15
        rec(path="int8-cpu", bytes={"app": 1, "extra": 40_000_000, "model": 60_000_001}, **t),  # 100 MB 초과 1 B
        rec(path="int8-cpu", rep=2, bytes={"app": 1, "extra": 9_830_333, "model": None}, **t),  # 모델 바이트 없음
        rec(path="int8-cpu", rep=3, bytes={"app": 1, "extra": 1, "model": 1},
            metric="transfer", ms=None, transfer={"autoModelDownloads": 1, "sizeShownBeforeDownload": True})])
    agg = aggregate.aggregate(tmp_path / "raw")
    got = sorted((r["path"], r["added"] or -1, r["verdict"]) for r in agg["transfer"])
    assert got == [("int8-cpu", -1, "미기록"), ("int8-cpu", 2, "미달"), ("int8-cpu", 100_000_001, "미달"),
                   ("nomodel", 5_498_329, "충족"), ("nomodel", 16_000_000, "미달")]
    assert agg["targets"]["extraLimitIncludesModel"] is True
    md = aggregate.render_md(agg)
    assert "추가 합계(모델 포함) B" in md and "| 100000001 |" in md


def test_t38_c5_mock_failed_transfer_runs_are_not_judged(tmp_path, no_env_skips):
    # 재작업 2 반례: 실패 회차(ok=false·error)는 모델 0 B여도 '충족'이 아니고, 모델 2배여도 '미달'이 아니다
    t = dict(metric="transfer", ms=None, path="int8-cpu",
             transfer={"autoModelDownloads": 0, "sizeShownBeforeDownload": True})
    write_raw(tmp_path / "raw", [
        rec(rep=1, ok=False, error="asset_fetch_failed", bytes={"app": 1, "extra": 549_087, "model": 0}, **t),
        rec(rep=2, ok=False, error="asset_fetch_failed", bytes={"app": 1, "extra": 9_690_839, "model": 18}, **t),
        rec(rep=3, ok=False, error="cache_put_quota_exceeded",
            bytes={"app": 1, "extra": 9_830_333, "model": 111_606_514}, **t),
        rec(rep=4, ok=False, error=None, bytes={"app": 1, "extra": 1, "model": 1}, **t),  # 코드 없는 실패도 제외
        rec(rep=5, ok=True, error="asset_fetch_failed", bytes={"app": 1, "extra": 1, "model": 1}, **t),  # 오류 있음
        rec(rep=6, bytes={"app": 1, "extra": 9_830_333, "model": 55_803_257}, **t),  # 성공 회차만 판정
        rec(rep=7, bytes={"app": 1, "extra": 9_830_333, "model": 111_606_514}, **t)])  # 성공 회차 초과는 미달
    agg = aggregate.aggregate(tmp_path / "raw")
    got = sorted((r["ok"], r["error"] or "", r["added"], r["verdict"]) for r in agg["transfer"])
    assert got == [(False, "", 2, "실패 회차"),
                   (False, "asset_fetch_failed", 549_087, "실패 회차"),
                   (False, "asset_fetch_failed", 9_690_857, "실패 회차"),
                   (False, "cache_put_quota_exceeded", 121_436_847, "실패 회차"),
                   (True, "", 65_633_590, "충족"),
                   (True, "", 121_436_847, "미달"),
                   (True, "asset_fetch_failed", 2, "실패 회차")]
    failed = [r for r in agg["transfer"] if r["verdict"] == "실패 회차"]
    assert len(failed) == 5 and not any(r["verdict"] in ("충족", "미달") for r in failed)
    md = aggregate.render_md(agg)
    assert "| 성공 | 오류 |" in md
    assert "| wsl2-chrome | int8-cpu | sample-11p | 아니오 | cache_put_quota_exceeded |" in md
    assert md.count("| 실패 회차 |") == 5 and md.count("| 충족 |") == 1 and md.count("| 미달 |") == 1
    write_raw(tmp_path / "raw2", [rec(rep=1, ok=False, error="asset_fetch_failed",
                                      bytes={"app": 1, "extra": 1, "model": 1}, **t)])
    assert aggregate.render_md(aggregate.aggregate(tmp_path / "raw2")) == \
        aggregate.render_md(aggregate.aggregate(tmp_path / "raw2"))  # 같은 입력이면 같은 출력


def test_t38_dec349_mock_wsl2_fp32_webgpu_is_not_performed(tmp_path, dec349_only):
    fp = dict(path="fp32-webgpu")
    rs = [rec(rep=i, ms=293609.0, **fp) for i in range(5)]
    rs += [rec(rep=i, ms=4000.0, path="railway", serverState="ready", basis="playwright-ui",
               env={"servedFrom": "railway"}) for i in range(5)]
    rs += [{**summary(), "path": "fp32-webgpu"},
           rec(metric="transfer", ms=None, transfer={"autoModelDownloads": 0, "sizeShownBeforeDownload": True},
               bytes={"app": 1, "extra": 12_769_008, "model": 158_986_546}, **fp)]
    mac = {"envId": "mac-chrome", "device": "Mac mini", "os": "macOS 26"}
    rs += [rec(rep=i, ms=3000.0, env=mac, **fp) for i in range(5)]
    write_raw(tmp_path / "raw", rs)
    agg = aggregate.aggregate(tmp_path / "raw")
    w = row(agg, envId="wsl2-chrome", path="fp32-webgpu", metric="first")
    assert w["verdict"] == "미수행" and w["ratioVerdict"] == "미수행" and w["medianMs"] == 293609.0  # 값은 참고로 남김
    assert "DEC-349" in w["notPerformed"]
    assert row(agg, envId="mac-chrome", path="fp32-webgpu", metric="first")["verdict"] == "충족"
    assert [r["verdict"] for r in agg["sustained"]] == ["미수행"]
    assert [r["verdict"] for r in agg["transfer"]] == ["미수행"]
    assert agg["notPerformed"] == [{"envId": "wsl2-chrome", "path": "fp32-webgpu",
                                    "reason": aggregate.NOT_PERFORMED[("wsl2-chrome", "fp32-webgpu")]}]
    md = aggregate.render_md(agg)
    assert "## 미수행 (판정 제외)" in md and "미수행 (소프트웨어 WebGPU" in md


def test_t38_dec350_mock_c6a_pool_is_counted_separately(tmp_path):
    led = rm.Ledger(tmp_path / "ledger.json")
    assert led.caps_c6a == {"convert": 3, "upload": 1, "wake": 0}
    for _ in range(25):
        led.reserve("wsl2-chrome", "rep", upload=2, convert=4, wake=1)  # 측정 몫 소진
    led.reserve("c6a", "c6a", pool="c6a", upload=1, convert=3)  # 측정 몫과 무관하게 C6a 몫 안
    assert led.data["used"] == {"convert": 100, "upload": 50, "wake": 25}
    assert led.data["usedC6a"] == {"convert": 3, "upload": 1, "wake": 0}
    with pytest.raises(rm.BudgetExceeded, match="DEC-350"):
        led.reserve("c6a", "again", pool="c6a", convert=1)
    with pytest.raises(rm.BudgetExceeded):
        led.reserve("c6a", "wake", pool="c6a", wake=1)  # C6a 깨우기는 측정 몫(25)에서 센다
    led.release("c6a", "cache hit", pool="c6a", convert=1)
    assert led.data["usedC6a"]["convert"] == 2 and led.data["used"]["convert"] == 100
    s = rm.Ledger(tmp_path / "ledger.json").summary()  # 파일에서 다시 읽어도 두 몫이 따로
    assert s["measure"]["remaining"] == {"convert": 0, "upload": 0, "wake": 0}
    assert s["c6a"]["remaining"] == {"convert": 1, "upload": 0, "wake": 0}
    with pytest.raises(ValueError):
        led.reserve("x", "bad", pool="other", convert=1)
    legacy = tmp_path / "old.json"  # 재작업 전 장부(usedC6a 없음)도 읽힘
    legacy.write_text(json.dumps({"caps": rm.CAPS, "used": {"convert": 2, "upload": 1, "wake": 1}, "entries": [],
                                  "usage": [], "lastRequestAt": None, "lastWakeAt": None, "lastConversionAt": None}))
    old = rm.Ledger(legacy)
    assert old.data["usedC6a"] == {"convert": 0, "upload": 0, "wake": 0} and old.remaining("convert") == 98


def test_t38_dec350_mock_ledger_cli_adds_to_chosen_pool(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(rm, "EVID", tmp_path)
    assert rm.main(["ledger", "--rehearsal", "--env", "c6a", "--note", "manual", "--pool", "c6a",
                    "--add-upload", "1", "--add-convert", "3"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["used"] == {"convert": 0, "upload": 0, "wake": 0}
    assert out["c6a"]["used"] == {"convert": 3, "upload": 1, "wake": 0}
    assert rm.main(["ledger", "--rehearsal", "--env", "c6a", "--note", "manual", "--pool", "c6a",
                    "--add-convert", "1"]) == 5


def test_t38_int_mock_rehearsal_records_state_mismatch_and_continues(capsys):
    assert rm.state_mismatch(True, "not 'ready'") is False  # 루프백 리허설: 출력만 하고 진행
    assert "recorded only" in capsys.readouterr().out
    assert rm.state_mismatch(False, "not 'ready'") is True  # 실측: 멈춤(exit 6)
    assert "stop" in capsys.readouterr().out


def test_t38_c8_mock_snippet_import_carries_rep_bytes():
    head = {"schema": "t38-v1", "runId": "rw-1",
            "env": {"envId": "iphone-safari", "device": "iPhone 18 Pro Max", "os": "iOS 26.2", "browser": "Safari",
                    "displayMode": "browser", "servedFrom": "railway", "connection": "wifi"},
            "build": {"commit": "a24a44c", "engineVersion": "docling-2.157.0"}, "path": "railway", "doc": "sample-11p"}
    entries = [{"metric": "first", "start": 1, "end": 5, "ms": 8000}, {"kind": "bytes", "total": 1000},
               {"kind": "bytes", "total": 123456}, {"metric": "next", "start": 6, "end": 10, "ms": 6000}]
    recs = rm.records_from_snippet(entries, head, 1, "ready")
    assert [r["bytes"] for r in recs] == [{"total": 123456}, {"total": 123456}]  # 회차 끝 합계
    assert [r["bytes"] for r in rm.records_from_snippet(entries[:1], head, 1, "ready")] == [{"total": None}]
    for r in recs:
        serve.validate_result(r)


# ---------- 갱신 2026-12-18 (G5·G7: DEC-362~369) ----------

IPHONE = {"envId": "iphone-safari", "device": "iPhone 18 Pro Max", "os": "iOS 26.2", "browser": "Safari",
          "browserVersion": "26.2", "displayMode": "browser", "servedFrom": "wsl2", "connection": "wifi",
          "tunnel": True}
WEBAPP = {**IPHONE, "envId": "iphone-webapp", "displayMode": "standalone"}


def iph(env=None, **kw):
    """iPhone 기록(기본 iphone-safari, int8-cpu, 첫 구간)."""
    return rec(env=dict(env or IPHONE), path=kw.pop("path", "int8-cpu"), **kw)


def rail(env=None, **kw):
    """iPhone Safari Railway 북마클릿 기록(준비됨, 캐시 미적중)."""
    e = {**(env or IPHONE), "servedFrom": "railway", "tunnel": False}
    base = dict(path="railway", serverState="ready", basis="bookmarklet", cacheHit=False,
                build={"engineVersion": "docling-2.157.0"})
    base.update(kw)
    return rec(env=e, **base)


EXPECTED_SKIPS = {
    **{("iphone-safari", "nomodel"): "DEC-363", ("iphone-webapp", "nomodel"): "DEC-363"},
    **{(m, p): "DEC-364" for m in ("mac-safari", "mac-chrome")
       for p in ("nomodel", "int8-cpu", "fp32-webgpu", "railway")},
    **{("wsl2-chrome", p): "DEC-365" for p in ("nomodel", "int8-cpu", "fp32-webgpu", "railway")},
    ("iphone-webapp", "railway"): "DEC-367",
}


def test_t38_g7_c6_mock_not_performed_rows_exist_without_raw(tmp_path):
    agg = aggregate.aggregate(tmp_path / "none")  # 원자료 0
    listed = {(x["envId"], x["path"]): x["reason"] for x in agg["notPerformed"]}
    assert set(listed) == set(EXPECTED_SKIPS)  # 측정하는 조합(iPhone 두 환경 int8·fp32, Safari Railway)은 없음
    for key, dec in EXPECTED_SKIPS.items():
        assert dec in listed[key], (key, listed[key])
    assert "DEC-349" in listed[("wsl2-chrome", "fp32-webgpu")]
    for kept in (("iphone-safari", "int8-cpu"), ("iphone-safari", "fp32-webgpu"), ("iphone-safari", "railway"),
                 ("iphone-webapp", "int8-cpu"), ("iphone-webapp", "fp32-webgpu")):
        assert kept not in listed
    # 시간 표: 기기 경로는 행 하나, Railway는 준비됨·깨운 직후 각 한 행. 전부 '미수행'과 결정 ID, '원자료 없음'
    t = {(r["envId"], r["path"], r["serverState"]): r for r in agg["timing"]}
    expect_rows = {(e, p, s) for (e, p) in EXPECTED_SKIPS
                   for s in (("ready", "after-wake") if p == "railway" else (None,))}
    assert set(t) == expect_rows
    for (e, p, _), r in t.items():
        assert r["verdict"] == "미수행" and EXPECTED_SKIPS[(e, p)] in r["notPerformed"]
        assert r["placeholder"] is True and r["n"] == 0 and r["note"] == "원자료 없음"
    # 지속 실행·전송량 표: 기기 경로 미수행 조합마다 행 하나
    dev = {k for k in EXPECTED_SKIPS if k[1] != "railway"}
    for table in ("sustained", "transfer"):
        rows = {(r["envId"], r["path"]): r for r in agg[table]}
        assert set(rows) == dev, table
        assert all(r["verdict"] == "미수행" and r["placeholder"] for r in rows.values())
    md = aggregate.render_md(agg)
    assert "| mac-safari | railway | - | - | - | after-wake |" in md
    assert "미수행 (맥 환경 제외(맥은 도구), DEC-364)" in md and "미수행 (품질 미달 경로 iPhone 미측정, DEC-363)" in md
    assert "DEC-367" in md and "DEC-365" in md and "원자료 없음" in md
    assert md == aggregate.render_md(aggregate.aggregate(tmp_path / "none"))  # 같은 입력 → 같은 표


def test_t38_g7_c2_mock_existing_wsl2_raw_is_reference_only(tmp_path):
    write_raw(tmp_path / "raw", sample_records())  # 라운드 1~3 같은 WSL2 원자료(+맥·iPhone nomodel)
    agg = aggregate.aggregate(tmp_path / "raw")
    first = row(agg, envId="wsl2-chrome", path="nomodel", metric="first")
    assert first["verdict"] == "미수행" and "DEC-365" in first["notPerformed"]
    assert (first["n"], first["medianMs"]) == (5, 5500.0)  # 값은 참고로 남는다
    assert first["ratioVerdict"] == "미수행" and first["ratio"] is None and first["placeholder"] is False
    wrail = row(agg, envId="wsl2-chrome", path="railway", metric="first")
    assert wrail["verdict"] == "미수행" and wrail["medianMs"] == 4200.0
    # 원자료가 없는 WSL2 Railway 깨운 직후는 '원자료 없음' 행
    ph = row(agg, envId="wsl2-chrome", path="railway", serverState="after-wake")
    assert ph["placeholder"] and ph["verdict"] == "미수행"
    assert [r["verdict"] for r in agg["sustained"] if r["envId"] == "wsl2-chrome" and not r["placeholder"]] == ["미수행"]
    assert {r["verdict"] for r in agg["transfer"] if r["envId"] in ("wsl2-chrome", "mac-chrome")} == {"미수행"}
    assert row(agg, envId="iphone-safari", path="nomodel")["verdict"] == "미수행"  # DEC-363
    verdicts = [r["verdict"] for r in agg["timing"]] + [r["verdict"] for r in agg["sustained"] + agg["transfer"]]
    assert "충족" not in verdicts and "미달" not in verdicts  # 미수행 조합 값은 판정에 들어가지 않음


def test_t38_g7_c3_mock_iphone_after_wake_three_is_few_with_dec362_note(tmp_path):
    rs = [rail(rep=i, ms=40000.0 + i, serverState="after-wake") for i in range(3)]
    rs += [rail(rep=i, ms=4000.0 + i) for i in range(5)]
    write_raw(tmp_path / "raw", rs)
    agg = aggregate.aggregate(tmp_path / "raw")
    wake = row(agg, envId="iphone-safari", path="railway", serverState="after-wake", metric="first")
    assert (wake["n"], wake["verdict"]) == (3, "표본 부족") and "DEC-362" in wake["note"]
    assert wake["basis"] == "bookmarklet"
    ready = row(agg, envId="iphone-safari", path="railway", serverState="ready", metric="first")
    assert (ready["n"], ready["verdict"], ready["note"]) == (5, "충족", None)
    assert "| DEC-362(깨운 직후 3회차, 판정에 쓰지 않음) |" in aggregate.render_md(agg)
    # 기기 경로 표본 부족에는 DEC-362 비고를 달지 않는다
    write_raw(tmp_path / "raw2", [iph(rep=i) for i in range(3)])
    r = row(aggregate.aggregate(tmp_path / "raw2"), envId="iphone-safari", path="int8-cpu")
    assert (r["verdict"], r["note"]) == ("표본 부족", None)


def test_t38_g7_c6_mock_session_timeout_is_failure_and_not_counted(tmp_path):
    rs = [iph(rep=i, ms=1000.0 * (i + 1)) for i in range(5)]  # 1000..5000 → 중앙값 3000
    rs += [iph(rep=6, ms=None, ok=False, error="session_timeout"),
           iph(rep=7, ms=None, ok=False, error="tunnel_lost"),
           iph(rep=8, ms=100.0, ok=True, error="session_timeout")]  # 반례: ok인데 회차 종료 코드 → n에 넣지 않음
    rs += [iph(rep=i, ms=1000.0, metric="next", start=6, end=10) for i in range(4)]
    rs += [iph(rep=5, ms=None, ok=False, error="session_timeout", metric="next", start=6, end=10)]
    write_raw(tmp_path / "raw", rs)
    agg = aggregate.aggregate(tmp_path / "raw")
    first = row(agg, envId="iphone-safari", path="int8-cpu", metric="first")
    assert (first["n"], first["failures"], first["medianMs"], first["minMs"]) == (5, 3, 3000.0, 1000.0)
    assert first["errors"] == ["session_timeout", "tunnel_lost"] and first["verdict"] == "충족"
    nxt = row(agg, envId="iphone-safari", path="int8-cpu", metric="next")
    assert (nxt["n"], nxt["failures"], nxt["verdict"]) == (4, 1, "표본 부족")  # 회차 종료 기록으로 5회를 채우지 않음
    # 지속 실행 요약이 회차 종료로 끝났으면 값이 통과처럼 보여도 '실패 회차'
    s_ok = {"runs": 30, "crashes": 0, "reloads": 0, "wrongSaves": 0, "beforeMedianMs": 100.0,
            "afterMedianMs": 110.0, "elapsedS": 301.0}
    write_raw(tmp_path / "raw2", [
        iph(metric="sustained-summary", ms=None, ok=False, error="session_timeout", sustained=s_ok),
        iph(metric="sustained-summary", ms=None, ok=False, error="tunnel_lost", path="fp32-webgpu",
            sustained={**s_ok, "afterMedianMs": 1000.0}),  # 값만 보면 미달
        iph(metric="sustained-summary", ms=None, env=WEBAPP, sustained=s_ok)])
    got = sorted((r["envId"], r["path"], r["error"] or "", r["verdict"])
                 for r in aggregate.aggregate(tmp_path / "raw2")["sustained"] if not r["placeholder"])
    assert got == [("iphone-safari", "fp32-webgpu", "tunnel_lost", "실패 회차"),
                   ("iphone-safari", "int8-cpu", "session_timeout", "실패 회차"),
                   ("iphone-webapp", "int8-cpu", "", "충족")]
    md = aggregate.render_md(aggregate.aggregate(tmp_path / "raw2"))
    assert "| session_timeout | 실패 회차 |" in md


def test_t38_g7_dec367_mock_webapp_ratio_uses_safari_railway(tmp_path):
    rs = [rail(rep=i, ms=4000.0) for i in range(5)]  # iPhone Safari Railway 준비됨·캐시 미적중
    rs += [rail(env=WEBAPP, rep=i, ms=1000.0) for i in range(5)]  # 웹앱 Railway(미수행) 값은 기준이 아니다
    rs += [iph(env=WEBAPP, rep=i, ms=4800.0) for i in range(5)]  # 웹앱 int8 → 4800/4000 = 1.2
    rs += [iph(rep=i, ms=6000.0) for i in range(5)]  # Safari int8 → 1.5
    write_raw(tmp_path / "raw", rs)
    agg = aggregate.aggregate(tmp_path / "raw")
    web = row(agg, envId="iphone-webapp", path="int8-cpu", metric="first")
    assert (web["ratioBasis"], web["railwayMedianMs"], web["ratio"], web["ratioVerdict"]) == \
        ("iphone-safari Railway(DEC-367)", 4000.0, 1.2, "충족")
    saf = row(agg, envId="iphone-safari", path="int8-cpu", metric="first")
    assert (saf["ratioBasis"], saf["ratio"], saf["ratioVerdict"]) == ("iphone-safari Railway", 1.5, "미달")
    wrail = row(agg, envId="iphone-webapp", path="railway", metric="first")
    assert wrail["verdict"] == "미수행" and "DEC-367" in wrail["notPerformed"]
    md = aggregate.render_md(agg)
    assert "| 비교 기준 |" in md and "| iphone-safari Railway(DEC-367) | 4000.0 | 1.2 | 충족 |" in md


# ---------- 북마클릿 가져오기 동일성 (G2a·C12, DEC-368·369) ----------

FIXTURES = serve.HERE / "tests" / "fixtures"


def load_fixtures():
    files = sorted(FIXTURES.glob("t38-bookmarklet-*.json"))
    return [(p.name, json.loads(p.read_text(encoding="utf-8"))) for p in files]


def test_t38_c12_mock_bookmarklet_fixtures_equal_records_from_import():
    fx = load_fixtures()
    assert [n for n, _ in fx] == ["t38-bookmarklet-after-wake.json", "t38-bookmarklet-ready.json",
                                  "t38-bookmarklet-timeout.json"]
    for name, doc in fx:
        got = rm.records_from_import(doc["input"]["snippet"], doc["input"]["form"])
        assert got == doc["expected"], name
        assert [r["seq"] for r in got] == list(range(len(got)))
        for r in got:
            assert serve.validate_result(r) == r  # 허용 키 검사를 그대로 통과(버려지는 키 없음)
            assert r["basis"] == "bookmarklet" and r["path"] == "railway" and "evidencePath" not in r
            line = serve.canonical_line(r)
            assert "text" not in r and "본문" not in line and ".pdf" not in line.lower()


def test_t38_c12_mock_bookmarklet_timeout_fixture_values():
    doc = dict(load_fixtures())["t38-bookmarklet-timeout.json"]
    got = [(r["metric"], r["start"], r["end"], r["ok"], r.get("error"), r["ms"], r["cacheHit"], r["bytes"])
           for r in doc["expected"]]
    assert got == [("first", 1, 5, True, None, 9001.5, False, {"total": 512000}),
                   ("next", 6, 10, False, "session_timeout", None, None, {"total": 512000})]
    ready = dict(load_fixtures())["t38-bookmarklet-ready.json"]["expected"]
    assert [(r["metric"], r["ms"], r["cacheHit"], r["bytes"]["total"], r["serverState"]) for r in ready] == [
        ("first", 8123.4, False, 845210, "ready"), ("next", 6012, False, 845210, "ready")]  # bytes는 마지막 값
    assert ready[0]["env"]["battery"] == {"level": 0.82, "charging": False} and ready[0]["env"]["tunnel"] is False


def test_t38_c12_mock_bookmarklet_records_accepted_by_results_endpoint(server):
    port, raw = server  # 같은 출처 POST /api/results(새 엔드포인트 없음), 프로세스 상한 3
    expected = [r for _, doc in load_fixtures() for r in doc["expected"]][:3]
    for r in expected:
        st, body = post(port, json.dumps(r).encode())
        assert (st, body) == (201, {"ok": True, "stored": "iphone-safari.jsonl"})
    stored = [json.loads(x) for x in (raw / "iphone-safari.jsonl").read_text().splitlines()]
    assert stored == [{**r, "evidencePath": f"{TEST_PREFIX}/iphone-safari.jsonl"} for r in expected]


def test_t38_c12_mock_import_cli_writes_same_records_as_form(tmp_path, monkeypatch, capsys):
    doc = dict(load_fixtures())["t38-bookmarklet-ready.json"]
    snip = tmp_path / "snippet.json"
    snip.write_text(json.dumps(doc["input"]["snippet"]), encoding="utf-8")
    real_store = serve.ResultStore
    monkeypatch.setattr(rm, "EVID", tmp_path)
    monkeypatch.setattr(serve, "ResultStore", lambda d: real_store(d, evidence_prefix=TEST_PREFIX))
    assert rm.main(["import", "--file", str(snip), "--env", "iphone-safari", "--state", "ready", "--rep", "2",
                    "--device", "iPhone 18 Pro Max", "--os-label", "iOS 26.2", "--browser-version", "26.2",
                    "--connection", "wifi", "--run-id", "rw-r-safari-1", "--commit", "905bca5",
                    "--brightness", "50pct", "--battery-level", "0.82", "--charging", "no",
                    "--power-save-off"]) == 0
    stored = [json.loads(x) for x in (tmp_path / "raw" / "iphone-safari.jsonl").read_text().splitlines()]
    drop = lambda r: {k: v for k, v in r.items() if k not in ("at", "evidencePath")}  # noqa: E731
    assert [drop(r) for r in stored] == [drop(r) for r in doc["expected"]]  # 예비 경로 = 양식 경로
    assert all(r["at"] and r["evidencePath"] == f"{TEST_PREFIX}/iphone-safari.jsonl" for r in stored)
    # 회차 종료 플래그도 같은 규칙
    assert rm.main(["import", "--file", str(snip), "--env", "iphone-safari", "--state", "ready", "--rep", "3",
                    "--device", "iPhone 18 Pro Max", "--os-label", "iOS 26.2", "--connection", "wifi",
                    "--commit", "905bca5", "--session-timeout"]) == 0
    capsys.readouterr()


def test_t38_c12_mock_basis_bookmarklet_allowed_and_documented():
    assert "bookmarklet" in serve.BASES and "inspector-console" in serve.BASES
    assert serve.validate_result(rec(basis="bookmarklet"))["basis"] == "bookmarklet"
    with pytest.raises(serve.ResultRejected):
        serve.validate_result(rec(basis="bookmarklet-v2"))
    with pytest.raises(ValueError):
        rm.records_from_snippet([], {}, 1, "ready", basis="playwright-ui")
    timeout_only = rm.records_from_snippet([], {"path": "railway"}, 1, "after-wake", basis="bookmarklet",
                                           session_timeout=True)
    assert [(r["metric"], r["ok"], r["error"]) for r in timeout_only] == [
        ("first", False, "session_timeout"), ("next", False, "session_timeout")]
    assert rm.records_from_snippet([], {"path": "railway"}, 1, "ready") == []  # 플래그 없으면 만들지 않음
    md = (serve.HERE / "MEASURE.md").read_text(encoding="utf-8")
    assert "| `basis` | enum | 선택, null 가능 | `bench-performance-now, playwright-ui, api-response, " \
           "inspector-console, bookmarklet` |" in md
    assert "- `bookmarklet`:" in md


def test_t38_c11_mock_measure_md_session_procedure_sections():
    md = (serve.HERE / "MEASURE.md").read_text(encoding="utf-8")
    for needle in (
            "## 0. 실측 환경과 조합 (G1", "DEC-363", "DEC-364", "DEC-365", "DEC-367",  # G1 환경 표
            "### 2.3 회차 종류별 체크리스트", "① 다운로드·첫·다음", "② 재실행·재열기·전송량", "③ 지속 실행",
            "R Railway",  # G3
            "### 2.2 15분 규칙", "`session_timeout`", "`tunnel_lost`", "### 2.4 회차 기록표",
            "docs/evidence/T38/sessions.md",  # G4
            "터널 열기", "터널 닫기", "pgrep -af cloudflared-linux-amd64",  # 회차별 터널
            "--add-upload 3 --add-convert 6 --add-wake 1", "잠든 상태 확인",  # Railway 장부 예약·잠듦
            "### 5.3 iPhone Safari 북마클릿", "javascript:", "두 번째로 누르", "Railway 결과 붙여넣기",
            "railway_measure.py import", "북마크 삭제",  # G2a
            "### 5.4 C6a", "WSL2에서", "### 2.5 정본 위치", "sha256sum",  # C6a·정본(DEC-366)
            "DEC-332", "리허설·참고", "이력"):
        assert needle in md, needle
