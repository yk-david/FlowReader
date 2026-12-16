"""bench/r3 테스트 공용 설정. `real` = 실제 샘플 PDF + 실제 Docling(R), 마커 없음 = 가짜 입력(M)."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
for p in (HERE, ROOT / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def pytest_configure(config):
    config.addinivalue_line("markers", "real: 실제 샘플 PDF + 실제 Docling(R)")
