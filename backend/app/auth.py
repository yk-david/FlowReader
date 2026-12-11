"""공유 비밀번호 접근 제한 (T25, DEC-146·155). 새 패키지 없이 표준 라이브러리만 쓴다.

- 환경 변수 `FLOWREADER_PASSWORD`가 비어 있으면 꺼진다(로컬 개발·e2e는 1차와 같다).
- 켜지면 `/api/health`·`/api/session` 밖의 모든 `/api/*`는 유효한 쿠키 없이 401 `auth_required`.
  정적 화면 파일은 공개다. 이 미들웨어는 업로드 크기 검사(upload_limit)보다 바깥에 둔다.
- 쿠키 값 = HMAC-SHA256(key=비밀번호, msg="flowreader-session-v1")의 16진수. 비교는 hmac.compare_digest.
  비밀번호를 바꾸면 기존 쿠키가 모두 무효가 된다.
- 비밀번호·쿠키 값은 로그·응답 본문에 쓰지 않는다.
"""

import asyncio
import hashlib
import hmac
import json
import os

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

PASSWORD_ENV = "FLOWREADER_PASSWORD"
COOKIE_NAME = "flowreader_session"
COOKIE_MSG = b"flowreader-session-v1"
COOKIE_MAX_AGE = 604800  # 7일
FAIL_DELAY_SECONDS = 1.0
MAX_LOGIN_BODY = 4096  # 로그인 본문 상한(바이트). 넘으면 틀린 비밀번호와 같게 처리한다
PUBLIC_API_PATHS = frozenset({"/api/health", "/api/session"})

AUTH_REQUIRED_CODE = "auth_required"
AUTH_REQUIRED_MESSAGE = "Sign-in is required."
AUTH_FAILED_CODE = "auth_failed"
AUTH_FAILED_MESSAGE = "The password is incorrect."


# Railway가 모든 빌드·배포에 주입하는 변수(https://docs.railway.com/variables/reference#railway-provided-variables).
# 하나라도 값이 있으면 Railway 위에서 실행 중으로 본다. 로컬·e2e에는 없다.
RAILWAY_MARKER_ENVS = ("RAILWAY_ENVIRONMENT_ID", "RAILWAY_PROJECT_ID", "RAILWAY_SERVICE_ID")


class MissingPasswordOnRailway(RuntimeError):
    pass


def configured_password() -> str:
    return os.environ.get(PASSWORD_ENV, "")


def on_railway() -> bool:
    return any(os.environ.get(name, "").strip() for name in RAILWAY_MARKER_ENVS)


def require_password_on_railway() -> None:
    """Railway 위에서 비밀번호가 비어 있으면 기동을 멈춘다(T25 안전장치). 비밀 값은 출력하지 않는다."""
    if on_railway() and not configured_password():
        raise MissingPasswordOnRailway(
            f"{PASSWORD_ENV} is empty while running on Railway; refusing to start without access control. "
            f"Set the {PASSWORD_ENV} service variable (do not seal it if PR environments are used)."
        )


def session_token(password: str) -> str:
    return hmac.new(password.encode("utf-8"), COOKIE_MSG, hashlib.sha256).hexdigest()


def _cookie_values(headers) -> list[bytes]:
    """요청의 Cookie 헤더에서 flowreader_session 값(바이트)을 모두 꺼낸다."""
    name = COOKIE_NAME.encode()
    out = []
    for key, value in headers:
        if key != b"cookie":
            continue
        for part in value.split(b";"):
            k, sep, v = part.strip().partition(b"=")
            if sep and k == name:
                out.append(v.strip().strip(b'"'))
    return out


def is_authenticated(headers, password: str | None = None) -> bool:
    password = configured_password() if password is None else password
    if not password:
        return True
    expected = session_token(password).encode()
    ok = False
    for value in _cookie_values(headers):
        ok = hmac.compare_digest(value, expected) or ok  # 모든 후보를 끝까지 비교한다
    return ok


def _error_bytes(code: str, message: str) -> bytes:
    return json.dumps({"error": {"code": code, "message": message}}, separators=(",", ":")).encode()


def _is_protected(path: str) -> bool:
    return (path == "/api" or path.startswith("/api/")) and path not in PUBLIC_API_PATHS


class AuthMiddleware:
    """순수 ASGI. 보호 경로에서 쿠키가 없거나 틀리면 본문을 읽지 않고 401을 보낸다."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not _is_protected(scope["path"]):
            await self.app(scope, receive, send)
            return
        password = configured_password()
        if not password or is_authenticated(scope["headers"], password):
            await self.app(scope, receive, send)
            return
        body = _error_bytes(AUTH_REQUIRED_CODE, AUTH_REQUIRED_MESSAGE)
        await send({
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"connection", b"close"),  # 읽지 않은 업로드 본문이 있을 수 있다
            ],
        })
        await send({"type": "http.response.body", "body": body})


def _is_https(request: Request) -> bool:
    # Railway 등 TLS 종단 프록시 뒤에서는 scheme이 http로 보인다. Secure 속성 판단에만 쓰므로 헤더를 그대로 믿는다.
    if request.url.scheme == "https":
        return True
    forwarded = request.headers.get("x-forwarded-proto", "")
    return forwarded.split(",")[0].strip().lower() == "https"


def _set_cookie_header(token: str, secure: bool) -> str:
    value = f"{COOKIE_NAME}={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age={COOKIE_MAX_AGE}"
    return value + "; Secure" if secure else value


async def _read_limited(request: Request, limit: int) -> bytes | None:
    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            if int(declared) > limit:
                return None
        except ValueError:
            return None
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > limit:
            return None
    return bytes(data)


def _submitted_password(raw: bytes | None) -> str | None:
    if raw is None:
        return None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    value = payload.get("password")
    return value if isinstance(value, str) else None


router = APIRouter()


@router.get("/api/session")
def get_session(request: Request) -> dict:
    password = configured_password()
    return {
        "authRequired": bool(password),
        "authenticated": is_authenticated(request.scope["headers"], password),
    }


@router.post("/api/session")
async def post_session(request: Request):
    password = configured_password()
    if not password:
        return Response(status_code=204)  # 접근 제한 꺼짐: 쿠키 없음
    submitted = _submitted_password(await _read_limited(request, MAX_LOGIN_BODY))
    expected = session_token(password)
    candidate = session_token(submitted) if submitted is not None else ""
    if submitted is not None and hmac.compare_digest(candidate.encode(), expected.encode()):
        return Response(
            status_code=204,
            headers={"set-cookie": _set_cookie_header(expected, _is_https(request))},
        )
    await asyncio.sleep(FAIL_DELAY_SECONDS)
    return JSONResponse(
        {"error": {"code": AUTH_FAILED_CODE, "message": AUTH_FAILED_MESSAGE}}, status_code=401
    )
