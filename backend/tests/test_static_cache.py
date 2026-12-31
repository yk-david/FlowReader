"""T33 정적 화면 캐시 헤더(Q-R2-PWA-4, K1, DEC-235) 단위 테스트.

계층: unit(마커 없음, M). 가짜 빌드 결과(index.html, 해시 이름 JS·CSS, 매니페스트, 아이콘 4개)를 임시 폴더에 만들고
`FLOWREADER_STATIC_DIR`로 서빙한다. 실제 빌드 결과·실서버 판정은 `e2e_deployed/test_deployed_cache_headers.py`(R) 몫이다.
- 헤더는 요청 경로가 아니라 실제로 내보낸 파일 기준: `assets/` 안 실제 파일만 `public, max-age=31536000, immutable`,
  index.html(직접·SPA 폴백·없는 자산·폴더·루트 밖 경로 폴백)·매니페스트·아이콘은 `no-cache`.
- `/api/*` 응답(401 포함)과 `/api/health`에는 `Cache-Control`이 없다(현행).

T42 서비스 워커 파일(Q-R3-OFFLINE-2 일부, C10의 pytest 몫, DEC-455). 여기의 `sw.js`는 가짜 파일(M)이다.
- `/sw.js`는 JavaScript MIME + `no-cache`. 파일이 없으면 index.html 폴백이지만 `text/html`이라 서비스 워커가 될 수 없다
  (브라우저는 JavaScript MIME이 아닌 스크립트의 등록·업데이트를 거절한다. 실제 브라우저 확인은 e2e 몫).
"""

import json
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

BACKEND = Path(__file__).resolve().parents[1]
IMMUTABLE = "public, max-age=31536000, immutable"
REVALIDATE = "no-cache"

INDEX = b"<!doctype html><title>FlowReader cache test index</title>"
JS_NAME, JS = "index-AbCd1234.js", b"console.log('t33 cache');"
CSS_NAME, CSS = "index-EfGh5678.css", b"body{margin:0}"
MANIFEST = json.dumps({"name": "FlowReader", "display": "standalone"}).encode()
SW = b"self.addEventListener('install', () => {}); // t42 sw"
# 서비스 워커 스크립트로 받아들여지는 MIME(HTML 표준의 JavaScript MIME 중 mimetypes가 줄 수 있는 두 값)
JS_MIMES = {"text/javascript", "application/javascript"}
ICONS = ("icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png")
# 본문이 index.html이어야 하는 경로: 직접·루트·SPA 폴백·폴더·없는 자산·루트 밖 경로
INDEX_PATHS = ("/", "/index.html", "/reader", "/some/deep/link", "/assets", "/assets/missing.js", "/..%2Fsecret.txt")


def _png(tag: str) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + tag.encode()


@pytest.fixture
def site(tmp_path):
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_bytes(INDEX)
    (root / "assets" / JS_NAME).write_bytes(JS)
    (root / "assets" / CSS_NAME).write_bytes(CSS)
    (root / "manifest.webmanifest").write_bytes(MANIFEST)
    (root / "sw.js").write_bytes(SW)
    for name in ICONS:
        (root / name).write_bytes(_png(name))
    (tmp_path / "secret.txt").write_bytes(b"outside")
    return root


def _client(tmp_path, monkeypatch):
    base = tmp_path / "tmp"
    base.mkdir(exist_ok=True)
    monkeypatch.setattr(tempfile, "tempdir", str(base))
    return TestClient(app)


@pytest.fixture
def served(tmp_path, monkeypatch, site):
    monkeypatch.delenv("FLOWREADER_PASSWORD", raising=False)
    monkeypatch.setenv("FLOWREADER_STATIC_DIR", str(site))
    with _client(tmp_path, monkeypatch) as c:
        yield c


@pytest.fixture
def locked(tmp_path, monkeypatch, site):
    monkeypatch.setenv("FLOWREADER_PASSWORD", "pw-" + secrets.token_hex(8))
    monkeypatch.setenv("FLOWREADER_STATIC_DIR", str(site))
    with _client(tmp_path, monkeypatch) as c:
        yield c


def _mime(r) -> str:
    return r.headers["content-type"].split(";")[0].strip()


