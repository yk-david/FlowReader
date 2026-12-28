"""T32 e2e (R: 실제 uvicorn + 빌드 결과 정적 서빙 + 실제 Docling + 시스템 Chrome). Q-R2-PWA-1·2, docs/tasks/T32.md K2~K9.

- 자기 전용 백엔드 8014만 쓴다(기본 하네스 8000·5173과 T17 8010·T25 8011·8012·T26 8013과 겹치지 않음). 서버 캐시·세션·로그가
  이 프로세스에만 있으므로 공유 샘플의 "첫 변환"을 다른 파일과 나눠 갖지 않는다(T31 교훈). 서버 임시 폴더는 테스트 폴더로 돌린다.
- 비밀번호는 실행마다 새로 만든 임의 값(파일·로그·출력에 쓰지 않음). `npm --prefix frontend run build` 결과를 `FLOWREADER_STATIC_DIR`로 서빙
  (배포본과 같은 한 서비스 모양).
- K3: 일반(시크릿) 컨텍스트는 `in-incognito` 설치 가능성 오류가 나므로 `launch_persistent_context`(임시 user-data-dir)로 연다(DEC-219 (c)).
- K6·K7의 standalone은 `add_init_script`로 `navigator.standalone = true`를 흉내 낸다(M, 이름에 mock). desktop Chrome은 standalone·safe-area를
  재현하지 못한다. iOS 동작은 K14(PO 실기기)뿐이다.
- K8: viewport 메타만 다른 두 화면을 비교한다. "전" 컨텍스트는 같은 서버의 index.html 응답에서 viewport `content`만 기준점(apply) 값
  `width=device-width, initial-scale=1.0`으로 바꿔(page.route) 받는다. 번들·CSS·안내 문구는 같으므로 차이는 `viewport-fit=cover` 하나다.
- C-09: 로그 단언은 이 파일 전용 서버의 문서 로그(문서 하나)로 한다. K9가 먼저 돌아 1–5를 실제 변환하고, K8은 같은 서버에서 cache_hit만 낸다.
증거: docs/evidence/T32/e2e/ (cdp-local.json, head.json, theme-color.json, layout.json, contrast.json, k8-rects.json, shots/*.png).
"""
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import sync_playwright

from conftest import _stop_backend, _wait, open_sheet, close_sheet, set_theme, settle_frames
from test_dr03_immersive import enter_original_page
from test_t14_design import CONTRAST_JS
from prefetch_rules import assert_prefetch_at_most_next, log_counts, user_events

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
KEY = json.loads((ROOT / "samples" / "sample-11p.answer.json").read_text(encoding="utf-8"))
EVID = ROOT / "docs" / "evidence" / "T32" / "e2e"
SHOTS = EVID / "shots"
# 착수 기준점(Git 제외 증거). 증거 JSON에 함께 적을 때만 읽고, 없으면 null로 남긴다(C-13: 수집·import 때 필수로 읽지 않는다).
BASELINE_PATH = ROOT / "docs" / "evidence" / "T32" / "apply" / "baseline.json"


def _baseline():
    return json.loads(BASELINE_PATH.read_text(encoding="utf-8")) if BASELINE_PATH.is_file() else None
DIST = ROOT / "frontend" / "dist"
PORT = 8014
BASE = f"http://127.0.0.1:{PORT}"
SLOW_MS = 240_000  # Docling 모델 로드·변환 대기 상한(다른 e2e와 같은 값)
SIZES = {390: 844, 360: 800}
OLD_VIEWPORT = "width=device-width, initial-scale=1.0"  # 기준점(apply) index.html의 viewport content
NEW_VIEWPORT = "width=device-width, initial-scale=1.0, viewport-fit=cover"
ICONS = {"/icon-192.png": 192, "/icon-512.png": 512, "/icon-maskable-512.png": 512, "/apple-touch-icon.png": 180}
SURFACE = {"light": "#ffffff", "dark": "#1c1e21"}
OPEN_NOTICE = {
    "ko": "iPhone에서 홈 화면에 추가한 앱은 Safari와 저장 공간·로그인이 따로라, 목록이 따로 쌓이고 비밀번호를 한 번 더 입력해야 합니다.",
    "en": "On iPhone, an app added to the Home Screen keeps its storage and sign-in separate from Safari, so it has its own list and asks for the password again.",
}
AUTH_NOTICE = {
    "ko": "홈 화면 앱은 Safari와 로그인이 따로라 비밀번호를 한 번 더 입력합니다.",
    "en": "The Home Screen app signs in separately from Safari, so enter the password once more.",
}
STANDALONE_JS = "Object.defineProperty(navigator, 'standalone', { value: true, configurable: true });"  # M: iOS 홈 화면 앱 흉내
LIVE_COUNT_JS = "document.querySelectorAll('[role=status],[aria-live],[role=alert]').length"
EVIDENCE = {"contrast": {}, "layout": {}, "k8": {}, "theme": {}}

