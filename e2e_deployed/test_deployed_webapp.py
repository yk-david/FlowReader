"""배포본 홈 화면 웹앱 확인 (T32 K11, Q-R2-PWA-1, DEC-219 (c)). 서버를 띄우지 않고 배포(미리보기) 주소에 요청한다.

- 매니페스트·아이콘 4개가 쿠키 없이 200, 올바른 `Content-Type`(index.html 폴백 아님), PNG 크기가 선언과 같음.
- 시스템 Chrome 영구 프로필(임시 user-data-dir. 일반 컨텍스트는 시크릿이라 `in-incognito` 오류)로 첫 화면을 열고
  CDP `Page.getAppManifest` 오류 0·`Page.getInstallabilityErrors` 오류 0. 원문 JSON을 docs/evidence/T32/deployed/에 남긴다.
비밀번호는 쓰지 않는다(정적 파일은 인증 밖). 환경 변수 규칙은 conftest(둘 다 없으면 skip).
실행: `backend/.venv/bin/python -m pytest e2e_deployed/test_deployed_webapp.py -rA`
"""

import json
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

from conftest import REQUEST_TIMEOUT_S, RESULTS

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "docs" / "evidence" / "T32" / "deployed"
ICONS = {"/icon-192.png": 192, "/icon-512.png": 512, "/icon-maskable-512.png": 512, "/apple-touch-icon.png": 180}
WANT_ICONS = [("/icon-192.png", "192x192", "image/png"), ("/icon-512.png", "512x512", "image/png"), ("/icon-maskable-512.png", "512x512", "image/png")]


def test_deployed_webapp_manifest_and_icons_public_with_content_type(base_url, awake):
    with httpx.Client(base_url=base_url, timeout=REQUEST_TIMEOUT_S) as c:  # 쿠키 없음
        r = c.get("/manifest.webmanifest")
        assert r.status_code == 200
        assert r.headers["content-type"].split(";")[0].strip() == "application/manifest+json", r.headers["content-type"]
        m = r.json()
        assert (m["name"], m["short_name"], m["display"], m["start_url"], m["scope"], m["id"]) == ("FlowReader", "FlowReader", "standalone", "/", "/", "/")
        assert [(i["src"], i["sizes"], i["type"]) for i in m["icons"]] == WANT_ICONS
        sizes = {}
        for path, size in ICONS.items():
            r = c.get(path)
            assert r.status_code == 200, path
            assert r.headers["content-type"] == "image/png", (path, r.headers["content-type"])
            assert r.content[:8] == b"\x89PNG\r\n\x1a\n", path
            sizes[path] = [int.from_bytes(r.content[16:20], "big"), int.from_bytes(r.content[20:24], "big")]
            assert sizes[path] == [size, size], path
        html = c.get("/").text
        assert 'rel="manifest" href="/manifest.webmanifest"' in html and "viewport-fit=cover" in html
    RESULTS["webapp_icon_sizes"] = sizes


def test_deployed_webapp_chrome_manifest_and_installability(base_url, awake, tmp_path):
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(tmp_path / "profile"), channel="chrome", viewport={"width": 390, "height": 844})
        try:
            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            pg.set_default_timeout(REQUEST_TIMEOUT_S * 1000)
            pg.goto(base_url + "/")
            pg.get_by_test_id("app-root").wait_for()
            pg.wait_for_load_state("networkidle")
            cdp = ctx.new_cdp_session(pg)
            manifest = cdp.send("Page.getAppManifest")
            inst = cdp.send("Page.getInstallabilityErrors")
            version = ctx.browser.version if ctx.browser else pg.evaluate("navigator.userAgent")
        finally:
            ctx.close()
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "cdp-deployed.json").write_text(json.dumps({"chrome": version, "getAppManifest": manifest, "getInstallabilityErrors": inst}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    assert manifest["errors"] == [], manifest["errors"]
    assert manifest["url"] == base_url + "/manifest.webmanifest"
    parsed = manifest["manifest"]
    assert parsed["name"] == "FlowReader" and parsed["display"] == "kStandalone"
    assert parsed["startUrl"] == base_url + "/" and parsed["scope"] == base_url + "/"
    assert [(i["url"], i["sizes"], i["type"]) for i in parsed["icons"]] == [(base_url + s, z, t) for s, z, t in WANT_ICONS]
    assert inst["installabilityErrors"] == [], inst
    RESULTS["webapp_installability_errors"] = len(inst["installabilityErrors"])
