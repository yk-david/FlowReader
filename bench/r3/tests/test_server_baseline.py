"""T36 server_baseline.py: 가짜 어댑터(M)로 계약 형식·증거 요약을, 실제 Docling(R)으로 11쪽 샘플 기준선을 본다."""

import json
import struct
import zlib
from pathlib import Path

import pytest

import score
import server_baseline as sb
from app.parser.base import NoTextLayer, ParsedSegment, ParseFailed
from app.segments import _build_blocks

CONTRACT_KEYS = {"engine", "engineVersion", "settings", "documentId", "startPage", "endPage", "inputPages",
                 "processedPages", "blocks", "assets", "timings"}


def png(w, h):
    raw = b"".join(b"\0" + b"\xff" * (w * 3) for _ in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class FakeAdapter:
    def __init__(self, fail=None):
        self.calls = []
        self.fail = fail or {}

    def parse(self, path, start, end):
        self.calls.append((Path(path).name, start, end))
        if (start, end) in self.fail:
            raise self.fail[(start, end)]
        blocks = [{"page": start, "kind": "heading", "bbox": [0.1, 0.1, 0.5, 0.15], "text": "제목", "ref": "#/t/0"},
                  {"page": start, "kind": "figure", "bbox": [0.1, 0.2, 0.5, 0.4], "ref": "#/p/0",
                   "captionRefs": ["#/t/1"], "assetId": f"p{start}f0"},
                  {"page": start, "kind": "caption", "bbox": [0.1, 0.41, 0.5, 0.45], "text": "그림 1", "ref": "#/t/1"}]
        return ParsedSegment(blocks=blocks, figure_images={f"p{start}f0": png(40, 20)}, input_pages=end - start + 1,
                             processed_pages=list(range(start, end + 1)))


def test_c6_mock_png_size_and_hash_helpers():
    assert sb.png_size(png(40, 20)) == (40, 20)
    assert sb.png_size(b"not png") is None
    a = [{"b": 1, "a": "가"}]
    assert sb.blocks_sha256(a) == sb.blocks_sha256([{"a": "가", "b": 1}])
    assert sb.document_id(b"x") == __import__("hashlib").sha256(b"x").hexdigest()[:16]


def test_q_r3_g1_quality_1_mock_results_follow_contract_and_evidence_has_no_text(tmp_path):
    items = [i for i in score.load_inputs(["sample-11p"])]
    fake = FakeAdapter(fail={(6, 10): ParseFailed(), (11, 11): NoTextLayer()})
    sums = sb.run_quality_inputs(fake, items, tmp_path, "docling-x", {"do_ocr": False}, _build_blocks,
                                 (NoTextLayer, ParseFailed))
    assert [c[1:] for c in fake.calls] == [(1, 5), (6, 10), (11, 11)]  # 11–15 요청 → 11만
    r = json.loads((tmp_path / "sample-11p__1-5.json").read_text(encoding="utf-8"))
    assert CONTRACT_KEYS <= set(r)
    assert r["engine"] == "server-docling" and r["requestedRange"] == [1, 5]
    assert r["blocks"][1]["captionBlockId"] == r["blocks"][2]["blockId"]
    assert r["assets"] == [{"assetId": "p1f0", "width": 40, "height": 20,
                            "sha256": __import__("hashlib").sha256(png(40, 20)).hexdigest()}]
    assert (tmp_path / "assets" / "sample-11p__1-5" / "p1f0.png").is_file()
    e2 = json.loads((tmp_path / "sample-11p__6-10.json").read_text(encoding="utf-8"))
    assert e2["error"] == {"code": "parse_failed"} and e2["blocks"] == []
    e3 = json.loads((tmp_path / "sample-11p__11-11.json").read_text(encoding="utf-8"))
    assert e3["error"] == {"code": "no_text_layer"} and e3["requestedRange"] == [11, 15]
    dumped = json.dumps(sums, ensure_ascii=False)
    assert "제목" not in dumped and "그림 1" not in dumped  # 증거 요약에는 원문 없음
    assert sums[0]["blockCount"] == 3 and len(sums[0]["blocksSha256"]) == 64


def test_c6_mock_compare_manifests_detects_changed_hash():
    a = {"results": [{"file": "x.json", "blocksSha256": "1", "assets": [{"sha256": "a"}]}]}
    b = json.loads(json.dumps(a))
    assert sb.compare_manifests(a, b) == []
    b["results"][0]["assets"][0]["sha256"] = "b"
    assert sb.compare_manifests(a, b) == ["x.json"]


def test_c3_mock_error_inputs_follow_product_order(tmp_path):
    class ApiErr(Exception):
        def __init__(self, code):
            self.code = code

    def count(data):
        if b"ENC" in data:
            raise ApiErr("encrypted_pdf")
        return 3

    p = tmp_path / "x.pdf"
    p.write_bytes(b"%PDF-1.4")
    f = FakeAdapter(fail={(1, 3): NoTextLayer()})
    cl = lambda d, s=1, e=5: sb.classify_error_input(d, f, p, s, e, 10, count, ApiErr, NoTextLayer,  # noqa: E731
                                                     ParseFailed)
    assert cl(b"%PDF-" + b"x" * 6) == {"stage": "upload", "code": "file_too_large"}
    assert cl(b"%PDF-" + b"x" * 5)["code"] == "no_text_layer"  # 정확히 상한은 허용, 1–5 요청 → 1–3
    assert cl(b"hello")["code"] == "unsupported_file"
    assert cl(b"%PDF-ENC")["code"] == "encrypted_pdf"
    ok = cl(b"%PDF-1", 2, 2)
    assert ok["code"] == "ok" and ok["processedPages"] == [2]


@pytest.mark.real
def test_q_r3_g1_quality_1_real_server_baseline_11p_matches_answer_key(tmp_path):
    """실제 샘플 + 실제 Docling 2.157.0(검증된 설정, 어댑터 import만). 변환기 1회 생성, 3구간 약 10초(모델 캐시 있을 때)."""
    from app.parser import docling_adapter
    from app.parser_version import parser_version

    settings = sb.docling_settings()
    assert settings["do_ocr"] is False and settings["generate_picture_images"] is True
    assert parser_version() == "docling-2.157.0"
    items = score.load_inputs(["sample-11p"])
    sb.run_quality_inputs(docling_adapter.get_adapter(), items, tmp_path, parser_version(), settings, _build_blocks,
                          (NoTextLayer, ParseFailed))
    res = score.load_results(tmp_path, "sample-11p", score.load_answer("sample-11p"))
    assert res[(11, 11)]["processedPages"] == [11] and res[(11, 11)]["requestedRange"] == [11, 15]
    r = score.score_11p(res)
    assert r["allOk"] == 76 and r["figurePairsOk"] == 3 and r["exactMatch"]
    assert all(row["bboxOk"] and row["aspectOk"] for row in r["figureRows"])
