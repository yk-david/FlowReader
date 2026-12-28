"""배포본 최소 확인 (T25 K8, DEC-161, Q-R2-DEPLOY-1·Q-R2-AUTH-1). 배포본 R: 실제 샘플 + 배포 컨테이너의 실제 Docling.

순서대로 실행한다(앞 단계의 상태를 뒤 단계가 쓴다):
 health(깨우기) → 화면 파일 공개 → 비밀번호 없으면 401·틀리면 401·맞으면 204 → 샘플 업로드(open만)
 → [1–5] 정답표 정확 대조·로그 processedPages → 같은 구간 재요청 cache_hit → 30 MiB+1 직접 전송 413
 → 시스템 Chrome 390px에서 비밀번호 → 열기 → 첫 구간 표시.
배포 서버는 세션 동안 같은 문서(같은 바이트 = 같은 documentId)를 이미 갖고 있을 수 있다(30분 보관).
그래서 로그는 시작 시점 대비 증가분으로 단언한다(C-09). 정답표는 읽기만 한다.
"""

import json
import re
import secrets
import time
from pathlib import Path

import httpx
import pytest

from conftest import REQUEST_TIMEOUT_S, RESULTS, UPLOAD_TIMEOUT_S

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
KEY = json.loads((ROOT / "samples" / "sample-11p.answer.json").read_text(encoding="utf-8"))
LIMIT = 30 * 1024 * 1024  # 31,457,280 (DEC-104)
CHUNK = (b"%" + b"x" * 1022 + b"\n") * 1024
EXPECTED_PARSER = "docling-2.157.0"
TOO_LARGE = {"error": {"code": "file_too_large", "message": "The file is larger than the 30 MB limit."}}
STATE: dict = {}


def ns(s):
    return re.sub(r"\s+", "", s or "")


def assert_matches_answer_key(body, s, e):
    """응답 구간 [s,e]의 모든 블록을 정답표와 대조한다(backend/tests/test_segments.py와 같은 기준)."""
    doc_id = body["documentId"]
    exp = [b for b in KEY["blocks"] if s <= b["page"] <= e]
    before = sum(1 for b in KEY["blocks"] if b["page"] < s)
    got = body["blocks"]
    assert len(got) == len(exp)
    id_to_index = {b["id"]: i for i, b in enumerate(exp)}
    in_page = {}
    seen = set()
    for i, (g, x) in enumerate(zip(got, exp)):
        assert g["kind"] == x["kind"], i
        assert g["page"] == x["page"], i
        assert g["readingOrder"] == i
        assert g["readingOrder"] + before == x["readingOrder"], i
        n = in_page.get(x["page"], 0)
        in_page[x["page"]] = n + 1
        assert g["blockId"] == f"{doc_id}:p{x['page']}:b{n}", i
        assert g["blockId"] not in seen
        seen.add(g["blockId"])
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
            ci = id_to_index[x["captionId"]]
            assert g["captionBlockId"] == got[ci]["blockId"]
            assert got[ci]["figureBlockId"] == g["blockId"]
        else:
            assert "captionBlockId" not in g
        if x["kind"] != "caption":
            assert "figureBlockId" not in g


def assert_error(r, status, code):
    assert r.status_code == status, (r.status_code, r.text[:300])
    body = r.json()
    assert set(body) == {"error"} and set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code


@pytest.fixture(scope="module")
def api(base_url, password, awake):
    """로그인한 HTTP 클라이언트(쿠키 보관)."""
    with httpx.Client(base_url=base_url, timeout=REQUEST_TIMEOUT_S) as c:
        r = c.post("/api/session", json={"password": password.reveal()})
        assert r.status_code == 204, r.status_code
        yield c


def events(c, doc_id):
    r = c.get(f"/api/documents/{doc_id}/log")
    if r.status_code == 404:
        return []
    assert r.status_code == 200, r.text[:300]
    return r.json()["events"]


def of(evs, name):
    return [e for e in evs if e["event"] == name]


# ---------- 1. 깨우기·공개 경로 ----------

def test_deployed_health_parser_version(awake):
    assert awake["status"] == "ok"
    assert awake["parserVersion"] == EXPECTED_PARSER


def test_deployed_static_screen_is_public(base_url, awake):
    r = httpx.get(f"{base_url}/", timeout=REQUEST_TIMEOUT_S)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "<div" in r.text or "<script" in r.text


# ---------- 2. 비밀번호 ----------

