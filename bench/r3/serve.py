"""T36 벤치 페이지용 로컬 정적 서버(표준 라이브러리만). 제품 서버가 아니며 배포하지 않는다.

- 기본 127.0.0.1:8020(8000·5173·8010~8015와 겹치지 않음). 외부 인터페이스에 열지 않는다.
- 경로: `/` → `bench/r3/web/`, `/samples/` → 저장소 `samples/`(읽기만), `--extra DIR`이면 `/extra/` → DIR
  (K3 경계 파일처럼 실행 때 임시 폴더에 만든 입력용).
- cross-origin isolation(COOP `same-origin` + COEP `require-corp`, CORP `same-origin`)을 기본으로 켠다.
  WASM 스레드(SharedArrayBuffer) 조건 확인용이며 `--no-isolation`으로 끌 수 있다.
- 전송량(PRD3 K8 "압축 전송 기준")을 재기 위해 클라이언트가 gzip을 받으면 .wasm/.js/.mjs/.json/.html/.css/.onnx/.txt를
  gzip(수준 9, mtime 0)으로 보낸다. `--no-gzip`으로 끈다. 캐시 헤더는 `no-store`(매 측정이 빈 캐시에서 시작).
- 경로 밖 접근(`..`, 심볼릭 링크로 루트 밖)은 404.
- T38 결과 수집(`main()`으로 띄울 때만 켜짐, `--no-results`로 끔): `POST /api/results`는 아래 `RESULT_SCHEMA`의
  허용 키·값 형식만 받아(북마클릿 붙여넣기 양식도 같은 엔드포인트, 새 엔드포인트 없음, DEC-369) `docs/evidence/T38/raw/<envId>.jsonl`에 한 줄씩 덧붙인다. 모든 기록의 `evidencePath`는 서버가
  그 저장 파일의 저장소 기준 경로로 채운다(PRD3 §8.2 증거 경로, 보낸 값은 덮어씀). 허용 밖 키·값·필수 누락·잘못된 JSON은
  400, 16 KB 초과는 413(저장 0). `GET /api/results/schema`는 허용 키 목록(정본)을 JSON으로 돌려준다. 블록 텍스트·파일명·
  PDF 바이트는 받을 자리가 없다(문자열은 짧은 정규식 값만). `run_quality.py`처럼 `make_handler`를 직접 쓰면 꺼져 있다.
- T38 `--models`: `/models/` → `bench/r3/models/`(Git 제외, 승인된 Heron 모델). 터널로 iPhone에서 모델 경로를 잴 때만 켠다.

사용: backend/.venv/bin/python bench/r3/serve.py [--port 8020] [--extra DIR] [--no-isolation] [--no-gzip]
      [--models] [--results-dir DIR] [--no-results] [--evidence-prefix docs/evidence/T38/...]
"""

from __future__ import annotations

import argparse
import gzip
import json
import mimetypes
import posixpath
import re
import sys
import threading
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


# ---------- T38 결과 수집 (허용 키 정본) ----------

RESULTS_PATH = "/api/results"
SCHEMA_PATH = "/api/results/schema"
RESULTS_DIR_DEFAULT = ROOT / "docs" / "evidence" / "T38" / "raw"
SCHEMA_VERSION = "t38-v1"
MAX_RESULT_BYTES = 16 * 1024  # 한 결과 POST 본문 상한(바이트). 넘으면 413, 저장 0
MAX_RECORDS_PER_PROCESS = 20000  # 터널로 열려 있는 동안 디스크가 차지 않게(넘으면 429, 저장 0)

ENV_IDS = ("wsl2-chrome", "mac-safari", "mac-chrome", "iphone-safari", "iphone-webapp")
RESULT_PATHS = ("nomodel", "int8-cpu", "fp32-webgpu", "railway")
METRICS = ("download", "init", "first", "next", "reopen", "wake", "sustained", "sustained-summary", "transfer",
           "webgpu")
