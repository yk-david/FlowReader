"""T53 e2e (실제 uvicorn + 실제 Docling + 시스템 Chrome). Q-R3-WARM-1, docs/tasks/T53.md C2(화면 쪽)·C4(화면 쪽)·C5·C6.

- 자기 전용 서버만 쓴다: 비밀번호 없는 서버 8016(파일 공용), 비밀번호 서버 8017(테스트마다 새로). 빌드 결과를 백엔드가 직접 서빙한다(T25·T26과 같은 모양).
- 이름에 mock이 있는 테스트는 502·준비 실패를 브라우저 요청 가로채기로 주입한다(M). 업로드·구간 변환은 실제 서버다. 나머지는 R.
- C-09: 서버를 여러 테스트가 같이 쓰므로 문서 폴더는 시작 시점과의 차이로 본다. 변환기 생성 1회는 프로세스 전체 기준이라 절대값이다.
- 화면 숨김은 헤드리스 Chrome에서 실제로 일어나지 않아 visibilityState를 바꾸고 이벤트를 보낸다. 실기기 복귀는 이 테스트가 보지 않는다.
증거: docs/evidence/T53/e2e/warmup.json (요청 횟수·재시도 간격·서버 준비 기록. 비밀번호·PDF 원문 없음)
"""
import json
import mimetypes
import re
import secrets
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import sync_playwright

from conftest import _stop_backend
from test_t25_auth_retention import SLOW_MS, _spawn, static_dist  # noqa: F401  (static_dist는 fixture)

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
EVID = ROOT / "docs" / "evidence" / "T53" / "e2e"
OPEN_PORT = 8016
AUTH_PORT = 8017
BASE = f"http://127.0.0.1:{OPEN_PORT}"
AUTH_BASE = f"http://127.0.0.1:{AUTH_PORT}"
DELAYS = [1, 2, 4, 8, 16]
READY_MS = 180_000  # 변환기 준비 대기 상한. 화면 조회는 90초까지지만 서버 상태는 따로 본다
RESULTS = {}

_KO = (ROOT / "frontend" / "src" / "i18n" / "ko.ts").read_text(encoding="utf-8")
# 오류 문구 전부(사전에서 읽는다). {range} 같은 자리는 뺀 나머지 글자로 찾는다
ERROR_TEXTS = [re.sub(r"\{\w+\}", "", v).strip() for v in re.findall(r'"(?:error\.\w+|auth\.failed|library\.saveFailed|segment\.failed\w*)":\s*"([^"]+)"', _KO)]

# T42가 더한 알림(준비 상태가 바뀔 때 1회, T42 C9). 깨우기와 무관하므로 이 한 문장만 정확히 뺀다. 그 밖의 알림은 그대로 실패다
OFFLINE_READY = "오프라인 읽기 준비 · 준비됨"

# 페이지 수명 동안 나타난 오류 요소와 상태 알림 글자를 모두 모은다(잠깐 떴다 사라진 것도 남는다)
INIT_JS = """(() => {
    window.__errs = []; window.__live = [];
    const look = () => {
        for (const e of document.querySelectorAll('[data-testid$="-error"], [role=alert]')) { const k = (e.dataset.testid || 'alert') + ': ' + e.textContent; if (!window.__errs.includes(k)) window.__errs.push(k); }
        const l = document.querySelector('[data-testid=live-region]'); const t = l ? l.textContent : '';
        if (t && window.__live[window.__live.length - 1] !== t) window.__live.push(t);
    };
    new MutationObserver(look).observe(document, { childList: true, subtree: true, characterData: true });
})()"""


