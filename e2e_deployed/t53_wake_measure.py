"""T53 C8 배포본 측정: 잠든 서버에서 앱을 연 뒤의 대기 (Q-R3-WARM-2, PRD3 K43·K44, DEC-378·390·391). pytest 수집 대상이 아니다.

사용(저장소 루트, 환경 변수 FLOWREADER_BASE_URL·FLOWREADER_PASSWORD는 conftest와 같음. 값은 출력·파일에 쓰지 않는다):
  backend/.venv/bin/python e2e_deployed/t53_wake_measure.py init     장부를 한 번 만든다(요청 0)
  backend/.venv/bin/python e2e_deployed/t53_wake_measure.py run [--wait] [--network 이름]   한 회를 잰다
  backend/.venv/bin/python e2e_deployed/t53_wake_measure.py touch    배포·손으로 연 접속 시각을 남긴다(요청 0, 경과 시간을 다시 센다)
  backend/.venv/bin/python e2e_deployed/t53_wake_measure.py report   집계(요청 0). c8-report.json
  backend/.venv/bin/python e2e_deployed/t53_wake_measure.py close    측정을 끝낸다(요청 0). 이후 run은 거부한다

한 회(run):
  1. 마지막 요청 뒤 35분이 지났을 때만 시작한다. 잠들었는지 요청을 보내 확인하지 않는다. `--wait`이면 그때까지 기다린다.
  2. 잠든 조건: 로그인 쿠키가 있는 사용자가 앱을 연다. 홀수 회는 앱을 연 지 30초 뒤 파일을 골라 첫 문단까지 잰다.
     짝수 회는 파일을 고르지 않고 준비가 끝날 때까지 오류 표시만 본다.
  3. 홀수 회는 이어서 같은 서버 프로세스에서 새 브라우저·다른 사본으로 똑같이 잰다 = 준비된 조건.
  조건마다 5회(잠든 앱 열기는 10회)가 차면 더 재지 않는다(결과를 보고 골라 재지 않게 한다).

호출 상한(DEC-390, 여러 번 나눠 실행해도 합산): 깨우기 12 · 업로드 12 · 변환 12. 요청을 보내기 전에 장부에 먼저 적고,
상한에 닿으면 그 요청을 보내지 않는다. 업로드·변환은 화면이 실제로 보내는 요청을 가로채 하나씩 센다(앱이 스스로 다시 보내도 센다).
장부는 덧붙이기만 하는 파일 하나다: docs/evidence/T53/deployed/c8-ledger.jsonl. 배포 주소인데 장부가 없으면 멈춘다
(다른 기기·지워진 장부를 0회로 보지 않는다). 주소가 127.0.0.1·localhost면 시험으로 보고 deployed-trial/에 따로 쓰며 35분을 기다리지 않는다.

화면에 보인 오류: 앱 주소가 200이 아님(깨우는 중 502 화면 포함), 오류 요소·role=alert, 상태 알림의 오류 문구. 잠깐 떴다 사라진 것도 센다.
"""

import argparse
import json
import os
import platform
import re
import statistics
import sys
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
EVID = ROOT / "docs" / "evidence" / "T53"
CAPS = {"wake": 12, "upload": 12, "convert": 12}  # DEC-390 사용자 승인 상한. 늘리려면 새 승인이 필요하다
RATIO_LIMIT = 1.25  # DEC-378
PICK_AFTER_S = 30  # DEC-378: 앱을 연 뒤 파일을 고르기까지
ASLEEP_OPENS, PER_CONDITION = 10, 5  # K43 앱 열기 10회, K44 조건별 5회
IDLE_S = 35 * 60  # 마지막 요청 뒤 이만큼 지나면 잠든 것으로 본다(T38과 같음)
AWAKE_S = 240  # 마지막 요청 뒤 이 안이면 아직 깨어 있다고 본다(DEPLOY.md: 5분 이상 통신이 없으면 잠든다)
NAV_LIMIT_S, NAV_RETRY_S = 300, 5  # 앱 주소가 200이 될 때까지 새로고침하는 상한과 간격
WARM_WATCH_S = 180  # 파일을 고르지 않는 회차에서 준비 완료를 기다리는 상한(재시도 31초 + 조회 90초보다 길게)
SLOW_MS = 330_000  # T25 요청 상한

