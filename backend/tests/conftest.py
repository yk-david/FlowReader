"""공용 픽스처. 세션 폴더는 항상 pytest 임시 경로 아래(시스템 %TEMP% 오염 금지).

계층: `real` 마커 = 실제 샘플 PDF + 실제 Docling. 마커가 없는 테스트는 unit으로 자동 표시된다(Docling 미사용).
real 테스트가 공유하는 것은 (1) 변환기 인스턴스(프로세스당 1개, 어댑터 싱글턴) (2) "입력 -> 파서 출력" 메모뿐이다.
캐시·세션 폴더·로그·앱 상태는 `client` 픽스처가 테스트마다 새로 만든다.
"""

import copy
import hashlib
import tempfile
import threading
import time

import pytest
from fastapi.testclient import TestClient

from app import documents
from app.main import app
from app.parser import docling_adapter

# real 테스트 측정값(구현 보고용). 세션 요약에서 출력한다.
REAL_STATS = {"inits": 0, "convert_calls": 0, "converts": [], "convert_keys": [], "memo_hits": 0}


def pytest_collection_modifyitems(config, items):
    for item in items:
        if item.get_closest_marker("real") is None:
            item.add_marker(pytest.mark.unit)


def pytest_terminal_summary(terminalreporter):
    if not REAL_STATS["convert_calls"]:
        return
    tr = terminalreporter
    tr.write_sep("-", "real Docling usage (T05)")
    tr.write_line(f"model/converter initializations: {REAL_STATS['inits']}")
    tr.write_line(f"convert calls: {REAL_STATS['convert_calls']}  memo hits: {REAL_STATS['memo_hits']}")
    for key, sec in REAL_STATS["converts"]:
        tr.write_line(f"  segment {key}: {sec:.1f}s")


class _CountingConverter:
    def __init__(self, inner):
        self.inner = inner

    def convert(self, *a, **kw):
        REAL_STATS["convert_calls"] += 1
        return self.inner.convert(*a, **kw)


class RealParseMemo:
    """실제 DoclingAdapter.parse 결과를 (원본 바이트 해시, 시작, 끝)별로 세션에서 한 번만 계산해 공유한다.

    돌려줄 때마다 deepcopy하므로 테스트가 공유 결과를 바꿀 수 없다. 예외(NoTextLayer·ParseFailed)는 메모하지 않는다.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._memo = {}

    def parse(self, source_pdf_path, start, end):
        key = (hashlib.sha256(source_pdf_path.read_bytes()).hexdigest()[:16], start, end)
        with self._lock:
            if key not in self._memo:
                t = time.perf_counter()
                self._memo[key] = docling_adapter.DoclingAdapter().parse(source_pdf_path, start, end)
                REAL_STATS["converts"].append(((start, end), time.perf_counter() - t))
                REAL_STATS["convert_keys"].append(key)
            else:
                REAL_STATS["memo_hits"] += 1
            return copy.deepcopy(self._memo[key])


@pytest.fixture(scope="session")
def real_memo():
    mp = pytest.MonkeyPatch()
    original = docling_adapter._get_converter

    def counting():
        if docling_adapter._converter is None:
            REAL_STATS["inits"] += 1
        return _CountingConverter(original())

    mp.setattr(docling_adapter, "_get_converter", counting)
    yield RealParseMemo()
    mp.undo()


@pytest.fixture
def client(tmp_path, monkeypatch):
    base = tmp_path / "tmp"
    base.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(base))
    with TestClient(app) as c:
        c.session_dir = documents._session_dir
        yield c
