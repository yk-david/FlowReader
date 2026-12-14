"""scripts/start_check.py(./init.sh --check, T18·DEC-259)와 init_check 현재 작업 필드 대조(DEC-261)의 단위 테스트 (M).

실제 OS·도구·포트·캐시 대신 가짜 입력(함수 주입, 임시 폴더)을 쓴다. 실제 macOS·WSL2 실측(R)은 Q-NF-STARTCHECK-1에서 따로 한다.
실제 docs/와 저장소 파일은 바꾸지 않는다(임시 폴더만 씀).
실행: backend/.venv/bin/python -m pytest scripts/test_start_check.py -q
"""
import contextlib
import importlib.util
import io
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(mod)
    return mod


sc = _load("start_check_under_test", ROOT / "scripts" / "start_check.py")
ic = _load("init_check_under_test_t18", ROOT / "scripts" / "init_check.py")


# ---------------------------------------------------------------- 환경 판별 3종
@pytest.mark.parametrize("uname,proc,env,want", [
    ("Darwin", "", {}, "macOS"),
    ("Linux", "Linux version 6.6.87.2-microsoft-standard-WSL2 (gcc)", {}, "WSL2"),
    ("Linux", "Linux version 6.8.0-generic", {"WSL_DISTRO_NAME": "Ubuntu"}, "WSL2"),
    ("Linux", "Linux version 6.8.0-generic (buildd@ubuntu)", {}, "Linux"),
])
def test_q_nf_startcheck_1_mock_detect_env(uname, proc, env, want):
    assert sc.detect_env(uname, proc, env) == want


# ---------------------------------------------------------------- 시스템 Chrome 인정/불인정
def _fs(paths, links=None, which_map=None):
    links = links or {}
    which_map = which_map or {}
    return (lambda n: which_map.get(n), lambda p: p in paths, lambda p: links.get(p, p))


def test_q_nf_startcheck_1_mock_chrome_rejection_reasons():
    assert sc.chrome_rejection("/mnt/c/Program Files/Google/Chrome/Application/chrome.exe") == "WSL 바깥 Windows Chrome"
    assert "Playwright" in sc.chrome_rejection("/home/u/.cache/ms-playwright/chromium-1228/chrome-linux/chrome")
    assert "Chromium" in sc.chrome_rejection("/usr/bin/chromium-browser")
    assert sc.chrome_rejection("/opt/google/chrome/chrome") is None
    assert sc.chrome_rejection("/Applications/Google Chrome.app") is None


def test_q_nf_startcheck_1_mock_chrome_wsl2_system_accepted_windows_and_bundle_rejected():
    home = "/home/u"
    which, exists, real = _fs(
        {"/opt/google/chrome/chrome", WIN := "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe",
         "/home/u/.cache/ms-playwright"},
        links={"/usr/bin/google-chrome": "/opt/google/chrome/google-chrome"},
        which_map={"google-chrome": "/usr/bin/google-chrome", "chromium": "/snap/bin/chromium"})
    acc, rej = sc.find_chrome("WSL2", which, exists, real, home)
    assert acc == ["/usr/bin/google-chrome", "/opt/google/chrome/chrome"]
    rej_paths = {p: why for p, why in rej}
    assert rej_paths[WIN] == "WSL 바깥 Windows Chrome"
    assert "Playwright" in rej_paths["/home/u/.cache/ms-playwright"]
    assert "Chromium" in rej_paths["/snap/bin/chromium"]


def test_q_nf_startcheck_1_mock_chrome_path_entry_pointing_to_windows_is_rejected():
    which, exists, real = _fs(set(), links={"/usr/local/bin/google-chrome": "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"},
                              which_map={"google-chrome": "/usr/local/bin/google-chrome"})
    acc, rej = sc.find_chrome("WSL2", which, exists, real, "/home/u")
    assert acc == []
    assert rej == [("/usr/local/bin/google-chrome", "WSL 바깥 Windows Chrome")]