# 페이지 수명 동안 보인 오류와, 파일 선택(change)·첫 문단이 그려진 시각을 화면 안에서 남긴다.
# Playwright의 요소 대기는 최대 0.5초 간격으로 다시 보므로 그 시각을 쓰면 조건 차이보다 큰 오차가 섞인다.
PAGE_JS = """(() => {
    window.__errs = []; window.__live = []; window.__pickedAt = null; window.__firstTextAt = null;
    document.addEventListener('change', (e) => { if (e.target.dataset?.testid === 'file-input') window.__pickedAt ??= performance.now(); }, true);
    const look = () => {
        if (window.__pickedAt !== null && window.__firstTextAt === null && document.querySelector('[data-testid="reader-body"] p[data-kind="paragraph"]'))
            requestAnimationFrame(() => { window.__firstTextAt ??= performance.now(); });
        for (const e of document.querySelectorAll('[data-testid$="-error"], [role=alert]')) { const k = (e.dataset.testid || 'alert') + ': ' + e.textContent; if (!window.__errs.includes(k)) window.__errs.push(k); }
        const t = document.querySelector('[data-testid=live-region]')?.textContent;
        if (t && window.__live[window.__live.length - 1] !== t) window.__live.push(t);
    };
    new MutationObserver(look).observe(document, { childList: true, subtree: true, characterData: true });
})()"""


class Stop(Exception):
    """요청을 보내지 않고 멈춘 이유."""


class LimitReached(Stop):
    pass


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds")


def is_local(base):
    return (urlsplit(base).hostname or "") in ("127.0.0.1", "localhost", "::1")


# ---------- 장부 ----------

class Ledger:
    """덧붙이기 전용 JSONL. 줄 종류: init · touch · wake · upload · convert · run_start · run_end · close."""

    def __init__(self, path, now=time.time):
        self.path, self.now = Path(path), now

    def exists(self):
        return self.path.is_file()

    def entries(self):
        if not self.exists():
            raise Stop(f"장부가 없다: {self.path} (이 기기에서 처음이면 init, 다른 기기에서 재던 중이면 그 장부를 옮겨 온다)")
        try:
            return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines()]
        except ValueError as e:
            raise Stop(f"장부를 읽을 수 없다: {self.path}") from e  # 깨진 장부를 0회로 보지 않는다

    @contextmanager
    def _locked(self):
        import fcntl  # macOS·Linux(WSL2)

        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            fcntl.flock(f, fcntl.LOCK_EX)  # 두 프로세스가 같은 남은 횟수를 함께 쓰지 못하게 한다. 닫으면 풀린다
            yield f

    def _write(self, f, kind, **fields):
        f.write(json.dumps({"kind": kind, "at": self.now(), **fields}, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())

    def init(self):
        if self.exists():
            raise Stop(f"장부가 이미 있다: {self.path}")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._locked() as f:
            self._write(f, "init", caps=CAPS)

    def add(self, kind, **fields):
        self.entries()  # 없거나 깨졌으면 멈춘다
        with self._locked() as f:
            self._write(f, kind, **fields)

    def used(self):
        kinds = [e["kind"] for e in self.entries()]
        return {k: kinds.count(k) for k in CAPS}

    def reserve(self, kind, **fields):
        """요청을 보내기 전에 부른다. 남은 횟수가 없으면 적지 않고 LimitReached."""
        self.entries()
        with self._locked() as f:
            if self.closed():
                raise Stop("측정이 끝난 장부다(close)")
            if self.used()[kind] >= CAPS[kind]:
                raise LimitReached(f"{kind} 상한 {CAPS[kind]}회에 닿았다. 더 보내려면 새 승인이 필요하다(DEC-390)")
            self._write(f, kind, **fields)

    def closed(self):
        return any(e["kind"] == "close" for e in self.entries())

    def idle_s(self):
        """마지막으로 서버에 닿았을 수 있는 시각 뒤 경과 시간(장부를 만든 시각도 접속으로 본다)."""
        return self.now() - max(e["at"] for e in self.entries())

    def runs(self):
        """회차 결과. 끝을 못 남긴 회차(중단)는 실패로 센다."""
        out = {}
        for e in self.entries():
            if e["kind"] == "run_start":
                out[e["run"]] = {"run": e["run"], "condition": e["condition"], "picksFile": e["picksFile"], "ok": False, "error": "interrupted"}
            elif e["kind"] == "run_end":
                out[e["run"]] = e["result"]
        return list(out.values())


def ledger_for(base):
    return Ledger(EVID / ("deployed-trial" if is_local(base) else "deployed") / "c8-ledger.jsonl")


# ---------- 회차 계획과 집계 (요청 없음) ----------

def usable(run):
    """실패하지 않았고, 잠든 조건이라면 서버 프로세스가 실제로 새로 떴던 회차."""
    return run["ok"] and (run["condition"] == "ready" or run["newProcess"])


def tally(runs):
    asleep = [r for r in runs if r["condition"] == "asleep" and usable(r)]
    return {"opens": len(asleep), "asleepPicks": sum(r["picksFile"] for r in asleep),
            "readyPicks": sum(r["condition"] == "ready" and usable(r) for r in runs)}


def next_round(runs):
    """다음 회차가 파일을 고르는지. 목표가 모두 찼으면 None. 순서는 결과와 상관없이 정해진다(홀수 회 = 파일 선택)."""
    t = tally(runs)
    need_pick = t["asleepPicks"] < PER_CONDITION or t["readyPicks"] < PER_CONDITION
    if not need_pick:
        return False if t["opens"] < ASLEEP_OPENS else None
    if ASLEEP_OPENS - t["opens"] <= PER_CONDITION - min(t["asleepPicks"], t["readyPicks"]):
        return True  # 남은 회차가 파일 선택 몫뿐이다
    return sum(r["condition"] == "asleep" for r in runs) % 2 == 0


def check_budget(ledger, picks):
    need = {"wake": 1, "upload": 2 if picks else 0, "convert": 2 if picks else 0}
    used = ledger.used()
    short = [k for k in CAPS if used[k] + need[k] > CAPS[k]]
    if short:
        raise LimitReached(f"이 회차에 필요한 호출이 남은 상한보다 많다: {short}, 사용 {used}, 상한 {CAPS}")


def _median(values):
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 3) if values else None


