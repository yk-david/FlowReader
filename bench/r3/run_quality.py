"""T36·T37 벤치 페이지 실행기: 시스템 Chrome(Playwright)으로 `bench/r3/web/`을 열어 문서·구간별 변환을 돌린다.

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

T37 경로(`--path`, DEC 초안): nomodel(T36과 같음) / int8-cpu(Heron INT8 + ONNX Runtime Web WASM) /
fp32-webgpu(Heron FP32 + WebGPU). 페이지는 `/?path=<path>`로 열고, 아래 선택 함수가 있으면 순서대로 부른다.
  - `envInfo()` → 실행 환경(WebGPU 어댑터 정보 등, C5 증거)
  - `selectPath({path})` → {path, available, reason?}: 경로 고르기(모델 받기 전, 모델 요청 0이어야 함)
  - `downloadModel({path})` → {ok, model, modelSha256, bytes, ...} 또는 {ok:false, code}: "모델 내려받기" 버튼과 같은 동작
  모델 경로에서 `downloadModel`이 없거나 실패하면 그 경로는 변환하지 않고 `pathStatus`(not_available·unsupported·
  failed)와 이유를 manifest에 남긴다. 버튼을 누르기 전(`downloadModel` 호출 전) 모델 파일(`/models/`·`.onnx`) GET이
  하나라도 있으면 `autoModelDownload`로 표시한다(PRD3 K8, C6). 결과 JSON의 `stages: [{name, kind: "rule"|"model",
  ms?, outputSha256?}]`로 규칙 단계·모델 추론 단계를 구분한다(C8, 모델 단계의 outputSha256 = 추론 출력 해시 C5).
  `/models/`는 이 실행기가 `bench/r3/models/`(Git 제외)를 붙여 낸다. manifest `pathChecks`는 결과 backend가 경로
  기대값(int8-cpu=wasm, fp32-webgpu=webgpu)과 같은지, `webgpu`는 envInfo 안 어댑터 정보와 isFallbackAdapter(DEC-300).

결과 원문은 Git 제외 `bench/r3/out/<label>/`, 증거(`docs/evidence/T36/<label>/`)에는 해시·건수·전송량만.

사용(저장소 루트, 포트 8020이 비어 있어야 함):
  backend/.venv/bin/python bench/r3/run_quality.py --label wasm-nomodel
  backend/.venv/bin/python bench/r3/run_quality.py --label wasm-nomodel --check-against bench/r3/out/wasm-nomodel/manifest.json
  backend/.venv/bin/python bench/r3/run_quality.py --path int8-cpu          # 결과 bench/r3/out/heron-int8-cpu
  backend/.venv/bin/python bench/r3/run_quality.py --path fp32-webgpu       # WebGPU 안 되면 pathStatus=unsupported
  backend/.venv/bin/python bench/r3/run_quality.py --path fp32-webgpu --label t52-heron-fp32-webgpu --evidence-task T52 --save-raw

T52 `--save-raw`(C2): 품질 변환(`run_quality`)에만 `convert({..., includeRaw: true})`를 보내 결과의 `rawDocument`(엔진 원본
DoclingDocument JSON 문자열, 어댑터·쪽 번호 환산 전, JSON.parse에 넘긴 그대로)를 받아 `out/<label>/raw/<결과 파일 이름>`에
바이트 그대로 쓴다. 결과 JSON에서는 `rawDocument`를 떼어 내 결과 파일·blocksSha256은 `--save-raw` 없는 실행과 같다.
manifest `rawFiles`(증거)에는 SHA-256·바이트·항목 수만 남긴다. 구간 순서(K3)·오류 입력 변환에는 보내지 않는다.
"""

from __future__ import annotations

