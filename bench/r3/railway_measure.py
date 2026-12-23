"""T38 Railway 경로 데스크톱 측정과 C6a 표본 대조 (운영 앱 제품 코드 변경 0, T28 방식).

하위 명령(저장소 루트, 한 번에 한 프로세스만):
  run     Playwright + 시스템 Chrome으로 운영 앱을 화면 그대로 조작해 회차마다 잰다.
          회차 = 새 브라우저 컨텍스트 → 로그인 → 바이트만 다른 샘플 사본 업로드(새 documentId, 서버 캐시 없음)
          → 첫 구간(1–5) 첫 문단 표시 → '다음 구간'(6–10) 첫 문단 표시. 업로드 1·변환 2.
          `--state ready|after-wake`. after-wake는 `--idle-wait-min`(기본 35분) 동안 요청 0으로 기다려 서비스가 잠든 뒤
          /api/health로 깨우고 바로 잰다. `--cache-hit`이면 회차 끝에 같은 문서 1–5를 다시 요청해(업로드·변환 0) 캐시 적중
          응답 시간을 따로 남긴다.
  c6a     DEC-274 표본 대조: 원본 `samples/sample-11p.pdf`(같은 documentId)를 올려 1–5·6–10·11 구간을 요청하고 블록·그림
          해시를 T36 로컬 서버 기준선과 비교한다(업로드 1·변환 최대 3). `--measured-raw`이면 run 원자료의 1–5·6–10 해시를
          쓰고 11만 요청한다. 다르면 exit 4(멈춤·보고, DEC-274 재결정).
  ledger  호출 수 장부 보기, 맥·iPhone처럼 이 스크립트 밖에서 쓴 호출을 손으로 더하기(`--add-upload` 등).
  usage   Railway 사용량 화면 값(달러)을 측정 시작·끝에 기록(C7).
  copies  iPhone·Safari 수동 측정용 바이트만 다른 사본(serve.py `--extra`로 iPhone에 내려받게 한다).
  import  iPhone Safari 북마클릿(MEASURE.md §5.3, DEC-368·369) 결과 JSON 반복 하나를 허용 키 검사 뒤 원자료에 덧붙인다
          (벤치 페이지 붙여넣기 양식의 예비 경로, 같은 `records_from_import`). `--basis inspector-console`은 이력용.

호출 수 상한(DEC-331, 모든 환경 합계): 실제 변환 100 · 업로드 50 · 깨우기 25. C6a(DEC-350 별도 승인)는 업로드 1 · 변환 3을
측정 몫과 **따로** 센다(장부 `usedC6a`, C6a의 깨우기는 측정 몫 25 안에서 셈 — 총 상한 변환 103·업로드 51·깨우기 25).
요청을 보내기 **전에** 장부에 예약하고 상한을 넘으면 보내지 않고 멈춘다(exit 5). 캐시 적중으로 확인된 변환은 예약을 돌려준다.
장부: docs/evidence/T38/railway/ledger.json.
마지막 요청 뒤 `AWAKE_WINDOW_S`(10분) 안이면 서버가 깨어 있다고 보고 깨우기 예약을 하지 않는다.

비밀번호는 `~/.flowreader_pw`(HANDOFF 방식)에서만 읽고 `Secret`으로 감싼다. 증거·로그·출력·기본값에 넣지 않는다.
배포 주소는 `--base-url` 또는 환경 변수 `FLOWREADER_BASE_URL`(기본값 없음). 주소가 127.0.0.1·localhost면 리허설로 보고
장부·원자료를 `docs/evidence/T38/rehearsal/`에 따로 쓴다(실측 원자료·장부와 섞지 않음). 리허설에서는 로컬 서버가 잠들지
않고 장부도 비어 있으므로 '깨운 직후'·'준비됨' 조건을 검사만 하고 멈추지 않는다(조건 불일치를 출력하고, 기록의
serverState는 요청 값이 아니라 관측 값: health가 깨움이면 after-wake, 아니면 ready).

원자료: docs/evidence/T38/raw/<envId>.jsonl (serve.validate_result로 검사한 허용 키만). 블록 원문·파일명·PDF 바이트 0.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import serve  # noqa: E402
from server_baseline import blocks_sha256, document_id  # noqa: E402

SAMPLE = ROOT / "samples" / "sample-11p.pdf"
SAMPLE_DOC = "sample-11p"
EVID = ROOT / "docs" / "evidence" / "T38"
PW_FILE = Path.home() / ".flowreader_pw"
CAPS = {"convert": 100, "upload": 50, "wake": 25}  # DEC-331(사용자 승인 2026-12-17), 모든 환경 합계
CAPS_C6A = {"convert": 3, "upload": 1, "wake": 0}  # DEC-350(사용자 승인 2026-12-17), 측정 몫과 따로. 깨우기는 측정 몫에서
POOLS = ("measure", "c6a")
AWAKE_WINDOW_S = 600  # 마지막 요청 뒤 이 시간 안이면 깨어 있다고 본다(잠들기까지 약 30분, 여유 20분)
AFTER_WAKE_S = 3.0  # /api/health가 이보다 오래 걸리거나 재시도했으면 '깨움'으로 본다(T28과 같은 기준)
WAKE_TIMEOUT_S = 600
WAKE_RETRY_S = 5
REQUEST_TIMEOUT_MS = 330_000  # T25 요청 상한(Railway 엣지 5분)
IDLE_WAIT_MIN = 35.0
FIRST_SEG, NEXT_SEG, LAST_SEG = (1, 5), (6, 10), (11, 15)
C6A_FILES = {(1, 5): "sample-11p__1-5.json", (6, 10): "sample-11p__6-10.json", (11, 11): "sample-11p__11-11.json"}
BODY_PARA_JS = """(p) => [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id][data-kind="paragraph"]')]
    .some(e => Number(e.dataset.page) >= p[0] && Number(e.dataset.page) <= p[1] && e.getBoundingClientRect().height > 0)"""
CHROME_JS = "document.querySelector('[data-testid=app-root]')?.dataset.chrome"
MASK = "<redacted>"


class BudgetExceeded(RuntimeError):
    pass


class Secret:
    """비밀번호 감싸개(e2e_deployed/conftest.py와 같은 방식). repr·str·format이 값을 드러내지 않는다."""

    __slots__ = ("_value",)

    def __init__(self, value: str):
        self._value = value

    def reveal(self) -> str:
        return self._value

    def found_in(self, text: str) -> bool:
        return bool(self._value) and self._value in (text or "")

    def __bool__(self):
        return bool(self._value)

    def __repr__(self):
        return MASK

    __str__ = __repr__

    def __format__(self, spec):
        return MASK

    def __reduce__(self):
        raise TypeError("Secret is not serializable")


def read_password(path: Path = PW_FILE) -> Secret:
    """~/.flowreader_pw만 읽는다. 끝 줄바꿈만 떼고 값은 출력하지 않는다."""
    if not path.is_file():
        raise SystemExit(f"password file not found: {path} (HANDOFF '이 기기에만 있던 것' 절의 명령으로 만든다)")
    value = path.read_text(encoding="utf-8").rstrip("\r\n")
    if not value:
        raise SystemExit(f"password file is empty: {path}")
    return Secret(value)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def is_loopback(base_url: str) -> bool:
    host = urllib.parse.urlsplit(base_url).hostname or ""
    return host in ("127.0.0.1", "localhost", "::1")


def dirs_for(base_url: str) -> tuple[Path, Path]:
    """(원자료 폴더, 장부 파일). 로컬 주소면 리허설 폴더."""
    if is_loopback(base_url):
        return EVID / "rehearsal" / "raw", EVID / "rehearsal" / "ledger.json"
    return EVID / "raw", EVID / "railway" / "ledger.json"


# ---------- 호출 수 장부 (C7, DEC-331) ----------

class Ledger:
    """예약 → 요청 → (캐시 적중이면) 반환. 파일은 바뀔 때마다 바로 쓴다(중간에 죽어도 예약은 남음 = 보수적).

    몫(pool) 두 개를 따로 센다(DEC-350): `measure`(측정, `caps`/`used`, DEC-331) · `c6a`(C6a 표본 대조, `capsC6a`/`usedC6a`).
    각 몫은 자기 상한하고만 대조한다(측정 몫을 다 써도 C6a 몫은 남고, 그 반대도 같다)."""

    def __init__(self, path: Path, caps: dict | None = None, caps_c6a: dict | None = None):
        self.path = Path(path)
        self.caps = dict(caps or CAPS)
        self.caps_c6a = dict(caps_c6a or CAPS_C6A)
        if self.path.is_file():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        else:
            self.data = {"caps": self.caps, "used": {k: 0 for k in self.caps}, "entries": [], "usage": [],
                         "lastRequestAt": None, "lastWakeAt": None, "lastConversionAt": None}
        self.data["caps"] = self.caps  # 상한은 코드 상수(DEC-331·350)만 쓴다
        self.data["capsC6a"] = self.caps_c6a
        self.data.setdefault("usedC6a", {k: 0 for k in self.caps_c6a})

    def _pool(self, pool: str) -> tuple[dict, dict]:
        if pool == "measure":
            return self.caps, self.data["used"]
        if pool == "c6a":
            return self.caps_c6a, self.data["usedC6a"]
        raise ValueError(f"unknown pool: {pool}")

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, self.path)

    def remaining(self, kind: str, pool: str = "measure") -> int:
        caps, used = self._pool(pool)
        return caps[kind] - used[kind]

    def reserve(self, env: str, note: str, pool: str = "measure", **kinds: int) -> None:
        """그 몫의 모든 종류가 상한 안일 때만 한꺼번에 더한다. 하나라도 넘으면 아무것도 더하지 않고 BudgetExceeded."""
        caps, used = self._pool(pool)
        over = {k: n for k, n in kinds.items() if n and used[k] + n > caps[k]}
        if over:
            dec = "DEC-350" if pool == "c6a" else "DEC-331"
            raise BudgetExceeded(f"{dec} {pool} cap reached: {over} (used={used}, caps={caps})")
        for k, n in kinds.items():
            if n:
                used[k] += n
        self.data["entries"].append({"at": now_iso(), "env": env, "note": note, "pool": pool,
                                     "delta": {k: n for k, n in kinds.items() if n}})
        self.save()

    def release(self, env: str, note: str, pool: str = "measure", **kinds: int) -> None:
        _, used = self._pool(pool)
        for k, n in kinds.items():
            if n:
                used[k] = max(0, used[k] - n)
        self.data["entries"].append({"at": now_iso(), "env": env, "note": note, "pool": pool,
                                     "delta": {k: -n for k, n in kinds.items() if n}})
        self.save()

    def summary(self) -> dict:
        """C7 대조용: 몫별 사용·상한·남은 수."""
        out = {}
        for pool in POOLS:
            caps, used = self._pool(pool)
            out[pool] = {"used": dict(used), "caps": dict(caps), "remaining": {k: caps[k] - used[k] for k in caps}}
        return out

    def touch(self, wake: bool = False, conversion: bool = False) -> None:
        t = time.time()
        self.data["lastRequestAt"] = t
        if wake:
            self.data["lastWakeAt"] = t
        if conversion:
            self.data["lastConversionAt"] = t
        self.save()

    def warm(self, now: float | None = None) -> bool:
        """'준비됨' 조건: 최근 요청이 있었고(깨어 있음), 마지막 깨움 뒤 실제 변환이 한 번 이상 있었음(변환기 초기화 끝)."""
        conv, wake = self.data.get("lastConversionAt"), self.data.get("lastWakeAt")
        return self.recently_awake(now) and conv is not None and (wake is None or conv > wake)

    def recently_awake(self, now: float | None = None) -> bool:
        last = self.data.get("lastRequestAt")
        return last is not None and (now or time.time()) - last < AWAKE_WINDOW_S

    def add_usage(self, phase: str, usd: float) -> None:
        self.data["usage"].append({"at": now_iso(), "phase": phase, "usd": usd})
        self.save()


# ---------- 순수 도구 ----------

def unique_copy(dir_path: Path, token: str) -> Path:
    """샘플 끝에 PDF 주석 한 줄을 붙인 사본(쪽·본문 동일, 바이트만 달라 documentId가 바뀜 → 서버 캐시 회피).
    T28 `unique_copy`와 같은 방법. 파일 이름은 원본과 같게 둔다(원자료에는 쓰지 않음). samples 변경 0."""
    d = Path(dir_path) / token
    d.mkdir(parents=True, exist_ok=True)
    p = d / SAMPLE.name
    p.write_bytes(SAMPLE.read_bytes() + f"\n% t38 {token} {time.time_ns()}\n".encode())
    return p


def normalize_doc_id(blocks: list[dict], copy_id: str, original_id: str) -> list[dict]:
    """사본 documentId가 들어간 blockId·figureBlockId·captionBlockId를 원본 ID로 바꾼 사본(그 밖 값은 그대로).
    blockId = f"{documentId}:p{page}:b{n}"(backend/app/segments.py)이므로 접두사만 바꾸면 원본 업로드와 같은 블록이 된다."""
    out = []
    pre = copy_id + ":"
    for b in blocks:
        nb = dict(b)
        for k in ("blockId", "figureBlockId", "captionBlockId"):
            v = nb.get(k)
            if isinstance(v, str) and v.startswith(pre):
                nb[k] = original_id + ":" + v[len(pre):]
        out.append(nb)
    return out


def seg_error(body: dict | None) -> str | None:
    """구간 응답 → 오류 코드(허용 형식만). 성공이면 None."""
    if body is None:
        return "segment_response_missing"
    if body.get("status") == "done":
        return None
    code = str((body.get("error") or {}).get("code") or "segment_failed")
    return code if serve._CODE.fullmatch(code) else "segment_failed"


def counts_of(blocks: list[dict]) -> dict:
    kinds = [b.get("kind") for b in blocks]
    return {"blocks": len(blocks), "paragraphs": kinds.count("paragraph"), "figures": kinds.count("figure"),
            "captions": kinds.count("caption")}


def latest_baseline(explicit: Path | None = None) -> Path | None:
    """T36 로컬 서버 기준선 manifest(호출 때 읽는다, C-13). 없으면 None."""
    if explicit is not None:
        return explicit if explicit.is_file() else None
    cands = sorted((ROOT / "docs" / "evidence" / "T36" / "server-baseline").glob("manifest-*.json"))
    if cands:
        return cands[-1]
    fallback = HERE / "out" / "server-docling" / "manifest.json"
    return fallback if fallback.is_file() else None


def compare_c6a(measured: dict, baseline: dict) -> dict:
    """measured: {결과 파일 이름: {"blocksSha256", "assets": [sha...] | None, "documentId"}} ↔ 기준선 manifest.
    assets가 None이면 그림 해시는 비교하지 않았다고 적는다. 전부 같을 때만 same=True."""
    base = {r["file"]: r for r in baseline.get("results", [])}
    rows, same = [], True
    for name in sorted(measured):
        m, b = measured[name], base.get(name)
        if b is None:
            rows.append({"file": name, "status": "no_baseline"})
            same = False
            continue
        blocks_eq = m["blocksSha256"] == b["blocksSha256"]
        assets_eq = None if m.get("assets") is None else sorted(m["assets"]) == sorted(a["sha256"] for a in b["assets"])
        doc_eq = m.get("documentId") in (None, b["documentId"])
        ok = blocks_eq and assets_eq is not False and doc_eq
        same = same and ok
        rows.append({"file": name, "status": "same" if ok else "different", "blocksEqual": blocks_eq,
                     "assetsEqual": assets_eq, "documentIdEqual": doc_eq, "railwayBlocksSha256": m["blocksSha256"],
                     "baselineBlocksSha256": b["blocksSha256"]})
    return {"same": same and bool(rows), "rows": rows, "baselineEngineVersion": baseline.get("engineVersion")}


def measured_from_raw(raw_dir: Path, original_id: str) -> dict:
    """run 원자료(railway, sample-11p, 캐시 미적중, ok)의 1–5·6–10 blocksSha256. 구간마다 값이 하나여야 한다."""
    vals: dict[tuple, set] = {}
    for path in sorted(Path(raw_dir).glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = serve.validate_result(json.loads(line))
            if r["path"] == "railway" and r["doc"] == SAMPLE_DOC and r["ok"] and r.get("blocksSha256") \
                    and r.get("cacheHit") is False and r["metric"] in ("first", "next"):
                vals.setdefault((r["start"], r["end"]), set()).add(r["blocksSha256"])
    out = {}
    for seg in (FIRST_SEG, NEXT_SEG):
        hs = vals.get(seg, set())
        if len(hs) == 1:
            out[C6A_FILES[seg]] = {"blocksSha256": next(iter(hs)), "assets": None, "documentId": original_id}
        elif len(hs) > 1:  # 회차마다 다르면 그것 자체가 차이다
            out[C6A_FILES[seg]] = {"blocksSha256": "inconsistent:" + ",".join(sorted(hs)), "assets": None,
                                   "documentId": original_id}
    return out


def git_commit() -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "0000000"


# ---------- 네트워크 ----------

def probe_health(base_url: str, ledger: Ledger, env: str, timeout_s: float = WAKE_TIMEOUT_S) -> dict:
    """/api/health가 200일 때까지. 깨어 있다고 볼 근거가 없으면 깨우기 1을 먼저 예약하고, 깨움이 아니었으면 돌려준다."""
    import httpx

    reserved = False
    if not ledger.recently_awake():
        ledger.reserve(env, "health probe (possible wake)", wake=1)
        reserved = True
    t0, attempts, last, body, nbytes = time.perf_counter(), 0, None, None, 0
    while time.perf_counter() - t0 < timeout_s:
        attempts += 1
        try:
            r = httpx.get(f"{base_url}/api/health", timeout=60)
            last = r.status_code
            nbytes += len(r.content)  # 응답 본문 바이트(전송량, 머리글 제외)
            if r.status_code == 200:
                body = r.json()
                break
        except httpx.HTTPError as e:
            last = type(e).__name__
        time.sleep(WAKE_RETRY_S)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    woke = ms >= AFTER_WAKE_S * 1000 or attempts > 1
    ledger.touch(wake=woke)
    if reserved and not woke:
        ledger.release(env, "health probe: server was already awake", wake=1)
    if body is None:
        raise RuntimeError(f"/api/health not 200 within {timeout_s}s (last: {last})")
    return {"ms": ms, "attempts": attempts, "woke": woke, "parserVersion": body.get("parserVersion"), "bytes": nbytes}


class RepFailed(RuntimeError):
    def __init__(self, code: str, total_bytes: int | None = None):
        super().__init__(code)
        self.code = code
        self.total_bytes = total_bytes  # 실패 전까지 받은 바이트(전송량 기록용)


def base_record(args, chrome_version: str | None, commit: str, parser_version: str | None) -> dict:
    return {
        "schema": serve.SCHEMA_VERSION, "runId": args.run_id,
        "env": {"envId": args.env, "device": args.device, "os": args.os_label, "browser": "Chrome",
                "browserVersion": chrome_version, "displayMode": "browser", "servedFrom": "railway",
                "connection": args.connection, "tunnel": False, "powerSaveOff": args.power_save_off},
        "build": {"commit": commit, "engineVersion": parser_version or "unknown", "parserVersion": parser_version},
        "path": "railway", "backend": "server", "doc": SAMPLE_DOC,
    }


def run_rep(browser, args, ledger: Ledger, password: Secret, rep: int, state: str, probe: dict, tmp: Path,
            original_id: str) -> list[dict]:
    """회차 하나 → 기록 목록(아직 검사 전). 실패하면 ok=false 기록 하나와 RepFailed."""
    base = args.base_url
    ledger.reserve(args.env, f"rep {rep} {state}: upload 1 + convert 2", upload=1, convert=2)
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    seg_resp: dict[tuple, dict] = {}
    sizes = {"total": 0}

    def on_response(resp):
        try:
            if resp.request.method == "POST" and resp.url.endswith("/segments") and resp.status == 200:
                body = resp.json()
                seg_resp[(body["startPage"], body["endPage"])] = body
        except Exception:  # noqa: BLE001  (응답 본문을 못 읽으면 그 구간은 미기록)
            pass

    def on_finished(req):
        try:
            s = req.sizes()
            sizes["total"] += int(s.get("responseBodySize", 0)) + int(s.get("responseHeadersSize", 0))
        except Exception:  # noqa: BLE001
            pass

    try:
        r = ctx.request.post(f"{base}/api/session", data={"password": password.reveal()})
        if r.status != 204:
            raise RepFailed("login_failed")
        pg = ctx.new_page()
        pg.set_default_timeout(60_000)
        pg.on("response", on_response)
        pg.on("requestfinished", on_finished)
        pg.goto(base + "/")
        pg.get_by_test_id("app-root").wait_for()
        copy = unique_copy(tmp, f"{args.run_id}-{rep}")
        copy_id = document_id(copy.read_bytes())
        t0 = time.perf_counter()
        with pg.expect_response(lambda x: x.url.endswith("/api/documents") and x.request.method == "POST",
                                timeout=REQUEST_TIMEOUT_MS) as up:
            pg.set_input_files('[data-testid="file-input"]', str(copy))
        if up.value.status != 201:
            raise RepFailed("upload_failed")
        pg.wait_for_function(BODY_PARA_JS, arg=list(FIRST_SEG), timeout=REQUEST_TIMEOUT_MS)
        first_ms = round((time.perf_counter() - t0) * 1000, 1)
        ledger.touch()
        # 몰입형으로 숨은 상단 바·독을 되돌린 뒤 '다음 구간'(T28 show_chrome과 같은 조작)
        if pg.evaluate(CHROME_JS) == "hidden":
            pg.get_by_test_id("dock-mini").click()
            pg.wait_for_function(f"({CHROME_JS}) !== 'hidden'")
        t1 = time.perf_counter()
        pg.get_by_test_id("next-segment").click()
        pg.wait_for_function(BODY_PARA_JS, arg=list(NEXT_SEG), timeout=REQUEST_TIMEOUT_MS)
        next_ms = round((time.perf_counter() - t1) * 1000, 1)
        ledger.touch(conversion=True)
        ev = pg.request.get(f"{base}/api/documents/{copy_id}/log").json()["events"]
        parses = [(e["start"], e["end"]) for e in ev if e["event"] == "parse"]
        pver = next((e.get("parserVersion") for e in ev if e["event"] == "parse"), probe.get("parserVersion"))
        recs = []
        for metric, seg, ms in (("first", FIRST_SEG, first_ms), ("next", NEXT_SEG, next_ms)):
            body = seg_resp.get(seg)
            hit = None if body is None else bool(body.get("cacheHit"))
            if hit:
                ledger.release(args.env, f"rep {rep} {seg}: cache hit, not a conversion", convert=1)
            blocks = normalize_doc_id(body["blocks"], copy_id, original_id) if body else None
            recs.append({"metric": metric, "start": seg[0], "end": seg[1], "ms": ms, "cacheHit": hit,
                         "ok": body is not None and body.get("status") == "done",
                         "error": seg_error(body),
                         "blocksSha256": blocks_sha256(blocks) if blocks is not None else None,
                         "counts": {**(counts_of(blocks) if blocks else {}), "uploads": 1 if metric == "first" else 0,
                                    "conversions": parses.count(seg), "segmentRequests": 1},
                         "parserVersion": pver})
        if args.cache_hit:
            t2 = time.perf_counter()
            body = pg.evaluate("""async ([id, s, e]) => { const r = await fetch(`/api/documents/${id}/segments`, {
                method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({startPage: s, endPage: e})});
                const j = await r.json(); return {status: r.status, cacheHit: j.cacheHit, n: (j.blocks || []).length}; }""",
                               [copy_id, *FIRST_SEG])
            recs.append({"metric": "first", "start": FIRST_SEG[0], "end": FIRST_SEG[1],
                         "ms": round((time.perf_counter() - t2) * 1000, 1), "cacheHit": bool(body.get("cacheHit")),
                         "ok": body.get("status") == 200, "error": None if body.get("status") == 200 else "cache_request_failed",
                         "basis": "api-response", "counts": {"uploads": 0, "conversions": 0, "segmentRequests": 1},
                         "parserVersion": pver})
            if not body.get("cacheHit"):  # 캐시 적중이 아니면 실제 변환이 하나 더 일어났다
                ledger.reserve(args.env, f"rep {rep}: cache-hit request was a conversion", convert=1)
            ledger.touch()
        for r in recs:
            r.setdefault("basis", "playwright-ui")
            r["bytes"] = {"total": sizes["total"]}
        return recs
    except RepFailed as e:
        raise RepFailed(e.code, sizes["total"]) from None
    except Exception as e:  # noqa: BLE001  (원인 이름만 남긴다. 메시지에 값이 섞일 수 있어 쓰지 않음)
        raise RepFailed("rep_" + type(e).__name__.lower()[:30], sizes["total"]) from None
    finally:
        ctx.close()


def cmd_run(args) -> int:
    from playwright.sync_api import sync_playwright

    raw_dir, ledger_path = dirs_for(args.base_url)
    ledger = Ledger(ledger_path)
    store = serve.ResultStore(raw_dir)
    password = read_password(args.password_file)
    commit = git_commit()
    original_id = document_id(SAMPLE.read_bytes())
    evidence_path = store.evidence_path(args.env)  # ResultStore가 저장 때 같은 값으로 채운다(C8)
    rehearsal = is_loopback(args.base_url)
    tmp = Path(tempfile.mkdtemp(prefix="t38-railway-"))
    seq = 0
    exit_code = 0
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=not args.headed)
            chrome_version = browser.version
            try:
                for rep in range(1, args.reps + 1):
                    if args.state == "after-wake":
                        wait_s = args.idle_wait_min * 60
                        print(f"rep {rep}: waiting {args.idle_wait_min} min with no requests (server sleep)", flush=True)
                        time.sleep(wait_s)
                        if ledger.recently_awake():  # 다른 프로세스가 그사이 요청했다
                            if state_mismatch(rehearsal, "server was used during the wait; not 'after-wake'"):
                                return 6
                    elif not ledger.warm():
                        if state_mismatch(rehearsal, "not 'ready': no recent request or no conversion since the last "
                                          "wake. Run after-wake reps first (they warm the converter), then ready reps "
                                          "within 10 minutes"):
                            return 6
                    probe = probe_health(args.base_url, ledger, args.env)
                    if args.state == "ready" and probe["woke"]:
                        if state_mismatch(rehearsal, f"rep {rep}: server was asleep (health {probe['ms']} ms); "
                                          "not 'ready'"):
                            return 6
                    if args.state == "after-wake" and not probe["woke"]:
                        if state_mismatch(rehearsal, f"rep {rep}: server was not asleep (health {probe['ms']} ms)"):
                            return 6
                    observed = "after-wake" if probe["woke"] else "ready"
                    # 실측은 위 검사로 요청 상태 == 관측 상태. 리허설은 관측 상태를 그대로 적는다(조건을 꾸며 적지 않음).
                    state = observed if rehearsal else args.state
                    head = base_record(args, chrome_version, commit, probe.get("parserVersion"))
                    wake_rec = {**head, "seq": seq, "at": now_iso(), "metric": "wake", "rep": rep,
                                "start": FIRST_SEG[0], "end": FIRST_SEG[1],
                                "ms": probe["ms"], "wakeAttempts": probe["attempts"], "ok": True,
                                "serverState": observed, "bytes": {"total": probe["bytes"]},
                                "basis": "api-response", "evidencePath": evidence_path}
                    store.add(wake_rec)
                    seq += 1
                    try:
                        recs = run_rep(browser, args, ledger, password, rep, state, probe, tmp, original_id)
                    except RepFailed as e:
                        store.add({**head, "seq": seq, "at": now_iso(), "metric": "first", "rep": rep,
                                   "start": 1, "end": 5, "ms": None, "ok": False, "error": e.code,
                                   "bytes": {"total": e.total_bytes},
                                   "serverState": state, "basis": "playwright-ui", "evidencePath": evidence_path})
                        print(f"rep {rep}: failed ({e.code}); stopping to protect the budget", flush=True)
                        return 7
                    for r in recs:
                        pver = r.pop("parserVersion", None)
                        rec = {**head, "build": {**head["build"], "engineVersion": pver or head["build"]["engineVersion"],
                                                 "parserVersion": pver},
                               "seq": seq, "at": now_iso(), "rep": rep, "serverState": state,
                               "evidencePath": evidence_path, **r}
                        store.add(rec)
                        seq += 1
                        print(f"rep {rep} {r['metric']} {r['start']}-{r['end']} {r['ms']} ms cacheHit={r['cacheHit']} "
                              f"ok={r['ok']}", flush=True)
            finally:
                browser.close()
    except BudgetExceeded as e:
        print(f"STOP: {e}", flush=True)
        exit_code = 5
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"ledger {json.dumps(ledger.summary(), sort_keys=True)} -> {ledger.path}", flush=True)
    return exit_code


def state_mismatch(rehearsal: bool, message: str) -> bool:
    """서버 상태 조건이 어긋났을 때: 실측이면 멈춤(True → exit 6), 루프백 리허설이면 출력만 하고 진행(False).
    리허설의 로컬 서버는 잠들지 않고 장부도 비어 있어 조건을 만족시킬 수 없기 때문이다(장부를 손으로 꾸미지 않는다)."""
    if rehearsal:
        print(f"rehearsal: {message} (state condition recorded only, continuing)", flush=True)
        return False
    print(f"{message}. stop.", flush=True)
    return True


def cmd_c6a(args) -> int:
    import httpx

    base_path = latest_baseline(args.baseline)
    if base_path is None:
        print("T36 server baseline manifest not found (docs/evidence/T36/server-baseline/manifest-*.json or "
              "bench/r3/out/server-docling/manifest.json). Run server_baseline.py first.", flush=True)
        return 2
    baseline = json.loads(base_path.read_text(encoding="utf-8"))
    raw_dir, ledger_path = dirs_for(args.base_url)
    ledger = Ledger(ledger_path)
    data = SAMPLE.read_bytes()
    original_id = document_id(data)
    measured = measured_from_raw(args.measured_raw, original_id) if args.measured_raw else {}
    segs = [s for s in (FIRST_SEG, NEXT_SEG, LAST_SEG)
            if not (s[1] <= 10 and C6A_FILES.get(s) in measured)]
    password = read_password(args.password_file)
    try:
        probe_health(args.base_url, ledger, "c6a")  # 깨우기는 측정 몫(25) 안에서 센다(DEC-350 총 상한)
        ledger.reserve("c6a", f"c6a: upload 1 + convert {len(segs)}", pool="c6a", upload=1, convert=len(segs))
    except BudgetExceeded as e:
        print(f"STOP: {e}", flush=True)
        return 5
    with httpx.Client(base_url=args.base_url, timeout=REQUEST_TIMEOUT_MS / 1000) as cl:
        r = cl.post("/api/session", json={"password": password.reveal()})
        if r.status_code != 204:
            print(f"login failed: {r.status_code}", flush=True)
            return 3
        r = cl.post("/api/documents", files={"file": (SAMPLE.name, data, "application/pdf")})
        ledger.touch()
        if r.status_code != 201 or r.json().get("documentId") != original_id:
            print(f"upload failed or documentId differs: {r.status_code}", flush=True)
            return 3
        for s, e in segs:
            r = cl.post(f"/api/documents/{original_id}/segments", json={"startPage": s, "endPage": e})
            body = r.json()
            ledger.touch(conversion=not body.get("cacheHit"))
            if body.get("cacheHit"):
                ledger.release("c6a", f"c6a {s}-{e}: cache hit", pool="c6a", convert=1)
            st, en = body["startPage"], body["endPage"]
            assets = []
            for b in body.get("blocks", []):
                if b.get("assetId"):
                    a = cl.get(f"/api/documents/{original_id}/assets/{b['assetId']}")
                    assets.append(hashlib.sha256(a.content).hexdigest())
            measured[C6A_FILES[(st, en)]] = {"blocksSha256": blocks_sha256(body["blocks"]), "assets": assets,
                                            "documentId": body.get("documentId"), "cacheHit": body.get("cacheHit")}
    result = compare_c6a(measured, baseline)
    result.update({"baseline": base_path.relative_to(ROOT).as_posix() if base_path.is_relative_to(ROOT)
                   else base_path.name, "at": now_iso(), "commit": git_commit(),
                   "sources": {k: ("railway-request" if "cacheHit" in v else "run-raw") for k, v in measured.items()},
                   "cacheHits": {k: v.get("cacheHit") for k, v in measured.items()}})
    out = ledger.path.parent / f"c6a-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"C6a same={result['same']} -> {out}", flush=True)
    if not result["same"]:
        print("STOP: Railway output differs from the T36 local baseline. Report for DEC-274 re-decision.", flush=True)
        return 4
    return 0


def make_copies(out_dir: Path, n: int, tag: str) -> list[Path]:
    """iPhone·Safari 수동 측정용 바이트만 다른 사본 n개(`sample-11p-<tag>-NN.pdf`). serve.py `--extra`로 내보낸다."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    orig = SAMPLE.read_bytes()
    paths = []
    for i in range(1, n + 1):
        p = out_dir / f"sample-11p-{tag}-{i:02d}.pdf"
        p.write_bytes(orig + f"\n% t38 {tag} {i:02d} {secrets.token_hex(4)}\n".encode())
        paths.append(p)
    return paths


