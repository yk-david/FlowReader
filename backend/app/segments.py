"""구간 변환 API와 세션 캐시 (T05, DEC-048~055). ARCHITECTURE §2·§5.

- 파서에는 요청 구간만 담은 임시 PDF가 넘어간다(어댑터 책임). 전체 선변환 경로는 없다.
- 이 모듈은 docling·torch를 import하지 않는다(DEC-050). 어댑터가 `parse` 안에서 지연 import한다.
- `purpose:"prefetch"`는 바로 다음 한 창만 미리 변환해 같은 캐시에 둔다(T54, DEC-385). 변환 락을 기다리지 않아
  사용자 요청 앞에 줄 서지 않고, 사용자가 연 창의 바로 뒤가 아니면 변환하지 않는다.
- `cachedOnly:true`는 화면에 이미 있는 구간의 되읽기다(T40, DEC-450~452). 캐시에 결과가 있으면 돌려주고, 없으면
  변환하지도 진행 중인 변환을 기다리지도 않고 `not_cached`로 답한다.
"""

import copy
import json
import os
import re
import threading
import time

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response

from . import convert_log, documents, retention
from .documents import ApiError
from .parser.base import NoTextLayer, ParsedSegment, ParseFailed
from .parser.docling_adapter import get_adapter
from .parser_version import parser_version

ASSET_RE = re.compile(r"^p[0-9]+f[0-9]+$")
ASSETS_DIR = "assets"
ASSET_CACHE_CONTROL = "private, max-age=86400"  # DEC-154 (6): 만료 뒤에도 이미 본 그림이 깨지지 않게

USER, PREFETCH = "user", "prefetch"  # 요청 `purpose`이자 변환 로그 `source`
NOT_CACHED = "not_cached"  # `cachedOnly` 응답의 `reason`이자 로그 `code`
PREFETCH_ENV = "FLOWREADER_PREFETCH"  # "0"이면 끈다(운영 스위치)
WINDOW_PAGES = 5  # 미리 준비가 받는 창 크기

_FAIL_STATUS = {"parse_failed": 500, "no_text_layer": 422}
_FAIL_MESSAGE = {
    "parse_failed": "The segment could not be converted.",
    "no_text_layer": "The requested pages have no text layer.",
}


class SegmentFailure(Exception):
    def __init__(self, code: str):
        self.code = code


class _Flight:
    def __init__(self):
        self.event = threading.Event()
        self.error: SegmentFailure | None = None


_state_lock = threading.Lock()
_cache: dict[tuple, dict] = {}  # (documentId, parserVersion, start, end) -> {"blocks", "noTextPages"}
_inflight: dict[tuple, _Flight] = {}
_user_done: set[tuple] = set()  # 사용자 요청에 done으로 답한 캐시 키. 미리 준비의 "앞 창" 판정에 쓴다
_parse_lock = threading.Lock()  # 서로 다른 구간의 변환을 직렬화(DEC-050). _state_lock 안에서는 기다리지 않고 잡아 보기만 한다


def reset() -> None:
    """세션 캐시를 비운다(lifespan 시작·종료)."""
    with _state_lock:
        _cache.clear()
        _inflight.clear()
        _user_done.clear()


def has_inflight(document_id: str) -> bool:
    """그 문서의 구간 변환이 진행 중인가(T25 보관 청소가 건너뛸 문서)."""
    with _state_lock:
        return any(k[0] == document_id for k in _inflight)


def forget_document(document_id: str) -> None:
    """그 문서의 캐시·진행 중 항목을 지운다(T25 보관 청소). 다른 문서와 캐시 키는 그대로다."""
    with _state_lock:
        for key in [k for k in _cache if k[0] == document_id]:
            del _cache[key]
        for key in [k for k in _inflight if k[0] == document_id]:
            del _inflight[key]
        for key in [k for k in _user_done if k[0] == document_id]:
            _user_done.remove(key)


