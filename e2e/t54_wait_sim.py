"""T54 C6 다음 구간 대기 시뮬레이션 (PRD3 K46, DEC-378·432). pytest가 수집하지 않는 단독 실행 도구다.

사용(저장소 루트, 다른 Docling 실행이 없을 때):
  backend/.venv/bin/python e2e/t54_wait_sim.py                       # 30·60·120초 각 10회(본 측정, 읽기 시간만 35분)
  backend/.venv/bin/python e2e/t54_wait_sim.py --seconds 5 --rounds 1 --out <폴더>   # 동작 확인용. 판정은 INCOMPLETE로 남는다

- 자기 서버만 띄운다(127.0.0.1:8019, 빌드 결과를 직접 서빙, DOCLING_DEVICE=cpu · OMP_NUM_THREADS=4). 끝나면 그 서버만 끈다.
- 회차마다 새 사본(다른 documentId)과 새 브라우저 컨텍스트를 쓴다: 1–5쪽이 보이면 읽기 시계를 시작하고, 뷰포트 하단이 1–5쪽 끝에
  읽기 시간이 끝날 때 닿도록 일정한 속도로 스크롤한 뒤 "다음 구간 읽기"를 누른다.
- 준비됨 = 서버 로그에서 parse(source=prefetch, 6–10)가 사용자의 segment_request(6–10)보다 앞에 있다.
- 표시 대기 = 버튼 클릭부터 6쪽 첫 블록이 화면 배치에 잡힌 프레임까지(ms).
- 원자료: <out>/rows.jsonl(회차마다 바로 씀), <out>/summary.json, <out>/env.json. PDF 원문·파일 이름 없음.
"""
import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
DIST = ROOT / "frontend" / "dist"
PORT = 8019
BASE = f"http://127.0.0.1:{PORT}"
SERVER_ENV = {"DOCLING_DEVICE": "cpu", "OMP_NUM_THREADS": "4"}  # DEC-432
ROUNDS = 10
RATIO = 0.8  # DEC-378 준비율
WAIT_MS = 1000  # DEC-378 표시 대기 중앙값
JUDGED = (60, 120)  # 30초는 값만 기록
STEP_S = 0.25
SLOW_MS = 300_000


def row_problem(row, seconds):
    """이 회차를 측정값으로 쓸 수 없는 이유. 쓸 수 있으면 None."""
    if row.get("error"):
        return "error"
    if not all(isinstance(row.get(k), (int, float)) for k in ("readSeconds", "waitMs", "endRatio")) or not isinstance(row.get("prepared"), bool):
        return "missing value"
    if row["readSeconds"] < seconds:
        return "ended early"
    if row["readSeconds"] > seconds * 1.05 + 1:
        return "read too long"  # 오래 머물면 준비할 시간이 늘어 유리해진다
    if row["endRatio"] < 0.98:
        return "window not read to the end"
    return None


def judge(rows, seconds, required=ROUNDS):
    """한 조건의 판정. 쓸 수 없는 회차는 준비된 것으로 세지 않으며, 쓸 수 있는 회차가 모자라면 충족이 될 수 없다."""
    problems = [p for p in (row_problem(r, seconds) for r in rows) if p]
    valid = [r for r in rows if row_problem(r, seconds) is None]
    ready = [r for r in valid if r["prepared"]]
    ratio = len(ready) / max(required, len(rows))
    median = statistics.median(r["waitMs"] for r in ready) if ready else None
    if len(valid) < required or problems:
        verdict = "INCOMPLETE"
    elif seconds not in JUDGED:
        verdict = "RECORDED"
    else:
        verdict = "MET" if ratio >= RATIO and median <= WAIT_MS else "NOT MET"
    return {"seconds": seconds, "required": required, "rounds": len(rows), "valid": len(valid), "problems": problems, "prepared": len(ready),
            "preparedRatio": round(ratio, 3), "medianWaitMsPrepared": median,
            "waitMsNotPrepared": [r["waitMs"] for r in valid if not r["prepared"]], "verdict": verdict}


def prepared_before_user(events):
    """로그에서 6–10 미리 준비가 사용자 요청보다 먼저 끝났는가."""
    for e in events:
        if e.get("start") != 6:
            continue
        if e["event"] == "parse" and e.get("source") == "prefetch":
            return True
        if e["event"] == "segment_request" and e.get("source", "user") == "user":
            return False
    raise ValueError("no user request for 6-10 in the log")


RATIO_JS = """() => { const s = n => document.querySelector(`[data-testid=reader-body] section.page[data-page="${n}"]`).getBoundingClientRect();
    const top = s(1).top, h = s(5).bottom - top; return { ratio: (innerHeight - top) / h, endY: scrollY + top + h - innerHeight }; }"""
CLICK_JS = """() => { const b = document.querySelector('[data-testid=next-segment]'); window.__shown = null; const t0 = performance.now();
    const look = () => { const e = document.querySelector('[data-testid=reader-body] [data-block-id][data-page="6"]');
        if (e && e.getClientRects().length) window.__shown = performance.now() - t0; else requestAnimationFrame(look); };
    b.click(); requestAnimationFrame(look); }"""


