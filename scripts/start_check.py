"""FlowReader 시작 점검 (T18, DEC-259). 루트 `./init.sh --check`가 부르는 읽기 전용 진입점이다.

사용법 (저장소 루트에서, macOS·Linux·WSL2)
  ./init.sh --check                                   # 권장 (쓰기·네트워크를 막는 환경 변수를 함께 설정)
  backend/.venv/bin/python -B scripts/start_check.py --check

확인하는 것: 환경 종류, backend/.venv Python·Docling 버전, Node·npm, frontend/node_modules, 시스템 Google Chrome,
Docling 모델 캐시(설치 여부만), 보호 해시·문서 정합성(scripts/init_check.py의 check_docs·check_harness·
check_baseline(write=False)만 재사용), 포트 8000·5173·4173·8011~8015(정보), 현재 작업·다음 단계.

하지 않는 것: 파일 쓰기, 패키지·모델 설치, 네트워크, 테스트, 서버 기동, 포트 열기·해제, 샘플 검증 스크립트·
파서 재현·기준 해시 생성(init_check의 환경·T01/T02·파서 검사 함수는 부르지 않는다). 외부 명령은 ALLOWED 허용 목록만 실행한다(재사용 검사 안의 명령도 같은 목록으로 막는다).

상태 표기는 init_check와 같다(OK / WARN / FAIL / NOT BUILT / SKIP). 포트·현재 작업 줄은 정보이며 집계하지 않는다.
종료 코드: FAIL 0개 0, 1개 이상 1, 사용법 오류 2.
"""
import os
import sys

sys.dont_write_bytecode = True  # 재사용 모듈을 불러올 때 __pycache__를 만들지 않는다

import contextlib
import importlib.util
import io
import platform
import plistlib
import re
import shutil
import subprocess
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
VENV_PY = ROOT / "backend" / ".venv" / "bin" / "python"
INIT_CHECK = ROOT / "scripts" / "init_check.py"
DOCLING_VERSION = "2.157.0"
PORTS = (8000, 5173, 4173, 8011, 8012, 8013, 8014, 8015)
PORT_FREE, PORT_BUSY, PORT_UNKNOWN = "비어 있음", "사용 중", "확인 불가"
STATUSES = ("OK", "WARN", "FAIL", "NOT BUILT", "SKIP")
NO_WIP_MSG = "진행 중 작업 없음 — `docs/PLAN.md` 목차와 `docs/PROGRESS.md` 작업 상태 표를 확인"
CACHE_NOTE = "설치 여부만 확인, 변환 성공 판정 아님"
USAGE = """사용법: ./init.sh --check

  --check   읽기 전용 시작 점검(환경·도구·시스템 Chrome·Docling 캐시·보호 해시·문서·포트·현재 작업)
            파일 쓰기·설치·네트워크·테스트·서버 기동은 하지 않는다.
종료 코드: 0 FAIL 없음 · 1 FAIL 있음 · 2 사용법 오류(검사 안 함)"""

CHROME_MAC_APPS = ("/Applications/Google Chrome.app", "~/Applications/Google Chrome.app")
CHROME_LINUX_NAMES = ("google-chrome", "google-chrome-stable")
CHROME_LINUX_FIXED = "/opt/google/chrome/chrome"
CHROMIUM_NAMES = ("chromium", "chromium-browser")
WSL_WINDOWS_CHROME = ("/mnt/c/Program Files/Google/Chrome/Application/chrome.exe",
                      "/mnt/c/Program Files (x86)/Google/Chrome/Application/chrome.exe")
PLAYWRIGHT_DIRS = ("~/.cache/ms-playwright", "~/Library/Caches/ms-playwright")

