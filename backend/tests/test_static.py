"""T25 조건부 정적 서빙(Q-R2-DEPLOY-1 일부, DEC-154 (1)) 단위 테스트.

계층: unit(마커 없음). 가짜 빌드 결과(index.html, assets/app.js)를 임시 폴더에 만들고
`FLOWREADER_STATIC_DIR`이 있을 때만 화면 파일·SPA 폴백을 내는지, `/api` 동작은 그대로인지 본다.
"""

import tempfile

import pytest
from fastapi.testclient import TestClient

from app.main import app

INDEX = b"<!doctype html><title>FlowReader test index</title>"
JS = b"console.log('flowreader test');"


@pytest.fixture
def site(tmp_path):
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_bytes(INDEX)
    (root / "assets" / "app.js").write_bytes(JS)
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


def test_q_r2_deploy_1_unit_static_files_and_spa_fallback(served):
    r = served.get("/")
    assert r.status_code == 200 and r.content == INDEX
    assert r.headers["content-type"].startswith("text/html")
    r = served.get("/assets/app.js")
    assert r.status_code == 200 and r.content == JS
    assert r.headers["content-type"].startswith("text/javascript")
    for path in ("/reader", "/some/deep/link", "/assets/missing.js", "/assets", "/index.html"):
        r = served.get(path)
        assert r.status_code == 200 and r.content == INDEX, path
    assert served.head("/").status_code == 200


def test_q_r2_deploy_1_unit_static_does_not_escape_root(served):
    for path in ("/..%2Fsecret.txt", "/%2e%2e/secret.txt", "/assets/..%2F..%2Fsecret.txt"):
        r = served.get(path)
        assert r.status_code == 200 and r.content == INDEX, path


def test_q_r2_deploy_1_unit_api_unchanged_when_static_on(served):
    r = served.get("/api/health")
    assert r.status_code == 200 and r.json()["parserVersion"] == "docling-2.157.0"
    r = served.get("/api/unknown")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = served.get("/api/documents/0123456789abcdef/log")
    assert r.status_code == 404 and r.json()["error"]["code"] == "document_not_found"
    r = served.get("/api")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = served.post("/somewhere")  # GET·HEAD 밖은 정적 처리하지 않는다
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_q_r2_deploy_1_unit_static_public_api_locked(tmp_path, monkeypatch, site):
    monkeypatch.setenv("FLOWREADER_PASSWORD", "pw-static-test")
    monkeypatch.setenv("FLOWREADER_STATIC_DIR", str(site))
    with _client(tmp_path, monkeypatch) as c:
        assert c.get("/").content == INDEX
        assert c.get("/assets/app.js").content == JS
        r = c.get("/api/documents/0123456789abcdef/log")
        assert r.status_code == 401 and r.json()["error"]["code"] == "auth_required"


def test_q_r2_deploy_1_unit_no_static_without_env(tmp_path, monkeypatch, site):
    monkeypatch.delenv("FLOWREADER_STATIC_DIR", raising=False)
    with _client(tmp_path, monkeypatch) as c:
        r = c.get("/")
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
        r = c.get("/assets/app.js")
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_q_r2_deploy_1_unit_static_dir_without_build_falls_through(tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("FLOWREADER_STATIC_DIR", str(empty))
    with _client(tmp_path, monkeypatch) as c:
        r = c.get("/")
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_q_r2_deploy_1_unit_static_traversal_scope_level(site, monkeypatch):
    # httpx가 `..`를 정규화할 수 있으므로 ASGI scope에 디코드된 경로를 직접 넣어 루트 밖 접근을 확인한다
    import asyncio

    from app.main import SpaStaticMiddleware

    monkeypatch.setenv("FLOWREADER_STATIC_DIR", str(site))

    async def inner(scope, receive, send):
        raise AssertionError("must not pass through")

    async def receive():
        await asyncio.sleep(0.05)
        return {"type": "http.disconnect"}

    for path in ("/../secret.txt", "/assets/../../secret.txt"):
        out = []

        async def send(message):
            out.append(message)

        scope = {"type": "http", "method": "GET", "path": path, "headers": [], "query_string": b"",
                 "http_version": "1.1", "scheme": "http", "server": ("testserver", 80), "root_path": ""}
        asyncio.run(SpaStaticMiddleware(inner)(scope, receive, send))
        bodies = b"".join(m.get("body", b"") for m in out if m["type"] == "http.response.body")
        assert bodies == INDEX, path