def _assert_sw_js(c):
    # 등록 URL, 쿼리를 붙인 URL, 브라우저가 등록·업데이트 때 보내는 헤더 모두 같은 파일·헤더
    for path, headers in (("/sw.js", {}), ("/sw.js?v=2", {}), ("/sw.js", {"Service-Worker": "script"})):
        r = c.get(path, headers=headers)
        assert r.status_code == 200 and r.content == SW, path
        assert _mime(r) in JS_MIMES, (path, r.headers["content-type"])
        assert r.headers.get("cache-control") == REVALIDATE, (path, r.headers.get("cache-control"))
        assert "set-cookie" not in r.headers, path


def _assert_static_headers(c):
    # ① index.html 본문(직접·폴백 모두) → no-cache
    for path in INDEX_PATHS:
        r = c.get(path)
        assert r.status_code == 200 and r.content == INDEX, path
        assert r.headers["content-type"].startswith("text/html"), path
        assert r.headers.get("cache-control") == REVALIDATE, (path, r.headers.get("cache-control"))
    # ② 매니페스트·아이콘 → no-cache, Content-Type 현행
    r = c.get("/manifest.webmanifest")
    assert r.status_code == 200 and r.content == MANIFEST
    assert r.headers["content-type"].split(";")[0].strip() == "application/manifest+json"
    assert r.headers.get("cache-control") == REVALIDATE
    for name in ICONS:
        r = c.get("/" + name)
        assert r.status_code == 200 and r.content == _png(name), name
        assert r.headers["content-type"] == "image/png", name
        assert r.headers.get("cache-control") == REVALIDATE, name
    # ③ assets/ 안 실제 해시 자산 → immutable
    for name, body, ctype in ((JS_NAME, JS, "text/javascript"), (CSS_NAME, CSS, "text/css")):
        r = c.get("/assets/" + name)
        assert r.status_code == 200 and r.content == body, name
        assert r.headers["content-type"].startswith(ctype), name
        assert r.headers.get("cache-control") == IMMUTABLE, (name, r.headers.get("cache-control"))
    # T42: 서비스 워커 파일은 루트에서 JavaScript로, 매번 재검증
    _assert_sw_js(c)


def test_q_r2_pwa_4_unit_cache_control_by_served_file(served):
    _assert_static_headers(served)


def test_q_r2_pwa_4_unit_head_matches_get(served):
    # ④ HEAD도 GET과 같은 Cache-Control
    for path in ("/", "/sw.js", "/assets/" + JS_NAME):
        g, h = served.get(path), served.head(path)
        assert h.status_code == 200 and h.content == b"", path
        assert h.headers.get("cache-control") == g.headers.get("cache-control"), path
    assert served.head("/").headers["cache-control"] == REVALIDATE
    assert served.head("/assets/" + JS_NAME).headers["cache-control"] == IMMUTABLE


def test_q_r2_pwa_4_unit_index_keeps_etag_and_last_modified(served):
    # ⑤ 검증자 헤더는 현행 유지(재검증에 필요)
    for path in ("/", "/reader", "/sw.js", "/assets/" + JS_NAME):
        r = served.get(path)
        assert r.headers.get("etag"), path
        assert r.headers.get("last-modified"), path


def test_q_r2_pwa_4_unit_password_on_static_same_api_unchanged(locked):
    # ⑥ 비밀번호를 켜도 쿠키 없이 정적 헤더 동일, /api 401·health 200에는 Cache-Control 없음.
    # 401은 본문 없는 요청으로 확인한다(C-18: 본문을 읽지 않는 401은 본문 있는 요청에서 간헐 RST).
    assert not locked.cookies
    _assert_static_headers(locked)
    for method, path in (("POST", "/api/documents"), ("GET", "/api/documents/0123456789abcdef/log")):
        r = locked.request(method, path)
        assert r.status_code == 401 and r.json()["error"]["code"] == "auth_required", (method, path)
        assert "cache-control" not in r.headers, (method, path)
    r = locked.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert "cache-control" not in r.headers
    assert not locked.cookies


def test_q_r2_pwa_4_unit_no_static_dir_is_404(tmp_path, monkeypatch):
    # ⑦ FLOWREADER_STATIC_DIR 미설정이면 현행대로 404 not_found(헤더 추가 없음)
    monkeypatch.delenv("FLOWREADER_STATIC_DIR", raising=False)
    monkeypatch.delenv("FLOWREADER_PASSWORD", raising=False)
    with _client(tmp_path, monkeypatch) as c:
        r = c.get("/")
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
        assert "cache-control" not in r.headers


