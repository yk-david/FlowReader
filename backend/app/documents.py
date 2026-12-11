"""문서 열기 API (T04): 업로드 검증·저장·쪽수·documentId, 변환 로그 조회.

쪽수·열기 판정은 pypdfium2만 쓴다(DEC-040). 본문 추출·렌더링·변환은 하지 않고 Docling은 import하지 않는다.
저장소는 서버 프로세스마다 하나의 임시 세션 폴더이며 종료 시 통째로 삭제한다(DEC-041, DEC-028 임시안 ①).
문서별 보관 기간(마지막 접근 후 30분)은 retention.py가 맡는다(T25, DEC-147·156).
"""

import hashlib
import os
import re
import shutil
import tempfile
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import pypdfium2 as pdfium
from fastapi import APIRouter, FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pypdfium2._helpers.misc import PdfiumError
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import convert_log, retention
from .parser_version import parser_version
from .upload_limit import MAX_UPLOAD_BYTES, TOO_LARGE_CODE, TOO_LARGE_MESSAGE

ID_RE = re.compile(r"^[0-9a-f]{16}$")
SOURCE_NAME = "source.pdf"
PDFIUM_ERR_PASSWORD = 4  # FPDF_ERR_PASSWORD

_pdfium_lock = threading.Lock()  # pypdfium2는 스레드 안전하지 않을 수 있다
pdfium_lock = _pdfium_lock  # 어댑터가 같은 락을 쓴다
_store_lock = threading.Lock()
_session_dir: Path | None = None


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message


def _error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse(_error_body(exc.code, exc.message), status_code=exc.status)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        # DEC-045: 라우트에 안 맞는 경로(예: 인코딩된 `/` 가 든 문서 ID)도 같은 본문 형식으로 응답한다.
        if exc.status_code == 404 and request.url.path.startswith("/api/documents/"):
            return JSONResponse(
                _error_body("document_not_found", "Document not found."), status_code=404
            )
        code = "not_found" if exc.status_code == 404 else f"http_{exc.status_code}"
        return JSONResponse(
            _error_body(code, "Request could not be handled."), status_code=exc.status_code
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        # 프레임워크 기본 `detail` 본문이 새어 나가지 않게 한다(DEC-039)
        return JSONResponse(
            _error_body("unsupported_file", "Request is not a valid upload."), status_code=415
        )


@asynccontextmanager
async def session_lifespan(_: FastAPI):
    global _session_dir
    session = Path(tempfile.mkdtemp(prefix="flowreader-"))
    _session_dir = session
    convert_log.set_root(session)
    try:
        yield
    finally:
        convert_log.set_root(None)
        _session_dir = None
        shutil.rmtree(session, ignore_errors=True)


def current_session_dir() -> Path | None:
    return _session_dir


def _require_session() -> Path:
    if _session_dir is None:
        raise ApiError(500, "internal_error", "Storage is not available.")
    return _session_dir


def _safe_file_name(raw: str | None) -> str:
    # DEC-044: 표시용 basename만. 저장 경로·로그에는 쓰지 않는다.
    name = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    return name[:255] or "document.pdf"


def _count_pages(data: bytes) -> int:
    with _pdfium_lock:
        try:
            pdf = pdfium.PdfDocument(data)
        except PdfiumError as e:
            if getattr(e, "err_code", None) == PDFIUM_ERR_PASSWORD:
                raise ApiError(422, "encrypted_pdf", "Password-protected PDFs are not supported.")
            raise ApiError(422, "corrupt_pdf", "The PDF file could not be opened.")
        try:
            return len(pdf)
        except PdfiumError:
            raise ApiError(422, "corrupt_pdf", "The PDF file could not be opened.")
        finally:
            pdf.close()


def _save_atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


router = APIRouter()


@router.post("/api/documents", status_code=201)
def open_document(file: UploadFile | None = File(None)) -> dict:
    # DEC-104: 크기(413) -> 시그니처(415) -> 쪽수(422). 거절 경로는 저장·로그·문서 ID 계산을 하지 않는다.
    if file is not None and file.size is not None and file.size > MAX_UPLOAD_BYTES:
        raise ApiError(413, TOO_LARGE_CODE, TOO_LARGE_MESSAGE)
    data = file.file.read() if file is not None else b""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ApiError(413, TOO_LARGE_CODE, TOO_LARGE_MESSAGE)
    if not data or b"%PDF-" not in data[:1024]:
        raise ApiError(415, "unsupported_file", "The file is not a PDF.")
    total_pages = _count_pages(data)
    document_id = hashlib.sha256(data).hexdigest()[:16]
    session = _require_session()
    with retention.using(document_id), _store_lock:
        doc_dir = session / document_id
        doc_dir.mkdir(exist_ok=True)
        _save_atomic(doc_dir / SOURCE_NAME, data)
        convert_log.log_open(document_id, total_pages)
        retention.touch(document_id)
    return {
        "documentId": document_id,
        "fileName": _safe_file_name(file.filename),
        "totalPages": total_pages,
        "parserVersion": parser_version(),
    }


@router.get("/api/documents/{documentId}/log")
def get_log(documentId: str) -> dict:  # noqa: N803  (경로 이름을 API 계약과 맞춘다)
    with retention.using(documentId):
        document_dir(documentId)
        return {"events": convert_log.read_events(documentId)}


def document_dir(document_id: str) -> Path:
    """검증된 문서 폴더. 형식이 틀리거나 업로드된 적이 없으면 404."""
    session = _require_session()
    if not ID_RE.fullmatch(document_id) or not (session / document_id / SOURCE_NAME).is_file():
        raise ApiError(404, "document_not_found", "Document not found.")
    retention.touch(document_id)
    return session / document_id


def total_pages_of(doc_dir: Path) -> int:
    """source.pdf의 총 쪽수(T05). 파일 핸들을 쥐지 않도록 바이트로 읽는다."""
    return _count_pages((doc_dir / SOURCE_NAME).read_bytes())
