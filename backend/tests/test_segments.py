"""T05 구간 변환 API·세션 캐시 테스트.

이름의 real = 실제 샘플 PDF + 실제 Docling(@pytest.mark.real, 세션 공유 파서 출력), mock = 가짜 어댑터(인수 증거 아님).
정답표(samples/sample-11p.answer.json)는 읽기만 한다.

계층: 마커 없음 = unit(Docling 미사용, 가짜 파서 주입), `real` = 실제 샘플 PDF + 실제 Docling.
real 테스트는 변환기 인스턴스와 "입력 -> 파서 출력" 결과를 세션에서 공유한다(conftest.RealParseMemo).
API·캐시·로그·세션 폴더는 테스트마다 새로 만든다.
"""

import json
import re
import tempfile
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import documents, segments
from app.main import app
from app.parser import docling_adapter
from app.parser.base import ParsedSegment, ParseFailed

from conftest import REAL_STATS

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples"
KEY = json.loads((SAMPLES / "sample-11p.answer.json").read_text(encoding="utf-8"))
ALLOWED_LOG_KEYS = {
    "ts", "event", "documentId", "totalPages", "start", "end", "inputPages", "processedPages",
    "parserVersion", "code", "elapsedMs", "blockCount", "skippedItems", "source",
}  # 14개(DEC-055·385)
ALLOWED_EVENTS = {"open", "segment_request", "parse", "cache_hit", "parse_failed", "prefetch_skipped"}
TOP_KEYS = {"documentId", "startPage", "endPage", "status", "cacheHit", "noTextPages", "blocks"}


def ns(s):
    return re.sub(r"\s+", "", s or "")


# ---------- 공용 헬퍼 ----------

def assert_matches_answer_key(body, s, e):
    """응답 구간 [s,e]의 모든 블록을 정답표와 대조한다(Q-FR002-1, DEC-027·051)."""
    doc_id = body["documentId"]
    exp = [b for b in KEY["blocks"] if s <= b["page"] <= e]
    before = sum(1 for b in KEY["blocks"] if b["page"] < s)
    got = body["blocks"]
    assert len(got) == len(exp)
    id_to_index = {b["id"]: i for i, b in enumerate(exp)}
    in_page = {}
    seen_ids = set()
    for i, (g, x) in enumerate(zip(got, exp)):
        assert g["kind"] == x["kind"], i
        assert g["page"] == x["page"], i
        assert g["readingOrder"] == i
        assert g["readingOrder"] + before == x["readingOrder"], i
        n = in_page.get(x["page"], 0)
        in_page[x["page"]] = n + 1
        assert g["blockId"] == f"{doc_id}:p{x['page']}:b{n}", i
        assert g["blockId"] not in seen_ids
        seen_ids.add(g["blockId"])
        if x["kind"] == "figure":
            assert "text" not in g
        else:
            assert ns(g["text"]) == ns(x["text"]), i
        x0, y0, x1, y1 = g["bbox"]
        assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1, (i, g["bbox"])
        if x["column"] == "left":
            assert x1 <= 0.53, (i, g["bbox"])
        elif x["column"] == "right":
            assert x0 >= 0.47, (i, g["bbox"])
        if x["kind"] == "figure":
            cap = exp[id_to_index[x["captionId"]]]
            ci = id_to_index[x["captionId"]]
            assert g["captionBlockId"] == got[ci]["blockId"]
            assert got[ci]["figureBlockId"] == g["blockId"]
            assert ns(got[ci]["text"]) == ns(cap["text"])
            assert g["bbox"][3] <= got[ci]["bbox"][1] + 0.01
        elif x["kind"] == "caption":
            assert got[id_to_index[x["captionOf"]]]["captionBlockId"] == g["blockId"]
        if x["kind"] != "figure":
            assert "captionBlockId" not in g
        if x["kind"] != "caption":
            assert "figureBlockId" not in g


def upload(client, path: Path):
    r = client.post(
        "/api/documents", files={"file": (path.name, path.read_bytes(), "application/pdf")}
    )
    assert r.status_code == 201, r.text
    return r.json()


def seg(client, doc_id, start, end):
    return client.post(f"/api/documents/{doc_id}/segments", json={"startPage": start, "endPage": end})


def events(client, doc_id):
    return client.get(f"/api/documents/{doc_id}/log").json()["events"]


def of(evs, name):
    return [e for e in evs if e["event"] == name]


def assert_error(r, status, code):
    assert r.status_code == status
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code


def doc_dir_names(client, doc_id):
    return {p.name for p in (client.session_dir / doc_id).iterdir()}


def make_client(tmp_path, monkeypatch):
    base = tmp_path / "tmp"
    base.mkdir(exist_ok=True)
    monkeypatch.setattr(tempfile, "tempdir", str(base))


# ---------- 가짜 어댑터 ----------