LAYOUT_JS = """(ids) => {
    const out = [], de = document.documentElement;
    if (de.scrollWidth > de.clientWidth) out.push('horizontal overflow ' + de.scrollWidth + '>' + de.clientWidth);
    if (document.body.scrollWidth > de.clientWidth) out.push('body overflow');
    const els = ids.map(t => ({ t, e: document.querySelector('[data-testid="' + t + '"]') }));
    for (const { t, e } of els) {
        if (!e) { out.push('missing ' + t); continue; }
        const r = e.getBoundingClientRect();
        if (r.left < -0.5 || r.right > de.clientWidth + 0.5) out.push('outside ' + t);
        if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1) out.push('clipped ' + t);
    }
    for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
        if (!els[i].e || !els[j].e) continue;
        const a = els[i].e.getBoundingClientRect(), b = els[j].e.getBoundingClientRect();
        const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (w > 0.5 && h > 0.5) out.push('overlap ' + els[i].t + ' / ' + els[j].t);
    }
    return out;
}"""

MEASURE_JS = """() => { const d = document.documentElement, b = document.querySelector('.open-notice-box'), r = b ? b.getBoundingClientRect() : null;
    return { scrollWidth: d.scrollWidth, clientWidth: d.clientWidth, scrollHeight: d.scrollHeight, noticeBox: r && { top: r.top, bottom: r.bottom, h: r.height } }; }"""

RECT_JS = """(sel) => { const e = document.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect();
    return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, w: r.width, h: r.height }; }"""

# env(safe-area-inset-bottom)의 실제 계산값(px): 임시 요소의 padding-bottom으로 읽는다.
SAFE_AREA_JS = """() => { const e = document.createElement('div'); e.style.cssText = 'position:fixed;padding-bottom:env(safe-area-inset-bottom);visibility:hidden';
    document.body.appendChild(e); const v = getComputedStyle(e).paddingBottom; e.remove(); return v; }"""

HEAD_JS = """() => { const q = (s) => [...document.head.querySelectorAll(s)];
    const pick = (s, a) => q(s).map(e => e.getAttribute(a));
    return {
        manifest: pick('link[rel="manifest"]', 'href'), appleTouchIcon: pick('link[rel="apple-touch-icon"]', 'href'),
        themeColor: q('meta[name="theme-color"]').map(e => [e.getAttribute('media'), e.getAttribute('content')]),
        appleCapable: pick('meta[name="apple-mobile-web-app-capable"]', 'content'), mobileCapable: pick('meta[name="mobile-web-app-capable"]', 'content'),
        appleTitle: pick('meta[name="apple-mobile-web-app-title"]', 'content'), statusBar: pick('meta[name="apple-mobile-web-app-status-bar-style"]', 'content'),
        viewport: pick('meta[name="viewport"]', 'content'),
        serviceWorker: !!(navigator.serviceWorker && navigator.serviceWorker.controller),
    }; }"""


def ns(s):
    return re.sub(r"\s+", "", s or "")