def _build_blocks(document_id: str, parsed: ParsedSegment) -> list[dict]:
    per_page: dict[int, int] = {}
    out: list[dict] = []
    ref_to_id: dict[str, str] = {}
    for i, raw in enumerate(parsed.blocks):
        page = raw["page"]
        n = per_page.get(page, 0)
        per_page[page] = n + 1
        block = {
            "blockId": f"{document_id}:p{page}:b{n}",
            "kind": raw["kind"],
            "readingOrder": i,
            "page": page,
            "bbox": list(raw["bbox"]),
        }
        if "text" in raw:
            block["text"] = raw["text"]
        if "assetId" in raw:
            block["assetId"] = raw["assetId"]
        if raw.get("ref"):
            ref_to_id[raw["ref"]] = block["blockId"]
        out.append(block)
    # 그림-캡션 연결: 파서의 captions 참조만 쓴다(인접 추정 없음). 캡션은 한 그림에만 연결한다.
    by_id = {b["blockId"]: b for b in out}
    for raw, block in zip(parsed.blocks, out):
        if block["kind"] != "figure":
            continue
        for ref in raw.get("captionRefs") or []:
            cid = ref_to_id.get(ref)
            cap = by_id.get(cid) if cid else None
            if cap is not None and cap["kind"] == "caption" and "figureBlockId" not in cap:
                block["captionBlockId"] = cid
                cap["figureBlockId"] = block["blockId"]
                break
    return out


def _write_assets(doc_dir, images: dict[str, bytes]) -> None:
    if not images:
        return
    adir = doc_dir / ASSETS_DIR
    adir.mkdir(exist_ok=True)
    for asset_id, data in images.items():
        tmp = adir / f"{asset_id}.png.tmp"
        tmp.write_bytes(data)
        os.replace(tmp, adir / f"{asset_id}.png")


def _convert(document_id: str, doc_dir, start: int, end: int, version: str, source: str, lock_held: bool) -> dict:
    """lock_held면 부른 쪽이 이미 _parse_lock을 잡았다. 어느 경우든 파서 호출이 끝나면 여기서 푼다."""
    t0 = time.perf_counter()
    try:
        if not lock_held:
            _parse_lock.acquire()
        try:
            parsed = get_adapter().parse(doc_dir / documents.SOURCE_NAME, start, end)
        finally:
            _parse_lock.release()
        blocks = _build_blocks(document_id, parsed)
        _write_assets(doc_dir, parsed.figure_images)
    except NoTextLayer:
        convert_log.log_parse_failed(document_id, start, end, "no_text_layer", source)
        raise SegmentFailure("no_text_layer")
    except Exception:  # ParseFailed 포함. 예외 문자열은 쓰지 않는다
        convert_log.log_parse_failed(document_id, start, end, "parse_failed", source)
        raise SegmentFailure("parse_failed")
    elapsed = int((time.perf_counter() - t0) * 1000)
    convert_log.log_parse(
        document_id, start, end, parsed.input_pages, parsed.processed_pages,
        version, elapsed, len(blocks), parsed.skipped_items, source,
    )
    return {"blocks": blocks, "noTextPages": list(parsed.no_text_pages)}


def _run_flight(key: tuple, flight: _Flight, doc_dir, source: str, lock_held: bool = False) -> dict:
    """_inflight에 올린 변환을 끝내고 캐시에 넣는다. 기다리던 요청은 성공·실패 모두 같은 결과를 받는다."""
    document_id, version, start, end = key
    try:
        value = _convert(document_id, doc_dir, start, end, version, source, lock_held)
        with _state_lock:
            _cache[key] = value
    except SegmentFailure as e:
        flight.error = e
        raise
    finally:
        with _state_lock:
            _inflight.pop(key, None)
        flight.event.set()
    return value


def get_segment(document_id: str, doc_dir, start: int, end: int) -> tuple[dict, bool]:
    """사용자 요청. (캐시 값 사본, cacheHit). 실패는 SegmentFailure."""
    key = (document_id, parser_version(), start, end)
    value, hit = _user_segment(key, doc_dir)
    with _state_lock:
        _user_done.add(key)
    return copy.deepcopy(value), hit