def test_q_r3_offline_2_unit_missing_sw_js_is_html_not_script(tmp_path, monkeypatch, site):
    # `sw.js`가 없는 빌드: 폴백한 index.html이 서비스 워커로 쓰일 수 없고(text/html), 오래 캐시되지도 않는다.
    # 배포로 사라진 해시 자산도 200 text/html이므로, 준비 단계는 상태 코드가 아니라 Content-Type으로 갈라야 한다.
    (site / "sw.js").unlink()
    monkeypatch.setenv("FLOWREADER_STATIC_DIR", str(site))
    for password in ("", "pw-" + secrets.token_hex(8)):
        monkeypatch.setenv("FLOWREADER_PASSWORD", password)
        with _client(tmp_path, monkeypatch) as c:
            for path in ("/sw.js", "/assets/index-Gone0000.js"):
                r = c.get(path, headers={"Service-Worker": "script"})
                assert r.status_code == 200 and r.content == INDEX, path
                assert _mime(r) == "text/html" and _mime(r) not in JS_MIMES, path
                assert r.headers.get("cache-control") == REVALIDATE, path


def test_q_r3_offline_2_unit_static_sets_no_cookie_after_login(tmp_path, monkeypatch, site):
    # 로그인 전후 모두 정적 파일은 같은 헤더이고 Set-Cookie가 없다(서비스 워커가 담는 응답에 쿠키 0).
    password = "pw-" + secrets.token_hex(8)
    monkeypatch.setenv("FLOWREADER_PASSWORD", password)
    monkeypatch.setenv("FLOWREADER_STATIC_DIR", str(site))
    paths = ("/", "/sw.js", "/manifest.webmanifest", "/assets/" + JS_NAME, "/assets/" + CSS_NAME, "/icon-192.png")
    with _client(tmp_path, monkeypatch) as c:
        before = {p: dict(c.get(p).headers) for p in paths}
        r = c.post("/api/session", json={"password": password})
        assert r.status_code == 204 and "set-cookie" in r.headers and "cache-control" not in r.headers
        assert c.cookies
        assert c.get("/api/session").json() == {"authRequired": True, "authenticated": True}
        _assert_static_headers(c)
        for p in paths:
            headers = dict(c.get(p).headers)
            assert headers == before[p], p
            assert "set-cookie" not in headers, p


def test_q_r3_offline_2_unit_api_headers_same_with_and_without_static(tmp_path, monkeypatch, site):
    # `/api/*`는 정적 서빙(sw.js 포함)을 켜도 상태·헤더·본문이 그대로다. `/api/sw.js`도 정적 파일이 아니다.
    calls = (("GET", "/api/health"), ("GET", "/api/session"), ("GET", "/api/sw.js"), ("GET", "/api/documents"),
             ("POST", "/api/documents"), ("GET", "/api/documents/0123456789abcdef/log"))
    for password in ("", "pw-" + secrets.token_hex(8)):
        monkeypatch.setenv("FLOWREADER_PASSWORD", password)
        seen = {}
        for static in (None, str(site)):
            if static is None:
                monkeypatch.delenv("FLOWREADER_STATIC_DIR", raising=False)
            else:
                monkeypatch.setenv("FLOWREADER_STATIC_DIR", static)
            with _client(tmp_path, monkeypatch) as c:
                assert (c.get("/sw.js").status_code == 200) is (static is not None)  # 스위치가 실제로 켜지고 꺼진다
                seen[static] = [(r.status_code, dict(r.headers), r.content)
                                for r in (c.request(m, p) for m, p in calls)]
        assert seen[None] == seen[str(site)]
        for (method, path), (_, headers, body) in zip(calls, seen[str(site)]):
            assert "cache-control" not in headers and body != SW, (method, path)


def test_q_r3_offline_2_unit_sw_js_mime_without_system_table(site):
    # 배포 이미지에 `/etc/mime.types`가 없어도 Python 기본 표만으로 JavaScript MIME이어야 한다.
    # 새 프로세스가 필요한 이유: mimetypes는 프로세스 전역 상태다.
    code = (
        "import mimetypes\n"
        "mimetypes.knownfiles = []\n"
        "mimetypes.init()\n"
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "r = TestClient(app).get('/sw.js')\n"
        "print(r.status_code, r.headers['content-type'].split(';')[0], r.headers['cache-control'])\n"
    )
    env = {"PATH": "", "FLOWREADER_STATIC_DIR": str(site)}
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env=env, capture_output=True, text=True,
                         timeout=60, check=True).stdout.split()
    assert out[0] == "200" and out[1] in JS_MIMES and out[2] == REVALIDATE, out