PREP_VENV = {
    "macOS": "README '로컬에서 시작하기' 1절 macOS: `python3.11 -m venv backend/.venv` → "
             "`backend/.venv/bin/python -m pip install -r backend/requirements-dev.txt`",
    "Linux": "HARNESS §8(DEC-248): `uv python install 3.11` → `uv venv --python 3.11 backend/.venv` → "
             "`uv pip install --python backend/.venv/bin/python -r backend/requirements-dev.txt`",
}
PREP = {
    "docling": f"검증된 Docling은 {DOCLING_VERSION}(DEC-001). `backend/requirements-dev.txt`로 venv를 다시 준비한다(설치는 사용자 판단)",
    "node": "Node.js 22.x(22.22.2 이상)와 npm을 설치한다(README '로컬에서 시작하기')",
    "node_modules": "`npm --prefix frontend ci`",
    "chrome_mac": "Google Chrome을 /Applications(또는 ~/Applications)에 설치한다. 번들 Chromium은 인정 안 함(DEC-022)",
    "chrome_linux": "Linux용 Google Chrome(google-chrome-stable)을 설치한다. WSL 바깥 Windows Chrome·번들 Chromium은 인정 안 함(DEC-022)",
    "cache": "README '로컬에서 시작하기' 2절 'Docling 모델 받기'(첫 변환 때 내려받음, 네트워크 필요)",
    "reuse": "`backend/.venv/bin/python scripts/init_check.py`로 세부를 확인한다. 보호 대상은 임의로 고치지 말고 git으로 복구한다",
    "init_check": "scripts/init_check.py를 불러오지 못함 — 저장소가 온전한지 `git status`로 확인한다",
}

GIT_SUBCOMMANDS = ("rev-parse", "status", "log", "cat-file", "check-ignore")
FIXED_COMMANDS = (("node", "--version"), ("npm", "--version"), ("ss", "-ltnH"),
                  ("lsof", "-nP", "-iTCP", "-sTCP:LISTEN"), ("sw_vers",), ("sw_vers", "-productVersion"),
                  ("xcode-select", "-p"), ("uname",), ("uname", "-s"), ("uname", "-a"), ("uname", "-r"), ("uname", "-m"))
CHROME_BASENAMES = ("google-chrome", "google-chrome-stable", "chrome")


def command_allowed(argv, venv_py=VENV_PY):
    """G4-B 허용 목록. git 일부 하위 명령, node·npm --version, venv python -c, Chrome --version, ss, lsof, sw_vers,
    xcode-select -p, uname만 허용한다."""
    if not argv:
        return False
    argv = [str(a) for a in argv]
    base = os.path.basename(argv[0])
    if base == "git":
        return len(argv) > 1 and argv[1] in GIT_SUBCOMMANDS
    if tuple([base] + argv[1:]) in FIXED_COMMANDS:
        return True
    if os.path.abspath(argv[0]) == os.path.abspath(str(venv_py)):
        return "-c" in argv[1:]
    if base in CHROME_BASENAMES and argv[1:] == ["--version"]:
        return True
    return False


class Reporter:
    def __init__(self):
        self.counts = {k: 0 for k in STATUSES}
        self.hints = []

    def say(self, status, msg, hint=None):
        self.counts[status] += 1
        print(f"  [{status:9}] {msg}")
        if status == "FAIL" and hint:
            self.hints.append(hint)

    @staticmethod
    def info(msg):
        print(f"  - {msg}")

    @staticmethod
    def head(t):
        print(f"\n== {t}")

    def add_counts(self, other):
        for k in STATUSES:
            self.counts[k] += other.get(k, 0)