class FakeAdapter:
    def __init__(self, delay=0.0, fail_first=0, fail_exc=None):
        self.calls = []
        self.delay = delay
        self.fail_first = fail_first
        self.fail_exc = fail_exc
        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()

    def parse(self, source_pdf_path, start, end):
        with self._lock:
            self.calls.append((start, end))
            n = len(self.calls)
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            time.sleep(self.delay)
            if n <= self.fail_first:
                raise self.fail_exc or ParseFailed()
            blocks = []
            for p in range(start, end + 1):
                for k in range(2):
                    blocks.append({
                        "page": p, "kind": "paragraph", "bbox": [0.1, 0.1 + 0.2 * k, 0.9, 0.2 + 0.2 * k],
                        "text": f"fake {p}-{k}",
                    })
            return ParsedSegment(
                blocks=blocks, input_pages=end - start + 1,
                processed_pages=list(range(start, end + 1)), skipped_items=0, no_text_pages=[],
            )
        finally:
            with self._lock:
                self.active -= 1


@pytest.fixture
def client(tmp_path, monkeypatch):
    make_client(tmp_path, monkeypatch)
    with TestClient(app) as c:
        c.session_dir = documents._session_dir
        yield c


@pytest.fixture
def fake(monkeypatch):
    f = FakeAdapter()
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    return f



# ---------- Real ----------

@pytest.fixture
def rc(client, real_memo, monkeypatch):
    """실제 파서 출력(세션 공유 메모)을 주입한 새 앱 상태. 캐시·세션 폴더·로그는 테스트마다 새로 만든다."""
    monkeypatch.setattr(segments, "get_adapter", lambda: real_memo)
    return client


def _strip(b):
    return {k: v for k, v in b.items() if k != "cacheHit"}


@pytest.mark.real
def test_q_fr002_1_real_segments_1_5_and_6_10_match_answer_key(rc):
    up = upload(rc, SAMPLES / "sample-11p.pdf")
    d = up["documentId"]
    r1 = seg(rc, d, 1, 5)
    assert r1.status_code == 200
    b1 = r1.json()
    assert set(b1) == TOP_KEYS and b1["status"] == "done" and b1["cacheHit"] is False
    assert (b1["startPage"], b1["endPage"]) == (1, 5) and b1["noTextPages"] == []
    assert len(b1["blocks"]) == 39
    assert_matches_answer_key(b1, 1, 5)
    log1 = events(rc, d)
    assert [e["event"] for e in log1] == ["open", "segment_request", "parse"]
    assert (log1[1]["start"], log1[1]["end"]) == (1, 5)
    p = log1[2]
    assert p["inputPages"] == 5 and p["processedPages"] == [1, 2, 3, 4, 5]
    assert p["parserVersion"] == up["parserVersion"]
    assert p["blockCount"] == 39 and p["skippedItems"] == 0 and isinstance(p["elapsedMs"], int)

    r2 = seg(rc, d, 6, 10)
    b2 = r2.json()
    assert r2.status_code == 200 and b2["cacheHit"] is False and len(b2["blocks"]) == 34
    assert_matches_answer_key(b2, 6, 10)
    parses = of(events(rc, d), "parse")
    assert len(parses) == 2
    assert parses[1]["processedPages"] == [6, 7, 8, 9, 10] and parses[1]["inputPages"] == 5
    assert {x for e in parses for x in e["processedPages"]} == set(range(1, 11))
    assert not any(11 in e["processedPages"] for e in parses)

    r3 = seg(rc, d, 1, 5).json()
    assert r3["cacheHit"] is True and _strip(r3) == _strip(b1)
    l3 = events(rc, d)
    assert len(of(l3, "parse")) == 2 and len(of(l3, "cache_hit")) == 1
    ch = of(l3, "cache_hit")[0]
    assert (ch["start"], ch["end"]) == (1, 5)


@pytest.mark.real
def test_q_nf_scale_1_real_range_errors_then_11_15_truncated(rc):
    d = upload(rc, SAMPLES / "sample-11p.pdf")["documentId"]
    bad = [
        {"startPage": 12, "endPage": 16}, {"startPage": 0, "endPage": 3}, {"startPage": 5, "endPage": 2},
        {"startPage": "1", "endPage": 5}, {"startPage": 1.5, "endPage": 5}, {"startPage": True, "endPage": 5},
        {"startPage": 1}, {"endPage": 3}, {}, [1, 5], "x", None,
    ]
    resp = [rc.post(f"/api/documents/{d}/segments", json=b) for b in bad]
    resp.append(rc.post(f"/api/documents/{d}/segments", content=b"not json",
                        headers={"content-type": "application/json"}))
    resp.append(rc.post(f"/api/documents/{d}/segments"))
    for r in resp:
        assert_error(r, 400, "range_invalid")
    log = events(rc, d)
    assert of(log, "parse") == []
    reqs = [(e["start"], e["end"]) for e in of(log, "segment_request")]
    assert (12, 16) in reqs and (0, 3) in reqs and (5, 2) in reqs
    r = seg(rc, d, 11, 15)
    assert r.status_code == 200
    b = r.json()
    assert (b["startPage"], b["endPage"]) == (11, 11) and len(b["blocks"]) == 3
    assert_matches_answer_key(b, 11, 11)
    assert len({x["blockId"] for x in b["blocks"]}) == 3
    log = events(rc, d)
    ps = of(log, "parse")
    assert len(ps) == 1 and ps[0]["processedPages"] == [11] and ps[0]["inputPages"] == 1
    assert (ps[0]["start"], ps[0]["end"]) == (11, 11)
    assert [e["end"] for e in of(log, "segment_request") if e["start"] == 11] == [15]
    assert seg(rc, d, 11, 15).json()["cacheHit"] is True


