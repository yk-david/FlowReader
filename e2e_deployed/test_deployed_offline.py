"""배포본 오프라인 읽기 준비 확인 (T42 C10, Q-R3-OFFLINE-2, DEC-279·455). 업로드·변환 0. 서버를 띄우지 않고 배포(미리보기) 주소에 요청한다.

- `sw.js`는 JavaScript MIME·`no-cache`, 첫 화면 `no-cache`, 해시 자산 `immutable`, `sw.js`에 적힌 파일이 index.html 폴백이 아닌 실제 파일(C-17), `/api/*`에는 `Cache-Control` 없음.
- 시스템 Chrome 영구 프로필(임시): 비밀번호 전 등록 0 → 로그인 뒤 서비스 워커 활성·준비됨, 캐시 목록 = `sw.js`의 파일 목록, `/api/` 캐시 0, `/api/*`는 서비스 워커가 답하지 않음.
  앱을 닫고 오프라인으로 다시 열면 앱이 뜨고 오프라인으로 표시한다. 저장 문서 읽기는 로컬 e2e(e2e/test_t42_offline.py)와 실기기(C3)가 맡는다.
해제 빌드(docs/DEPLOY.md)를 배포한 주소에서는 `off`가 참이라 이 파일이 실패하는 것이 맞다.
증거: docs/evidence/T42/deployed/offline.json (주소·비밀번호 없음). 환경 변수 규칙은 conftest(둘 다 없으면 skip).
실행: `backend/.venv/bin/python -m pytest e2e_deployed/test_deployed_offline.py -rA`
"""

import json
import re
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import sync_playwright

from conftest import REQUEST_TIMEOUT_S, RESULTS

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "docs" / "evidence" / "T42" / "deployed"
READY_MS = 180_000  # 앱 파일 약 11 MB를 받는 시간 상한
REGS_JS = "async () => (await navigator.serviceWorker.getRegistrations()).map(r => ({ scope: new URL(r.scope).pathname, active: r.active?.state ?? null }))"
CACHES_JS = """async () => Object.fromEntries(await Promise.all((await caches.keys()).map(async (n) => {
    const c = await caches.open(n);
    return [n, await Promise.all((await c.keys()).map(async (r) => { const s = await c.match(r); return { path: new URL(r.url).pathname, status: s.status, type: s.headers.get('content-type'), cookie: s.headers.has('set-cookie') }; }))];
})))"""


@pytest.fixture(scope="module")
def build(base_url, awake):
    """배포된 `sw.js`에 들어 있는 빌드 정보 {version, off, files}."""
    r = httpx.get(base_url + "/sw.js", timeout=REQUEST_TIMEOUT_S)
    assert r.status_code == 200 and r.headers["content-type"].split(";")[0] in ("text/javascript", "application/javascript"), r.headers["content-type"]
    assert r.headers["cache-control"] == "no-cache"
    found = re.search(r"^const BUILD = (\{.*\});$", r.text, re.M)
    assert found, "sw.js has no build list"
    return json.loads(found.group(1))


def test_q_r3_offline_2_real_deployed_headers_and_files(base_url, build):
    files = build["files"]
    assert build["off"] is False and "/index.html" in files and not any(p.startswith("/api") for p in files)
    groups = [next(p for p in files if re.match(rx, p)) for rx in (r"/assets/index-.*\.js$", r"/assets/index-.*\.css$", r"/assets/pdf\.worker.*\.mjs$", r"/pdfjs/cmaps/", r"/pdfjs/standard_fonts/", r"/manifest\.webmanifest$", r"/apple-touch-icon\.png$")]
    seen = {}
    with httpx.Client(base_url=base_url, timeout=REQUEST_TIMEOUT_S) as c:  # 쿠키 없음
        for p in ["/", *groups]:
            r = c.get(p)
            assert r.status_code == 200 and "set-cookie" not in r.headers, p
            assert r.headers["content-type"].startswith("text/html") == (p == "/"), (p, r.headers["content-type"])
            want = "public, max-age=31536000, immutable" if p.startswith("/assets/") else "no-cache"
            assert r.headers["cache-control"] == want, (p, r.headers["cache-control"])
            seen[re.sub(r"-[\w-]{8}\.", "-*.", p)] = want
        for p in ("/api/health", "/api/session"):
            assert "cache-control" not in c.get(p).headers, p
    RESULTS["t42_headers"] = seen


