"""T52 원본 수집(`run_quality.py --save-raw`)·진단기(`diagnose.py`) 단위 테스트(M).

브라우저·서버·엔진·모델을 쓰지 않는다(합성 DoclingDocument·가짜 Bench). 실제 원본 대조(C2 R)·재실행(C3)·
진단표(C6 R)는 통합 단계의 `run_quality.py --save-raw`와 `diagnose.py`가 맡는다.
"""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

import diagnose as dg
import run_quality as rq
import score

HERE = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- 합성 DoclingDocument

def _prov(page, l, t, r, b):
    return [{"page_no": page, "bbox": {"l": l, "t": t, "r": r, "b": b, "coord_origin": "BOTTOMLEFT"}}]


def _doc(pages=(1,), extra_pic_children=(), second_pic_same_caption=False, caption_in_body=False):
    """그림 1(캡션 자식 texts/1, 그림 안 글 texts/2) + 본문 글 texts/0·texts/3. 쪽 크기 100×200."""
    texts = [
        {"self_ref": "#/texts/0", "parent": {"$ref": "#/body"}, "label": "text", "text": "Intro paragraph",
         "content_layer": "body", "prov": _prov(pages[0], 10, 190, 90, 170)},
        {"self_ref": "#/texts/1", "parent": {"$ref": "#/pictures/0"}, "label": "caption", "text": "Figure 1. A",
         "content_layer": "body", "prov": _prov(pages[0], 10, 100, 90, 90)},
        {"self_ref": "#/texts/2", "parent": {"$ref": "#/pictures/0"}, "label": "text", "text": "axis label",
         "content_layer": "body", "prov": _prov(pages[0], 20, 140, 30, 130)},
        {"self_ref": "#/texts/3", "parent": {"$ref": "#/body"}, "label": "text", "text": "After paragraph",
         "content_layer": "body", "prov": _prov(pages[0], 10, 80, 90, 60)},
        {"self_ref": "#/texts/4", "parent": {"$ref": "#/body"}, "label": "page_header", "text": "Header",
         "content_layer": "furniture", "prov": _prov(pages[0], 10, 199, 90, 195)},
    ]
    pic0 = {"self_ref": "#/pictures/0", "parent": {"$ref": "#/body"}, "label": "picture", "content_layer": "body",
            "children": [{"$ref": "#/texts/1"}, {"$ref": "#/texts/2"}] + [{"$ref": r} for r in extra_pic_children],
            "captions": [{"$ref": "#/texts/1"}], "prov": _prov(pages[0], 10, 160, 90, 110)}
    pics = [pic0]
    body_children = [{"$ref": "#/texts/0"}, {"$ref": "#/pictures/0"}]
    if second_pic_same_caption:
        pics.append({"self_ref": "#/pictures/1", "parent": {"$ref": "#/body"}, "label": "picture",
                     "content_layer": "body", "children": [], "captions": [{"$ref": "#/texts/1"}],
                     "prov": _prov(pages[0], 10, 60, 50, 40)})
        body_children.append({"$ref": "#/pictures/1"})
    if caption_in_body:  # 서버 Docling 모양: 캡션이 body 직속
        pic0["children"] = [{"$ref": "#/texts/2"}]
        texts[1]["parent"] = {"$ref": "#/body"}
        body_children.append({"$ref": "#/texts/1"})
    body_children.append({"$ref": "#/texts/3"})
    return {"schema_name": "DoclingDocument", "body": {"self_ref": "#/body", "children": body_children},
            "furniture": {"self_ref": "#/furniture", "children": [{"$ref": "#/texts/4"}]},
            "groups": [], "texts": texts, "pictures": pics, "tables": [],
            "pages": {str(p): {"page_no": p, "size": {"width": 100, "height": 200}} for p in pages}}


def _bb(l, t, r, b, w=100, h=200):
    return dg.norm_bbox({"l": l, "t": t, "r": r, "b": b, "coord_origin": "BOTTOMLEFT"}, w, h)