@pytest.mark.real
def test_q_fr003_4_real_segment_6_15_truncated_bundle_matches_answer_key(rc):
    d = upload(rc, SAMPLES / "sample-11p.pdf")["documentId"]
    r = seg(rc, d, 6, 15)
    assert r.status_code == 200
    b = r.json()
    assert (b["startPage"], b["endPage"]) == (6, 11) and len(b["blocks"]) == 37
    assert_matches_answer_key(b, 6, 11)
    evs = events(rc, d)
    p = of(evs, "parse")
    assert len(p) == 1 and p[0]["inputPages"] == 6 and p[0]["processedPages"] == [6, 7, 8, 9, 10, 11]
    assert (p[0]["start"], p[0]["end"]) == (6, 11)
    assert [(e["start"], e["end"]) for e in of(evs, "segment_request")] == [(6, 15)]
    assert seg(rc, d, 6, 11).json()["cacheHit"] is True
    assert len(of(events(rc, d), "parse")) == 1


@pytest.mark.real
def test_q_nf_data_1_real_parser_version_change_reparses(rc, monkeypatch):
    d = upload(rc, SAMPLES / "sample-11p.pdf")["documentId"]
    assert seg(rc, d, 11, 11).json()["cacheHit"] is False
    real_version = segments.parser_version
    monkeypatch.setattr(segments, "parser_version", lambda: "docling-test-other")
    b = seg(rc, d, 11, 11).json()
    assert b["cacheHit"] is False
    assert_matches_answer_key(b, 11, 11)
    ps = of(events(rc, d), "parse")
    assert len(ps) == 2 and ps[-1]["parserVersion"] == "docling-test-other" and ps[-1]["processedPages"] == [11]
    monkeypatch.setattr(segments, "parser_version", real_version)
    assert seg(rc, d, 11, 11).json()["cacheHit"] is True
    assert len(of(events(rc, d), "parse")) == 2


@pytest.mark.real
def test_q_fr002_1_real_assets_png_and_log_security(rc):
    d = upload(rc, SAMPLES / "sample-11p.pdf")["documentId"]
    figs = []
    for s, e in ((1, 5), (6, 10)):
        figs += [b for b in seg(rc, d, s, e).json()["blocks"] if b["kind"] == "figure"]
    assert sorted(b["assetId"] for b in figs) == ["p2f0", "p4f0", "p8f0"]
    before = events(rc, d)
    for a in ("p2f0", "p4f0", "p8f0"):
        r = rc.get(f"/api/documents/{d}/assets/{a}")
        assert r.status_code == 200 and r.headers["content-type"] == "image/png"
        assert r.content[:8] == b"\x89PNG\r\n\x1a\n"
        assert int.from_bytes(r.content[16:20], "big") > 0 and int.from_bytes(r.content[20:24], "big") > 0
    for a in ("p9f9", "P2F0", "p2f0.png", "..%2Fx", "../x"):
        r = rc.get(f"/api/documents/{d}/assets/{a}")
        assert r.status_code == 404 and set(r.json()) == {"error"}
        assert r.json()["error"]["code"] in {"asset_not_found", "document_not_found"}
    for a in ("p9f9", "P2F0", "p2f0.png"):
        assert_error(rc.get(f"/api/documents/{d}/assets/{a}"), 404, "asset_not_found")
    assert_error(rc.get("/api/documents/0123456789abcdef/assets/p2f0"), 404, "document_not_found")
    assert events(rc, d) == before  # 자산 요청은 이벤트를 만들지 않는다
    assert sorted(p.name for p in (rc.session_dir / d / "assets").iterdir()) == ["p2f0.png", "p4f0.png", "p8f0.png"]
    assert doc_dir_names(rc, d) <= {"source.pdf", "convert.log.jsonl", "assets"}
    # 로그 보안(Q-NF-SEC-1)
    txt = (rc.session_dir / d / "convert.log.jsonl").read_text(encoding="utf-8")
    for line in txt.splitlines():
        e = json.loads(line)
        assert set(e) <= ALLOWED_LOG_KEYS and e["event"] in ALLOWED_EVENTS
        assert e.get("source") == (None if e["event"] == "open" else "user")
        if e["event"] == "parse":
            assert all(isinstance(x, int) for x in e["processedPages"]) and isinstance(e["parserVersion"], str)
    assert "sample-11p" not in txt and "flowreader-" not in txt and not re.search(r"[A-Za-z]:[\\/]", txt)
    sentences = [b["text"] for b in KEY["blocks"] if b.get("text") and len(b["text"]) >= 20][:15]
    assert len(sentences) >= 5 and all(s[:20] not in txt for s in sentences)


