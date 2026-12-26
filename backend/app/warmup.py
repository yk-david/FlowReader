"""변환기 미리 준비 (T53, R3-012, DEC-383). ARCHITECTURE §4 서버 준비 기록·§5 `/api/warmup`.

- `POST /api/warmup`이 뒤 스레드에서 변환기 생성·초기화만 시작하고 바로 응답한다. PDF 입력·`convert` 호출은 없다.
- 변환기는 구간 요청과 같은 인스턴스·같은 락(docling_adapter)이다. 서버 기동 때는 시작하지 않는다.
- 상태는 누가 변환기를 만들든(미리 준비·첫 구간 요청) 어댑터 알림으로 바뀐다.
- 서버 준비 기록 `<세션 폴더>/server.log.jsonl`에는 `ts`·`event`·`trigger`·`elapsedMs`·`code`만 남긴다.
  문서 ID·파일 이름·경로·예외 문자열은 넣지 않는다.
- `GET /api/warmup?timings=1`이면 단계별 시간을 응답에만 더한다(측정용, DEC-419). 기본 응답과 기록은 그대로다.
"""

import json
import os
import threading
from pathlib import Path

from fastapi import APIRouter

from . import documents
from .convert_log import now_ts
from .parser import docling_adapter

WARMUP_ENV = "FLOWREADER_WARMUP"  # "0"이면 끈다(운영 스위치)
SERVER_LOG_NAME = "server.log.jsonl"
FAILED_CODE = "converter_init_failed"

_STATE_OF_EVENT = {"warm_start": "warming", "warm_ready": "ready", "warm_failed": "failed"}

_lock = threading.Lock()  # 아래 상태와 기록 파일. 어댑터의 _converter_lock 안에서 잡히므로 반대 순서로 잡지 않는다
_state = "idle"
_elapsed_ms: int | None = None  # 마지막 준비의 생성·초기화 시간. 끝나기 전에는 None
_log_path: Path | None = None
_thread: threading.Thread | None = None


def enabled() -> bool:
    return os.environ.get(WARMUP_ENV, "").strip() != "0"


def open_session() -> None:
    """lifespan 시작: 상태와 기록 위치를 새로 잡는다. 준비는 시작하지 않는다."""
    global _state, _elapsed_ms, _log_path
    session = documents.current_session_dir()
    with _lock:
        _state = "ready" if docling_adapter.converter_ready() else "idle"
        _elapsed_ms = None
        _log_path = session / SERVER_LOG_NAME if session is not None else None
    docling_adapter.set_build_observer(_on_build_event)


def close_session() -> None:
    """lifespan 종료: 뒤 스레드가 아직 돌고 있어도 지워질 세션 폴더에 더 쓰지 않는다. 스레드는 기다리지 않는다."""
    global _log_path
    with _lock:
        _log_path = None


def _on_build_event(event: str, trigger: str, elapsed_ms: int | None) -> None:
    global _state, _elapsed_ms
    record = {"ts": now_ts(), "event": event, "trigger": trigger}
    if elapsed_ms is not None:
        record["elapsedMs"] = elapsed_ms
    if event == "warm_failed":
        record["code"] = FAILED_CODE
    with _lock:
        _state = _STATE_OF_EVENT[event]
        _elapsed_ms = elapsed_ms
        if _log_path is None:
            return
        try:
            with open(_log_path, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(record, separators=(",", ":")) + "\n")
        except OSError:
            pass  # 기록을 못 써도 변환기 준비와 구간 변환을 막지 않는다


def _run() -> None:
    try:
        docling_adapter.prepare_converter()
    except Exception:
        pass  # 상태·기록은 어댑터 알림이 남겼다. 다음 구간 요청이 다시 만든다


def start() -> dict:
    """`idle`·`failed`일 때만 준비를 시작하고, 기다리지 않고 지금 상태를 돌려준다."""
    global _state, _elapsed_ms, _thread
    if not enabled():
        return {"state": "disabled", "elapsedMs": None}
    with _lock:
        if _state in ("idle", "failed"):
            _state = "warming"
            _elapsed_ms = None
            # daemon: 준비 중에 서버를 끄면 남은 초기화를 기다리지 않는다
            _thread = threading.Thread(target=_run, name="flowreader-warmup", daemon=True)
            _thread.start()
        return {"state": _state, "elapsedMs": _elapsed_ms}


def status() -> dict:
    with _lock:
        body = {"state": _state, "elapsedMs": _elapsed_ms}
        text = _log_path.read_text(encoding="utf-8") if _log_path is not None and _log_path.is_file() else ""
    if not enabled():
        body = {"state": "disabled", "elapsedMs": None}
    body["converterBuilds"] = docling_adapter.converter_builds()
    body["events"] = [json.loads(line) for line in text.splitlines()]
    return body


router = APIRouter()


@router.post("/api/warmup")
async def post_warmup() -> dict:  # 스레드풀을 거치지 않아 구간 변환이 풀을 채워도 바로 응답한다
    return start()


@router.get("/api/warmup")
def get_warmup(timings: str | None = None) -> dict:
    body = status()
    if timings == "1":
        body["timings"] = docling_adapter.timings()
    return body