def _good_result(page=1, link=True):
    """DEC-321대로 손으로 쓴 기대 출력(어댑터 결과 모양): 글 → 그림 → 캡션(그림 자식) → 글."""
    blocks = [
        {"blockId": f"d:p{page}:b0", "kind": "paragraph", "readingOrder": 0, "page": page,
         "bbox": _bb(10, 190, 90, 170), "text": "Intro paragraph"},
        {"blockId": f"d:p{page}:b1", "kind": "figure", "readingOrder": 1, "page": page, "bbox": _bb(10, 160, 90, 110)},
        {"blockId": f"d:p{page}:b2", "kind": "caption", "readingOrder": 2, "page": page,
         "bbox": _bb(10, 100, 90, 90), "text": "Figure 1. A"},
        {"blockId": f"d:p{page}:b3", "kind": "paragraph", "readingOrder": 3, "page": page,
         "bbox": _bb(10, 80, 90, 60), "text": "After paragraph"},
    ]
    if link:
        blocks[1]["captionBlockId"] = blocks[2]["blockId"]
        blocks[2]["figureBlockId"] = blocks[1]["blockId"]
    return {"blocks": blocks, "processedPages": [page], "skippedItems": 1, "skippedPictureChildren": 1}


# ---------------------------------------------------------------- C2: 원본 규칙·연결 전수

def test_t52_c2_mock_walk_emits_caption_child_after_figure_and_counts_other_children():
    items, skipped = dg.walk_items(_doc())
    assert [(it["self_ref"], origin) for it, origin in items] == [
        ("#/texts/0", "body"), ("#/pictures/0", "body"), ("#/texts/1", "pictureChild"), ("#/texts/3", "body")]
    assert skipped == 1  # 그림 안 글(texts/2)은 내지 않고 센다, furniture(texts/4)는 순회 밖


def test_t52_c2_mock_check_links_all_ok_for_dec321_output():
    chk = dg.check_links(_doc(), _good_result())
    assert chk["sequenceOk"] and chk["countOk"] and chk["skippedOk"] and chk["sumOk"]
    assert chk["figuresWithCaptionRefs"] == 1 and chk["linksOk"] == 1
    assert chk["linksMissing"] == chk["linksWrong"] == 0 and chk["extraLinks"] == []
    assert chk["pictureChildCaptions"] == 1 and chk["expectedSkippedPictureChildren"] == 1


def test_t52_c2_mock_missing_wrong_and_extra_links_are_counted():
    miss = dg.check_links(_doc(), _good_result(link=False))
    assert miss["linksMissing"] == 1 and miss["linksOk"] == 0
    wrong = _good_result()
    wrong["blocks"][1]["captionBlockId"] = wrong["blocks"][3]["blockId"]
    assert dg.check_links(_doc(), wrong)["linksWrong"] == 1
    # captions 참조 없는 그림에 연결이 있으면(인접 추정 등) extraLinks
    d = _doc()
    d["pictures"][0]["captions"] = []
    extra = dg.check_links(d, _good_result())
    assert extra["extraLinks"] == ["d:p1:b1"] and extra["figuresWithCaptionRefs"] == 0


def test_t52_c2_mock_old_adapter_output_without_caption_block_fails_sequence():
    # T37 어댑터 모양: 그림 자식 캡션이 블록으로 안 나오고 건너뜀에도 없음 → 시퀀스·합 불일치
    old = _good_result(link=False)
    del old["blocks"][2]
    old.update({"skippedItems": 0, "skippedPictureChildren": None})
    chk = dg.check_links(_doc(), old)
    assert not chk["countOk"] and not chk["sequenceOk"] and not chk["skippedOk"] and not chk["sumOk"]


def test_t52_c2_mock_same_caption_ref_links_first_figure_only_and_no_duplicates():
    d = _doc(second_pic_same_caption=True)
    eb = dg.expected_blocks(d, {1: 1})["blocks"]
    assert [e["ref"] for e in eb].count("#/texts/1") == 1  # 중복 0
    res = _good_result()
    # 기대 순서: 글 → 그림 → 캡션(그림 자식) → 그림2 → 글
    res["blocks"].insert(3, {"blockId": "d:p1:b3", "kind": "figure", "readingOrder": 3, "page": 1,
                             "bbox": _bb(10, 60, 50, 40)})
    res["blocks"][4]["blockId"] = "d:p1:b4"
    chk = dg.check_links(d, res)
    assert chk["sequenceOk"], chk["sequenceMismatch"]
    rows = {r["ref"]: r for r in chk["linkRows"]}
    assert rows["#/pictures/0"]["ok"] and rows["#/pictures/0"]["captionBlockId"] == "d:p1:b2"
    assert rows["#/pictures/1"]["claimedByEarlier"] == ["#/texts/1"]
    assert rows["#/pictures/1"]["expectedCaptionBlockId"] is None and rows["#/pictures/1"]["ok"]