@pytest.fixture(scope="module", autouse=True)
def _evidence():
    RESULTS.clear()
    yield
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "warmup.json").write_text(json.dumps(RESULTS, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture(scope="module")
def open_server(static_dist, tmp_path_factory):  # noqa: F811
    tmp = tmp_path_factory.mktemp("t53-open") / "tmp"
    p, log_path, log_file = _spawn(OPEN_PORT, tmp, {"FLOWREADER_PASSWORD": "", "FLOWREADER_WARMUP": "1", "FLOWREADER_STATIC_DIR": str(static_dist)})
    try:
        yield {"tmp": tmp, "dist": static_dist}
    finally:
        try:
            _stop_backend(p, log_path)
        finally:
            log_file.close()


@pytest.fixture()
def auth_server(static_dist, tmp_path):  # noqa: F811
    password = secrets.token_urlsafe(18)  # 실행마다 새 값. 출력·파일에 쓰지 않는다
    p, log_path, log_file = _spawn(AUTH_PORT, tmp_path / "tmp", {"FLOWREADER_PASSWORD": password, "FLOWREADER_WARMUP": "1", "FLOWREADER_STATIC_DIR": str(static_dist)})
    try:
        yield password
    finally:
        try:
            _stop_backend(p, log_path)
        finally:
            log_file.close()


@pytest.fixture()
def ctx():
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        c = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")
        c.add_init_script("try{localStorage.setItem('flowreader.lang','ko')}catch(e){}")
        c.add_init_script(INIT_JS)
        yield c
        b.close()


def new_page(ctx):
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    pg.api = []
    pg.on("request", lambda r: pg.api.append((r.method, "/api/" + r.url.split("/api/", 1)[1])) if "/api/" in r.url else None)
    return pg


def goto(pg, base):
    pg.goto(base + "/")
    pg.get_by_test_id("app-root").wait_for()


def warm_posts(pg):
    return pg.api.count(("POST", "/api/warmup"))


def doc_requests(pg):
    return [r for r in pg.api if r[1].startswith("/api/documents")]


def wait_warm(pg, *states, timeout=READY_MS):
    pg.wait_for_function("(s) => s.includes(document.querySelector('[data-testid=app-root]').dataset.warmState)", arg=list(states), timeout=timeout)


def open_sample(pg):
    pg.set_input_files('[data-testid="file-input"]', str(SAMPLE))
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    pg.wait_for_function("document.querySelector('[data-testid=segment-status]')?.textContent === '1–5쪽 준비 완료'", timeout=SLOW_MS)


def assert_no_error_shown(pg):
    assert pg.evaluate("window.__errs") == []
    live = pg.evaluate("window.__live")
    assert [t for t in live if any(e in t for e in ERROR_TEXTS)] == [], live
    assert live.count(OFFLINE_READY) <= 1, live
    return [t for t in live if t != OFFLINE_READY]


def doc_dirs(tmp):
    return {str(p) for p in tmp.glob("flowreader-*/*") if p.is_dir()}


def leave_and_return(pg):
    """화면을 떠났다 돌아오고 연결이 끊겼다 돌아온 것과 같은 이벤트. 마지막에 조회 간격(2초)보다 길게 둔다."""
    pg.evaluate("""() => { for (const v of ['hidden', 'visible']) { Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => v }); document.dispatchEvent(new Event('visibilitychange')); }
        window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); window.dispatchEvent(new Event('focus')); }""")
    pg.context.set_offline(True)
    pg.context.set_offline(False)
    pg.wait_for_timeout(2500)


# ---------- C5 호출 시점 ----------

def test_q_r3_warm_1_real_app_open_posts_once_without_documents_and_never_again(open_server, ctx):
    """앱 열기 → POST 1, 문서 요청·폴더 0, 서버 준비 완료. 이어서 화면 복귀·연결 회복·문서 열기·목록에서 다시 열기로 추가 POST 0.
    느린 이유: 변환기 준비와 실제 1–5쪽 변환."""
    dirs = doc_dirs(open_server["tmp"])
    pg = new_page(ctx)
    goto(pg, BASE)
    wait_warm(pg, "ready")
    assert warm_posts(pg) == 1
    assert doc_requests(pg) == []
    assert doc_dirs(open_server["tmp"]) == dirs
    st = httpx.get(BASE + "/api/warmup", timeout=30).json()
    assert st["state"] == "ready" and st["converterBuilds"] == 1
    assert [(e["event"], e["trigger"]) for e in st["events"]] == [("warm_start", "warmup"), ("warm_ready", "warmup")]
    assert assert_no_error_shown(pg) == []

    n = len(pg.api)
    leave_and_return(pg)
    assert [r for r in pg.api[n:] if "/api/warmup" in r[1]] == []
    open_sample(pg)
    pg.get_by_test_id("reader-back").click()
    pg.get_by_test_id("library-open").first.click()
    pg.get_by_test_id("screen-reader").wait_for()
    leave_and_return(pg)
    assert warm_posts(pg) == 1
    assert_no_error_shown(pg)
    assert httpx.get(BASE + "/api/warmup", timeout=30).json()["converterBuilds"] == 1
    RESULTS["open"] = {"posts": 1, "requests": sorted({f"{m} {re.sub(r'documents/[0-9a-f]+', 'documents/<id>', u)}" for m, u in pg.api}), "server": st}


def test_q_r3_warm_1_real_password_server_starts_only_after_login(auth_server, ctx):
    """로그인 전·틀린 비밀번호: 준비 호출 0, 쿠키 없는 POST·GET 401, 서버 상태 idle·기록 0. 로그인 직후: POST 1."""
    pg = new_page(ctx)
    goto(pg, AUTH_BASE)
    pg.get_by_test_id("screen-auth").wait_for()
    pg.get_by_test_id("auth-password").fill("wrong-" + secrets.token_hex(4))
    pg.get_by_test_id("auth-submit").click()
    pg.get_by_test_id("auth-error").wait_for()
    pg.wait_for_timeout(2500)
    assert [r for r in pg.api if "/api/warmup" in r[1]] == []
    for method in ("POST", "GET"):
        r = httpx.request(method, AUTH_BASE + "/api/warmup", timeout=30)
        assert r.status_code == 401 and r.json()["error"]["code"] == "auth_required"
    with httpx.Client(base_url=AUTH_BASE, timeout=30) as c:  # 브라우저와 별개로 인증해 서버 상태만 본다
        assert c.post("/api/session", json={"password": auth_server}).status_code == 204
        before = c.get("/api/warmup").json()
        assert before["state"] == "idle" and before["events"] == [] and before["converterBuilds"] == 0
        pg.get_by_test_id("auth-password").fill(auth_server)
        pg.get_by_test_id("auth-submit").click()
        pg.get_by_test_id("screen-open").wait_for(state="visible")
        wait_warm(pg, "ready")
        after = c.get("/api/warmup").json()
    assert warm_posts(pg) == 1 and doc_requests(pg) == []
    assert after["converterBuilds"] == 1 and [e["event"] for e in after["events"]] == ["warm_start", "warm_ready"]
    RESULTS["password"] = {"postsBeforeLogin": 0, "postsAfterLogin": 1, "serverBeforeLogin": before, "serverAfterLogin": after}


def test_q_r3_warm_1_real_offline_context_makes_no_attempt_and_opens_saved_document(open_server, ctx):
    """저장 문서가 있는 컨텍스트를 실제로 오프라인(navigator.onLine=false)으로 만들어 새로 연다. 앱 파일만 빌드 결과로 채운다
    (서비스 워커로 여는 오프라인 시작은 test_t42_offline.py가 본다). /api는 그대로 끊긴다."""
    pg = new_page(ctx)
    goto(pg, BASE)
    open_sample(pg)
    pg.wait_for_function("""async () => { const db = await new Promise((r) => { const q = indexedDB.open('flowreader'); q.onsuccess = () => r(q.result); });
        const n = await new Promise((r) => { const q = db.transaction('segments').objectStore('segments').count(); q.onsuccess = () => r(q.result); }); db.close(); return n >= 1; }""")
    pg.close()
    dist = open_server["dist"]

    def app_files(route):
        path = route.request.url[len(BASE):].split("?")[0]
        if path.startswith("/api/"):
            route.continue_()
            return
        f = dist / (path.lstrip("/") or "index.html")
        route.fulfill(path=str(f), content_type=mimetypes.guess_type(f.name)[0] or "application/octet-stream")

    ctx.route(BASE + "/**", app_files)
    ctx.set_offline(True)
    pg = new_page(ctx)
    goto(pg, BASE)
    assert pg.evaluate("navigator.onLine") is False
    wait_warm(pg, "offline")
    pg.get_by_test_id("library-open").first.click()
    pg.get_by_test_id("screen-reader").wait_for()
    assert pg.locator('[data-testid="reader-body"] [data-block-id]').count() > 0
    assert_no_error_shown(pg)
    offline_api = list(pg.api)
    ctx.set_offline(False)  # 연결이 돌아와도 부르지 않는다
    pg.wait_for_timeout(3000)
    assert [r for r in pg.api if "/api/warmup" in r[1]] == []
    RESULTS["offline"] = {"requestsWhileOffline": [f"{m} {u}" for m, u in offline_api], "warmupRequests": 0}


# ---------- C6 일시 오류 재시도 (M 주입) ----------

def inject_502(pg, path, method, times, at):
    """`method path`의 처음 `times`번을 502 HTML로 답하고 그 뒤는 실제 서버로 보낸다. 시도 시각을 `at`에 남긴다."""

    def handler(route):
        if route.request.method != method:
            route.fallback()
            return
        at.append(time.monotonic())
        if len(at) <= times:
            route.fulfill(status=502, content_type="text/html", body="<html>bad gateway</html>")
        else:
            route.continue_()

    pg.route(f"**{path}", handler)


def assert_gaps(at, n):
    gaps = [b - a for a, b in zip(at, at[1:])]
    assert len(gaps) == n, gaps
    for g, d in zip(gaps, DELAYS):
        assert d - 0.1 <= g <= d + 3, gaps  # 늦어지는 쪽만 여유를 둔다(타이머·브리지 지연)
    return [round(g, 2) for g in gaps]


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_q_r3_warm_1_mock_502_on_session_and_warmup_is_retried_silently(open_server, ctx, n):
    """느린 이유: 실제 재시도 간격을 그대로 기다린다(n=4면 두 호출 합계 약 30초)."""
    pg = new_page(ctx)
    session_at, warm_at = [], []
    inject_502(pg, "/api/session", "GET", n, session_at)
    inject_502(pg, "/api/warmup", "POST", n, warm_at)
    goto(pg, BASE)
    wait_warm(pg, "ready")
    gaps = {"session": assert_gaps(session_at, n), "warmup": assert_gaps(warm_at, n)}
    assert assert_no_error_shown(pg) == []
    assert pg.get_by_test_id("screen-open").is_visible() and pg.get_by_test_id("screen-auth").count() == 0
    RESULTS[f"retry_{n}"] = gaps


def test_q_r3_warm_1_mock_session_always_502_shows_no_error_and_file_still_opens(open_server, ctx):
    """세션 확인이 처음 1번 + 재시도 5번 모두 실패(약 31초) → 준비 호출 0, 오류 표시 0, 파일 선택 → 첫 구간은 실제 서버로 동작."""
    pg = new_page(ctx)
    at = []
    inject_502(pg, "/api/session", "GET", 10**6, at)
    goto(pg, BASE)
    end = time.monotonic() + 60
    while len(at) < 6 and time.monotonic() < end:
        pg.wait_for_timeout(200)
    pg.wait_for_timeout(1000)
    gaps = assert_gaps(at, 5)
    assert assert_no_error_shown(pg) == []
    open_sample(pg)
    assert_no_error_shown(pg)
    assert len(at) == 6 and warm_posts(pg) == 0
    RESULTS["session_always_502"] = {"gaps": gaps, "warmupPosts": 0}


def test_q_r3_warm_1_mock_warmup_always_502_shows_no_error_and_file_does_not_wait(open_server, ctx):
    """준비 호출만 계속 502: 재시도가 도는 중에 파일을 골라도 첫 구간까지 읽히고, 재시도가 끝난 뒤에도 오류 표시 0."""
    pg = new_page(ctx)
    at = []
    inject_502(pg, "/api/warmup", "POST", 10**6, at)
    goto(pg, BASE)
    pg.wait_for_function("document.querySelector('[data-testid=file-input]') !== null")
    pg.set_input_files('[data-testid="file-input"]', str(SAMPLE))
    pg.wait_for_function("document.querySelector('[data-testid=segment-status]')?.textContent === '1–5쪽 준비 완료'", timeout=SLOW_MS)
    attempts_when_read = len(at)
    wait_warm(pg, "failed", timeout=60_000)
    gaps = assert_gaps(at, 5)
    assert_no_error_shown(pg)
    RESULTS["warmup_always_502"] = {"gaps": gaps, "attemptsWhenFirstSegmentReady": attempts_when_read}


# ---------- C4 준비 실패의 화면 쪽 (M 주입) ----------

def test_q_r3_warm_1_mock_failed_state_shows_no_error_and_file_still_opens(open_server, ctx):
    """POST는 warming, 조회는 failed로 답하게 한다: 상태 속성만 failed, 오류 요소·알림 0, 파일 열기는 실제 서버로 동작."""
    pg = new_page(ctx)
    pg.route("**/api/warmup", lambda route: route.fulfill(json={"state": "warming" if route.request.method == "POST" else "failed", "elapsedMs": None}))
    goto(pg, BASE)
    wait_warm(pg, "failed", timeout=30_000)
    assert assert_no_error_shown(pg) == []
    open_sample(pg)
    assert_no_error_shown(pg)
    assert warm_posts(pg) == 1
