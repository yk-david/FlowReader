"""T37 선택 모델 경로 하네스 단위 테스트(M). 브라우저·서버·모델을 쓰지 않는다(가짜 입력).

실제 경로 실행(R)은 통합 단계의 `run_quality.py --path ...`와 `score.py`가 맡는다.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import run_quality as rq
import score

BASE = "http://127.0.0.1:8020"


def _log_with_phases():
    log = rq.NetworkLog()
    log.add_playwright("1", BASE + "/", 200, {}, {"responseBodySize": 900}, method="GET", phase="before_download")
    log.add_playwright("2", BASE + "/models/heron-int8.onnx", 200, {}, {"responseHeadersSize": 200},
                       method="HEAD", phase="before_download")
    log.add_playwright("3", BASE + "/models/heron-int8.onnx", 200, {"Content-Encoding": "gzip"},
                       {"responseBodySize": 60_000_000, "responseHeadersSize": 300}, method="GET", phase="download")
    log.add_playwright("4", BASE + "/samples/sample-11p.pdf", 200, {}, {"responseBodySize": 156_570},
                       method="GET", phase="convert")
    return log


def test_t37_c6_mock_no_auto_download_when_only_head_before_button():
    log = _log_with_phases()
    chk = rq.check_auto_download(log.entries, BASE)
    assert chk["autoModelDownload"] is False
    assert chk["modelGetBeforeDownload"] == []
    assert chk["modelHeadBeforeDownload"] == ["/models/heron-int8.onnx"]
    assert chk["modelBytesBeforeDownload"] == 200
    assert rq.model_bytes(log.entries) == 60_000_300 + 200


def test_t37_c6_mock_get_before_button_is_auto_download():
    log = _log_with_phases()
    log.add_playwright("5", BASE + "/assets/other.ort", 200, {}, {"responseBodySize": 5}, method="GET",
                       phase="before_download")
    chk = rq.check_auto_download(log.entries, BASE)
    assert chk["autoModelDownload"] is True and chk["modelGetBeforeDownload"] == ["/assets/other.ort"]


def test_t37_c6_mock_path_limits_decimal_and_strict():
    assert rq.PATH_LIMITS == {"nomodel": 15_000_000, "int8-cpu": 100_000_000, "fp32-webgpu": 200_000_000}
    log = _log_with_phases()
    s = rq.summarize_network(log.entries, BASE, rq.PATH_LIMITS["int8-cpu"])
    assert s["extraBytes"] == 900 + 200 + 60_000_300 and s["withinLimit"]
    over = rq.summarize_network({"a": {"url": BASE + "/models/m.onnx", "encodedBytes": 100_000_001}}, BASE,
                                rq.PATH_LIMITS["int8-cpu"])
    assert not over["withinLimit"]
    assert rq.summarize_network({"a": {"url": BASE + "/models/m.onnx", "encodedBytes": 200_000_000}}, BASE,
                                rq.PATH_LIMITS["fp32-webgpu"])["withinLimit"]


def test_t37_c5_mock_classify_download_statuses():
    assert rq.classify_download("nomodel", {}) == ("ready", None)
    assert rq.classify_download("int8-cpu", {"available": False}) == ("not_available", "flowBench.downloadModel 없음")
    assert rq.classify_download("int8-cpu", {"available": True, "value": {"ok": True}}) == ("ready", None)
    assert rq.classify_download("fp32-webgpu", {"available": True, "value": {"ok": False,
                                                                              "code": "webgpu_unavailable"}}) \
        == ("unsupported", "webgpu_unavailable")
    assert rq.classify_download("int8-cpu", {"available": True, "error": "boom"}) == ("failed", "boom")
    assert rq.classify_download("int8-cpu", {"available": True, "value": {"ok": False}}) == ("failed", "download_failed")
    # API가 있다는 것만으로 준비됨이 아니다(PRD3 K6): ok가 명시적으로 True여야 한다
    assert rq.classify_download("fp32-webgpu", {"available": True, "value": {}})[0] == "failed"


def test_t37_c8_mock_stage_summary_rule_vs_model():
    res = {"stages": [{"name": "pdf_text", "kind": "rule", "ms": 10}, {"name": "layout", "kind": "model", "ms": 90.5},
                      {"name": "assemble", "kind": "rule", "ms": 2}]}
    s = rq.stage_summary(res, "int8-cpu")
    assert s["ok"] and s["rule"] == ["pdf_text", "assemble"] and s["model"] == ["layout"]
    assert s["ruleMs"] == 12 and s["modelMs"] == 90.5
    assert rq.stage_summary(res, "nomodel")["ok"] is False  # 모델 없는 경로에 모델 단계가 있으면 틀림
    rule_only = {"stages": [{"name": "pdf_text", "kind": "rule"}]}
    assert rq.stage_summary(rule_only, "nomodel")["ok"] is True
    assert rq.stage_summary(rule_only, "fp32-webgpu")["ok"] is False  # 모델 경로인데 모델 단계 0
    assert rq.stage_summary({"stages": [{"name": "x", "kind": "magic"}]}, "int8-cpu")["ok"] is False
    missing = rq.stage_summary({}, "int8-cpu")
    assert missing["available"] is False and missing["ok"] is None


def test_t37_c8_mock_evidence_summary_keeps_path_fields_and_stage_names_only():
    res = {"engine": "docling.rs-wasm", "engineVersion": "2.100.1", "model": "heron-int8", "modelSha256": "ab",
           "backend": "wasm", "settings": {"path": "int8-cpu"},
           "stages": [{"name": "layout", "kind": "model", "ms": 1, "detail": "비밀 본문"}],
           "blocks": [{"blockId": "1", "kind": "paragraph", "text": "비밀 본문"}], "assets": []}
    s = rq.evidence_summary("x.json", res)
    assert s["path"] == "int8-cpu" and s["model"] == "heron-int8" and s["backend"] == "wasm"
    assert s["modelSha256"] == "ab"
    assert s["stages"] == [{"name": "layout", "kind": "model", "ms": 1}]
    assert "비밀 본문" not in json.dumps(s, ensure_ascii=False)


def test_t37_c7_mock_model_files_hash_independent_of_page(tmp_path):
    assert rq.model_files(tmp_path / "missing") == []
    (tmp_path / "sub").mkdir()
    (tmp_path / "heron-int8.onnx").write_bytes(b"onnx-int8")
    (tmp_path / "sub" / "cfg.json").write_bytes(b"{}")
    got = rq.model_files(tmp_path)
    assert got == [{"name": "heron-int8.onnx", "bytes": 9, "sha256": hashlib.sha256(b"onnx-int8").hexdigest()},
                   {"name": "sub/cfg.json", "bytes": 2, "sha256": hashlib.sha256(b"{}").hexdigest()}]


def test_t37_c9_mock_model_urls_and_defaults():
    assert rq.is_model_url(BASE + "/models/a.bin") and rq.is_model_url(BASE + "/x/heron.ONNX")
    assert not rq.is_model_url(BASE + "/vendor/ort-wasm-simd.wasm")
    assert rq.DEFAULT_LABELS["nomodel"] == "wasm-nomodel"  # T36 결과 폴더 이름 유지
    assert rq.PATH_CHROME_ARGS.get("int8-cpu") is None
    assert rq.MODELS_DIR == Path(rq.__file__).resolve().parent / "models"


def test_t37_c9_mock_models_dir_is_git_ignored(tmp_path):
    root = Path(rq.__file__).resolve().parents[2]
    probe = "bench/r3/models/heron-fp32.onnx"  # 파일이 없어도 규칙 대조는 된다(--no-index)
    r = subprocess.run(["git", "check-ignore", "-v", "--no-index", probe], cwd=root, capture_output=True, text=True)
    assert r.returncode == 0 and "bench/r3/models/" in r.stdout


def _write_result(d: Path, doc: str, s: int, e: int, **extra):
    d.mkdir(parents=True, exist_ok=True)
    blocks = [{"blockId": f"b{s}", "kind": "paragraph", "text": "x", "page": s, "readingOrder": 0}]
    body = {"engine": "e", "engineVersion": "1", "blocks": blocks, "inputPages": e - s + 1,
            "processedPages": list(range(s, e + 1)), **extra}
    (d / score.result_name(doc, s, e)).write_text(json.dumps(body), encoding="utf-8")


def test_t37_c8_mock_score_dir_records_path_info_and_stage_counts(tmp_path):
    stages = [{"name": "pdf_text", "kind": "rule"}, {"name": "layout", "kind": "model"}]
    for s, e in ((1, 5), (6, 10), (11, 11)):
        _write_result(tmp_path, "sample-11p", s, e, model="heron-int8", modelSha256="ab", backend="wasm",
                      settings={"path": "int8-cpu"}, stages=stages)
    out = score.score_dir(tmp_path, ["sample-11p"])
    run = out["run"]
    assert run["pathInfo"] == {"path": "int8-cpu", "model": "heron-int8", "modelSha256": "ab", "backend": "wasm"}
    assert run["pathInfoConsistent"] and run["stagesAvailableAll"] and run["modelStageResults"] == 3
    md = score.render_markdown(out["engine"], out["sample11p"], out["documents"], run)
    assert "model=heron-int8" in md and "모델 단계가 있는 결과 3" in md


def test_t37_c8_mock_score_dir_flags_mixed_paths_and_missing_stages(tmp_path):
    _write_result(tmp_path, "sample-11p", 1, 5, backend="wasm", stages=[{"name": "a", "kind": "rule"}])
    _write_result(tmp_path, "sample-11p", 6, 10, backend="webgpu")
    _write_result(tmp_path, "sample-11p", 11, 11, error={"code": "timeout"})  # 실패 결과는 일관성 판정에서 뺀다
    run = score.score_dir(tmp_path, ["sample-11p"])["run"]
    assert run["pathInfoConsistent"] is False and run["pathInfo"] is None
    assert run["stagesAvailableAll"] is False and run["ruleOnlyResults"] == 1


def _fake_score(name, status, recall):
    s11 = {"kindOk": 76, "textOk": 70, "orderOk": 75, "pageOk": 76, "allOk": 69, "answerBlocks": 76,
           "figurePairsOk": 3, "figurePairs": 3, "generationSuspects": [], "exactMatch": False,
           "segments": [{"segment": [1, 5], "processedPages": [1, 2, 3, 4, 5]},
                        {"segment": [11, 11], "processedPages": [11]}]}
    doc = {"docId": "ko-a", "status": status, "recall": recall, "orderAccuracy": 1.0, "figurePairsOk": 3,
           "figurePairs": 3, "verdict": {"aspectOk": True, "bboxOk": True}, "generationSuspects": [],
           "failedSegments": {}}
    return {"engine": name, "run": {"pathInfo": {"path": name, "model": None, "modelSha256": None, "backend": None},
                                    "pathInfoConsistent": True, "stagesAvailableAll": True,
                                    "modelStageResults": 0, "ruleOnlyResults": 9},
            "sample11p": s11, "documents": [doc]}


def test_t37_c2_mock_compare_table_side_by_side_values_unchanged():
    a = _fake_score("server-docling", "통과", 1.0)
    b = _fake_score("heron-int8-cpu", "미달", 0.97123)
    b["documents"].append({"docId": "en-a", "status": "실패 문서", "failedSegments": {"1-5": "timeout"}})
    md = score.render_compare([("server-docling", a), ("heron-int8-cpu", b)])
    assert "| 항목 | server-docling | heron-int8-cpu |" in md
    assert "| 네 항목 모두 | 69/76 | 69/76 |" in md
    assert "| 11–15 요청 처리 쪽 | [11] | [11] |" in md
    ko = next(line for line in md.splitlines() if line.startswith("| ko-a |"))
    assert "통과; 재현율 100.000%" in ko and "미달; 재현율 97.123%" in ko
    en = next(line for line in md.splitlines() if line.startswith("| en-a |"))
    assert en.startswith("| en-a | 결과 없음 | 실패 문서 (실패 구간 1-5)")


def test_t37_c2_mock_compare_cells_show_source_pages_unsupported_and_failures():
    """C2 재작업 2: T35 칸에 그림·캡션 원본 쪽(일치/전체), 미지원 요소 처리, 실패 구간(없음 포함)이 함께."""
    a = _fake_score("server-docling", "통과", 1.0)
    a["documents"][0]["figureRows"] = [
        {"figurePageOk": True, "captionPageOk": True}, {"figurePageOk": True, "captionPageOk": False},
        {"figurePageOk": False, "captionPageOk": False}]
    a["documents"][0]["unsupported"] = [{"id": "ko-a-tab1", "result": "부분"}, {"id": "ko-a-eq1", "result": "생략"}]
    b = _fake_score("heron-int8-cpu", "미달", 0.97123)
    b["documents"][0]["figureRows"] = []
    b["documents"][0]["unsupported"] = []
    b["documents"].append({"docId": "en-a", "status": "실패 문서", "failedSegments": {"1-5": "timeout"},
                           "figureRows": [{"figurePageOk": False, "captionPageOk": False, "reason": "segment_failed"}],
                           "unsupported": [{"id": "en-a-tab1", "result": "segment_failed"}]})
    md = score.render_compare([("server-docling", a), ("heron-int8-cpu", b)])
    ko = next(line for line in md.splitlines() if line.startswith("| ko-a |"))
    cell_a, cell_b = ko.split(" | ")[1], ko.split(" | ")[2]
    assert "그림 원본 쪽 2/3; 캡션 원본 쪽 1/3" in cell_a
    assert "미지원 요소 ko-a-tab1:부분, ko-a-eq1:생략" in cell_a and "실패 구간 없음" in cell_a
    assert "그림 원본 쪽 0/0; 캡션 원본 쪽 0/0" in cell_b and "미지원 요소 없음" in cell_b
    assert "실패 구간 없음" in cell_b
    en = next(line for line in md.splitlines() if line.startswith("| en-a |"))
    assert "그림 원본 쪽 0/1; 캡션 원본 쪽 0/1" in en and "미지원 요소 en-a-tab1:segment_failed" in en
    assert "실패 구간 1-5(timeout)" in en


def test_t37_c2_mock_compare_cli_writes_compare_md(tmp_path):
    for n in ("server-docling", "wasm-nomodel"):
        (tmp_path / n).mkdir()
        (tmp_path / n / "score.json").write_text(json.dumps(_fake_score(n, "통과", 1.0)), encoding="utf-8")
    out = tmp_path / "cmp"
    rc = score.main(["--compare", str(tmp_path / "server-docling" / "score.json"),
                     str(tmp_path / "wasm-nomodel" / "score.json"), "--out", str(out)])
    assert rc == 0 and "| 항목 | server-docling | wasm-nomodel |" in (out / "compare.md").read_text(encoding="utf-8")


def test_t37_c9_mock_runner_help_lists_paths_without_browser():
    here = Path(rq.__file__).resolve().parent
    r = subprocess.run([sys.executable, str(here / "run_quality.py"), "--help"], capture_output=True, text=True)
    assert r.returncode == 0
    for p in rq.PATHS:
        assert p in r.stdout
    assert "--evidence-task" in r.stdout and "--headed" in r.stdout


def test_t37_c5_mock_webgpu_summary_marks_fallback_adapter():
    # SwiftShader(대체 어댑터): 실행 증거는 남기되 하드웨어 GPU로 세지 않는다(DEC-300)
    env = {"available": True, "value": {"crossOriginIsolated": True,
                                        "webgpu": {"isFallbackAdapter": True,
                                                   "info": {"vendor": "google", "architecture": "swiftshader",
                                                            "device": "", "description": "SwiftShader"}}}}
    s = rq.webgpu_summary(env)
    assert s["adapter"] and s["isFallbackAdapter"] is True and s["hardwareAdapter"] is False
    assert s["adapterInfo"]["architecture"] == "swiftshader"
    hw = rq.webgpu_summary({"available": True, "value": {"gpu": [{"isFallbackAdapter": False, "vendor": "apple",
                                                                  "architecture": "metal-3"}]}})
    assert hw["hardwareAdapter"] is True and hw["adapterInfo"]["vendor"] == "apple"
    none = rq.webgpu_summary({"available": True, "value": {"webgpu": None}})
    assert none["adapter"] is False and none["hardwareAdapter"] is False
    assert rq.webgpu_summary({"available": False})["envInfoAvailable"] is False
    # isFallbackAdapter 값이 없으면 하드웨어로 세지 않는다(엄격)
    assert rq.webgpu_summary({"available": True, "value": {"isFallbackAdapter": None}})["hardwareAdapter"] is False


def test_t37_c5_mock_path_checks_backend_fallback_not_counted():
    rule_model = [{"name": "pdf", "kind": "rule"}, {"name": "layout", "kind": "model"}]
    rows = [{"file": "a.json", "backend": "webgpu", "stages": rule_model},
            {"file": "b.json", "backend": "wasm", "stages": rule_model},  # WebGPU 세션 실패 → wasm 폴백
            {"file": "c.json", "backend": None, "stages": None, "error": {"code": "timeout"}}]
    c = rq.path_checks(rows, "fp32-webgpu")
    assert c["expectedBackend"] == "webgpu" and c["backendMismatch"] == ["b.json"] and c["backendOk"] is False
    assert c["stagesOk"] is True and c["failedResults"] == 1
    assert rq.path_checks(rows[1:2], "int8-cpu")["backendOk"] is True
    nm = rq.path_checks([{"file": "n.json", "backend": None, "stages": [{"name": "pdf", "kind": "rule"}]}], "nomodel")
    assert nm["backendOk"] is True and nm["stagesOk"] is True
    missing = rq.path_checks([{"file": "m.json", "backend": "wasm", "stages": None}], "int8-cpu")
    assert missing["stagesOk"] is False and missing["stagesMissing"] == 1
    assert rq.path_checks([], "int8-cpu")["backendOk"] is None


def test_t37_c5_mock_evidence_summary_keeps_inference_output_hash_only():
    res = {"stages": [{"name": "layout", "kind": "model", "ms": 3, "outputSha256": "f" * 64, "raw": [1, 2]}],
           "blocks": [], "assets": []}
    assert rq.evidence_summary("x.json", res)["stages"] == [{"name": "layout", "kind": "model", "ms": 3,
                                                             "outputSha256": "f" * 64}]


def test_t37_c5_mock_evidence_summary_copies_result_inference_hash_not_per_run():
    # DEC-311: 페이지는 추론 해시를 결과 `inference`에 둔다. 증거에는 runs·outputSha256·outputDims만
    res = {"blocks": [], "assets": [],
           "inference": {"runs": 5, "outputSha256": "a" * 64, "perRunSha256": ["b" * 64] * 5,
                         "outputDims": {"logits": [1, 300, 17]}, "requestedPages": [1, 2, 3, 4, 5]}}
    inf = rq.evidence_summary("x.json", res)["inference"]
    assert inf == {"runs": 5, "outputSha256": "a" * 64, "outputDims": {"logits": [1, 300, 17]}}
    assert rq.evidence_summary("y.json", {"blocks": [], "assets": []})["inference"] is None


def test_t37_c5_mock_fallback_scope_dec316_only_for_fp32_fallback_adapter():
    fb = rq.fallback_scope("fp32-webgpu", {"isFallbackAdapter": True}, None)
    assert fb["fallbackAdapterRun"] is True and fb["timeoutMs"] == 900_000 and fb["timeoutRule"] == "DEC-316"
    assert fb["docs"] == ["sample-11p"] and fb["skipRange"] and fb["skipK3"]
    assert fb["performanceMeaningful"] is False
    hw = rq.fallback_scope("fp32-webgpu", {"isFallbackAdapter": False}, None)
    assert hw == {"fallbackAdapterRun": False, "timeoutMs": 180_000, "timeoutRule": "DEC-292"}
    unknown = rq.fallback_scope("fp32-webgpu", {"isFallbackAdapter": None}, None)  # 모르면 대체로 보지 않음
    assert unknown["timeoutMs"] == 180_000 and "docs" not in unknown
    assert rq.fallback_scope("int8-cpu", {"isFallbackAdapter": True}, None)["timeoutMs"] == 180_000
    assert rq.fallback_scope("fp32-webgpu", {"isFallbackAdapter": True}, 1000)["timeoutRule"] == "cli"


def test_t37_c7_mock_runtime_summary_reads_first_ok_result_settings(tmp_path):
    ort = {"version": "1.30.0", "build": "ort.wasm.min.mjs", "executionProviders": ["wasm"], "numThreads": 8,
           "simd": "always", "proxy": False, "webgpuSessionError": None, "adapter": None, "sessionLog": ["x"]}
    (tmp_path / "ok.json").write_text(json.dumps({"settings": {"crossOriginIsolated": True, "ort": ort}}))
    rows = [{"file": "bad.json", "error": {"code": "timeout"}}, {"file": "ok.json", "error": None}]
    got = rq.runtime_summary(rows, tmp_path)
    assert got["crossOriginIsolated"] is True and got["ort"]["numThreads"] == 8 and "sessionLog" not in got["ort"]
    assert rq.runtime_summary(rows[:1], tmp_path) is None