# bookmarklet: iPhone Safari 북마클릿(DEC-368·369). 시작·끝 정의는 inspector-console과 같고 출처만 구분한다.
BASES = ("bench-performance-now", "playwright-ui", "api-response", "inspector-console", "bookmarklet")

_LABEL = re.compile(r"^[A-Za-z0-9 ._()+/-]{1,60}$")  # 기기·OS·브라우저 이름(짧은 식별자만, 문장 불가)
_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_DOC = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")  # 시험 문서 ID(sample-11p, ko-a ...). 점이 없으므로 파일명(.pdf) 불가
_CODE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})$")
_EVID = re.compile(r"^docs/evidence/T38/[A-Za-z0-9._/-]{1,120}$")
_PDFNAME = re.compile(r"\.pdf$", re.IGNORECASE)  # 어떤 문자열 값도 파일명(.pdf)으로 끝나면 거절


def _f(kind, *, required=False, nullable=False, **kw):
    return {"kind": kind, "required": required, "nullable": nullable, **kw}


def _obj(fields, *, required=False, nullable=False):
    return {"kind": "object", "required": required, "nullable": nullable, "fields": fields}


_INT = lambda **kw: _f("int", min=0, max=10**12, **kw)  # noqa: E731
_NUM = lambda **kw: _f("num", min=0.0, max=1e12, **kw)  # noqa: E731

# 정본: 이 표 밖의 키는 어느 깊이에서든 400. MEASURE.md "결과 수집 계약" 표가 이 표를 옮긴 것이다.
RESULT_SCHEMA = {
    "schema": _f("enum", values=(SCHEMA_VERSION,), required=True),
    "runId": _f("re", re=_ID, required=True),
    "seq": _INT(),
    "at": _f("re", re=_ISO),
    "env": _obj({
        "envId": _f("enum", values=ENV_IDS, required=True),
        "device": _f("re", re=_LABEL, required=True),
        "os": _f("re", re=_LABEL, required=True),
        "browser": _f("re", re=_LABEL, required=True),
        "browserVersion": _f("re", re=_LABEL, nullable=True),
        "displayMode": _f("enum", values=("browser", "standalone"), required=True),
        "servedFrom": _f("enum", values=("wsl2", "macmini", "railway"), required=True),
        "connection": _f("enum", values=("wifi", "wired", "cellular", "unknown"), required=True),
        "tunnel": _f("bool"),
        "crossOriginIsolated": _f("bool", nullable=True),
        "hardwareConcurrency": _INT(nullable=True),
        "deviceMemoryGb": _NUM(nullable=True),
        "battery": _obj({"level": _f("num", min=0.0, max=1.0, nullable=True),
                         "charging": _f("bool", nullable=True)}, nullable=True),
        "brightness": _f("re", re=_LABEL, nullable=True),
        "powerSaveOff": _f("bool", nullable=True),
    }, required=True),
    "build": _obj({
        "commit": _f("re", re=_COMMIT, required=True),
        "engineVersion": _f("re", re=_LABEL, required=True),
        "ortVersion": _f("re", re=_LABEL, nullable=True),
        "modelSha256": _f("re", re=_HEX64, nullable=True),
        "parserVersion": _f("re", re=_LABEL, nullable=True),
    }, required=True),
    "path": _f("enum", values=RESULT_PATHS, required=True),
    "backend": _f("enum", values=("wasm", "webgpu", "server"), nullable=True),
    "doc": _f("re", re=_DOC, required=True),
    "start": _f("int", min=1, max=100000, required=True),
    "end": _f("int", min=1, max=100000, required=True),
    "metric": _f("enum", values=METRICS, required=True),
    "rep": _INT(),
    "ms": _NUM(nullable=True),
    "basis": _f("enum", values=BASES, nullable=True),
    "cacheUsed": _f("bool", nullable=True),
    "cacheHit": _f("bool", nullable=True),
    "serverState": _f("enum", values=("ready", "after-wake"), nullable=True),
    "wakeAttempts": _INT(nullable=True),
    "ok": _f("bool", required=True),
    "error": _f("re", re=_CODE, nullable=True),
    "blocksSha256": _f("re", re=_HEX64, nullable=True),
    "counts": _obj({k: _INT(nullable=True) for k in (
        "blocks", "paragraphs", "figures", "captions", "conversions", "documentRequests", "segmentRequests",
        "uploads")}, nullable=True),
    "bytes": _obj({k: _INT(nullable=True) for k in ("app", "extra", "model", "total")}, nullable=True),
    "sustained": _obj({
        "runs": _INT(nullable=True), "crashes": _INT(nullable=True), "reloads": _INT(nullable=True),
        "wrongSaves": _INT(nullable=True), "beforeMedianMs": _NUM(nullable=True),
        "afterMedianMs": _NUM(nullable=True), "increasePct": _f("num", min=-1e6, max=1e6, nullable=True),
        "elapsedS": _NUM(nullable=True), "maxMemoryBytes": _INT(nullable=True),
        "batteryDelta": _f("num", min=-1.0, max=1.0, nullable=True),
        "thermal": _f("enum", values=("nominal", "fair", "serious", "critical", "unmeasured"), nullable=True),
        "hiddenStopped": _f("bool", nullable=True), "hiddenRecovered": _f("bool", nullable=True),
        "overloadStopped": _f("bool", nullable=True), "overloadRecovered": _f("bool", nullable=True),
    }, nullable=True),
    "transfer": _obj({
        "sizeShownBeforeDownload": _f("bool", nullable=True),
        "connectionNoticeShown": _f("bool", nullable=True),
        "autoModelDownloads": _INT(nullable=True),
    }, nullable=True),
    "webgpu": _obj({
        "available": _f("bool", nullable=True), "adapter": _f("re", re=_LABEL, nullable=True),
        "fallback": _f("bool", nullable=True), "modelLoaded": _f("bool", nullable=True),
        "ran": _f("bool", nullable=True), "outputOk": _f("bool", nullable=True),
    }, nullable=True),
    "evidencePath": _f("re", re=_EVID, nullable=True),
}




