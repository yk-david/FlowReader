"""T38 집계(C6): 결과 원자료(`docs/evidence/T38/raw/*.jsonl`)만으로 환경×경로×문서×구간 표와 PRD3 §4 목표 대조 열을 만든다.

- 입력은 serve.py `POST /api/results`와 `railway_measure.py`가 쓴 JSONL뿐이다(같은 `serve.validate_result`로 다시 검사,
  허용 밖 줄은 표에 넣지 않고 `rejectedLines`로 센다). 다른 파일·네트워크·현재 시각을 읽지 않는다.
- 같은 원자료면 같은 출력(바이트 동일): 파일·그룹·키를 정렬하고 시각을 쓰지 않는다.
- 목표(PRD3 §4, DEC-266: 결과를 본 뒤 낮추지 않는다): 첫 5쪽 중앙값 ≤ 6초·최대 ≤ 15초, 다음 5쪽 중앙값 ≤ 5초·최대 ≤ 15초,
  기기/Railway(준비됨·캐시 미적중) 중앙값 비 ≤ 1.25, 재열기 중앙값 ≤ 1초·재변환 0·문서 전송 0, 5분 지연 증가율 ≤ 50%·
  30회 강제 종료·새로고침·오저장 0, 추가 전송량 상한(모델 없음 15 MB, INT8 포함 100 MB, GPU 200 MB, 십진).
  **미달은 '미달'로 적는다.** 표본이 5회 미만이면 값은 적되 판정은 '표본 부족'(통과로 세지 않음).
- 지속 실행(PRD3 K7)은 30회 이상 **그리고** 활성 연속 처리 5분(`sustained.elapsedS` ≥ 300) 이상일 때만 판정한다. 5분을
  채우지 못하고 끝난 기록(안전 상한·중단 등)은 '조건 미충족'(통과로 세지 않음), elapsedS가 없으면 '미기록'.
- 전송량(PRD3 K8)은 경로별 추가 전송량 전체 = 엔진·런타임(`bytes.extra`) + 모델(`bytes.model`)을 상한과 대조한다
  ('INT8 포함 100 MB'). 둘 중 하나라도 없으면 '미기록'. 상한·자동 내려받기·크기 표시 판정은 전송이 끝난 성공 회차
  (`ok: true`이고 `error` 없음)만 한다. 실패 회차(`ok: false` 또는 `error` 있음)는 바이트를 표에 참고로 남기되 판정을
  '실패 회차'로 적고 충족·미달로 세지 않는다(표에 성공·오류 열).
- DEC-349: WSL2 Chrome(`wsl2-chrome`)의 `fp32-webgpu`는 소프트웨어 WebGPU(SwiftShader)라 시간·지속 실행·전송량 판정을
  '미수행'으로 적는다(값은 참고로만 표에 남기고 충족·미달로 세지 않는다).
- §8.2 기록 항목: '증거 경로'는 각 기록의 `evidencePath`(serve.py ResultStore가 저장 파일 경로로 채움), '전송량'은 기록의
  `bytes.total`, 없으면 같은 환경·실행(runId)·회차(rep)·경로의 `transfer`(없으면 `download`) 기록 `bytes.total`에 연결한다
  (회차 연결). 회차가 없는 기록(지속 실행 등)은 같은 환경·runId·경로의 전송량 기록에 연결한다. 둘 다 없으면 누락.
- 판정 값: 충족 · 미달 · 표본 부족 · 조건 미충족 · 미수행 · 미기록(필요한 값이 원자료에 없음) · 기록만(목표 없는 시점) ·
  비교 불가 · 실패 회차(전송량 기록이 실패로 끝남, 판정 제외).

사용: backend/.venv/bin/python bench/r3/aggregate.py [--raw docs/evidence/T38/raw] [--out docs/evidence/T38/aggregate]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import serve  # noqa: E402

DEFAULT_RAW = ROOT / "docs" / "evidence" / "T38" / "raw"
DEFAULT_OUT = ROOT / "docs" / "evidence" / "T38" / "aggregate"
MIN_REPS = 5  # PRD3 K5 "경로별 최소 5회"
SUSTAINED_RUNS = 30  # PRD3 K7
SUSTAINED_MIN_S = 300.0  # PRD3 K7 "5분 연속 처리"(활성 시간, 숨김 제외)
TARGETS = {  # ms, PRD3 §4
    "first": {"median": 6000.0, "max": 15000.0},
    "next": {"median": 5000.0, "max": 15000.0},
    "reopen": {"median": 1000.0},
}
RATIO_MAX = 1.25
INCREASE_MAX_PCT = 50.0
EXTRA_LIMITS = {"nomodel": 15_000_000, "int8-cpu": 100_000_000, "fp32-webgpu": 200_000_000}  # PRD3 K8
DEVICE_PATHS = ("nomodel", "int8-cpu", "fp32-webgpu")
# DEC-349(사용자 2026-12-17): 판정하지 않는 (환경, 경로)와 이유. 값은 참고로만 남긴다.
NOT_PERFORMED = {("wsl2-chrome", "fp32-webgpu"): "소프트웨어 WebGPU(SwiftShader), DEC-349"}
# PRD3 §8.2 기록 항목 → 원자료 위치(점 경로). 전송량은 회차 연결(위 설명), 증거 경로는 evidencePath.
RECORD_ITEMS = {
    "기기": "env.device", "OS": "env.os", "브라우저": "env.browser", "실행 모드": "env.displayMode",
    "커밋": "build.commit", "엔진 버전": "build.engineVersion", "연결 상태": "env.connection",
    "구간": "start", "시간": "ms", "전송량": "bytes.total", "증거 경로": "evidencePath",
}
GROUP_KEYS = ("envId", "path", "doc", "start", "end", "metric", "serverState", "cacheHit", "basis")

OK, MISS, FEW, NOREC, INFO, NA = "충족", "미달", "표본 부족", "미기록", "기록만", "비교 불가"
COND, SKIP = "조건 미충족", "미수행"
FAILED_RUN = "실패 회차"  # 전송량 기록이 실패로 끝남(ok=false 또는 error): 충족·미달로 세지 않는다


def not_performed(env_id: str, path: str) -> str | None:
    return NOT_PERFORMED.get((env_id, path))


def _get(rec: dict, dotted: str):
    cur = rec
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def load_raw(raw_dir: Path) -> tuple[list[tuple[str, dict]], list[dict], int]:
    """(원자료 파일 상대 경로, 검사한 기록) 목록, 입력 파일 해시, 거부된 줄 수. 파일 이름 순."""
    records, files, rejected = [], [], 0
    for path in sorted(Path(raw_dir).glob("*.jsonl")):
        data = path.read_bytes()
        try:
            rel = path.resolve().relative_to(ROOT).as_posix()
        except ValueError:
            rel = path.name
        files.append({"file": rel, "sha256": hashlib.sha256(data).hexdigest(), "lines": 0})
        for line in data.decode("utf-8").splitlines():
            if not line.strip():
                continue
            files[-1]["lines"] += 1
            try:
                records.append((rel, serve.validate_result(json.loads(line))))
            except (ValueError, serve.ResultRejected):
                rejected += 1
    return records, files, rejected


def _key(rec: dict) -> tuple:
    return (rec["env"]["envId"], rec["path"], rec["doc"], rec["start"], rec["end"], rec["metric"],
            rec.get("serverState"), rec.get("cacheHit"), rec.get("basis"))


def _sort_key(k: tuple) -> tuple:
    return tuple("" if v is None else (f"{v:08d}" if isinstance(v, int) and not isinstance(v, bool) else str(v))
                 for v in k)


def _r1(x):
    return None if x is None else round(float(x), 1)


def timing_verdict(metric: str, n: int, median, maximum, sums: dict) -> tuple[str, str]:
    """(목표 문구, 판정). 미달 판정이 표본 부족보다 우선하지 않는다: n<5면 '표본 부족'."""
    t = TARGETS.get(metric)
    if t is None:
        return "-", INFO
    parts = [f"중앙값 ≤ {t['median'] / 1000:g}초"]
    if "max" in t:
        parts.append(f"최대 ≤ {t['max'] / 1000:g}초")
    if metric == "reopen":
        parts += ["재변환 0", "문서 전송 0"]
    goal = ", ".join(parts)
    if n == 0 or median is None:
        return goal, NOREC
    if n < MIN_REPS:
        return goal, FEW
    good = median <= t["median"] and ("max" not in t or maximum <= t["max"])
    if metric == "reopen":
        conv, docs = sums.get("conversions"), sums.get("documentRequests")
        if conv is None or docs is None:
            return goal, NOREC if good else MISS
        good = good and conv == 0 and docs == 0
    return goal, OK if good else MISS


def build_rows(records: list[tuple[str, dict]]) -> list[dict]:
    groups: dict[tuple, list[tuple[str, dict]]] = {}
    for src, rec in records:
        groups.setdefault(_key(rec), []).append((src, rec))
    rows = []
    for key in sorted(groups, key=_sort_key):
        items = groups[key]
        recs = [r for _, r in items]
        good = [r["ms"] for r in recs if r["ok"] and r.get("ms") is not None]
        fails = sum(1 for r in recs if not r["ok"])
        errors = sorted({r["error"] for r in recs if r.get("error")})
        median = _r1(statistics.median(good)) if good else None
        maximum = _r1(max(good)) if good else None
        sums = {}
        for c in ("conversions", "documentRequests"):
            vals = [_get(r, f"counts.{c}") for r in recs if r["ok"]]
            sums[c] = None if not vals or any(v is None for v in vals) else sum(vals)
        goal, verdict = timing_verdict(key[5], len(good), median, maximum, sums)
        skip = not_performed(key[0], key[1])
        if skip:
            verdict = SKIP
        row = dict(zip(GROUP_KEYS, key))
        row.update({"n": len(good), "failures": fails, "errors": errors, "medianMs": median, "maxMs": maximum,
                    "minMs": _r1(min(good)) if good else None, "target": goal, "verdict": verdict,
                    "conversions": sums["conversions"], "documentRequests": sums["documentRequests"],
                    "notPerformed": skip, "sources": sorted({s for s, _ in items})})
        rows.append(row)
    add_ratios(rows)
    return rows


def add_ratios(rows: list[dict]) -> None:
    """기기 경로 첫·다음 구간 행에 같은 환경·문서·구간의 Railway(준비됨, 캐시 미적중) 중앙값 비를 붙인다."""
    rail = {}
    for r in rows:
        if r["path"] == "railway" and r["serverState"] == "ready" and r["cacheHit"] is False and r["n"]:
            rail.setdefault((r["envId"], r["doc"], r["start"], r["end"], r["metric"]), []).append(r)
    for r in rows:
        r["railwayMedianMs"] = r["ratio"] = None
        r["ratioVerdict"] = "-"
        if r["path"] not in DEVICE_PATHS or r["metric"] not in ("first", "next"):
            continue
        if r.get("notPerformed"):
            r["ratioVerdict"] = SKIP
            continue
        cands = rail.get((r["envId"], r["doc"], r["start"], r["end"], r["metric"]), [])
        if len(cands) != 1:
            r["ratioVerdict"] = NA if cands else NOREC  # 기준(basis)이 다른 Railway 행이 여럿이면 섞지 않는다
            continue
        base = cands[0]
        r["railwayMedianMs"] = base["medianMs"]
        if r["medianMs"] is None or not base["medianMs"]:
            r["ratioVerdict"] = NOREC
            continue
        r["ratio"] = round(r["medianMs"] / base["medianMs"], 3)
        if r["n"] < MIN_REPS or base["n"] < MIN_REPS:
            r["ratioVerdict"] = FEW
        else:
            r["ratioVerdict"] = OK if r["ratio"] <= RATIO_MAX else MISS


def sustained_rows(records: list[tuple[str, dict]]) -> list[dict]:
    out = []
    for src, rec in records:
        if rec["metric"] != "sustained-summary":
            continue
        s = rec.get("sustained") or {}
        bad = [s.get(k) for k in ("crashes", "reloads", "wrongSaves")]
        inc = s.get("increasePct")
        if inc is None and s.get("beforeMedianMs") and s.get("afterMedianMs") is not None:
            inc = round((s["afterMedianMs"] / s["beforeMedianMs"] - 1) * 100, 1)  # PRD3 K7 식
        elapsed = s.get("elapsedS")
        skip = not_performed(rec["env"]["envId"], rec["path"])
        if skip:
            verdict = SKIP
        elif s.get("runs") is None or inc is None or elapsed is None or any(v is None for v in bad):
            verdict = NOREC
        elif s["runs"] < SUSTAINED_RUNS:
            verdict = FEW
        elif elapsed < SUSTAINED_MIN_S:  # 5분 연속 처리를 채우지 못함(안전 상한 등): 판정하지 않는다
            verdict = COND
        else:
            verdict = OK if (sum(bad) == 0 and inc <= INCREASE_MAX_PCT) else MISS
        out.append({"envId": rec["env"]["envId"], "path": rec["path"], "doc": rec["doc"], "start": rec["start"],
                    "end": rec["end"], "runs": s.get("runs"), "elapsedS": elapsed, "crashes": s.get("crashes"),
                    "reloads": s.get("reloads"), "wrongSaves": s.get("wrongSaves"), "increasePct": inc,
                    "maxMemoryBytes": s.get("maxMemoryBytes"), "batteryDelta": s.get("batteryDelta"),
                    "thermal": s.get("thermal") or "unmeasured",
                    "hidden": [s.get("hiddenStopped"), s.get("hiddenRecovered")],
                    "overload": [s.get("overloadStopped"), s.get("overloadRecovered")],
                    "verdict": verdict, "notPerformed": skip, "source": src})
    out.sort(key=lambda r: (r["envId"], r["path"], r["doc"], r["start"], r["end"], r["source"], r["runs"] or 0,
                            r["elapsedS"] or 0))
    return out


def transfer_rows(records: list[tuple[str, dict]]) -> list[dict]:
    out = []
    for src, rec in records:
        if rec["metric"] != "transfer":
            continue
        b, t = rec.get("bytes") or {}, rec.get("transfer") or {}
        limit = EXTRA_LIMITS.get(rec["path"])
        extra, model = b.get("extra"), b.get("model")
        added = None if extra is None or model is None else extra + model  # PRD3 K8 경로별 추가 전송량(모델 포함)
        auto, shown = t.get("autoModelDownloads"), t.get("sizeShownBeforeDownload")
        ok, err = bool(rec.get("ok")), rec.get("error")
        skip = not_performed(rec["env"]["envId"], rec["path"])
        if skip:
            verdict = SKIP
        elif not ok or err:  # 전송이 끝나지 않은 회차: 바이트가 부분·중복일 수 있어 상한과 대조하지 않는다
            verdict = FAILED_RUN
        elif limit is None:
            verdict = INFO
        elif added is None or auto is None or shown is None:
            verdict = NOREC
        else:
            verdict = OK if (added <= limit and auto == 0 and shown) else MISS
        out.append({"envId": rec["env"]["envId"], "path": rec["path"], "doc": rec["doc"], "app": b.get("app"),
                    "extra": extra, "model": model, "added": added, "limit": limit, "autoModelDownloads": auto,
                    "sizeShownBeforeDownload": shown, "ok": ok, "error": err, "verdict": verdict,
                    "notPerformed": skip, "source": src})
    out.sort(key=lambda r: (r["envId"], r["path"], r["doc"], r["source"], not r["ok"], r["error"] or "",
                            r["added"] or 0, r["extra"] or 0, r["model"] or 0, r["app"] or 0))
    return out


def transfer_index(records: list[tuple[str, dict]]) -> tuple[dict, dict]:
    """회차 연결용 전송량 색인: (envId, runId, rep, path) → bytes.total, (envId, runId, path) → bytes.total.
    transfer 기록을 download 기록보다 먼저 쓴다(같은 회차의 같은 값). 파일·줄 순서와 무관하게 결정적."""
    by_rep: dict[tuple, int] = {}
    by_run: dict[tuple, int] = {}
    for prio in ("transfer", "download"):
        for _, rec in sorted(records, key=lambda x: (x[0], serve.canonical_line(x[1]))):
            total = _get(rec, "bytes.total")
            if rec["metric"] != prio or total is None:
                continue
            env, run, path = rec["env"]["envId"], rec["runId"], rec["path"]
            by_rep.setdefault((env, run, rec.get("rep"), path), total)
            by_run.setdefault((env, run, path), total)
    return by_rep, by_run


def linked_bytes(rec: dict, index: tuple[dict, dict]) -> tuple[int | None, str]:
    """(전송량 바이트, 출처: own | rep | run | missing)."""
    own = _get(rec, "bytes.total")
    if own is not None:
        return own, "own"
    env, run, path = rec["env"]["envId"], rec["runId"], rec["path"]
    by_rep, by_run = index
    if rec.get("rep") is not None and (env, run, rec["rep"], path) in by_rep:
        return by_rep[(env, run, rec["rep"], path)], "rep"
    if (env, run, path) in by_run:
        return by_run[(env, run, path)], "run"
    return None, "missing"


def env_rows(records: list[tuple[str, dict]]) -> list[dict]:
    """환경별 §8.2 기록 항목 값(서로 다른 값 집합)과 누락 건수."""
    index = transfer_index(records)
    by_env: dict[str, list[tuple[str, dict]]] = {}
    for src, rec in records:
        by_env.setdefault(rec["env"]["envId"], []).append((src, rec))
    out = []
    for env in sorted(by_env):
        items = by_env[env]
        values, missing = {}, {}
        for label, dotted in RECORD_ITEMS.items():
            if label == "전송량":
                vals = [linked_bytes(r, index)[0] for _, r in items]
            else:
                vals = [_get(r, dotted) for _, r in items]
            values[label] = sorted({str(v) for v in vals if v is not None})[:6] if label not in ("시간", "전송량", "구간") \
                else None
            missing[label] = sum(1 for v in vals if v is None)
        links = [linked_bytes(r, index)[1] for _, r in items]
        bytes_link = {k: links.count(k) for k in ("own", "rep", "run", "missing")}
        out.append({"envId": env, "records": len(items), "values": values, "missing": missing,
                    "bytesLink": bytes_link, "sources": sorted({s for s, _ in items})})
    return out


def aggregate(raw_dir: Path) -> dict:
    records, files, rejected = load_raw(raw_dir)
    return {"inputs": files, "rejectedLines": rejected, "records": len(records),
            "targets": {"timingMs": TARGETS, "ratioMax": RATIO_MAX, "increaseMaxPct": INCREASE_MAX_PCT,
                        "extraLimitBytes": EXTRA_LIMITS, "extraLimitIncludesModel": True, "minReps": MIN_REPS,
                        "sustainedRuns": SUSTAINED_RUNS, "sustainedMinS": SUSTAINED_MIN_S},
            "notPerformed": [{"envId": e, "path": p, "reason": why} for (e, p), why in sorted(NOT_PERFORMED.items())],
            "environments": env_rows(records), "timing": build_rows(records),
            "sustained": sustained_rows(records), "transfer": transfer_rows(records)}


def _c(v):
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "예" if v else "아니오"
    if isinstance(v, list):
        return ", ".join(_c(x) for x in v) or "-"
    return str(v)


def render_md(agg: dict) -> str:
    L = ["# T38 집계표 (aggregate.py, 원자료만)", "",
         f"원자료 {agg['records']}건, 거부된 줄 {agg['rejectedLines']}건. 목표 미달은 '미달'로 적는다(DEC-266). "
         f"n<{MIN_REPS}는 '표본 부족'(통과로 세지 않음).", "", "## 입력", "", "| 파일 | 줄 | SHA-256 |", "|---|---|---|"]
    L += [f"| {f['file']} | {f['lines']} | {f['sha256']} |" for f in agg["inputs"]] or ["| (없음) | 0 | - |"]
    L += ["", "## 환경·기록 항목 (PRD3 §8.2)", "",
          "| 환경 | 기록 수 | " + " | ".join(RECORD_ITEMS) + " | 원자료 파일 |",
          "|---|---|" + "---|" * (len(RECORD_ITEMS) + 1)]
    for e in agg["environments"]:
        cells = []
        for label in RECORD_ITEMS:
            v, m = e["values"][label], e["missing"][label]
            txt = "있음" if v is None else (", ".join(v) or "-")
            if label == "전송량":
                bl = e["bytesLink"]
                txt += f" (기록 {bl['own']} · 회차 연결 {bl['rep']} · 실행 연결 {bl['run']})"
            cells.append(txt + (f" (누락 {m})" if m else ""))
        L.append(f"| {e['envId']} | {e['records']} | " + " | ".join(cells) + " | "
                 + ", ".join(e["sources"]) + " |")
    L += ["", "## 시간 (환경 × 경로 × 문서 × 구간 × 시점)", "",
          "| 환경 | 경로 | 문서 | 구간 | 시점 | 서버 상태 | 캐시 적중 | 기준 | n | 실패 | 중앙값 ms | 최댓값 ms | 목표 | 판정 "
          "| Railway 중앙값 ms | 기기/Railway 비(≤ 1.25) | 비 판정 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in agg["timing"]:
        fail = str(r["failures"]) + (f" ({', '.join(r['errors'])})" if r["errors"] else "")
        L.append(f"| {r['envId']} | {r['path']} | {r['doc']} | {r['start']}–{r['end']} | {r['metric']} | "
                 f"{_c(r['serverState'])} | {_c(r['cacheHit'])} | {_c(r['basis'])} | {r['n']} | {fail} | "
                 f"{_c(r['medianMs'])} | {_c(r['maxMs'])} | {r['target']} | {_verdict(r)} | "
                 f"{_c(r['railwayMedianMs'])} | {_c(r['ratio'])} | {r['ratioVerdict']} |")
    L += ["", "## 지속 실행 (PRD3 K7)", "",
          f"30회 이상이면서 활성 연속 처리 {SUSTAINED_MIN_S:g}초(5분) 이상일 때만 판정한다. 못 채우면 '{COND}'.", "",
          "| 환경 | 경로 | 문서 | 구간 | 회수 | 활성 처리 초 (≥ 300) | 강제 종료 | 새로고침 | 오저장 | 5분 증가율 % (≤ 50) "
          "| 최대 메모리 B | 배터리 변화 | 발열 | 숨김 중단·복구 | 과부하 중단·복구 | 판정 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in agg["sustained"]:
        L.append(f"| {r['envId']} | {r['path']} | {r['doc']} | {r['start']}–{r['end']} | {_c(r['runs'])} | "
                 f"{_c(r['elapsedS'])} | "
                 f"{_c(r['crashes'])} | {_c(r['reloads'])} | {_c(r['wrongSaves'])} | {_c(r['increasePct'])} | "
                 f"{_c(r['maxMemoryBytes']) if r['maxMemoryBytes'] is not None else '미측정'} | "
                 f"{_c(r['batteryDelta']) if r['batteryDelta'] is not None else '미측정'} | "
                 f"{'미측정' if r['thermal'] == 'unmeasured' else r['thermal']} | {_c(r['hidden'])} | "
                 f"{_c(r['overload'])} | {_verdict(r)} |")
    L += ["", "## 전송량 (PRD3 K8, 1 MB = 1,000,000 B)", "",
          "상한은 경로별 추가 전송량 전체(엔진·런타임 + 모델, 'INT8 포함')와 대조한다. 판정은 전송이 끝난 성공 회차만 "
          f"한다. 실패 회차(성공 '아니오' 또는 오류 있음)는 값을 참고로 남기고 '{FAILED_RUN}'로 적는다(충족·미달로 "
          "세지 않음).", "",
          "| 환경 | 경로 | 문서 | 성공 | 오류 | 앱 본체 B | 엔진·런타임 B | 모델 B | 추가 합계(모델 포함) B | 상한 B "
          "| 자동 모델 내려받기 | 내려받기 전 크기 표시 | 판정 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in agg["transfer"]:
        L.append(f"| {r['envId']} | {r['path']} | {r['doc']} | {_c(r['ok'])} | {_c(r['error'])} | "
                 f"{_c(r['app'])} | {_c(r['extra'])} | "
                 f"{_c(r['model'])} | {_c(r['added'])} | {_c(r['limit'])} | {_c(r['autoModelDownloads'])} | "
                 f"{_c(r['sizeShownBeforeDownload'])} | {_verdict(r)} |")
    skips = sorted({(e, p, why) for (e, p), why in NOT_PERFORMED.items()})
    L += ["", "## 미수행 (판정 제외)", "", "| 환경 | 경로 | 이유 |", "|---|---|---|"]
    L += [f"| {e} | {p} | {why} |" for e, p, why in skips]
    return "\n".join(L) + "\n"


def _verdict(r: dict) -> str:
    return f"{SKIP} ({r['notPerformed']})" if r.get("notPerformed") else r["verdict"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="T38 aggregate (raw only, deterministic)")
    ap.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    agg = aggregate(args.raw)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "aggregate.json").write_text(json.dumps(agg, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                             encoding="utf-8", newline="\n")
    (args.out / "aggregate.md").write_text(render_md(agg), encoding="utf-8", newline="\n")
    print(f"records={agg['records']} rejected={agg['rejectedLines']} rows={len(agg['timing'])} -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
