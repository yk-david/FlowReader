"""T04 문서 열기 API 테스트. 모두 Real: 실제 samples/ 파일, 실제 pypdfium2, 실제 로그 파일(파서 없음)."""

import hashlib
import json
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import documents
from app.main import app

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples"
INVALID = SAMPLES / "invalid"


@pytest.fixture
def client(tmp_path, monkeypatch):
    """세션 폴더를 테스트 전용 임시 경로 아래에 만든다(시스템 %TEMP%를 오염시키지 않음)."""
    base = tmp_path / "tmp"
    base.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(base))
    with TestClient(app) as c:
        c.session_dir = documents._session_dir
        yield c


def _upload(client, path: Path, name: str | None = None):
    data = path.read_bytes()
    return client.post(
        "/api/documents", files={"file": (name or path.name, data, "application/pdf")}
    ), data


def _doc_dirs(client):
    return [p for p in client.session_dir.iterdir() if p.is_dir()]


def _assert_error(r, status, code):
    assert r.status_code == status
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    assert "detail" not in body


def test_q_fr001_1_real_upload_sample_11p_total_pages_and_open_only(client):
    r, data = _upload(client, SAMPLES / "sample-11p.pdf")
    assert r.status_code == 201
    body = r.json()
    assert set(body) == {"documentId", "fileName", "totalPages", "parserVersion"}
    assert body["totalPages"] == 11
    assert body["documentId"] == hashlib.sha256(data).hexdigest()[:16]
    assert body["fileName"] == "sample-11p.pdf"
    log = client.get(f"/api/documents/{body['documentId']}/log")
    assert log.status_code == 200
    events = log.json()["events"]
    assert [e["event"] for e in events] == ["open"]
    assert events[0]["totalPages"] == 11
    assert events[0]["documentId"] == body["documentId"]
    assert not any(e["event"] in ("parse", "segment_request", "cache_hit") for e in events)


def test_q_fr001_1_real_reupload_other_name_same_id_and_other_doc(client):
    r1, _ = _upload(client, SAMPLES / "sample-11p.pdf")
    r2, _ = _upload(client, SAMPLES / "sample-11p.pdf", name="renamed.pdf")
    assert r2.status_code == 201
    doc_id = r1.json()["documentId"]
    assert r2.json()["documentId"] == doc_id
    assert r2.json()["fileName"] == "renamed.pdf"
    dirs = _doc_dirs(client)
    assert [d.name for d in dirs] == [doc_id]
    assert sorted(p.name for p in dirs[0].iterdir()) == ["convert.log.jsonl", "source.pdf"]
    events = client.get(f"/api/documents/{doc_id}/log").json()["events"]
    assert [e["event"] for e in events] == ["open", "open"]
    r3, _ = _upload(client, SAMPLES / "sample-other-3p.pdf")
    assert r3.status_code == 201
    assert r3.json()["totalPages"] == 3
    assert r3.json()["documentId"] != doc_id


@pytest.mark.parametrize(
    "name,status,code",
    [
        ("not-a-pdf.pdf", 415, "unsupported_file"),
        ("corrupt.pdf", 422, "corrupt_pdf"),
        ("encrypted.pdf", 422, "encrypted_pdf"),
    ],
)
def test_q_fr001_3_real_invalid_inputs_error_codes(client, name, status, code):
    r, data = _upload(client, INVALID / name)
    _assert_error(r, status, code)
    assert name not in r.text
    # 거절된 입력은 문서 폴더·로그를 남기지 않는다
    assert _doc_dirs(client) == []
    doc_id = hashlib.sha256(data).hexdigest()[:16]
    _assert_error(client.get(f"/api/documents/{doc_id}/log"), 404, "document_not_found")


def test_q_fr001_3_mock_missing_field_and_zero_bytes(client):
    r = client.post("/api/documents", files={"other": ("a.pdf", b"x", "application/pdf")})
    _assert_error(r, 415, "unsupported_file")
    r = client.post("/api/documents")
    _assert_error(r, 415, "unsupported_file")
    r = client.post("/api/documents", files={"file": ("empty.pdf", b"", "application/pdf")})
    _assert_error(r, 415, "unsupported_file")
    assert _doc_dirs(client) == []