class _FailOnceReal:
    def __init__(self, inner):
        self.calls = 0
        self.inner = inner

    def parse(self, p, s, e):
        self.calls += 1
        if self.calls == 1:
            raise ParseFailed("C:\\secret\\flowreader-xyz")
        return self.inner.parse(p, s, e)


@pytest.mark.real
def test_q_fr003_4_real_fail_then_retry_page_11_no_duplicates(client, real_memo, monkeypatch):
    w = _FailOnceReal(real_memo)
    monkeypatch.setattr(segments, "get_adapter", lambda: w)
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    r1 = seg(client, d, 11, 11)
    assert r1.status_code == 500 and r1.json()["error"]["code"] == "parse_failed"
    assert "secret" not in r1.text and "C:" not in r1.text
    r2 = seg(client, d, 11, 11)
    assert r2.status_code == 200 and r2.json()["cacheHit"] is False
    b = r2.json()
    assert len(b["blocks"]) == 3 and len({x["blockId"] for x in b["blocks"]}) == 3
    assert_matches_answer_key(b, 11, 11)
    evs = events(client, d)
    assert len(of(evs, "parse")) == 1 and len(of(evs, "parse_failed")) == 1
    assert doc_dir_names(client, d) <= {"source.pdf", "convert.log.jsonl", "assets"}


class _Delayed:
    def __init__(self, inner, delay):
        self.inner, self.delay = inner, delay

    def parse(self, p, s, e):
        time.sleep(self.delay)  # 합치기 구간이 확실히 겹치게 한다(출력은 실제 파서 결과)
        return self.inner.parse(p, s, e)


@pytest.mark.real
def test_q_nf_stab_1_real_concurrent_same_segment_parses_once(client, real_memo, monkeypatch):
    monkeypatch.setattr(segments, "get_adapter", lambda: _Delayed(real_memo, 0.4))
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    barrier = threading.Barrier(2)
    res = []

    def go():
        barrier.wait()
        res.append(seg(client, d, 1, 5))

    ts = [threading.Thread(target=go) for _ in range(2)]
    [t.start() for t in ts]
    [t.join(timeout=300) for t in ts]
    assert len(res) == 2 and all(r.status_code == 200 for r in res)
    a, b = res[0].json(), res[1].json()
    assert sorted([a["cacheHit"], b["cacheHit"]]) == [False, True] and a["blocks"] == b["blocks"]
    assert_matches_answer_key(a, 1, 5)
    evs = events(client, d)
    assert len(of(evs, "parse")) == 1 and len(of(evs, "cache_hit")) == 1 and len(of(evs, "segment_request")) == 2


@pytest.mark.real
def test_q_fr001_3_real_no_text_layer_422_without_docling(client, monkeypatch):
    # 실제 어댑터를 그대로 쓴다(메모 미사용). Docling 변환기 생성·호출이 없어야 한다.
    calls = []
    monkeypatch.setattr(docling_adapter, "_get_converter", lambda: calls.append(1) or 1 / 0)
    up = upload(client, SAMPLES / "invalid" / "no-text-layer.pdf")
    d = up["documentId"]
    r = seg(client, d, 1, 5)
    assert r.status_code == 422
    b = r.json()
    assert (b["startPage"], b["endPage"]) == (1, up["totalPages"])
    assert b["status"] == "failed" and b["error"]["code"] == "no_text_layer"
    assert b["blocks"] == [] and b["noTextPages"] == [] and b["cacheHit"] is False
    assert calls == []
    evs = events(client, d)
    pf = of(evs, "parse_failed")
    assert of(evs, "parse") == [] and len(pf) == 1 and pf[0]["code"] == "no_text_layer"
    assert doc_dir_names(client, d) <= {"source.pdf", "convert.log.jsonl", "assets"}


@pytest.mark.real
def test_q_fr001_3_real_partial_blank_page_reported_in_no_text_pages(client, real_memo, monkeypatch, tmp_path):
    """쪽 일부만 텍스트층이 없는 PDF(샘플 1쪽 + 빈 쪽 + 샘플 2쪽, 직접 생성). DEC-053."""
    import pypdfium2 as pdfium
    from reportlab.pdfgen import canvas

    monkeypatch.setattr(segments, "get_adapter", lambda: real_memo)
    blank = tmp_path / "blank.pdf"
    cv = canvas.Canvas(str(blank))
    cv.showPage()
    cv.save()
    src = pdfium.PdfDocument(str(SAMPLES / "sample-11p.pdf"))
    bl = pdfium.PdfDocument(str(blank))
    new = pdfium.PdfDocument.new()
    new.import_pages(src, [0])
    new.import_pages(bl, [0])
    new.import_pages(src, [1])
    out = tmp_path / "partial.pdf"
    new.save(str(out))
    for doc in (new, bl, src):
        doc.close()
    d = upload(client, out)["documentId"]
    r = seg(client, d, 1, 3)
    assert r.status_code == 200
    b = r.json()
    assert b["noTextPages"] == [2] and b["status"] == "done"
    assert {x["page"] for x in b["blocks"]} == {1, 3}
    p = of(events(client, d), "parse")[0]
    assert p["inputPages"] == 3 and p["processedPages"] == [1, 2, 3]