def _user_segment(key: tuple, doc_dir) -> tuple[dict, bool]:
    document_id, _, start, end = key
    with _state_lock:
        cached = _cache.get(key)
        flight = None if cached is not None else _inflight.get(key)
        owner = cached is None and flight is None
        if owner:
            flight = _Flight()
            _inflight[key] = flight
    if cached is not None:
        convert_log.log_cache_hit(document_id, start, end, USER)
        return cached, True
    if not owner:
        flight.event.wait()
        if flight.error is not None:
            raise flight.error
        with _state_lock:
            cached = _cache.get(key)
        if cached is None:  # 합치기 도중 캐시가 비워진 경우(lifespan 종료 등)
            raise SegmentFailure("parse_failed")
        convert_log.log_cache_hit(document_id, start, end, USER)
        return cached, True
    return _run_flight(key, flight, doc_dir, USER), False


def cached_segment(document_id: str, start: int, end: int) -> dict | None:
    """`cachedOnly` 요청. 캐시 값 사본, 없으면 None. 결과를 내줄 때만 사용자에게 내준 창으로 기록한다."""
    key = (document_id, parser_version(), start, end)
    with _state_lock:
        cached = _cache.get(key)
        if cached is not None:
            _user_done.add(key)
    return copy.deepcopy(cached)


def prefetch_enabled() -> bool:
    return os.environ.get(PREFETCH_ENV, "").strip() != "0"


def prefetch_segment(document_id: str, doc_dir, start: int, end: int) -> tuple[str | None, bool]:
    """미리 준비 요청. (건너뛴 이유 또는 None, cacheHit). 실패는 SegmentFailure. 다른 변환을 기다리지 않는다."""
    version = parser_version()
    key = (document_id, version, start, end)
    flight = _Flight()
    with _state_lock:
        if (document_id, version, start - WINDOW_PAGES, start - 1) not in _user_done:
            reason, hit = "not_adjacent", False
        elif key in _cache:
            reason, hit = None, True
        elif _inflight or not _parse_lock.acquire(blocking=False):  # 다른 문서의 변환도 포함한다
            reason, hit = "busy", False
        else:  # 락을 잡은 채 등록하므로 뒤에 온 사용자 요청보다 늦게 시작하는 일이 없다
            reason, hit = None, False
            _inflight[key] = flight
    if reason is not None:
        convert_log.log_prefetch_skipped(document_id, start, end, reason)
    elif hit:
        convert_log.log_cache_hit(document_id, start, end, PREFETCH)
    else:
        _run_flight(key, flight, doc_dir, PREFETCH, lock_held=True)
    return reason, hit


def _segment_body(document_id, start, end, value, cache_hit, failure=None) -> dict:
    body = {
        "documentId": document_id,
        "startPage": start,
        "endPage": end,
        "status": "failed" if failure else "done",
        "cacheHit": cache_hit,
        "noTextPages": [] if failure else value["noTextPages"],
        "blocks": [] if failure else value["blocks"],
    }
    if failure:
        body["error"] = {"code": failure, "message": _FAIL_MESSAGE[failure]}
    return body


def _range_invalid(message: str = "Request needs integer startPage and endPage within the document.") -> ApiError:
    return ApiError(400, "range_invalid", message)


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


router = APIRouter()


