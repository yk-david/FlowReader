"""FlowReader 초기 상태(init / clean state) 점검. 읽기 전용이며 어떤 파일도 삭제·수정하지 않는다.

사용법 (Windows PowerShell 또는 Git Bash, 저장소 루트에서)
  backend/.venv/Scripts/python.exe scripts/init_check.py            # 기본 점검 (수 초)
  backend/.venv/Scripts/python.exe scripts/init_check.py --parser   # + 파서 검증 재현 (1–5쪽, 11쪽. 모델이 있으면 약 30초)
  backend/.venv/Scripts/python.exe scripts/init_check.py --write-baseline   # scripts/baseline.sha256이 없을 때만 새로 만듦
또는 scripts/init.ps1 (PowerShell).

상태 표기
  OK         확인됨
  WARN       문제는 아니지만 알아야 함 (예: git 저장소 아님)
  FAIL       기준점이 깨졌음 → 종료 코드 1
  NOT BUILT  아직 만들지 않은 T03 이후 환경 (정상). 실패로 세지 않음
  SKIP       실행하지 않음 (옵션 필요). 통과로 세지 않음
"""
import hashlib, json, os, platform, re, shutil, subprocess, sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
VENV_PY = ROOT / "backend" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
BASELINE = ROOT / "scripts" / "baseline.sha256"
COUNTS = {"OK": 0, "WARN": 0, "FAIL": 0, "NOT BUILT": 0, "SKIP": 0}


def say(status, msg):
    COUNTS[status] += 1
    print(f"  [{status:9}] {msg}")


def head(t):
    print(f"\n== {t}")


def run(cmd, cwd=ROOT, timeout=60):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return 99, str(e)


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


# ---------------------------------------------------------------- 1. 환경
def check_env():
    head("1. 환경 (OS · 셸 · 도구)")
    say("OK", f"OS {platform.platform()} · Python(실행 중) {platform.python_version()} · 셸 {os.environ.get('SHELL') or os.environ.get('ComSpec') or '?'}")
    for name, cmd in (("node", ["node", "--version"]), ("npm", ["npm", "--version"]), ("git", ["git", "--version"])):
        exe = shutil.which(name)
        if not exe:
            say("WARN" if name != "git" else "FAIL", f"{name} 없음")
            continue
        rc, out = run([exe, "--version"])
        say("OK" if rc == 0 else "WARN", f"{name} {out.strip().splitlines()[0] if out.strip() else '?'}")
    if VENV_PY.exists():
        rc, out = run([str(VENV_PY), "-c", "import sys;print(sys.version.split()[0])"])
        say("OK", f"backend/.venv 파이썬 {out.strip()}")
        rc, out = run([str(VENV_PY), "-c",
                       "import importlib.metadata as m,json;n=['docling','docling-core','docling-ibm-models','docling-parse','pypdfium2','torch','fastapi','uvicorn','pytest','playwright','reportlab'];"
                       "o={}\nfor x in n:\n try:o[x]=m.version(x)\n except Exception:o[x]=None\nprint(json.dumps(o))"])
        try:
            v = json.loads(out.strip().splitlines()[-1])
        except Exception:
            v = {}
            say("FAIL", "venv 패키지 조회 실패: " + out[-120:])
        if v.get("docling") == "2.157.0":
            say("OK", "docling 2.157.0 (검증된 버전)")
        else:
            say("FAIL", f"docling 버전 {v.get('docling')} — 검증된 버전은 2.157.0 (DECISION D-001)")
        say("OK" if v.get("pypdfium2") else "FAIL", f"pypdfium2 {v.get('pypdfium2')}")
        for k in ("fastapi", "uvicorn", "pytest", "playwright", "reportlab", "torch"):
            say("OK" if v.get(k) else "WARN", f"{k} {v.get(k)}")
        rc, out = run([str(VENV_PY), "-c", "import sys;print(sys.prefix!=sys.base_prefix)"])
        cfg = (ROOT / "backend/.venv/pyvenv.cfg").read_text(encoding="utf-8", errors="replace")
        if "include-system-site-packages = true" in cfg:
            say("WARN", "venv가 시스템 패키지를 공유함(system-site-packages). fastapi·pytest 등은 전역 설치에서 옴 → T03에서 requirements 고정 필요")
    else:
        say("FAIL", "backend/.venv 없음 — Docling 환경이 없다 (T02 산출물)")
    hf = Path.home() / ".cache/huggingface/hub"
    have = sorted(p.name for p in hf.glob("models--docling-project--*")) if hf.exists() else []
    say("OK" if len(have) >= 2 else "FAIL", f"Docling 모델 캐시 {len(have)}개: {', '.join(n.split('--')[-1] for n in have) or '없음'}")
    # T03 이후 (미구축)
    head("1b. T03 이후 환경 (미구축은 정상)")
    for p, label in (("backend/app", "백엔드 앱 (FastAPI)"), ("backend/tests", "백엔드 테스트"), ("frontend", "프런트엔드 (Vite)"),
                     ("frontend/node_modules", "node_modules")):
        say("OK" if (ROOT / p).exists() else "NOT BUILT", f"{label}: {p}")
    pw = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".cache"))) / "ms-playwright"
    chromium = list(pw.glob("chromium*")) if pw.exists() else []
    say("OK" if chromium else "NOT BUILT", "Playwright Chromium 브라우저 바이너리" + ("" if chromium else " (패키지만 있음. 설치 또는 시스템 Chrome/Edge 사용 여부는 T03에서 결정)"))
    check_run_commands()


# 실행 명령 절(T21, DEC-133): CLAUDE.md의 "# Run commands" 절 또는 HARNESS 문서의 제목에 "Run commands"가 든 절
RUN_CMDS_TITLE = "Run " + "commands"