@pytest.mark.real
def test_q_fr003_2_real_convert_calls_equal_unique_segments(real_memo):
    """실제 Docling convert 호출 수 == 고유 (PDF, 구간) 수, 변환기 초기화는 한 번. 마지막에 실행되도록 맨 끝 real 테스트로 둔다."""
    keys = REAL_STATS["convert_keys"]
    assert len(keys) == len(set(keys))
    assert REAL_STATS["convert_calls"] == len(keys)
    assert REAL_STATS["inits"] <= 1


# ---------- Unit: 정답표 일부를 돌려주는 가짜 파서 ----------

class FakeKeyParser:
    """정답표 블록을 파서 출력 단계(blockId·readingOrder 없음)로 바꿔 돌려준다. 좌표는 열·순서로 합성(M 입력)."""

    def __init__(self):
        self.calls = []

    def parse(self, source_pdf_path, start, end):
        self.calls.append((start, end))
        blocks, ids = [], {}
        sel = [b for b in KEY["blocks"] if start <= b["page"] <= end]
        for i, x in enumerate(sel):
            ids[x["id"]] = i
        for i, x in enumerate(sel):
            x0, x1 = {"left": (0.1, 0.45), "right": (0.55, 0.9)}.get(x["column"], (0.1, 0.9))
            y0 = 0.05 + 0.04 * i % 0.9
            blk = {"page": x["page"], "kind": x["kind"], "bbox": [x0, y0, x1, y0 + 0.02], "ref": f"#/{x['id']}"}
            if x["kind"] == "figure":
                blk["captionRefs"] = [f"#/{x['captionId']}"]
                blk["assetId"] = f"p{x['page']}f0"
            else:
                blk["text"] = x["text"]
            blocks.append(blk)
        pages = list(range(start, end + 1))
        return ParsedSegment(blocks=blocks, input_pages=len(pages), processed_pages=pages)


def test_q_fr002_1_mock_ids_order_and_caption_links_from_key_shaped_parser(client, monkeypatch):
    f = FakeKeyParser()
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    for s, e in ((1, 5), (6, 10), (11, 11)):
        b = seg(client, d, s, e).json()
        # bbox는 합성값이라 y 순서 검사만 완화: 좌표 규칙은 real 테스트가 본다
        for blk in b["blocks"]:
            if blk["kind"] == "figure":
                cap = next(x for x in b["blocks"] if x["blockId"] == blk["captionBlockId"])
                blk["bbox"] = [blk["bbox"][0], 0.1, blk["bbox"][2], 0.2]
                cap["bbox"] = [cap["bbox"][0], 0.2, cap["bbox"][2], 0.3]
        assert_matches_answer_key(b, s, e)


# ---------- Mock ----------

def test_q_fr003_4_mock_fail_injection_then_retry_no_duplicates(client, monkeypatch):
    f = FakeAdapter(fail_first=1, fail_exc=ParseFailed("C:\\Users\\x\\flowreader-abc boom"))
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    ok = seg(client, d, 1, 5)  # 첫 호출이 실패하게 되어 있으므로 먼저 다른 구간이 실패한다
    assert ok.status_code == 500
    b = ok.json()
    assert b["status"] == "failed" and b["blocks"] == [] and b["error"]["code"] == "parse_failed"
    assert "C:" not in ok.text and "flowreader" not in ok.text and "boom" not in ok.text
    evs = events(client, d)
    assert of(evs, "parse") == [] and [e["code"] for e in of(evs, "parse_failed")] == ["parse_failed"]
    assert segments._cache == {}
    r2 = seg(client, d, 1, 5)
    assert r2.status_code == 200 and r2.json()["cacheHit"] is False
    ids = [x["blockId"] for x in r2.json()["blocks"]]
    assert len(ids) == len(set(ids)) == 10
    assert seg(client, d, 1, 5).json()["cacheHit"] is True
    r4 = seg(client, d, 6, 10).json()
    ids += [x["blockId"] for x in r4["blocks"]]
    assert len(ids) == len(set(ids))
    assert "C:" not in client.session_dir.joinpath(d, "convert.log.jsonl").read_text(encoding="utf-8")
    assert doc_dir_names(client, d) <= {"source.pdf", "convert.log.jsonl", "assets"}


def test_q_fr003_4_mock_earlier_segment_readable_after_failure(client, monkeypatch):
    f = FakeAdapter()
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    assert seg(client, d, 1, 5).status_code == 200
    f.fail_first = 10**6  # 이후 변환은 모두 실패
    assert seg(client, d, 6, 10).status_code == 500
    assert seg(client, d, 1, 5).json()["cacheHit"] is True


