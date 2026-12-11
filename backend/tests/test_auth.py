"""T25 공유 비밀번호(Q-R2-AUTH-1, DEC-146·155) 단위 테스트.

계층: unit(마커 없음). 가짜 파서만 쓰고 Docling은 부르지 않는다. 비밀번호는 테스트 안에서만 만든 임의 문자열이다.
쿠키 없는 요청이 401인지, 맞는 비밀번호 뒤 정상 동작하는지, 비밀번호가 꺼져 있으면 1차와 같은지를 본다.
"""

import hashlib
import hmac
import logging
import secrets
import tempfile
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import auth, documents, segments
from app.main import app
from app.parser.base import ParsedSegment
from app.upload_limit import MAX_UPLOAD_BYTES

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


class FigureFake:
    """구간 쪽마다 문단 1개, 첫 쪽에 그림 1개(자산 p{start}f0)를 돌려주는 가짜 파서(M 입력)."""

    def __init__(self):
        self.calls = []

    def parse(self, source_pdf_path, start, end):
        self.calls.append((start, end))
        blocks = [{"page": p, "kind": "paragraph", "bbox": [0.1, 0.1, 0.9, 0.2], "text": f"p{p}"}
                  for p in range(start, end + 1)]
        blocks.append({"page": start, "kind": "figure", "bbox": [0.1, 0.3, 0.9, 0.6], "assetId": f"p{start}f0"})
        pages = list(range(start, end + 1))
        return ParsedSegment(blocks=blocks, figure_images={f"p{start}f0": PNG},
                             input_pages=len(pages), processed_pages=pages)


@pytest.fixture
def password():
    return "pw-" + secrets.token_hex(8)


@pytest.fixture
def fake(monkeypatch):
    f = FigureFake()
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    return f


def _client(tmp_path, monkeypatch):
    base = tmp_path / "tmp"
    base.mkdir(exist_ok=True)
    monkeypatch.setattr(tempfile, "tempdir", str(base))
    return TestClient(app)


@pytest.fixture
def locked(tmp_path, monkeypatch, password, fake):
    """비밀번호가 설정된 앱(쿠키 없는 클라이언트)."""
    monkeypatch.setenv("FLOWREADER_PASSWORD", password)
    with _client(tmp_path, monkeypatch) as c:
        c.session_dir = documents._session_dir
        yield c


@pytest.fixture
def open_client(tmp_path, monkeypatch, fake):
    monkeypatch.delenv("FLOWREADER_PASSWORD", raising=False)
    with _client(tmp_path, monkeypatch) as c:
        c.session_dir = documents._session_dir
        yield c


def assert_error(r, status, code):
    assert r.status_code == status, r.text
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code


def upload(c, data=None, name="a.pdf"):
    return c.post("/api/documents", files={"file": (name, data or SAMPLE.read_bytes(), "application/pdf")})


def login(c, pw):
    return c.post("/api/session", json={"password": pw})


def token_of(pw):
    return hmac.new(pw.encode(), b"flowreader-session-v1", hashlib.sha256).hexdigest()


def stored_dirs(c):
    return sorted(p.name for p in c.session_dir.iterdir())


# ---------- 공개 경로 ----------

def test_q_r2_auth_1_unit_health_and_get_session_are_public(locked):
    r = locked.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    r = locked.get("/api/session")
    assert r.status_code == 200
    assert r.json() == {"authRequired": True, "authenticated": False}


# ---------- 쿠키 없는 보호 경로 ----------

def test_q_r2_auth_1_unit_protected_routes_without_cookie_401(locked, password):
    # 문서를 먼저 올려 두고(비밀번호 로그인 후) 쿠키 없는 새 요청이 각각 401인지 본다
    login(locked, password)
    doc = upload(locked).json()["documentId"]
    assert locked.post(f"/api/documents/{doc}/segments", json={"startPage": 1, "endPage": 5}).status_code == 200
    locked.cookies.clear()
    checks = [
        ("POST", "/api/documents", {"files": {"file": ("a.pdf", SAMPLE.read_bytes(), "application/pdf")}}),
        ("POST", f"/api/documents/{doc}/segments", {"json": {"startPage": 1, "endPage": 5}}),
        ("GET", f"/api/documents/{doc}/assets/p1f0", {}),
        ("GET", f"/api/documents/{doc}/log", {}),
        ("GET", "/api/documents/0123456789abcdef/log", {}),  # 없는 문서도 404가 아니라 401
        ("GET", "/api/unknown", {}),
    ]
    for method, path, kw in checks:
        r = locked.request(method, path, **kw)
        assert_error(r, 401, "auth_required")
        assert r.json()["error"]["message"] == "Sign-in is required."