def build_report(runs, used):
    t = tally(runs)
    asleep = [r for r in runs if r["condition"] == "asleep"]
    good = [r for r in asleep if usable(r)]
    ready = [r for r in runs if r["condition"] == "ready" and usable(r)]
    failed = [r["run"] for r in runs if not r["ok"]]
    shown = [{"run": r["run"], "errors": r["visibleErrors"]} for r in runs if r.get("visibleErrors")]  # 실패한 회차와 준비된 조건의 오류도 센다
    a = _median(r["firstParagraphS"] for r in good if r["picksFile"])
    b = _median(r["firstParagraphS"] for r in ready)
    exact_a = [r["firstParagraphS"] for r in good if r["picksFile"]]
    ratio = statistics.median(exact_a) / statistics.median([r["firstParagraphS"] for r in ready]) if exact_a and ready else None

    if shown:
        k43 = "미충족"
    elif t["opens"] < ASLEEP_OPENS:
        k43 = "부족"
    else:
        k43 = "확인 필요(실패 회차 있음)" if failed else "충족"
    if t["asleepPicks"] < PER_CONDITION or t["readyPicks"] < PER_CONDITION:
        k44 = "부족"
    elif ratio > RATIO_LIMIT:  # 반올림하지 않고 비교한다
        k44 = "초과"
    else:
        k44 = "확인 필요(실패 회차 있음)" if failed else "충족"
    return {
        "k43VisibleErrors": {"result": k43, "asleepOpens": t["opens"], "needed": ASLEEP_OPENS, "shown": shown},
        "k44Wait": {"result": k44, "asleepMedianS": a, "readyMedianS": b, "ratio": ratio, "limit": RATIO_LIMIT,
                    "asleepRuns": t["asleepPicks"], "readyRuns": t["readyPicks"], "needed": PER_CONDITION},
        "wakeMedianS": _median(r["wakeS"] for r in good),
        "converterMedianMs": _median((r["server"] or {}).get("elapsedMs") for r in good),
        "failedRuns": failed, "notAsleepRuns": [r["run"] for r in asleep if r["ok"] and not r["newProcess"]],
        "calls": {k: f"{used[k]}/{CAPS[k]}" for k in CAPS},
        "devices": sorted({r["device"] for r in runs if r.get("device")}), "networks": sorted({r["network"] for r in runs if r.get("network")}),
    }


# ---------- 화면 조작 ----------

def settings():
    base = os.environ.get("FLOWREADER_BASE_URL", "").strip().rstrip("/")
    pw = os.environ.get("FLOWREADER_PASSWORD", "")
    if not base or not pw:
        sys.exit("FLOWREADER_BASE_URL와 FLOWREADER_PASSWORD를 둘 다 설정해야 한다")
    return base, pw


def session_cookie(base, pw):
    """이미 로그인한 사용자의 쿠키. 로그인 요청을 보내면 앱을 열기 전에 서버가 깨므로 서버와 같은 함수로 만든다."""
    sys.path.insert(0, str(ROOT / "backend"))
    from app.auth import COOKIE_NAME, session_token

    return {"name": COOKIE_NAME, "value": session_token(pw), "url": base, "httpOnly": True, "sameSite": "Lax"}