def test_q_nf_stab_1_mock_five_concurrent_same_segment_one_call(client, monkeypatch):
    f = FakeAdapter(delay=0.5)
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    barrier = threading.Barrier(5)
    res = []

    def go():
        barrier.wait()
        res.append(seg(client, d, 1, 5))

    ts = [threading.Thread(target=go) for _ in range(5)]
    [t.start() for t in ts]
    [t.join(timeout=60) for t in ts]
    assert len(f.calls) == 1
    hits = sorted(r.json()["cacheHit"] for r in res)
    assert hits == [False, True, True, True, True]
    assert len({json.dumps(r.json()["blocks"]) for r in res}) == 1
    evs = events(client, d)
    assert len(of(evs, "parse")) == 1 and len(of(evs, "cache_hit")) == 4


def test_q_nf_stab_1_mock_failure_propagates_to_waiters_logged_once(client, monkeypatch):
    f = FakeAdapter(delay=0.4, fail_first=1)
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    barrier = threading.Barrier(3)
    res = []

    def go():
        barrier.wait()
        res.append(seg(client, d, 1, 5))

    ts = [threading.Thread(target=go) for _ in range(3)]
    [t.start() for t in ts]
    [t.join(timeout=60) for t in ts]
    assert len(f.calls) == 1
    assert [r.status_code for r in res] == [500, 500, 500]
    evs = events(client, d)
    assert len(of(evs, "parse_failed")) == 1 and len(of(evs, "parse")) == 0


def test_q_nf_stab_1_mock_different_segments_serialized(client, monkeypatch):
    f = FakeAdapter(delay=0.3)
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    barrier = threading.Barrier(2)
    res = []

    def go(a, b):
        barrier.wait()
        res.append(seg(client, d, a, b))

    ts = [threading.Thread(target=go, args=a) for a in ((1, 5), (6, 10))]
    [t.start() for t in ts]
    [t.join(timeout=60) for t in ts]
    assert all(r.status_code == 200 for r in res) and len(f.calls) == 2
    assert f.max_active == 1  # 서로 다른 구간의 변환은 직렬(DEC-050)


def test_q_nf_data_1_mock_documents_do_not_share_cache(client, monkeypatch):
    f = FakeAdapter()
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    a = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    b = upload(client, SAMPLES / "sample-other-3p.pdf")["documentId"]
    ra, rb = seg(client, a, 1, 3).json(), seg(client, b, 1, 3).json()
    assert ra["cacheHit"] is False and rb["cacheHit"] is False
    assert len(f.calls) == 2
    assert ra["blocks"][0]["blockId"].startswith(a + ":") and rb["blocks"][0]["blockId"].startswith(b + ":")


def test_q_fr003_3_mock_any_order_segments_and_final_hit(client, monkeypatch):
    f = FakeAdapter()
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    for s, e in ((11, 11), (1, 5), (6, 10)):
        r = seg(client, d, s, e)
        assert r.status_code == 200 and r.json()["cacheHit"] is False
    assert f.calls == [(11, 11), (1, 5), (6, 10)]
    assert len(of(events(client, d), "parse")) == 3
    assert seg(client, d, 11, 11).json()["cacheHit"] is True


def test_q_fr003_4_mock_unknown_document_and_bad_id(client, fake):
    r = client.post("/api/documents/0123456789abcdef/segments", json={"startPage": 1, "endPage": 2})
    assert_error(r, 404, "document_not_found")
    r = client.post("/api/documents/ZZZ/segments", json={"startPage": 1, "endPage": 2})
    assert_error(r, 404, "document_not_found")
    assert fake.calls == []


def test_q_nf_sec_1_mock_unexpected_exception_message_hidden(client, monkeypatch):
    f = FakeAdapter(fail_first=1, fail_exc=RuntimeError("C:\\Users\\secret\\flowreader-q.pdf"))
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    r = seg(client, d, 1, 2)
    assert r.status_code == 500 and r.json()["error"]["code"] == "parse_failed"
    assert "secret" not in r.text and "C:" not in r.text
    txt = (client.session_dir / d / "convert.log.jsonl").read_text(encoding="utf-8")
    assert "secret" not in txt and "C:" not in txt
    for line in txt.splitlines():
        assert set(json.loads(line)) <= ALLOWED_LOG_KEYS


# ---------- T54 요청 출처 ----------

class OneBlock:
    """문단 하나만 돌려준다. fail이면 변환 실패."""

    fail = False

    def parse(self, source_pdf_path, start, end):
        if self.fail:
            raise ParseFailed()
        return ParsedSegment(blocks=[{"page": start, "kind": "paragraph", "bbox": [0.1, 0.1, 0.9, 0.2], "text": "가 a"}],
                             input_pages=end - start + 1, processed_pages=list(range(start, end + 1)), no_text_pages=[end])