def test_q_r3_offline_2_real_deployed_service_worker_and_cache(base_url, build, password, tmp_path):
    def launch(pw, offline=False):
        ctx = pw.chromium.launch_persistent_context(str(tmp_path / "profile"), channel="chrome", viewport={"width": 390, "height": 844}, locale="ko-KR")
        ctx.set_offline(offline)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        pg.set_default_timeout(60_000)
        pg.answers, pg.sent = [], []
        pg.on("response", lambda r: pg.answers.append((r.url.removeprefix(base_url), r.from_service_worker)))
        pg.on("request", lambda r: pg.sent.append((r.method, r.url.removeprefix(base_url))))
        pg.goto(base_url + "/")
        pg.get_by_test_id("app-root").wait_for()
        return ctx, pg

    with sync_playwright() as pw:
        ctx, pg = launch(pw)
        try:
            pg.get_by_test_id("screen-auth").wait_for()
            pg.wait_for_timeout(2000)
            assert pg.evaluate(REGS_JS) == [] and pg.evaluate(CACHES_JS) == {}
            pg.get_by_test_id("auth-password").fill(password.reveal())
            pg.get_by_test_id("auth-submit").click()
            pg.wait_for_function("['ready', 'failed'].includes(document.querySelector('[data-testid=offline-readiness]')?.dataset.state)", timeout=READY_MS)
            assert pg.get_by_test_id("offline-readiness").get_attribute("data-state") == "ready"
            assert pg.evaluate(REGS_JS) == [{"scope": "/", "active": "activated"}]
            held = pg.evaluate(CACHES_JS)
            assert list(held) == [f"flowreader-app-{build['version']}"]
            entries = held[f"flowreader-app-{build['version']}"]
            assert sorted(e["path"] for e in entries) == sorted(build["files"])
            assert [e for e in entries if e["status"] != 200 or e["cookie"] or e["path"].startswith("/api") or e["type"].startswith("text/html") != (e["path"] == "/index.html")] == []
            pg.answers.clear()
            pg.reload()
            pg.wait_for_function("document.querySelector('[data-testid=offline-readiness]')?.dataset.state === 'ready'")
            api = [a for a in pg.answers if a[0].startswith("/api/")]
            assert api and not any(sw for _, sw in api), api
            assert any(sw for p, sw in pg.answers if p.startswith("/assets/"))
            version = pg.evaluate("navigator.userAgentData.brands.map(b => b.version).join()")
            sent = list(pg.sent)
        finally:
            ctx.close()
        ctx, pg = launch(pw, offline=True)  # 앱을 닫았다가 오프라인으로 다시 연다
        try:
            pg.get_by_test_id("offline-banner").wait_for()
            pg.wait_for_function("document.querySelector('[data-testid=offline-readiness]')?.dataset.state === 'ready'")
            assert pg.get_by_test_id("screen-auth").count() == 0
            assert [r for r in pg.sent if r[1].startswith(("/api/warmup", "/api/documents"))] == []
        finally:
            ctx.close()
    assert [r for r in sent if r[1].startswith("/api/documents")] == []  # 업로드·변환 0
    out = {"chrome": version, "version": build["version"], "filesInBuild": len(build["files"]), "filesCached": len(entries), "apiCached": 0, "apiFromServiceWorker": 0, "registeredBeforePassword": 0, "offlineRelaunch": "opened"}
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "offline.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    RESULTS["t42_offline"] = out