def _heading_sections(text, needle):
    """코드 블록 밖 Markdown 제목 중 `needle`이 든 절의 본문 목록(다음 같은·상위 수준 제목 전까지)."""
    lines, out, fence = text.splitlines(), [], None
    heads = []
    for i, line in enumerate(lines):
        m = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if m:
            fence = m.group(1)[0] if fence is None else (None if m.group(1)[0] == fence else fence)
            continue
        h = re.match(r"^(#{1,6}) (.*)$", line) if fence is None else None
        if h:
            heads.append((i, len(h.group(1)), h.group(2)))
    for k, (i, lvl, title) in enumerate(heads):
        if needle not in title:
            continue
        end = next((j for j, l2, _ in heads[k + 1:] if l2 <= lvl), len(lines))
        out.append("\n".join(lines[i + 1:end]))
    return out


def check_run_commands():
    found = []
    if (ROOT / "CLAUDE.md").is_file():
        found += [("CLAUDE.md", b) for b in _heading_sections(read("CLAUDE.md"), RUN_CMDS_TITLE)]
    if (ROOT / HARNESS_DOC).is_file():
        found += [(HARNESS_DOC, b) for b in _heading_sections(read(HARNESS_DOC), RUN_CMDS_TITLE)]
    found = [(f, b) for f, b in found if b.strip()]
    where = ", ".join(sorted({f for f, _ in found}))
    if not found:
        say("FAIL", f"실행 명령 절({RUN_CMDS_TITLE}) 없음: CLAUDE.md와 {HARNESS_DOC} 어디에도 비어 있지 않은 절이 없음")
    elif any("미정" in b for _, b in found):
        say("NOT BUILT", f"실행 명령 절({RUN_CMDS_TITLE}, {where})에 '미정'이 남아 있음 (T03에서 채움)")
    else:
        say("OK", f"실행 명령 절({RUN_CMDS_TITLE}) 확정: {where}")