def error_texts():
    ko = (ROOT / "frontend" / "src" / "i18n" / "ko.ts").read_text(encoding="utf-8")
    found = re.findall(r'"(?:error\.\w+|auth\.failed|library\.saveFailed|segment\.failed\w*)":\s*"([^"]+)"', ko)
    texts = [re.sub(r"\{\w+\}", "", v).strip() for v in found]
    if not texts:
        raise Stop("ko.ts에서 오류 문구를 읽지 못했다")
    return texts


def shown_errors(pg):
    """이 화면에서 한 번이라도 보인 오류 요소와 상태 알림의 오류 문구."""
    texts = error_texts()
    return pg.evaluate("window.__errs || []") + [f"live: {t}" for t in pg.evaluate("window.__live || []") if any(x in t for x in texts)]


def open_app(pg, base, rec, t0):
    """앱 주소를 연다. 200이 아니면 사용자처럼 새로고침하고, 그 화면을 보인 오류로 남긴다."""
    from playwright.sync_api import Error

    while True:
        try:
            status = pg.goto(base + "/", wait_until="commit", timeout=60_000).status
        except Error as e:
            status = e.message.split("\n")[0].split(" at ")[0]
        rec["navStatuses"].append(status)
        if status == 200:
            rec["wakeS"] = round(time.perf_counter() - t0, 3)
            pg.get_by_test_id("app-root").wait_for(timeout=60_000)
            return
        rec["visibleErrors"].append(f"navigation: {status}")
        if time.perf_counter() - t0 > NAV_LIMIT_S:
            raise RuntimeError("app did not open")
        time.sleep(NAV_RETRY_S)


def measure(browser, base, pw, ledger, condition, picks, network):
    """한 조건을 재고 장부에 결과를 남긴다. 실패도 결과로 남긴다."""
    run = f"{condition}-{uuid.uuid4().hex[:8]}"
    rec = {"run": run, "condition": condition, "picksFile": picks, "ok": False, "error": "interrupted", "newProcess": None, "at": iso(ledger.now()),
           "device": f"{platform.platform()} Chrome {browser.version}", "network": network, "navStatuses": [], "wakeS": None,
           "pickedAfterS": None, "firstParagraphS": None, "parseElapsedMs": None, "server": None, "visibleErrors": []}
    if condition == "asleep":
        ledger.reserve("wake", run=run)
    ledger.add("run_start", run=run, condition=condition, picksFile=picks)
    cookie = session_cookie(base, pw)
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")
    try:
        ctx.add_cookies([cookie])
        ctx.add_init_script("try{localStorage.setItem('flowreader.lang','ko')}catch(e){}")
        ctx.add_init_script(PAGE_JS)
        pg = ctx.new_page()
        blocked, segments = [], []

        def guard(kind):
            def handler(route):
                if route.request.method != "POST":
                    route.continue_()
                    return
                try:
                    ledger.reserve(kind, run=run)
                except Stop as e:
                    blocked.append(str(e))
                    route.abort()
                else:
                    route.continue_()
            return handler

        ctx.route(re.compile(r"/api/documents$"), guard("upload"))
        ctx.route(re.compile(r"/api/documents/[^/]+/segments$"), guard("convert"))
        pg.on("response", lambda r: segments.append(r) if r.url.endswith("/segments") else None)
        started, t0 = ledger.now(), time.perf_counter()
        try:
            open_app(pg, base, rec, t0)
            if picks:
                pg.wait_for_timeout(max(0, PICK_AFTER_S - (time.perf_counter() - t0)) * 1000)
                pg.get_by_test_id("file-input").wait_for(state="attached", timeout=SLOW_MS)
                data = SAMPLE.read_bytes() + f"\n% t53 c8 {run} {time.time_ns()}\n".encode()  # 바이트만 다른 사본(빈 서버 캐시)
                rec["pickedAfterS"] = round(time.perf_counter() - t0, 3)
                pg.set_input_files('[data-testid="file-input"]', {"name": "sample-11p.pdf", "mimeType": "application/pdf", "buffer": data})
                pg.wait_for_function("document.querySelector('[data-testid=segment-status]')?.textContent === '1–5쪽 준비 완료' && window.__firstTextAt !== null", timeout=SLOW_MS)
                rec["firstParagraphS"] = round(pg.evaluate("window.__firstTextAt - window.__pickedAt") / 1000, 3)
                bodies = [r.json() for r in segments]
                if [(b["startPage"], b["endPage"], b["status"], b["cacheHit"]) for b in bodies] != [(1, 5, "done", False)]:
                    raise RuntimeError("first segment was not one fresh conversion")
                evs = ctx.request.get(f"{base}/api/documents/{bodies[0]['documentId']}/log").json()["events"]
                parse = [e for e in evs if e["event"] == "parse"]
                if len(parse) != 1:
                    raise RuntimeError("parse count is not 1")
                rec["parseElapsedMs"] = parse[0]["elapsedMs"]
            else:
                pg.wait_for_function("['ready', 'failed', 'disabled'].includes(document.querySelector('[data-testid=app-root]').dataset.warmState)",
                                     timeout=WARM_WATCH_S * 1000)
            server = ctx.request.get(f"{base}/api/warmup").json()  # 깨어 있는 서버의 상태만 읽는다(준비를 시작하지 않음)
            rec["server"] = server
            first = datetime.fromisoformat(server["events"][0]["ts"].replace("Z", "+00:00")).timestamp()
            rec["newProcess"] = first > started - 60  # 기기와 서버 시계 차이 여유 60초
            if server["state"] != "ready" or server["converterBuilds"] != 1:
                raise RuntimeError(f"server state {server['state']}, builds {server['converterBuilds']}")
        except Exception:
            try:
                rec["visibleErrors"] += shown_errors(pg)
            except Exception:
                pass  # 화면이 이미 없어졌다. 회차는 원래 이유로 실패로 남는다
            raise
        rec["visibleErrors"] += shown_errors(pg)
        rec["ok"], rec["error"] = not blocked, blocked[0] if blocked else None
    except Exception as e:
        rec["ok"] = False
        text = blocked[0] if blocked else f"{type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}"
        rec["error"] = text.replace(pw, "<redacted>").replace(cookie["value"], "<redacted>")[:300]
    finally:
        ctx.close()
        ledger.add("run_end", run=run, result=rec)  # 이 시각이 마지막 접속 시각이 된다
    return rec