import argparse
import hashlib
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
# T37 경로별 추가 전송 상한(PRD3 K8: 모델 없는 15 MB, INT8 경로 100 MB, GPU 경로 200 MB, 십진)
PATHS = ("nomodel", "int8-cpu", "fp32-webgpu")
PATH_LIMITS = {"nomodel": LIMIT_BYTES, "int8-cpu": 100 * 1000 * 1000, "fp32-webgpu": 200 * 1000 * 1000}
DEFAULT_LABELS = {"nomodel": "wasm-nomodel", "int8-cpu": "heron-int8-cpu", "fp32-webgpu": "heron-fp32-webgpu"}
# WebGPU 경로에만 기본으로 붙이는 Chrome 인자(헤드리스·Linux에서 WebGPU를 켜 보기 위함, manifest에 기록)
PATH_CHROME_ARGS = {"fp32-webgpu": ("--enable-unsafe-webgpu",)}
MODELS_DIR = HERE / "models"
MODEL_PREFIX = "/models/"
MODEL_SUFFIXES = (".onnx", ".ort")
STAGE_KINDS = ("rule", "model")
INPUT_PREFIXES = ("/samples/", "/extra/")
DEFAULT_TIMEOUT_MS = 180_000
# DEC-316: WebGPU 대체(소프트웨어) 어댑터(SwiftShader)로 도는 fp32-webgpu만 구간당 900초, 11쪽 샘플 3구간만
FALLBACK_TIMEOUT_MS = 900_000
FALLBACK_DOCS = ("sample-11p",)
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
                       failed=None, method: str | None = None, phase: str | None = None):
        """Playwright 컨텍스트 요청 이벤트(Web Worker 요청 포함)로 한 건을 넣는다.

        페이지 CDP 세션은 Worker 안의 fetch(엔진 WASM)를 보지 못해 통합 실행에서 전송량이 빠졌다.
        전송 바이트 = 응답 본문(압축 전송 기준) + 응답 헤더 크기.
        """
        h = {k.lower(): v for k, v in (headers or {}).items()}
        sz = sizes or {}
        self.entries[key] = {"url": url, "status": status, "contentEncoding": h.get("content-encoding"),
                             "fromCache": False,
                             "encodedBytes": int(sz.get("responseBodySize") or 0)
                             + int(sz.get("responseHeadersSize") or 0),
                             "method": method or "GET", "phase": phase}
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


def is_model_url(url: str | None) -> bool:
    p = path_of(url)
    return p.startswith(MODEL_PREFIX) or p.lower().endswith(MODEL_SUFFIXES)


def check_auto_download(entries: dict, origin: str) -> dict:
    """C6: 버튼(`downloadModel`) 전 단계(phase="before_download")의 모델 요청을 센다.

    GET은 본문을 받으므로 자동 내려받기로 본다. HEAD(크기 표시용)는 따로 센다(본문 0, 자동 내려받기 아님).
    """
    before = [e for e in entries.values() if e.get("phase") == "before_download" and is_model_url(e.get("url"))]
    gets = [e for e in before if (e.get("method") or "GET").upper() != "HEAD"]
    heads = [e for e in before if (e.get("method") or "GET").upper() == "HEAD"]
    return {"modelGetBeforeDownload": [path_of(e.get("url")) for e in gets],
            "modelHeadBeforeDownload": [path_of(e.get("url")) for e in heads],
            "modelBytesBeforeDownload": sum(e.get("encodedBytes", 0) for e in before),
            "autoModelDownload": bool(gets)}


def model_bytes(entries: dict) -> int:
    return sum(e.get("encodedBytes", 0) for e in entries.values() if is_model_url(e.get("url")))