class ResultRejected(ValueError):
    """허용 밖 결과. `code`·`key`만 응답에 쓴다(값은 되돌려 보내지 않는다)."""

    def __init__(self, code: str, key: str):
        super().__init__(f"{code}: {key}")
        self.code = code
        self.key = key[:80]


def _check_value(spec: dict, value, key: str):
    if value is None:
        if spec["nullable"]:
            return None
        raise ResultRejected("value_not_allowed", key)
    kind = spec["kind"]
    if kind == "object":
        if not isinstance(value, dict):
            raise ResultRejected("value_not_allowed", key)
        return _check_object(spec["fields"], value, key + ".")
    if kind == "bool":
        if not isinstance(value, bool):
            raise ResultRejected("value_not_allowed", key)
        return value
    if kind in ("int", "num"):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ResultRejected("value_not_allowed", key)
        if kind == "int" and not isinstance(value, int):
            raise ResultRejected("value_not_allowed", key)
        if value != value or not (spec["min"] <= value <= spec["max"]):  # NaN·범위 밖
            raise ResultRejected("value_not_allowed", key)
        return value
    if kind == "enum":
        if not isinstance(value, str) or value not in spec["values"]:
            raise ResultRejected("value_not_allowed", key)
        return value
    if kind == "re":
        if not isinstance(value, str) or not spec["re"].fullmatch(value) or ".." in value or _PDFNAME.search(value):
            raise ResultRejected("value_not_allowed", key)
        return value
    raise ResultRejected("value_not_allowed", key)  # pragma: no cover


def _check_object(fields: dict, obj: dict, prefix: str) -> dict:
    for k in obj:
        if not isinstance(k, str) or k not in fields:
            raise ResultRejected("key_not_allowed", prefix + str(k))
    out = {}
    for k, spec in fields.items():
        if k not in obj:
            if spec["required"]:
                raise ResultRejected("missing_key", prefix + k)
            continue
        out[k] = _check_value(spec, obj[k], prefix + k)
    return out


