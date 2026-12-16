"""T36 C7·C8: score.py 정규화·두 산식·대응표·그림 규칙 단위 테스트(가짜 출력, M).

인수 증거가 아니다(M). 실제 결과 채점은 run_quality/server_baseline 결과에 score.py를 돌린 R 기록이 본다.
"""

import builtins
import copy
import json
import random
import sys
import unicodedata
from pathlib import Path

import pytest

import score

ROOT = Path(__file__).resolve().parents[3]


# ---------------------------------------------------------------- 가짜 정답·출력

def fake_key():
    """2구간 4쪽 가짜 정답(RULES 형식 축약)."""
    blocks = [
        {"id": "h1", "page": 1, "column": "full", "kind": "heading", "readingOrder": 0, "text": "Intro title"},
        {"id": "p1", "page": 1, "column": "left", "kind": "paragraph", "readingOrder": 1,
         "text": "Alpha beta gamma delta epsilon."},
        {"id": "p2", "page": 1, "column": "right", "kind": "paragraph", "readingOrder": 2,
         "text": "0123456789 9876543210"},
        {"id": "f1", "page": 2, "column": "left", "kind": "figure", "readingOrder": 3, "captionId": "c1",
         "aspectRatio": 2.0},
        {"id": "c1", "page": 2, "column": "left", "kind": "caption", "readingOrder": 4, "captionOf": "f1",
         "text": "Figure 1. A wide chart"},
        {"id": "p3", "page": 2, "column": "right", "kind": "paragraph", "readingOrder": 5,
         "text": "Lambda mu nu xi omicron."},
        {"id": "h2", "page": 3, "column": "left", "kind": "heading", "readingOrder": 6, "text": "Second part"},
        {"id": "p4", "page": 3, "column": "left", "kind": "paragraph", "readingOrder": 7,
         "text": "Pi rho sigma tau upsilon."},
    ]
    return {
        "segments": [{"start": 1, "end": 2}, {"start": 3, "end": 4}],
        "pages": [{"page": p, "displaySizePt": [600.0, 800.0]} for p in (1, 2, 3, 4)],
        "blocks": blocks,
        "figurePairs": [{"figureKey": "fig1", "figureBlockId": "f1", "captionBlockId": "c1", "page": 2,
                         "captionPosition": "below", "captionText": "Figure 1. A wide chart", "aspectRatio": 2.0}],
        "orderPairs": [
            {"segment": [1, 2], "before": "h1", "after": "p1", "type": "column-change"},
            {"segment": [1, 2], "before": "p1", "after": "p2", "type": "column-change"},
            {"segment": [1, 2], "before": "p2", "after": "p3", "type": "page-change"},
            {"segment": [3, 4], "before": "h2", "after": "p4", "type": "same-column"},
        ],
        "unsupported": [{"id": "tab1", "type": "table", "page": 3, "column": "left", "afterBlockId": "p4",
                         "texts": ["Cell A", "Cell B"]}],
    }


def blk(bid, kind, page, text=None, bbox=(0.1, 0.1, 0.4, 0.2), **kw):
    b = {"blockId": bid, "kind": kind, "page": page, "bbox": list(bbox), "readingOrder": 0}
    if text is not None:
        b["text"] = text
    b.update(kw)
    return b


def perfect_results(key=None):
    """정답과 같은 출력. 그림 bbox: 폭 0.4×600=240, 높이 0.15×800=120 → 비율 2.0."""
    key = key or fake_key()
    out = {}
    for seg in key["segments"]:
        s, e = seg["start"], seg["end"]
        blocks = []
        for b in sorted(key["blocks"], key=lambda x: x["readingOrder"]):
            if not s <= b["page"] <= e:
                continue
            if b["kind"] == "figure":
                blocks.append(blk("o-" + b["id"], "figure", b["page"], bbox=(0.1, 0.1, 0.5, 0.25),
                                  assetId="a1", captionBlockId="o-" + b["captionId"]))
            else:
                blocks.append(blk("o-" + b["id"], b["kind"], b["page"], b["text"]))
        for i, b in enumerate(blocks):
            b["readingOrder"] = i
        out[(s, e)] = {"blocks": blocks, "assets": [{"assetId": "a1", "width": 200, "height": 100}],
                       "inputPages": e - s + 1, "processedPages": list(range(s, e + 1))}
    return out