def _run(argv, timeout=20, venv_py=VENV_PY):
    """허용 목록 명령만 실행. (종료 코드, stdout, stderr). 실행 못 하면 (99, '', 이유), 거부면 (98, '', 이유)."""
    if not command_allowed(argv, venv_py):
        return 98, "", "허용 목록 밖 명령 거부"
    try:
        r = subprocess.run([str(a) for a in argv], cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout or "", r.stderr or ""
    except Exception as e:
        return 99, "", str(e)


# ---------------------------------------------------------------- 1. 환경 종류
def detect_env(uname_s, proc_version, environ):
    """'macOS' / 'WSL2' / 'Linux' / 그 밖은 uname 값 그대로."""
    if uname_s == "Darwin":
        return "macOS"
    if uname_s == "Linux":
        if "microsoft" in (proc_version or "").lower() or environ.get("WSL_DISTRO_NAME"):
            return "WSL2"
        return "Linux"
    return uname_s or "알 수 없음"


def prep_family(kind):
    return "macOS" if kind == "macOS" else "Linux"


# ---------------------------------------------------------------- 3. 시스템 Chrome
def chrome_rejection(path):
    """인정하지 않는 Chrome의 이유. 인정하면 None."""
    p = str(path)
    if p.startswith("/mnt/"):
        return "WSL 바깥 Windows Chrome"
    if "ms-playwright" in p:
        return "Playwright 번들 Chromium"
    if "chromium" in os.path.basename(p).lower():
        return "Chromium(시스템 Google Chrome 아님)"
    return None


def find_chrome(kind, which, exists, realpath, home):
    """(인정 목록, 불인정 목록[(경로, 이유)]). 실제 파일 시스템 대신 함수를 주입해 시험할 수 있다."""
    accepted, rejected, seen = [], [], set()

    def add(p):
        rp = realpath(p)
        if rp in seen:
            return
        seen.add(rp)
        why = chrome_rejection(rp) or chrome_rejection(p)
        if why:
            rejected.append((p, why))
        else:
            accepted.append(p)

    if kind == "macOS":
        for app in CHROME_MAC_APPS:
            p = app.replace("~", str(home), 1)
            if exists(p):
                add(p)
    else:
        for n in CHROME_LINUX_NAMES:
            p = which(n)
            if p:
                add(p)
        if exists(CHROME_LINUX_FIXED):
            add(CHROME_LINUX_FIXED)
        for n in CHROMIUM_NAMES:
            p = which(n)
            if p:
                rejected.append((p, chrome_rejection(p) or "Chromium(시스템 Google Chrome 아님)"))
        if kind == "WSL2":
            for p in WSL_WINDOWS_CHROME:
                if exists(p):
                    rejected.append((p, "WSL 바깥 Windows Chrome"))
    for d in PLAYWRIGHT_DIRS:
        p = d.replace("~", str(home), 1)
        if exists(p):
            rejected.append((p, "Playwright 번들 Chromium"))
    return accepted, rejected


def chrome_version(kind, path):
    if kind == "macOS":
        try:
            with open(os.path.join(path, "Contents", "Info.plist"), "rb") as fh:
                return plistlib.load(fh).get("CFBundleShortVersionString") or "?"
        except Exception:
            return "?"
    rc, out, _ = _run([path, "--version"], timeout=15)
    return out.strip().splitlines()[0] if rc == 0 and out.strip() else "?"


# ---------------------------------------------------------------- 4. Docling 모델 캐시
def hf_hub_dir(environ, home):
    """HF_HUB_CACHE → HF_HOME/hub → ~/.cache/huggingface/hub."""
    if environ.get("HF_HUB_CACHE"):
        return Path(environ["HF_HUB_CACHE"])
    if environ.get("HF_HOME"):
        return Path(environ["HF_HOME"]) / "hub"
    return Path(home) / ".cache" / "huggingface" / "hub"


def docling_models(hub):
    hub = Path(hub)
    return sorted(p.name for p in hub.glob("models--docling-project--*")) if hub.is_dir() else []


# ---------------------------------------------------------------- 6. 포트
def parse_ss(text):
    """`ss -ltnH` 출력의 로컬 주소 열에서 포트 집합."""
    out = set()
    for line in text.splitlines():
        cols = line.split()
        if len(cols) < 4 or cols[0] in ("State", "Netid"):
            continue
        m = re.search(r":(\d+)$", cols[3])
        if m:
            out.add(int(m.group(1)))
    return out


def parse_lsof(text):
    """`lsof -nP -iTCP -sTCP:LISTEN` 출력의 `주소:포트 (LISTEN)`에서 포트 집합."""
    return {int(p) for p in re.findall(r":(\d+) \(LISTEN\)", text)}


def listening_ports(kind, which, runner):
    """(포트 집합 또는 None, 사용한 도구). None이면 확인 불가."""
    tools = (("lsof",) if kind == "macOS" else ("ss", "lsof"))
    for tool in tools:
        if not which(tool):
            continue
        if tool == "ss":
            rc, out, _ = runner(["ss", "-ltnH"])
            return (parse_ss(out) if rc == 0 else None), "ss -ltnH"
        rc, out, _ = runner(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN"])
        if rc == 0:
            return parse_lsof(out), "lsof"
        if rc == 1 and not out.strip():  # lsof는 찾은 것이 없으면 1
            return set(), "lsof"
        return None, "lsof"
    return None, "도구 없음(" + "·".join(tools) + ")"


def port_states(ports, listening):
    return {p: (PORT_UNKNOWN if listening is None else PORT_BUSY if p in listening else PORT_FREE) for p in ports}


# ---------------------------------------------------------------- 7. 현재 작업
STATUS_ROW = re.compile(r"^\| (T\d{2}[a-z]?) \| [^|]*\| ([a-z_]+)(?: \([^)]*\))? \|", re.M)


def current_work_lines(progress_text, fields_fn, section_fn):
    """보여 줄 정보 줄 목록. fields_fn·section_fn은 init_check의 current_work_fields·_section."""
    rows = STATUS_ROW.findall(progress_text)
    ip = [t for t, s in rows if s == "in_progress"]
    bl = [t for t, s in rows if s == "blocked"]
    fields = fields_fn(section_fn(progress_text, "## 현재 작업 (WIP)"))
    lines = [f"작업 상태 표: in_progress {ip}, blocked {bl}"]
    if not ip:
        lines.append(NO_WIP_MSG)
    lines.append("현재 작업 절 '- 작업:' " + (fields.get("작업") or "(줄 없음)"))
    lines.append("현재 작업 절 '- 다음 단계:' " + (fields.get("다음 단계") or "(줄 없음)"))
    return lines


def final_code(counts):
    return 1 if counts.get("FAIL", 0) else 0


def parse_args(argv):
    return list(argv) == ["--check"]


# ---------------------------------------------------------------- 재사용 검사 (init_check)
def load_init_check():
    spec = importlib.util.spec_from_file_location("flowreader_init_check_reused", INIT_CHECK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@contextlib.contextmanager
def guarded_subprocess(git_blocked):
    """재사용 검사 안의 subprocess.run도 허용 목록으로 막는다. git_blocked면 git도 부르지 않는다."""
    orig = subprocess.run

    def guarded(args, *a, **kw):
        argv = list(args) if isinstance(args, (list, tuple)) else [args]
        blocked = git_blocked and os.path.basename(str(argv[0])) == "git"
        if blocked or not command_allowed(argv):
            textual = kw.get("text") or kw.get("encoding") or kw.get("universal_newlines")
            empty = "" if textual else b""
            return subprocess.CompletedProcess(argv, 98, empty, empty)
        if "input" not in kw:
            kw.setdefault("stdin", subprocess.DEVNULL)
        return orig(args, *a, **kw)

    subprocess.run = guarded
    try:
        yield
    finally:
        subprocess.run = orig


def main(argv=None, environ=None):
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    if not parse_args(argv):
        print(USAGE)
        return 2
    rep = Reporter()
    home = Path.home()
    print(f"FlowReader 시작 점검 (읽기 전용) — {ROOT}")
    uname_s = environ.get("FR_START_UNAME") or platform.system()
    proc = ""
    if Path("/proc/version").is_file():
        try:
            proc = Path("/proc/version").read_text(encoding="utf-8", errors="replace")
        except OSError:
            proc = ""
    kind = detect_env(uname_s, proc, environ)
    fam = prep_family(kind)
    git_exe = shutil.which("git")
    git_blocked = bool(git_exe) and environ.get("FR_START_CLT") == "missing" and os.path.realpath(git_exe) == "/usr/bin/git"

    # 리비전 (macOS·WSL2 같은 커밋 대조용)
    if git_exe and not git_blocked:
        rc, out, _ = _run(["git", "rev-parse", "HEAD"])
        rc2, br, _ = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"])
        print(f"  리비전: {out.strip() if rc == 0 else '확인 못 함'} (브랜치 {br.strip() if rc2 == 0 else '?'})")
    else:
        print("  리비전: 확인 못 함 (git 없음 또는 Xcode Command Line Tools 없음으로 /usr/bin/git를 부르지 않음)")

    rep.head("1. 환경 종류")
    if kind == "macOS":
        rc, out, _ = _run(["sw_vers", "-productVersion"])
        ver = out.strip() if rc == 0 and out.strip() else (platform.mac_ver()[0] or "?")
        rep.say("OK", f"환경 macOS {ver} (Darwin {platform.release()}, {platform.machine()})")
    elif kind in ("WSL2", "Linux"):
        rep.say("OK", f"환경 {kind} (커널 {platform.release()}, {platform.machine()}"
                + (f", 배포판 {environ.get('WSL_DISTRO_NAME')}" if environ.get("WSL_DISTRO_NAME") else "") + ")")
    else:
        rep.say("WARN", f"환경 {kind} — 시작 점검은 macOS·Linux·WSL2 기준")
    if git_blocked:
        rep.say("FAIL", "Xcode Command Line Tools 없음(`xcode-select -p` 실패) — 설치 창을 띄우지 않도록 /usr/bin/git를 부르지 않음",
                "`xcode-select --install`을 사용자가 직접 실행한다(설치 창이 뜸)")
    elif environ.get("FR_START_CLT") == "missing":
        rep.say("WARN", "Xcode Command Line Tools 없음(`xcode-select -p` 실패) — /usr/bin/python3·/usr/bin/git는 부르지 않음")
    print(f"  점검 실행 Python: {sys.executable} {platform.python_version()}")

    rep.head("2. 도구")
    if VENV_PY.exists():
        code = ("import sys, importlib.metadata as m\nprint(sys.version.split()[0])\n"
                "try:\n print(m.version('docling'))\nexcept Exception:\n print('')")
        rc, out, err = _run([VENV_PY, "-I", "-B", "-c", code])
        lines = out.strip().splitlines()
        if rc == 0 and lines:
            pyver = lines[0]
            rep.say("OK" if pyver.startswith("3.11.") else "WARN", f"backend/.venv/bin/python {pyver}" + ("" if pyver.startswith("3.11.") else " — 기준은 3.11.x"))
            dv = lines[1] if len(lines) > 1 else ""
            rep.say("OK" if dv == DOCLING_VERSION else "FAIL",
                    f"Docling {dv or '없음'} (importlib.metadata, 불러오지 않음) — 기준 {DOCLING_VERSION}", PREP["docling"])
        else:
            rep.say("FAIL", f"backend/.venv/bin/python 실행 실패: {(err or out)[-120:]}", PREP_VENV[fam])
    else:
        rep.say("FAIL", "backend/.venv/bin/python 없음 — 문서·보호 검사만 PATH의 python3로 수행", PREP_VENV[fam])
        rep.say("FAIL", "Docling 버전 확인 불가 (venv 없음)", PREP_VENV[fam])
    for name in ("node", "npm"):
        exe = shutil.which(name)
        if not exe:
            rep.say("FAIL", f"{name} 없음", PREP["node"])
            continue
        rc, out, _ = _run([name, "--version"])
        v = out.strip().splitlines()[0] if rc == 0 and out.strip() else ""
        rep.say("OK" if v else "FAIL", f"{name} {v or '버전 조회 실패'} ({exe})", PREP["node"])
    nm = ROOT / "frontend" / "node_modules"
    rep.say("OK" if nm.is_dir() else "FAIL", "frontend/node_modules " + ("있음" if nm.is_dir() else "없음"), PREP["node_modules"])

    rep.head("3. 시스템 Google Chrome (e2e 브라우저, DEC-022)")
    accepted, rejected = find_chrome(kind, shutil.which, os.path.exists, os.path.realpath, home)
    for p in accepted:
        rep.say("OK", f"시스템 Chrome {p} — 버전 {chrome_version(kind, p)}")
    for p, why in rejected:
        rep.info(f"인정 안 함: {p} ({why})")
    if not accepted:
        rep.say("FAIL", "시스템 Google Chrome 없음", PREP["chrome_mac" if kind == "macOS" else "chrome_linux"])

    rep.head(f"4. Docling 모델 캐시 ({CACHE_NOTE})")
    hub = hf_hub_dir(environ, home)
    have = docling_models(hub)
    rep.say("OK" if len(have) >= 2 else "FAIL",
            f"{hub} 의 models--docling-project--* {len(have)}개: {', '.join(n.split('--')[-1] for n in have) or '없음'} ({CACHE_NOTE})",
            PREP["cache"])

    rep.head("5. 보호 해시 · 문서 정합성 (init_check의 check_docs · check_harness · check_baseline(write=False)만 재사용)")
    ic = None
    reused_out = ""
    try:
        with guarded_subprocess(git_blocked):
            ic = load_init_check()
            before = dict(ic.COUNTS)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                ic.check_docs()
                ic.check_harness()
                ic.check_baseline(write=False)
            reused_out = buf.getvalue()
        print(reused_out, end="")
        diff = {k: ic.COUNTS.get(k, 0) - before.get(k, 0) for k in STATUSES}
        rep.add_counts(diff)
        if diff["FAIL"]:
            rep.hints.append(PREP["reuse"])
    except Exception as e:
        print(reused_out, end="")
        rep.say("FAIL", f"init_check 재사용 검사 실패: {type(e).__name__}: {e}", PREP["init_check"])

    rep.head("6. 포트 (정보 — 집계·종료 코드에 넣지 않음, 포트를 열거나 해제하지 않음)")
    listening, tool = listening_ports(kind, shutil.which, _run)
    states = port_states(PORTS, listening)
    rep.info(f"조회 도구: {tool}")
    for p in PORTS:
        rep.info(f"{p}: {states[p]}")

    rep.head("7. 현재 작업")
    prog = ROOT / "docs" / "PROGRESS.md"
    if ic is not None and prog.is_file():
        for line in current_work_lines(prog.read_text(encoding="utf-8"), ic.current_work_fields, ic._section):
            rep.info(line)
        handoff = [l.strip() for l in reused_out.splitlines() if "docs/HANDOFF.md" in l and "현재 작업" in l]
        for l in handoff:
            rep.info("HANDOFF(check_handoff 결과): " + re.sub(r"^\[[^\]]*\]\s*", "", l))
        if not handoff:
            rep.info("HANDOFF(check_handoff 결과): 현재 작업 대조 줄 없음")
    else:
        rep.info("현재 작업 확인 불가 (PROGRESS.md 또는 init_check 없음)")

    rep.head("8. 안내 (준비 방법 — 글로만 보여 주며 실행하지 않음)")
    if rep.hints:
        for h in dict.fromkeys(rep.hints):
            rep.info(h)
    else:
        rep.info("FAIL 없음 — 준비할 것 없음")

    print("\n== 요약  " + "  ".join(f"{k} {v}" for k, v in rep.counts.items()))
    code = final_code(rep.counts)
    print("판정:", "준비 덜 됨 또는 기준점 깨짐 (FAIL 있음, 위 안내 참고)" if code else "시작 가능 (FAIL 없음)")
    return code


if __name__ == "__main__":
    sys.exit(main())
