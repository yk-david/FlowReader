"""T33 정적 화면 캐시 헤더(Q-R2-PWA-4, K1, DEC-235) 단위 테스트.

계층: unit(마커 없음, M). 가짜 빌드 결과(index.html, 해시 이름 JS·CSS, 매니페스트, 아이콘 4개)를 임시 폴더에 만들고
`FLOWREADER_STATIC_DIR`로 서빙한다. 실제 빌드 결과·실서버 판정은 `e2e_deployed/test_deployed_cache_headers.py`(R) 몫이다.
- 헤더는 요청 경로가 아니라 실제로 내보낸 파일 기준: `assets/` 안 실제 파일만 `public, max-age=31536000, immutable`,
  index.html(직접·SPA 폴백·없는 자산·폴더·루트 밖 경로 폴백)·매니페스트·아이콘은 `no-cache`.
- `/api/*` 응답(401 포함)과 `/api/health`에는 `Cache-Control`이 없다(현행).
"""

import json
import secrets
import tempfile

import pytest
from fastapi.testclient import TestClient

from app.main import app

IMMUTABLE = "public, max-age=31536000, immutable"
REVALIDATE = "no-cache"

INDEX = b"<!doctype html><title>FlowReader cache test index</title>"
JS_NAME, JS = "index-AbCd1234.js", b"console.log('t33 cache');"
CSS_NAME, CSS = "index-EfGh5678.css", b"body{margin:0}"
MANIFEST = json.dumps({"name": "FlowReader", "display": "standalone"}).encode()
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


def test_q_r2_pwa_4_unit_cache_control_by_served_file(served):
    _assert_static_headers(served)


def test_q_r2_pwa_4_unit_head_matches_get(served):
    # ④ HEAD도 GET과 같은 Cache-Control
    for path in ("/", "/assets/" + JS_NAME):
        g, h = served.get(path), served.head(path)
        assert h.status_code == 200 and h.content == b"", path
        assert h.headers.get("cache-control") == g.headers.get("cache-control"), path
    assert served.head("/").headers["cache-control"] == REVALIDATE
    assert served.head("/assets/" + JS_NAME).headers["cache-control"] == IMMUTABLE


def test_q_r2_pwa_4_unit_index_keeps_etag_and_last_modified(served):
    # ⑤ 검증자 헤더는 현행 유지(재검증에 필요)
    for path in ("/", "/reader", "/assets/" + JS_NAME):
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
