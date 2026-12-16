"""T36 run_quality.py 순수 함수 단위 테스트(M). 브라우저·서버를 띄우지 않는다."""

import run_quality as rq


def test_c5_mock_network_bytes_exclude_inputs_count_everything_else():
    log = rq.NetworkLog()
    base = "http://127.0.0.1:8020"
    for rid, path, n, enc in (("1", "/", 900, "gzip"), ("2", "/engine/docling.wasm", 3_400_000, "gzip"),
                              ("3", "/samples/sample-11p.pdf", 156_570, None), ("4", "/extra/b.pdf", 10, None)):
        log.on_response({"requestId": rid, "response": {"url": base + path, "status": 200,
                                                        "headers": {"Content-Encoding": enc} if enc else {}}})
        log.on_finished({"requestId": rid, "encodedDataLength": n})
    log.on_response({"requestId": "5", "response": {"url": "https://cdn.example/x.js", "status": 200, "headers": {}}})
    log.on_finished({"requestId": "5", "encodedDataLength": 7})
    log.on_response({"requestId": "6", "response": {"url": "data:text/plain,hi", "status": 200, "headers": {}}})
    s = rq.summarize_network(log.entries, base)
    assert s["extraBytes"] == 900 + 3_400_000 + 7
    assert s["inputBytes"] == 156_580
    assert s["withinLimit"] and s["limitBytes"] == 15_000_000
    assert s["externalRequests"] == ["https://cdn.example/x.js"]
    assert s["requests"][0]["path"] == "/engine/docling.wasm" and s["requests"][0]["encoding"] == "gzip"
    big = rq.summarize_network({"a": {"url": base + "/m.onnx", "encodedBytes": 15_000_001}}, base)
    assert not big["withinLimit"]


def test_c5_mock_playwright_entries_count_worker_requests_body_plus_headers():
    # 통합 실행에서 페이지 CDP 세션이 Worker 안 WASM 요청을 놓친 결함의 회귀 테스트
    log = rq.NetworkLog()
    base = "http://127.0.0.1:8020"
    log.add_playwright("pw1", base + "/vendor/x/docling_wasm_bg.wasm", 200, {"Content-Encoding": "gzip"},
                       {"responseBodySize": 5_488_987, "responseHeadersSize": 300})
    log.add_playwright("pw2", base + "/samples/sample-11p.pdf", 200, {}, {"responseBodySize": 156_570,
                                                                        "responseHeadersSize": 200})
    log.add_playwright("pw3", base + "/worker.js", None, None, None, failed="net::ERR_FAILED")
    s = rq.summarize_network(log.entries, base)
    assert s["extraBytes"] == 5_489_287
    assert s["inputBytes"] == 156_770
    assert s["requests"][0]["encoding"] == "gzip"
    assert any(r["failed"] == "net::ERR_FAILED" for r in s["requests"])


def _res(s, e, ids, inp=None, proc=None):
    return {"inputPages": inp if inp is not None else e - s + 1,
            "processedPages": proc if proc is not None else list(range(s, e + 1)),
            "blocks": [{"blockId": i, "kind": "paragraph", "text": i} for i in ids]}


def test_c3_mock_range_sequence_ok_with_cache_and_no_duplicates():
    steps, calls = [], 0
    for rnd in range(2):
        for (s, e), exp, ids in (((1, 5), (1, 5), ["a", "b"]), ((11, 15), (11, 11), ["c"]),
                                 ((6, 10), (6, 10), ["d"])):
            before = {"convertCalls": calls}
            if rnd == 0:
                calls += 1
            steps.append({"request": [s, e], "expected": list(exp), "result": _res(*exp, ids),
                          "statsBefore": before, "statsAfter": {"convertCalls": calls}})
    out = rq.check_range_sequence(steps)
    assert out["rangeOk"] and out["repeatNoConvert"] is True and out["duplicateBlockIds"] == 0
    assert all(r["repeatSameBlocks"] for r in out["rows"] if r["repeat"])
    assert not out["releaseExclusionCandidate"]


def test_c3_mock_range_sequence_flags_extra_pages_reconvert_and_duplicates():
    steps = [
        {"request": [1, 5], "expected": [1, 5], "result": _res(1, 5, ["a"], proc=[1, 2, 3, 4, 5, 6]),
         "statsBefore": {"convertCalls": 0}, "statsAfter": {"convertCalls": 1}},
        {"request": [6, 10], "expected": [6, 10], "result": _res(6, 10, ["a"]),
         "statsBefore": {"convertCalls": 1}, "statsAfter": {"convertCalls": 2}},
        {"request": [1, 5], "expected": [1, 5], "result": _res(1, 5, ["a"], proc=[1, 2, 3, 4, 5, 6]),
         "statsBefore": {"convertCalls": 2}, "statsAfter": {"convertCalls": 3}},
    ]
    out = rq.check_range_sequence(steps)
    assert not out["rangeOk"] and out["releaseExclusionCandidate"]
    assert out["repeatNoConvert"] is False
    assert out["duplicateBlockIds"] == 1


def test_c3_mock_range_sequence_without_stats_is_not_judged():
    steps = [{"request": [1, 5], "expected": [1, 5], "result": _res(1, 5, ["a"]), "statsBefore": None,
              "statsAfter": None},
             {"request": [1, 5], "expected": [1, 5], "result": _res(1, 5, ["a"]), "statsBefore": None,
              "statsAfter": None}]
    assert rq.check_range_sequence(steps)["repeatNoConvert"] is None


def test_c9_mock_failure_result_and_evidence_summary_have_no_text():
    item = {"start": 1, "end": 5}
    f = rq.failure_result("wasm-nomodel", item, "timeout", 12.0)
    assert f["error"] == {"code": "timeout"} and f["blocks"] == []
    s = rq.evidence_summary("x.json", {"blocks": [{"blockId": "1", "kind": "paragraph", "text": "비밀 본문"}],
                                       "assets": []})
    assert "비밀 본문" not in str(s) and s["blockCount"] == 1 and s["kinds"] == {"paragraph": 1}


def test_c9_mock_url_for_samples_only():
    assert rq.url_for(rq.score.pdf_path("ko-a")) == "/samples/r3/ko-a.pdf"
    assert rq.url_for(rq.score.pdf_path("sample-11p")) == "/samples/sample-11p.pdf"
