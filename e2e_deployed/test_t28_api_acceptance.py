"""T28 K1·K2·K7 배포본 API 인수 (Q-FR002-1, Q-FR003-1~4, Q-NF-SCALE-1, Q-NF-SEC-1, Q-R2-DEPLOY-1·Q-R2-AUTH-1 회귀).

배포본 R: 운영 주소 + 배포 컨테이너의 실제 Docling + samples/sample-11p.pdf 사본(실행마다 새 documentId라 빈 캐시에서 첫 변환을 본다)
+ 정답표(읽기만). 순서대로 실행한다(앞 단계의 상태를 뒤 단계가 쓴다):
 open만 → [1–5] 정답표 전수·parse 범위 → 같은 구간 cache_hit → [6–10] 정답표·parse 범위 → [11–15] → [11]만, 시작 초과 range_invalid,
 재요청 중복 0 → 그림 3개 자산 → 로그 키 허용 13개·본문·파일 이름·비밀 값 0 → 쿠키 없는 보호 API 401.
K1(배포 커밋 = main HEAD)은 `gh`가 있을 때 GitHub 커밋 상태(Railway 배포 성공)와 로컬 origin/main을 대조한다.
실행: `backend/.venv/bin/python -m pytest e2e_deployed/test_t28_api_acceptance.py -rA` (환경 변수는 conftest)
"""

import hashlib
import json
import shutil
import subprocess
import time

import httpx
import pytest

from conftest import REQUEST_TIMEOUT_S, RESULTS
from t28_lib import ALLOWED_LOG_KEYS, EXPECTED_PARSER, KEY, ROOT, merge_evidence, ns, unique_copy
from test_deployed_smoke import assert_error, assert_matches_answer_key

STATE: dict = {}
TIMES: dict = {}
SEG_COUNTS = {(1, 5): (37, 2), (6, 10): (33, 1), (11, 11): (3, 0)}  # 정답표: 텍스트 블록·그림 수 (39·34·3)
ODD_NAME = "t28-name-probe-{tok}.pdf"  # 로그에 파일 이름이 남지 않는지 보려는 업로드 이름(비밀 아님)


@pytest.fixture(scope="module")
def api(base_url, password, awake):
    with httpx.Client(base_url=base_url, timeout=REQUEST_TIMEOUT_S) as c:
        r = c.post("/api/session", json={"password": password.reveal()})
        assert r.status_code == 204, r.status_code
        yield c


@pytest.fixture(scope="module")
def copy_pdf(tmp_path_factory):
    return unique_copy(tmp_path_factory.mktemp("t28api"), "api")


@pytest.fixture(scope="module", autouse=True)
def _evidence():
    yield
    if TIMES:
        merge_evidence("api-acceptance.json", "times", TIMES)
        RESULTS["t28_api_times"] = TIMES


def events(c, doc):
    r = c.get(f"/api/documents/{doc}/log")
    assert r.status_code == 200, r.text[:300]
    return r.json()["events"]


def segment(c, doc, s, e):
    t0 = time.perf_counter()
    r = c.post(f"/api/documents/{doc}/segments", json={"startPage": s, "endPage": e})
    k = f"segment_{s}_{e}"
    TIMES[k if k not in TIMES else k + "_again"] = round(time.perf_counter() - t0, 2)
    assert r.status_code == 200, r.text[:300]
    return r.json()


def split(body):
    return (sum(1 for b in body["blocks"] if b["kind"] != "figure"), sum(1 for b in body["blocks"] if b["kind"] == "figure"))


# ---------- K1 ----------