def test_q_nf_startcheck_1_mock_chrome_bundle_only_means_no_system_chrome():
    which, exists, real = _fs({"/home/u/.cache/ms-playwright"})
    acc, rej = sc.find_chrome("Linux", which, exists, real, "/home/u")
    assert acc == [] and len(rej) == 1


def test_q_nf_startcheck_1_mock_chrome_macos_app_accepted():
    which, exists, real = _fs({"/Applications/Google Chrome.app", "/Users/u/Library/Caches/ms-playwright"})
    acc, rej = sc.find_chrome("macOS", which, exists, real, "/Users/u")
    assert acc == ["/Applications/Google Chrome.app"]
    assert [p for p, _ in rej] == ["/Users/u/Library/Caches/ms-playwright"]
    which, exists, real = _fs({"/Users/u/Applications/Google Chrome.app"})
    acc, _ = sc.find_chrome("macOS", which, exists, real, "/Users/u")
    assert acc == ["/Users/u/Applications/Google Chrome.app"]


# ---------------------------------------------------------------- 포트
SS_OUT = """LISTEN 0      4096       127.0.0.1:8000       0.0.0.0:*
LISTEN 0      511             [::1]:5173          [::]:*
LISTEN 0      4096   127.0.0.53%lo:53         0.0.0.0:*
LISTEN 0      128               *:80123             *:*
"""
LSOF_OUT = """COMMAND   PID USER   FD   TYPE DEVICE SIZE/OFF NODE NAME
node    11111 u     20u  IPv6 0xabc      0t0  TCP [::1]:5173 (LISTEN)
python3 22222 u      3u  IPv4 0xdef      0t0  TCP 127.0.0.1:8011 (LISTEN)
postgres  859 u      7u  IPv4 0x123      0t0  TCP *:5432 (LISTEN)
"""


def test_q_nf_startcheck_1_mock_parse_ss_and_lsof():
    assert sc.parse_ss(SS_OUT) == {8000, 5173, 53, 80123}
    assert sc.parse_lsof(LSOF_OUT) == {5173, 8011, 5432}


def test_q_nf_startcheck_1_mock_port_states_busy_free_unknown():
    st = sc.port_states(sc.PORTS, {5173, 8011})
    assert len(sc.PORTS) == 8 and set(sc.PORTS) == {8000, 5173, 4173, 8011, 8012, 8013, 8014, 8015}
    assert st[5173] == sc.PORT_BUSY and st[8011] == sc.PORT_BUSY and st[8000] == sc.PORT_FREE
    assert set(sc.port_states(sc.PORTS, None).values()) == {sc.PORT_UNKNOWN}


def test_q_nf_startcheck_1_mock_listening_ports_tool_selection_and_errors():
    calls = []

    def runner(rc, out):
        def r(argv):
            calls.append(argv)
            return rc, out, ""
        return r

    have = lambda *names: (lambda n: f"/usr/bin/{n}" if n in names else None)
    # Linux·WSL2는 ss 우선
    ports, tool = sc.listening_ports("WSL2", have("ss", "lsof"), runner(0, SS_OUT))
    assert ports == {8000, 5173, 53, 80123} and tool == "ss -ltnH" and calls[-1] == ["ss", "-ltnH"]
    # ss가 없으면 lsof
    ports, tool = sc.listening_ports("Linux", have("lsof"), runner(0, LSOF_OUT))
    assert ports == {5173, 8011, 5432} and tool == "lsof"
    # macOS는 lsof, 결과 없음(종료 코드 1, 빈 출력)은 빈 집합
    ports, _ = sc.listening_ports("macOS", have("ss", "lsof"), runner(1, ""))
    assert ports == set() and calls[-1] == ["lsof", "-nP", "-iTCP", "-sTCP:LISTEN"]
    # 도구 없음 · 오류 → 확인 불가(None)
    assert sc.listening_ports("WSL2", have(), runner(0, SS_OUT))[0] is None
    assert sc.listening_ports("WSL2", have("ss"), runner(1, "Error"))[0] is None
    assert sc.listening_ports("macOS", have("lsof"), runner(2, "boom"))[0] is None