def test_t52_c2_mock_body_caption_unchanged_and_model_path_pages_renumbered():
    # body 직속 캡션(서버 모양)은 그대로 body 순서, 그림 자식 아님
    items, skipped = dg.walk_items(_doc(caption_in_body=True))
    assert ("#/texts/1", "body") in [(it["self_ref"], o) for it, o in items] and skipped == 1
    # 모델 경로: 원본 쪽 1..n → 결과 쪽(요청 6)
    d = _doc(pages=(1,))
    res = _good_result(page=6)
    res.update({"processedPages": [6], "rasterPages": [6]})
    assert dg.raw_page_map(d, res) == {1: 6}
    assert dg.check_links(d, res)["sequenceOk"]
    assert dg.raw_page_map(d, {"processedPages": [7, 8]}) is None


def test_t52_c2_mock_label_table_matches_adapter_js():
    js = (HERE / "web" / "adapter.js").read_text(encoding="utf-8")
    body = re.search(r"LABEL_KIND = Object\.freeze\(\{(.*?)\}\)", js, re.S).group(1)
    pairs = dict(re.findall(r"(\w+):\s*\"(\w+)\"", body))
    assert pairs == dg.LABEL_KIND


def test_t52_c2_mock_norm_bbox_matches_js_math_round():
    # Math.round(x) = floor(x + 0.5)(양수). Python round()는 짝수 반올림이라 쓰지 않는다
    assert dg._round4(0.00005) == 0.0001
    assert dg.norm_bbox({"l": 0, "t": 200, "r": 100, "b": 0}, 100, 200) == [0.0, 0.0, 1.0, 1.0]
    assert dg.norm_bbox({"l": 0, "t": 0, "r": 50, "b": 100, "coord_origin": "TOPLEFT"}, 100, 200) == [0, 0, 0.5, 0.5]


def test_t52_c2_mock_links_report_reference_hash_and_missing_raw(tmp_path):
    res_dir, ref_dir = tmp_path / "res", tmp_path / "ref"
    (res_dir / "raw").mkdir(parents=True)
    ref_dir.mkdir()
    raw_text = json.dumps(_doc(pages=(1,)), ensure_ascii=False)
    res = _good_result(page=1)
    res["requestedRange"] = [1, 5]
    (res_dir / "sample-11p__1-5.json").write_text(json.dumps(res), encoding="utf-8")
    (res_dir / "raw" / "sample-11p__1-5.json").write_bytes(raw_text.encode("utf-8"))
    (ref_dir / "sample-11p__1-5.raw0.json").write_bytes(raw_text.encode("utf-8"))
    rep = dg.links_report(res_dir, ref_dir, ["sample-11p"])
    row = rep["rows"][0]
    assert row["raw"]["sha256"] == hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
    assert row["referenceHashEqual"] is True and rep["summary"]["referenceCompared"] == ["sample-11p__1-5.json"]
    assert rep["summary"]["rawMissing"] == ["sample-11p__6-10.json", "sample-11p__11-11.json"]
    assert rep["summary"]["c2Ok"] is False  # 원본 없는 결과가 있으면 C2 입력 불충분
    (ref_dir / "sample-11p__1-5.raw0.json").write_bytes(b"{}")
    assert dg.links_report(res_dir, ref_dir, ["sample-11p"])["rows"][0]["referenceHashEqual"] is False


# ---------------------------------------------------------------- C2: run_quality --save-raw

