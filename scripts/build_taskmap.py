"""FlowReader 작업 지도(docs/taskmap.html) 생성기 (T21, DEC-134). Python 3.11 표준 라이브러리만 쓴다.

입력은 두 개뿐이다.
  - docs/PROGRESS.md 의 `## 작업 상태` 표 (ID · 작업 · 상태 · 연결 검증 · 비고)
  - docs/PLAN.md 의 `## 2. 작업 순서` 절(작업 목차, DEC-255)의 `### T.. · 제목` 작업 항목과 그 아래
    `- 요약:` `- 연결:` `- 선행:` `- 지시서:` 줄. 그 밖의 글머리(옛 `- 완료 조건:` 등)는 읽지 않는다.
    범위·완료 조건의 정본은 지시서 docs/tasks/<ID>.md이며 작업 지도는 지시서 경로만 글자로 보인다.

사용법 (저장소 루트에서)
  python scripts/build_taskmap.py            # docs/taskmap.html 작성
  python scripts/build_taskmap.py --check    # 쓰지 않고 비교: 같으면 0, 다르거나 없으면 1
  --plan PATH --progress PATH --out PATH     # 입력·출력 경로 (테스트용)
해석 오류는 종료 코드 2와 이유를 표준 오류로 낸다.

출력은 결정적이다(생성 시각·해시·임의 값 없음). 같은 입력이면 바이트가 같다.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PLAN = ROOT / "docs" / "PLAN.md"
DEFAULT_PROGRESS = ROOT / "docs" / "PROGRESS.md"
DEFAULT_OUT = ROOT / "docs" / "taskmap.html"

STATUSES = ("todo", "in_progress", "blocked", "done")
PLAN_KEYS = (("summary", "요약"), ("links", "연결"), ("deps_raw", "선행"), ("brief", "지시서"))
TASK_ID = r"T\d{2}[a-z]?"
# 검증 ID 토큰: Q-로 시작하는 대문자·숫자 조각들 + 선택적 숫자 꼬리(~b 범위 또는 /b/c 목록)
VERIFY_TOKEN = re.compile(r"Q-[A-Z0-9]+(?:-[A-Z0-9]+)*(?:~\d+|(?:/\d+)+)?")


class TaskmapError(Exception):
    """입력 해석 오류 (종료 코드 2)."""


def _section(text, heading_re):
    """`heading_re`에 맞는 `## ` 제목 줄 다음부터 다음 `## ` 제목 전까지."""
    m = re.search(heading_re, text, re.M)
    if not m:
        return None
    rest = text[m.end():]
    n = re.search(r"^## ", rest, re.M)
    return rest[:n.start()] if n else rest


# ---------------------------------------------------------------- 검증 ID 추출
def expand_verify_ids(cell):
    """연결 검증 칸에서 Q- 토큰을 뽑아 숫자 꼬리(~ 범위, / 목록)를 펼친다. 정렬·중복 제거한 목록."""
    out = set()
    for tok in VERIFY_TOKEN.findall(cell):
        m = re.fullmatch(r"(.*?)(\d+)((?:~\d+)|(?:/\d+)+)?", tok)
        if not m or not m.group(3):
            out.add(tok)
            continue
        prefix, first, tail = m.group(1), m.group(2), m.group(3)
        width = len(first)
        if tail.startswith("~"):
            a, b = int(first), int(tail[1:])
            if b < a:
                raise TaskmapError(f"검증 ID 범위가 거꾸로임: {tok}")
            nums = range(a, b + 1)
        else:
            nums = [int(first)] + [int(x) for x in tail[1:].split("/")]
        for n in nums:
            out.add(f"{prefix}{str(n).zfill(width)}")
    return sorted(out)


# ---------------------------------------------------------------- PROGRESS
def parse_progress(text):
    sec = _section(text, r"^## 작업 상태[^\n]*\n")
    if sec is None:
        raise TaskmapError("PROGRESS: '## 작업 상태' 절이 없음")
    rows = []
    seen = set()
    for line in sec.splitlines():
        if not re.match(rf"^\| ({TASK_ID}) \|", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 5:
            raise TaskmapError(f"PROGRESS: 칸 수가 5가 아님 ({len(cells)}): {cells[0]}")
        tid, title, status_cell, verify, note = cells
        sm = re.fullmatch(r"([a-z_]+)(?: \([^)]*\))?", status_cell)
        status = sm.group(1) if sm else status_cell
        if status not in STATUSES:
            raise TaskmapError(f"PROGRESS: {tid}의 상태 '{status_cell}'는 {list(STATUSES)} 중 하나가 아님")
        if tid in seen:
            raise TaskmapError(f"PROGRESS: 작업 {tid} 행이 중복됨")
        seen.add(tid)
        rows.append({"id": tid, "title": title, "status": status, "verify_raw": verify, "note": note})
    if not rows:
        raise TaskmapError("PROGRESS: 작업 상태 표에 작업 행이 없음")
    return rows


# ---------------------------------------------------------------- PLAN
def parse_plan(text):
    sec = _section(text, r"^## 2\. 작업 순서[^\n]*\n")
    if sec is None:
        raise TaskmapError("PLAN: '## 2. 작업 순서' 절이 없음")
    tasks = []
    cur = None
    for line in sec.splitlines():
        if line.startswith("### "):
            m = re.match(rf"^### ({TASK_ID}) · (.*)$", line)
            if m:
                if any(t["id"] == m.group(1) for t in tasks):
                    raise TaskmapError(f"PLAN: 작업 {m.group(1)} 절이 중복됨")
                cur = {"id": m.group(1), "plan_title": m.group(2).strip(), "plan": {k: "" for k, _ in PLAN_KEYS},
                       "has_deps": False}
                tasks.append(cur)
            else:
                cur = None  # `### 조건부` 등은 작업이 아니다
            continue
        if cur is None:
            continue
        for key, label in PLAN_KEYS:
            m = re.match(rf"^- {re.escape(label)}:[ \t]*(.*)$", line)
            if m:
                if key == "deps_raw":
                    if cur["has_deps"]:
                        raise TaskmapError(f"PLAN: {cur['id']}에 '- 선행:' 줄이 두 개 이상")
                    cur["has_deps"] = True
                if not cur["plan"][key]:
                    cur["plan"][key] = m.group(1).strip()
                break
    return tasks


def _explicit_deps(tid, raw):
    raw = raw.strip()
    if raw.startswith("없음"):
        return []
    ids = re.findall(rf"(?<![A-Za-z0-9]){TASK_ID}(?![A-Za-z0-9])", raw)
    if not ids:
        raise TaskmapError(f"PLAN: {tid}의 '- 선행:' 줄을 해석할 수 없음: {raw!r}")
    out = []
    for i in ids:
        if i not in out:
            out.append(i)
    return out


# ---------------------------------------------------------------- 모델
def build_data(plan_text, progress_text):
    rows = parse_progress(progress_text)
    plan_tasks = parse_plan(plan_text)
    prog = {r["id"]: r for r in rows}
    plan_ids = [t["id"] for t in plan_tasks]
    only_plan = sorted(set(plan_ids) - set(prog))
    only_prog = sorted(set(prog) - set(plan_ids) - {"T00"})
    if only_plan or only_prog:
        raise TaskmapError(f"PLAN 작업과 PROGRESS 표 불일치 (PLAN에만 {only_plan or '없음'}, PROGRESS에만 {only_prog or '없음'})")

    order = (["T00"] if "T00" in prog else []) + plan_ids
    known = set(order)
    plan_by_id = {t["id"]: t for t in plan_tasks}
    tasks = []
    for idx, tid in enumerate(order):
        r = prog[tid]
        pt = plan_by_id.get(tid)
        if pt is None:  # T00: PLAN 절 없음
            plan = {k: "" for k, _ in PLAN_KEYS}
            deps = []
        else:
            plan = dict(pt["plan"])
            if pt["has_deps"]:
                ids = _explicit_deps(tid, plan["deps_raw"])
                bad = [i for i in ids if i not in known]
                if bad:
                    raise TaskmapError(f"PLAN: {tid}의 선행 {bad}가 PLAN·PROGRESS에 없음")
                if tid in ids:
                    raise TaskmapError(f"PLAN: {tid}가 자기 자신을 선행으로 가짐")
                deps = [{"id": i, "source": "명시"} for i in ids]
            else:
                pi = plan_ids.index(tid)
                deps = [{"id": plan_ids[pi - 1], "source": "순서"}] if pi > 0 else []
        tasks.append({
            "id": tid, "title": r["title"], "status": r["status"], "verify_raw": r["verify_raw"],
            "verify_ids": expand_verify_ids(r["verify_raw"]), "note": r["note"],
            "plan": plan, "deps": deps,
        })
    _check_acyclic(tasks)
    verify_ids = sorted({v for t in tasks for v in t["verify_ids"]})
    edges = []
    for t in tasks:
        for d in t["deps"]:
            edges.append({"from": d["id"], "to": t["id"], "kind": "선행", "source": d["source"]})
    for t in tasks:
        for v in t["verify_ids"]:
            edges.append({"from": t["id"], "to": v, "kind": "검증"})
    return {"tasks": tasks, "verify_ids": verify_ids, "edges": edges}


def _check_acyclic(tasks):
    deps = {t["id"]: [d["id"] for d in t["deps"]] for t in tasks}
    state = {}

    def visit(n, path):
        if state.get(n) == 2:
            return
        if state.get(n) == 1:
            raise TaskmapError(f"선행 관계에 순환이 있음: {' → '.join(path + [n])}")
        state[n] = 1
        for d in deps.get(n, []):
            visit(d, path + [n])
        state[n] = 2

    for t in tasks:
        visit(t["id"], [])


# ---------------------------------------------------------------- HTML
def _json_for_script(data):
    s = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return s.replace("</", "<\\/").replace("<!--", "\\u003c!--")


def build_html(plan_text, progress_text):
    data = build_data(plan_text, progress_text)
    return HTML_TEMPLATE.replace("__TASKMAP_DATA__", _json_for_script(data))


def check(plan=DEFAULT_PLAN, progress=DEFAULT_PROGRESS, out=DEFAULT_OUT):
    """`--check`와 같은 비교. (0, 메시지) 일치 / (1, 메시지) 불일치·없음. 해석 오류는 TaskmapError."""
    html = build_html(Path(plan).read_text(encoding="utf-8"), Path(progress).read_text(encoding="utf-8"))
    out = Path(out)
    if not out.is_file():
        return 1, f"{out} 없음"
    if out.read_bytes() != html.encode("utf-8"):
        return 1, f"{out}가 PLAN·PROGRESS와 다름 (다시 생성 필요)"
    return 0, f"{out}가 PLAN·PROGRESS와 일치"


def main(argv=None):
    ap = argparse.ArgumentParser(description="FlowReader 작업 지도 생성 (DEC-134)")
    ap.add_argument("--check", action="store_true", help="쓰지 않고 기존 파일과 바이트 비교 (같으면 0, 다르거나 없으면 1)")
    ap.add_argument("--plan", default=str(DEFAULT_PLAN))
    ap.add_argument("--progress", default=str(DEFAULT_PROGRESS))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    a = ap.parse_args(argv)
    try:
        if a.check:
            code, msg = check(a.plan, a.progress, a.out)
            print(msg)
            return code
        html = build_html(Path(a.plan).read_text(encoding="utf-8"), Path(a.progress).read_text(encoding="utf-8"))
    except TaskmapError as e:
        print(f"해석 오류: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"해석 오류: 입력을 읽을 수 없음: {e}", file=sys.stderr)
        return 2
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(html)
    print(f"작성: {a.out}")
    return 0


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FlowReader 작업 지도</title>
<style>
:root { --bg:#f6f7f9; --grid:#e2e5ea; --ink:#1d2330; --muted:#5a6270; --card:#ffffff; --line:#8a93a3;
  --accent:#1f5fbf; --done:#2e7d32; --ip:#b45309; --blocked:#b3261e; --todo:#5a6270; }
* { box-sizing: border-box; }
html, body { margin:0; height:100%; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color:var(--ink); background:var(--bg); }
body { display:flex; flex-direction:column; }
header { padding:8px 12px; border-bottom:1px solid var(--grid); background:#fff; display:flex; flex-wrap:wrap; gap:8px 16px; align-items:center; }
header h1 { font-size:16px; margin:0; }
header fieldset { border:0; margin:0; padding:0; display:flex; flex-wrap:wrap; gap:4px 10px; align-items:center; font-size:13px; }
header legend { float:left; margin-right:6px; font-weight:600; }
header button { min-width:36px; min-height:32px; font-size:14px; }
#main { flex:1; display:flex; min-height:0; position:relative; }
#viewport { flex:1; position:relative; overflow:hidden; cursor:grab; touch-action:none;
  background-color:var(--bg);
  background-image: linear-gradient(var(--grid) 1px, transparent 1px), linear-gradient(90deg, var(--grid) 1px, transparent 1px);
  background-size: 24px 24px; }
#viewport.dragging { cursor:grabbing; }
#world { position:absolute; left:0; top:0; transform-origin:0 0; }
#edges { position:absolute; left:0; top:0; overflow:visible; pointer-events:none; }
#edges path { fill:none; stroke:var(--line); stroke-width:1.6; }
#edges path.dep-explicit { stroke:#3b4252; stroke-width:2; }
#edges path.dep-order { stroke:#3b4252; stroke-width:1.6; stroke-dasharray:6 5; }
#edges path.verify { stroke:#9aa3b2; stroke-width:0.9; }
#edges path.hl { stroke:var(--accent); stroke-width:3; }
#edges path.dim { opacity:0.15; }
#edges polygon.arrowhead { fill:#3b4252; } #edges polygon.arrowhead.hl { fill:var(--accent); } #edges polygon.arrowhead.dim { opacity:0.15; }
.node { position:absolute; background:var(--card); border:1px solid #c5cad3; border-radius:8px; cursor:pointer; user-select:none; }
.node:focus { outline:3px solid var(--accent); outline-offset:2px; }
.node.task { width:200px; height:74px; padding:6px 8px; font-size:12px; overflow:hidden; }
.node.task .tid { font-weight:700; font-size:13px; }
.node.task .ttl { display:block; margin-top:2px; line-height:1.3; max-height:2.6em; overflow:hidden; }
.badge { display:inline-block; margin-left:6px; padding:0 6px; border-radius:9px; font-size:11px; border:1px solid currentColor; }
.badge.s-done { color:var(--done); } .badge.s-in_progress { color:var(--ip); font-weight:700; }
.badge.s-blocked { color:var(--blocked); font-weight:700; } .badge.s-todo { color:var(--todo); }
.node.task.s-in_progress { border:2px solid var(--ip); } .node.task.s-blocked { border:2px dashed var(--blocked); }
.node.verify { height:24px; padding:3px 10px; border-radius:12px; font-size:11px; white-space:nowrap; background:#eef2f8; }
.node.sel { box-shadow:0 0 0 3px var(--accent); }
.node.hidden { display:none; }
#detail { width:340px; max-width:90vw; border-left:1px solid var(--grid); background:#fff; overflow:auto; padding:10px 12px; font-size:13px; }
#detail[hidden] { display:none; }
#detail h2 { font-size:15px; margin:0 0 6px; }
#detail dt { font-weight:600; margin-top:8px; color:var(--muted); }
#detail dd { margin:2px 0 0; white-space:pre-wrap; word-break:break-word; }
#legend { font-size:12px; color:var(--muted); padding:6px 12px; border-top:1px solid var(--grid); background:#fff; }
#legend span.k { display:inline-block; width:28px; border-top:2px solid #3b4252; vertical-align:middle; margin:0 4px; }
#legend span.k.order { border-top-style:dashed; } #legend span.k.ver { border-top:1px solid #9aa3b2; }
details#table { padding:6px 12px; background:#fff; border-top:1px solid var(--grid); font-size:12px; max-height:40vh; overflow:auto; }
details#table table { border-collapse:collapse; }
details#table th, details#table td { border:1px solid var(--grid); padding:2px 6px; text-align:left; vertical-align:top; }
@media (max-width: 600px) { #detail { position:absolute; right:0; top:0; bottom:0; width:88vw; box-shadow:-4px 0 12px rgba(0,0,0,.15); } }
</style>
</head>
<body>
<header>
  <h1>FlowReader 작업 지도</h1>
  <fieldset id="filters"><legend>상태</legend></fieldset>
  <label><input type="checkbox" id="hideVerify"> 검증 노드 숨기기</label>
  <span>
    <button type="button" id="zoomIn" aria-label="확대">+</button>
    <button type="button" id="zoomOut" aria-label="축소">−</button>
    <button type="button" id="zoomFit">맞춤</button>
  </span>
</header>
<div id="main">
  <div id="viewport" aria-label="작업 지도 캔버스">
    <div id="world"><svg id="edges" aria-hidden="true"></svg></div>
  </div>
  <aside id="detail" hidden aria-live="polite"></aside>
</div>
<div id="legend">
  <span>상태는 글자 배지로 표시: todo(할 일) · in_progress(진행 중) · blocked(대기) · done(완료).</span>
  <span><span class="k"></span>선행(명시)</span>
  <span><span class="k order"></span>선행(순서)</span>
  <span><span class="k ver"></span>검증 ID</span>
  <span>순서 연결선은 실제 의존이 아닐 수 있음(DEC-134).</span>
</div>
<details id="table"><summary>작업 목록 (글자 표)</summary>
  <table><thead><tr><th>ID</th><th>상태</th><th>선행</th><th>검증 ID</th></tr></thead><tbody id="tableBody"></tbody></table>
</details>
<script type="application/json" id="taskmap-data">__TASKMAP_DATA__</script>
<script>
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById("taskmap-data").textContent);
  var STATUS_KO = { todo: "할 일", in_progress: "진행 중", blocked: "대기", done: "완료" };
  var TW = 200, TH = 74, COLW = 250, ROWH = 100, VH = 32, PAD = 40;
  var world = document.getElementById("world"), svg = document.getElementById("edges");
  var SVGNS = svg.namespaceURI;
  var viewport = document.getElementById("viewport"), detail = document.getElementById("detail");
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  // ---- 결정적 배치: 작업은 선행 깊이별 열, 같은 열은 PLAN 순서별 행. 검증 ID는 오른쪽 열(문자열 정렬)
  var byId = {}; DATA.tasks.forEach(function (t) { byId[t.id] = t; });
  var depth = {};
  function d(id) { if (depth[id] != null) return depth[id]; var t = byId[id], m = 0;
    t.deps.forEach(function (x) { m = Math.max(m, d(x.id) + 1); }); depth[id] = m; return m; }
  var colRows = {}, pos = {}, maxCol = 0;
  DATA.tasks.forEach(function (t) { var c = d(t.id); maxCol = Math.max(maxCol, c);
    var r = colRows[c] || 0; colRows[c] = r + 1; pos[t.id] = { x: PAD + c * COLW, y: PAD + r * ROWH, w: TW, h: TH }; });
  var vx = PAD + (maxCol + 1) * COLW + 120;
  DATA.verify_ids.forEach(function (v, i) { pos[v] = { x: vx, y: PAD + i * VH, w: 170, h: 24 }; });
  var worldW = vx + 240, worldH = PAD * 2 + Math.max(Object.keys(colRows).reduce(function (a, k) { return Math.max(a, colRows[k]); }, 0) * ROWH, DATA.verify_ids.length * VH);
  world.style.width = worldW + "px"; world.style.height = worldH + "px";
  svg.setAttribute("width", worldW); svg.setAttribute("height", worldH);

  // ---- 노드
  var nodes = {};
  function addNode(id, kind, build) {
    var n = el("div", "node " + kind); n.tabIndex = 0; n.setAttribute("role", "button"); n.dataset.id = id; n.dataset.kind = kind;
    var p = pos[id]; n.style.left = p.x + "px"; n.style.top = p.y + "px"; if (kind === "verify") n.style.minWidth = "0";
    build(n); world.appendChild(n); nodes[id] = n;
    n.addEventListener("click", function (ev) { ev.stopPropagation(); select(id); });
    n.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); select(id); } });
  }
  DATA.tasks.forEach(function (t) {
    addNode(t.id, "task", function (n) {
      n.classList.add("s-" + t.status); n.dataset.status = t.status;
      var top = el("div"); top.appendChild(el("span", "tid", t.id)); top.appendChild(el("span", "badge s-" + t.status, t.status));
      n.appendChild(top); n.appendChild(el("span", "ttl", t.title));
      n.setAttribute("aria-label", t.id + " " + t.status + " (" + STATUS_KO[t.status] + ") " + t.title);
    });
  });
  DATA.verify_ids.forEach(function (v) { addNode(v, "verify", function (n) { n.textContent = v; n.setAttribute("aria-label", "검증 " + v); }); });

  // ---- 연결선 (SVG 곡선)
  var paths = [], heads = [];
  DATA.edges.forEach(function (e, i) {
    var a = pos[e.from], b = pos[e.to], p = document.createElementNS(SVGNS, "path");
    var x1 = a.x + a.w, y1 = a.y + a.h / 2, x2 = b.x, y2 = b.y + b.h / 2;
    if (e.kind === "선행" && x2 <= x1) { x1 = a.x + a.w / 2; y1 = a.y + a.h; x2 = b.x + b.w / 2; y2 = b.y;
      p.setAttribute("d", "M" + x1 + "," + y1 + " C" + x1 + "," + (y1 + 30) + " " + x2 + "," + (y2 - 30) + " " + x2 + "," + y2);
    } else { var mx = (x1 + x2) / 2;
      p.setAttribute("d", "M" + x1 + "," + y1 + " C" + mx + "," + y1 + " " + mx + "," + y2 + " " + x2 + "," + y2); }
    var cls = e.kind === "검증" ? "verify" : (e.source === "명시" ? "dep-explicit" : "dep-order");
    p.setAttribute("class", "edge " + cls); p.dataset.from = e.from; p.dataset.to = e.to; p.dataset.kind = e.kind; p.dataset.index = String(i);
    svg.appendChild(p); paths.push(p);
    if (e.kind === "선행") { // 화살촉: 끝점에서 마지막 제어점 반대 방향으로 그린 삼각형 (연결선 수에는 세지 않음)
      var seg = p.getAttribute("d").split(" "), c2 = seg[2].split(","), ex = x2, ey = y2;
      var dx = ex - Number(c2[0]), dy = ey - Number(c2[1]), len = Math.sqrt(dx * dx + dy * dy) || 1; dx /= len; dy /= len;
      var ax = ex - dx * 9, ay = ey - dy * 9, px = -dy * 4.5, py = dx * 4.5, head = document.createElementNS(SVGNS, "polygon");
      head.setAttribute("points", ex + "," + ey + " " + (ax + px) + "," + (ay + py) + " " + (ax - px) + "," + (ay - py));
      head.setAttribute("class", "arrowhead"); head.dataset.from = e.from; head.dataset.to = e.to; svg.appendChild(head); heads.push(head);
    }
  });

  // ---- 상세 패널
  var selected = null;
  function row(dl, k, v) { dl.appendChild(el("dt", null, k)); dl.appendChild(el("dd", null, v === "" || v == null ? "(없음)" : v)); }
  function select(id) {
    if (selected && nodes[selected]) nodes[selected].classList.remove("sel");
    selected = id; nodes[id].classList.add("sel");
    paths.concat(heads).forEach(function (p) { var on = p.dataset.from === id || p.dataset.to === id; p.classList.toggle("hl", on); p.classList.toggle("dim", !on); });
    detail.replaceChildren(); detail.hidden = false;
    var close = el("button", null, "닫기"); close.type = "button"; close.addEventListener("click", clearSel); detail.appendChild(close);
    var t = byId[id], dl = el("dl");
    if (t) {
      detail.appendChild(el("h2", null, t.id + " · " + t.title));
      row(dl, "ID", t.id); row(dl, "상태", t.status + " (" + STATUS_KO[t.status] + ")"); row(dl, "제목", t.title); row(dl, "비고", t.note);
      if (t.id === "T00") row(dl, "PLAN", "PLAN 절 없음");
      row(dl, "PLAN 요약", t.plan.summary);
      row(dl, "연결(PLAN 원문)", t.plan.links); row(dl, "연결 검증(PROGRESS 원문)", t.verify_raw);
      row(dl, "선행", t.deps.length ? t.deps.map(function (x) { return x.id + " (" + x.source + ")"; }).join(", ") : "없음");
      row(dl, "선행 줄 원문", t.plan.deps_raw);
      row(dl, "지시서", t.plan.brief);
      row(dl, "검증 ID", t.verify_ids.join(", "));
    } else {
      detail.appendChild(el("h2", null, id));
      row(dl, "종류", "검증 ID"); row(dl, "연결된 작업", DATA.tasks.filter(function (x) { return x.verify_ids.indexOf(id) >= 0; }).map(function (x) { return x.id; }).join(", "));
    }
    detail.appendChild(dl);
  }
  function clearSel() { if (selected && nodes[selected]) nodes[selected].classList.remove("sel"); selected = null; detail.hidden = true;
    paths.concat(heads).forEach(function (p) { p.classList.remove("hl"); p.classList.remove("dim"); }); }

  // ---- 필터
  var shown = { todo: true, in_progress: true, blocked: true, done: true };
  var fs = document.getElementById("filters");
  ["todo", "in_progress", "blocked", "done"].forEach(function (s) {
    var lab = el("label"), cb = el("input"); cb.type = "checkbox"; cb.checked = true; cb.dataset.status = s;
    cb.addEventListener("change", function () { shown[s] = cb.checked; applyFilter(); });
    lab.appendChild(cb); lab.appendChild(document.createTextNode(" " + s + " (" + STATUS_KO[s] + ")")); fs.appendChild(lab);
  });
  var hideVerify = document.getElementById("hideVerify");
  hideVerify.addEventListener("change", applyFilter);
  function visible(id) { var t = byId[id]; return t ? shown[t.status] : !hideVerify.checked; }
  function applyFilter() {
    Object.keys(nodes).forEach(function (id) { nodes[id].classList.toggle("hidden", !visible(id)); });
    paths.concat(heads).forEach(function (p) { p.style.display = visible(p.dataset.from) && visible(p.dataset.to) ? "" : "none"; });
  }

  // ---- 글자 표
  var tb = document.getElementById("tableBody");
  DATA.tasks.forEach(function (t) { var tr = el("tr");
    tr.appendChild(el("td", null, t.id)); tr.appendChild(el("td", null, t.status));
    tr.appendChild(el("td", null, t.deps.map(function (x) { return x.id + "(" + x.source + ")"; }).join(", ") || "없음"));
    tr.appendChild(el("td", null, t.verify_ids.join(", ") || "–")); tb.appendChild(tr); });

  // ---- 이동·확대
  var view = { x: 0, y: 0, s: 1 };
  function apply() { world.style.transform = "translate(" + view.x + "px," + view.y + "px) scale(" + view.s + ")"; }
  function zoomAt(f, cx, cy) { var s = Math.min(3, Math.max(0.15, view.s * f)); var k = s / view.s;
    view.x = cx - (cx - view.x) * k; view.y = cy - (cy - view.y) * k; view.s = s; apply(); }
  function fit() { var r = viewport.getBoundingClientRect(); var s = Math.min(r.width / worldW, r.height / worldH, 1);
    view.s = Math.max(0.15, s); view.x = (r.width - worldW * view.s) / 2; view.y = 8; apply(); }
  document.getElementById("zoomIn").addEventListener("click", function () { var r = viewport.getBoundingClientRect(); zoomAt(1.2, r.width / 2, r.height / 2); });
  document.getElementById("zoomOut").addEventListener("click", function () { var r = viewport.getBoundingClientRect(); zoomAt(1 / 1.2, r.width / 2, r.height / 2); });
  document.getElementById("zoomFit").addEventListener("click", fit);
  viewport.addEventListener("wheel", function (ev) { ev.preventDefault(); var r = viewport.getBoundingClientRect();
    zoomAt(ev.deltaY < 0 ? 1.1 : 1 / 1.1, ev.clientX - r.left, ev.clientY - r.top); }, { passive: false });
  var drag = null;
  viewport.addEventListener("pointerdown", function (ev) { if (ev.target.closest && ev.target.closest(".node")) return;
    drag = { x: ev.clientX, y: ev.clientY, vx: view.x, vy: view.y }; viewport.classList.add("dragging"); viewport.setPointerCapture(ev.pointerId); });
  viewport.addEventListener("pointermove", function (ev) { if (!drag) return; view.x = drag.vx + ev.clientX - drag.x; view.y = drag.vy + ev.clientY - drag.y; apply(); });
  function endDrag() { drag = null; viewport.classList.remove("dragging"); }
  viewport.addEventListener("pointerup", endDrag); viewport.addEventListener("pointercancel", endDrag);
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") clearSel(); });
  fit();
})();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    sys.exit(main())