def model_files(models_dir: Path = MODELS_DIR) -> list[dict]:
    """C7: 실행기가 직접 잰 모델 파일 크기·SHA-256(페이지 보고와 독립). 폴더가 없으면 빈 목록."""
    out = []
    if not Path(models_dir).is_dir():
        return out
    for f in sorted(Path(models_dir).rglob("*")):
        if f.is_file():
            h = hashlib.sha256()
            with open(f, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            out.append({"name": f.relative_to(models_dir).as_posix(), "bytes": f.stat().st_size,
                        "sha256": h.hexdigest()})
    return out


def stage_summary(result: dict | None, path: str) -> dict:
    """C8: 결과의 `stages`를 규칙 기반 단계와 모델 추론 단계로 나눈다.

    판정(`ok`): stages가 있고 모든 kind가 rule|model이며, nomodel 경로는 모델 단계 0, 모델 경로는 모델 단계 ≥ 1.
    stages가 없으면 available=False, ok=None(통과로 세지 않음).
    """
    st = (result or {}).get("stages")
    if not isinstance(st, list):
        return {"available": False, "ok": None, "rule": [], "model": [], "invalid": []}
    rule = [x.get("name") for x in st if isinstance(x, dict) and x.get("kind") == "rule"]
    model = [x.get("name") for x in st if isinstance(x, dict) and x.get("kind") == "model"]
    invalid = [x for x in st if not (isinstance(x, dict) and x.get("kind") in STAGE_KINDS)]

    def ms(kind):
        vals = [x.get("ms") for x in st if isinstance(x, dict) and x.get("kind") == kind
                and isinstance(x.get("ms"), (int, float))]
        return round(sum(vals), 1) if vals else None

    expect_model = path != "nomodel"
    ok = not invalid and bool(rule or model) and (bool(model) if expect_model else not model)
    return {"available": True, "ok": ok, "rule": rule, "model": model, "invalid": invalid,
            "ruleMs": ms("rule"), "modelMs": ms("model")}


# 경로별로 결과 `backend`가 가져야 할 값(DEC-302: WebGPU 세션이 안 되어 wasm으로 돈 결과는 통과로 세지 않음)
EXPECTED_BACKEND = {"nomodel": None, "int8-cpu": "wasm", "fp32-webgpu": "webgpu"}
ADAPTER_INFO_KEYS = ("vendor", "architecture", "device", "description")


def find_adapter(obj, depth: int = 0) -> dict | None:
    """`envInfo` 값 안에서 WebGPU 어댑터 정보(`isFallbackAdapter` 키가 있는 dict)를 찾는다(이름 계약 느슨하게)."""
    if depth > 4:
        return None
    if isinstance(obj, dict):
        if "isFallbackAdapter" in obj:
            return obj
        for v in obj.values():
            got = find_adapter(v, depth + 1)
            if got is not None:
                return got
    elif isinstance(obj, list):
        for v in obj:
            got = find_adapter(v, depth + 1)
            if got is not None:
                return got
    return None


def webgpu_summary(env_opt: dict | None) -> dict:
    """C5·DEC-300: 어댑터 정보와 대체(소프트웨어) 어댑터 여부. 어댑터가 없으면 adapter=False.

    isFallbackAdapter가 True(예: SwiftShader)이거나 값이 없으면 하드웨어 GPU 실행 증거로 세지 않는다.
    """
    env = (env_opt or {}).get("value") if (env_opt or {}).get("available") else None
    ad = find_adapter(env)
    if ad is None:
        return {"envInfoAvailable": env is not None, "adapter": False, "isFallbackAdapter": None,
                "adapterInfo": None, "hardwareAdapter": False}
    info = ad.get("info") if isinstance(ad.get("info"), dict) else ad
    fb = ad.get("isFallbackAdapter")
    return {"envInfoAvailable": True, "adapter": True, "isFallbackAdapter": fb,
            "adapterInfo": {k: info.get(k) for k in ADAPTER_INFO_KEYS},
            "hardwareAdapter": fb is False}


def path_checks(summaries: list[dict], path: str) -> dict:
    """결과별 backend가 경로 기대값과 같은지(C5·DEC-302), 단계 표기가 맞는지(C8) 모은다. 실패 결과는 뺀다."""
    ok = [s for s in summaries if not s.get("error")]
    want = EXPECTED_BACKEND.get(path)
    mismatch = [s["file"] for s in ok if want is not None and s.get("backend") != want]
    stage = [stage_summary({"stages": s.get("stages")} if s.get("stages") is not None else {}, path) for s in ok]
    return {"expectedBackend": want, "backendMismatch": mismatch,
            "backendOk": (not mismatch) if ok else None,
            "stagesOk": all(x["ok"] is True for x in stage) if stage else None,
            "stagesMissing": sum(1 for x in stage if not x["available"]),
            "results": len(summaries), "failedResults": len(summaries) - len(ok)}


def fallback_scope(path: str, webgpu: dict, timeout_arg: int | None) -> dict:
    """DEC-316: fp32-webgpu가 대체 어댑터(isFallbackAdapter=true)로 돌면 11쪽 샘플 3구간만, 구간당 900초.

    그 밖의 경로·하드웨어 어댑터는 기본 180초(DEC-292)와 전체 입력. `--timeout-ms`를 주면 그 값을 쓴다.
    """
    fallback = path == "fp32-webgpu" and webgpu.get("isFallbackAdapter") is True
    timeout = timeout_arg if timeout_arg is not None else (FALLBACK_TIMEOUT_MS if fallback else DEFAULT_TIMEOUT_MS)
    out = {"fallbackAdapterRun": fallback, "timeoutMs": timeout,
           "timeoutRule": "cli" if timeout_arg is not None else ("DEC-316" if fallback else "DEC-292")}
    if fallback:
        out.update({"docs": list(FALLBACK_DOCS), "skipRange": True, "skipK3": True,
                    "performanceMeaningful": False,
                    "note": "SwiftShader 대체 어댑터: 연산 결과·품질 증거만, GPU 성능 주장 0(DEC-300·316)"})
    return out


def runtime_summary(summaries: list[dict], results_dir: Path | None = None) -> dict | None:
    """실제 서버에서 쓴 ORT 실행 설정(스레드·SIMD·실행 제공자·어댑터)을 첫 성공 결과의 settings.ort에서 옮긴다."""
    for s in summaries:
        if s.get("error") or results_dir is None:
            continue
        f = results_dir / s["file"]
        if not f.is_file():
            continue
        st = json.loads(f.read_text(encoding="utf-8")).get("settings") or {}
        ort = st.get("ort") if isinstance(st.get("ort"), dict) else None
        if ort is None:
            return {"crossOriginIsolated": st.get("crossOriginIsolated"), "ort": None}
        return {"crossOriginIsolated": st.get("crossOriginIsolated"),
                "ort": {k: ort.get(k) for k in ("version", "build", "executionProviders", "numThreads", "simd",
                                                 "proxy", "webgpuSessionError", "adapter")}}
    return None


def path_info(result: dict | None) -> dict:
    """결과의 경로 구분 필드(최상위 우선, 없으면 settings 안). 값이 없으면 None."""
    r = result or {}
    st = r.get("settings") if isinstance(r.get("settings"), dict) else {}
    return {k: r.get(k, st.get(k)) for k in ("path", "model", "modelSha256", "backend")}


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
            "engine": result.get("engine"), "engineVersion": result.get("engineVersion"),
            **path_info(result),
            # 추론 출력 해시(C5)는 모델 단계의 `outputSha256`(있으면)만 옮긴다. 본문·세부 필드는 옮기지 않는다
            "stages": [{"name": x.get("name"), "kind": x.get("kind"), "ms": x.get("ms"),
                        **({"outputSha256": x["outputSha256"]} if x.get("outputSha256") else {})}
                       for x in result.get("stages") or [] if isinstance(x, dict)] or None,
            # DEC-311: 페이지는 추론 출력 해시를 결과 `inference`에 둔다(회별 해시·본문은 옮기지 않음)
            "inference": ({k: result["inference"].get(k) for k in ("runs", "outputSha256", "outputDims")}
                          if isinstance(result.get("inference"), dict) else None)}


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