class _FakeBench:
    label = "fake"

    def __init__(self, raw: str | None):
        self.raw, self.calls = raw, []

    def convert(self, url, s, e, doc_id, include_raw=False):
        self.calls.append(include_raw)
        res = {"documentId": "d", "startPage": s, "endPage": min(e, 11), "inputPages": 1, "processedPages": [s],
               "blocks": [{"blockId": "d:p1:b0", "kind": "paragraph", "page": s, "bbox": [0, 0, 1, 1],
                           "text": "x"}], "assets": []}
        if include_raw:
            res["rawDocument"] = self.raw
        return res, {"ok": True}


def test_t52_c2_mock_save_raw_writes_exact_bytes_and_strips_result(tmp_path):
    raw = '{"body":{},"texts":[],"pictures":[],"pages":{"1":{"page_no":1}},"name":"한글"}'
    rows: list = []
    (tmp_path / "a").mkdir()
    a = _FakeBench(raw)
    with_raw = rq.run_quality(a, tmp_path / "a", ["sample-11p"], True, rows)
    assert a.calls == [True, True, True]
    b = _FakeBench(raw)
    (tmp_path / "b").mkdir()
    no_raw = rq.run_quality(b, tmp_path / "b", ["sample-11p"])
    assert b.calls == [False, False, False]
    # 결과 파일·블록 해시는 --save-raw 없는 실행과 같다
    assert [r["blocksSha256"] for r in with_raw] == [r["blocksSha256"] for r in no_raw]
    for name in ("sample-11p__1-5.json", "sample-11p__6-10.json", "sample-11p__11-11.json"):
        assert "rawDocument" not in json.loads((tmp_path / "a" / name).read_text(encoding="utf-8"))
        data = (tmp_path / "a" / "raw" / name).read_bytes()
        assert data == raw.encode("utf-8")
    assert not (tmp_path / "b" / "raw").exists()
    assert [r["sha256"] for r in rows] == [hashlib.sha256(raw.encode("utf-8")).hexdigest()] * 3
    assert rows[0]["counts"] == {"texts": 0, "pictures": 0, "groups": 0, "tables": 0} and rows[0]["pages"] == [1]
    assert "한글" not in json.dumps(rows, ensure_ascii=False)  # 증거에는 해시·건수만


def test_t52_c2_mock_save_raw_null_raw_recorded_as_missing(tmp_path):
    rows: list = []
    (tmp_path / "o").mkdir()
    rq.run_quality(_FakeBench(None), tmp_path / "o", ["sample-11p"], True, rows)
    assert [r["present"] for r in rows] == [False] * 3 and "sha256" not in rows[0]
    assert list((tmp_path / "o" / "raw").iterdir()) == []


def test_t52_c2_mock_split_raw_and_compare_raw():
    r = {"blocks": [], "rawDocument": "{}"}
    assert rq.split_raw(r) == "{}" and "rawDocument" not in r
    assert rq.split_raw({"rawDocument": {"a": 1}}) is None and rq.split_raw(None) is None
    a = {"rawFiles": [{"file": "x", "sha256": "1"}, {"file": "y", "sha256": "2"}]}
    b = {"rawFiles": [{"file": "x", "sha256": "1"}, {"file": "y", "sha256": "3"}]}
    assert rq.compare_raw(a, a)["same"] and rq.compare_raw(a, b)["different"] == ["y"]
    assert rq.compare_raw(a, {}) is None


def test_t52_c2_mock_js_convert_sends_include_raw_only_when_asked():
    assert "includeRaw ? {url, start, end, docId, includeRaw: true} : {url, start, end, docId}" in rq.JS_CONVERT
    out = subprocess.run([sys.executable, str(HERE / "run_quality.py"), "--help"], capture_output=True, text=True,
                         timeout=60)
    assert out.returncode == 0 and "--save-raw" in out.stdout


# ---------------------------------------------------------------- C4: 변경 영향