# ---------------------------------------------------------------- 정규화·LCS

def test_c8_mock_normalize_nfc_whitespace_strip_matches_answer_tool():
    decomposed = unicodedata.normalize("NFD", "한글 문단")
    assert score.normalize(decomposed) == "한글 문단"
    assert score.normalize("  a \tb\n\r\nc  ") == "a b c"
    assert score.normalize(None) == ""
    assert score.squash(" Fig 1.\n A ") == "Fig1.A"
    sys.path.insert(0, str(ROOT / "samples" / "r3" / "tools"))
    import make_r3_answers  # 기준 구현(RULES §2)

    for s in ["  a　b ", decomposed + "\n x", "Tab\there em"]:
        assert score.normalize(s) == make_r3_answers.normalize(s)


def test_c8_mock_lcs_bitparallel_equals_dp():
    rng = random.Random(36)
    alphabet = "abc가나 "
    for _ in range(300):
        a = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 30)))
        b = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 30)))
        assert score.lcs_len(a, b) == score.lcs_len_dp(a, b), (a, b)


def test_c8_mock_first_match_pos_is_earliest_optimal_alignment():
    assert score.first_match_pos("abc", "xxabcabc") == 2
    assert score.first_match_pos("ab", "a_b_ab") == 0
    assert score.first_match_pos("zz", "abc") is None
    # c[0]='b'는 a에 있지만 최적(2) 정렬의 첫 글자가 될 수 없다
    assert score.first_match_pos("ab", "bab") == 1


# ---------------------------------------------------------------- 재현율·순서쌍(K2)

def test_q_r3_g1_quality_1_mock_perfect_output_scores_100():
    key = fake_key()
    r = score.score_document("fake", key, perfect_results(key))
    assert r["recall"] == 1.0
    assert r["orderAccuracy"] == 1.0
    assert r["figurePairsOk"] == 1 and r["verdict"]["aspectOk"] and r["verdict"]["bboxOk"]
    assert r["generationSuspects"] == []
    assert r["status"] == "통과"


def test_q_r3_g1_quality_1_mock_recall_counts_missing_chars_exactly():
    key = fake_key()
    res = perfect_results(key)
    res[(1, 2)]["blocks"] = [b for b in res[(1, 2)]["blocks"] if b["blockId"] != "o-p2"]
    r = score.score_document("fake", key, res)
    total = sum(len(score.normalize(b["text"])) for b in key["blocks"] if b.get("text"))
    missing = len("0123456789 9876543210") - score.lcs_len(
        "0123456789 9876543210", "Figure 1. A wide chart Lambda mu nu xi omicron.")
    best = max(score.lcs_len("0123456789 9876543210", c["text"])
               for c in score.build_candidates([score.normalize(b["text"]) for b in res[(1, 2)]["blocks"]
                                                if b.get("text")]))
    assert r["recallDen"] == total
    assert r["recallNum"] == total - (len("0123456789 9876543210") - best)
    assert missing >= len("0123456789 9876543210") - best
    assert r["recall"] < 1.0
    # p2는 대응 실패(<0.5)라 p1→p2, p2→p3 두 쌍이 틀림
    assert "p2" in r["matchFailures"]
    assert r["orderPairsOk"] == 2


def test_q_r3_g1_quality_1_mock_split_block_recovered_by_join_candidate():
    key = fake_key()
    res = perfect_results(key)
    blocks = res[(1, 2)]["blocks"]
    i = next(k for k, b in enumerate(blocks) if b["blockId"] == "o-p1")
    blocks[i:i + 1] = [blk("o-p1a", "paragraph", 1, "Alpha beta gamma"), blk("o-p1b", "paragraph", 1,
                                                                               "delta epsilon.")]
    r = score.score_document("fake", key, res)
    assert r["recall"] == 1.0
    assert r["orderAccuracy"] == 1.0