def test_q_r2_auth_1_unit_wrong_cookie_is_401(locked, password):
    for value in ("", "x", token_of(password + "x"), token_of(password).upper() + "0"):
        r = locked.get("/api/documents/0123456789abcdef/log", headers={"cookie": f"flowreader_session={value}"})
        assert_error(r, 401, "auth_required")


# ---------- 로그인 ----------

def test_q_r2_auth_1_unit_wrong_password_401_after_one_second(locked, password):
    for body in ({"password": password + "!"}, {"password": ""}, {"password": 1}, {}, [password]):
        t0 = time.perf_counter()
        r = locked.post("/api/session", json=body)
        elapsed = time.perf_counter() - t0
        assert_error(r, 401, "auth_failed")
        assert r.json()["error"]["message"] == "The password is incorrect."
        assert elapsed >= 1.0, elapsed
        assert "set-cookie" not in r.headers
    t0 = time.perf_counter()
    r = locked.post("/api/session", content=b"not json", headers={"content-type": "application/json"})
    assert_error(r, 401, "auth_failed")
    assert time.perf_counter() - t0 >= 1.0
    r = locked.post("/api/session", content=b"x" * 5000, headers={"content-type": "application/json"})
    assert_error(r, 401, "auth_failed")  # 로그인 본문 상한 4096바이트 초과
    assert locked.get("/api/session").json() == {"authRequired": True, "authenticated": False}


def test_q_r2_auth_1_unit_right_password_sets_cookie_and_api_works(locked, password, fake):
    r = login(locked, password)
    assert r.status_code == 204
    assert r.content == b""
    cookie = r.headers["set-cookie"]
    parts = [p.strip() for p in cookie.split(";")]
    assert parts[0] == f"flowreader_session={token_of(password)}"
    assert set(parts[1:]) == {"HttpOnly", "SameSite=Lax", "Path=/", "Max-Age=604800"}  # http: Secure 없음
    assert locked.get("/api/session").json() == {"authRequired": True, "authenticated": True}
    d = upload(locked)
    assert d.status_code == 201
    doc = d.json()["documentId"]
    s = locked.post(f"/api/documents/{doc}/segments", json={"startPage": 1, "endPage": 5})
    assert s.status_code == 200 and s.json()["status"] == "done"
    a = locked.get(f"/api/documents/{doc}/assets/p1f0")
    assert a.status_code == 200 and a.content == PNG
    log = locked.get(f"/api/documents/{doc}/log")
    assert [e["event"] for e in log.json()["events"]] == ["open", "segment_request", "parse"]
    assert fake.calls == [(1, 5)]


def test_q_r2_auth_1_unit_secure_cookie_on_https_and_forwarded_proto(locked, password):
    r = locked.post("/api/session", json={"password": password}, headers={"x-forwarded-proto": "https"})
    assert r.status_code == 204
    assert "Secure" in [p.strip() for p in r.headers["set-cookie"].split(";")]
    c = TestClient(app, base_url="https://testserver")  # lifespan 없이(앱 상태는 locked 픽스처 것을 쓴다)
    r = c.post("/api/session", json={"password": password})
    assert r.status_code == 204
    assert "Secure" in [p.strip() for p in r.headers["set-cookie"].split(";")]


def test_q_r2_auth_1_unit_password_change_invalidates_old_cookie(locked, password, monkeypatch):
    login(locked, password)
    assert locked.get("/api/session").json()["authenticated"] is True
    monkeypatch.setenv("FLOWREADER_PASSWORD", password + "-new")
    assert locked.get("/api/session").json() == {"authRequired": True, "authenticated": False}
    assert_error(locked.get("/api/documents/0123456789abcdef/log"), 401, "auth_required")


def test_q_r2_auth_1_unit_large_upload_without_cookie_is_401_and_not_stored(locked):
    # 31 MiB(상한 30 MiB 초과)도 크기 검사(413)보다 인증(401)이 먼저다. 본문은 저장되지 않는다
    big = b"%PDF-1.4\n" + b"0" * (31 * 1024 * 1024)
    assert len(big) > MAX_UPLOAD_BYTES
    before = stored_dirs(locked)
    r = upload(locked, big)
    assert_error(r, 401, "auth_required")
    assert stored_dirs(locked) == before == []


def test_q_r2_auth_1_unit_secret_values_not_in_bodies_or_logs(locked, password, caplog):
    caplog.set_level(logging.DEBUG)
    token = token_of(password)
    bodies = []
    bodies.append(locked.post("/api/session", json={"password": password + "?"}).content)
    r = login(locked, password)
    bodies.append(r.content)
    bodies.append(locked.get("/api/session").content)
    doc = upload(locked).json()["documentId"]
    bodies.append(locked.post(f"/api/documents/{doc}/segments", json={"startPage": 1, "endPage": 5}).content)
    bodies.append(locked.get(f"/api/documents/{doc}/log").content)
    locked.cookies.clear()
    bodies.append(locked.get(f"/api/documents/{doc}/log").content)
    files = b"".join(p.read_bytes() for p in locked.session_dir.rglob("*") if p.is_file() and p.suffix != ".png")
    for secret in (password.encode(), token.encode()):
        assert all(secret not in b for b in bodies)
        assert secret not in files
        assert secret.decode() not in caplog.text