def validate_result(record) -> dict:
    """허용 키·값만 있는 결과면 정규화된 사본을, 아니면 ResultRejected. 저장 전 마지막 검사(serve·Railway 스크립트 공용)."""
    if not isinstance(record, dict):
        raise ResultRejected("invalid_json", "")
    out = _check_object(RESULT_SCHEMA, record, "")
    if out["end"] < out["start"]:
        raise ResultRejected("value_not_allowed", "end")
    return out


def schema_description(fields: dict | None = None) -> dict:
    """허용 키 목록(정본)을 JSON으로 설명. GET /api/results/schema와 MEASURE.md가 쓴다."""
    out = {}
    for k, spec in (fields or RESULT_SCHEMA).items():
        d = {"kind": spec["kind"], "required": spec["required"], "nullable": spec["nullable"]}
        if spec["kind"] == "object":
            d["fields"] = schema_description(spec["fields"])
        elif spec["kind"] == "enum":
            d["values"] = list(spec["values"])
        elif spec["kind"] == "re":
            d["pattern"] = spec["re"].pattern
        elif spec["kind"] in ("int", "num"):
            d["min"], d["max"] = spec["min"], spec["max"]
        out[k] = d
    return out


def canonical_line(record: dict) -> str:
    return json.dumps(record, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def evidence_prefix_for(directory: Path) -> str | None:
    """저장 폴더 → 저장소 기준 증거 경로 접두사(`docs/evidence/T38/...`). 그 밖 폴더면 None."""
    try:
        rel = Path(directory).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return None
    return rel if _EVID.fullmatch(rel + "/x.jsonl") and ".." not in rel else None


class ResultStore:
    """검증한 결과를 `<dir>/<envId>.jsonl`에 덧붙인다(스레드 잠금, 프로세스당 상한).

    PRD3 §8.2 '증거 경로'(C8): 저장하는 모든 기록의 `evidencePath`를 서버가 실제 저장 파일의 저장소 기준 경로
    (`<접두사>/<envId>.jsonl`)로 채운다. 보낸 쪽 값은 쓰지 않고 덮어쓴다(저장 위치는 서버만 안다). 폴더가
    `docs/evidence/T38/` 밖이면(테스트 임시 폴더 등) `evidence_prefix`를 명시해야 하며, 없으면 ValueError(기동 거절)."""

    def __init__(self, directory: Path, limit: int = MAX_RECORDS_PER_PROCESS, evidence_prefix: str | None = None):
        self.dir = Path(directory)
        self.limit = limit
        self.count = 0
        self.lock = threading.Lock()
        prefix = (evidence_prefix or evidence_prefix_for(self.dir) or "").rstrip("/")
        if not prefix or ".." in prefix or not _EVID.fullmatch(prefix + "/x.jsonl"):
            raise ValueError("results dir is outside docs/evidence/T38/; pass evidence_prefix "
                             "(docs/evidence/T38/...) so every record gets evidencePath")
        self.evidence_prefix = prefix

    def evidence_path(self, env_id: str) -> str:
        return f"{self.evidence_prefix}/{env_id}.jsonl"

    def add(self, record) -> tuple[Path, dict]:
        clean = validate_result(record)
        clean["evidencePath"] = self.evidence_path(clean["env"]["envId"])
        clean = validate_result(clean)  # 채운 값도 허용 형식인지 다시 확인
        with self.lock:
            if self.count >= self.limit:
                raise ResultRejected("too_many_results", "")
            self.dir.mkdir(parents=True, exist_ok=True)
            target = self.dir / f"{clean['env']['envId']}.jsonl"
            with target.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(canonical_line(clean) + "\n")
            self.count += 1
        return target, clean


def default_mounts(extra: Path | None = None, models: bool = False) -> list[tuple[str, Path]]:
    """(URL 접두사, 폴더). 긴 접두사부터 맞춘다. models=True면 `/models/` → bench/r3/models/(T38 `--models`)."""
    mounts = [("/samples/", ROOT / "samples"), ("/", HERE / "web")]
    if extra is not None:
        mounts.insert(0, ("/extra/", Path(extra)))
    if models:
        mounts.insert(0, ("/models/", HERE / "models"))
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


def make_handler(mounts, isolation: bool, use_gzip: bool, results: ResultStore | None = None):
    """results가 있으면 T38 결과 수집(POST /api/results, GET /api/results/schema)을 켠다. 없으면 T36·T37과 같다."""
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

        def _json(self, status: int, payload: dict):
            body = json.dumps(payload, sort_keys=True).encode("utf-8")
            self.send_response(status)
            for k, v in security_headers(isolation).items():
                self.send_header(k, v)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):  # noqa: N802
            path = urllib.parse.urlsplit(self.path).path
            if results is None or path != RESULTS_PATH:
                self._json(404, {"error": "not_found"})
                return
            try:
                length = int(self.headers.get("Content-Length") or "-1")
            except ValueError:
                length = -1
            if length < 0:
                self._json(411, {"error": "length_required"})
                return
            if length > MAX_RESULT_BYTES:
                self.close_connection = True  # 본문을 읽지 않으므로 연결을 닫는다
                self._json(413, {"error": "too_large"})
                return
            raw = self.rfile.read(length)
            try:
                record = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._json(400, {"error": "invalid_json"})
                return
            try:
                target, _ = results.add(record)
            except ResultRejected as e:
                self._json(429 if e.code == "too_many_results" else 400, {"error": e.code, "key": e.key})
                return
            self._json(201, {"ok": True, "stored": target.name})

        def do_GET(self):  # noqa: N802
            if results is not None and urllib.parse.urlsplit(self.path).path == SCHEMA_PATH:
                self._json(200, {"schema": SCHEMA_VERSION, "fields": schema_description()})
                return
            self._send(False)

        def do_HEAD(self):  # noqa: N802
            self._send(True)

    return Handler