def test_q_r3_g1_quality_1_mock_swapped_columns_break_order_pairs():
    key = fake_key()
    res = perfect_results(key)
    b = res[(1, 2)]["blocks"]
    i1 = next(k for k, x in enumerate(b) if x["blockId"] == "o-p1")
    i2 = next(k for k, x in enumerate(b) if x["blockId"] == "o-p2")
    b[i1], b[i2] = b[i2], b[i1]
    r = score.score_document("fake", key, res)
    assert r["recall"] == 1.0
    bad = {(p["before"], p["after"]) for p in r["orderPairRows"] if not p["ok"]}
    assert ("p1", "p2") in bad
    assert r["orderAccuracy"] < 1.0 and r["status"] == "미달"


def test_c8_mock_tie_break_count_then_start_and_positions():
    # 같은 LCS면 이어 붙인 수가 적은 후보, 그다음 시작 번호가 작은 후보(RULES §3, DEC-290)
    m = score.match_answer_blocks([("x", "cat")], ["cat", "cat"])
    assert (m["x"]["start"], m["x"]["count"]) == (0, 1)
    # 대상 블록을 끝에 포함한 앞쪽 3블록 후보(0,3)보다 단일 블록(2,1)이 먼저 뽑힌다(DEC-290이 고친 결함)
    m = score.match_answer_blocks([("x", "dog")], ["a d", "o", "dog"])
    assert (m["x"]["start"], m["x"]["count"]) == (2, 1)
    assert m["x"]["pos"] == (2, 0)
    # 단일 블록끼리 같으면 시작 번호가 작은 것, 2블록 후보만 최대면 2블록
    m = score.match_answer_blocks([("x", "ab cd")], ["zz", "ab", "cd", "ab cd"])
    assert (m["x"]["start"], m["x"]["count"]) == (3, 1)
    m = score.match_answer_blocks([("x", "ab cd")], ["ab", "cd", "zz"])
    assert (m["x"]["start"], m["x"]["count"]) == (0, 2)


def test_c8_mock_match_failure_threshold_half():
    m = score.match_answer_blocks([("x", "abcdefgh")], ["abcd"])  # LCS 4 = 0.5×8 → 대응
    assert not m["x"]["failed"]
    m = score.match_answer_blocks([("x", "abcdefgh")], ["abc"])  # 3 < 4 → 실패
    assert m["x"]["failed"]


def test_c8_mock_equal_position_is_wrong_pair():
    key = fake_key()
    key["orderPairs"] = [{"segment": [3, 4], "before": "h2", "after": "h2", "type": "same-column"}]
    r = score.score_document("fake", key, perfect_results(key))
    assert r["orderPairsOk"] == 0


# ---------------------------------------------------------------- 그림–캡션·비율·좌표(K4)

def test_q_r3_g1_quality_1_mock_figure_adjacent_link_when_no_explicit():
    key = fake_key()
    res = perfect_results(key)
    fig = next(b for b in res[(1, 2)]["blocks"] if b["kind"] == "figure")
    del fig["captionBlockId"]
    row = score.score_document("fake", key, res)["figureRows"][0]
    assert row["pairOk"] and row["linkMethod"] == "adjacent"


def test_q_r3_g1_quality_1_mock_figure_wrong_caption_page_or_count_fails():
    key = fake_key()
    res = perfect_results(key)
    cap = next(b for b in res[(1, 2)]["blocks"] if b["blockId"] == "o-c1")
    cap["text"] = "Figure 2. Other"
    assert not score.score_document("fake", key, res)["figureRows"][0]["pairOk"]
    res = perfect_results(key)
    next(b for b in res[(1, 2)]["blocks"] if b["blockId"] == "o-c1")["page"] = 1
    assert not score.score_document("fake", key, res)["figureRows"][0]["captionPageOk"]
    res = perfect_results(key)
    res[(1, 2)]["blocks"].append(blk("o-extra", "figure", 2))
    row = score.score_document("fake", key, res)["figureRows"][0]
    assert not row["pairOk"] and row["reason"].startswith("figure_count_on_page")