def _section(text, title):
    m = re.search(rf"^{re.escape(title)}\n(.*?)(?=^#{{1,2}} |\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


# PROGRESS `## 현재 작업 (WIP)` 절의 인계 필드 6종(DEC-261). scripts/start_check.py도 읽는다.
CURRENT_FIELDS = ("작업", "마지막 평가", "누적 전체 FAIL", "남은 항목·확인 주체", "증거", "다음 단계")
CURRENT_TASK_FIELD = CURRENT_FIELDS[0]


def current_work_fields(section_text):
    """현재 작업 절 본문에서 `- <필드>: 값` 줄(DEC-261 6종)을 {필드: 값}으로 읽는다. 같은 필드가 여럿이면 첫 줄."""
    out = {}
    for line in section_text.splitlines():
        m = re.match(r"^- ([^:]+):[ \t]*(.*)$", line.strip())
        if m and m.group(1).strip() in CURRENT_FIELDS:
            out.setdefault(m.group(1).strip(), m.group(2).strip())
    return out


# ---------------------------------------------------------------- 2. git
def check_git():
    head("2. Git")
    rc, out = run(["git", "rev-parse", "--is-inside-work-tree"])
    if rc != 0:
        say("WARN", "git 저장소가 아님 — 커밋 기준점 없음. 아래 파일 해시 기준점(scripts/baseline.sha256)으로 대체 점검")
        say("OK" if (ROOT / ".gitignore").exists() else "WARN", ".gitignore " + ("있음" if (ROOT / ".gitignore").exists() else "없음"))
        return
    rc, out = run(["git", "status", "--porcelain"])
    rc2, log = run(["git", "log", "--oneline", "-5"])
    say("OK", f"저장소 있음. 변경 {len(out.strip().splitlines())}건. 최근 커밋: {log.strip().splitlines()[0] if rc2 == 0 and log.strip() else '없음'}")


# ---------------------------------------------------------------- 3. 파일·문서
REQUIRED = ["CLAUDE.md", "docs/PRD.pdf", "flow_reader.pdf", "docs/ARCHITECTURE.md", "docs/PLAN.md", "docs/QUALITY.md",
            "docs/PROGRESS.md", "docs/DECISION.md", "docs/COMPOUND.md", "samples/sample-11p.pdf", "samples/sample-11p.answer.json", "samples/source/manuscript.json",
            "samples/README.md", "spike/s1_docling.py", "spike/out/compare_1_5.json", "spike/out/compare_6_10.json",
            "spike/out/compare_11_11.json", "scripts/init_check.py", "scripts/parser_repro.py"]
MUSTS = ["FR-001", "FR-002", "FR-003", "FR-004", "UI-001", "UI-002", "UI-003", "UI-004", "UI-005"]


PLAN_INDEX_MARKERS = ("요약", "선행", "연결", "지시서")
PLAN_SUMMARY_MAX = 200
_CIRCLED = re.compile("[\u2460-\u2473]")  # ①~⑳


def plan_index_problems(plan_text, progress_ids, tasks_dir):
    """PLAN §2 작업 목차 형식과 지시서 존재를 점검한다(T34, DEC-255). 문제 문장 목록을 돌려주며 빈 목록이면 OK.

    - §2 작업 항목(`### <ID> · 제목`부터 다음 `### `/`## ` 전까지)의 비어 있지 않은 줄은
      `- 요약:` `- 선행:` `- 연결:` `- 지시서:` 넷뿐이어야 한다(옛 `- 완료 조건:` 등 그 밖의 줄은 문제).
    - `- 요약:`·`- 연결:`·`- 지시서:`는 정확히 1개, `- 선행:`은 0~1개.
    - 요약은 200자 이하이고 ①~⑳와 "완료 조건"을 포함하지 않는다.
    - 지시서 줄의 `tasks/<ID>.md` 링크가 제목 ID와 같고 그 파일이 `tasks_dir`에 있다.
    - `progress_ids`의 작업(T00 제외)마다 `tasks_dir/<ID>.md`가 있다.
    파일은 읽기만 하며(존재 확인) 아무것도 쓰지 않는다.
    """
    tasks_dir = Path(tasks_dir)
    probs = []
    m = re.search(r"^## 2\. 작업 순서[^\n]*\n", plan_text, re.M)
    if not m:
        return ["PLAN: '## 2. 작업 순서' 절이 없음"]
    rest = plan_text[m.end():]
    n = re.search(r"^## ", rest, re.M)
    sec = rest[:n.start()] if n else rest
    items, cur = [], None
    for line in sec.splitlines():
        if line.startswith("### "):
            hm = re.match(r"^### (T\d{2}[a-z]?) · ", line)
            cur = {"id": hm.group(1), "lines": []} if hm else None  # `### 조건부` 등은 작업이 아니다
            if cur:
                items.append(cur)
            continue
        if cur is not None and line.strip():
            cur["lines"].append(line)
    if not items:
        probs.append("PLAN §2에 작업 항목이 없음")
    for it in items:
        tid, cnt, vals = it["id"], {k: 0 for k in PLAN_INDEX_MARKERS}, {}
        for line in it["lines"]:
            lm = re.match(r"^- (요약|선행|연결|지시서):[ \t]*(.*)$", line)
            if not lm:
                probs.append(f"{tid}: 허용 표지(요약·선행·연결·지시서) 밖 줄: {line.strip()[:40]!r}")
                continue
            cnt[lm.group(1)] += 1
            vals.setdefault(lm.group(1), lm.group(2).strip())
        for k in ("요약", "연결", "지시서"):
            if cnt[k] != 1:
                probs.append(f"{tid}: '- {k}:' 줄이 {cnt[k]}개 (정확히 1개여야 함)")
        if cnt["선행"] > 1:
            probs.append(f"{tid}: '- 선행:' 줄이 {cnt['선행']}개 (0~1개여야 함)")
        summ = vals.get("요약", "")
        if len(summ) > PLAN_SUMMARY_MAX:
            probs.append(f"{tid}: 요약 {len(summ)}자 ({PLAN_SUMMARY_MAX}자 초과)")
        if _CIRCLED.search(summ) or "완료 조건" in summ:
            probs.append(f"{tid}: 요약에 완료 조건 번호(①~⑳)나 '완료 조건' 낱말이 있음")
        if cnt["지시서"]:
            link_ids = re.findall(r"\]\((?:[^)]*/)?tasks/(T\d{2}[a-z]?)\.md\)", vals["지시서"])
            if not link_ids:
                probs.append(f"{tid}: 지시서 줄에 tasks/<ID>.md 링크가 없음")
            elif any(x != tid for x in link_ids):
                probs.append(f"{tid}: 지시서 링크 ID {link_ids}가 제목 ID와 다름")
            elif not (tasks_dir / f"{tid}.md").is_file():
                probs.append(f"{tid}: 지시서 링크 파일 docs/tasks/{tid}.md 없음")
    miss = [t for t in progress_ids if t != "T00" and not (tasks_dir / f"{t}.md").is_file()]
    if miss:
        probs.append(f"PROGRESS 작업 중 지시서(docs/tasks/<ID>.md) 없음: {miss}")
    return probs


def check_docs():
    head("3. 파일 존재 · 문서 정합성")
    missing = [p for p in REQUIRED if not (ROOT / p).exists()]
    say("FAIL" if missing else "OK", "필수 파일 " + (f"누락: {missing}" if missing else f"{len(REQUIRED)}개 모두 있음"))
    if missing:
        return
    say("OK" if (ROOT / "docs/PRD.pdf").read_bytes() == (ROOT / "flow_reader.pdf").read_bytes() else "FAIL", "docs/PRD.pdf == flow_reader.pdf (바이트 동일)")
    plan, prog, qual, claude, dec, arch = (read(p) for p in ("docs/PLAN.md", "docs/PROGRESS.md", "docs/QUALITY.md", "CLAUDE.md", "docs/DECISION.md", "docs/ARCHITECTURE.md"))

    # PROGRESS: 작업 상태, WIP
    rows = re.findall(r"^\| (T\d{2}[a-z]?) \| [^|]*\| ([a-z_]+)(?: \([^)]*\))? \|", prog, re.M)
    status = dict(rows)
    ip = [t for t, s in rows if s == "in_progress"]
    say("OK" if len(ip) <= 1 else "FAIL", f"WIP: in_progress {len(ip)}개 {ip}")
    cur_sec = _section(prog, "## 현재 작업 (WIP)")
    cur = cur_sec.strip().splitlines()
    fields = current_work_fields(cur_sec)
    # DEC-261: `- 작업:` 줄이 있으면 그 값으로 대조, 없으면 기존 방식(절 본문 전체)으로 대조(호환)
    cur_txt = fields[CURRENT_TASK_FIELD] if CURRENT_TASK_FIELD in fields else " ".join(cur)
    if ip:
        say("OK" if ip[0] in cur_txt else "FAIL", f"'현재 작업' 칸이 {ip[0]}와 일치: {cur_txt[:60]}")
        miss_f = [f for f in CURRENT_FIELDS if f not in fields]
        if miss_f:
            say("WARN", f"'현재 작업' 절 인계 필드(DEC-261) 누락: {miss_f}")
    else:
        say("OK" if cur_txt.startswith("없음") else "FAIL", f"in_progress 없음 ↔ '현재 작업' 칸: {cur_txt[:60]}")
    plan_ids = re.findall(r"^### (T\d{2}[a-z]?) ·", plan, re.M)
    say("OK" if set(plan_ids) == set(status) - {"T00"} else "FAIL", f"PLAN 작업 {len(plan_ids)}개 ↔ PROGRESS 표 {len(status) - ('T00' in status)}개 일치")
    probs = plan_index_problems(plan, list(status), ROOT / "docs" / "tasks")
    say("FAIL" if probs else "OK", "PLAN 목차 형식·지시서 존재(DEC-255): " + ("; ".join(probs) if probs else f"작업 항목 {len(plan_ids)}개 모두 맞음, PROGRESS 작업(T00 제외) 지시서 모두 있음"))
    done = [t for t, s in rows if s == "done"]
    say("OK", f"done: {done}")
    ev = _section(prog, "## 평가 기록 (Evaluator)")
    need_eval = [t for t in done if t not in ("T00", "T01", "T02")]
    miss_eval = [t for t in need_eval if f"### {t} ·" not in ev]
    say("FAIL" if miss_eval else "OK", "Evaluator 평가 기록(PROGRESS.md): " + (f"done인데 기록 없음 {miss_eval}" if miss_eval else f"T03 이후 done 작업 {need_eval} 모두 기록됨 (T01·T02는 Evaluator 도입 이전)"))
    pend = [t for t in ip if f"### {t} ·" in ev and "PASS" in ev.split(f"### {t} ·")[-1].splitlines()[0] and "FAIL" not in ev.split(f"### {t} ·")[-1].splitlines()[0]]
    if pend:
        say("WARN", f"전체 PASS 기록이 있는데 아직 in_progress: {pend} (Orchestrator가 done 처리할 차례)")

    # QUALITY 참조 무결성
    qids = set(re.findall(r"\| (Q-[A-Z0-9-]+) \|", qual))
    refs = set(re.findall(r"Q-[A-Z]+[A-Z0-9-]*", plan))
    bad = sorted(r for r in refs if not any(q == r or q.startswith(r.rstrip("-")) for q in qids))
    say("FAIL" if bad else "OK", f"QUALITY 검증 ID {len(qids)}개, PLAN이 참조하는 ID {len(refs)}개 중 정의 안 된 것: {bad or '없음'}")
    no_task = [m for m in MUSTS if m not in plan]
    no_q = [m for m in MUSTS if m.replace("-", "") .replace("FR", "FR").replace("UI", "UI") and not any(q.startswith("Q-" + m.replace("-", "")) for q in qids)]
    say("FAIL" if no_task or no_q else "OK", f"Must 9개: PLAN 추적 누락 {no_task or '없음'}, QUALITY 검증 누락 {no_q or '없음'}")

    # 낡은 서술 탐지
    stale = []
    if "T02" in done:
        if re.search(r"Docling / PyMuPDF \| 미설치", plan): stale.append("PLAN.md: Docling 미설치로 표시됨")
        if re.search(r"Docling[^\n]*아직 \*\*미설치\*\*|Docling·PyMuPDF·Playwright는 \*\*아직 미설치\*\*", arch): stale.append("ARCHITECTURE.md §8: Docling 미설치로 표시됨")
    if "T01" in done and "samples/sample-11p.pdf" in plan and re.search(r"11쪽 2단 예제 PDF[^\n]*\*\*없음\*\*", plan): stale.append("PLAN.md: 샘플 없음으로 표시됨")
    say("WARN" if stale else "OK", "낡은 서술: " + ("; ".join(stale) if stale else "없음"))

    # CLAUDE.md ∪ docs/HARNESS.md(CLAUDE.md가 @ import로 함께 로드) ↔ 워크플로우
    harness_doc = read(HARNESS_DOC) if (ROOT / HARNESS_DOC).is_file() else ""
    need = {"Planner → Generator → Evaluator": "워크플로우 순서", "WIP=1": "WIP=1", "3회 FAIL": "3회 FAIL 규칙", "PASS 이후에만": "PASS 이후에만 done"}
    miss = [v for k, v in need.items() if k not in claude and k not in harness_doc]
    say("FAIL" if miss else "OK", f"CLAUDE.md ∪ {HARNESS_DOC} 워크플로우 규칙 {'누락: ' + str(miss) if miss else '4종 모두 명시'}")
    if not (ROOT / "docs/tasks").exists():
        say("WARN", "docs/tasks/ 폴더 없음")
    else:
        files = [p.name for p in (ROOT / "docs/tasks").glob("*.md")]
        say("OK", f"docs/tasks/ 지시서 {len(files)}개")
    check_decisions(dec)


def check_decisions(dec):
    """DECISION.md 형식 점검: 8항목 형식·Status 값·ID 중복·목록 표와 본문 일치."""
    fields = ["Related Requirement", "Issue", "Options", "Decision", "Reason", "Impact", "Status"]
    parts = re.split(r"^### (DEC-\d{3})[^\n]*\n", dec, flags=re.M)
    ids = parts[1::2]
    bodies = parts[2::2]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    say("FAIL" if dup else "OK", f"DECISION 항목 {len(ids)}개, ID 중복: {dup or '없음'}")
    bad_fields, bad_status, bad_approved = [], [], []
    counts = {"확인 대기": 0, "승인": 0, "수정 필요": 0}
    for i, b in zip(ids, bodies):
        miss = [f for f in fields if not re.search(rf"^- \*\*{re.escape(f)}\*\*:", b, re.M)]
        if miss:
            bad_fields.append(f"{i}{miss}")
        m = re.search(r"^- \*\*Status\*\*: (확인 대기|승인|수정 필요)(.*)", b, re.M)
        if not m:
            bad_status.append(i)
        else:
            counts[m.group(1)] += 1
            if m.group(1) == "승인" and not re.match(r"\s*\(", m.group(2)):
                bad_approved.append(i)
    say("FAIL" if bad_fields else "OK", "DECISION 7개 필드(+ID) 누락: " + (", ".join(bad_fields) if bad_fields else "없음"))
    say("FAIL" if bad_status else "OK", "DECISION Status 값(확인 대기/승인/수정 필요): " + (f"잘못됨 {bad_status}" if bad_status else "모두 유효"))
    say("FAIL" if bad_approved else "OK", "DECISION '승인'에 승인자·일자 표기: " + (f"누락 {bad_approved}" if bad_approved else "모두 있음"))
    idx = set(re.findall(r"^\| (DEC-\d{3}) \|", dec, re.M))
    only_idx, only_body = sorted(idx - set(ids)), sorted(set(ids) - idx)
    say("FAIL" if only_idx or only_body else "OK", f"DECISION 목록 표 ↔ 본문 일치 (표에만 {only_idx or '없음'}, 본문에만 {only_body or '없음'})")
    nums = sorted(int(i[4:]) for i in ids)
    gaps = [n for n in range(1, nums[-1]) if n not in nums]
    say("OK", f"DECISION Status 집계 {counts}, 결번 {['DEC-%03d' % g for g in gaps] or '없음'} (DEC-012는 의도된 결번)")
    unexpected = [g for g in gaps if g != 12]
    if unexpected:
        say("WARN", f"예상 밖의 결번: {['DEC-%03d' % g for g in unexpected]}")


# ---------------------------------------------------------------- 3b. 개발 하네스 (T20, DEC-118~121)
# 표식·목록은 이 상수만 고치면 된다. 공유 구간 표식은 docs/tasks/T20.md 정의를 따른다.
ROLES = ("planner", "generator-frontend", "generator-backend", "evaluator-static", "evaluator-unit", "evaluator-e2e")
RETIRED_ROLE_FILES = ("orchestrator", "generator", "evaluator")
SIBLINGS = {"generator": ("generator-frontend", "generator-backend"),
            "evaluator": ("evaluator-static", "evaluator-unit", "evaluator-e2e")}
SHARED_OPEN, SHARED_CLOSE = "<!-- shared:{group} -->", "<!-- /shared:{group} -->"
ROLE_RULES = {"planner": ["in_progress", "구현 코드"], "generator": ["재작업", "Docling", "COMPOUND"],
              "evaluator": ["NOT TESTED", "라운드"]}
FORBIDDEN_TOOLS = ("Agent", "Task")  # Task는 Agent 도구의 옛 이름
# 역할 본문에 남으면 안 되는 지시(T20 ①): 강제 설정·고정 시작·공통 본문 Read 지시
# 폐지한 하네스 폴더(DEC-124). 검사 코드 자신이 검출되지 않도록 이름을 나눠 둔다.
RETIRED_HARNESS_DIR = "docs/" + "harness"
FORBIDDEN_BODY = (r"(?<![A-Za-z])hooks?(?![A-Za-z])", r"settings\.json", r"--agent(?![A-Za-z-])", re.escape(RETIRED_HARNESS_DIR + "/"))
# 메인 세션 절차 문서(DEC-125): CLAUDE.md가 단독 줄 @import로 불러온다
HARNESS_DOC = "docs/HARNESS.md"
HARNESS_IMPORT_LINE = "@" + HARNESS_DOC
# 세션 인수인계(T-ID 없는 하네스 보강, 2026-12-11): 누락·불일치는 WARN만 (다른 작업을 막지 않는다)
HANDOFF_DOC = "docs/HANDOFF.md"
HANDOFF_IMPORT_LINE = "@" + HANDOFF_DOC
HANDOFF_MAX_LINES = 40
HANDOFF_CURRENT_PREFIX = "- 현재 작업:"
CLAUDE_MAX_LINES = 100
RETURN_STATUSES = ("PASS", "FAIL", "PARTIAL", "CONFLICT", "STOPPED_FAIL_LIMIT", "STOPPED_APPROVAL",
                   "STOPPED_PLANNER", "STOPPED_ROUTING", "INVALID_ARGS")
HARNESS_DOC_PHRASES = ("resume_hint", "해시 대조")
WORKFLOW = ".claude/workflows/task-pipeline.js"
FORBIDDEN_PROJECT_PATHS = (".claude/settings.json", ".claude/hooks")
# 퇴역한 이전 실행기. 검사 코드 자신이 검출되지 않도록 이름을 나눠 둔다.
RETIRED_RUNNER = "open" + "code"
RETIRED_RUNNER_CONFIG = RETIRED_RUNNER + ".jsonc"
RETIRED_RUNNER_COMMIT = "8ab19f3"
# 퇴역 기록으로 허용하는 문구: "<이름> 퇴역"(조사 허용)과 보존 커밋을 적은 줄
RETIRED_ALLOWED = re.compile(RETIRED_RUNNER + r"\s*(실행기)?\s*(은|는|을|를|의)?\s*퇴역", re.I)
ACTIVE_DOCS = ("CLAUDE.md", "README.md", HARNESS_DOC, ".claude/agents", ".claude/workflows",
               "scripts/init_check.py", "scripts/init.ps1", "init.sh", "scripts/start_check.py")


def _frontmatter(text):
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    return m.group(1) if m else None


def _fm_tools(fm):
    """tools: 한 줄(쉼표 구분)과 YAML 목록 형식을 모두 읽는다."""
    m = re.search(r"^tools:[ \t]*(.*)$", fm, re.M)
    if not m:
        return []
    if m.group(1).strip():
        return [t.strip().strip("'\"") for t in m.group(1).strip().strip("[]").split(",") if t.strip()]
    rest = fm[m.end():].splitlines()
    out = []
    for line in rest[1:] if rest and not rest[0].strip() else rest:
        lm = re.match(r"^\s+-\s*(.+)$", line)
        if not lm:
            break
        out.append(lm.group(1).strip().strip("'\""))
    return out


def _shared(text, group):
    o, c = SHARED_OPEN.format(group=group), SHARED_CLOSE.format(group=group)
    if text.count(o) != 1 or text.count(c) != 1 or text.index(o) > text.index(c):
        return None
    return text[text.index(o) + len(o):text.index(c)]


def _import_lines(text, target=None):
    """코드 블록(``` · ~~~ 펜스, 4칸 들여쓰기) 밖에서 import 줄과 정확히 같은 단독 줄의 줄 번호."""
    target = target or HARNESS_IMPORT_LINE
    out, fence = [], None
    for n, line in enumerate(text.splitlines(), 1):
        st = line.strip()
        m = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if m:
            if fence is None:
                fence = m.group(1)[0]
            elif m.group(1)[0] == fence:
                fence = None
            continue
        if fence is None and st == target and not re.match(r"^( {4}|\t)", line):
            out.append(n)
    return out


def _active_files():
    out = []
    for p in ACTIVE_DOCS:
        q = ROOT / p
        if q.is_file():
            out.append(q)
        elif q.is_dir():
            out += sorted(x for x in q.rglob("*") if x.is_file())
    return out


def check_harness():
    head("3b. 개발 하네스 (메인 세션 Orchestrator · 전문 6역할 · task-pipeline)")
    agents = ROOT / ".claude/agents"
    present = sorted(p.stem for p in agents.glob("*.md")) if agents.is_dir() else []
    extra, missing = sorted(set(present) - set(ROLES)), sorted(set(ROLES) - set(present))
    say("FAIL" if extra or missing else "OK",
        f".claude/agents 역할 {len(present)}개: 6역할만 (누락 {missing or '없음'}, 목록 밖 {extra or '없음'})")
    old = [n for n in RETIRED_ROLE_FILES if (agents / f"{n}.md").exists()]
    say("FAIL" if old else "OK", f"옛 역할 파일 {[f'{n}.md' for n in RETIRED_ROLE_FILES]} 부재: " + (f"남아 있음 {old}" if old else "없음"))
    texts, tools = {}, {}
    for a in ROLES:
        f = agents / f"{a}.md"
        if not f.exists():
            continue
        t = texts[a] = f.read_text(encoding="utf-8")
        fm = _frontmatter(t)
        if fm is None:
            say("FAIL", f"agent {a}: frontmatter 없음")
            continue
        tools[a] = _fm_tools(fm)
        keys = re.findall(r"^([A-Za-z_-]+):", fm, re.M)
        body = t[t.index("---", 3) + 3:]
        kind = a.split("-")[0]
        probs = []
        if f"name: {a}" not in fm.splitlines():
            probs.append("name 불일치")
        if "description" not in keys:
            probs.append("description 없음")
        if not tools[a]:
            probs.append("tools 없음")
        if "model" in keys:
            probs.append("model 지정")
        bad_tools = [x for x in tools[a] if x.split("(")[0].strip() in FORBIDDEN_TOOLS]
        if bad_tools:
            probs.append(f"재위임 도구 {bad_tools}")
        miss_rules = [m for m in ROLE_RULES[kind] if m not in body]
        if miss_rules:
            probs.append(f"핵심 규칙 누락 {miss_rules}")
        bad_body = [pat for pat in FORBIDDEN_BODY if re.search(pat, body, re.I)]
        if bad_body:
            probs.append(f"금지 문구 {bad_body}")
        say("FAIL" if probs else "OK", f"agent {a}: frontmatter(name·description·tools, model 0, Agent 0), 핵심 규칙 {ROLE_RULES[kind]}, 금지 문구 0"
            + (f" — {'; '.join(probs)}" if probs else ""))
    if "planner" in tools and all(a in tools for a in SIBLINGS["evaluator"]):
        ok = "Bash" not in tools["planner"] and all("Bash" in tools[a] for a in SIBLINGS["evaluator"])
        say("OK" if ok else "FAIL", f"도구: planner Bash 제외 [{', '.join(tools['planner'])}], evaluator 3종 Bash 포함")
    else:
        say("FAIL", "도구 노출 비교 불가 (planner 또는 evaluator 3종의 tools를 읽지 못함)")
    for group, members in SIBLINGS.items():
        parts = {a: _shared(texts[a], group) if a in texts else None for a in members}
        bad = [a for a, v in parts.items() if not v or not v.strip()]
        if bad:
            say("FAIL", f"공유 구간 {SHARED_OPEN.format(group=group)}: 없음·중복·빈 구간 {bad}")
            continue
        same = len(set(parts.values())) == 1
        say("OK" if same else "FAIL", f"공유 구간 {group} ({len(members)}개 파일) 글자 단위 동일: " + ("예" if same else "아니오 — 형제 본문이 어긋남"))
    hd = ROOT / RETIRED_HARNESS_DIR
    say("FAIL" if hd.exists() else "OK", f"폐지한 {RETIRED_HARNESS_DIR}/ 부재(DEC-124): " + ("남아 있음" if hd.exists() else "없음"))
    hdoc = ROOT / HARNESS_DOC
    say("OK" if hdoc.is_file() else "FAIL", f"{HARNESS_DOC} " + ("있음" if hdoc.is_file() else "없음"))
    claude_text = read("CLAUDE.md") if (ROOT / "CLAUDE.md").is_file() else ""
    n_lines = len(claude_text.splitlines())
    say("FAIL" if n_lines > CLAUDE_MAX_LINES else "OK", f"CLAUDE.md 줄 수 {n_lines} (상한 {CLAUDE_MAX_LINES})")
    imp = _import_lines(claude_text)
    say("OK" if imp else "FAIL", f"CLAUDE.md 코드 블록·백틱 밖 단독 줄 {HARNESS_IMPORT_LINE}: " + (f"{imp}행" if imp else "없음"))
    check_handoff(claude_text)
    htext = hdoc.read_text(encoding="utf-8") if hdoc.is_file() else ""
    miss_st = [s for s in RETURN_STATUSES if not ("`" + s + "`") in htext]
    say("FAIL" if miss_st else "OK", f"{HARNESS_DOC} 반환 상태 {len(RETURN_STATUSES)}종(백틱 표기): " + (f"누락 {miss_st}" if miss_st else "모두 있음"))
    miss_ph = [s for s in HARNESS_DOC_PHRASES if s not in htext]
    say("FAIL" if miss_ph else "OK", f"{HARNESS_DOC} 재개·실행 전후 확인 문구 {list(HARNESS_DOC_PHRASES)}: " + (f"누락 {miss_ph}" if miss_ph else "모두 있음"))
    self_path = ROOT / "scripts/init_check.py"
    refs = []
    for f in _active_files():
        if f.resolve() == self_path.resolve():
            continue
        try:
            for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if RETIRED_HARNESS_DIR + "/" in line:
                    refs.append(f"{f.relative_to(ROOT).as_posix()}:{n}")
        except OSError:
            continue
    say("FAIL" if refs else "OK", f"활성 문서의 {RETIRED_HARNESS_DIR}/ 참조: " + (", ".join(refs[:10]) if refs else "0"))
    say("OK" if (ROOT / WORKFLOW).is_file() else "FAIL", f"workflow {WORKFLOW} " + ("있음" if (ROOT / WORKFLOW).is_file() else "없음"))
    made = [p for p in FORBIDDEN_PROJECT_PATHS if (ROOT / p).exists()]
    say("FAIL" if made else "OK", f"프로젝트 강제 설정 {list(FORBIDDEN_PROJECT_PATHS)} 부재: " + (f"있음 {made}" if made else "없음"))
    cfg = ROOT / RETIRED_RUNNER_CONFIG
    say("FAIL" if cfg.exists() else "OK", "이전 실행기 설정 파일 부재: " + ("남아 있음" if cfg.exists() else "없음"))
    rc, _ = run(["git", "cat-file", "-e", f"{RETIRED_RUNNER_COMMIT}:{RETIRED_RUNNER_CONFIG}"])
    say("OK" if rc == 0 else "WARN", f"이전 실행기 마지막 구성이 커밋 {RETIRED_RUNNER_COMMIT}에 보존: " + ("확인" if rc == 0 else "확인 못 함"))
    hits = []
    for f in _active_files():
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for n, line in enumerate(lines, 1):
            if RETIRED_RUNNER_COMMIT in line:
                continue
            if RETIRED_RUNNER in RETIRED_ALLOWED.sub("", line).lower():
                hits.append(f"{f.relative_to(ROOT).as_posix()}:{n}")
    say("FAIL" if hits else "OK", f"활성 실행 안내 {len(_active_files())}개 파일의 이전 실행기 참조(퇴역 기록 제외): " + (", ".join(hits[:10]) if hits else "0"))
    check_taskmap()


def check_handoff(claude_text):
    """인수인계 문서: 존재·줄 수·현재 작업 줄 ↔ PROGRESS in_progress·CLAUDE.md import. 모두 WARN까지만."""
    imp = _import_lines(claude_text, HANDOFF_IMPORT_LINE)
    say("OK" if imp else "WARN", f"CLAUDE.md 코드 블록·백틱 밖 단독 줄 {HANDOFF_IMPORT_LINE}: " + (f"{imp}행" if imp else "없음"))
    f = ROOT / HANDOFF_DOC
    if not f.is_file():
        say("WARN", f"{HANDOFF_DOC} 없음 — 다른 기기 세션이 이어 받을 인수인계가 없다 (메인 세션이 세션 종료·작업 상태 변경 때 작성)")
        return
    say("OK", f"{HANDOFF_DOC} 있음")
    text = f.read_text(encoding="utf-8")
    n = len(text.splitlines())
    say("WARN" if n > HANDOFF_MAX_LINES else "OK", f"{HANDOFF_DOC} 줄 수 {n} (상한 {HANDOFF_MAX_LINES})")
    prog = ROOT / "docs/PROGRESS.md"
    rows = re.findall(r"^\| (T\d{2}[a-z]?) \| [^|]*\| ([a-z_]+)(?: \([^)]*\))? \|", prog.read_text(encoding="utf-8"), re.M) if prog.is_file() else []
    ip = {t for t, s in rows if s == "in_progress"}
    cur = [ln.strip() for ln in text.splitlines() if ln.strip().startswith(HANDOFF_CURRENT_PREFIX)]
    if len(cur) != 1:
        say("WARN", f"{HANDOFF_DOC} '{HANDOFF_CURRENT_PREFIX}' 줄이 정확히 1개가 아님 ({len(cur)}개) — PROGRESS in_progress {sorted(ip)}와 대조 못 함")
        return
    val = cur[0][len(HANDOFF_CURRENT_PREFIX):].strip()
    ids = set(re.findall(r"(?<![A-Za-z0-9])T\d{2}[a-z]?(?![A-Za-z0-9])", val))
    if not ids and not val.startswith("없음"):
        say("WARN", f"{HANDOFF_DOC} 현재 작업 줄을 해석 못 함: '{val[:60]}' (작업 ID 또는 '없음' 필요) — PROGRESS in_progress {sorted(ip)}")
        return
    say("OK" if ids == ip else "WARN", f"{HANDOFF_DOC} 현재 작업 {sorted(ids)} ↔ PROGRESS in_progress {sorted(ip)}: " + ("일치" if ids == ip else "불일치 (HANDOFF 갱신 필요)"))


# 작업 지도(T21, DEC-134): 낡음은 WARN만 (다른 작업의 평가를 막지 않는다)
TASKMAP_SCRIPT = "scripts/build_taskmap.py"


def check_taskmap():
    script = ROOT / TASKMAP_SCRIPT
    if not script.is_file():
        say("NOT BUILT", f"작업 지도 생성기 {TASKMAP_SCRIPT} 없음")
        return
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("flowreader_build_taskmap", script)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        code, msg = mod.check(ROOT / "docs/PLAN.md", ROOT / "docs/PROGRESS.md", ROOT / "docs/taskmap.html")
    except Exception as e:  # 해석 오류(TaskmapError)·읽기 오류 모두 WARN
        say("WARN", f"작업 지도 docs/taskmap.html 확인 불가 — 해석 오류: {e}")
        return
    say("OK" if code == 0 else "WARN", "작업 지도 docs/taskmap.html: " + ("PLAN·PROGRESS와 일치" if code == 0
        else f"낡음 또는 없음 — {TASKMAP_SCRIPT}로 다시 생성 ({msg})"))


# ---------------------------------------------------------------- 4. 기준점
def baseline_files():
    out = ["flow_reader.pdf", "docs/PRD.pdf"]
    for pat in ("samples/*.pdf", "samples/invalid/*.pdf", "samples/*.json", "samples/source/manuscript.json", "spike/out/*.json"):
        out += sorted(str(p.relative_to(ROOT)).replace("\\", "/") for p in ROOT.glob(pat))
    # .gitignore가 제외한 파일(사용자 개인 테스트용 PDF 등)은 보호 후보에서 뺀다.
    import subprocess
    # 텍스트 모드는 Windows에서 줄바꿈을 CRLF로 바꾸므로 바이트로 보낸다.
    r = subprocess.run(["git", "check-ignore", "--stdin"], cwd=ROOT, input="\n".join(out).encode("utf-8"), capture_output=True)
    ignored = set(r.stdout.decode("utf-8", "replace").splitlines()) if r.returncode in (0, 1) else set()
    return sorted(set(out) - ignored)


def check_baseline(write=False):
    head("4. 검증 기준점 (보호 대상 파일 해시)")
    if write:
        if BASELINE.exists():
            say("WARN", "baseline.sha256이 이미 있어 덮어쓰지 않음 (직접 지운 뒤 다시 실행)")
        else:
            with open(BASELINE, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(f"{sha(p)}  {p}\n" for p in baseline_files()))
            say("OK", f"baseline.sha256 새로 작성 ({len(baseline_files())}개 파일)")
    if not BASELINE.exists():
        say("WARN", "scripts/baseline.sha256 없음 — --write-baseline으로 한 번 만든다")
        return
    entries = [l.split("  ", 1) for l in BASELINE.read_text(encoding="utf-8").splitlines() if l.strip()]
    bad = []
    for h, p in entries:
        if not (ROOT / p).exists():
            bad.append(f"{p} (없음)")
        elif sha(p) != h:
            bad.append(f"{p} (내용 변경)")
    say("FAIL" if bad else "OK", f"보호 대상 {len(entries)}개 " + ("변경/누락: " + "; ".join(bad) if bad else "모두 기준점과 동일 (PRD·샘플·정답표·원고·spike 결과)"))
    new = sorted(set(baseline_files()) - {p for _, p in entries})
    if new:
        say("WARN", f"기준점에 없는 새 보호 후보 파일: {new}")


# ---------------------------------------------------------------- 5. T01·T02 완료 조건 재확인
def check_t01_t02():
    head("5. T01 · T02 완료 조건 재확인")
    key = json.loads(read("samples/sample-11p.answer.json"))
    say("OK" if key["document"]["totalPages"] == 11 and len(key["blocks"]) == 76 and len(key["figurePairs"]) == 3 else "FAIL",
        f"T01 정답표: 쪽 {key['document']['totalPages']}, 블록 {len(key['blocks'])}, 그림쌍 {len(key['figurePairs'])} (기대 11/76/3)")
    rc, out = run([str(VENV_PY if VENV_PY.exists() else sys.executable), "-I", "samples/tools/verify_sample.py"])
    say("OK" if rc == 0 else "FAIL", "T01 verify_sample.py (쪽수·텍스트층·칸 위치·그림): " + ("통과" if rc == 0 else out[-150:]))
    ak = (ROOT / "samples/sample-11p.answer.json").stat().st_mtime
    first_parse = min((p.stat().st_mtime for p in (ROOT / "spike/out").glob("docling_*.json")), default=None)
    if first_parse is None:
        say("FAIL", "spike/out에 파서 출력이 없음")
    else:
        say("OK" if ak < first_parse else "FAIL", "T01 ③ 정답표 작성 시각 < 첫 파서 출력 시각 (독립성): " +
            ("정답표가 먼저" if ak < first_parse else "순서 위반 — 정답표가 파서 출력보다 나중에 수정됨"))
    allok = True
    for s, e in ((1, 5), (6, 10), (11, 11)):
        c = json.loads(read(f"spike/out/compare_{s}_{e}.json"))
        i = json.loads(read(f"spike/out/docling_{s}_{e}.json"))["info"]
        ok = c["exactOrderMatch"] and not c["missing"] and not c["extra"] and i["inputPages"] == i["docPages"] == e - s + 1 \
            and c["pictures"]["expected"] == c["pictures"]["got"]
        allok &= ok
        say("OK" if ok else "FAIL", f"T02 저장된 결과 {s}–{e}쪽: 텍스트 {c['gotTextBlocks']}/{c['expectedTextBlocks']} 정확 일치, 입력 {i['inputPages']}쪽 == 처리 {i['docPages']}쪽, 그림 {c['pictures']['got']}/{c['pictures']['expected']}")
    (say("OK", "T02 완료 조건(저장 결과 기준) 충족") if allok else say("FAIL", "T02 저장 결과가 완료 조건과 다름"))


def check_parser(do):
    head("6. 파서 검증 재현 (선택)")
    if not do:
        say("SKIP", "실행 안 함 (--parser 필요). 저장된 결과만 확인했으며, 이번 세션에서 파서를 다시 돌린 것이 아님")
        return
    if not VENV_PY.exists():
        say("FAIL", "venv 없음")
        return
    for s, e in ((1, 5), (11, 11)):
        rc, out = run([str(VENV_PY), "scripts/parser_repro.py", str(s), str(e)], timeout=900)
        line = next((l for l in out.splitlines() if l.startswith("RESULT ")), None)
        if rc != 0 or not line:
            say("FAIL", f"{s}–{e}쪽 재현 실패: {out[-200:]}")
            continue
        r = json.loads(line[7:])
        say("OK" if r["pass"] else "FAIL", f"{s}–{e}쪽 재현: 텍스트 {r['gotTextBlocks']}/{r['expectedTextBlocks']} 정확일치={r['exactOrderMatch']}, 입력 {r['inputPages']}쪽==처리 {r['docPages']}쪽, 그림 {r['pictures']}/{r['expectedPictures']}, {r['convertSec']}초")


def main():
    args = set(sys.argv[1:])
    print(f"FlowReader init 점검 — {ROOT}")
    check_env()
    check_git()
    check_docs()
    check_harness()
    check_baseline(write="--write-baseline" in args)
    check_t01_t02()
    check_parser("--parser" in args)
    print("\n== 요약  " + "  ".join(f"{k} {v}" for k, v in COUNTS.items()))
    print("판정:", "기준점 깨짐 (FAIL 있음)" if COUNTS["FAIL"] else "기준점 유지 (다음 작업 착수 가능)" + (" — 단, 파서 재현은 실행하지 않음" if "--parser" not in args else ""))
    sys.exit(1 if COUNTS["FAIL"] else 0)


if __name__ == "__main__":
    main()
