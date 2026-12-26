import mimetypes
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from starlette.responses import FileResponse

from . import auth, retention, segments, warmup
from .documents import register_error_handlers, router as documents_router, session_lifespan
from .parser_version import parser_version
from .upload_limit import UploadSizeLimitMiddleware

STATIC_DIR_ENV = "FLOWREADER_STATIC_DIR"

# T32(DEC-219 (b)): FileResponse는 mimetypes 추정을 쓰는데 `.webmanifest`는 Python 기본 표·이미지의
# `/etc/mime.types` 유무에 따라 달라질 수 있어, 모듈 로드 때 1회 명시 등록한다(정적 서빙 로직은 불변).
mimetypes.add_type("application/manifest+json", ".webmanifest")

# T33(DEC-235): 정적 화면 캐시. 실제로 내보낸 파일(`target`) 기준으로 정한다(요청 경로 아님).
# 정적 루트 `assets/` 안 실제 파일(Vite 내용 해시 이름)만 길게, 그 밖(index.html·SPA 폴백·매니페스트·아이콘)은 매번 재검증.
STATIC_IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"
STATIC_REVALIDATE_CACHE_CONTROL = "no-cache"


@asynccontextmanager
async def lifespan(app: FastAPI):
    auth.require_password_on_railway()  # T25: Railway에서 비밀번호 없이 공개 기동하지 않는다
    async with session_lifespan(app):
        segments.reset()  # 세션 캐시는 서버 프로세스(세션)와 함께 시작·종료한다
        warmup.open_session()  # T53: 상태 초기화만 한다. 준비는 인증된 요청이 올 때 시작한다
        try:
            async with retention.retention_lifespan():  # T25: 마지막 접근 후 보관 시간 청소
                yield
        finally:
            warmup.close_session()  # 세션 폴더를 지우기 전에 기록을 닫는다
            segments.reset()


class SpaStaticMiddleware:
    """`FLOWREADER_STATIC_DIR`이 있을 때만 프런트 빌드 결과를 서빙한다(T25, DEC-154 (1)).

    `/api`로 시작하는 경로와 GET·HEAD 밖의 요청은 그대로 앱에 넘긴다(API 동작 불변).
    나머지는 파일이 있으면 그 파일, 없으면 `index.html`(SPA 폴백). 미설정이면 아무것도 하지 않는다.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        static_dir = os.environ.get(STATIC_DIR_ENV, "").strip()
        if (
            not static_dir
            or scope["type"] != "http"
            or scope["method"] not in ("GET", "HEAD")
            or scope["path"] == "/api"
            or scope["path"].startswith("/api/")
        ):
            await self.app(scope, receive, send)
            return
        root = Path(static_dir).resolve()
        index = root / "index.html"
        target = (root / scope["path"].lstrip("/")).resolve()
        if not (target.is_relative_to(root) and target.is_file()):
            target = index  # 알 수 없는 경로·폴더·루트 밖 경로는 index.html
        if not target.is_file():
            await self.app(scope, receive, send)  # 빌드 결과가 없으면 기존 404 처리
            return
        cache_control = (  # T33(DEC-235): 폴백한 index.html은 target이 index라 `no-cache`
            STATIC_IMMUTABLE_CACHE_CONTROL
            if target.is_relative_to(root / "assets")
            else STATIC_REVALIDATE_CACHE_CONTROL
        )
        await FileResponse(target, headers={"Cache-Control": cache_control})(scope, receive, send)


app = FastAPI(title="FlowReader", lifespan=lifespan)
register_error_handlers(app)
app.add_middleware(UploadSizeLimitMiddleware)  # DEC-104: POST /api/documents 한정
app.add_middleware(auth.AuthMiddleware)  # T25: 크기 검사보다 먼저(바깥) 인증을 본다
app.add_middleware(SpaStaticMiddleware)  # T25: 정적 화면은 인증 없이 공개
app.include_router(auth.router)
app.include_router(documents_router)
app.include_router(segments.router)
app.include_router(warmup.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "parser": "docling", "parserVersion": parser_version()}