@pytest.mark.parametrize("extra", [{}, {"purpose": "user"}])
def test_q_fr003_3_mock_user_response_bytes_are_unchanged(client, monkeypatch, extra):
    """기대 글자는 T54 이전 코드(e4424a1)의 응답과 같다."""
    parser = OneBlock()
    monkeypatch.setattr(segments, "get_adapter", lambda: parser)
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]

    def ask(start, end):
        r = client.post(f"/api/documents/{d}/segments", json={"startPage": start, "endPage": end, **extra})
        return r.status_code, r.text

    head = f'{{"documentId":"{d}","startPage":%d,"endPage":%d,"status":"%s","cacheHit":%s,"noTextPages":%s,"blocks":%s'
    block = f'[{{"blockId":"{d}:p11:b0","kind":"paragraph","readingOrder":0,"page":11,"bbox":[0.1,0.1,0.9,0.2],"text":"가 a"}}]'
    assert ask(11, 15) == (200, head % (11, 11, "done", "false", "[11]", block) + "}")
    assert ask(11, 11) == (200, head % (11, 11, "done", "true", "[11]", block) + "}")
    parser.fail = True
    error = ',"error":{"code":"parse_failed","message":"The segment could not be converted."}}'
    assert ask(1, 5) == (500, head % (1, 5, "failed", "false", "[]", "[]") + error)
    invalid = '{"error":{"code":"range_invalid","message":"Request needs integer startPage and endPage within the document."}}'
    assert ask(12, 16) == (400, invalid)


@pytest.mark.parametrize("purpose", ["", "USER", "other", None, True, 1, ["prefetch"], {"a": 1}])
def test_q_r3_prefetch_1_mock_unknown_purpose_is_range_invalid(client, fake, purpose):
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    r = client.post(f"/api/documents/{d}/segments", json={"startPage": 1, "endPage": 5, "purpose": purpose})
    assert_error(r, 400, "range_invalid")
    assert fake.calls == [] and [e["event"] for e in events(client, d)] == ["open"]


# ---------- T40 결과만 확인하는 되읽기 (`cachedOnly`, DEC-450~452) ----------

def reread(client, doc_id, start, end, **extra):
    return client.post(f"/api/documents/{doc_id}/segments",
                       json={"startPage": start, "endPage": end, "cachedOnly": True, **extra})


def not_cached(doc_id, start, end):
    return {"documentId": doc_id, "startPage": start, "endPage": end, "status": "skipped", "reason": "not_cached"}


def segment_log(client, doc_id):
    """`open`을 뺀 로그 줄. 실행마다 다른 ts·elapsedMs는 뺀다."""
    return [{k: v for k, v in e.items() if k not in ("ts", "elapsedMs")}
            for e in events(client, doc_id) if e["event"] != "open"]


def line(event, doc_id, start, end, **extra):
    return {"event": event, "documentId": doc_id, "start": start, "end": end, **extra, "source": "user"}


@pytest.mark.parametrize("extra", [{}, {"purpose": "user"}])
def test_q_fr003_3_mock_cached_only_returns_the_same_body_as_a_cache_hit(client, fake, extra):
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    assert seg(client, d, 11, 11).status_code == 200
    normal = seg(client, d, 11, 11)
    n = len(segment_log(client, d))
    for end in (11, 15):  # 끝 쪽을 총 쪽수로 자르는 규칙과 캐시 키도 일반 요청과 같다
        r = reread(client, d, 11, end, **extra)
        assert (r.status_code, r.content) == (200, normal.content) and r.json()["cacheHit"] is True
    assert segment_log(client, d)[n:] == [
        line("segment_request", d, 11, 11), line("cache_hit", d, 11, 11),
        line("segment_request", d, 11, 15), line("cache_hit", d, 11, 11),
    ]
    assert fake.calls == [(11, 11)]


def test_q_fr003_3_mock_cached_only_without_a_result_converts_nothing(client, fake):
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    assert seg(client, d, 1, 5).status_code == 200
    n, cache, served = len(segment_log(client, d)), dict(segments._cache), set(segments._user_done)
    r = reread(client, d, 6, 10)
    assert (r.status_code, r.json()) == (200, not_cached(d, 6, 10))
    assert reread(client, d, 11, 15).json() == not_cached(d, 11, 11)  # 응답은 자른 쪽, 로그는 요청한 쪽(일반 요청과 같음)
    assert reread(client, d, 1, 4).json() == not_cached(d, 1, 4)  # 캐시 키와 정확히 같은 범위만 결과로 본다
    assert segment_log(client, d)[n:] == [
        line("segment_request", d, 6, 10, code="not_cached"), line("segment_request", d, 11, 15, code="not_cached"),
        line("segment_request", d, 1, 4, code="not_cached"),
    ]
    assert fake.calls == [(1, 5)]
    assert segments._cache == cache and segments._user_done == served and segments._inflight == {}
    for e in events(client, d):
        assert e["event"] in ALLOWED_EVENTS and set(e) <= ALLOWED_LOG_KEYS
    assert seg(client, d, 6, 10).json()["cacheHit"] is False  # 이어진 일반 요청은 정상 변환이다
    assert reread(client, d, 6, 10).json()["cacheHit"] is True


def test_q_fr003_3_mock_cached_only_unknown_document_and_bad_range(client, fake):
    for doc in ("0123456789abcdef", "ZZZ"):
        assert_error(reread(client, doc, 1, 5), 404, "document_not_found")
    assert list(client.session_dir.iterdir()) == []  # 로그도 생기지 않는다
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    windows = [(12, 16), (0, 5), (5, 1)]
    for start, end in windows:
        normal, r = seg(client, d, start, end), reread(client, d, start, end)
        assert_error(r, 400, "range_invalid")
        assert r.content == normal.content
    assert segment_log(client, d) == [line("segment_request", d, *w) for w in windows for _ in range(2)]
    assert fake.calls == []


