"""T25 서버 임시 보관(Q-R2-RETENTION-1, DEC-147·156) 단위 테스트 — 가짜 시계.

계층: unit(마커 없음). 가짜 파서·가짜 시계(retention._clock)를 쓰고 Docling은 부르지 않는다.
청소는 `retention.sweep()`을 직접 부르거나(경계 검사) 짧은 청소 간격으로 백그라운드 작업이 돌게 한다.
"""

import threading
import tempfile
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import documents, retention, segments
from app.main import app
from app.parser.base import ParsedSegment

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
LIMIT = 1800.0


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class GateFake:
    """가짜 파서(M 입력). gate가 있으면 열릴 때까지 변환을 붙잡는다. 첫 쪽에 그림 자산 1개."""

    def __init__(self):
        self.calls = []
        self.gate: threading.Event | None = None
        self.entered = threading.Event()

    def parse(self, source_pdf_path, start, end):
        self.calls.append((start, end))
        self.entered.set()
        if self.gate is not None:
            assert self.gate.wait(10)
        blocks = [{"page": p, "kind": "paragraph", "bbox": [0.1, 0.1, 0.9, 0.2], "text": f"p{p}"}
                  for p in range(start, end + 1)]
        blocks.append({"page": start, "kind": "figure", "bbox": [0.1, 0.3, 0.9, 0.6], "assetId": f"p{start}f0"})
        pages = list(range(start, end + 1))
        return ParsedSegment(blocks=blocks, figure_images={f"p{start}f0": PNG},
                             input_pages=len(pages), processed_pages=pages)


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(retention, "_clock", c)
    return c


@pytest.fixture
def fake(monkeypatch):
    f = GateFake()
    monkeypatch.setattr(segments, "get_adapter", lambda: f)
    return f


@pytest.fixture
def client(tmp_path, monkeypatch, clock, fake):
    monkeypatch.delenv("FLOWREADER_PASSWORD", raising=False)
    monkeypatch.delenv("FLOWREADER_RETENTION_SECONDS", raising=False)
    monkeypatch.setenv("FLOWREADER_SWEEP_SECONDS", "3600")  # 경계 검사는 sweep()을 직접 부른다
    base = tmp_path / "tmp"
    base.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(base))
    with TestClient(app) as c:
        c.session_dir = documents._session_dir
        yield c


def upload(c, data=None):
    r = c.post("/api/documents", files={"file": ("a.pdf", data or SAMPLE.read_bytes(), "application/pdf")})
    assert r.status_code == 201, r.text
    return r.json()["documentId"]


def other_pdf():
    # 같은 샘플 + PDF 주석 한 줄: 쪽수는 같고 바이트·문서 ID는 다르다
    return SAMPLE.read_bytes() + b"\n% other\n"


def seg(c, doc, s, e):
    return c.post(f"/api/documents/{doc}/segments", json={"startPage": s, "endPage": e})


def assert_not_found(r):
    assert r.status_code == 404, r.text
    assert r.json() == {"error": {"code": "document_not_found", "message": "Document not found."}}


def cache_keys(doc):
    return [k for k in segments._cache if k[0] == doc]


# ---------- 기본값·설정 ----------

def test_q_r2_retention_1_unit_defaults_and_env(monkeypatch):
    monkeypatch.delenv("FLOWREADER_RETENTION_SECONDS", raising=False)
    monkeypatch.delenv("FLOWREADER_SWEEP_SECONDS", raising=False)
    assert retention.retention_seconds() == 1800
    assert retention.sweep_seconds() == 60
    monkeypatch.setenv("FLOWREADER_RETENTION_SECONDS", "20")
    monkeypatch.setenv("FLOWREADER_SWEEP_SECONDS", "0.5")
    assert retention.retention_seconds() == 20
    assert retention.sweep_seconds() == 0.5
    for bad in ("", "abc", "0", "-5"):
        monkeypatch.setenv("FLOWREADER_RETENTION_SECONDS", bad)
        monkeypatch.setenv("FLOWREADER_SWEEP_SECONDS", bad)
        assert retention.retention_seconds() == 1800
        assert retention.sweep_seconds() == 60


# ---------- 30분 경계 ----------

def test_q_r2_retention_1_unit_boundary_minus_1s_kept_plus_1s_deleted(client, clock, fake):
    doc = upload(client)
    assert seg(client, doc, 1, 5).status_code == 200
    last = clock.t
    assert retention.tracked()[doc] == last
    assert retention.sweep(last + LIMIT - 1) == []
    assert (client.session_dir / doc / "source.pdf").is_file()
    assert retention.sweep(last + LIMIT) == []  # 정확히 30분은 유지(초과부터 삭제)
    assert retention.sweep(last + LIMIT + 1) == [doc]
    assert not (client.session_dir / doc).exists()  # 원본·그림·로그 모두
    assert cache_keys(doc) == []
    assert doc not in retention.tracked()
    clock.t = last + LIMIT + 2
    assert_not_found(client.get(f"/api/documents/{doc}/log"))
    assert_not_found(seg(client, doc, 1, 5))
    assert_not_found(client.get(f"/api/documents/{doc}/assets/p1f0"))
    assert not (client.session_dir / doc).exists()  # 404 요청이 폴더를 되살리지 않는다


