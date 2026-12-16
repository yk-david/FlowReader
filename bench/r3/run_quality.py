"""T36 벤치 페이지 실행기: 시스템 Chrome(Playwright)으로 `bench/r3/web/`을 열어 문서·구간별 변환을 돌린다.

PRD3 K1·K2(품질 입력), K3(구간 순서·오류 입력), K8(전송량), K9(재현 해시). 실제 엔진·실제 브라우저(R).
Railway·외부 주소 호출 0: 페이지는 `serve.py`가 127.0.0.1:8020에서 내보내고, 요청이 그 밖으로 나가면 기록한다.

페이지 자동화 계약(벤치 페이지 `window.flowBench`, generator-frontend 구현과 통합 때 맞춘다):
  - `convert({url, start, end, docId})` → Promise<결과 JSON>
      결과 = {engine, engineVersion, settings, documentId, startPage, endPage, inputPages, processedPages,
              blocks: Block[], assets: [{assetId, width, height, sha256}], timings: {...}, error?}
  - (선택) `init()` → Promise<{timings}>: 엔진 초기화만 따로
  - (선택) `checkFile({url})` → Promise<{accepted: bool, code?: string, bytes?: number}>: 제품 상한 크기 검사
  - (선택) `stats()` → {convertCalls, cacheHits}: 벤치 캐시 기준 변환 횟수
  - (선택) `downloadInfo()` → {bytes, needsNetwork}: 다운로드 전 크기·연결 필요 표시(C5)
  선택 항목이 없으면 그 측정은 "not_available"로 기록한다(PASS로 세지 않는다).

결과 원문은 Git 제외 `bench/r3/out/<label>/`, 증거(`docs/evidence/T36/<label>/`)에는 해시·건수·전송량만.

사용(저장소 루트, 포트 8020이 비어 있어야 함):
  backend/.venv/bin/python bench/r3/run_quality.py --label wasm-nomodel
  backend/.venv/bin/python bench/r3/run_quality.py --label wasm-nomodel --check-against bench/r3/out/wasm-nomodel/manifest.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import score  # noqa: E402
import serve  # noqa: E402
from server_baseline import blocks_sha256, compare_manifests  # noqa: E402

LIMIT_BYTES = 15 * 1000 * 1000  # PRD3 K8 "15 MB" (십진, 더 엄격한 쪽)
INPUT_PREFIXES = ("/samples/", "/extra/")
DEFAULT_TIMEOUT_MS = 180_000
RANGE_ORDER = ((1, 5), (11, 15), (6, 10))  # C3: 빈 캐시에서 1–5 → 11 → 6–10, 이어서 같은 순서로 재요청


# ---------------------------------------------------------------- 순수 함수(단위 테스트 대상)

class NetworkLog:
    """요청별 전송 바이트(압축 전송 기준)를 모은다. 통합 실행은 `add_playwright`(Worker 요청 포함), CDP 처리기는 호환용."""

    def __init__(self):
        self.entries: dict[str, dict] = {}

    def on_response(self, ev: dict):
        resp = ev.get("response", {})
        headers = {k.lower(): v for k, v in (resp.get("headers") or {}).items()}
        e = self.entries.setdefault(ev["requestId"], {})
        e.update({"url": resp.get("url"), "status": resp.get("status"),
                  "contentEncoding": headers.get("content-encoding"),
                  "fromCache": bool(resp.get("fromDiskCache") or resp.get("fromServiceWorker"))})

    def on_finished(self, ev: dict):
        e = self.entries.setdefault(ev["requestId"], {})
        e["encodedBytes"] = int(ev.get("encodedDataLength") or 0)

    def on_failed(self, ev: dict):
        e = self.entries.setdefault(ev["requestId"], {})
        e["failed"] = ev.get("errorText") or True

    def add_playwright(self, key: str, url: str, status, headers: dict | None, sizes: dict | None,
                       failed=None):
        """Playwright 컨텍스트 요청 이벤트(Web Worker 요청 포함)로 한 건을 넣는다.

        페이지 CDP 세션은 Worker 안의 fetch(엔진 WASM)를 보지 못해 통합 실행에서 전송량이 빠졌다.
        전송 바이트 = 응답 본문(압축 전송 기준) + 응답 헤더 크기.
        """
        h = {k.lower(): v for k, v in (headers or {}).items()}
        sz = sizes or {}
        self.entries[key] = {"url": url, "status": status, "contentEncoding": h.get("content-encoding"),
                             "fromCache": False,
                             "encodedBytes": int(sz.get("responseBodySize") or 0)
                             + int(sz.get("responseHeadersSize") or 0)}
        if failed:
            self.entries[key]["failed"] = failed


def path_of(url: str | None) -> str:
    from urllib.parse import urlsplit

    return urlsplit(url or "").path


def summarize_network(entries: dict, origin: str, limit: int = LIMIT_BYTES) -> dict:
    """앱 본체(제품 프런트) 외 추가 전송량. 벤치 페이지 자체 파일도 엔진 쪽으로 세어(보수적) 입력 PDF만 뺀다."""
    rows = []
    external = []
    for e in entries.values():
        url = e.get("url") or ""
        if url.startswith("data:") or url.startswith("blob:"):
            continue
        if not url.startswith(origin):
            external.append(url)
        p = path_of(url)
        is_input = p.startswith(INPUT_PREFIXES)
        rows.append({"path": p if url.startswith(origin) else url, "bytes": e.get("encodedBytes", 0),
                     "encoding": e.get("contentEncoding"), "input": is_input, "fromCache": e.get("fromCache"),
                     "status": e.get("status"), "failed": e.get("failed")})
    extra = sum(r["bytes"] for r in rows if not r["input"])
    return {"extraBytes": extra, "inputBytes": sum(r["bytes"] for r in rows if r["input"]),
            "limitBytes": limit, "withinLimit": extra <= limit, "externalRequests": external,
            "requests": sorted(rows, key=lambda r: -r["bytes"])}


def failure_result(label: str, item: dict, code: str, ms: float) -> dict:
    return {"engine": label, "engineVersion": None, "settings": None, "documentId": None,
            "startPage": item["start"], "endPage": item["end"], "inputPages": 0, "processedPages": [],
            "blocks": [], "assets": [], "timings": {"wallMs": ms}, "error": {"code": code}}


def check_range_sequence(steps: list[dict]) -> dict:
    """C3: steps = [{request:[s,e], expected:[s,e'], result, statsBefore, statsAfter}].

    각 변환의 입력 쪽 수·처리 쪽이 기대 구간과 같은지, 재요청(두 번째 이후 같은 구간)에서 추가 변환 0·
    중복 블록 0인지 판정한다. 변환 횟수 정보(stats)가 없으면 재요청 판정은 None.
    """
    rows, seen = [], {}
    all_ids: list[str] = []
    for st in steps:
        s, e = st["expected"]
        res = st["result"] or {}
        pages = list(range(s, e + 1))
        repeat = tuple(st["expected"]) in seen
        b, a = st.get("statsBefore"), st.get("statsAfter")
        added = None
        if isinstance(b, dict) and isinstance(a, dict) and "convertCalls" in b and "convertCalls" in a:
            added = a["convertCalls"] - b["convertCalls"]
        ids = [x.get("blockId") for x in res.get("blocks", [])]
        same_as_first = None
        if repeat:
            same_as_first = blocks_sha256(res.get("blocks", [])) == seen[tuple(st["expected"])]
        else:
            seen[tuple(st["expected"])] = blocks_sha256(res.get("blocks", []))
            all_ids.extend(ids)
        rows.append({
            "request": st["request"], "expected": [s, e], "repeat": repeat, "error": res.get("error"),
            "inputPages": res.get("inputPages"), "processedPages": res.get("processedPages"),
            "inputPagesOk": res.get("inputPages") == len(pages), "processedOk": res.get("processedPages") == pages,
            "addedConverts": added,
            "repeatNoConvert": (added == 0) if repeat and added is not None else (None if repeat else None),
            "repeatSameBlocks": same_as_first,
        })
    dup = len(all_ids) - len(set(all_ids))
    first = [r for r in rows if not r["repeat"]]
    reps = [r for r in rows if r["repeat"]]
    range_ok = all(r["inputPagesOk"] and r["processedOk"] and not r["error"] for r in first)
    return {"rows": rows, "duplicateBlockIds": dup, "rangeOk": range_ok,
            "repeatNoConvert": (all(r["repeatNoConvert"] for r in reps)
                                if reps and all(r["repeatNoConvert"] is not None for r in reps) else None),
            "releaseExclusionCandidate": not range_ok}


def evidence_summary(name: str, result: dict) -> dict:
    kinds: dict[str, int] = {}
    for b in result.get("blocks", []):
        kinds[b.get("kind")] = kinds.get(b.get("kind"), 0) + 1
    return {"file": name, "documentId": result.get("documentId"), "startPage": result.get("startPage"),
            "endPage": result.get("endPage"), "requestedRange": result.get("requestedRange"),
            "inputPages": result.get("inputPages"), "processedPages": result.get("processedPages"),
            "blockCount": len(result.get("blocks", [])), "kinds": kinds,
            "blocksSha256": blocks_sha256(result.get("blocks", [])),
            "assets": [{"assetId": a.get("assetId"), "sha256": a.get("sha256"), "width": a.get("width"),
                        "height": a.get("height")} for a in result.get("assets", [])],
            "error": result.get("error"), "timings": result.get("timings"),
            "engine": result.get("engine"), "engineVersion": result.get("engineVersion")}


def port_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket() as s:
        # 서버(HTTPServer)와 같이 SO_REUSEADDR: 직전 실행의 TIME_WAIT은 비어 있음으로, LISTEN 중인 서버는 사용 중으로 본다
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


# ---------------------------------------------------------------- 브라우저 실행

JS_CONVERT = """async ({url, start, end, docId, timeoutMs}) => {
  const t0 = performance.now();
  const timeout = new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), timeoutMs));
  try {
    const r = await Promise.race([window.flowBench.convert({url, start, end, docId}), timeout]);
    return {ok: true, result: r, wallMs: performance.now() - t0};
  } catch (e) {
    return {ok: false, code: String(e && e.message || e), wallMs: performance.now() - t0};
  }
}"""

JS_OPTIONAL = """async ({name, arg}) => {
  const fb = window.flowBench;
  if (!fb || typeof fb[name] !== 'function') return {available: false};
  try { return {available: true, value: await fb[name](arg)}; }
  catch (e) { return {available: true, error: String(e && e.message || e)}; }
}"""


class Bench:
    def __init__(self, base: str, label: str, timeout_ms: int):
        self.base, self.label, self.timeout_ms = base, label, timeout_ms
        self.net = NetworkLog()

    def __enter__(self):
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch(channel="chrome")
        self.new_page()
        return self

    def new_page(self):
        if getattr(self, "context", None):
            self.context.close()
        self.context = self.browser.new_context()  # 새 프로필 = 빈 캐시
        self.page = self.context.new_page()
        self.page.on("console", lambda m: None)
        cdp = self.context.new_cdp_session(self.page)
        cdp.send("Network.enable")
        cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
        # 전송량은 Playwright 컨텍스트 이벤트로 센다: 페이지 CDP 세션은 Web Worker 요청(엔진 WASM)을 못 본다.
        self.context.on("requestfinished", lambda r: self._record(r, None))
        self.context.on("requestfailed", lambda r: self._record(r, r.failure or True))
        self.page.goto(self.base + "/", wait_until="load")
        self.page.wait_for_function("() => window.flowBench && typeof window.flowBench.convert === 'function'",
                                    timeout=60_000)
        self.isolated = self.page.evaluate("() => self.crossOriginIsolated === true")

    def _record(self, req, failed):
        try:
            resp = req.response()
            sizes = req.sizes() if resp else None
            status, headers = (resp.status, resp.headers) if resp else (None, None)
        except Exception as e:  # noqa: BLE001 - 기록 실패는 실패로 남긴다
            sizes, status, headers, failed = None, None, None, failed or f"record_error: {e}"
        self._seq = getattr(self, "_seq", 0) + 1
        self.net.add_playwright(f"pw{self._seq}", req.url, status, headers, sizes, failed)

    def __exit__(self, *exc):
        try:
            self.context.close()
            self.browser.close()
        finally:
            self._pw.stop()

    def optional(self, name: str, arg=None):
        return self.page.evaluate(JS_OPTIONAL, {"name": name, "arg": arg})

    def convert(self, url_path: str, start: int, end: int, doc_id: str) -> tuple[dict | None, dict]:
        r = self.page.evaluate(JS_CONVERT, {"url": url_path, "start": start, "end": end, "docId": doc_id,
                                            "timeoutMs": self.timeout_ms})
        return (r.get("result") if r.get("ok") else None), r


def url_for(pdf: Path) -> str:
    rel = Path(pdf).resolve().relative_to((ROOT / "samples").resolve())
    return "/samples/" + rel.as_posix()


def run_quality(bench: Bench, out_dir: Path, docs=None) -> list[dict]:
    summaries = []
    for item in score.load_inputs(docs):
        t0 = time.perf_counter()
        res, raw = bench.convert(url_for(item["pdf"]), item["requestStart"], item["requestEnd"], item["docId"])
        if res is None:
            res = failure_result(bench.label, item, raw.get("code") or "error",
                                 round((time.perf_counter() - t0) * 1000, 1))
        res["requestedRange"] = [item["requestStart"], item["requestEnd"]]
        name = score.result_name(item["docId"], item["start"], item["end"])
        (out_dir / name).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        summaries.append(evidence_summary(name, res))
        print(f"{name}: blocks={len(res.get('blocks', []))} processed={res.get('processedPages')} "
              f"error={res.get('error')}", flush=True)
    return summaries


def run_range_order(bench: Bench) -> dict:
    bench.new_page()  # 빈 캐시(새 컨텍스트)
    pdf = score.pdf_path("sample-11p")
    steps = []
    for rnd in range(2):
        for s, e in RANGE_ORDER:
            before = bench.optional("stats")
            res, _raw = bench.convert(url_for(pdf), s, e, "sample-11p")
            after = bench.optional("stats")
            steps.append({"request": [s, e], "expected": [s, min(e, 11)], "result": res,
                          "statsBefore": before.get("value"), "statsAfter": after.get("value")})
    out = check_range_sequence(steps)
    out["statsAvailable"] = bool(steps and isinstance(steps[0]["statsBefore"], dict))
    return out


def run_k3(bench: Bench, extra_dir: Path) -> list[dict]:
    sys.path.insert(0, str(ROOT / "samples" / "r3" / "tools"))
    from make_boundary import make_boundary  # T35 도구(임시 폴더에만 씀)

    rows = []
    items = [(f"/extra/{p.name}", p.name, 1, 1) for p in make_boundary(extra_dir)]
    items += [(f"/samples/invalid/{n}", f"invalid/{n}", 1, 5) for n in
              ("encrypted.pdf", "corrupt.pdf", "not-a-pdf.pdf", "no-text-layer.pdf")]
    items.append(("/samples/r3/k3/partial-notext-5p.pdf", "r3/k3/partial-notext-5p.pdf", 1, 5))
    for url, name, s, e in items:
        chk = bench.optional("checkFile", {"url": url})
        row = {"input": name, "request": [s, e], "checkFile": chk}
        if chk.get("available") and isinstance(chk.get("value"), dict) and chk["value"].get("accepted") is False:
            row["converted"] = False
        else:
            res, raw = bench.convert(url, s, e, name)
            row["converted"] = True
            row["outcome"] = (res or {}).get("error") or ("ok" if res else raw.get("code"))
            if res:
                ntp = res.get("noTextPages") or []
                row.update({"processedPages": res.get("processedPages"), "noTextPages": ntp,
                            "blockCount": len(res.get("blocks", [])),
                            "textBlocksOnPage3": sum(1 for b in res.get("blocks", [])
                                                     if b.get("page") == 3 and b.get("text"))})
        rows.append(row)
        print(f"K3 {name}: {row}", flush=True)
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="T36 bench runner (system Chrome)")
    ap.add_argument("--label", default="wasm-nomodel", help="결과 폴더 이름(bench/r3/out/<label>)")
    ap.add_argument("--port", type=int, default=serve.DEFAULT_PORT)
    ap.add_argument("--docs", default="")
    ap.add_argument("--timeout-ms", type=int, default=DEFAULT_TIMEOUT_MS)
    ap.add_argument("--skip-k3", action="store_true")
    ap.add_argument("--skip-range", action="store_true")
    ap.add_argument("--no-isolation", action="store_true")
    ap.add_argument("--check-against", type=Path)
    args = ap.parse_args(argv)
    if not (HERE / "web" / "index.html").is_file():
        print("bench/r3/web/index.html 없음: 벤치 페이지가 아직 없다", file=sys.stderr)
        return 2
    if not port_free(args.port):
        print(f"포트 {args.port} 사용 중: 기존 서버를 끄지 않는다", file=sys.stderr)
        return 2
    out_dir = HERE / "out" / args.label
    evidence = ROOT / "docs" / "evidence" / "T36" / args.label
    # 비교 기준은 출력 폴더를 지우기 전에 읽는다(같은 폴더의 manifest를 넘겨도 된다)
    prev = json.loads(args.check_against.read_text(encoding="utf-8")) if args.check_against else None
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    evidence.mkdir(parents=True, exist_ok=True)
    extra = Path(tempfile.mkdtemp(prefix="t36-extra-"))
    srv = serve.make_server("127.0.0.1", args.port, extra, not args.no_isolation, True)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{args.port}"
    hashes_before = score.protected_hashes()
    manifest: dict = {"label": args.label, "base": base}
    try:
        with Bench(base, args.label, args.timeout_ms) as bench:
            manifest["crossOriginIsolated"] = bench.isolated
            manifest["downloadInfo"] = bench.optional("downloadInfo")
            manifest["userAgent"] = bench.page.evaluate("() => navigator.userAgent")
            manifest["results"] = run_quality(bench, out_dir, [d for d in args.docs.split(",") if d] or None)
            manifest["network"] = summarize_network(bench.net.entries, base)
            if not args.skip_range:
                manifest["rangeOrder"] = run_range_order(bench)
            if not args.skip_k3:
                manifest["k3"] = run_k3(bench, extra)
    finally:
        srv.shutdown()
        srv.server_close()
        shutil.rmtree(extra, ignore_errors=True)
    manifest["protectedHashesUnchanged"] = hashes_before == score.protected_hashes()
    text = json.dumps(manifest, ensure_ascii=False, indent=1)
    (out_dir / "manifest.json").write_text(text, encoding="utf-8")
    (evidence / time.strftime("manifest-%Y%m%d-%H%M%S.json")).write_text(text, encoding="utf-8")
    print(f"manifest: {out_dir / 'manifest.json'}  network extraBytes={manifest['network']['extraBytes']}")
    if prev is not None:
        diff = compare_manifests(prev, manifest)
        print("reproducible:", not diff, diff)
        return 1 if diff else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