JS_CONVERT = """async ({url, start, end, docId, timeoutMs, includeRaw}) => {
  const t0 = performance.now();
  const timeout = new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), timeoutMs));
  // includeRaw는 --save-raw일 때만 키를 넣는다(끄면 T37과 같은 인자)
  const arg = includeRaw ? {url, start, end, docId, includeRaw: true} : {url, start, end, docId};
  try {
    const r = await Promise.race([window.flowBench.convert(arg), timeout]);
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


def classify_download(path: str, opt: dict) -> tuple[str, str | None]:
    """`downloadModel` 선택 호출 결과 → (pathStatus, 이유). ready만 변환을 돌린다."""
    if path == "nomodel":
        return "ready", None
    if not opt.get("available"):
        return "not_available", "flowBench.downloadModel 없음"
    if opt.get("error"):
        return "failed", opt["error"]
    v = opt.get("value") if isinstance(opt.get("value"), dict) else {}
    if v.get("ok") is True:
        return "ready", None
    code = v.get("code") or v.get("reason") or "download_failed"
    unsupported = {"webgpu_unavailable", "webgpu_unsupported", "unsupported", "no_adapter"}
    return ("unsupported" if code in unsupported else "failed"), code


class Bench:
    def __init__(self, base: str, label: str, timeout_ms: int, path: str = "nomodel",
                 chrome_args: tuple = (), headed: bool = False):
        self.base, self.label, self.timeout_ms = base, label, timeout_ms
        self.path, self.chrome_args, self.headed = path, tuple(chrome_args), headed
        self.net = NetworkLog()
        self.phase = "before_download"
        self.setups: list[dict] = []

    def __enter__(self):
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch(channel="chrome", headless=not self.headed,
                                                args=list(self.chrome_args))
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
        self.phase = "before_download"
        url = self.base + "/" if self.path == "nomodel" else f"{self.base}/?path={self.path}"
        self.page.goto(url, wait_until="load")
        self.page.wait_for_function("() => window.flowBench && typeof window.flowBench.convert === 'function'",
                                    timeout=60_000)
        self.isolated = self.page.evaluate("() => self.crossOriginIsolated === true")
        self.prepare_path()

    def prepare_path(self):
        """경로 고르기 → (버튼 전 모델 요청 관측) → 모델 내려받기. 결과는 self.setups에 쌓는다."""
        setup: dict = {"path": self.path, "envInfo": self.optional("envInfo")}
        setup["selectPath"] = self.optional("selectPath", {"path": self.path})
        setup["downloadInfo"] = self.optional("downloadInfo")
        try:  # 페이지가 스스로 모델을 받기 시작했는지 보려고 네트워크가 잠잠해질 때까지 기다린다
            self.page.wait_for_load_state("networkidle", timeout=5_000)
        except Exception:  # noqa: BLE001 - 잠잠해지지 않아도 관측값은 그대로 남긴다
            setup["networkIdleTimeout"] = True
        if self.path != "nomodel":
            self.phase = "download"
            t0 = time.perf_counter()
            dl = self.optional("downloadModel", {"path": self.path})
            setup["downloadModel"] = dl
            setup["downloadMs"] = round((time.perf_counter() - t0) * 1000, 1)
        status, reason = classify_download(self.path, setup.get("downloadModel", {}))
        setup.update({"pathStatus": status, "reason": reason})
        self.phase = "convert"
        self.ready = status == "ready"
        self.setups.append(setup)

    def _record(self, req, failed):
        try:
            resp = req.response()
            sizes = req.sizes() if resp else None
            status, headers = (resp.status, resp.headers) if resp else (None, None)
        except Exception as e:  # noqa: BLE001 - 기록 실패는 실패로 남긴다
            sizes, status, headers, failed = None, None, None, failed or f"record_error: {e}"
        self._seq = getattr(self, "_seq", 0) + 1
        self.net.add_playwright(f"pw{self._seq}", req.url, status, headers, sizes, failed,
                                method=getattr(req, "method", None), phase=self.phase)

    def __exit__(self, *exc):
        try:
            self.context.close()
            self.browser.close()
        finally:
            self._pw.stop()

    def optional(self, name: str, arg=None):
        return self.page.evaluate(JS_OPTIONAL, {"name": name, "arg": arg})

    def convert(self, url_path: str, start: int, end: int, doc_id: str,
                include_raw: bool = False) -> tuple[dict | None, dict]:
        r = self.page.evaluate(JS_CONVERT, {"url": url_path, "start": start, "end": end, "docId": doc_id,
                                            "timeoutMs": self.timeout_ms, "includeRaw": bool(include_raw)})
        return (r.get("result") if r.get("ok") else None), r


def url_for(pdf: Path) -> str:
    rel = Path(pdf).resolve().relative_to((ROOT / "samples").resolve())
    return "/samples/" + rel.as_posix()


RAW_KEY = "rawDocument"  # T52 페이지 계약: convert({..., includeRaw: true}) → 결과[RAW_KEY] = 문자열 | null
RAW_DIR = "raw"


def split_raw(result: dict | None) -> str | None:
    """결과에서 엔진 원본 JSON 문자열을 떼어 낸다(결과 파일·블록 해시가 --save-raw 없는 실행과 같도록).

    문자열이 아니면(null·없음) None. 결과 dict는 제자리에서 바뀐다.
    """
    if not isinstance(result, dict):
        return None
    raw = result.pop(RAW_KEY, None)
    return raw if isinstance(raw, str) else None


def raw_summary(name: str, raw: str | None, requested: list[int]) -> dict:
    """증거용 원본 요약: SHA-256(UTF-8 바이트)·바이트·항목 수만(본문 0)."""
    row = {"file": name, "rawFile": f"{RAW_DIR}/{name}", "requestedRange": requested, "present": raw is not None}
    if raw is None:
        return row
    data = raw.encode("utf-8")
    row.update({"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    try:
        doc = json.loads(raw)
        row["counts"] = {k: len(doc.get(k) or []) for k in ("texts", "pictures", "groups", "tables")}
        row["pages"] = sorted(int(p.get("page_no")) for p in (doc.get("pages") or {}).values()
                              if isinstance(p, dict) and str(p.get("page_no", "")).isdigit())
    except (ValueError, AttributeError, TypeError) as e:  # 원본이 JSON이 아니면 그대로 기록만
        row["parseError"] = str(e)[:200]
    return row


def compare_raw(prev: dict, cur: dict) -> dict | None:
    """두 manifest의 rawFiles 해시 비교(기록용, 재현 판정(diff)에는 넣지 않는다). 한쪽이라도 없으면 None."""
    p = {r["file"]: r.get("sha256") for r in prev.get("rawFiles") or []}
    c = {r["file"]: r.get("sha256") for r in cur.get("rawFiles") or []}
    if not p or not c:
        return None
    diff = sorted(f for f in set(p) | set(c) if p.get(f) != c.get(f))
    return {"compared": len(set(p) | set(c)), "different": diff, "same": not diff}


def run_quality(bench: Bench, out_dir: Path, docs=None, save_raw: bool = False,
                raw_rows: list | None = None) -> list[dict]:
    summaries = []
    if save_raw:
        (out_dir / RAW_DIR).mkdir(parents=True, exist_ok=True)
    for item in score.load_inputs(docs):
        t0 = time.perf_counter()
        res, raw = bench.convert(url_for(item["pdf"]), item["requestStart"], item["requestEnd"], item["docId"],
                                 include_raw=save_raw)
        if res is None:
            res = failure_result(bench.label, item, raw.get("code") or "error",
                                 round((time.perf_counter() - t0) * 1000, 1))
        raw_text = split_raw(res)
        res["requestedRange"] = [item["requestStart"], item["requestEnd"]]
        name = score.result_name(item["docId"], item["start"], item["end"])
        (out_dir / name).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        if save_raw:
            if raw_text is not None:  # 페이지가 준 문자열을 바이트 그대로(UTF-8) 쓴다: dump_raw.py와 같은 해시
                (out_dir / RAW_DIR / name).write_bytes(raw_text.encode("utf-8"))
            if raw_rows is not None:
                raw_rows.append(raw_summary(name, raw_text, res["requestedRange"]))
        summaries.append(evidence_summary(name, res))
        print(f"{name}: blocks={len(res.get('blocks', []))} processed={res.get('processedPages')} "
              f"error={res.get('error')}", flush=True)
    return summaries


def run_range_order(bench: Bench) -> dict:
    bench.new_page()  # 빈 캐시(새 컨텍스트). 모델 경로는 새 컨텍스트에서 모델을 다시 받는다
    if not bench.ready:
        return {"skipped": bench.setups[-1].get("pathStatus"), "reason": bench.setups[-1].get("reason")}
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
    ap = argparse.ArgumentParser(description="T36·T37 bench runner (system Chrome)")
    ap.add_argument("--path", choices=PATHS, default="nomodel",
                    help="nomodel(T36) / int8-cpu(Heron INT8, ORT Web WASM) / fp32-webgpu(Heron FP32, WebGPU)")
    ap.add_argument("--label", default=None, help="결과 폴더 이름(bench/r3/out/<label>), 기본은 경로별 이름")
    ap.add_argument("--evidence-task", default="T37", help="증거 폴더 docs/evidence/<작업>/<label>/ (T36 재현은 T36)")
    ap.add_argument("--chrome-arg", action="append", default=[],
                    help="Chrome 실행 인자 추가(여러 번). fp32-webgpu는 --enable-unsafe-webgpu가 기본으로 붙는다")
    ap.add_argument("--headed", action="store_true", help="헤드리스 끄기(WebGPU가 헤드리스에서 안 될 때)")
    ap.add_argument("--port", type=int, default=serve.DEFAULT_PORT)
    ap.add_argument("--docs", default="")
    ap.add_argument("--timeout-ms", type=int, default=None,
                    help="구간당 변환 시간 상한(ms). 기본 180000, fp32-webgpu 대체 어댑터는 900000(DEC-316)")
    ap.add_argument("--skip-k3", action="store_true")
    ap.add_argument("--skip-range", action="store_true")
    ap.add_argument("--no-isolation", action="store_true")
    ap.add_argument("--check-against", type=Path)
    ap.add_argument("--save-raw", action="store_true",
                    help="T52: 품질 변환마다 엔진 원본 DoclingDocument를 out/<label>/raw/에 저장(증거에는 해시·건수만)")
    args = ap.parse_args(argv)
    args.label = args.label or DEFAULT_LABELS[args.path]
    chrome_args = tuple(PATH_CHROME_ARGS.get(args.path, ())) + tuple(args.chrome_arg)
    if not (HERE / "web" / "index.html").is_file():
        print("bench/r3/web/index.html 없음: 벤치 페이지가 아직 없다", file=sys.stderr)
        return 2
    if not port_free(args.port):
        print(f"포트 {args.port} 사용 중: 기존 서버를 끄지 않는다", file=sys.stderr)
        return 2
    out_dir = HERE / "out" / args.label
    evidence = ROOT / "docs" / "evidence" / args.evidence_task / args.label
    # 비교 기준은 출력 폴더를 지우기 전에 읽는다(같은 폴더의 manifest를 넘겨도 된다)
    prev = json.loads(args.check_against.read_text(encoding="utf-8")) if args.check_against else None
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    evidence.mkdir(parents=True, exist_ok=True)
    extra = Path(tempfile.mkdtemp(prefix="t36-extra-"))
    # 모델 파일은 같은 출처 `/models/` → bench/r3/models/(Git 제외). serve.py 단독 실행에는 없다
    mounts = [(MODEL_PREFIX, MODELS_DIR)] + serve.default_mounts(extra)
    srv = serve.ThreadingHTTPServer(("127.0.0.1", args.port),
                                    serve.make_handler(mounts, not args.no_isolation, True))
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{args.port}"
    hashes_before = score.protected_hashes()
    manifest: dict = {"label": args.label, "base": base, "path": args.path, "chromeArgs": list(chrome_args),
                      "headed": args.headed, "modelFiles": model_files(), "saveRaw": args.save_raw}
    try:
        with Bench(base, args.label, args.timeout_ms or DEFAULT_TIMEOUT_MS, args.path, chrome_args,
                   args.headed) as bench:
            manifest["crossOriginIsolated"] = bench.isolated
            first = bench.setups[0]
            scope = fallback_scope(args.path, webgpu_summary(first.get("envInfo")), args.timeout_ms)
            manifest["runScope"] = scope
            bench.timeout_ms = scope["timeoutMs"]
            docs = [d for d in args.docs.split(",") if d] or None
            if scope["fallbackAdapterRun"]:  # DEC-316: 11쪽 샘플 3구간만
                docs, args.skip_range, args.skip_k3 = scope["docs"], True, True
                print(f"대체 어댑터 실행(DEC-316): {scope['docs']} 3구간만, 구간당 {scope['timeoutMs']} ms", flush=True)
            manifest["downloadInfo"] = first["downloadInfo"]
            manifest["pathSetup"] = first
            manifest["pathStatus"] = first["pathStatus"]
            manifest["userAgent"] = bench.page.evaluate("() => navigator.userAgent")
            if bench.ready:
                raw_rows: list = []
                manifest["results"] = run_quality(bench, out_dir, docs, args.save_raw, raw_rows)
                if args.save_raw:
                    manifest["rawFiles"] = raw_rows
                manifest["runtime"] = runtime_summary(manifest["results"], out_dir)
            else:  # 미지원·실패 경로: 변환하지 않고 이유만 남긴다(C5 "미지원")
                manifest["results"] = []
                print(f"경로 {args.path}: {first['pathStatus']} ({first['reason']}) — 변환 안 함", flush=True)
            manifest["network"] = summarize_network(bench.net.entries, base, PATH_LIMITS[args.path])
            manifest["network"]["modelBytes"] = model_bytes(bench.net.entries)
            manifest["network"]["beforeDownload"] = check_auto_download(bench.net.entries, base)
            if bench.ready and not args.skip_range:
                manifest["rangeOrder"] = run_range_order(bench)
            if bench.ready and not args.skip_k3:
                manifest["k3"] = run_k3(bench, extra)
            manifest["pathChecks"] = path_checks(manifest["results"], args.path)
            manifest["webgpu"] = webgpu_summary(first.get("envInfo"))
            manifest["pathSetups"] = bench.setups
            manifest["autoModelDownloadAnyContext"] = check_auto_download(bench.net.entries, base)["autoModelDownload"]
    finally:
        srv.shutdown()
        srv.server_close()
        shutil.rmtree(extra, ignore_errors=True)
    manifest["protectedHashesUnchanged"] = hashes_before == score.protected_hashes()
    text = json.dumps(manifest, ensure_ascii=False, indent=1)
    (out_dir / "manifest.json").write_text(text, encoding="utf-8")
    (evidence / time.strftime("manifest-%Y%m%d-%H%M%S.json")).write_text(text, encoding="utf-8")
    print(f"manifest: {out_dir / 'manifest.json'}  path={args.path} status={manifest['pathStatus']} "
          f"network extraBytes={manifest['network']['extraBytes']} (limit {PATH_LIMITS[args.path]})")
    if manifest["pathStatus"] != "ready":  # 변환 0이면 재현 비교도 하지 않는다(빈 결과끼리 같다고 세지 않음)
        return 3
    if prev is not None:
        if not prev.get("results"):
            print("reproducible: False (비교 기준 manifest에 결과 없음)")
            return 1
        diff = compare_manifests(prev, manifest)
        if args.path != "nomodel" and prev.get("modelFiles", []) != manifest["modelFiles"]:  # C7: 다른 모델 파일로 같은 출력이면 재현이 아님
            diff.append("modelFiles")
        if args.path != "nomodel":  # C7: 추론 출력 해시(DEC-311)도 2회 같아야 한다
            pi = {r["file"]: (r.get("inference") or {}).get("outputSha256") for r in prev["results"]}
            ci = {r["file"]: (r.get("inference") or {}).get("outputSha256") for r in manifest["results"]}
            diff += sorted(f"inference:{f}" for f in set(pi) | set(ci) if pi.get(f) != ci.get(f))
        raw_cmp = compare_raw(prev, manifest)
        if raw_cmp is not None:  # 기록만(재현 판정은 블록·그림·모델·추론 해시)
            print("raw hashes same:", raw_cmp["same"], raw_cmp["different"])
        print("reproducible:", not diff, diff)
        return 1 if diff else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
