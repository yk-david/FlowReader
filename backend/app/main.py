from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import segments
from .documents import register_error_handlers, router as documents_router, session_lifespan
from .parser_version import parser_version
from .upload_limit import UploadSizeLimitMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with session_lifespan(app):
        segments.reset()  # 세션 캐시는 서버 프로세스(세션)와 함께 시작·종료한다
        try:
            yield
        finally:
            segments.reset()


app = FastAPI(title="FlowReader", lifespan=lifespan)
register_error_handlers(app)
app.add_middleware(UploadSizeLimitMiddleware)  # DEC-104: POST /api/documents 한정
app.include_router(documents_router)
app.include_router(segments.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "parser": "docling", "parserVersion": parser_version()}
