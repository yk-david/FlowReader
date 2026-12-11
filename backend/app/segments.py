"""구간 변환 API와 세션 캐시 (T05, DEC-048~055). ARCHITECTURE §2·§5.

- 파서에는 요청 구간만 담은 임시 PDF가 넘어간다(어댑터 책임). 전체 선변환 경로는 없다.
- 이 모듈은 docling·torch를 import하지 않는다(DEC-050). 어댑터가 `parse` 안에서 지연 import한다.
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
_parse_lock = threading.Lock()  # 서로 다른 구간의 변환을 직렬화(DEC-050)


def reset() -> None:
    """세션 캐시를 비운다(lifespan 시작·종료)."""
    with _state_lock:
        _cache.clear()
        _inflight.clear()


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


def _convert(document_id: str, doc_dir, start: int, end: int, version: str) -> dict:
    t0 = time.perf_counter()
    try:
        with _parse_lock:
            parsed = get_adapter().parse(doc_dir / documents.SOURCE_NAME, start, end)
        blocks = _build_blocks(document_id, parsed)
        _write_assets(doc_dir, parsed.figure_images)
    except NoTextLayer:
        convert_log.log_parse_failed(document_id, start, end, "no_text_layer")
        raise SegmentFailure("no_text_layer")
    except Exception:  # ParseFailed 포함. 예외 문자열은 쓰지 않는다
        convert_log.log_parse_failed(document_id, start, end, "parse_failed")
        raise SegmentFailure("parse_failed")
    elapsed = int((time.perf_counter() - t0) * 1000)
    convert_log.log_parse(
        document_id, start, end, parsed.input_pages, parsed.processed_pages,
        version, elapsed, len(blocks), parsed.skipped_items,
    )
    return {"blocks": blocks, "noTextPages": list(parsed.no_text_pages)}


def get_segment(document_id: str, doc_dir, start: int, end: int) -> tuple[dict, bool]:
    """(캐시 값 사본, cacheHit). 실패는 SegmentFailure."""
    version = parser_version()
    key = (document_id, version, start, end)
    with _state_lock:
        cached = _cache.get(key)
        flight = None if cached is not None else _inflight.get(key)
        owner = cached is None and flight is None
        if owner:
            flight = _Flight()
            _inflight[key] = flight
    if cached is not None:
        convert_log.log_cache_hit(document_id, start, end)
        return copy.deepcopy(cached), True
    if not owner:
        flight.event.wait()
        if flight.error is not None:
            raise flight.error
        with _state_lock:
            cached = _cache.get(key)
        if cached is None:  # 합치기 도중 캐시가 비워진 경우(lifespan 종료 등)
            raise SegmentFailure("parse_failed")
        convert_log.log_cache_hit(document_id, start, end)
        return copy.deepcopy(cached), True
    try:
        value = _convert(document_id, doc_dir, start, end, version)
        with _state_lock:
            _cache[key] = value
    except SegmentFailure as e:
        flight.error = e
        raise
    finally:
        with _state_lock:
            _inflight.pop(key, None)
        flight.event.set()
    return copy.deepcopy(value), False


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
        return await run_in_threadpool(_handle, documentId, doc_dir, req_start, req_end)


def _handle(document_id: str, doc_dir, req_start: int, req_end: int):
    convert_log.log_segment_request(document_id, req_start, req_end)
    total = documents.total_pages_of(doc_dir)
    if req_start < 1 or req_start > req_end or req_start > total:
        raise _range_invalid()
    start, end = req_start, min(req_end, total)
    try:
        value, hit = get_segment(document_id, doc_dir, start, end)
    except SegmentFailure as e:
        return JSONResponse(
            _segment_body(document_id, start, end, None, False, e.code),
            status_code=_FAIL_STATUS[e.code],
        )
    return _segment_body(document_id, start, end, value, hit)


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
