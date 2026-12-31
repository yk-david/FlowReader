"""문서별 변환 로그 (JSONL, append 전용). ARCHITECTURE §4.

T04는 `open` 이벤트만 기록한다. 로그에는 파일 이름·PDF 본문·경로를 넣지 않는다(Q-NF-SEC-1).
저장 위치: <세션 폴더>/<documentId>/convert.log.jsonl (세션 폴더는 documents.py lifespan이 설정).
"""

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

LOG_NAME = "convert.log.jsonl"

_lock = threading.Lock()
_root: Path | None = None


def set_root(root: Path | None) -> None:
    global _root
    _root = root


def now_ts() -> str:
    # DEC-043: ISO 8601 UTC, 밀리초, 'Z' 접미
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _path(document_id: str) -> Path:
    if _root is None:
        raise RuntimeError("convert log root is not set")
    return _root / document_id / LOG_NAME


def append(document_id: str, event: dict) -> None:
    """한 줄 JSON을 추가한다. document_id는 호출 측에서 ^[0-9a-f]{16}$ 검증을 마친 값이어야 한다."""
    line = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
    with _lock:
        with open(_path(document_id), "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")


def read_events(document_id: str) -> list[dict]:
    with _lock:
        p = _path(document_id)
        if not p.exists():
            return []
        text = p.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def log_open(document_id: str, total_pages: int) -> None:
    append(
        document_id,
        {"ts": now_ts(), "event": "open", "documentId": document_id, "totalPages": total_pages},
    )


# 구간 이벤트. `open`까지 이벤트 6종, 허용 키는 14개로 고정이며 본문·파일 이름·경로·예외 문자열은 넣지 않는다(DEC-055·385, Q-NF-SEC-1).
# `source`는 요청을 만든 쪽이다: "user" 또는 미리 준비 "prefetch"(T54). 이 키가 없는 옛 줄은 user로 읽는다.
# `segment_request`의 `code`는 결과만 확인하는 되읽기에서 결과가 없을 때("not_cached")만 쓴다(T40, DEC-452).
def log_segment_request(document_id: str, start: int, end: int, source: str, code: str | None = None) -> None:
    event = {"ts": now_ts(), "event": "segment_request", "documentId": document_id, "start": start, "end": end}
    if code is not None:
        event["code"] = code
    append(document_id, {**event, "source": source})


def log_parse(
    document_id: str,
    start: int,
    end: int,
    input_pages: int,
    processed_pages: list[int],
    parser_version: str,
    elapsed_ms: int,
    block_count: int,
    skipped_items: int,
    source: str,
) -> None:
    append(
        document_id,
        {
            "ts": now_ts(),
            "event": "parse",
            "documentId": document_id,
            "start": start,
            "end": end,
            "inputPages": input_pages,
            "processedPages": list(processed_pages),
            "parserVersion": parser_version,
            "elapsedMs": elapsed_ms,
            "blockCount": block_count,
            "skippedItems": skipped_items,
            "source": source,
        },
    )


def log_cache_hit(document_id: str, start: int, end: int, source: str) -> None:
    append(
        document_id,
        {"ts": now_ts(), "event": "cache_hit", "documentId": document_id, "start": start, "end": end, "source": source},
    )


def log_parse_failed(document_id: str, start: int, end: int, code: str, source: str) -> None:
    append(
        document_id,
        {
            "ts": now_ts(),
            "event": "parse_failed",
            "documentId": document_id,
            "start": start,
            "end": end,
            "code": code,
            "source": source,
        },
    )


def log_prefetch_skipped(document_id: str, start: int, end: int, reason: str) -> None:
    append(
        document_id,
        {
            "ts": now_ts(),
            "event": "prefetch_skipped",
            "documentId": document_id,
            "start": start,
            "end": end,
            "code": reason,
            "source": "prefetch",
        },
    )
