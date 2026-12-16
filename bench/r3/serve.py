"""T36 벤치 페이지용 로컬 정적 서버(표준 라이브러리만). 제품 서버가 아니며 배포하지 않는다.

- 기본 127.0.0.1:8020(8000·5173·8010~8015와 겹치지 않음). 외부 인터페이스에 열지 않는다.
- 경로: `/` → `bench/r3/web/`, `/samples/` → 저장소 `samples/`(읽기만), `--extra DIR`이면 `/extra/` → DIR
  (K3 경계 파일처럼 실행 때 임시 폴더에 만든 입력용).
- cross-origin isolation(COOP `same-origin` + COEP `require-corp`, CORP `same-origin`)을 기본으로 켠다.
  WASM 스레드(SharedArrayBuffer) 조건 확인용이며 `--no-isolation`으로 끌 수 있다.
- 전송량(PRD3 K8 "압축 전송 기준")을 재기 위해 클라이언트가 gzip을 받으면 .wasm/.js/.mjs/.json/.html/.css/.onnx/.txt를
  gzip(수준 9, mtime 0)으로 보낸다. `--no-gzip`으로 끈다. 캐시 헤더는 `no-store`(매 측정이 빈 캐시에서 시작).
- 경로 밖 접근(`..`, 심볼릭 링크로 루트 밖)은 404.

사용: backend/.venv/bin/python bench/r3/serve.py [--port 8020] [--extra DIR] [--no-isolation] [--no-gzip]
"""

from __future__ import annotations

import argparse
import gzip
import mimetypes
import posixpath
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEFAULT_PORT = 8020
GZIP_TYPES = {".wasm", ".js", ".mjs", ".json", ".html", ".css", ".onnx", ".txt", ".map"}
TYPES = {
    ".wasm": "application/wasm",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".pdf": "application/pdf",
    ".onnx": "application/octet-stream",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".txt": "text/plain; charset=utf-8",
}


def default_mounts(extra: Path | None = None) -> list[tuple[str, Path]]:
    """(URL 접두사, 폴더). 긴 접두사부터 맞춘다."""
    mounts = [("/samples/", ROOT / "samples"), ("/", HERE / "web")]
    if extra is not None:
        mounts.insert(0, ("/extra/", Path(extra)))
    return mounts


def resolve(url_path: str, mounts: list[tuple[str, Path]]) -> Path | None:
    """URL 경로 → 실제 파일. 마운트 밖이거나 파일이 아니면 None. 디렉터리는 index.html."""
    path = urllib.parse.unquote(urllib.parse.urlsplit(url_path).path)
    if "\x00" in path or "\\" in path:
        return None
    norm = posixpath.normpath(path)
    if path.endswith("/") and norm != "/":
        norm += "/"
    for prefix, base in mounts:
        if norm == prefix.rstrip("/") or norm.startswith(prefix):
            rel = norm[len(prefix):] if norm.startswith(prefix) else ""
            parts = [p for p in rel.split("/") if p]
            if any(p in ("..", ".") for p in parts):
                return None
            base_r = base.resolve()
            target = base_r.joinpath(*parts).resolve() if parts else base_r
            if target != base_r and base_r not in target.parents:
                return None
            if target.is_dir():
                target = target / "index.html"
            return target if target.is_file() else None
    return None


def security_headers(isolation: bool) -> dict[str, str]:
    h = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
    if isolation:
        h.update({
            "Cross-Origin-Opener-Policy": "same-origin",
            "Cross-Origin-Embedder-Policy": "require-corp",
            "Cross-Origin-Resource-Policy": "same-origin",
        })
    return h


def content_type(path: Path) -> str:
    return TYPES.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def encode_body(path: Path, data: bytes, accept_encoding: str, use_gzip: bool) -> tuple[bytes, str | None]:
    if use_gzip and path.suffix.lower() in GZIP_TYPES and "gzip" in (accept_encoding or "").lower():
        return gzip.compress(data, compresslevel=9, mtime=0), "gzip"
    return data, None


def make_handler(mounts, isolation: bool, use_gzip: bool):
    gz_cache: dict[tuple[str, float], bytes] = {}

    class Handler(BaseHTTPRequestHandler):
        server_version = "FlowReaderBench/1"

        def log_message(self, fmt, *args):  # 요청 경로만, 본문 없음
            sys.stderr.write("%s %s\n" % (self.command, self.path))

        def _send(self, head_only: bool):
            target = resolve(self.path, mounts)
            if target is None:
                body = b"not found"
                self.send_response(404)
                for k, v in security_headers(isolation).items():
                    self.send_header(k, v)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if not head_only:
                    self.wfile.write(body)
                return
            data = target.read_bytes()
            enc = None
            if use_gzip and target.suffix.lower() in GZIP_TYPES and \
                    "gzip" in (self.headers.get("Accept-Encoding") or "").lower():
                key = (str(target), target.stat().st_mtime)
                if key not in gz_cache:
                    gz_cache[key] = encode_body(target, data, "gzip", True)[0]
                data, enc = gz_cache[key], "gzip"
            self.send_response(200)
            for k, v in security_headers(isolation).items():
                self.send_header(k, v)
            self.send_header("Content-Type", content_type(target))
            if enc:
                self.send_header("Content-Encoding", enc)
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if not head_only:
                self.wfile.write(data)

        def do_GET(self):  # noqa: N802
            self._send(False)

        def do_HEAD(self):  # noqa: N802
            self._send(True)

    return Handler


def make_server(host: str = "127.0.0.1", port: int = DEFAULT_PORT, extra: Path | None = None,
                isolation: bool = True, use_gzip: bool = True) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler(default_mounts(extra), isolation, use_gzip))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="T36 bench static server (local only)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--extra", type=Path, help="/extra/ 로 내보낼 폴더(K3 경계 파일 등)")
    ap.add_argument("--no-isolation", action="store_true", help="COOP/COEP 헤더 끄기")
    ap.add_argument("--no-gzip", action="store_true", help="gzip 전송 끄기")
    args = ap.parse_args(argv)
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("local only: --host must be loopback", file=sys.stderr)
        return 2
    srv = make_server(args.host, args.port, args.extra, not args.no_isolation, not args.no_gzip)
    print(f"serving http://{args.host}:{args.port}/ (isolation={not args.no_isolation}, gzip={not args.no_gzip})",
          flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
