"""T17 업로드 30 MiB 상한 테스트 (Q-NF-UPLOAD-1, DEC-104).

계층: unit. 파서(Docling)는 쓰지 않는다. 경계 파일은 실제 PDF 바이트(reportlab) + `%` 주석 패딩이며
pdfium이 실제로 연다(`real`이 아니라 배관 증거). 한도를 한참 넘는 시험은 실제 큰 파일 없이 가짜 receive로 소비 바이트만 센다.
"""

import io
import logging
import shutil
import tempfile
import time

import pypdfium2 as pdfium
import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from app import documents
from app.main import app
from app.upload_limit import (
    MAX_BODY_BYTES,
    MAX_UPLOAD_BYTES,
    MULTIPART_SLACK,
    UploadSizeLimitMiddleware,
)

CHUNK = (b"%" + b"x" * 1022 + b"\n") * 1024  # 1 MiB 패딩 청크(주석 줄)
GEN_SECONDS: dict[str, float] = {}


def _base_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, "T17 boundary base")
    c.save()
    return buf.getvalue()


def _write_sized(path, base: bytes, size: int) -> None:
    """base 뒤에 `%` 주석 패딩을 스트리밍으로 붙여 정확히 size 바이트 파일을 만든다."""
    assert size >= len(base)
    remaining = size - len(base)
    with open(path, "wb") as f:
        f.write(base)
        while remaining > 0:
            n = min(remaining, len(CHUNK))
            f.write(CHUNK[:n])
            remaining -= n


@pytest.fixture(scope="session")
def boundary_files(tmp_path_factory):
    d = tmp_path_factory.mktemp("t17-boundary")
    base = _base_pdf()
    t0 = time.perf_counter()
    big = d / "limit_plus_1.pdf"
    _write_sized(big, base, MAX_UPLOAD_BYTES + 1)
    GEN_SECONDS["limit+1 write"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    exact = d / "limit.pdf"
    shutil.copyfile(big, exact)
    with open(exact, "r+b") as f:
        f.truncate(MAX_UPLOAD_BYTES)
    minus = d / "limit_minus_1.pdf"
    shutil.copyfile(big, minus)
    with open(minus, "r+b") as f:
        f.truncate(MAX_UPLOAD_BYTES - 1)
    GEN_SECONDS["limit and limit-1 copy"] = time.perf_counter() - t0
    for p in (big, exact, minus):
        # 패딩 뒤에도 pdfium이 열리는지 먼저 확인
        pdf = pdfium.PdfDocument(str(p))
        assert len(pdf) == 1
        pdf.close()
    assert big.stat().st_size == MAX_UPLOAD_BYTES + 1
    assert exact.stat().st_size == MAX_UPLOAD_BYTES
    assert minus.stat().st_size == MAX_UPLOAD_BYTES - 1
    return {"minus": minus, "exact": exact, "plus": big, "base": base}


@pytest.fixture
def client(tmp_path, monkeypatch):
    base = tmp_path / "tmp"
    base.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(base))
    with TestClient(app) as c:
        c.session_dir = documents._session_dir
        c.temp_base = base
        yield c


def _post_file(client, path, name="a.pdf"):
    with open(path, "rb") as f:  # 스트리밍 업로드(바이트로 통째로 읽지 않음)
        return client.post("/api/documents", files={"file": (name, f, "application/pdf")})


def _assert_413(r):
    assert r.status_code == 413
    assert r.json() == {
        "error": {"code": "file_too_large", "message": "The file is larger than the 30 MB limit."}
    }


def _doc_dirs(client):
    return sorted(p.name for p in client.session_dir.iterdir() if p.is_dir())