SNIPPET_BASES = ("bookmarklet", "inspector-console")  # 같은 시작·끝 정의(MEASURE §3), 출처만 다름(DEC-369)
SESSION_TIMEOUT = "session_timeout"  # 15분 회차 규칙으로 끝내지 못한 몫(DEC-366 ①)


def records_from_snippet(entries: list, head: dict, rep: int, state: str, basis: str = "inspector-console",
                         session_timeout: bool = False) -> list[dict]:
    """북마클릿·콘솔 스니펫 출력(MEASURE.md §5.3) → 원자료 기록. 시간 항목 {metric,start,end,ms}, 구간 응답 항목
    {kind:'seg',start,end,cacheHit}, 회차 전송량 항목 {kind:'bytes',total}(마지막 값)만 읽는다(그 밖 키는 버린다).
    전송량은 회차(파일 선택 → 6–10쪽 표시) 동안 받은 바이트 합계라 그 회차의 모든 기록에 같은 값을 붙인다.
    session_timeout=True(15분이 되어 그 반복을 끝내지 못함)면 시간 값이 없는 `first`(1–5)·`next`(6–10)마다
    `ms: null, ok: false, error: "session_timeout"` 기록을 뒤에 붙인다(끝난 몫은 그대로, DEC-366 ①)."""
    if basis not in SNIPPET_BASES:
        raise ValueError(f"basis must be one of {SNIPPET_BASES}")
    hits, total = {}, None
    for e in entries:
        if isinstance(e, dict) and e.get("kind") == "seg":
            hits[(e.get("start"), e.get("end"))] = e.get("cacheHit")
        if isinstance(e, dict) and e.get("kind") == "bytes" and isinstance(e.get("total"), int) \
                and not isinstance(e.get("total"), bool):
            total = e["total"]
    out = []
    for e in entries:
        if not isinstance(e, dict) or e.get("metric") not in ("first", "next"):
            continue
        hit = hits.get((e.get("start"), e.get("end")))
        out.append({**head, "metric": e["metric"], "start": e.get("start"), "end": e.get("end"), "ms": e.get("ms"),
                    "rep": rep, "serverState": state, "basis": basis,
                    "cacheHit": hit if isinstance(hit, bool) else None, "ok": isinstance(e.get("ms"), (int, float)),
                    "bytes": {"total": total}})
    if session_timeout:
        done = {r["metric"] for r in out if r["ok"]}
        for metric, (s, e) in (("first", FIRST_SEG), ("next", NEXT_SEG)):
            if metric in done:
                continue
            hit = hits.get((s, e))
            out.append({**head, "metric": metric, "start": s, "end": e, "ms": None, "rep": rep,
                        "serverState": state, "basis": basis, "cacheHit": hit if isinstance(hit, bool) else None,
                        "ok": False, "error": SESSION_TIMEOUT, "bytes": {"total": total}})
    return out


