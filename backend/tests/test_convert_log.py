"""T04 변환 로그 보안 테스트(Q-NF-SEC-1 본 작업 범위분). Real: 실제 샘플·실제 로그 파일."""

import json
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import documents
from app.main import app

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples"
ALLOWED_KEYS = {"ts", "event", "documentId", "totalPages"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    base = tmp_path / "tmp"
    base.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(base))
    with TestClient(app) as c:
        c.session_dir = documents._session_dir
        yield c


def _manuscript_snippets() -> list[str]:
    data = json.loads((SAMPLES / "source" / "manuscript.json").read_text(encoding="utf-8"))
    texts: list[str] = []

    def walk(o):
        if isinstance(o, str):
            if len(o) >= 20:
                texts.append(o)
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(data)
    assert texts, "manuscript.json에서 20자 이상 문장을 찾지 못함"
    snippets = []
    for t in texts[:10]:
        snippets.append(t[:20])
        snippets.append(t[len(t) // 2 : len(t) // 2 + 20])
    return snippets


def test_q_nf_sec_1_real_log_keys_allowlist_and_no_filename_or_body(client):
    secret_name = "SecretLectureNotes-2026.pdf"
    data = (SAMPLES / "sample-11p.pdf").read_bytes()
    for name in (secret_name, "Another Name.pdf"):
        r = client.post("/api/documents", files={"file": (name, data, "application/pdf")})
        assert r.status_code == 201
    doc_id = r.json()["documentId"]
    events = client.get(f"/api/documents/{doc_id}/log").json()["events"]
    assert len(events) == 2
    for e in events:
        assert set(e) <= ALLOWED_KEYS
    raw = (client.session_dir / doc_id / "convert.log.jsonl").read_text(encoding="utf-8")
    assert secret_name not in raw and "Another Name" not in raw
    assert "sample-11p" not in raw and "source.pdf" not in raw
    assert str(client.session_dir) not in raw
    for s in _manuscript_snippets():
        assert s not in raw