@router.post("/api/documents/{documentId}/segments")
async def post_segment(documentId: str, request: Request):  # noqa: N803
    with retention.using(documentId):  # 처리·변환 중에는 보관 청소가 이 문서를 지우지 않는다(T25)
        doc_dir = documents.document_dir(documentId)
        try:
            payload = json.loads((await request.body()).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise _range_invalid()
        if not isinstance(payload, dict):
            raise _range_invalid()
        req_start, req_end = payload.get("startPage"), payload.get("endPage")
        if not _is_int(req_start) or not _is_int(req_end):
            raise _range_invalid()
        purpose = payload.get("purpose", USER)
        if purpose not in (USER, PREFETCH):
            raise _range_invalid("purpose must be \"user\" or \"prefetch\".")
        cached_only = payload.get("cachedOnly", False)
        if not isinstance(cached_only, bool) or (cached_only and purpose == PREFETCH):
            raise _range_invalid("cachedOnly must be a boolean and cannot be true with purpose \"prefetch\".")
        if cached_only:
            handler = _handle_cached_only
        else:
            handler = _handle if purpose == USER else _handle_prefetch
        return await run_in_threadpool(handler, documentId, doc_dir, req_start, req_end)


def _user_window(doc_dir, req_start: int, req_end: int) -> tuple[int, int]:
    total = documents.total_pages_of(doc_dir)
    if req_start < 1 or req_start > req_end or req_start > total:
        raise _range_invalid()
    return req_start, min(req_end, total)


def _handle(document_id: str, doc_dir, req_start: int, req_end: int):
    convert_log.log_segment_request(document_id, req_start, req_end, USER)
    start, end = _user_window(doc_dir, req_start, req_end)
    try:
        value, hit = get_segment(document_id, doc_dir, start, end)
    except SegmentFailure as e:
        return JSONResponse(
            _segment_body(document_id, start, end, None, False, e.code),
            status_code=_FAIL_STATUS[e.code],
        )
    return _segment_body(document_id, start, end, value, hit)


def _handle_cached_only(document_id: str, doc_dir, req_start: int, req_end: int):
    try:
        start, end = _user_window(doc_dir, req_start, req_end)
    except ApiError:
        convert_log.log_segment_request(document_id, req_start, req_end, USER)
        raise
    value = cached_segment(document_id, start, end)
    # 요청 한 줄에 결과 유무를 함께 쓰므로 캐시를 본 뒤에 남긴다. 쪽 번호는 일반 요청처럼 받은 값 그대로다
    convert_log.log_segment_request(document_id, req_start, req_end, USER, NOT_CACHED if value is None else None)
    if value is None:
        return _status_body(document_id, start, end, "skipped", reason=NOT_CACHED)
    convert_log.log_cache_hit(document_id, start, end, USER)
    return _segment_body(document_id, start, end, value, True)


def _status_body(document_id: str, start: int, end: int, status: str, **extra) -> dict:
    """본문 블록 없이 상태만 돌려준다(DEC-385)."""
    return {"documentId": document_id, "startPage": start, "endPage": end, "status": status, **extra}


def _handle_prefetch(document_id: str, doc_dir, start: int, end: int):
    convert_log.log_segment_request(document_id, start, end, PREFETCH)
    if not prefetch_enabled():
        convert_log.log_prefetch_skipped(document_id, start, end, "disabled")
        return _status_body(document_id, start, end, "skipped", reason="disabled")
    total = documents.total_pages_of(doc_dir)
    first_page_of_window = start > WINDOW_PAGES and start % WINDOW_PAGES == 1
    if not first_page_of_window or start > total or end != min(start + WINDOW_PAGES - 1, total):
        raise _range_invalid("Prefetch needs an exact 5-page window after the first one.")
    try:
        reason, hit = prefetch_segment(document_id, doc_dir, start, end)
    except SegmentFailure as e:
        error = {"code": e.code, "message": _FAIL_MESSAGE[e.code]}
        return JSONResponse(
            _status_body(document_id, start, end, "failed", cacheHit=False, error=error),
            status_code=_FAIL_STATUS[e.code],
        )
    if reason is not None:
        return _status_body(document_id, start, end, "skipped", reason=reason)
    return _status_body(document_id, start, end, "done", cacheHit=hit)


@router.get("/api/documents/{documentId}/assets/{assetId}")
def get_asset(documentId: str, assetId: str):  # noqa: N803
    with retention.using(documentId):
        doc_dir = documents.document_dir(documentId)
        if not ASSET_RE.fullmatch(assetId):
            raise ApiError(404, "asset_not_found", "Asset not found.")
        path = doc_dir / ASSETS_DIR / f"{assetId}.png"
        if not path.is_file():
            raise ApiError(404, "asset_not_found", "Asset not found.")
        return Response(
            content=path.read_bytes(),
            media_type="image/png",
            headers={"Cache-Control": ASSET_CACHE_CONTROL},
        )