def run_round(base, pw, ledger, wait, network):
    from playwright.sync_api import sync_playwright

    if ledger.closed():
        raise Stop("측정이 끝난 장부다(close)")
    picks = next_round(ledger.runs())
    if picks is None:
        raise Stop("목표 횟수가 모두 찼다. report로 집계한다")
    check_budget(ledger, picks)
    error_texts()
    if not is_local(base):
        while (left := IDLE_S - ledger.idle_s()) > 0:
            if not wait:
                raise Stop(f"마지막 요청 뒤 {IDLE_S // 60}분이 지나야 한다. 남은 시간 {left / 60:.1f}분(--wait이면 기다린다)")
            time.sleep(min(left, 60))
    with sync_playwright() as p:
        def once(condition):  # 조건마다 브라우저도 새로 띄운다. 같이 쓰면 둘째 조건만 데워진 브라우저로 재게 된다
            browser = p.chromium.launch(channel="chrome")
            try:
                return measure(browser, base, pw, ledger, condition, picks, network)
            finally:
                browser.close()

        out = [once("asleep")]
        if picks and out[0]["ok"]:
            ready = once("ready")
            if ready["ok"] and ready["server"]["events"] != out[0]["server"]["events"]:  # 사이에 서버가 바뀌었으면 준비된 조건이 아니다
                ready.update(ok=False, error="server process changed between the two conditions")
                ledger.add("run_end", run=ready["run"], result=ready)
            out.append(ready)
    return out


def main():
    ap = argparse.ArgumentParser(description="T53 C8 배포본 측정")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "touch", "report", "close"):
        sub.add_parser(name)
    rn = sub.add_parser("run")
    rn.add_argument("--wait", action="store_true", help="마지막 요청 뒤 35분이 될 때까지 기다린다")
    rn.add_argument("--network", default="", help="네트워크 이름(예: home-wifi). 회차마다 같은 값을 쓴다")
    a = ap.parse_args()
    base, pw = settings()
    ledger = ledger_for(base)
    try:
        if a.cmd == "init":
            ledger.init()
        elif a.cmd in ("touch", "close"):
            ledger.add(a.cmd)
        elif a.cmd == "run":
            for rec in run_round(base, pw, ledger, a.wait, a.network):
                print(json.dumps(rec, ensure_ascii=False))
        if a.cmd == "report":
            rep = build_report(ledger.runs(), ledger.used())
            (ledger.path.parent / "c8-report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(json.dumps(rep, ensure_ascii=False, indent=1))
        else:
            print(f"사용 {ledger.used()} / 상한 {CAPS}, 집계 {tally(ledger.runs())}")
    except Stop as e:
        print(f"멈춤: {e}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
