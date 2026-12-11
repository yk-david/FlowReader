"""Playwright(Python) 인프라. 백엔드(8000)와 프런트 dev(5173)를 자동 기동한다."""
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent


def _wait(url: str, timeout: float = 60) -> None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"server not ready: {url}")


BACKEND_STOP_TIMEOUT = 30  # 정상 종료(lifespan shutdown) 대기 상한(초). DEC-047


def _kill_tree(p: subprocess.Popen) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    else:
        p.kill()


def _stop_backend(p: subprocess.Popen, log_path: Path) -> None:
    """백엔드를 정상 종료한다(lifespan shutdown 실행). 시간 초과 시 강제 종료하고 실패로 알린다."""
    if p.poll() is None:
        if sys.platform == "win32":
            p.send_signal(signal.CTRL_BREAK_EVENT)  # 새 프로세스 그룹으로 띄웠으므로 pytest에는 닿지 않는다
        else:
            p.terminate()
        try:
            p.wait(timeout=BACKEND_STOP_TIMEOUT)
        except subprocess.TimeoutExpired:
            _kill_tree(p)
            p.wait()
            raise RuntimeError(f"backend did not shut down within {BACKEND_STOP_TIMEOUT}s; force-killed")
    log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    if "Application shutdown complete" not in log:
        raise RuntimeError("backend exited without 'Application shutdown complete'; log: " + log[-2000:])


@pytest.fixture(scope="session")
def servers(tmp_path_factory):
    log_path = tmp_path_factory.mktemp("e2e-logs") / "backend.log"
    log_file = open(log_path, "wb")
    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=ROOT / "backend",
        stdout=log_file,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    front = None
    try:
        front = subprocess.Popen([shutil.which("npm"), "run", "dev"], cwd=ROOT / "frontend")
        _wait("http://127.0.0.1:8000/api/health")
        _wait("http://127.0.0.1:5173/")
        yield
    finally:
        try:
            if front is not None:
                _kill_tree(front)  # 프런트는 앱 상태가 없다: npm->node->vite 트리를 강제 종료
        finally:
            try:
                _stop_backend(backend, log_path)
            finally:
                log_file.close()


@pytest.fixture()
def page(servers):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        pg = ctx.new_page()
        pg.chrome_version = browser.version
        yield pg
        browser.close()


# --- T16(DEC-097): 문단 북마크는 "문단 선택 -> 막대 버튼"이다. 헬퍼는 선택을 Range로 만든다(터치 선택 자체는 사람 검토). ---
def select_paragraph(page, block_id, timeout=5000, center=True):
    """문단 글자를 Range로 선택해 selectionchange를 발생시키고, 막대가 그 문단을 대상으로 뜰 때까지 기다린다."""
    page.evaluate(
        """([id, center]) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] p[data-block-id]')].find(x => x.dataset.blockId === id);
            if (center) e.scrollIntoView({ block: "center" });
            const r = document.createRange(); r.selectNodeContents(e);
            const s = getSelection(); s.removeAllRanges(); s.addRange(r); }""",
        [block_id, center],
    )
    page.locator(f'[data-testid="bookmark-selection-bar"][data-for-block="{block_id}"]').wait_for(timeout=timeout)


def bar_toggle(page, block_id):
    """문단을 선택하고 막대의 버튼(추가 또는 해제)을 누른다."""
    select_paragraph(page, block_id)
    page.get_by_test_id("bookmark-selection-action").click()
    page.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")  # 처리 뒤 막대는 숨는다


def clear_selection(page):
    page.evaluate("getSelection().removeAllRanges()")
    page.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")


# --- T22(DR-03 1단계): 테마·언어 버튼은 머리글 팝오버(popover="auto") 안에 있다. 트리거를 눌러 연 뒤 [data-value]를 누른다. ---
MENU_TRIGGER = {"theme-group": "theme-menu-trigger", "lang-group": "lang-menu-trigger"}


def open_menu(page, group):
    """group("theme-group"|"lang-group")의 팝오버가 닫혀 있으면 트리거를 눌러 열고, 패널이 보일 때까지 기다린다."""
    panel = page.get_by_test_id(group)
    if not panel.is_visible():
        page.get_by_test_id(MENU_TRIGGER[group]).click()
    panel.wait_for(state="visible")
    return panel


def close_menu(page, group):
    """열린 팝오버를 ESC로 닫는다(이미 닫혀 있으면 아무것도 하지 않는다)."""
    if page.get_by_test_id(group).is_visible():
        page.keyboard.press("Escape")
        page.get_by_test_id(group).wait_for(state="hidden")


def pick_menu(page, group, value):
    """팝오버를 열고 항목을 누른다. 고르면 팝오버가 닫힌다(T22 D-1)."""
    open_menu(page, group).locator(f'[data-value="{value}"]').click()
    page.get_by_test_id(group).wait_for(state="hidden")


def set_theme(page, value):
    pick_menu(page, "theme-group", value)


def set_lang(page, value):
    pick_menu(page, "lang-group", value)