def test_t52_c4_mock_impact_only_added_picture_child_captions():
    cur = _good_result()
    prev = {"blocks": [b for b in cur["blocks"] if b["kind"] != "caption"]}
    exp = dg.expected_blocks(_doc(), {1: 1})["blocks"]
    row = dg.impact_row(prev, cur, exp)
    assert row["addedPictureChildCaptions"] == 1 and row["restEqualPrev"] is True
    assert "캡션 블록 추가" in row["explanation"]
    changed = json.loads(json.dumps(prev))
    changed["blocks"][0]["text"] = "Intro paragrph"
    row2 = dg.impact_row(changed, cur, exp)
    assert row2["restEqualPrev"] is False and row2["diffFields"] == ["text"] and row2["firstDiffIndex"] == 0
    assert dg.impact_row(prev, prev, None)["blocksIdentical"] is True
    inf = dg.impact_row({"blocks": [], "inference": {"outputSha256": "a"}},
                        {"blocks": [], "inference": {"outputSha256": "b"}}, [])
    assert inf["inferenceSame"] is False


# ---------------------------------------------------------------- C6: 분류 규칙

def _order_row(**kw):
    row = {"segmentSequenceOk": True, "rasterSizeMismatchPages": [],
           "thisPath": {"before": {"failed": False, "blockIndex": 1}, "after": {"failed": False, "blockIndex": 0}}}
    row.update(kw)
    return row


def test_t52_c6_mock_classify_order_rules():
    assert dg.classify_order(_order_row(segmentSequenceOk=False), "fp32-webgpu")[0] == "어댑터"
    assert dg.classify_order(_order_row(rasterSizeMismatchPages=[7]), "int8-cpu")[0] == "벤치 실행기·래스터"
    # 모델 없는 경로에는 래스터가 없다
    assert dg.classify_order(_order_row(rasterSizeMismatchPages=[7]), "nomodel")[0] == "엔진 규칙 단계(docling.rs)"
    assert dg.classify_order(_order_row(), "fp32-webgpu")[0] == "엔진 규칙 단계(docling.rs)"
    same = {"before": {"failed": False, "blockIndex": 2}, "after": {"failed": False, "blockIndex": 2}}
    cls, _, tried = dg.classify_order(_order_row(thisPath=same, server={"ok": True}), "fp32-webgpu")
    assert cls == "미확정" and tried
    assert dg.classify_order(_order_row(thisPath=same, server={"ok": False}), "fp32-webgpu")[0] == "모델 출력(Heron)"
    fail = {"before": {"failed": True}, "after": {"failed": False, "blockIndex": 0}}
    hit_body = {"before": [{"ref": "#/texts/9", "label": "text", "layer": "body", "lcsRatio": 1.0}]}
    assert dg.classify_order(_order_row(thisPath=fail, rawHits=hit_body, emittedRefs=set()), "nomodel")[0] == "어댑터"
    hit_furn = {"before": [{"ref": "#/texts/9", "label": "page_header", "layer": "furniture", "lcsRatio": 1.0}]}
    assert dg.classify_order(_order_row(thisPath=fail, rawHits=hit_furn), "int8-cpu")[0] == "모델 출력(Heron)"
    cls, _, tried = dg.classify_order(_order_row(thisPath=fail, rawHits={}), "int8-cpu")
    assert cls == "미확정" and tried


def test_t52_c6_mock_classify_aspect_rules():
    base = {"pageSizeMatchesDisplay": True, "pdfRotation": 0, "rawAspectPt": 2.03, "aspectBbox": 2.031}
    assert dg.classify_aspect({**base, "pageSizeMatchesDisplay": False})[0] == "어댑터"
    assert dg.classify_aspect({**base, "pdfRotation": 90})[0] == "어댑터"
    assert dg.classify_aspect({**base, "aspectBbox": 2.2})[0] == "어댑터"
    cls, basis, tried = dg.classify_aspect({**base, "server": {"aspectErrBbox": 0.02}})
    assert cls == "미확정" and "서버 Docling도" in basis and tried