@pytest.mark.parametrize("extra", [
    *({"cachedOnly": v} for v in (None, 0, 1, "", "true", [], [True], {})),
    *({"cachedOnly": v, "purpose": "prefetch"} for v in (True, "true", None)),
    {"cachedOnly": True, "purpose": "other"},
])
def test_q_fr003_3_mock_invalid_cached_only_is_rejected_before_logging(client, fake, extra):
    d = upload(client, SAMPLES / "sample-11p.pdf")["documentId"]
    assert seg(client, d, 1, 5).status_code == 200
    before = events(client, d)
    for start, end in ((1, 5), (6, 10)):
        r = client.post(f"/api/documents/{d}/segments", json={"startPage": start, "endPage": end, **extra})
        assert_error(r, 400, "range_invalid")
    assert events(client, d) == before and fake.calls == [(1, 5)]


def test_q_fr003_3_mock_cached_only_false_is_the_same_as_absent(client, monkeypatch):
    """새 변환·적중·실패·범위 오류를 두 문서에 똑같이 보내 응답 바이트와 로그를 비교한다."""
    parser = OneBlock()
    monkeypatch.setattr(segments, "get_adapter", lambda: parser)

    def run(tag, extra):
        path = SAMPLES / "sample-11p.pdf"
        r = client.post("/api/documents", files={"file": (path.name, path.read_bytes() + tag, "application/pdf")})
        d, out = r.json()["documentId"], []
        for start, end, fail in ((11, 15, False), (11, 11, False), (1, 5, True), (12, 16, False)):
            parser.fail = fail
            r = client.post(f"/api/documents/{d}/segments", json={"startPage": start, "endPage": end, **extra})
            out.append((r.status_code, r.text.replace(d, "ID")))
        lines = (client.session_dir / d / "convert.log.jsonl").read_text(encoding="utf-8")
        return out, re.sub(r'"ts":"[^"]+"|"elapsedMs":\d+', "-", lines.replace(d, "ID"))

    absent, false = run(b"\n% a\n", {}), run(b"\n% b\n", {"cachedOnly": False})
    assert absent == false
    assert [status for status, _ in absent[0]] == [200, 200, 500, 400]


@pytest.mark.real
def test_q_fr003_3_real_cached_only_reuses_results_and_never_converts(rc):
    d = upload(rc, SAMPLES / "sample-11p.pdf")["documentId"]
    first = seg(rc, d, 1, 5).json()
    r = reread(rc, d, 1, 5).json()
    assert r["cacheHit"] is True and r["blocks"] == first["blocks"]
    assert_matches_answer_key(r, 1, 5)
    before = events(rc, d)
    assert reread(rc, d, 6, 10).json() == not_cached(d, 6, 10)
    evs = events(rc, d)
    assert [(e["event"], e.get("code")) for e in evs[len(before):]] == [("segment_request", "not_cached")]
    assert [e["processedPages"] for e in of(evs, "parse")] == [[1, 2, 3, 4, 5]]
    later = seg(rc, d, 6, 10).json()
    assert later["cacheHit"] is False
    assert_matches_answer_key(later, 6, 10)
    assert_matches_answer_key(reread(rc, d, 6, 10).json(), 6, 10)
    evs = events(rc, d)
    assert [e["processedPages"] for e in of(evs, "parse")] == [[1, 2, 3, 4, 5], [6, 7, 8, 9, 10]]
    assert len(of(evs, "cache_hit")) == 2 and of(evs, "parse_failed") == []


def test_q_fr003_2_static_no_full_pdf_to_parser_and_no_lazy_violations():
    app_dir = ROOT / "backend" / "app"
    assert not (app_dir / "parser" / "pymupdf_adapter.py").exists()
    for p in app_dir.rglob("*.py"):
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.startswith((" ", "\t")):  # 모듈 최상위 import만
                assert not re.match(r"(import|from)\s+(docling|torch)\b", line), p
    ad = (app_dir / "parser" / "docling_adapter.py").read_text(encoding="utf-8")
    assert ad.count(".convert(") == 1 and ".convert(str(seg_pdf))" in ad
    for p in app_dir.rglob("*.py"):
        t = p.read_text(encoding="utf-8")
        assert "requests" not in t and "httpx" not in t and "openai" not in t.lower(), p


def test_q_fr003_2_mock_segment_temp_pdf_has_only_requested_pages(tmp_path):
    """파서(Docling) 없이 어댑터의 임시 PDF 생성만 확인: 쪽 수 == 요청 구간 쪽 수, 원본 전체가 아니다."""
    import pypdfium2 as pdfium

    out = tmp_path / "seg.pdf"
    n, no_text = docling_adapter._prepare_segment_pdf(SAMPLES / "sample-11p.pdf", 6, 10, out)
    assert n == 5 and no_text == []
    d = pdfium.PdfDocument(str(out))
    try:
        assert len(d) == 5
    finally:
        d.close()