def test_t28_k1_health_parser_version_and_deploy_commit_is_main_head(awake):
    assert awake["status"] == "ok" and awake["parserVersion"] == EXPECTED_PARSER
    gh = shutil.which("gh")
    if not gh:
        pytest.skip("gh 없음: 배포 커밋은 Railway 배포 화면·사용자 확인으로 대조(K1)")
    subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=ROOT, check=True, timeout=60)
    head = subprocess.run(["git", "rev-parse", "origin/main"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    repo = subprocess.run([gh, "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"], cwd=ROOT, capture_output=True, text=True, check=True, timeout=60).stdout.strip()
    out = subprocess.run([gh, "api", f"repos/{repo}/commits/{head}/statuses"], cwd=ROOT, capture_output=True, text=True, check=True, timeout=60).stdout
    statuses = json.loads(out)
    prod = [s for s in statuses if "flowreader-production" in (s.get("description") or "") or "Railway" in (s.get("description") or "")]
    latest = max(prod, key=lambda s: s["created_at"]) if prod else None
    rec = {"mainHead": head, "latestRailwayStatus": latest and {k: latest[k] for k in ("state", "description", "created_at", "context")}}
    merge_evidence("api-acceptance.json", "k1", rec)
    assert latest is not None, statuses
    assert latest["state"] == "success" and "flowreader-production.up.railway.app" in latest["description"], rec


# ---------- K2 ----------

def test_t28_k2_q_fr003_2_upload_is_open_only_no_parse(api, copy_pdf):
    data = copy_pdf.read_bytes()
    doc = hashlib.sha256(data).hexdigest()[:16]
    STATE["name"] = ODD_NAME.format(tok=doc[:6])
    t0 = time.perf_counter()
    r = api.post("/api/documents", files={"file": (STATE["name"], data, "application/pdf")})
    TIMES["upload"] = round(time.perf_counter() - t0, 2)
    assert r.status_code == 201, r.text[:300]
    body = r.json()
    assert (body["documentId"], body["totalPages"], body["parserVersion"]) == (doc, 11, EXPECTED_PARSER)
    ev = events(api, doc)
    assert [e["event"] for e in ev] == ["open"], ev  # 새 사본: 열기만 기록, parse 0
    assert ev[0]["totalPages"] == 11
    STATE["doc"] = doc


def test_t28_k2_q_fr002_1_q_fr003_2_first_segment_1_5_answer_key_and_parse_range(api):
    doc = STATE["doc"]
    body = segment(api, doc, 1, 5)
    assert body["status"] == "done" and (body["startPage"], body["endPage"]) == (1, 5) and body["cacheHit"] is False
    assert_matches_answer_key(body, 1, 5)
    assert split(body) == SEG_COUNTS[(1, 5)]
    ev = events(api, doc)
    assert [e["event"] for e in ev] == ["open", "segment_request", "parse"], ev
    p = ev[2]
    assert (p["start"], p["end"], p["inputPages"], p["processedPages"], p["parserVersion"]) == (1, 5, 5, [1, 2, 3, 4, 5], EXPECTED_PARSER)
    TIMES["parse_1_5_elapsedMs"] = p["elapsedMs"]
    STATE["s1"] = body


def test_t28_k2_q_fr003_3_reread_same_segment_cache_hit_parse_zero(api):
    doc = STATE["doc"]
    before = events(api, doc)
    body = segment(api, doc, 1, 5)
    assert body["cacheHit"] is True
    assert {k: v for k, v in body.items() if k != "cacheHit"} == {k: v for k, v in STATE["s1"].items() if k != "cacheHit"}
    new = events(api, doc)[len(before):]
    assert [e["event"] for e in new] == ["segment_request", "cache_hit"], new


def test_t28_k2_q_fr002_1_q_fr003_1_next_segment_6_10_answer_key_only_those_pages(api):
    doc = STATE["doc"]
    before = events(api, doc)
    body = segment(api, doc, 6, 10)
    assert body["cacheHit"] is False and (body["startPage"], body["endPage"]) == (6, 10)
    assert_matches_answer_key(body, 6, 10)
    assert split(body) == SEG_COUNTS[(6, 10)]
    ev = events(api, doc)
    new = ev[len(before):]
    assert [e["event"] for e in new] == ["segment_request", "parse"], new
    assert (new[1]["start"], new[1]["end"], new[1]["inputPages"], new[1]["processedPages"]) == (6, 10, 5, [6, 7, 8, 9, 10])
    TIMES["parse_6_10_elapsedMs"] = new[1]["elapsedMs"]
    union = sorted({p for e in ev if e["event"] == "parse" for p in e["processedPages"]})
    assert union == list(range(1, 11))  # 버튼 1회 분량만 추가, 11쪽 변환 0
    STATE["s2"] = body


def test_t28_k2_q_fr003_4_q_nf_scale_1_last_segment_11_15_is_11_only_and_range_invalid(api):
    doc = STATE["doc"]
    before = events(api, doc)
    # 실제 실패 1건(R): 시작이 총 쪽수를 넘는 구간 → range_invalid, 변환 0
    r = api.post(f"/api/documents/{doc}/segments", json={"startPage": 12, "endPage": 15})
    assert_error(r, 400, "range_invalid")
    body = segment(api, doc, 11, 15)
    assert (body["startPage"], body["endPage"], body["cacheHit"]) == (11, 11, False)
    assert_matches_answer_key(body, 11, 11)
    assert split(body) == SEG_COUNTS[(11, 11)]
    new = events(api, doc)[len(before):]
    assert [(e["start"], e["end"], e["processedPages"]) for e in new if e["event"] == "parse"] == [(11, 11, [11])], new
    # 재시도(같은 요청): 변환 0, 블록 동일, 세 구간 합친 blockId 중복 0
    again = segment(api, doc, 11, 15)
    assert again["cacheHit"] is True and again["blocks"] == body["blocks"]
    ids = [b["blockId"] for s in (STATE["s1"], STATE["s2"], body) for b in s["blocks"]]
    assert len(ids) == len(set(ids)) == len(KEY["blocks"]) == 76
    figs = [b for s in (STATE["s1"], STATE["s2"], body) for b in s["blocks"] if b["kind"] == "figure"]
    assert len(figs) == len(KEY["figurePairs"]) == 3
    STATE["s3"] = body
    all_ev = events(api, doc)
    assert sum(1 for e in all_ev if e["event"] == "parse") == 3  # 세 구간 각 1회, 전체 PDF 선변환 0
    merge_evidence("api-acceptance.json", "k2", {
        "documentId": doc, "parse": [(e["start"], e["end"], e["inputPages"], e["processedPages"], e["elapsedMs"]) for e in all_ev if e["event"] == "parse"],
        "eventSequence": [e["event"] for e in all_ev], "blocks": {"1-5": len(STATE["s1"]["blocks"]), "6-10": len(STATE["s2"]["blocks"]), "11": len(body["blocks"])},
        "answerKeyBlocks": len(KEY["blocks"]), "figures": len(figs)})


def test_t28_k2_q_fr002_3_three_figure_assets_png(api):
    doc = STATE["doc"]
    for s in ("s1", "s2"):
        for fig in (b for b in STATE[s]["blocks"] if b["kind"] == "figure"):
            r = api.get(f"/api/documents/{doc}/assets/{fig['assetId']}")
            assert r.status_code == 200 and r.headers["content-type"] == "image/png"
            assert r.content[:8] == b"\x89PNG\r\n\x1a\n"


# ---------- K7 ----------

def test_t28_k7_q_nf_sec_1_log_keys_no_text_no_file_name_no_secrets(api, password):
    doc = STATE["doc"]
    r = api.get(f"/api/documents/{doc}/log")
    raw = r.text
    ev = r.json()["events"]
    assert ev and all(set(e) <= ALLOWED_LOG_KEYS for e in ev), [sorted(set(e) - ALLOWED_LOG_KEYS) for e in ev]
    # 본문 0: 정답표 텍스트의 12글자 조각(공백 제거)이 로그 원문(공백 제거)에 없다
    flat = ns(raw)
    pieces = {ns(b["text"])[i:i + 12] for b in KEY["blocks"] if b.get("text") for i in range(0, max(1, len(ns(b["text"])) - 11), 6)}
    pieces = {p for p in pieces if len(p) == 12}
    leaked = [p for p in pieces if p in flat]
    assert leaked == [], leaked[:3]
    assert STATE["name"] not in raw and "sample-11p" not in raw and ".pdf" not in raw
    cookie = api.cookies.get("flowreader_session") or ""
    if password.found_in(raw) or (cookie and cookie in raw):  # assert 식에 값이 찍히지 않게 메시지만 낸다
        pytest.fail("secret value found in log", pytrace=False)
    merge_evidence("api-acceptance.json", "k7", {"events": len(ev), "keysSeen": sorted({k for e in ev for k in e}), "textPiecesChecked": len(pieces), "leaked": 0})


def test_t28_k4_k7_q_r2_auth_1_protected_api_without_cookie_401(base_url, awake):
    doc = STATE.get("doc", "0123456789abcdef")
    with httpx.Client(base_url=base_url, timeout=REQUEST_TIMEOUT_S) as c:  # 쿠키 없음. 본문 없는 요청(C-18)
        for method, path in (("GET", f"/api/documents/{doc}/log"), ("POST", f"/api/documents/{doc}/segments"), ("GET", f"/api/documents/{doc}/assets/x")):
            r = c.request(method, path)
            assert_error(r, 401, "auth_required")
            assert "set-cookie" not in r.headers
        assert c.get("/api/session").json() == {"authRequired": True, "authenticated": False}