def test_t52_c6_mock_classify_suspect_rules_and_merged_window():
    ans = [("a", "alpha beta"), ("b", "gamma delta"), ("c", "epsilon zeta"), ("d", "eta theta"), ("e", "iota")]
    o = score._join([t for _, t in ans[:4]])
    mw = dg.merged_window(o, ans)
    assert mw["blocks"] == 4 and mw["ids"] == ["a", "b", "c", "d"]
    assert dg.merged_window("zzzz qqqq", ans) is None
    row = {"textLayerCov": 1.0, "mergedWindow": mw, "insideFigure": False, "serverBestCov": 0.4}
    assert dg.classify_suspect({**row, "rasterSizeMismatch": True}, "fp32-webgpu")[0] == "벤치 실행기·래스터"
    assert dg.classify_suspect(row, "fp32-webgpu")[0] == "미확정"
    assert dg.classify_suspect({**row, "serverBestCov": 0.95}, "fp32-webgpu")[0] == "모델 출력(Heron)"
    assert dg.classify_suspect(row, "nomodel")[0] == "엔진 규칙 단계(docling.rs)"
    inside = {"textLayerCov": 0.95, "mergedWindow": None, "insideFigure": True}
    assert dg.classify_suspect(inside, "int8-cpu")[0] == "모델 출력(Heron)"
    cls, _, tried = dg.classify_suspect({"textLayerCov": 0.3, "mergedWindow": None}, "int8-cpu")
    assert cls == "미확정" and tried


def test_t52_c6_mock_raster_pages_overrides_and_unknown_class_rejected():
    assert dg.raster_mismatch_pages({"sizeMismatches": [{"page": 7}, {"page": "x"}]}) == {7}
    assert dg.raster_mismatch_pages(None) == set()
    rows = [{"key": "k1", "autoClass": "미확정"}, {"key": "k2", "autoClass": "어댑터"}]
    dg.apply_overrides(rows, {"k1": {"class": "엔진 규칙 단계(docling.rs)", "note": "재실행 비교"}})
    assert rows[0]["class"] == "엔진 규칙 단계(docling.rs)" and rows[0]["classSource"] == "manual"
    assert rows[1]["classSource"] == "auto" and rows[1]["action"].startswith("이 작업에서")
    with pytest.raises(ValueError):
        dg.apply_overrides([{"key": "k", "autoClass": "미확정"}], {"k": {"class": "기타"}})
    assert set(dg.ACTIONS) == set(dg.CLASSES)


def test_t52_c6_mock_overlap_ratio():
    assert dg._overlap_ratio([0.1, 0.1, 0.2, 0.2], [0, 0, 1, 1]) == pytest.approx(1.0)
    assert dg._overlap_ratio([0.1, 0.1, 0.2, 0.2], [0.15, 0, 1, 1]) == pytest.approx(0.5)
    assert dg._overlap_ratio(None, [0, 0, 1, 1]) == 0.0


# ---------------------------------------------------------------- C7·C10: 채점 불변·쓰기 경계

def test_t52_c7_mock_compare_scores_ignores_new_fields_catches_changes():
    stored = {"documents": [{"docId": "a", "recall": 0.99, "verdict": {"orderOk": False}}], "protectedHashes": {"x": 1}}
    new = json.loads(json.dumps(stored))
    new["documents"][0]["diagExtra"] = [1, 2]  # 진단용 새 필드는 비교 밖
    new["protectedHashes"] = {"x": 2}
    assert dg.compare_scores(stored, new) == []
    new["documents"][0]["recall"] = 0.98
    new["documents"][0]["verdict"]["orderOk"] = True
    assert sorted(dg.compare_scores(stored, new)) == ["documents[0]/recall", "documents[0]/verdict/orderOk"]
    assert dg.compare_scores({"l": [1, 2]}, {"l": [1]}) == ["l (길이)"]
    assert dg.compare_scores({"k": 1}, {}) == ["/k (없음)"]


def test_t52_c10_mock_out_guard_refuses_samples_and_bench_out(tmp_path):
    for bad in (dg.ROOT / "samples" / "x", dg.HERE / "out" / "t52-x"):
        with pytest.raises(SystemExit):
            dg._guard_out(bad)
    dg._guard_out(tmp_path / "ok")


def test_t52_c9_mock_diagnose_help_runs_without_browser():
    out = subprocess.run([sys.executable, str(HERE / "diagnose.py"), "--help"], capture_output=True, text=True,
                         timeout=60)
    assert out.returncode == 0 and "--rescore-check" in out.stdout and "--raw-reference" in out.stdout