def _tree(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*"))


def test_q_nf_upload_1_limit_constants():
    assert MAX_UPLOAD_BYTES == 31_457_280
    assert MULTIPART_SLACK == 65_536
    assert MAX_BODY_BYTES == MAX_UPLOAD_BYTES + 65_536


def test_q_nf_upload_1_limit_minus_1_and_limit_accepted(client, boundary_files):
    r1 = _post_file(client, boundary_files["minus"])
    assert r1.status_code == 201
    r2 = _post_file(client, boundary_files["exact"])
    assert r2.status_code == 201
    assert r1.json()["documentId"] != r2.json()["documentId"]
    assert r2.json()["totalPages"] == 1


def test_q_nf_upload_1_limit_plus_1_rejected_413(client, boundary_files):
    # 상한+1 ~ 상한+여유 구간: 미들웨어를 통과해 라우트 정확 검사로 거절(완료 조건 3c)
    _assert_413(_post_file(client, boundary_files["plus"]))


def test_q_nf_upload_1_rejection_leaves_nothing(client, boundary_files, caplog):
    ok = _post_file(client, boundary_files["minus"], name="first.pdf")
    assert ok.status_code == 201
    doc_id = ok.json()["documentId"]
    events_before = client.get(f"/api/documents/{doc_id}/log").json()["events"]
    dirs_before = _doc_dirs(client)
    session_tree = _tree(client.session_dir)
    temp_tree = _tree(client.temp_base)
    name = "SECRET-visible-name-7431.pdf"
    with caplog.at_level(logging.DEBUG):
        r = _post_file(client, boundary_files["plus"], name=name)
    _assert_413(r)
    assert _doc_dirs(client) == dirs_before
    assert _tree(client.session_dir) == session_tree  # 폴더·source.pdf(.tmp)·로그 파일 불변
    assert _tree(client.temp_base) == temp_tree  # 업로드 임시 파일 잔존 0
    assert client.get(f"/api/documents/{doc_id}/log").json()["events"] == events_before
    # 거절된 파일은 문서 ID가 없다: 어떤 ID로도 로그가 생기지 않음
    assert client.get("/api/documents/0123456789abcdef/log").status_code == 404
    assert name not in r.text and "7431" not in r.text
    assert name not in caplog.text
    for p in client.session_dir.rglob("*"):
        if p.is_file() and p.suffix in (".jsonl", ".log"):
            assert name not in p.read_text(encoding="utf-8", errors="replace")


# ---------- ASGI 수준: 큰 파일을 만들지 않고 소비 바이트만 센다 ----------

class _Probe:
    """내부 앱 자리: 본문을 끝까지 읽으려 하고, 읽은 바이트·receive 호출 수를 기록한다."""

    def __init__(self):
        self.calls = 0
        self.bytes = 0
        self.reached = False

    async def __call__(self, scope, receive, send):
        self.reached = True
        while True:
            msg = await receive()
            self.calls += 1
            if msg["type"] != "http.request":
                break
            self.bytes += len(msg.get("body", b""))
            if not msg.get("more_body", False):
                break
        await send({"type": "http.response.start", "status": 201, "headers": []})
        await send({"type": "http.response.body", "body": b"{}"})


class _Stream:
    """가짜 receive: 1 MiB 청크를 limit_total까지 내보낸다. 소비한 청크 수를 센다."""

    def __init__(self, total):
        self.total = total
        self.sent = 0
        self.pulled = 0

    async def __call__(self):
        self.pulled += 1
        n = min(1024 * 1024, self.total - self.sent)
        self.sent += n
        return {"type": "http.request", "body": b"z" * n, "more_body": self.sent < self.total}


async def _run(headers, total, method="POST", path="/api/documents"):
    inner = _Probe()
    mw = UploadSizeLimitMiddleware(inner)
    stream = _Stream(total)
    out = []

    async def send(m):
        out.append(m)

    scope = {"type": "http", "method": method, "path": path, "headers": headers}
    await mw(scope, stream, send)
    return inner, stream, out


def _status(out):
    return out[0]["status"]


def _body(out):
    return b"".join(m.get("body", b"") for m in out if m["type"] == "http.response.body")


def test_q_nf_upload_1_declared_content_length_over_limit_reads_nothing():
    import asyncio

    cl = str(MAX_BODY_BYTES + 1).encode()
    inner, stream, out = asyncio.run(_run([(b"content-length", cl)], MAX_BODY_BYTES + 1))
    assert stream.pulled == 0 and stream.sent == 0  # 본문을 읽지 않는다
    assert not inner.reached
    assert _status(out) == 413
    assert (b"connection", b"close") in out[0]["headers"]
    assert b"file_too_large" in _body(out)


def test_q_nf_upload_1_declared_exactly_at_slack_is_not_early_rejected():
    import asyncio

    cl = str(MAX_BODY_BYTES).encode()
    inner, stream, out = asyncio.run(_run([(b"content-length", cl)], 3 * 1024 * 1024))
    assert inner.reached and _status(out) == 201


def test_q_nf_upload_1_chunked_without_content_length_stops_at_limit():
    import asyncio

    inner, stream, out = asyncio.run(_run([], 200 * 1024 * 1024))  # 200 MiB 가짜 본문
    assert _status(out) == 413
    assert stream.sent <= MAX_BODY_BYTES + 1024 * 1024  # 한도 + 한 청크
    assert len([m for m in out if m["type"] == "http.response.start"]) == 1


def test_q_nf_upload_1_false_small_content_length_stops_at_limit():
    import asyncio

    inner, stream, out = asyncio.run(_run([(b"content-length", b"100")], 200 * 1024 * 1024))
    assert _status(out) == 413
    assert stream.sent <= MAX_BODY_BYTES + 1024 * 1024


def test_q_nf_upload_1_other_paths_and_methods_untouched():
    import asyncio

    big = str(MAX_BODY_BYTES * 2).encode()
    inner, _, out = asyncio.run(_run([(b"content-length", big)], 1024, path="/api/health"))
    assert inner.reached and _status(out) == 201
    inner, _, out = asyncio.run(_run([(b"content-length", big)], 1024, method="GET"))
    assert inner.reached and _status(out) == 201


# ---------- 전체 앱(실제 라우트)에 가짜 본문 ----------

def _multipart(filename: str, total_file_bytes: int, head: bytes):
    boundary = "t17boundary"
    pre = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
        "Content-Type: application/pdf\r\n\r\n"
    ).encode() + head
    post = f"\r\n--{boundary}--\r\n".encode()

    def gen():
        yield pre
        remaining = total_file_bytes - len(head)
        block = b"n" * (1024 * 1024)
        while remaining > 0:
            n = min(remaining, len(block))
            yield block[:n]
            remaining -= n
        yield post

    return boundary, gen


