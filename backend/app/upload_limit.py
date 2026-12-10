"""업로드 크기 상한 (T17, DEC-104).

상한 = 30 MiB(31,457,280 B, 파일 바이트 수). 이하 허용, +1바이트부터 거절(HTTP 413 `file_too_large`).
`POST /api/documents`에 한정한 순수 ASGI 미들웨어가 본문을 다 읽기 전에 거절한다.
 (a) Content-Length > 상한 + 멀티파트 여유 -> 본문을 읽지 않고 즉시 413(Connection: close)
 (b) Content-Length 없음·거짓 -> 누적 바이트가 같은 한도를 넘는 순간 읽기를 중단하고 413
 (c) 한도 안에서 파싱된 file 부분이 상한을 넘는 경우는 documents.py 라우트가 정확히 검사한다.
거절 경로는 저장·로그·쪽수 읽기·문서 ID 계산을 하지 않는다.
"""

import json

MAX_UPLOAD_BYTES = 30 * 1024 * 1024  # 31,457,280
MULTIPART_SLACK = 64 * 1024  # 65,536
MAX_BODY_BYTES = MAX_UPLOAD_BYTES + MULTIPART_SLACK
UPLOAD_PATH = "/api/documents"
TOO_LARGE_CODE = "file_too_large"
TOO_LARGE_MESSAGE = "The file is larger than the 30 MB limit."

_BODY = json.dumps(
    {"error": {"code": TOO_LARGE_CODE, "message": TOO_LARGE_MESSAGE}}, separators=(",", ":")
).encode()
_START = {
    "type": "http.response.start",
    "status": 413,
    "headers": [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(_BODY)).encode()),
        (b"connection", b"close"),
    ],
}


class _TooLarge(Exception):
    pass


class UploadSizeLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"] != UPLOAD_PATH
        ):
            await self.app(scope, receive, send)
            return

        for name, value in scope["headers"]:
            if name == b"content-length":
                try:
                    declared = int(value)
                except ValueError:
                    declared = -1
                if declared > MAX_BODY_BYTES:
                    await self._reject(send)  # 본문을 읽지 않는다
                    return
                break

        state = {"seen": 0, "exceeded": False, "sent": False}

        async def counting_receive():
            message = await receive()
            if message["type"] == "http.request":
                state["seen"] += len(message.get("body", b""))
                if state["seen"] > MAX_BODY_BYTES:
                    state["exceeded"] = True
                    raise _TooLarge()
            return message

        async def guarded_send(message):
            if state["exceeded"]:
                # 앱이 읽기 중단을 400 등으로 바꿔 응답하려 해도 413 하나만 내보낸다
                if not state["sent"]:
                    state["sent"] = True
                    await send(_START)
                    await send({"type": "http.response.body", "body": _BODY})
                return
            await send(message)

        try:
            await self.app(scope, counting_receive, guarded_send)
        except _TooLarge:
            pass
        except Exception:
            if not state["exceeded"]:
                raise
        if state["exceeded"] and not state["sent"]:
            state["sent"] = True
            await send(_START)
            await send({"type": "http.response.body", "body": _BODY})

    @staticmethod
    async def _reject(send):
        await send(_START)
        await send({"type": "http.response.body", "body": _BODY})
