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
    say("OK" if (ROOT / "CLAUDE.md").exists() and "미정" not in _section(read("CLAUDE.md"), "# Run commands") else "NOT BUILT",
        "CLAUDE.md Run commands 확정 여부 (미정이면 T03에서 채움)")


def _section(text, title):
    m = re.search(rf"^{re.escape(title)}\n(.*?)(?=^#{{1,2}} |\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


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
            "docs/PROGRESS.md", "docs/DECISION.md", "docs/COMPOUND.md", ".claude/agents/planner.md", ".claude/agents/generator.md",
            ".claude/agents/evaluator.md", "samples/sample-11p.pdf", "samples/sample-11p.answer.json", "samples/source/manuscript.json",
            "samples/README.md", "spike/s1_docling.py", "spike/out/compare_1_5.json", "spike/out/compare_6_10.json",
            "spike/out/compare_11_11.json", "scripts/init_check.py", "scripts/parser_repro.py"]
MUSTS = ["FR-001", "FR-002", "FR-003", "FR-004", "UI-001", "UI-002", "UI-003", "UI-004", "UI-005"]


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
    cur = _section(prog, "## 현재 작업 (WIP)").strip().splitlines()
    cur_txt = " ".join(cur)
    if ip:
        say("OK" if ip[0] in cur_txt else "FAIL", f"'현재 작업' 칸이 {ip[0]}와 일치: {cur_txt[:60]}")
    else:
        say("OK" if cur_txt.startswith("없음") else "FAIL", f"in_progress 없음 ↔ '현재 작업' 칸: {cur_txt[:60]}")
    plan_ids = re.findall(r"^### (T\d{2}[a-z]?) ·", plan, re.M)
    say("OK" if set(plan_ids) == set(status) - {"T00"} else "FAIL", f"PLAN 작업 {len(plan_ids)}개 ↔ PROGRESS 표 {len(status) - ('T00' in status)}개 일치")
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
        if "### T02 ·" in plan and "완료" not in re.search(r"### T02 ·[^\n]*", plan).group(0): stale.append("PLAN.md: T02 제목에 완료 표시 없음")
        if re.search(r"Docling[^\n]*아직 \*\*미설치\*\*|Docling·PyMuPDF·Playwright는 \*\*아직 미설치\*\*", arch): stale.append("ARCHITECTURE.md §8: Docling 미설치로 표시됨")
    if "T01" in done and "samples/sample-11p.pdf" in plan and re.search(r"11쪽 2단 예제 PDF[^\n]*\*\*없음\*\*", plan): stale.append("PLAN.md: 샘플 없음으로 표시됨")
    say("WARN" if stale else "OK", "낡은 서술: " + ("; ".join(stale) if stale else "없음"))

    # CLAUDE.md ↔ 워크플로우
    need = {"Planner → Generator → Evaluator": "워크플로우 순서", "WIP=1": "WIP=1", "3회 FAIL": "3회 FAIL 규칙", "PASS 이후에만": "PASS 이후에만 done"}
    miss = [v for k, v in need.items() if k not in claude]
    say("FAIL" if miss else "OK", f"CLAUDE.md 워크플로우 규칙 {'누락: ' + str(miss) if miss else '4종 모두 명시'}")
    for a, must in (("planner", ["in_progress", "구현 코드"]), ("generator", ["재작업", "Docling", "COMPOUND"]), ("evaluator", ["NOT TESTED", "라운드"])):
        t = read(f".claude/agents/{a}.md")
        fm = re.match(r"---\n(.*?)\n---", t, re.S)
        ok = bool(fm) and f"name: {a}" in fm.group(1) and "tools:" in fm.group(1) and all(m in t for m in must)
        say("OK" if ok else "FAIL", f"subagent {a}: frontmatter(name·tools) 및 핵심 규칙 {must}")
    tools = {a: re.search(r"tools: (.*)", read(f".claude/agents/{a}.md")).group(1) for a in ("planner", "generator", "evaluator")}
    say("OK" if "Bash" not in tools["planner"] and "Bash" in tools["evaluator"] else "WARN", f"도구 권한 planner[{tools['planner']}] evaluator[{tools['evaluator']}]")
    if not (ROOT / "docs/tasks").exists():
        say("WARN", "docs/tasks/ 폴더 없음")
    else:
        files = [p.name for p in (ROOT / "docs/tasks").glob("*.md")]
        say("OK", f"docs/tasks/ 지시서 {len(files)}개 (T03 이전이므로 0개가 정상)")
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
    check_baseline(write="--write-baseline" in args)
    check_t01_t02()
    check_parser("--parser" in args)
    print("\n== 요약  " + "  ".join(f"{k} {v}" for k, v in COUNTS.items()))
    print("판정:", "기준점 깨짐 (FAIL 있음)" if COUNTS["FAIL"] else "기준점 유지 (다음 작업 착수 가능)" + (" — 단, 파서 재현은 실행하지 않음" if "--parser" not in args else ""))
    sys.exit(1 if COUNTS["FAIL"] else 0)


if __name__ == "__main__":
    main()
