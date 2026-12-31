"""T25 e2e (R: 실제 uvicorn + 실제 Docling + 시스템 Chrome). Q-R2-AUTH-1 · Q-R2-RETENTION-1 · Q-UI-NOTICE-1(DEC-156 문구).

- 인증·짧은 보관 시나리오는 기본 하네스(8000·5173, 환경 변수 없음)를 건드리지 않고 별도 서버를 띄운다:
  `npm --prefix frontend run build` 결과를 `FLOWREADER_STATIC_DIR`로 백엔드가 직접 서빙(배포본과 같은 한 서비스 모양).
  비밀번호 서버 8011(`FLOWREADER_PASSWORD` = 실행마다 새로 만든 임의 값, 파일·로그·출력에 쓰지 않음), 짧은 보관 서버 8012.
  두 서버의 임시 폴더(TMPDIR/TEMP/TMP)는 테스트용 폴더로 돌린다(만료 확인은 로그 API를 부르지 않고 폴더로 본다: 로그 조회는 접근 시각을 갱신한다).
- 비밀번호 미설정(기본 하네스 5173)에서는 비밀번호 화면이 나오지 않는다(K1·K5 끝).
- 보관 안내 DEC-156 문구: 390·360 x 라이트·다크 x ko·en x (기본 / 24px·2.0) 넘침·겹침 0, 대비 >= 4.5.
- 대비 측정값 -> docs/evidence/T25/contrast.json (T14 CONTRAST_JS 그대로).
C-09: 기본 하네스 서버는 세션 공유. 이 파일의 로그 단언은 자기 전용 서버(8012)에서만 하고, 그 서버도 문서 하나만 쓴다.
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import sync_playwright

from conftest import _stop_backend, _wait, bar_toggle, dock_bookmark_count, move_segment
from test_t14_design import CONTRAST_JS
from prefetch_rules import is_prefetch_request, user_events

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
EVID = ROOT / "docs" / "evidence" / "T25"
DIST = ROOT / "frontend" / "dist"
FRONT = "http://127.0.0.1:5173"
AUTH_PORT = 8011
RET_PORT = 8012
SLOW_MS = 240_000  # Docling 모델 로드·변환 대기 상한(다른 e2e와 같은 값)
RETENTION_SECONDS = 20  # 짧은 보관 시간(실제 기본 1800). 첫 구간 그림 요청이 끝난 뒤 만료되도록 여유를 둔다.
SWEEP_SECONDS = 1
EXPIRY_WAIT_S = RETENTION_SECONDS + 60  # 폴더 삭제 관찰 상한

NOTICE = {
    "ko": "올린 PDF와 변환 결과는 읽는 동안에만 서버에 임시로 보관됩니다. 마지막으로 사용한 뒤 30분이 지나거나 서버가 쉬는 상태가 되면 삭제됩니다.",
    "en": "Uploaded PDFs and converted text are kept on the server only while you read. They are deleted 30 minutes after last use, or when the server goes to sleep.",
}
AUTH_TEXT = {
    "ko": {"title": "비밀번호 입력", "label": "비밀번호", "failed": "비밀번호가 맞지 않습니다. 다시 입력해 주세요.", "required": "비밀번호 확인이 필요합니다. 비밀번호를 입력한 뒤 다시 시도해 주세요."},
    "en": {"title": "Enter password", "label": "Password", "failed": "The password is incorrect. Please enter it again.", "required": "A password check is needed. Enter the password, then try again."},
}
CONTRAST = {}
RESULTS = {}


@pytest.fixture(scope="module", autouse=True)
def _evidence():
    CONTRAST.clear()
    yield
    if CONTRAST:
        EVID.mkdir(parents=True, exist_ok=True)
        out = {"method": "WCAG 2.x relative luminance ratio of getComputedStyle color over composited background (same JS as T14); text 4.5, input border 3", "results": dict(sorted(CONTRAST.items()))}
        (EVID / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("T25 RESULTS", json.dumps(RESULTS, ensure_ascii=False))


@pytest.fixture(scope="module")
def static_dist():
    """배포본과 같은 정적 화면(빌드 결과). frontend/dist는 Git 제외 산출물이다."""
    r = subprocess.run([shutil.which("npm"), "--prefix", str(ROOT / "frontend"), "run", "build"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert (DIST / "index.html").is_file()
    return DIST


def _spawn(port: int, tmp: Path, extra_env: dict):
    """별도 백엔드(정적 서빙 포함). 기본 하네스(conftest.servers)와 무관하다."""
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({"TMPDIR": str(tmp), "TEMP": str(tmp), "TMP": str(tmp)})
    env.update(extra_env)
    log_path = tmp.parent / f"backend{port}.log"
    log_file = open(log_path, "wb")
    p = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT / "backend",
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    try:
        _wait(f"http://127.0.0.1:{port}/api/health")
    except Exception:
        _stop_backend(p, log_path)
        log_file.close()
        raise
    return p, log_path, log_file


@pytest.fixture(scope="module")
def auth_server(static_dist, tmp_path_factory):
    password = secrets.token_urlsafe(18)  # 실행마다 새 값. 출력·파일에 쓰지 않는다.
    tmp = tmp_path_factory.mktemp("t25-auth") / "tmp"
    p, log_path, log_file = _spawn(AUTH_PORT, tmp, {"FLOWREADER_PASSWORD": password, "FLOWREADER_STATIC_DIR": str(static_dist)})
    try:
        yield {"base": f"http://127.0.0.1:{AUTH_PORT}", "password": password, "log": log_path}
    finally:
        try:
            _stop_backend(p, log_path)
        finally:
            log_file.close()
        text = log_path.read_text(encoding="utf-8", errors="replace")
        assert password not in text  # 비밀번호가 서버 로그에 없다


@pytest.fixture(scope="module")
def retention_server(static_dist, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("t25-ret") / "tmp"
    env = {"FLOWREADER_STATIC_DIR": str(static_dist), "FLOWREADER_RETENTION_SECONDS": str(RETENTION_SECONDS), "FLOWREADER_SWEEP_SECONDS": str(SWEEP_SECONDS)}
    env_clear = {"FLOWREADER_PASSWORD": ""}  # 사용자 셸에 값이 있어도 이 서버는 인증 꺼짐
    p, log_path, log_file = _spawn(RET_PORT, tmp, {**env, **env_clear})
    try:
        yield {"base": f"http://127.0.0.1:{RET_PORT}", "tmp": tmp}
    finally:
        try:
            _stop_backend(p, log_path)
        finally:
            log_file.close()


@pytest.fixture()
def browser():
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


def new_page(browser, width, height, storage=None):
    ctx = browser.new_context(viewport={"width": width, "height": height})
    if storage:
        ctx.add_init_script("".join(f"try{{localStorage.setItem({json.dumps(k)},{json.dumps(v)})}}catch(e){{}};" for k, v in storage.items()))  # T17과 같은 방식
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    return pg


def goto_settled(pg, url):
    """첫 화면 + `GET /api/session` 응답까지 기다린다(비밀번호 화면 여부가 정해진 뒤)."""
    with pg.expect_response(lambda r: r.url.endswith("/api/session") and r.request.method == "GET") as resp:
        pg.goto(url)
    assert resp.value.status == 200
    pg.get_by_test_id("app-root").wait_for()
    return resp.value.json()


LAYOUT_JS = """(ids) => {
    const out = [], de = document.documentElement;
    if (de.scrollWidth > de.clientWidth) out.push('horizontal overflow ' + de.scrollWidth + '>' + de.clientWidth);
    if (document.body.scrollWidth > de.clientWidth) out.push('body overflow');
    const els = ids.map(t => ({ t, e: document.querySelector('[data-testid="' + t + '"]') }));
    for (const { t, e } of els) {
        if (!e) { out.push('missing ' + t); continue; }
        const r = e.getBoundingClientRect();
        if (r.left < -0.5 || r.right > de.clientWidth + 0.5) out.push('outside ' + t);
        if (e.scrollWidth > e.clientWidth + 1) out.push('clipped ' + t);
    }
    for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
        if (!els[i].e || !els[j].e) continue;
        const a = els[i].e.getBoundingClientRect(), b = els[j].e.getBoundingClientRect();
        const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (w > 0.5 && h > 0.5) out.push('overlap ' + els[i].t + ' / ' + els[j].t);
    }
    return out;
}"""


# ---------- 비밀번호 미설정: 기본 하네스(8000·5173) 그대로 ----------

def test_q_r2_auth_1_real_password_unset_shows_no_password_screen(servers, browser):
    pg = new_page(browser, 390, 844)
    info = goto_settled(pg, FRONT + "/")
    assert info["authRequired"] is False
    assert pg.get_by_test_id("screen-auth").count() == 0
    assert pg.get_by_test_id("screen-open").is_visible()
    assert pg.get_by_role("navigation").count() == 1
    assert pg.get_by_test_id("open-retention-notice").inner_text().strip() == NOTICE["ko"]


# ---------- 비밀번호 화면 흐름 (8011) ----------

@pytest.mark.parametrize("lang", ["ko", "en"])
def test_q_r2_auth_1_real_password_screen_login_reload_and_cookie_loss(auth_server, browser, lang):
    base, pw_value = auth_server["base"], auth_server["password"]
    txt = AUTH_TEXT[lang]
    pg = new_page(browser, 390, 844, {"flowreader.lang": lang})
    info = goto_settled(pg, base + "/")
    assert info == {"authRequired": True, "authenticated": False}
    # 첫 화면이 비밀번호 화면
    pg.get_by_test_id("screen-auth").wait_for()
    assert pg.get_by_test_id("screen-open").is_hidden()
    assert pg.get_by_role("navigation").count() == 0
    assert pg.locator('[data-testid="screen-auth"] h2').inner_text().strip() == txt["title"]
    field = pg.get_by_label(txt["label"], exact=True)
    assert field.get_attribute("type") == "password" and field.get_attribute("autocomplete") == "current-password"
    assert pg.evaluate("document.querySelectorAll('[role=status],[aria-live],[role=alert]').length") == 1
    # 쿠키 없는 보호 API는 401 auth_required (브라우저 컨텍스트 요청)
    r = pg.request.post(base + "/api/documents/0123456789abcdef/segments", data={"startPage": 1, "endPage": 5})
    assert r.status == 401 and r.json()["error"]["code"] == "auth_required"
    # 틀린 비밀번호 -> 글자 안내
    field.fill("wrong-" + secrets.token_hex(4))
    t0 = time.perf_counter()
    with pg.expect_response(lambda r: r.url.endswith("/api/session") and r.request.method == "POST") as resp:
        pg.get_by_test_id("auth-submit").click()
    assert resp.value.status == 401
    RESULTS[f"auth_failed_roundtrip_s_{lang}"] = round(time.perf_counter() - t0, 2)
    pg.get_by_test_id("auth-error").wait_for()
    assert pg.get_by_test_id("auth-error").inner_text().strip() == txt["failed"]
    assert pg.get_by_test_id("live-region").inner_text().strip() == txt["failed"]
    assert pg.get_by_test_id("auth-password").input_value() != pw_value
    # 맞는 비밀번호 -> 문서 열기 -> 샘플 첫 구간
    field.fill(pw_value)
    with pg.expect_response(lambda r: r.url.endswith("/api/session") and r.request.method == "POST") as resp:
        pg.get_by_test_id("auth-submit").click()
    assert resp.value.status == 204
    pg.get_by_test_id("screen-open").wait_for(state="visible")
    assert pg.get_by_test_id("screen-auth").count() == 0
    cookies = pg.context.cookies()
    names = [c["name"] for c in cookies]
    assert names.count("flowreader_session") == 1
    c = next(c for c in cookies if c["name"] == "flowreader_session")
    assert c["httpOnly"] is True and c["sameSite"] == "Lax"
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        pg.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    assert up.value.status == 201
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    assert pg.locator('[data-testid="reader-body"] [data-block-id]').count() > 0
    # 새로고침 뒤 다시 묻지 않음
    info = goto_settled(pg, base + "/")
    assert info == {"authRequired": True, "authenticated": True}
    assert pg.get_by_test_id("screen-auth").count() == 0
    assert pg.get_by_test_id("screen-open").is_visible()
    # 쿠키 삭제 뒤 다음 요청에서 비밀번호 화면으로 복귀 (읽기 화면의 "다음 구간" 요청)
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST"):
        pg.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    pg.context.clear_cookies()
    with pg.expect_response(lambda r: "/segments" in r.url) as seg:
        pg.get_by_test_id("next-segment").click()
    assert seg.value.status == 401
    pg.get_by_test_id("screen-auth").wait_for()
    assert pg.get_by_test_id("auth-error").inner_text().strip() == txt["required"]
    assert pg.get_by_role("navigation").count() == 0
    # 다시 로그인하면 읽던 화면으로 돌아오고 블록은 그대로
    pg.get_by_test_id("auth-password").fill(pw_value)
    pg.get_by_test_id("auth-submit").click()
    pg.get_by_test_id("screen-reader").wait_for(state="visible")
    assert pg.locator('[data-testid="reader-body"] [data-block-id]').count() > 0
    pg.context.close()


@pytest.mark.parametrize("width,height", [(390, 844), (360, 800)])
@pytest.mark.parametrize("lang", ["ko", "en"])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_q_r2_auth_1_real_password_screen_layout_targets_contrast(auth_server, browser, theme, lang, width, height):
    pg = new_page(browser, width, height, {"flowreader.theme": theme, "flowreader.lang": lang})
    goto_settled(pg, auth_server["base"] + "/")
    pg.get_by_test_id("screen-auth").wait_for()
    assert pg.evaluate("document.documentElement.dataset.theme") == theme
    pg.get_by_test_id("auth-password").fill("wrong-" + secrets.token_hex(4))
    pg.get_by_test_id("auth-submit").click()
    pg.get_by_test_id("auth-error").wait_for()
    problems = pg.evaluate(LAYOUT_JS, ["auth-desc", "auth-password", "auth-submit", "auth-error"])
    assert problems == []
    for tid in ["auth-password", "auth-submit"]:
        box = pg.get_by_test_id(tid).bounding_box()
        assert box["height"] >= 44 and box["width"] >= 44, (tid, box)
    assert pg.evaluate("document.querySelectorAll('[role=status],[aria-live],[role=alert]').length") == 1
    items = [
        {"name": "auth title", "sel": '[data-testid="screen-auth"] > h2', "kind": "text"},
        {"name": "auth desc", "sel": '[data-testid="auth-desc"]', "kind": "text"},
        {"name": "auth label", "sel": '[data-testid="auth-form"] label', "kind": "text"},
        {"name": "auth input text", "sel": '[data-testid="auth-password"]', "kind": "text"},
        {"name": "auth submit text", "sel": '[data-testid="auth-submit"]', "kind": "text"},
        {"name": "auth error", "sel": '[data-testid="auth-error"]', "kind": "text"},
        {"name": "live region", "sel": '[data-testid="live-region"]', "kind": "text"},
        {"name": "auth input border", "sel": '[data-testid="auth-password"]', "kind": "border"},
    ]
    res = pg.evaluate(CONTRAST_JS, items)
    CONTRAST[f"auth/{lang}/{theme}/{width}px"] = res
    for r in res:
        assert r.get("missing") is not True and r["pass"] is True, r
    pg.context.close()


# ---------- 보관 안내 DEC-156 문구 (기본 하네스) ----------

@pytest.mark.parametrize("stored", [False, True], ids=["default", "24px-2.0"])
@pytest.mark.parametrize("width,height", [(390, 844), (360, 800)])
@pytest.mark.parametrize("lang", ["ko", "en"])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_q_ui_notice_1_real_t25_text_layout_contrast(servers, browser, theme, lang, width, height, stored):
    storage = {"flowreader.theme": theme, "flowreader.lang": lang}
    if stored:
        storage.update({"flowreader.fontSizePx": "24", "flowreader.lineHeight": "2"})
    pg = new_page(browser, width, height, storage)
    goto_settled(pg, FRONT + "/")
    notice = pg.get_by_test_id("open-retention-notice")
    notice.wait_for()
    assert notice.inner_text().strip() == NOTICE[lang]
    assert notice.evaluate("e => e.tagName") == "P"
    assert notice.evaluate("e => e.closest('[role=status],[aria-live],[role=alert]') === null && !e.hasAttribute('role') && !e.hasAttribute('aria-live')")
    # 위치 불변: 파일 선택 버튼 아래, 문서 열기 화면 안 마지막 요소
    # T22(DR-03 §4): 안내는 열기 화면 맨 아래 보관 안내 박스 안에 있다 -> 박스가 화면의 마지막 요소이고 안내가 박스의 마지막 요소(DEC-095 같은 의미)
    # T32(DEC-233 (A), DEC-095 같은 의미): 박스 뒤에는 홈 화면 안내(open-homescreen-notice) 하나만 올 수 있고, 있으면 그것이 .open-stage의 마지막 요소다.
    # 그 밖의 뒤따르는 형제는 여전히 0(안내가 없으면 기존 단언과 같은 결과).
    assert notice.evaluate(
        "e => { const box = e.parentElement, scr = e.closest('[data-testid=screen-open]'); if (!scr || !box.classList.contains('open-notice-box') || e !== box.lastElementChild) return false;"
        " const last = (n) => { const s = n.nextElementSibling; if (!s) return true; return s.dataset.testid === 'open-homescreen-notice' && s === n.parentElement.lastElementChild && n.parentElement.classList.contains('open-stage'); };"
        " let n = box; while (n.parentElement !== scr) { if (!last(n)) return false; n = n.parentElement; } return n === scr.lastElementChild; }"
    )
    assert notice.evaluate("e => !!(document.querySelector('[data-testid=choose-file]').compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING)")
    problems = pg.evaluate(LAYOUT_JS, ["choose-file", "open-retention-notice"])
    assert problems == []
    res = pg.evaluate(CONTRAST_JS, [{"name": "retention notice", "sel": '[data-testid="open-retention-notice"]', "kind": "text"}])
    CONTRAST[f"notice/{lang}/{theme}/{width}px/{'24px-2.0' if stored else 'default'}"] = res
    assert res[0]["pass"] is True, res
    pg.context.close()


# ---------- 30분 보관(짧게) 뒤 재업로드 1회 (8012) ----------

def _doc_dirs(tmp: Path, doc_id: str):
    return [p for p in tmp.glob(f"flowreader-*/{doc_id}") if p.exists()]


def _log(base, doc_id):
    r = httpx.get(f"{base}/api/documents/{doc_id}/log", timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["events"]


def test_q_r2_retention_1_real_expiry_reupload_converts_only_new_window(retention_server, browser):
    base, tmp = retention_server["base"], retention_server["tmp"]
    pg = new_page(browser, 390, 844)
    info = goto_settled(pg, base + "/")
    assert info["authRequired"] is False
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        pg.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    doc_id = up.value.json()["documentId"]
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    pg.wait_for_load_state("networkidle")  # 첫 구간 그림 요청까지 끝난 뒤부터 보관 시간을 잰다
    before_ids = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].map(e => e.dataset.blockId)")
    assert before_ids and all(b.startswith(doc_id + ":") for b in before_ids)
    # 북마크 1개
    bid = pg.evaluate("document.querySelector('[data-testid=reader-body] p[data-kind=paragraph]').dataset.blockId")
    bar_toggle(pg, bid)
    assert json.loads(pg.evaluate(f"localStorage.getItem('flowreader.bookmarks.{doc_id}')") or "[]")
    RESULTS["doc_dir_seen_before_wait"] = bool(_doc_dirs(tmp, doc_id))
    # 만료 대기: 폴더가 사라질 때까지(로그 API는 접근 시각을 갱신하므로 부르지 않는다)
    t0 = time.perf_counter()
    while _doc_dirs(tmp, doc_id):
        assert time.perf_counter() - t0 < EXPIRY_WAIT_S, "document folder was not deleted after retention"
        time.sleep(0.5)
    RESULTS["expiry_observed_after_s"] = round(time.perf_counter() - t0, 1)
    # 만료 뒤 API는 document_not_found
    r = httpx.post(f"{base}/api/documents/{doc_id}/segments", json={"startPage": 1, "endPage": 5}, timeout=30)
    assert r.status_code == 404 and r.json()["error"]["code"] == "document_not_found"
    # "다음 구간" -> 404 -> 들고 있는 파일 재업로드 1회 -> 같은 구간 재시도 1회
    seen = []
    pg.on("request", lambda q: seen.append((q.method, q.url.split(base, 1)[-1])) if "/api/" in q.url and not is_prefetch_request(q) else None)  # T54: 미리 준비(404 뒤 중단)는 세지 않는다
    pg.get_by_test_id("next-segment").click()
    pg.wait_for_function("document.querySelector('[data-testid=segment-status]')?.textContent === '1–10쪽 준비 완료'", timeout=SLOW_MS)
    api_calls = [c for c in seen if "/assets/" not in c[1]]
    assert api_calls == [
        ("POST", f"/api/documents/{doc_id}/segments"),
        ("POST", "/api/documents"),
        ("POST", f"/api/documents/{doc_id}/segments"),
    ], api_calls
    events = user_events(_log(base, doc_id))  # T54: 사용자 요청만. 전체 parse 수는 아래 events2가 본다
    kinds = [(e["event"], e.get("start"), e.get("end")) for e in events]
    assert [k for k in kinds if k[0] == "open"] == [("open", None, None)]
    assert [k for k in kinds if k[0] != "open"] == [("segment_request", 6, 10), ("parse", 6, 10)], kinds
    parse = next(e for e in events if e["event"] == "parse")
    assert parse["processedPages"] == [6, 7, 8, 9, 10]
    # 1–5 되읽기: 서버 요청·재변환 0, 화면 블록 유지
    seen.clear()
    move_segment(pg, 1)  # T23(DEC-140): 구 segment-select("1") + segment-go → 구간 시트의 [1–5] 칩
    pg.wait_for_function("document.querySelector('[data-testid=live-region]')?.textContent === '1–5쪽 준비 완료'", timeout=30_000)
    assert [c for c in seen if "/segments" in c[1] or c[1] == "/api/documents"] == []
    after_ids = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].map(e => e.dataset.blockId)")
    assert set(before_ids) <= set(after_ids)
    assert all(b.startswith(doc_id + ":") for b in after_ids)  # 같은 documentId
    events2 = _log(base, doc_id)
    assert [e for e in events2 if e["event"] == "parse" and e["start"] == 1] == []
    assert len([e for e in events2 if e["event"] == "parse"]) == 1
    # 북마크 유지
    assert any(b.get("blockId") == bid for b in json.loads(pg.evaluate(f"localStorage.getItem('flowreader.bookmarks.{doc_id}')")))
    assert dock_bookmark_count(pg).strip().endswith(" 1")  # T23: 독 북마크 칸의 개수 글자(구 "북마크 목록 (1)")
    pg.context.close()