# 붙여넣기 양식(벤치 페이지 'Railway 결과 붙여넣기', DEC-369)과 `import`가 받는 회차 값. 이 키만 읽는다.
IMPORT_FORM_KEYS = ("envId", "state", "rep", "runId", "device", "os", "browserVersion", "connection", "brightness",
                    "battery", "powerSaveOff", "commit", "parserVersion", "at", "basis", "sessionTimeout")


def import_head(form: dict) -> dict:
    """회차 값 → 기록 공통 부분. 공용 기대 파일(tests/fixtures/t38-bookmarklet-*.json)이 이 결과를 고정한다.
    선택 값(browserVersion·brightness·battery·powerSaveOff)은 없으면 null로 항상 둔다. `at`은 있을 때만."""
    bat = form.get("battery")
    battery = None if bat is None else {"level": bat.get("level"), "charging": bat.get("charging")}
    head = {"schema": serve.SCHEMA_VERSION, "runId": form["runId"],
            "env": {"envId": form["envId"], "device": form["device"], "os": form["os"], "browser": "Safari",
                    "browserVersion": form.get("browserVersion"),
                    "displayMode": "standalone" if form["envId"] == "iphone-webapp" else "browser",
                    "servedFrom": "railway", "connection": form["connection"], "tunnel": False,
                    "brightness": form.get("brightness"), "battery": battery,
                    "powerSaveOff": form.get("powerSaveOff")},
            "build": {"commit": form["commit"], "engineVersion": form["parserVersion"],
                      "parserVersion": form["parserVersion"]},
            "path": "railway", "backend": "server", "doc": SAMPLE_DOC}  # evidencePath는 ResultStore가 채운다
    if form.get("at") is not None:
        head["at"] = form["at"]
    return head