# ---------- 비밀번호 미설정 ----------

def test_q_r2_auth_1_unit_disabled_when_password_unset(open_client, fake):
    c = open_client
    assert c.get("/api/session").json() == {"authRequired": False, "authenticated": True}
    r = c.post("/api/session", json={"password": "anything"})
    assert r.status_code == 204 and "set-cookie" not in r.headers
    r = c.post("/api/session", content=b"not json")
    assert r.status_code == 204 and "set-cookie" not in r.headers
    d = upload(c)
    assert d.status_code == 201
    doc = d.json()["documentId"]
    assert c.post(f"/api/documents/{doc}/segments", json={"startPage": 1, "endPage": 5}).status_code == 200
    assert c.get(f"/api/documents/{doc}/assets/p1f0").status_code == 200
    assert c.get(f"/api/documents/{doc}/log").status_code == 200
    assert_error(c.get("/api/documents/0123456789abcdef/log"), 404, "document_not_found")
    assert_error(c.get("/api/unknown"), 404, "not_found")


def test_q_r2_auth_1_unit_empty_password_env_is_disabled(tmp_path, monkeypatch, fake):
    monkeypatch.setenv("FLOWREADER_PASSWORD", "")
    with _client(tmp_path, monkeypatch) as c:
        assert c.get("/api/session").json() == {"authRequired": False, "authenticated": True}
        assert upload(c).status_code == 201


def test_q_r2_auth_1_unit_large_upload_with_cookie_still_413(locked, password):
    login(locked, password)
    big = b"%PDF-1.4\n" + b"0" * MAX_UPLOAD_BYTES
    r = upload(locked, big)
    assert_error(r, 413, "file_too_large")
    assert stored_dirs(locked) == []


def test_q_r2_auth_1_unit_cookie_compare_uses_constant_time(monkeypatch, password):
    calls = []
    real = hmac.compare_digest
    monkeypatch.setattr(auth.hmac, "compare_digest", lambda a, b: calls.append(1) or real(a, b))
    hdrs = [(b"cookie", f"a=1; flowreader_session={token_of(password)}".encode())]
    assert auth.is_authenticated(hdrs, password) is True
    assert calls
    assert auth.is_authenticated([(b"cookie", b"flowreader_session=zz")], password) is False


# ---------- Railway 안전장치(DEC 초안 170) ----------

RAILWAY_VARS = ("RAILWAY_ENVIRONMENT_ID", "RAILWAY_PROJECT_ID", "RAILWAY_SERVICE_ID")


def _clear_railway(monkeypatch):
    for name in RAILWAY_VARS:
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("marker", RAILWAY_VARS)
def test_q_r2_auth_1_unit_railway_without_password_refuses_to_start(tmp_path, monkeypatch, marker, caplog):
    _clear_railway(monkeypatch)
    monkeypatch.setenv(marker, "env-123")
    monkeypatch.delenv("FLOWREADER_PASSWORD", raising=False)
    with pytest.raises(auth.MissingPasswordOnRailway, match="FLOWREADER_PASSWORD is empty while running on Railway"):
        with _client(tmp_path, monkeypatch):
            pass
    assert documents._session_dir is None  # 세션 폴더도 만들지 않았다
    assert list((tmp_path / "tmp").iterdir()) == []
    monkeypatch.setenv("FLOWREADER_PASSWORD", "")
    with pytest.raises(auth.MissingPasswordOnRailway):
        with _client(tmp_path, monkeypatch):
            pass


def test_q_r2_auth_1_unit_railway_with_password_starts(tmp_path, monkeypatch, password, fake):
    _clear_railway(monkeypatch)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "env-123")
    monkeypatch.setenv("FLOWREADER_PASSWORD", password)
    with _client(tmp_path, monkeypatch) as c:
        assert c.get("/api/health").status_code == 200
        assert c.get("/api/session").json() == {"authRequired": True, "authenticated": False}


def test_q_r2_auth_1_unit_no_railway_vars_starts_without_password(tmp_path, monkeypatch, fake):
    _clear_railway(monkeypatch)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "  ")  # 빈 값은 Railway 표시로 보지 않는다
    monkeypatch.delenv("FLOWREADER_PASSWORD", raising=False)
    with _client(tmp_path, monkeypatch) as c:
        assert c.get("/api/session").json() == {"authRequired": False, "authenticated": True}
        assert upload(c).status_code == 201