def test_q_r2_retention_1_unit_every_access_refreshes_last_use(client, clock, fake):
    doc = upload(client)
    t0 = clock.t
    assert seg(client, doc, 1, 5).status_code == 200
    for step, request in enumerate([
        lambda: seg(client, doc, 1, 5),  # 캐시 적중 되읽기
        lambda: client.get(f"/api/documents/{doc}/assets/p1f0"),
        lambda: client.get(f"/api/documents/{doc}/log"),
        lambda: client.post("/api/documents", files={"file": ("a.pdf", SAMPLE.read_bytes(), "application/pdf")}),
    ], start=1):
        clock.t = t0 + step * (LIMIT - 10)  # 직전 접근 후 30분이 아직 안 됐다
        assert retention.sweep() == []
        r = request()
        assert r.status_code in (200, 201), r.text
        assert retention.tracked()[doc] == clock.t
    last = clock.t
    assert retention.sweep(last + LIMIT - 1) == []
    assert retention.sweep(last + LIMIT + 1) == [doc]


def test_q_r2_retention_1_unit_reupload_after_expiry_same_id_fresh_session(client, clock, fake):
    doc = upload(client)
    assert seg(client, doc, 1, 5).json()["cacheHit"] is False
    assert retention.sweep(clock.t + LIMIT + 1) == [doc]
    clock.t += LIMIT + 2
    assert upload(client) == doc  # 같은 바이트 -> 같은 문서 ID
    events = client.get(f"/api/documents/{doc}/log").json()["events"]
    assert [e["event"] for e in events] == ["open"]  # 이전 로그는 지워졌다
    assert seg(client, doc, 6, 10).json()["cacheHit"] is False
    assert seg(client, doc, 1, 5).json()["cacheHit"] is False  # 캐시도 지워져 새 세션처럼 다시 변환
    assert fake.calls == [(1, 5), (6, 10), (1, 5)]


def test_q_r2_retention_1_unit_converting_document_is_not_deleted(client, clock, fake):
    doc = upload(client)
    fake.gate = threading.Event()
    result = {}
    t = threading.Thread(target=lambda: result.setdefault("r", seg(client, doc, 1, 5)))
    t.start()
    try:
        assert fake.entered.wait(5)
        assert segments.has_inflight(doc)
        assert retention.sweep(clock.t + LIMIT * 10) == []  # 변환 중에는 아무리 오래돼도 건너뛴다
        assert (client.session_dir / doc / "source.pdf").is_file()
    finally:
        fake.gate.set()
        t.join(10)
    assert result["r"].status_code == 200 and result["r"].json()["status"] == "done"
    assert not segments.has_inflight(doc)
    clock.t += 5
    done_at = retention.tracked()[doc]
    assert retention.sweep(done_at + LIMIT - 1) == []  # 요청이 끝난 시각부터 다시 센다
    assert retention.sweep(done_at + LIMIT + 1) == [doc]
    assert cache_keys(doc) == []


def test_q_r2_retention_1_unit_active_request_blocks_sweep(client, clock):
    doc = upload(client)
    with retention.using(doc):
        assert retention.sweep(clock.t + LIMIT + 1) == []
    assert retention.sweep(clock.t + LIMIT + 1) == [doc]


def test_q_r2_retention_1_unit_other_document_untouched(client, clock, fake):
    a = upload(client)
    assert seg(client, a, 1, 5).status_code == 200
    clock.t += 1000
    b = upload(client, other_pdf())
    assert a != b
    assert seg(client, b, 1, 5).status_code == 200
    b_files = sorted(str(p.relative_to(client.session_dir)) for p in (client.session_dir / b).rglob("*"))
    b_keys = cache_keys(b)
    assert retention.sweep(clock.t - 1000 + LIMIT + 1) == [a]
    assert not (client.session_dir / a).exists()
    assert sorted(str(p.relative_to(client.session_dir)) for p in (client.session_dir / b).rglob("*")) == b_files
    assert cache_keys(b) == b_keys and b_keys
    r = seg(client, b, 1, 5)
    assert r.json()["cacheHit"] is True
    assert fake.calls == [(1, 5), (1, 5)]


def test_q_r2_retention_1_unit_unknown_ids_are_not_tracked(client):
    for bad in ("0123456789abcdef", "zz", "..", "0123456789ABCDEF"):
        client.get(f"/api/documents/{bad}/log")
        seg(client, bad, 1, 5)
    assert retention.tracked() == {}
    assert retention._active == {}


# ---------- 백그라운드 청소·lifespan ----------

def test_q_r2_retention_1_unit_background_sweep_and_lifespan_stop(tmp_path, monkeypatch, clock, fake):
    monkeypatch.delenv("FLOWREADER_PASSWORD", raising=False)
    monkeypatch.setenv("FLOWREADER_RETENTION_SECONDS", "20")
    monkeypatch.setenv("FLOWREADER_SWEEP_SECONDS", "0.05")
    base = tmp_path / "tmp"
    base.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(base))
    with TestClient(app) as c:
        task = retention._task
        assert task is not None and not task.done()
        doc = upload(c)
        folder = documents._session_dir / doc
        time.sleep(0.3)  # 청소가 여러 번 돌아도 20초 전이라 남는다
        assert folder.is_dir()
        clock.t += 21
        deadline = time.time() + 5
        while folder.exists() and time.time() < deadline:
            time.sleep(0.05)
        assert not folder.exists()
        assert_not_found(c.get(f"/api/documents/{doc}/log"))
    assert task.done()  # lifespan 종료 때 청소 작업이 끝난다(예외 없이 취소)
    assert task.cancelled()
    assert retention.tracked() == {}


def test_q_r2_retention_1_unit_asset_cache_header(client, fake):
    doc = upload(client)
    assert seg(client, doc, 1, 5).status_code == 200
    r = client.get(f"/api/documents/{doc}/assets/p1f0")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "private, max-age=86400"
    assert r.headers["content-type"] == "image/png"