def test_q_r3_g1_quality_1_mock_aspect_tolerance_and_bbox_range():
    key = fake_key()
    res = perfect_results(key)
    fig = next(b for b in res[(1, 2)]["blocks"] if b["kind"] == "figure")
    fig["bbox"] = [0.1, 0.1, 0.5 + 0.4 * 0.0099, 0.25]  # 좌표 비율 오차 0.99%
    row = score.score_document("fake", key, res)["figureRows"][0]
    assert row["aspectOk"]
    res[(1, 2)]["assets"][0]["width"] = 203  # 픽셀 비율 1.5% 초과 → 둘 다 있으면 둘 다 맞아야 통과
    row = score.score_document("fake", key, res)["figureRows"][0]
    assert not row["aspectOk"]
    fig["bbox"] = [0.1, 0.1, 1.2, 0.25]
    r = score.score_document("fake", key, res)
    assert not r["figureRows"][0]["bboxOk"] and not r["verdict"]["bboxOk"]
    assert score.bbox_ok([0, 0, 1, 1]) and not score.bbox_ok([0.5, 0, 0.5, 1]) and not score.bbox_ok(None)


# ---------------------------------------------------------------- 생성 의심·미지원·실패 문서

def test_q_r3_g1_quality_1_mock_generated_text_is_suspect_unsupported_text_is_not():
    key = fake_key()
    res = perfect_results(key)
    res[(3, 4)]["blocks"].append(blk("o-tab", "paragraph", 3, "Cell A Cell B"))
    r = score.score_document("fake", key, res)
    assert r["generationSuspects"] == []
    assert r["unsupported"][0]["result"] == "원문 글자"
    res[(3, 4)]["blocks"].append(blk("o-gen", "paragraph", 3, "Completely invented summary sentence here."))
    r = score.score_document("fake", key, res)
    assert len(r["generationSuspects"]) == 1
    assert r["status"].startswith("판정 보류")
    assert "text" not in r["generationSuspects"][0]  # 증거에는 해시·글자 수만


def test_q_r3_g1_quality_1_mock_failed_segment_marks_failed_document():
    key = fake_key()
    res = perfect_results(key)
    res[(3, 4)] = {"blocks": [], "error": {"code": "timeout"}}
    r = score.score_document("fake", key, res)
    assert r["status"] == "실패 문서" and r["failedSegments"] == {"3-4": "timeout"}
    # 실패 구간은 재현율 분모에 넣지 않는다(0으로 합치지 않음)
    assert r["recallDen"] == sum(len(score.normalize(b["text"])) for b in key["blocks"]
                                 if b.get("text") and b["page"] <= 2)
    res[(3, 4)] = None
    assert score.score_document("fake", key, res)["failedSegments"] == {"3-4": "missing"}
    res[(3, 4)] = {"blocks": []}
    assert score.score_document("fake", key, res)["failedSegments"] == {"3-4": "empty_output"}


def test_q_r3_g1_quality_1_mock_unsupported_omitted_or_partial():
    key = fake_key()
    res = perfect_results(key)
    assert score.score_document("fake", key, res)["unsupported"][0]["result"] == "생략"
    res[(3, 4)]["blocks"].append(blk("o-tab", "paragraph", 3, "Cell A"))
    assert score.score_document("fake", key, res)["unsupported"][0]["result"] == "부분"


# ---------------------------------------------------------------- 11쪽 샘플 전수 대조(K1)

def _perfect_11p():
    key = score.load_answer("sample-11p")
    by_id = {b["id"]: b for b in key["blocks"]}
    out = {}
    for seg in key["segments"]:
        s, e = seg["start"], seg["end"]
        blocks = []
        for b in sorted(key["blocks"], key=lambda x: x["readingOrder"]):
            if not s <= b["page"] <= e:
                continue
            if b["kind"] == "figure":
                blocks.append(blk("o-" + b["id"], "figure", b["page"], bbox=(0.5, 0.05, 0.9, 0.2),
                                  captionBlockId="o-" + b["captionId"]))
            else:
                blocks.append(blk("o-" + b["id"], b["kind"], b["page"], b["text"]))
        out[(s, e)] = {"blocks": blocks, "assets": [], "inputPages": e - s + 1,
                       "processedPages": list(range(s, e + 1))}
    assert len(by_id) == 76
    return out