def records_from_import(entries: list, form: dict) -> list[dict]:
    """붙여넣기 양식·`import` 공용: 스니펫 출력 + 회차 값 → `POST /api/results`로 보낼 기록(순서대로 seq 0..).
    basis 기본은 `bookmarklet`(DEC-369). 허용 키 검사는 보내는 쪽에서 `serve.validate_result`로 한다."""
    head = import_head(form)
    recs = records_from_snippet(entries, head, form["rep"], form["state"], basis=form.get("basis") or "bookmarklet",
                                session_timeout=bool(form.get("sessionTimeout")))
    return [{**r, "seq": i} for i, r in enumerate(recs)]


def cmd_copies(args) -> int:
    for p in make_copies(args.out, args.n, args.tag):
        print(p)
    return 0


def cmd_import(args) -> int:
    """북마클릿·스니펫 출력 JSON(반복 하나)을 검사해 원자료에 덧붙인다(붙여넣기 양식의 예비 경로, DEC-369).
    붙여넣기 양식과 같은 `records_from_import`를 쓴다. 장부는 건드리지 않는다(회차 전에 `ledger`로 예약)."""
    entries = json.loads(Path(args.file).read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        print("snippet output must be a JSON array", file=sys.stderr)
        return 2
    store = serve.ResultStore(EVID / "raw")
    battery = None
    if args.battery_level is not None or args.charging is not None:
        battery = {"level": args.battery_level, "charging": {"yes": True, "no": False}.get(args.charging)}
    form = {"envId": args.env, "state": args.state, "rep": args.rep, "runId": args.run_id, "device": args.device,
            "os": args.os_label, "browserVersion": args.browser_version, "connection": args.connection,
            "brightness": args.brightness, "battery": battery, "powerSaveOff": True if args.power_save_off else None,
            "commit": args.commit or git_commit(), "parserVersion": args.parser_version, "at": now_iso(),
            "basis": args.basis, "sessionTimeout": args.session_timeout}
    recs = records_from_import(entries, form)
    try:
        for r in recs:
            serve.validate_result(r)  # 하나라도 허용 밖이면 아무것도 쓰지 않는다
    except serve.ResultRejected as e:
        print(f"rejected: {e.code} {e.key}", file=sys.stderr)
        return 2
    for r in recs:
        store.add(r)
    print(f"imported {len(recs)} records -> {store.dir / (args.env + '.jsonl')}")
    return 0


def cmd_ledger(args) -> int:
    ledger = Ledger(dirs_for(args.base_url or "https://railway.invalid")[1] if not args.rehearsal
                    else EVID / "rehearsal" / "ledger.json")
    kinds = {"upload": args.add_upload, "convert": args.add_convert, "wake": args.add_wake}
    if any(kinds.values()):
        if not args.env or not serve._CODE.fullmatch(args.note.replace("-", "_")):
            print("--env and a short --note (letters, digits, -, _) are required when adding", flush=True)
            return 2
        try:
            ledger.reserve(args.env, args.note, pool=args.pool, **kinds)
        except BudgetExceeded as e:
            print(f"STOP: {e}", flush=True)
            return 5
    summ = ledger.summary()
    print(json.dumps({"path": str(ledger.path), "used": summ["measure"]["used"], "caps": summ["measure"]["caps"],
                      "remaining": summ["measure"]["remaining"], "c6a": summ["c6a"], "usage": ledger.data["usage"]},
                     ensure_ascii=False, indent=1))
    return 0


def cmd_usage(args) -> int:
    ledger = Ledger(EVID / "railway" / "ledger.json")
    ledger.add_usage(args.phase, args.usd)
    print(f"usage {args.phase} ${args.usd} recorded -> {ledger.path}")
    if args.usd >= 5:
        print("WARNING: usage alert ($5) reached. Stop measuring and report (DEC-269·331).")
        return 5
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="T38 Railway desktop measurement (product code unchanged)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--base-url", default=os.environ.get("FLOWREADER_BASE_URL", "").strip().rstrip("/"))
        p.add_argument("--password-file", type=Path, default=PW_FILE)

    p = sub.add_parser("run")
    common(p)
    p.add_argument("--env", required=True, choices=("wsl2-chrome", "mac-chrome"))
    p.add_argument("--state", required=True, choices=("ready", "after-wake"))
    p.add_argument("--reps", type=int, default=5)
    p.add_argument("--connection", required=True, choices=("wifi", "wired", "cellular", "unknown"))
    p.add_argument("--device", default="WSL2 PC")
    p.add_argument("--os-label", default=f"{platform.system()} {platform.release()}"[:60].replace("_", "-"))
    p.add_argument("--power-save-off", action="store_true", help="측정 기기 절전을 껐으면 표시(기록용)")
    p.add_argument("--idle-wait-min", type=float, default=IDLE_WAIT_MIN)
    p.add_argument("--cache-hit", action="store_true")
    p.add_argument("--headed", action="store_true")
    p.add_argument("--run-id", default="rw-" + secrets.token_hex(4))
    p = sub.add_parser("c6a")
    common(p)
    p.add_argument("--baseline", type=Path)
    p.add_argument("--measured-raw", type=Path, help="run 원자료 폴더(1–5·6–10 해시를 재사용, 11만 요청)")
    p = sub.add_parser("ledger")
    p.add_argument("--base-url", default="")
    p.add_argument("--rehearsal", action="store_true")
    p.add_argument("--env", choices=serve.ENV_IDS + ("c6a",))
    p.add_argument("--note", default="manual")
    p.add_argument("--pool", choices=POOLS, default="measure", help="measure(DEC-331) 또는 c6a(DEC-350) 몫")
    for k in ("upload", "convert", "wake"):
        p.add_argument(f"--add-{k}", type=int, default=0)
    p = sub.add_parser("copies")
    p.add_argument("--out", type=Path, required=True, help="Git 제외 폴더(예: docs/evidence/T38/copies)")
    p.add_argument("--n", type=int, default=10)
    p.add_argument("--tag", default="c" + secrets.token_hex(2))
    p = sub.add_parser("import")
    p.add_argument("--file", type=Path, required=True)
    p.add_argument("--env", required=True, choices=("iphone-safari", "iphone-webapp", "mac-safari"))
    p.add_argument("--state", required=True, choices=("ready", "after-wake"))
    p.add_argument("--rep", type=int, required=True)
    p.add_argument("--device", required=True)
    p.add_argument("--os-label", required=True)
    p.add_argument("--browser-version", default=None)
    p.add_argument("--connection", required=True, choices=("wifi", "wired", "cellular", "unknown"))
    p.add_argument("--parser-version", default="docling-2.157.0", help="/api/health parserVersion 값")
    p.add_argument("--run-id", default="rw-" + secrets.token_hex(4))
    p.add_argument("--basis", choices=SNIPPET_BASES, default="bookmarklet",
                   help="bookmarklet(DEC-368·369, 기본) 또는 inspector-console(이력)")
    p.add_argument("--session-timeout", action="store_true",
                   help="15분이 되어 이 반복을 끝내지 못함: 값 없는 first·next를 ok:false session_timeout으로")
    p.add_argument("--commit", help="build.commit(기본: git rev-parse HEAD)")
    p.add_argument("--brightness", help="화면 밝기(짧은 표기, 예: 50pct)")
    p.add_argument("--battery-level", type=float, help="배터리 0~1")
    p.add_argument("--charging", choices=("yes", "no"))
    p.add_argument("--power-save-off", action="store_true", help="저전력 모드 끔을 확인했으면 표시")
    p = sub.add_parser("usage")
    p.add_argument("--phase", required=True, choices=("start", "end", "check"))
    p.add_argument("--usd", required=True, type=float)
    args = ap.parse_args(argv)
    if args.cmd in ("run", "c6a"):
        if not args.base_url:
            print("--base-url or FLOWREADER_BASE_URL is required (no default)", file=sys.stderr)
            return 2
        if not args.base_url.startswith("https://") and not is_loopback(args.base_url):
            print("base URL must be https (or loopback for rehearsal)", file=sys.stderr)
            return 2
    return {"run": cmd_run, "c6a": cmd_c6a, "ledger": cmd_ledger, "usage": cmd_usage, "copies": cmd_copies,
            "import": cmd_import}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