def test_deployed_auth_required_and_failed(base_url, password, awake):
    with httpx.Client(base_url=base_url, timeout=REQUEST_TIMEOUT_S) as c:
        r = c.get("/api/session")
        assert r.status_code == 200 and r.json() == {"authRequired": True, "authenticated": False}
        r = c.post("/api/documents", files={"file": ("a.pdf", SAMPLE.read_bytes(), "application/pdf")})
        assert_error(r, 401, "auth_required")
        t0 = time.perf_counter()
        r = c.post("/api/session", json={"password": password.reveal() + "-wrong-" + secrets.token_hex(4)})
        assert_error(r, 401, "auth_failed")
        assert time.perf_counter() - t0 >= 1.0
        assert "set-cookie" not in r.headers
        r = c.post("/api/session", json={"password": password.reveal()})
        assert r.status_code == 204
        cookie = [p.strip() for p in r.headers["set-cookie"].split(";")]
        assert cookie[0].startswith("flowreader_session=")
        assert {"HttpOnly", "SameSite=Lax", "Path=/", "Max-Age=604800"} <= set(cookie[1:])
        if base_url.startswith("https://"):
            assert "Secure" in cookie[1:]
        assert c.get("/api/session").json() == {"authRequired": True, "authenticated": True}
        for text in (r.text, c.get("/api/session").text):
            if password.found_in(text):  # assert 식에 넣으면 실패 설명에 값이 찍히므로 메시지만 낸다
                pytest.fail("password value found in a response body", pytrace=False)


# ---------- 3. 업로드·첫 구간·재요청 ----------

def test_deployed_upload_sample_open_only(api):
    data = SAMPLE.read_bytes()
    import hashlib

    doc_id = hashlib.sha256(data).hexdigest()[:16]
    before = events(api, doc_id)
    r = api.post("/api/documents", files={"file": ("sample-11p.pdf", data, "application/pdf")})
    assert r.status_code == 201, r.text[:300]
    body = r.json()
    assert body["documentId"] == doc_id
    assert body["totalPages"] == 11
    assert body["parserVersion"] == EXPECTED_PARSER
    after = events(api, doc_id)
    new = after[len(before):]
    assert [e["event"] for e in new] == ["open"]
    assert new[0]["totalPages"] == 11
    assert len(of(after, "parse")) == len(of(before, "parse"))
    STATE["doc"] = doc_id
    RESULTS["preexisting_log_events"] = len(before)


def test_deployed_first_segment_matches_answer_key_and_log(api):
    doc = STATE["doc"]
    before = events(api, doc)
    t0 = time.perf_counter()
    r = api.post(f"/api/documents/{doc}/segments", json={"startPage": 1, "endPage": 5})
    elapsed = time.perf_counter() - t0
    assert r.status_code == 200, r.text[:300]
    body = r.json()
    assert body["status"] == "done"
    assert (body["startPage"], body["endPage"]) == (1, 5)
    assert_matches_answer_key(body, 1, 5)
    texts = [b for b in body["blocks"] if b["kind"] != "figure"]
    figures = [b for b in body["blocks"] if b["kind"] == "figure"]
    assert (len(texts), len(figures)) == (37, 2)  # 1–5쪽: 텍스트 블록 37 + 그림 2 = 39
    after = events(api, doc)
    new = after[len(before):]
    RESULTS["first_segment_seconds"] = round(elapsed, 2)
    RESULTS["first_segment_cache_hit"] = body["cacheHit"]
    if body["cacheHit"] is False:
        assert [e["event"] for e in new] == ["segment_request", "parse"]
        p = new[1]
        assert (p["start"], p["end"]) == (1, 5)
        assert p["processedPages"] == [1, 2, 3, 4, 5]
        assert p["inputPages"] == 5
        assert p["parserVersion"] == EXPECTED_PARSER
        RESULTS["first_segment_parse_elapsed_ms"] = p["elapsedMs"]
    else:
        # 이전 실행이 30분 안에 같은 문서를 변환해 두었다. 이번 요청은 변환 없이 캐시에서 나왔다
        assert [e["event"] for e in new] == ["segment_request", "cache_hit"]
    parses_1_5 = [e for e in of(after, "parse") if (e["start"], e["end"]) == (1, 5)]
    assert len(parses_1_5) == 1 and parses_1_5[0]["processedPages"] == [1, 2, 3, 4, 5]
    for e in of(after, "parse"):  # 전체 PDF 선변환 없음: 11쪽은 변환되지 않았다
        # T54: 30분 안의 앞선 실행이 6–10쪽을 열어 11쪽을 미리 준비했을 수 있다. 그 밖의 11쪽 변환은 0
        assert 11 not in e["processedPages"] or (e.get("source") == "prefetch" and any(x.get("source", "user") == "user" and x.get("start") == 6 for x in after))
        assert all(e["start"] <= p <= e["end"] for p in e["processedPages"])
    STATE["first"] = body


