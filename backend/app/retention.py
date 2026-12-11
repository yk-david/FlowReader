"""서버 임시 보관: 문서별 마지막 접근 후 보관 시간이 지나면 삭제한다 (T25, DEC-147·156).

- 마지막 접근 = 그 문서 ID에 대한 업로드·구간·그림·로그 요청 시각(요청 시작과 끝 모두 갱신).
- lifespan 안의 백그라운드 작업이 `FLOWREADER_SWEEP_SECONDS`(기본 60)마다
  `FLOWREADER_RETENTION_SECONDS`(기본 1800) 넘게 쓰이지 않은 문서의 폴더(원본·그림·로그)와
  구간 캐시 항목을 지운다. 요청을 처리 중이거나 변환 중인 문서는 건너뛴다.
- 삭제는 변환 로그에 남기지 않는다(로그 파일이 문서 폴더와 함께 지워진다).
- 시계는 `_clock`(기본 time.monotonic)을 바꿔 주입할 수 있다(테스트용 가짜 시계).
"""

import asyncio
import logging
import os
import shutil
import threading
import time
from contextlib import asynccontextmanager, contextmanager, suppress

from fastapi.concurrency import run_in_threadpool

DEFAULT_RETENTION_SECONDS = 1800.0
DEFAULT_SWEEP_SECONDS = 60.0
RETENTION_ENV = "FLOWREADER_RETENTION_SECONDS"
SWEEP_ENV = "FLOWREADER_SWEEP_SECONDS"

_log = logging.getLogger("flowreader.retention")
_clock = time.monotonic
_lock = threading.Lock()
_last: dict[str, float] = {}  # documentId -> 마지막 접근 시각(_clock 기준)
_active: dict[str, int] = {}  # documentId -> 처리 중인 요청 수
_task: asyncio.Task | None = None


def _positive_seconds(name: str, default: float) -> float:
    # 값이 없거나 숫자가 아니거나 0 이하이면 기본값을 쓴다
    raw = os.environ.get(name, "").strip()
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def retention_seconds() -> float:
    return _positive_seconds(RETENTION_ENV, DEFAULT_RETENTION_SECONDS)


def sweep_seconds() -> float:
    return _positive_seconds(SWEEP_ENV, DEFAULT_SWEEP_SECONDS)


def now() -> float:
    return _clock()


def reset() -> None:
    with _lock:
        _last.clear()
        _active.clear()


def touch(document_id: str) -> None:
    """존재가 확인된 문서의 마지막 접근 시각을 지금으로 갱신한다."""
    with _lock:
        _last[document_id] = _clock()


@contextmanager
def using(document_id: str):
    """요청 처리 동안 그 문서를 청소 대상에서 뺀다. 끝날 때 추적 중인 문서면 시각을 갱신한다.

    문서 폴더 확인보다 먼저 들어가야 한다. 청소가 폴더를 지우는 동안에는 들어올 수 없으므로
    들어온 뒤의 폴더 확인은 항상 청소 이후의 상태를 본다.
    """
    with _lock:
        _active[document_id] = _active.get(document_id, 0) + 1
    try:
        yield
    finally:
        with _lock:
            n = _active.get(document_id, 0) - 1
            if n > 0:
                _active[document_id] = n
            else:
                _active.pop(document_id, None)
            if document_id in _last:
                _last[document_id] = _clock()


def tracked() -> dict[str, float]:
    with _lock:
        return dict(_last)


def sweep(at: float | None = None) -> list[str]:
    """보관 시간이 지난 문서를 지우고 지운 문서 ID 목록을 돌려준다."""
    from . import documents, segments  # 순환 import 방지

    root = documents.current_session_dir()
    if root is None:
        return []
    current = _clock() if at is None else at
    limit = retention_seconds()
    removed: list[str] = []
    with _lock:
        for document_id, last in list(_last.items()):
            if current - last <= limit:
                continue
            if _active.get(document_id) or segments.has_inflight(document_id):
                continue  # 처리·변환 중인 문서는 지우지 않는다
            segments.forget_document(document_id)
            shutil.rmtree(root / document_id, ignore_errors=True)
            del _last[document_id]
            removed.append(document_id)
    return removed


async def _loop() -> None:
    while True:
        await asyncio.sleep(sweep_seconds())
        try:
            await run_in_threadpool(sweep)
        except Exception as e:  # 청소 실패가 서버를 멈추지 않게 한다. 경로·본문은 남기지 않는다
            _log.warning("retention sweep failed: %s", type(e).__name__)


@asynccontextmanager
async def retention_lifespan():
    global _task
    reset()
    _task = asyncio.create_task(_loop())
    try:
        yield
    finally:
        task = _task
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        reset()