def test_q_nf_startcheck_1_mock_port_busy_does_not_change_exit_code(monkeypatch, capsys):
    """같은 기기에서 포트 조회만 바꿔 main을 두 번 돌린다. 나머지 검사는 실제(읽기 전용) — 종료 코드가 같아야 한다."""
    monkeypatch.setattr(sc, "listening_ports", lambda kind, which, runner: (set(), "가짜"))
    free_code = sc.main(["--check"], environ=dict(os.environ))
    free_out = capsys.readouterr().out
    monkeypatch.setattr(sc, "listening_ports", lambda kind, which, runner: ({5173}, "가짜"))
    busy_code = sc.main(["--check"], environ=dict(os.environ))
    busy_out = capsys.readouterr().out
    assert free_code == busy_code
    assert "- 5173: 비어 있음" in free_out and "- 5173: 사용 중" in busy_out
    summary = lambda out: [l for l in out.splitlines() if l.startswith("== 요약")]
    assert summary(free_out) == summary(busy_out)


# ---------------------------------------------------------------- Docling 캐시
def test_q_nf_startcheck_1_mock_hf_cache_priority(tmp_path):
    home = tmp_path / "home"
    assert sc.hf_hub_dir({}, home) == home / ".cache" / "huggingface" / "hub"
    assert sc.hf_hub_dir({"HF_HOME": "/x/hf"}, home) == Path("/x/hf/hub")
    assert sc.hf_hub_dir({"HF_HOME": "/x/hf", "HF_HUB_CACHE": "/y/hub"}, home) == Path("/y/hub")


def test_q_nf_startcheck_1_mock_docling_model_count(tmp_path):
    hub = tmp_path / "hub"
    assert sc.docling_models(hub) == []  # 폴더 없음
    hub.mkdir()
    (hub / "models--docling-project--docling-models").mkdir()
    (hub / "models--BAAI--bge-m3").mkdir()
    assert len(sc.docling_models(hub)) == 1
    (hub / "models--docling-project--docling-layout-heron").mkdir()
    assert len(sc.docling_models(hub)) == 2


# ---------------------------------------------------------------- 허용 명령
@pytest.mark.parametrize("argv", [
    ["git", "rev-parse", "HEAD"], ["git", "cat-file", "-e", "x:y"], ["git", "check-ignore", "--stdin"],
    ["git", "status", "--porcelain"], ["node", "--version"], ["npm", "--version"], ["ss", "-ltnH"],
    ["lsof", "-nP", "-iTCP", "-sTCP:LISTEN"], ["sw_vers", "-productVersion"], ["xcode-select", "-p"], ["uname", "-s"],
    ["/opt/google/chrome/chrome", "--version"], ["/usr/bin/google-chrome", "--version"],
    [str(sc.VENV_PY), "-I", "-B", "-c", "print(1)"],
])
def test_q_nf_startcheck_1_mock_command_allowed(argv):
    assert sc.command_allowed(argv)


@pytest.mark.parametrize("argv", [
    ["pip", "install", "x"], ["uv", "pip", "install", "x"], ["npm", "ci"], ["npm", "install"], ["npm", "--prefix", "frontend", "ci"],
    ["brew", "install", "x"], ["apt", "install", "x"], ["curl", "http://x"], ["wget", "http://x"],
    ["git", "commit", "-m", "x"], ["git", "fetch"], ["git", "update-index", "--refresh"],
    [str(sc.VENV_PY), "samples/tools/verify_sample.py"], [str(sc.VENV_PY), "scripts/parser_repro.py", "1", "5"],
    [str(sc.VENV_PY), "-m", "pytest"], ["xcode-select", "--install"], ["/usr/bin/chromium", "--version"], [],
])
def test_q_nf_startcheck_1_mock_command_rejected(argv):
    assert not sc.command_allowed(argv)


def test_q_nf_startcheck_1_mock_guard_blocks_reused_subprocess_and_git_when_clt_missing():
    with sc.guarded_subprocess(git_blocked=False):
        r = subprocess.run(["npm", "ci"], capture_output=True, text=True)
        assert r.returncode == 98 and r.stdout == ""
    with sc.guarded_subprocess(git_blocked=True):
        r = subprocess.run(["git", "check-ignore", "--stdin"], input=b"x", capture_output=True)
        assert r.returncode == 98 and r.stdout == b""
    assert subprocess.run.__name__ == "run"  # 원래 함수로 복구