def make_server(host: str = "127.0.0.1", port: int = DEFAULT_PORT, extra: Path | None = None,
                isolation: bool = True, use_gzip: bool = True, models: bool = False,
                results_dir: Path | None = None, evidence_prefix: str | None = None) -> ThreadingHTTPServer:
    store = ResultStore(results_dir, evidence_prefix=evidence_prefix) if results_dir is not None else None
    return ThreadingHTTPServer((host, port), make_handler(default_mounts(extra, models), isolation, use_gzip, store))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="T36 bench static server (local only)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--extra", type=Path, help="/extra/ 로 내보낼 폴더(K3 경계 파일 등)")
    ap.add_argument("--no-isolation", action="store_true", help="COOP/COEP 헤더 끄기")
    ap.add_argument("--no-gzip", action="store_true", help="gzip 전송 끄기")
    ap.add_argument("--models", action="store_true", help="/models/ → bench/r3/models/ (T38 모델 경로 측정)")
    ap.add_argument("--results-dir", type=Path, default=RESULTS_DIR_DEFAULT,
                    help="T38 결과 수집 저장 폴더(기본 docs/evidence/T38/raw)")
    ap.add_argument("--no-results", action="store_true", help="POST /api/results 끄기")
    ap.add_argument("--evidence-prefix", help="--results-dir가 docs/evidence/T38/ 밖일 때 evidencePath 접두사")
    args = ap.parse_args(argv)
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("local only: --host must be loopback", file=sys.stderr)
        return 2
    results_dir = None if args.no_results else args.results_dir
    try:
        srv = make_server(args.host, args.port, args.extra, not args.no_isolation, not args.no_gzip, args.models,
                          results_dir, args.evidence_prefix)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"serving http://{args.host}:{args.port}/ (isolation={not args.no_isolation}, gzip={not args.no_gzip}, "
          f"models={args.models}, results={results_dir})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
