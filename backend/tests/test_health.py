import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

BACKEND = Path(__file__).resolve().parents[1]


def test_health_smoke_mock():
    """인프라 스모크(T03). 제품 인수 증거 아님."""
    r = TestClient(app).get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"status", "parser", "parserVersion"}
    assert body["status"] == "ok"
    assert body["parser"] == "docling"
    assert body["parserVersion"] == "docling-2.157.0"


_LAZY_SCRIPT = """
import sys
from fastapi.testclient import TestClient
from app.main import app
assert "docling" not in sys.modules and "torch" not in sys.modules, "import"
with TestClient(app) as c:
    assert c.get("/api/health").status_code == 200
    pdf = open(sys.argv[1], "rb").read()
    r = c.post("/api/documents", files={"file": ("a.pdf", pdf, "application/pdf")})
    assert r.status_code == 201, r.status_code
    assert "docling" not in sys.modules and "torch" not in sys.modules, "after health+upload"
print("LAZY_OK")
"""


def test_q_nf_perf_1_real_docling_not_loaded_by_import_health_upload():
    """T05 조건 16(DEC-025·050): 새 인터프리터에서 import·health·업로드 후에도 docling·torch가 로드되지 않는다.

    같은 프로세스의 sys.modules는 다른 실제 변환 테스트가 먼저 돌면 오염되므로 서브프로세스로 확인한다.
    """
    sample = BACKEND.parent / "samples" / "sample-11p.pdf"
    r = subprocess.run(
        [sys.executable, "-c", _LAZY_SCRIPT, str(sample)],
        cwd=str(BACKEND), capture_output=True, text=True, timeout=120,
        env={**__import__("os").environ, "PYTHONPATH": str(BACKEND)},
    )
    assert r.returncode == 0 and "LAZY_OK" in r.stdout, r.stderr[-800:]