@pytest.fixture(scope="module", autouse=True)
def _evidence():
    for v in EVIDENCE.values():
        v.clear()
    yield
    EVID.mkdir(parents=True, exist_ok=True)
    out = {
        "contrast.json": EVIDENCE["contrast"] and {"method": "WCAG 2.x relative luminance ratio of getComputedStyle color over composited background (CONTRAST_JS of T14); text 4.5", "results": dict(sorted(EVIDENCE["contrast"].items()))},
        "layout.json": EVIDENCE["layout"] and {"baseline": _baseline(), "results": dict(sorted(EVIDENCE["layout"].items()))},
        "k8-rects.json": EVIDENCE["k8"],
        "theme-color.json": EVIDENCE["theme"],
    }
    for name, data in out.items():
        if data:
            (EVID / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture(scope="module")
def static_dist():
    """배포본과 같은 정적 화면(빌드 결과). frontend/dist는 Git 제외 산출물이다."""
    r = subprocess.run([shutil.which("npm"), "--prefix", str(ROOT / "frontend"), "run", "build"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert (DIST / "index.html").is_file() and (DIST / "manifest.webmanifest").is_file()
    return DIST


@pytest.fixture(scope="module")
def server(static_dist, tmp_path_factory):
    password = secrets.token_urlsafe(18)  # 실행마다 새 값. 출력·파일에 쓰지 않는다.
    tmp = tmp_path_factory.mktemp("t32") / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({"TMPDIR": str(tmp), "TEMP": str(tmp), "TMP": str(tmp), "FLOWREADER_STATIC_DIR": str(static_dist), "FLOWREADER_PASSWORD": password})
    log_path = tmp.parent / f"backend{PORT}.log"
    log_file = open(log_path, "wb")
    p = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=ROOT / "backend", env=env, stdout=log_file, stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    try:
        _wait(f"{BASE}/api/health")
        yield {"password": password}
    finally:
        try:
            _stop_backend(p, log_path)
        finally:
            log_file.close()
        assert password not in log_path.read_text(encoding="utf-8", errors="replace")  # 비밀번호가 서버 로그에 없다


@pytest.fixture()
def browser(server):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


def new_page(browser, width=390, theme=None, lang=None, standalone=False, color_scheme="light", old_viewport=False):
    ctx = browser.new_context(viewport={"width": width, "height": SIZES[width]}, color_scheme=color_scheme)
    storage = {}
    if theme:
        storage["flowreader.theme"] = theme
    if lang:
        storage["flowreader.lang"] = lang
    if storage:
        ctx.add_init_script("".join(f"try{{localStorage.setItem({json.dumps(k)},{json.dumps(v)})}}catch(e){{}};" for k, v in storage.items()))
    if standalone:
        ctx.add_init_script(STANDALONE_JS)
    if old_viewport:
        def swap(route):
            resp = route.fetch()
            body = resp.text()
            assert body.count(f'content="{NEW_VIEWPORT}"') == 1
            route.fulfill(response=resp, body=body.replace(f'content="{NEW_VIEWPORT}"', f'content="{OLD_VIEWPORT}"'))
        ctx.route(lambda url: url.rstrip("/") == BASE, swap)  # 문서(index.html) 응답만. 번들·API는 그대로
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.page_errors = errors
    return pg


def login_api(pg, server):
    """비밀번호 화면을 거치지 않고 같은 컨텍스트 쿠키로 로그인한다(K7·K8의 문서 열기·읽기 화면 준비용)."""
    r = pg.context.request.post(f"{BASE}/api/session", data={"password": server["password"]})
    assert r.status == 204, r.status


def goto(pg):
    with pg.expect_response(lambda r: r.url.endswith("/api/session") and r.request.method == "GET") as resp:
        pg.goto(BASE + "/")
    assert resp.value.status == 200
    pg.get_by_test_id("app-root").wait_for()
    return resp.value.json()


def theme_metas(pg):
    return pg.evaluate("[...document.querySelectorAll('meta[name=\"theme-color\"]')].map(m => m.content)")


def pick_file(pg, path):
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        pg.set_input_files('[data-testid="file-input"]', str(path))
    assert up.value.status == 201
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)  # SLOW: 이 서버 첫 1–5 구간은 실제 변환
    pg.locator('[data-testid="reader-body"] p[data-kind="paragraph"]').first.wait_for(timeout=SLOW_MS)
    pg.wait_for_function("document.querySelector('[data-testid=segment-status]')?.textContent === '1–5쪽 준비 완료'", timeout=SLOW_MS)
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.chrome === 'shown'")
    return up.value.json()["documentId"]


def events(pg, doc_id):
    r = pg.context.request.get(f"{BASE}/api/documents/{doc_id}/log")
    assert r.status == 200, r.status
    return r.json()["events"]


def counts(ev):
    return {k: sum(1 for e in ev if e["event"] == k) for k in ("open", "segment_request", "parse", "cache_hit")}


# ---------- K2 HTTP 서빙 (쿠키 없이) ----------

def test_t32_k2_real_manifest_and_icons_public_with_content_type_api_still_locked(server):
    with httpx.Client(base_url=BASE, timeout=30) as c:
        r = c.get("/manifest.webmanifest")
        assert r.status_code == 200
        assert r.headers["content-type"].split(";")[0].strip() == "application/manifest+json"
        assert r.content == (DIST / "manifest.webmanifest").read_bytes()
        assert json.loads(r.content)["name"] == "FlowReader"
        for path, size in ICONS.items():
            r = c.get(path)
            assert r.status_code == 200, path
            assert r.headers["content-type"] == "image/png", (path, r.headers["content-type"])  # index.html 폴백(text/html) 아님
            assert r.content[:8] == b"\x89PNG\r\n\x1a\n" and int.from_bytes(r.content[16:20], "big") == size, path
            assert r.content == (DIST / path.lstrip("/")).read_bytes(), path
        # 없는 파일은 현행대로 index.html 폴백(Content-Type으로 구분)
        r = c.get("/icon-999.png")
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    # 보호 API는 쿠키 없이 401 auth_required 유지.
    # 인증 미들웨어는 본문을 읽지 않고 401 + `connection: close`를 보낸다. 요청 본문이 서버 수신 버퍼에 남은 채 소켓이 닫히면
    # 커널이 FIN 대신 RST를 보내 클라이언트가 응답을 읽기 전에 `Connection reset by peer`가 날 수 있다(재작업 1 실측: 본문 있는 요청
    # 600회 중 3회·200 KB 업로드 200회 중 23회, 본문 없는 요청 600회 x3 중 0회). 그래서 본문 없는 요청으로 보호 경로 3개를 보고,
    # 업로드는 `Expect: 100-continue`로 머리글만 보내 본문을 보내기 전에 401을 받는다(본문을 보내지 않으므로 읽지 않은 바이트 0, 600회 중 reset 0).
    for method, path in (("POST", "/api/documents/0123456789abcdef/segments"), ("POST", "/api/documents"), ("GET", "/api/documents/0123456789abcdef/log")):
        with httpx.Client(base_url=BASE, timeout=30) as c:
            r = c.request(method, path)
        assert r.status_code == 401 and r.json()["error"]["code"] == "auth_required", (method, path, r.status_code)
    status, body = _upload_without_cookie_expect_continue()
    assert status == "HTTP/1.1 401 Unauthorized" and body["error"]["code"] == "auth_required", (status, body)


def _upload_without_cookie_expect_continue():
    """쿠키 없는 멀티파트 PDF 업로드 요청(POST /api/documents)의 머리글만 보내고(`Expect: 100-continue`) 응답을 끝까지 읽는다."""
    boundary = "t32-k2-boundary"
    payload = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="a.pdf"\r\nContent-Type: application/pdf\r\n\r\n').encode() + b"%PDF-1.4\n" + f"\r\n--{boundary}--\r\n".encode()
    head = (f"POST /api/documents HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\nContent-Type: multipart/form-data; boundary={boundary}\r\n"
            f"Content-Length: {len(payload)}\r\nExpect: 100-continue\r\nConnection: close\r\n\r\n").encode()
    data = b""
    with socket.create_connection(("127.0.0.1", PORT), timeout=30) as s:
        s.sendall(head)
        while chunk := s.recv(65536):
            data += chunk
    h, _, b = data.partition(b"\r\n\r\n")
    assert not h.startswith(b"HTTP/1.1 100"), h  # 앱이 본문을 요청하지 않았다(미들웨어가 먼저 401)
    return h.split(b"\r\n")[0].decode(), json.loads(b)


# ---------- K3 Chrome 매니페스트·설치 가능성 판정 (영구 프로필) ----------

def test_t32_k3_real_chrome_persistent_profile_app_manifest_and_installability(server, tmp_path):
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(tmp_path / "profile"), channel="chrome", viewport={"width": 390, "height": 844})
        try:
            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            pg.goto(BASE + "/")
            pg.get_by_test_id("screen-auth").wait_for()
            pg.wait_for_load_state("networkidle")
            cdp = ctx.new_cdp_session(pg)
            manifest = cdp.send("Page.getAppManifest")
            inst = cdp.send("Page.getInstallabilityErrors")
            version = ctx.browser.version if ctx.browser else pg.evaluate("navigator.userAgent")
        finally:
            ctx.close()
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "cdp-local.json").write_text(json.dumps({"chrome": version, "page": BASE + "/", "getAppManifest": manifest, "getInstallabilityErrors": inst}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    assert manifest["errors"] == [], manifest["errors"]
    assert manifest["url"] == BASE + "/manifest.webmanifest"
    assert json.loads(manifest["data"]) == json.loads((DIST / "manifest.webmanifest").read_text(encoding="utf-8"))
    parsed = manifest["manifest"]  # Chrome이 해석한 값
    assert parsed["name"] == "FlowReader"
    assert parsed["display"] == "kStandalone"
    assert parsed["startUrl"] == BASE + "/" and parsed["scope"] == BASE + "/" and parsed["id"] == BASE + "/"
    assert [(i["url"], i["sizes"], i["type"]) for i in parsed["icons"]] == [
        (BASE + "/icon-192.png", "192x192", "image/png"),
        (BASE + "/icon-512.png", "512x512", "image/png"),
        (BASE + "/icon-maskable-512.png", "512x512", "image/png"),
    ]
    assert inst["installabilityErrors"] == [], inst  # 서비스 워커 요구 오류 없음(서비스 워커는 범위 밖)


# ---------- K4 head 메타 ----------

def test_t32_k4_real_head_links_and_meta_on_served_page(browser):
    pg = new_page(browser)
    goto(pg)
    head = pg.evaluate(HEAD_JS)
    EVIDENCE["theme"]["head"] = head
    (EVID).mkdir(parents=True, exist_ok=True)
    (EVID / "head.json").write_text(json.dumps(head, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    assert head["manifest"] == ["/manifest.webmanifest"]
    assert head["appleTouchIcon"] == ["/apple-touch-icon.png"]
    assert head["themeColor"] == [["(prefers-color-scheme: light)", "#ffffff"], ["(prefers-color-scheme: dark)", "#ffffff"]]  # 라이트 테마 앱이 둘 다 맞춤
    assert head["appleCapable"] == ["yes"] and head["mobileCapable"] == ["yes"]
    assert head["appleTitle"] == ["FlowReader"] and head["statusBar"] == ["default"]
    assert len(head["viewport"]) == 1
    parts = [s.strip() for s in head["viewport"][0].split(",")]
    assert parts == ["width=device-width", "initial-scale=1.0", "viewport-fit=cover"]
    assert head["serviceWorker"] is False
    assert pg.evaluate("navigator.serviceWorker ? navigator.serviceWorker.getRegistrations().then(r => r.length) : 0") == 0
    assert pg.page_errors == []
    pg.context.close()


# ---------- K9 기존 흐름 (+ K5 테마 전환 변환 0) ----------

def test_t32_k9_k5_real_password_open_read_original_library_and_theme_switch_no_conversion(browser, server):
    """느린 이유: 이 서버 첫 1–5 실제 Docling 변환. 비밀번호 화면 → 샘플 열기 → 1–5 정답표 → 테마 전환(변환 0) → 원본 4쪽 왕복 → 목록 1건."""
    pg = new_page(browser)
    info = goto(pg)
    assert info == {"authRequired": True, "authenticated": False}
    pg.get_by_test_id("screen-auth").wait_for()
    assert pg.get_by_test_id("auth-homescreen-notice").count() == 0  # 일반 탭: 안내 없음
    pg.get_by_test_id("auth-password").fill(server["password"])
    with pg.expect_response(lambda r: r.url.endswith("/api/session") and r.request.method == "POST") as resp:
        pg.get_by_test_id("auth-submit").click()
    assert resp.value.status == 204
    pg.get_by_test_id("screen-open").wait_for(state="visible")
    assert pg.get_by_test_id("open-homescreen-notice").inner_text().strip() == OPEN_NOTICE["ko"]
    doc_id = pick_file(pg, SAMPLE)
    # 1–5 정답표 대조(화면 블록)
    exp = [b for b in KEY["blocks"] if b["page"] <= 5]
    got = pg.evaluate("""() => [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].map(e => ({ kind: e.dataset.kind, page: Number(e.dataset.page), text: e.dataset.kind === 'figure' ? '' : e.textContent }))""")
    assert len(got) == len(exp)
    for i, (g, x) in enumerate(zip(got, exp)):
        assert (g["kind"], g["page"], ns(g["text"])) == (x["kind"], x["page"], ns(x.get("text", ""))), i
    ev0 = events(pg, doc_id)
    assert [(e["event"], e.get("start"), e.get("end")) for e in ev0] == [("open", None, None), ("segment_request", 1, 5), ("parse", 1, 5)], ev0
    assert next(e for e in ev0 if e["event"] == "parse")["processedPages"] == [1, 2, 3, 4, 5]
    # K5: 읽기 화면에서 테마 전환 → theme-color 동기화, 변환 로그 증가 0(Q-UI-CACHE-1)
    assert theme_metas(pg) == [SURFACE["light"]] * 2
    set_theme(pg, "dark")
    pg.wait_for_function("document.documentElement.dataset.theme === 'dark'")
    assert theme_metas(pg) == [SURFACE["dark"]] * 2
    set_theme(pg, "light")
    pg.wait_for_function("document.documentElement.dataset.theme === 'light'")
    assert theme_metas(pg) == [SURFACE["light"]] * 2
    assert counts(events(pg, doc_id)) == counts(ev0)
    # 원본 4쪽 왕복
    enter_original_page(pg, 4)
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("reader-body").wait_for()
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.chrome === 'shown'")
    # 목록(T26) 1건
    pg.get_by_test_id("reader-back").click()
    pg.get_by_test_id("screen-open").wait_for()
    pg.wait_for_function("document.querySelectorAll('[data-testid=library-item]').length === 1")
    assert pg.locator('[data-testid=library-item]').first.get_attribute("data-document-id") == doc_id
    ev1 = events(pg, doc_id)
    assert [(e["event"], e.get("start"), e.get("end")) for e in user_events(ev1)] == [("open", None, None), ("segment_request", 1, 5), ("parse", 1, 5)], ev1
    assert_prefetch_at_most_next(log_counts(ev0), log_counts(ev1))  # T54: 4쪽까지 읽으면 6–10쪽 미리 준비 1건은 있을 수 있다
    assert pg.page_errors == []
    pg.context.close()


# ---------- K5 theme-color 동기화 (문서 열기 화면) ----------

def test_t32_k5_real_theme_color_follows_manual_theme_and_survives_reload(browser, server):
    pg = new_page(browser)
    login_api(pg, server)
    goto(pg)
    pg.get_by_test_id("screen-open").wait_for()
    seen = {"start": theme_metas(pg)}
    assert seen["start"] == [SURFACE["light"]] * 2
    set_theme(pg, "dark")
    pg.wait_for_function("document.documentElement.dataset.theme === 'dark'")
    seen["dark"] = theme_metas(pg)
    assert seen["dark"] == [SURFACE["dark"]] * 2
    set_theme(pg, "light")
    pg.wait_for_function("document.documentElement.dataset.theme === 'light'")
    seen["light"] = theme_metas(pg)
    assert seen["light"] == [SURFACE["light"]] * 2
    set_theme(pg, "dark")
    goto(pg)  # 새로고침: 저장된 테마(dark)와 일치
    assert pg.evaluate("localStorage.getItem('flowreader.theme')") == "dark"
    assert pg.evaluate("document.documentElement.dataset.theme") == "dark"
    seen["reloadDark"] = theme_metas(pg)
    assert seen["reloadDark"] == [SURFACE["dark"]] * 2
    pg.context.close()
    # 기기 다크 + 시스템 테마 → 다크, 기기 다크 + 수동 라이트 → 라이트(수동 우선)
    pg = new_page(browser, color_scheme="dark")
    goto(pg)
    seen["systemDark"] = theme_metas(pg)
    assert seen["systemDark"] == [SURFACE["dark"]] * 2
    pg.context.close()
    pg = new_page(browser, color_scheme="dark", theme="light")
    goto(pg)
    seen["deviceDarkManualLight"] = theme_metas(pg)
    assert seen["deviceDarkManualLight"] == [SURFACE["light"]] * 2
    pg.context.close()
    EVIDENCE["theme"]["sequence"] = seen


# ---------- K6 안내 표시 ----------

@pytest.mark.parametrize("lang", ["ko", "en"])
def test_t32_k6_mock_standalone_password_notice_and_real_open_notice(browser, server, lang):
    # 일반 탭: 비밀번호 화면 안내 DOM 0
    pg = new_page(browser, lang=lang)
    goto(pg)
    pg.get_by_test_id("screen-auth").wait_for()
    assert pg.get_by_test_id("auth-homescreen-notice").count() == 0
    live_tab = pg.evaluate(LIVE_COUNT_JS)
    pg.context.close()
    # standalone 흉내(M): 안내 보임, 알림 영역 수 변화 0
    pg = new_page(browser, lang=lang, standalone=True)
    goto(pg)
    pg.get_by_test_id("screen-auth").wait_for()
    assert pg.evaluate("navigator.standalone") is True
    n = pg.get_by_test_id("auth-homescreen-notice")
    assert n.is_visible() and n.inner_text().strip() == AUTH_NOTICE[lang]
    assert n.evaluate("e => e.closest('[role=status],[aria-live],[role=alert]') === null && !e.hasAttribute('role') && !e.hasAttribute('aria-live')")
    assert pg.evaluate(LIVE_COUNT_JS) == live_tab == 1
    # 로그인 뒤 문서 열기 화면: 항상 안내(standalone 흉내에서도 같은 문구)
    pg.get_by_test_id("auth-password").fill(server["password"])
    pg.get_by_test_id("auth-submit").click()
    pg.get_by_test_id("screen-open").wait_for(state="visible")
    o = pg.get_by_test_id("open-homescreen-notice")
    assert o.is_visible() and o.inner_text().strip() == OPEN_NOTICE[lang]
    # DEC-231 (다): 보관 안내 상자 밖 바로 아래(.open-stage의 마지막 요소), 상자 안 순서는 T26 그대로
    assert o.evaluate("e => e.closest('.open-notice-box') === null && e.previousElementSibling.classList.contains('open-notice-box') && e.parentElement.classList.contains('open-stage')"
                      " && e === e.parentElement.lastElementChild && e.classList.contains('open-notice') && e.closest('[role=status],[aria-live],[role=alert]') === null")
    assert pg.evaluate("[...document.querySelector('.open-notice-box').children].map(e => e.dataset.testid)") == ["open-device-notice", "open-retention-notice"]
    gap = pg.evaluate("() => { const b = document.querySelector('.open-notice-box').getBoundingClientRect(), n = document.querySelector('[data-testid=open-homescreen-notice]').getBoundingClientRect(); return [n.top - b.bottom, n.left - b.left, getComputedStyle(document.querySelector('.open-stage')).rowGap]; }")
    assert gap == [14, 0, "14px"], gap  # 기존 .open-stage gap 재사용, 상자 왼쪽 끝과 정렬
    pg.context.close()
    # 일반 탭 문서 열기 화면에도 같은 안내
    pg = new_page(browser, lang=lang)
    login_api(pg, server)
    goto(pg)
    pg.get_by_test_id("screen-open").wait_for()
    assert pg.get_by_test_id("open-homescreen-notice").inner_text().strip() == OPEN_NOTICE[lang]
    assert pg.evaluate(LIVE_COUNT_JS) == live_tab
    pg.context.close()


# ---------- K7 화면 규칙 ----------

@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("lang", ["ko", "en"])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_t32_k7_mock_standalone_real_layout_overflow_contrast_auth_and_open(browser, server, theme, lang, width):
    SHOTS.mkdir(parents=True, exist_ok=True)
    tag = f"{theme}/{lang}/{width}px"
    # 비밀번호 화면(standalone 흉내 M)
    pg = new_page(browser, width, theme=theme, lang=lang, standalone=True)
    goto(pg)
    pg.get_by_test_id("screen-auth").wait_for()
    assert pg.evaluate("document.documentElement.dataset.theme") == theme
    assert pg.evaluate(LAYOUT_JS, ["auth-desc", "auth-homescreen-notice", "auth-password", "auth-submit"]) == []
    res = pg.evaluate(CONTRAST_JS, [{"name": "auth home-screen notice", "sel": '[data-testid="auth-homescreen-notice"]', "kind": "text"}])
    EVIDENCE["contrast"][f"auth/{tag}"] = res
    assert res[0].get("missing") is not True and res[0]["pass"] is True, res
    EVIDENCE["layout"][f"auth/{tag}"] = pg.evaluate(MEASURE_JS)
    pg.screenshot(path=str(SHOTS / f"auth-standalone-{theme}-{lang}-{width}.png"))
    pg.context.close()
    # 문서 열기 화면(로그인 뒤)
    pg = new_page(browser, width, theme=theme, lang=lang)
    login_api(pg, server)
    goto(pg)
    pg.get_by_test_id("screen-open").wait_for()
    pg.get_by_test_id("open-device-notice").wait_for()
    ids = ["choose-file", "open-device-notice", "open-homescreen-notice", "open-retention-notice"]
    assert pg.evaluate(LAYOUT_JS, ids) == []
    res = pg.evaluate(CONTRAST_JS, [{"name": t, "sel": f'[data-testid="{t}"]', "kind": "text"} for t in ids[1:]])
    EVIDENCE["contrast"][f"open/{tag}"] = res
    for r in res:
        assert r.get("missing") is not True and r["pass"] is True, r
    m = pg.evaluate(MEASURE_JS)
    EVIDENCE["layout"][f"open/{tag}"] = m
    assert m["scrollWidth"] <= m["clientWidth"]
    pg.screenshot(path=str(SHOTS / f"open-{theme}-{lang}-{width}.png"), full_page=True)
    pg.context.close()


# ---------- K8 viewport-fit=cover 전후 rect ----------

def _k8_measure(browser, server, width, old):
    pg = new_page(browser, width, old_viewport=old)
    login_api(pg, server)
    goto(pg)
    pg.get_by_test_id("screen-open").wait_for()
    vp = pg.evaluate("document.querySelector('meta[name=viewport]').content")
    assert vp == (OLD_VIEWPORT if old else NEW_VIEWPORT)
    out = {"viewport": vp, "safeAreaBottom": pg.evaluate(SAFE_AREA_JS), "openStage": pg.evaluate(RECT_JS, ".open-stage"), "openNoticeBox": pg.evaluate(RECT_JS, ".open-notice-box"), "open": pg.evaluate(MEASURE_JS)}
    pick_file(pg, SAMPLE)  # 이 서버에서 K9가 이미 변환했으면 cache_hit
    settle_frames(pg, 3)
    out["dock"] = pg.evaluate(RECT_JS, '[data-testid="reader-dock"]')
    out["appTop"] = pg.evaluate(RECT_JS, ".app-top")
    open_sheet(pg, "settings")
    out["sheet"] = pg.evaluate(RECT_JS, '[data-testid="sheet-settings"]')
    close_sheet(pg)
    enter_original_page(pg, 4)
    out["pill"] = pg.evaluate(RECT_JS, '[data-testid="original-pill"]')
    out["origTop"] = pg.evaluate(RECT_JS, ".orig-top")
    assert pg.page_errors == []
    pg.context.close()
    return out


@pytest.mark.parametrize("width", [390, 360])
def test_t32_k8_real_viewport_fit_cover_changes_no_rect_on_desktop_chrome(browser, server, width):
    """느린 이유: 컨텍스트 2개가 각각 샘플을 열어 읽기·시트·원본까지 간다(변환은 서버 캐시)."""
    before = _k8_measure(browser, server, width, old=True)
    after = _k8_measure(browser, server, width, old=False)
    EVIDENCE["k8"][f"{width}px"] = {"before(viewport without viewport-fit)": before, "after(viewport-fit=cover)": after}
    assert before["safeAreaBottom"] == after["safeAreaBottom"] == "0px"
    for k in ("openStage", "openNoticeBox", "dock", "appTop", "sheet", "pill", "origTop"):
        assert before[k] is not None and after[k] is not None, k
        for f in ("top", "bottom", "left", "right", "w", "h"):
            assert abs(before[k][f] - after[k][f]) <= 0.01, (k, f, before[k], after[k])
    assert before["open"] == after["open"]