FAKE_SOURCE = {"aspects": {"fig-1": 1.0, "fig-2": 1.0, "fig-3": 1.0}, "sizes": {p: (100.0, 100.0)
                                                                                for p in range(1, 12)}}


def test_q_r3_g1_quality_1_mock_11p_exact_output_all_76_match():
    r = score.score_11p(_perfect_11p(), FAKE_SOURCE)
    assert r["answerBlocks"] == 76 and r["allOk"] == 76 and r["mismatch"] == 0
    assert r["figurePairsOk"] == 3 and r["exactMatch"]
    assert all(s["processedMatchesRequest"] for s in r["segments"])


def test_q_r3_g1_quality_1_mock_11p_mismatches_counted_per_field():
    res = _perfect_11p()
    b = res[(1, 5)]["blocks"]
    b[1], b[2] = b[2], b[1]  # 순서 바꿈
    b[3]["text"] = b[3]["text"] + " 덧붙임"  # 텍스트 불일치
    b[4]["kind"] = "heading"  # 종류 불일치
    res[(11, 11)]["processedPages"] = [11, 12]
    r = score.score_11p(res, FAKE_SOURCE)
    assert r["textOk"] == 75 and r["kindOk"] == 75 and r["orderOk"] == 75
    assert r["pageOk"] == 76 and not r["exactMatch"]
    assert not r["segments"][2]["processedMatchesRequest"]
    rows = {x["id"]: x for x in r["rows"]}
    assert rows["p01-b002"]["mappedTo"] == "o-p01-b002"  # 대응표


def test_q_r3_g1_quality_1_mock_11p_source_aspects_from_pdf_objects():
    src = score.source_aspects_11p()  # pypdfium2로 원본 그림 객체 경계(파서 아님)
    assert set(src["aspects"]) == {"fig-1", "fig-2", "fig-3"}
    assert all(1.0 < v < 2.5 for v in src["aspects"].values())


# ---------------------------------------------------------------- C7 채점 독립성

def test_c7_mock_score_opens_answers_read_only_and_hashes_unchanged(tmp_path, monkeypatch):
    before = score.protected_hashes()
    results = tmp_path / "res"
    results.mkdir()
    for (s, e), r in _perfect_11p().items():
        (results / score.result_name("sample-11p", s, e)).write_text(json.dumps(r), encoding="utf-8")
    opened = []
    real_open = builtins.open

    def spy(file, mode="r", *a, **kw):
        opened.append((str(file), mode))
        return real_open(file, mode, *a, **kw)

    monkeypatch.setattr(builtins, "open", spy)
    out = tmp_path / "out"
    rc = score.main(["--results", str(results), "--out", str(out), "--docs", "sample-11p,ko-a"])
    monkeypatch.setattr(builtins, "open", real_open)
    assert rc == 0
    protected = {str(ROOT / p) for p in before}
    touched = [(f, m) for f, m in opened if str(Path(f).resolve()) in protected]
    assert touched and all(m == "rb" for _, m in touched)
    assert all(m in ("r", "rb") for f, m in opened if str(Path(f).resolve()).startswith(str(ROOT / "samples")))
    assert score.protected_hashes() == before
    data = json.loads((out / "score.json").read_text(encoding="utf-8"))
    assert data["protectedHashesUnchanged"] is True
    assert data["sample11p"]["allOk"] == 76
    assert data["documents"][0]["status"] == "실패 문서"  # ko-a 결과 없음 → missing


def test_c8_mock_load_inputs_requests_and_truncation():
    items = score.load_inputs()
    s11 = [(i["requestStart"], i["requestEnd"], i["start"], i["end"]) for i in items if i["docId"] == "sample-11p"]
    assert s11 == [(1, 5, 1, 5), (6, 10, 6, 10), (11, 15, 11, 11)]
    assert len([i for i in items if i["docId"] != "sample-11p"]) == 14  # T35 구간 14개
    assert {i["docId"] for i in items} == {"sample-11p", *score.R3_DOCS}
    assert copy.deepcopy(items[0])["pdf"].is_file()