def test_deployed_same_segment_again_is_cache_hit(api):
    doc = STATE["doc"]
    before = events(api, doc)
    t0 = time.perf_counter()
    r = api.post(f"/api/documents/{doc}/segments", json={"startPage": 1, "endPage": 5})
    RESULTS["cached_segment_seconds"] = round(time.perf_counter() - t0, 2)
    assert r.status_code == 200
    body = r.json()
    assert body["cacheHit"] is True
    assert {k: v for k, v in body.items() if k != "cacheHit"} == {k: v for k, v in STATE["first"].items() if k != "cacheHit"}
    after = events(api, doc)
    assert [e["event"] for e in after[len(before):]] == ["segment_request", "cache_hit"]
    assert len(of(after, "parse")) == len(of(before, "parse"))


def test_deployed_assets_have_cache_header(api):
    doc = STATE["doc"]
    for fig in (b for b in STATE["first"]["blocks"] if b["kind"] == "figure"):
        r = api.get(f"/api/documents/{doc}/assets/{fig['assetId']}")
        assert r.status_code == 200
        assert r.headers["content-type"] == "image/png"
        assert r.headers.get("cache-control") == "private, max-age=86400"
        assert r.content[:8] == b"\x89PNG\r\n\x1a\n"


# ---------- 4. 업로드 상한 ----------

def test_deployed_limit_plus_1_upload_is_413(api, tmp_path):
    path = tmp_path / "limit_plus_1.pdf"
    base = SAMPLE.read_bytes()
    with open(path, "wb") as f:
        f.write(base)
        remaining = LIMIT + 1 - len(base)
        while remaining > 0:
            n = min(remaining, len(CHUNK))
            f.write(CHUNK[:n])
            remaining -= n
    assert path.stat().st_size == LIMIT + 1
    t0 = time.perf_counter()
    with open(path, "rb") as f:
        r = api.post("/api/documents", files={"file": ("plus.pdf", f, "application/pdf")}, timeout=UPLOAD_TIMEOUT_S)
    RESULTS["limit_plus_1_seconds"] = round(time.perf_counter() - t0, 2)
    assert r.status_code == 413
    assert r.json() == TOO_LARGE


# ---------- 5. 브라우저(시스템 Chrome 390px) ----------

def test_deployed_browser_password_then_first_segment(base_url, password, awake):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        try:
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            page = ctx.new_page()
            page.set_default_timeout(REQUEST_TIMEOUT_S * 1000)
            page.goto(base_url + "/")
            pw_input = page.locator('form input[type="password"]')
            pw_input.wait_for()  # 첫 화면은 비밀번호 화면
            assert not page.locator('main:has([data-testid="file-input"])').is_visible()  # 문서 열기 화면은 가려져 있다
            pw_input.fill(password.reveal())
            page.locator('form button[type="submit"]').click()
            # 로그인 완료를 기다린다: 파일 입력은 비밀번호 화면 뒤 숨은 열기 화면 DOM에 이미 있어 attached로는 알 수 없다(T25 라운드 2 K8)
            page.locator('[data-testid="screen-auth"]').wait_for(state="detached")
            page.locator('[data-testid="screen-open"]').wait_for(state="visible")
            assert page.locator('form input[type="password"]').count() == 0
            t0 = time.perf_counter()
            page.set_input_files('[data-testid="file-input"]', str(SAMPLE))
            page.wait_for_function(
                "n => document.querySelectorAll('[data-testid=\"reader-body\"] [data-block-id]').length === n",
                arg=39,
            )
            RESULTS["browser_first_segment_seconds"] = round(time.perf_counter() - t0, 2)
            overflow = page.evaluate(
                "(() => { const b = document.querySelector('[data-testid=reader-body]'); return b.scrollWidth - b.clientWidth; })()"
            )
            assert overflow <= 0
            assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
        finally:
            browser.close()
