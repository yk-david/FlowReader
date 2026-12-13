"""T32 홈 화면 웹앱 정적 서빙(Q-R2-PWA-1 일부, K2, DEC-219 (b)) 단위 테스트.

계층: unit(마커 없음, M). 가짜 빌드 결과(index.html, 매니페스트, 아이콘 PNG 4개)를 임시 폴더에 만들고
`FLOWREADER_STATIC_DIR`로 서빙한다. 실제 프런트 파일·실서버·Chrome 판정은 e2e(R) 몫이다.
- 매니페스트는 `application/manifest+json`, 아이콘은 `image/png`로 나가고 index.html 폴백이 아니다.
- 비밀번호를 켜도 쿠키 없이 정적 파일은 200, `/api/documents`는 401 `auth_required` 그대로다.
- 파일이 없으면 기존대로 index.html 폴백(`text/html`)이므로 `Content-Type`으로 폴백을 가를 수 있다.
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
INDEX = b"<!doctype html><title>FlowReader webapp test index</title>"
MANIFEST = json.dumps({"name": "FlowReader", "display": "standalone"}).encode()
ICONS = ("icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png")


def _png(tag: str) -> bytes:
    # PNG 시그니처 + 파일마다 다른 꼬리(내용으로 폴백 여부를 가르기 위함). 실제 이미지일 필요는 없다(M).
    return b"\x89PNG\r\n\x1a\n" + tag.encode()


@pytest.fixture
def site(tmp_path):
    root = tmp_path / "dist"
    root.mkdir()
    (root / "index.html").write_bytes(INDEX)
    (root / "manifest.webmanifest").write_bytes(MANIFEST)
    for name in ICONS:
        (root / name).write_bytes(_png(name))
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


def _assert_webapp_files(c):
    r = c.get("/manifest.webmanifest")
    assert r.status_code == 200 and r.content == MANIFEST
    assert r.headers["content-type"].split(";")[0].strip() == "application/manifest+json"
    for name in ICONS:
        r = c.get("/" + name)
        assert r.status_code == 200 and r.content == _png(name), name
        assert r.headers["content-type"] == "image/png", name


def test_q_r2_pwa_1_unit_manifest_and_icons_content_type(served):
    _assert_webapp_files(served)
    r = served.head("/manifest.webmanifest")
    assert r.status_code == 200
    assert r.headers["content-type"].split(";")[0].strip() == "application/manifest+json"


def test_q_r2_pwa_1_unit_static_public_with_password_api_locked(locked):
    # 쿠키 없이: 정적 파일은 공개, API는 잠김(인증 미들웨어·PUBLIC_API_PATHS 불변 확인)
    assert not locked.cookies
    _assert_webapp_files(locked)
    assert locked.get("/").content == INDEX
    r = locked.post("/api/documents")
    assert r.status_code == 401 and r.json()["error"]["code"] == "auth_required"
    r = locked.get("/api/documents")
    assert r.status_code == 401 and r.json()["error"]["code"] == "auth_required"
    assert not locked.cookies  # 정적 응답이 쿠키를 주지 않는다


def test_q_r2_pwa_1_unit_missing_files_fall_back_to_index_html(tmp_path, monkeypatch):
    # 매니페스트·아이콘이 없는 빌드: 현행대로 index.html 폴백(text/html)이라 Content-Type으로 구분된다
    root = tmp_path / "dist-empty"
    root.mkdir()
    (root / "index.html").write_bytes(INDEX)
    monkeypatch.delenv("FLOWREADER_PASSWORD", raising=False)
    monkeypatch.setenv("FLOWREADER_STATIC_DIR", str(root))
    with _client(tmp_path, monkeypatch) as c:
        for path in ("/manifest.webmanifest",) + tuple("/" + n for n in ICONS):
            r = c.get(path)
            assert r.status_code == 200 and r.content == INDEX, path
            assert r.headers["content-type"].startswith("text/html"), path


def test_q_r2_pwa_1_unit_webmanifest_mime_registered_despite_system_table(tmp_path):
    # 이 PC의 Python 3.11 기본 표는 이미 `.webmanifest`를 알므로, 다른 값을 주는 mime.types만 읽는
    # 새 프로세스에서 app.main을 불러 명시 등록이 환경 추정을 이기는지 본다(DEC-219 (b)).
    # 새 프로세스가 필요한 이유: mimetypes는 프로세스 전역 상태라 이 세션의 다른 테스트에 영향을 주면 안 된다.
    fake_table = tmp_path / "mime.types"
    fake_table.write_text("text/plain webmanifest\n", encoding="utf-8")
    code = (
        "import mimetypes, sys\n"
        f"mimetypes.init([{str(fake_table)!r}])\n"
        "before = mimetypes.guess_type('x.webmanifest')[0]\n"
        "import app.main\n"
        "print(before, mimetypes.guess_type('x.webmanifest')[0])\n"
    )
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True,
                         timeout=60, check=True).stdout.split()
    assert out == ["text/plain", "application/manifest+json"]