def run_round(browser, folder, seconds, index):
    row = {"seconds": seconds, "round": index, "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    pdf = folder / f"copy-{seconds}-{index}.pdf"
    pdf.write_bytes(SAMPLE.read_bytes() + f"\n% t54-wait-sim {time.time_ns()}\n".encode())
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    try:
        pg = ctx.new_page()
        pg.set_default_timeout(SLOW_MS)
        pg.goto(BASE + "/")
        with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
            pg.set_input_files('[data-testid="file-input"]', str(pdf))
        row["documentId"] = doc = up.value.json()["documentId"]
        pg.wait_for_function("document.querySelectorAll('[data-testid=reader-body] section.page').length === 5")
        t0 = time.monotonic()
        while (elapsed := time.monotonic() - t0) < seconds:
            part = elapsed / seconds
            # 처음 화면(스크롤 0)에서 창 끝까지 시간에 비례해 내려간다. 그림이 늦게 그려져 높이가 바뀌어도 매번 다시 잰다
            pg.evaluate("(part) => { const { endY } = (" + RATIO_JS + ")(); scrollTo(0, endY * part); }", part)
            time.sleep(min(STEP_S, max(0, seconds - (time.monotonic() - t0))))
        pg.evaluate("() => { const { endY } = (" + RATIO_JS + ")(); scrollTo(0, Math.ceil(endY)); }")
        row["endRatio"] = round(pg.evaluate(RATIO_JS)["ratio"], 3)
        row["stateAtClick"] = pg.evaluate("document.querySelector('[data-testid=app-root]').dataset.prefetch")
        row["readSeconds"] = round(time.monotonic() - t0, 2)
        pg.evaluate(CLICK_JS)
        pg.wait_for_function("window.__shown !== null")
        row["waitMs"] = round(pg.evaluate("window.__shown"), 1)
        events = pg.request.get(f"{BASE}/api/documents/{doc}/log").json()["events"]
        row["prepared"] = prepared_before_user(events)
        row["events"] = [{k: e.get(k) for k in ("ts", "event", "start", "end", "source", "elapsedMs", "code") if k in e} for e in events]
    except Exception as e:  # 실패한 회차도 남긴다. judge가 충족으로 세지 않는다
        row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    finally:
        ctx.close()
        pdf.unlink(missing_ok=True)
    return row


def _first_line(path, key):
    try:
        return next((x.split(":", 1)[1].strip() for x in Path(path).read_text().splitlines() if x.startswith(key)), None)
    except OSError:
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seconds", type=int, nargs="+", default=[30, 60, 120])
    ap.add_argument("--rounds", type=int, default=ROUNDS)
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "evidence" / "T54" / "e2e" / "c6")
    a = ap.parse_args(argv)

    from playwright.sync_api import sync_playwright

    from conftest import _stop_backend
    from test_t25_auth_retention import _spawn

    rows_path = a.out / "rows.jsonl"
    if rows_path.exists():
        print(f"{rows_path} already exists; choose another --out", file=sys.stderr)  # 이전 원자료를 덮거나 섞지 않는다
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    subprocess.run([shutil.which("npm"), "--prefix", str(ROOT / "frontend"), "run", "build"], check=True, capture_output=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    env = {"commit": commit, "dirty": bool(subprocess.run(["git", "status", "--porcelain", "--", "backend", "frontend"], cwd=ROOT, capture_output=True, text=True).stdout),
           "platform": platform.platform(), "cpu": _first_line("/proc/cpuinfo", "model name"), "cpuCount": os.cpu_count(),
           "memTotal": _first_line("/proc/meminfo", "MemTotal"), "memAvailable": _first_line("/proc/meminfo", "MemAvailable"), "swapFree": _first_line("/proc/meminfo", "SwapFree"),
           "loadAvg": os.getloadavg() if hasattr(os, "getloadavg") else None, "serverEnv": SERVER_ENV, "seconds": a.seconds, "rounds": a.rounds}
    rows = []
    with tempfile.TemporaryDirectory(prefix="t54-c6-") as d:
        folder = Path(d)
        server, log_path, log_file = _spawn(PORT, folder / "server", {**SERVER_ENV, "FLOWREADER_STATIC_DIR": str(DIST), "FLOWREADER_PASSWORD": "", "FLOWREADER_PREFETCH": "1"})
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome")
                env["chrome"] = browser.version
                (a.out / "env.json").write_text(json.dumps(env, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                for seconds in a.seconds:
                    for i in range(1, a.rounds + 1):
                        row = run_round(browser, folder, seconds, i)
                        rows.append(row)
                        with open(rows_path, "a", encoding="utf-8") as f:
                            f.write(json.dumps(row, ensure_ascii=False) + "\n")
                        print({k: row.get(k) for k in ("seconds", "round", "prepared", "waitMs", "readSeconds", "error")}, flush=True)
                browser.close()
        finally:
            try:
                _stop_backend(server, log_path)
            finally:
                log_file.close()
    summary = [judge([r for r in rows if r["seconds"] == s], s) for s in a.seconds]
    (a.out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if all(s["verdict"] in ("MET", "RECORDED") for s in summary) else 1


if __name__ == "__main__":
    sys.exit(main())