# ---------------------------------------------------------------- 종료 코드 0/1/2
def test_q_nf_startcheck_1_mock_exit_codes_and_usage(capsys):
    assert sc.final_code({"FAIL": 0, "WARN": 3}) == 0
    assert sc.final_code({"FAIL": 1}) == 1
    for argv in ([], ["--foo"], ["--check", "--foo"], ["check"]):
        assert sc.main(argv, environ={}) == 2
        out = capsys.readouterr().out
        assert "사용법" in out and "== " not in out  # 검사 미실행


@pytest.mark.parametrize("args", [[], ["--foo"], ["--check", "extra"], ["-h"]])
def test_q_nf_startcheck_1_mock_init_sh_usage_exit_2_without_checks(args):
    r = subprocess.run(["bash", str(ROOT / "init.sh"), *args], capture_output=True, text=True, timeout=30)
    assert r.returncode == 2
    assert "사용법: ./init.sh --check" in r.stdout and "== " not in r.stdout


def test_q_nf_startcheck_1_mock_init_sh_static_bash32_and_lf():
    raw = (ROOT / "init.sh").read_bytes()
    assert b"\r" not in raw
    assert raw.startswith(b"#!/usr/bin/env bash\n")
    text = raw.decode("utf-8")
    code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    for bad in ("declare -A", "mapfile", "readarray", ",,}", "^^}", "|&", "coproc"):
        assert bad not in code, bad
    assert os.access(ROOT / "init.sh", os.X_OK)


def test_q_nf_startcheck_1_mock_no_forbidden_calls_in_sources():
    for f in ("init.sh", "scripts/start_check.py"):
        t = (ROOT / f).read_text(encoding="utf-8")
        for bad in ("verify_sample", "parser_repro", "--write-baseline", "check_env", "check_t01_t02", "check_parser",
                    "write=True", "curl ", "wget "):
            assert bad not in t, (f, bad)
    t = (ROOT / "scripts/start_check.py").read_text(encoding="utf-8")
    assert "check_baseline(write=False)" in t and "ic.check_docs()" in t and "ic.check_harness()" in t


# ---------------------------------------------------------------- 현재 작업 표시 (start_check)
PROG_WIP = """# PROGRESS

## 현재 작업 (WIP)

- 작업: T18 (in_progress, 시작 점검)
- 마지막 평가: 없음
- 누적 전체 FAIL: 0
- 남은 항목·확인 주체: 구현
- 증거: `docs/evidence/T18/`
- 다음 단계: Evaluator 3종 호출

## 작업 상태

| ID | 작업 | 상태 | 연결 검증 | 비고 |
|---|---|---|---|---|
| T17 | a | blocked | Q | b |
| T18 | a | in_progress | Q | b |
| T19 | a | done | Q | b |
"""


def test_q_nf_startcheck_1_mock_current_work_lines_fields():
    lines = sc.current_work_lines(PROG_WIP, ic.current_work_fields, ic._section)
    assert lines[0] == "작업 상태 표: in_progress ['T18'], blocked ['T17']"
    assert "현재 작업 절 '- 작업:' T18 (in_progress, 시작 점검)" in lines
    assert "현재 작업 절 '- 다음 단계:' Evaluator 3종 호출" in lines
    assert sc.NO_WIP_MSG not in lines


def test_q_nf_startcheck_1_mock_no_wip_message():
    prog = PROG_WIP.replace("in_progress | Q", "done | Q").replace("- 작업: T18 (in_progress, 시작 점검)", "- 작업: 없음")
    lines = sc.current_work_lines(prog, ic.current_work_fields, ic._section)
    assert sc.NO_WIP_MSG in lines
    assert sc.NO_WIP_MSG == "진행 중 작업 없음 — `docs/PLAN.md` 목차와 `docs/PROGRESS.md` 작업 상태 표를 확인"
    assert "현재 작업 절 '- 작업:' 없음" in lines