def test_q_nf_upload_1_non_pdf_over_limit_is_413_size_first(client):
    # 상한+1 바이트 비PDF, 청크 전송(Content-Length 없음) -> 크기가 먼저라 415가 아니라 413
    boundary, gen = _multipart("x.txt", MAX_UPLOAD_BYTES + 1, b"")
    r = client.post(
        "/api/documents",
        content=gen(),
        headers={"content-type": f"multipart/form-data; boundary={boundary}"},
    )
    _assert_413(r)
    assert _doc_dirs(client) == []


def test_q_nf_upload_1_non_pdf_31_mib_is_413(client):
    boundary, gen = _multipart("x.txt", 31 * 1024 * 1024, b"")
    r = client.post(
        "/api/documents",
        content=gen(),
        headers={"content-type": f"multipart/form-data; boundary={boundary}"},
    )
    _assert_413(r)


def test_q_nf_upload_1_small_non_pdf_empty_and_missing_field_still_415(client):
    r = client.post("/api/documents", files={"file": ("a.txt", b"hello", "text/plain")})
    assert r.status_code == 415 and r.json()["error"]["code"] == "unsupported_file"
    r = client.post("/api/documents", files={"file": ("a.pdf", b"", "application/pdf")})
    assert r.status_code == 415
    r = client.post("/api/documents", data={"other": "x"})
    assert r.status_code == 415


def test_q_nf_upload_1_corrupt_still_422(client):
    r = client.post(
        "/api/documents",
        files={"file": ("a.pdf", b"%PDF-1.4\n" + b"garbage" * 50, "application/pdf")},
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "corrupt_pdf"


def test_zz_generation_time_report(boundary_files):
    # 보고용: 경계 파일 생성 시간(통과/실패와 무관)
    print("boundary file generation seconds:", GEN_SECONDS)
    assert GEN_SECONDS
