"""T42 e2e (R: 실제 uvicorn + 실제 Docling + 시스템 Chrome + 실제 서비스 워커·Cache Storage·IndexedDB). Q-R3-OFFLINE-1·2, docs/tasks/T42.md C1·C2·C4~C9·C14~C16.

- 화면 주소는 8018 하나다. 8018은 테스트 안의 TCP 중계(`Link`)이고 실제 서버는 뒤의 8019에 있다. 중계가 연결을 끊거나(cut) 멈추면(stall)
  페이지뿐 아니라 서비스 워커의 요청까지 끊긴다. 응답을 만들거나 고치지 않는다. 보낸 요청 줄은 중계가 모두 적는다(서비스 워커가 보낸 것 포함).
- 앱 완전 종료 = 영구 프로필의 Chrome 프로세스를 닫는 것. 문서를 저장한 프로필은 한 번만 만들고(실제 변환 1–5·11쪽) 테스트마다 복사해 쓴다.
- 배포 = 정적 폴더를 가리키는 링크를 빌드 A → B → 해제 빌드로 바꾸는 것.
- 서버 준비(T53)는 끄고(FLOWREADER_WARMUP=0) 요청이 나갔는지만 센다. 변환은 저장용 2회와 연결 회복 뒤 6–10쪽 1회뿐이다.
증거: docs/evidence/T42/e2e/ (results.json, contrast.json, shots/). PDF·본문·비밀번호는 남기지 않는다.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import sync_playwright

from conftest import _stop_backend, bar_toggle, close_sheet, move_segment, open_sheet, pick_menu, settle_frames, show_chrome
from test_dr03_immersive import no_overflow
from test_t14_design import CONTRAST_JS
from test_t25_auth_retention import SLOW_MS, _spawn
from test_t26_library import IDB_JS, KEY, OTHER, SAMPLE, block_id_by_text, ns, wait_idb, wait_status
from test_t27_search_segments import do_search, open_search, results

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "frontend"
EVID = Path(os.environ.get("T42_EVIDENCE", ROOT / "docs" / "evidence" / "T42" / "e2e"))
PORT, UPSTREAM = 8018, 8019
BASE = f"http://127.0.0.1:{PORT}"
MARK = KEY["designated"]["bookmarkBlock"]
UNREADY = next(b for b in KEY["blocks"] if b["page"] == 7 and b["kind"] == "paragraph")
RESULTS, CONTRAST = {}, []
STALL_AFTER = 3_000_000  # 첫 화면(약 1 MB)과 세션 확인은 지나가고 앱 파일(약 10 MB) 준비 중에 멈추는 바이트 수

BANNER = {"ko": "오프라인 상태저장한 구간·그림·원본 보기는 계속 읽을 수 있습니다.", "en": "OfflineSaved ranges, figures, and original pages remain available."}
NO_FILE = {"ko": "오프라인에서는 새 PDF를 변환할 수 없습니다. 연결이 돌아온 뒤 파일을 다시 선택해 주세요.", "en": "New PDFs cannot be converted offline. Reconnect and choose the file again."}
NO_SEGMENT = {"ko": "오프라인에서는 미준비 구간을 변환할 수 없습니다. 연결이 돌아온 뒤 다시 눌러 주세요.", "en": "Unready segments cannot be converted offline. Reconnect and try again."}
STATE = {
    "ko": {"preparing": "준비 중", "ready": "준비됨", "failed": "실패", "notReady": "준비 안 됨", "updateWaiting": "업데이트 대기"},
    "en": {"preparing": "Preparing", "ready": "Ready", "failed": "Failed", "notReady": "Not set up", "updateWaiting": "Update ready"},
}

INIT_JS = """(() => {
    window.__live = []; window.__toasts = [];
    const look = () => {
        const l = document.querySelector('[data-testid=live-region]'), t = l ? l.textContent : '';
        if (t && window.__live[window.__live.length - 1] !== t) window.__live.push(t);
        const s = document.querySelector('[data-testid=toast]'); if (s && window.__toasts[window.__toasts.length - 1] !== s.textContent) window.__toasts.push(s.textContent);
    };
    new MutationObserver(look).observe(document, { childList: true, subtree: true, characterData: true });
})()"""
# Cache Storage 전체: 캐시 이름 → [경로, 상태, 형식, 쿠키 헤더, 내용 SHA-256]
CACHES_JS = """async () => {
    const out = {};
    for (const name of await caches.keys()) {
        const c = await caches.open(name); out[name] = [];
        for (const r of await c.keys()) {
            const res = await c.match(r), h = await crypto.subtle.digest('SHA-256', await res.arrayBuffer());
            out[name].push({ url: r.url, status: res.status, type: res.headers.get('content-type'), cookie: res.headers.get('set-cookie'), sha: btoa(String.fromCharCode(...new Uint8Array(h))) });
        }
    }
    return out;
}"""
CACHE_SIZES_JS = "async () => Object.fromEntries(await Promise.all((await caches.keys()).map(async (n) => [n, (await (await caches.open(n)).keys()).length])))"
REGS_JS = "async () => (await navigator.serviceWorker.getRegistrations()).map(r => ({ scope: r.scope, active: r.active?.state ?? null, waiting: !!r.waiting, installing: !!r.installing }))"
TOP_JS = """() => { for (const e of document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')) { const r = e.getBoundingClientRect(); if (r.bottom > 1) return { id: e.dataset.blockId, top: r.top }; } }"""


class Link:
    """8018 ↔ 8019 TCP 중계. cut = 모든 연결을 끊고 새 연결도 바로 닫음, stall = 정한 바이트 뒤로 응답을 보내지 않음."""

    LINE = re.compile(rb"(?:^|\r\n\r\n|(?<=\}))(GET|POST|HEAD) (/\S*) HTTP/1\.1\r\n")

    def __init__(self):
        self.lock = threading.Condition()
        self.up, self.budget, self.pairs, self.requests = True, None, set(), []
        self.srv = socket.create_server(("127.0.0.1", PORT), backlog=64)
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                a, _ = self.srv.accept()
            except OSError:
                return
            if not self.up:
                a.close()
                continue
            try:
                b = socket.create_connection(("127.0.0.1", UPSTREAM), timeout=5)
                b.settimeout(None)
            except OSError:
                a.close()
                continue
            with self.lock:
                self.pairs.add((a, b))
            for src, dst, down in ((a, b, False), (b, a, True)):
                threading.Thread(target=self._pump, args=(src, dst, down, (a, b)), daemon=True).start()

    def _pump(self, src, dst, down, pair):
        try:
            while data := src.recv(65536):
                if down:
                    with self.lock:
                        while self.budget is not None and self.budget <= 0 and self.up:
                            self.lock.wait()
                        if self.budget is not None:
                            self.budget -= len(data)
                else:
                    self.requests += [(m.decode(), p.decode()) for m, p in self.LINE.findall(data)]
                dst.sendall(data)
        except OSError:
            pass
        finally:
            for s in pair:
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                s.close()
            self.pairs.discard(pair)

    def cut(self):
        with self.lock:
            self.up, pairs = False, list(self.pairs)
            self.lock.notify_all()
        for s in (s for p in pairs for s in p):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def restore(self):
        with self.lock:
            self.up, self.budget = True, None
            self.lock.notify_all()

    def stall(self, after=STALL_AFTER):
        with self.lock:
            self.budget = after

    def stalled(self):
        return self.budget is not None and self.budget <= 0

    def count(self, method, path):
        return sum(1 for m, p in self.requests if m == method and re.fullmatch(path, p))


def build(out, *, src=FRONT, off=False):
    r = subprocess.run([shutil.which("npx"), "vite", "build", "--outDir", str(out), "--emptyOutDir"], cwd=src, capture_output=True, text=True, env={**os.environ, **({"FLOWREADER_SW": "off"} if off else {})})
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    return out


class Site:
    """정적 폴더 링크와 실제 서버. deploy()는 서버를 다시 띄우지 않고 내보내는 빌드만 바꾼다."""

    def __init__(self, root):
        self.root, self.link, self.p, self.n = root, root / "site", None, 0
        self.builds = {"A": build(root / "A")}

    def get(self, name):
        if name not in self.builds:
            if name == "off":
                self.builds[name] = build(self.root / "off", off=True)
            else:  # B: 화면 스크립트와 index.html이 A와 다른 실제 빌드
                src = self.root / "src-b"
                shutil.copytree(FRONT, src, ignore=shutil.ignore_patterns("node_modules", "dist"))
                (src / "node_modules").symlink_to(FRONT / "node_modules")
                with open(src / "src" / "main.tsx", "a", encoding="utf-8") as f:
                    f.write('\ndocument.documentElement.dataset.build = "B";\n')
                self.builds[name] = build(self.root / "B", src=src)
        return self.builds[name]

    def deploy(self, name):
        target, tmp = self.get(name), self.root / "site.new"
        tmp.symlink_to(target)
        tmp.replace(self.link)

    def start(self, password=""):
        self.stop()
        self.n += 1
        env = {"FLOWREADER_PASSWORD": password, "FLOWREADER_WARMUP": "0", "FLOWREADER_STATIC_DIR": str(self.link)}
        self.p = _spawn(UPSTREAM, self.root / f"run{self.n}" / "tmp", env)
        self.password = password

    def stop(self):
        if self.p:
            p, log_path, log_file = self.p
            self.p = None
            try:
                _stop_backend(p, log_path)
            finally:
                log_file.close()


@pytest.fixture(scope="module", autouse=True)
def _evidence():
    yield
    EVID.mkdir(parents=True, exist_ok=True)
    for name, data in (("results.json", RESULTS), ("contrast.json", CONTRAST)):
        if data:
            (EVID / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture(scope="module")
def link():
    li = Link()
    yield li
    li.cut()
    li.srv.close()


@pytest.fixture(scope="module")
def site(link, tmp_path_factory):
    s = Site(tmp_path_factory.mktemp("t42"))
    s.deploy("A")
    s.start()
    yield s
    s.stop()


@pytest.fixture(autouse=True)
def _reset(link, site):
    yield
    link.restore()
    site.deploy("A")
    if site.p is None or site.password:
        site.start()


@pytest.fixture()
def launch(link, site):
    """영구 프로필로 Chrome을 띄운다. 앞서 띄운 것은 먼저 닫는다(앱 완전 종료)."""
    with sync_playwright() as pw:
        now = []

        def run(profile, *, offline=False, lang="ko", width=390, height=844, wait=True):
            quit_app()
            ctx = pw.chromium.launch_persistent_context(str(profile), channel="chrome", viewport={"width": width, "height": height}, locale="ko-KR")
            now.append(ctx)
            ctx.add_init_script(INIT_JS)
            ctx.set_offline(offline)
            pg = ctx.pages[0]
            pg.set_default_timeout(30_000)
            pg.errors, pg.api = [], []
            pg.on("pageerror", lambda e: pg.errors.append(str(e)))
            pg.on("request", lambda r: pg.api.append((r.method, r.url[len(BASE):], r.post_data_json if r.url.endswith("/segments") else None)) if "/api/" in r.url else None)
            pg.goto(BASE + "/")
            if wait:
                pg.get_by_test_id("app-root").wait_for()
            return pg

        def quit_app():
            while now:
                now.pop().close()

        run.quit = quit_app
        yield run
        quit_app()


def readiness(pg):
    e = pg.get_by_test_id("offline-readiness")
    return e.get_attribute("data-state") if e.count() else None


def wait_ready(pg, *states, timeout=60_000):
    pg.wait_for_function("(s) => s.includes(document.querySelector('[data-testid=offline-readiness]')?.dataset.state)", arg=list(states), timeout=timeout)
    state = readiness(pg)
    lang = pg.evaluate("document.documentElement.lang") or "ko"
    assert pg.get_by_test_id("offline-readiness-state").inner_text() == STATE[lang][state]  # 색이 아니라 글자
    return state


@pytest.fixture(scope="module")
def saved(link, site, tmp_path_factory):
    """샘플 1–5·11쪽을 실제로 변환해 저장하고 4쪽·7쪽(미준비) 북마크를 둔 프로필. 읽기 전용 원본이다.
    7쪽 북마크는 구간이 무효화된 뒤 남은 북마크와 같은 저장 값을 직접 넣는다."""
    profile = tmp_path_factory.mktemp("t42-profile") / "p"
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(profile), channel="chrome", viewport={"width": 390, "height": 844}, locale="ko-KR")
        pg = ctx.pages[0]
        pg.set_default_timeout(60_000)
        pg.goto(BASE + "/")
        with pg.expect_response(lambda r: r.url.endswith("/api/documents")) as up:
            pg.set_input_files('[data-testid="file-input"]', str(SAMPLE))
        doc = up.value.json()["documentId"]
        wait_status(pg, "1–5쪽 준비 완료")
        move_segment(pg, 11)
        wait_status(pg, "1–5쪽 준비 완료, 11쪽 준비 완료")
        bar_toggle(pg, block_id_by_text(pg, MARK["text"]))
        pg.evaluate("""([doc, id, text]) => { const k = `flowreader.bookmarks.${doc}`; const l = JSON.parse(localStorage.getItem(k));
            l.push({ documentId: doc, page: 7, blockId: id, textPreview: text, createdAt: new Date().toISOString() }); localStorage.setItem(k, JSON.stringify(l)); }""", [doc, f"{doc}:p7:b1", UNREADY["text"][:40]])
        wait_idb(pg, lambda d: len(d["segments"]) == 2, "1-5 and 11 saved")
        pg.get_by_test_id("reader-back").click()
        assert wait_ready(pg, "ready", "failed") == "ready"
        ctx.close()
    return {"profile": profile, "doc": doc}


@pytest.fixture()
def profile(saved, tmp_path):
    p = tmp_path / "profile"
    shutil.copytree(saved["profile"], p, ignore=shutil.ignore_patterns("Singleton*"))
    return p


def files_of(folder):
    return {"/" + f.relative_to(folder).as_posix(): base64.b64encode(hashlib.sha256(f.read_bytes()).digest()).decode() for f in folder.rglob("*") if f.is_file() and f.name != "sw.js"}


def kept(pg):
    """이 기기에 저장된 것(문서·구간·그림 키와 북마크)."""
    d = pg.evaluate(IDB_JS)
    return {"documents": sorted((x["id"], x["blobSize"]) for x in d["documents"]), "segments": sorted(map(str, (x["key"] for x in d["segments"]))), "assets": sorted((str(x["key"]), x["size"]) for x in d["assets"]),
            "bookmarks": pg.evaluate("Object.fromEntries(Object.entries(localStorage).filter(([k]) => k.startsWith('flowreader.bookmarks.')))")}


def open_doc(pg):
    pg.get_by_test_id("library-open").first.click()
    pg.get_by_test_id("reader-body").wait_for()
    settle_frames(pg, 3)


def disconnect(pg, link):
    link.cut()
    pg.context.set_offline(True)
    pg.get_by_test_id("offline-banner").wait_for()


def reconnect(pg, link):
    link.restore()
    pg.context.set_offline(False)
    pg.get_by_test_id("offline-banner").wait_for(state="detached")


# ---------------------------------------------------------------- C1·C4·C10

def test_q_r3_offline_2_real_c1_c4_cache_holds_every_built_file_and_no_api_response(link, site, profile, launch):
    """C1: Cache Storage = 빌드 산출 목록(`sw.js` 제외)과 경로·내용까지 1:1. C4: `/api/` 키 0, 쿠키 응답 0, `/api/*`는 서비스 워커가 답하지 않음."""
    pg = launch(profile)
    wait_ready(pg, "ready")
    want = files_of(site.get("A"))
    held = pg.evaluate(CACHES_JS)
    assert len(held) == 1 and next(iter(held)).startswith("flowreader-app-"), list(held)
    entries = next(iter(held.values()))
    got = {e["url"][len(BASE):]: e["sha"] for e in entries}
    assert got == want and len(entries) == len(want)
    for need, n in ((r"/index\.html", 1), (r"/manifest\.webmanifest", 1), (r"/(icon-|apple-touch).*\.png", 4), (r"/assets/pdf\.worker.*\.mjs", 1), (r"/pdfjs/cmaps/.*\.bcmap", 168), (r"/pdfjs/standard_fonts/.*\.(ttf|pfb)", 14), (r"/assets/.*\.woff2", 275)):
        assert sum(1 for p in got if re.fullmatch(need, p)) == n, need
    assert [e for e in entries if e["status"] != 200 or e["cookie"] is not None or "/api" in e["url"] or (e["type"].startswith("text/html") != e["url"].endswith("/index.html"))] == []

    seen = []
    pg.on("response", lambda r: seen.append((r.url[len(BASE):], r.from_service_worker)))
    pg.reload()
    open_doc(pg)
    wait_api = [s for s in seen if s[0].startswith("/api/")]
    assert {p for p, _ in wait_api} >= {"/api/session", "/api/health"} and not any(sw for _, sw in wait_api), wait_api
    static = [s for s in seen if not s[0].startswith(("/api/", "blob:")) and s[0] != "/sw.js" and s[0].startswith("/")]
    assert static and all(sw for _, sw in static), static
    assert pg.errors == []

    headers = {p: httpx.get(BASE + p).headers for p in ("/sw.js", "/", "/pdfjs/cmaps/H.bcmap", next(p for p in want if p.endswith(".css")), "/api/health")}
    cc = {p: h.get("cache-control") for p, h in headers.items()}
    assert [v for p, v in cc.items() if not p.startswith("/assets/")] == ["no-cache", "no-cache", "no-cache", None] and "public, max-age=31536000, immutable" in cc.values(), cc
    assert headers["/sw.js"]["content-type"].split(";")[0] in ("text/javascript", "application/javascript")
    RESULTS["c1_c4"] = {"files": len(want), "cached": len(entries), "bytes": sum(f.stat().st_size for f in site.get("A").rglob("*") if f.is_file()), "apiFromServiceWorker": 0, "cacheControl": cc}


# ---------------------------------------------------------------- C2·C5(오프라인 시작)·C14

def read_everything_offline(pg, doc):
    """목록·저장 구간·그림·라이트박스·원본 4쪽 왕복·검색(준비 구간·미준비 텍스트층)·북마크 이동."""
    assert pg.evaluate("navigator.onLine") is False
    assert pg.get_by_test_id("offline-banner").inner_text().replace("\n", "") == BANNER["ko"]
    assert pg.get_by_test_id("screen-auth").count() == 0
    assert "준비: 1–5쪽, 11쪽" in pg.get_by_test_id("library-meta").inner_text()
    open_doc(pg)
    exp = [(b["kind"], b["page"], ns(b.get("text", ""))) for b in KEY["blocks"] if b["page"] <= 5 or b["page"] == 11]
    got = pg.evaluate("() => [...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].map(e => [e.dataset.kind, Number(e.dataset.page), e.dataset.kind === 'figure' ? '' : e.textContent])")
    assert [(k, p, ns(t)) for k, p, t in got] == exp
    figs = pg.locator("[data-testid=reader-body] .fig img")
    assert figs.count() == 2
    pg.wait_for_function("[...document.querySelectorAll('[data-testid=reader-body] .fig img')].every(i => i.complete && i.naturalWidth > 0)")
    assert pg.get_by_test_id("figure-error").count() == 0
    pg.locator('.fig[data-page="4"] [data-testid=fig-trigger]').click()
    pg.wait_for_function("(() => { const i = document.querySelector('.fig-lightbox .lb-img'); return i && i.complete && i.naturalWidth > 0; })()")
    pg.keyboard.press("Escape")
    pg.locator(".fig-lightbox[open]").wait_for(state="detached")
    # 원본 4쪽 왕복: 배너는 상단 1줄 아래, 캔버스와 겹치지 않는다
    source = pg.locator('[data-testid=open-original][data-entry-kind=figure][data-page="4"]')
    source.scroll_into_view_if_needed()
    fig = source.get_attribute("data-for-block")
    source.click()
    pg.wait_for_function("document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '4'")
    ink = pg.evaluate("() => { const c = document.querySelector('[data-testid=original-canvas]'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] < 128) n++; return n; }")
    assert ink > 1000
    box = pg.evaluate("() => { const r = (s) => { const b = document.querySelector(s).getBoundingClientRect(); return [b.top, b.bottom]; }; return { bar: r('.orig-top'), banner: r('[data-testid=offline-banner]'), canvas: r('[data-testid=original-canvas]') }; }")
    assert box["bar"][1] <= box["banner"][0] and box["banner"][1] <= box["canvas"][0], box
    pg.get_by_test_id("back-to-reader").click()
    pg.wait_for_function("(id) => { const e = [...document.querySelectorAll('[data-block-id]')].find(x => x.dataset.blockId === id); const r = e.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight; }", arg=fig)
    # 검색: 준비된 4쪽 정확 결과로 이동, 미준비 7쪽은 텍스트층 미리보기로 찾는다
    do_search(pg, ns(MARK["text"])[:6])
    hit = next(r for r in results(pg) if r["kind"] == "exact")
    assert hit["page"] == 4
    pg.locator(f'[data-testid=search-result][data-for-block="{hit["block"]}"] [data-testid=search-go]').click()
    pg.get_by_test_id("sheet-search").wait_for(state="detached")
    do_search(pg, "헬멧은")
    assert [(r["kind"], r["page"]) for r in results(pg)] == [("preview", 7)]
    close_sheet(pg)
    # 북마크 이동
    pg.evaluate("window.scrollTo(0, 0)")
    open_sheet(pg, "bookmarks")
    pg.locator('[data-testid=bookmark-item][data-page="4"] [data-testid=bookmark-go]').click()
    pg.get_by_test_id("sheet-bookmarks").wait_for(state="detached")
    pg.wait_for_function("(t) => { const e = [...document.querySelectorAll('[data-testid=reader-body] p')].find(x => x.textContent.replace(/\\s+/g, '') === t); const r = e.getBoundingClientRect(); return r.top >= -1 && r.top < innerHeight; }", arg=ns(MARK["text"]))
    # 준비된 구간 칩도 요청 없이 이동한다
    move_segment(pg, 11)
    pg.wait_for_function("document.querySelector('[data-testid=reader-body] section[data-page=\"11\"]').getBoundingClientRect().top < innerHeight")
    assert pg.get_by_test_id("segment-more-error").count() == 0


def test_q_r3_offline_1_real_c2_c5_c14_closed_app_reopens_offline_three_times(link, site, profile, saved, launch):
    """앱을 완전히 닫고 서버까지 내린 뒤(서비스 워커의 요청도 닿지 않음) 오프라인으로 3번 다시 열어 모두 읽는다. 비밀번호가 켜진 서버에서 연 기기와 같다:
    오프라인에서는 비밀번호 화면 없이 저장 문서만, 문서·준비 요청 0. 연결된 상태로 다시 열면 비밀번호 화면(온라인 미인증)."""
    site.stop()
    link.cut()
    with pytest.raises(httpx.TransportError):
        httpx.get(BASE + "/")
    n = len(link.requests)
    for i in range(3):
        pg = launch(profile, offline=True)
        assert wait_ready(pg, "ready", "notReady", "failed") == "ready"
        read_everything_offline(pg, saved["doc"])
        assert pg.errors == []
        assert [r for r in pg.api if r[1].startswith(("/api/documents", "/api/warmup"))] == []  # C14: 오프라인 시작에서 준비 호출 0
        assert pg.locator("[data-testid=app-root]").get_attribute("data-warm-state") == "offline"
        assert pg.evaluate("window.__live")[0] == "오프라인 상태 · 저장한 구간·그림·원본 보기는 계속 읽을 수 있습니다."
        RESULTS.setdefault("c2", []).append({"run": i + 1, "failedApi": sorted({r[1] for r in pg.api})})
    launch.quit()
    assert len(link.requests) == n
    link.restore()
    site.start(password=secrets.token_urlsafe(18))
    pg = launch(profile)
    pg.get_by_test_id("screen-auth").wait_for()
    assert not pg.get_by_test_id("library").is_visible() and not pg.get_by_test_id("offline-readiness").is_visible()


def test_q_r3_offline_1_real_c5_server_down_while_the_device_says_online(link, site, profile, launch):
    """기기는 온라인이라는데 서버에 닿지 않는 경우: 재시도(약 31초)가 도는 동안에도 목록·읽기가 열리고, 끝나면 인증 성공이 아니라 오프라인으로 본다.
    느린 이유: 실제 재시도 간격을 그대로 기다린다."""
    link.cut()
    pg = launch(profile)
    pg.get_by_test_id("library-open").first.wait_for(timeout=10_000)
    assert pg.get_by_test_id("offline-banner").count() == 0 and pg.get_by_test_id("offline-readiness").count() == 0  # 아직 확인 중
    open_doc(pg)
    assert pg.locator("[data-testid=reader-body] [data-block-id]").count() > 0
    pg.get_by_test_id("offline-banner").wait_for(timeout=60_000)
    assert sum(1 for r in pg.api if r[1] == "/api/session") == 6
    assert [r for r in pg.api if r[1] == "/api/warmup"] == []
    # 기기가 온라인이라 하므로 요청은 보낸다. 닿지 않으면 기존 네트워크 오류 문구가 맡는다(지시서 G5)
    pg.get_by_test_id("next-segment").scroll_into_view_if_needed()
    pg.get_by_test_id("next-segment").click()
    pg.get_by_test_id("segment-more-error").wait_for()
    assert pg.get_by_test_id("offline-convert-notice").count() == 0
    assert pg.errors == []


def test_q_r3_offline_2_real_c5_registers_only_after_the_password(link, site, tmp_path, launch):
    """비밀번호 서버 + 새 프로필: 확인 전·틀린 비밀번호까지 등록 0·캐시 0, 맞은 뒤 등록·준비됨. 인증만으로 문서 전송 0."""
    password = secrets.token_urlsafe(18)
    site.start(password=password)
    n = len(link.requests)
    pg = launch(tmp_path / "fresh")
    pg.get_by_test_id("screen-auth").wait_for()
    pg.get_by_test_id("auth-password").fill("wrong-" + secrets.token_hex(4))
    pg.get_by_test_id("auth-submit").click()
    pg.get_by_test_id("auth-error").wait_for()
    pg.wait_for_timeout(2000)
    assert pg.evaluate(REGS_JS) == [] and pg.evaluate(CACHE_SIZES_JS) == {} and [r for r in link.requests[n:] if r[1] == "/sw.js"] == []
    pg.get_by_test_id("auth-password").fill(password)
    pg.get_by_test_id("auth-submit").click()
    wait_ready(pg, "ready")
    assert [r["active"] for r in pg.evaluate(REGS_JS)] == ["activated"]
    held = json.dumps(pg.evaluate(CACHES_JS))
    assert "/api/" not in held and password not in held
    assert [r for r in pg.api if r[1].startswith("/api/documents")] == []