# ---------------------------------------------------------------- init_check 현재 작업 필드 대조·WARN (DEC-261)
def test_q_nf_startcheck_1_mock_init_check_current_work_fields_parse():
    sec = ic._section(PROG_WIP, "## 현재 작업 (WIP)")
    f = ic.current_work_fields(sec)
    assert list(f) == list(ic.CURRENT_FIELDS)
    assert f["작업"].startswith("T18") and f["증거"] == "`docs/evidence/T18/`"


def _fake_root(tmp_path, progress):
    for p in ic.REQUIRED:
        q = tmp_path / p
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_text("", encoding="utf-8")
    (tmp_path / "docs/PROGRESS.md").write_text(progress, encoding="utf-8")
    (tmp_path / "docs/DECISION.md").write_text("### DEC-001 · x\n", encoding="utf-8")
    return tmp_path


def _check_docs_lines(monkeypatch, tmp_path, progress):
    monkeypatch.setattr(ic, "ROOT", _fake_root(tmp_path, progress))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ic.check_docs()
    out = buf.getvalue().splitlines()
    cur = [l for l in out if "'현재 작업' 칸" in l]
    warn = [l for l in out if "인계 필드(DEC-261)" in l]
    assert len(cur) == 1
    return cur[0], warn


def test_q_nf_startcheck_1_mock_init_check_task_field_matches(monkeypatch, tmp_path):
    cur, warn = _check_docs_lines(monkeypatch, tmp_path, PROG_WIP)
    assert "[OK" in cur and warn == []


def test_q_nf_startcheck_1_mock_init_check_task_field_value_is_used(monkeypatch, tmp_path):
    # `- 작업:` 값이 T17이면 절 다른 곳에 T18이 있어도 FAIL(필드 값으로 대조)
    prog = PROG_WIP.replace("- 작업: T18 (in_progress, 시작 점검)", "- 작업: T17 (blocked)").replace("- 다음 단계: Evaluator 3종 호출", "- 다음 단계: T18 평가")
    cur, _ = _check_docs_lines(monkeypatch, tmp_path, prog)
    assert "[FAIL" in cur


def test_q_nf_startcheck_1_mock_init_check_legacy_section_compat_and_warn(monkeypatch, tmp_path):
    legacy = PROG_WIP.split("## 작업 상태")[1]
    prog = "# PROGRESS\n\n## 현재 작업 (WIP)\n\nT18 (in_progress) — 자유 문장\n\n## 작업 상태" + legacy
    cur, warn = _check_docs_lines(monkeypatch, tmp_path, prog)
    assert "[OK" in cur
    assert len(warn) == 1 and "[WARN" in warn[0] and "'작업'" in warn[0] and "'다음 단계'" in warn[0]


def test_q_nf_startcheck_1_mock_init_check_missing_field_warn_only(monkeypatch, tmp_path):
    prog = PROG_WIP.replace("- 증거: `docs/evidence/T18/`\n", "")
    cur, warn = _check_docs_lines(monkeypatch, tmp_path, prog)
    assert "[OK" in cur and len(warn) == 1 and "'증거'" in warn[0] and "[WARN" in warn[0]


def test_q_nf_startcheck_1_mock_init_check_no_wip(monkeypatch, tmp_path):
    base = PROG_WIP.replace("in_progress | Q", "done | Q")
    cur, warn = _check_docs_lines(monkeypatch, tmp_path, base.replace("- 작업: T18 (in_progress, 시작 점검)", "- 작업: 없음 (직전 T18)"))
    assert "[OK" in cur and warn == []
    cur, _ = _check_docs_lines(monkeypatch, tmp_path, base)
    assert "[FAIL" in cur  # in_progress 없는데 '- 작업: T18'


def test_q_nf_startcheck_1_mock_init_check_active_docs_include_new_entrypoints():
    assert "init.sh" in ic.ACTIVE_DOCS and "scripts/start_check.py" in ic.ACTIVE_DOCS