def test_q_fr001_3_real_no_text_layer_is_accepted_in_t04(client):
    r, _ = _upload(client, INVALID / "no-text-layer.pdf")
    assert r.status_code == 201
    assert r.json()["totalPages"] == 1


def test_q_fr001_3_mock_file_name_sanitized(client):
    data = (SAMPLES / "sample-other-3p.pdf").read_bytes()
    r = client.post(
        "/api/documents", files={"file": ("..\\..\\evil/dir/x.pdf", data, "application/pdf")}
    )
    assert r.status_code == 201
    assert r.json()["fileName"] == "x.pdf"
    assert [p.name for p in client.session_dir.iterdir()] == [r.json()["documentId"]]


@pytest.mark.parametrize(
    "path",
    ["..%2F..%2Fx", "ZZZZZZZZZZZZZZZZ", "0123456789abcdef", "0123456789ABCDEF", "abc"],
)
def test_q_fr001_3_real_path_tampering_returns_404(client, path):
    r = client.get(f"/api/documents/{path}/log")
    _assert_error(r, 404, "document_not_found")


def test_q_fr003_2_static_scope_and_routes():
    """T05 기준으로 갱신(Orchestrator 승인): 라우트 정확 일치, 지연 로드(서브프로세스), 금지 의존성 없음."""
    import subprocess
    import re as _re

    app_dir = ROOT / "backend" / "app"
    assert not (app_dir / "parser" / "pymupdf_adapter.py").exists()  # DEC-002 보류 유지
    banned = _re.compile(
        r"^\s*(import|from)\s+(fitz|pymupdf|httpx|requests|openai|anthropic|urllib\.request|aiohttp)", _re.M
    )
    for p in app_dir.rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        assert not banned.search(text), p
        for line in text.splitlines():
            if not line.startswith((" ", "	")):  # 모듈 최상위에서 docling·torch import 금지(DEC-050)
                assert not _re.match(r"(import|from)\s+(docling|torch)", line), p
    paths = {
        (path, m)
        for path, item in app.openapi()["paths"].items()
        for m in item
    }
    assert paths == {
        ("/api/health", "get"),
        ("/api/documents", "post"),
        ("/api/documents/{documentId}/log", "get"),
        ("/api/documents/{documentId}/segments", "post"),
        ("/api/documents/{documentId}/assets/{assetId}", "get"),
        ("/api/session", "get"),  # T25(DEC-155): 공유 비밀번호 세션 API
        ("/api/session", "post"),
        ("/api/warmup", "get"),  # T53(DEC-383): 변환기 미리 준비
        ("/api/warmup", "post"),
    }
    r = subprocess.run(
        [sys.executable, "-c",
         "import sys; import app.main; assert 'docling' not in sys.modules and 'torch' not in sys.modules; print('OK')"],
        cwd=str(ROOT / "backend"), capture_output=True, text=True, timeout=120,
    )
    assert r.returncode == 0 and "OK" in r.stdout, r.stderr[-500:]


def test_q_fr003_2_real_open_event_shape(client):
    r, _ = _upload(client, SAMPLES / "sample-11p.pdf")
    d = r.json()["documentId"]
    events = client.get(f"/api/documents/{d}/log").json()["events"]
    assert len(events) == 1
    e = events[0]
    assert set(e) == {"ts", "event", "documentId", "totalPages"}
    assert e["event"] == "open" and e["documentId"] == d and e["totalPages"] == 11
    import re

    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z", e["ts"])


def test_q_nf_sec_1_real_cleanup_on_shutdown_leaves_no_temp_dir():
    tmp = Path(tempfile.gettempdir())
    before = {p.name for p in tmp.glob("flowreader-*")}
    with TestClient(app) as c:
        session = documents._session_dir
        assert session is not None and session.is_dir()
        r, _ = _upload(c, SAMPLES / "sample-11p.pdf")
        assert r.status_code == 201
        doc_dir = session / r.json()["documentId"]
        assert (doc_dir / "source.pdf").is_file()
        assert (doc_dir / "convert.log.jsonl").is_file()
    assert not session.exists()
    assert {p.name for p in tmp.glob("flowreader-*")} == before
