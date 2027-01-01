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
        self.hold_api, self.asked = False, {}  # 연결마다 마지막으로 요청한 경로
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
                        while self.budget is not None and self.budget <= 0 and self.up and (self.hold_api or not self.asked.get(pair, "").startswith("/api/")):
                            self.lock.wait()
                        if not self.up:
                            break  # 멈춰 둔 응답은 끊을 때 버린다
                        if self.budget is not None:
                            self.budget -= len(data)
                else:
                    lines = [(m.decode(), p.decode()) for m, p in self.LINE.findall(data)]
                    self.requests += lines
                    if lines:
                        self.asked[pair] = lines[-1][1]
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
            self.asked.pop(pair, None)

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

    def stall(self, after=STALL_AFTER, api=False):
        """`after` 바이트를 내보낸 뒤로 응답을 붙잡는다. `api`가 거짓이면 앱 파일만 붙잡고 `/api/*`는 답한다."""
        with self.lock:
            self.budget, self.hold_api = after, api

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

        def run(profile, *, offline=False, prepare=None):
            quit_app()
            ctx = pw.chromium.launch_persistent_context(str(profile), channel="chrome", viewport={"width": 390, "height": 844}, locale="ko-KR")
            now.append(ctx)
            ctx.add_init_script(INIT_JS)
            ctx.set_offline(offline)
            pg = ctx.pages[0]
            pg.set_default_timeout(30_000)
            pg.errors, pg.api = [], []
            pg.on("pageerror", lambda e: pg.errors.append(str(e)))
            pg.on("request", lambda r: pg.api.append((r.method, r.url[len(BASE):], r.post_data_json if r.url.endswith("/segments") else None)) if "/api/" in r.url else None)
            if prepare:
                prepare(pg)  # 앱을 불러오기 전에 할 일(저장소 삭제·용량 제한)
            pg.goto(BASE + "/")
            pg.get_by_test_id("app-root").wait_for()
            return pg

        def quit_app():
            while now:
                now.pop().close()

        run.quit = quit_app
        yield run
        quit_app()


def announced(pg, text):
    """상태 알림(보조기기) 글자가 이 문구가 된다."""
    pg.wait_for_function("(t) => document.querySelector('[data-testid=live-region]').textContent === t", arg=text, timeout=5000)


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
    do_search(pg, MARK["text"][:6])  # 정확 검색은 띄어쓰기를 구분한다(DEC-159)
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
    pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")  # 1–5쪽을 다 읽은 위치: 평소라면 6–10쪽을 미리 준비할 조건(T54)
    settle_frames(pg, 5)
    pg.locator('[data-testid="reader-body"] section[data-page="5"]').evaluate("e => e.scrollIntoView({ block: 'end' })")
    pg.wait_for_timeout(1000)
    assert [r for r in pg.api if r[1] == "/api/warmup" or r[1].endswith("/segments")] == []  # C14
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


def test_q_r3_offline_1_real_c1_c2_pdf_without_embedded_korean_font_offline(link, site, tmp_path, launch):
    """글꼴을 담지 않은 한글 PDF(표준 cMap 필요): 준비한 cMap으로 오프라인에서도 미준비 쪽 검색과 원본 그리기가 된다. PDF는 여기서 만든 6쪽 문서다."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfgen import canvas

    pdfmetrics.registerFont(UnicodeCIDFont("HYSMyeongJo-Medium"))
    path = tmp_path / "no-font.pdf"
    c = canvas.Canvas(str(path))
    for p in range(1, 7):
        c.setFont("HYSMyeongJo-Medium", 16)
        c.drawString(72, 700, f"{p}쪽 강가의 등대는 해가 지면 켜진다")
        c.showPage()
    c.save()
    pg = launch(tmp_path / "fresh")
    pg.set_input_files('[data-testid="file-input"]', str(path))
    wait_status(pg, "1–5쪽 준비 완료")
    wait_idb(pg, lambda d: len(d["segments"]) == 1, "1-5 saved")
    pg.get_by_test_id("reader-back").click()
    wait_ready(pg, "ready")
    launch.quit()
    link.cut()
    pg = launch(tmp_path / "fresh", offline=True)
    open_doc(pg)
    do_search(pg, "등대는")
    assert ("preview", 6) in [(r["kind"], r["page"]) for r in results(pg)]
    close_sheet(pg)
    show_chrome(pg)
    pg.get_by_test_id("dock-original").click()
    pg.wait_for_function("document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '1'")
    # 글자가 그려진 가로 폭(쪽 폭 대비). 숫자 "1"만 그려지면 0.02 안팎이다
    spread = pg.evaluate("() => { const c = document.querySelector('[data-testid=original-canvas]'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let a = c.width, b = 0; for (let i = 0; i < d.length; i += 4) if (d[i] < 160) { const x = (i / 4) % c.width; a = Math.min(a, x); b = Math.max(b, x); } return (b - a) / c.width; }")
    assert spread > 0.3 and pg.errors == []
    # 대조: cMap이 없으면 같은 검색이 그 쪽을 찾지 못한다
    pg.evaluate("async () => { const c = await caches.open((await caches.keys())[0]); for (const r of await c.keys()) if (r.url.includes('/pdfjs/cmaps/')) await c.delete(r); }")
    launch.quit()
    pg = launch(tmp_path / "fresh", offline=True)
    wait_ready(pg, "notReady")
    open_doc(pg)
    do_search(pg, "등대는")
    assert ("preview", 6) not in [(r["kind"], r["page"]) for r in results(pg)]
    RESULTS["cmap"] = {"searchOfflineUnreadyPage": 6, "originalTextSpread": round(spread, 2), "withoutCmaps": "not found"}


# ---------------------------------------------------------------- C9 화면 규칙: 상태 하나를 8가지 모습으로

CARD_JS = """() => [...document.querySelectorAll('[data-testid=offline-readiness] button, [data-testid=choose-file]')].map(b => { const r = b.getBoundingClientRect(); return [b.dataset.testid, r.width, r.height]; })"""
# 오프라인 요소의 글자가 잘리거나 화면 밖으로 나가지 않는가, 이웃과 겹치지 않는가
FIT_JS = """(sels) => sels.flatMap(s => [...document.querySelectorAll(s)]).filter(e => e.getClientRects().length).flatMap(e => {
    const r = e.getBoundingClientRect(), bad = [];
    if (r.left < -0.5 || r.right > document.documentElement.clientWidth + 0.5) bad.push('outside');
    if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1) bad.push('clipped');
    for (const n of [e.previousElementSibling, e.nextElementSibling]) { if (!n || !n.getClientRects().length) continue; const q = n.getBoundingClientRect(); const x = Math.min(r.right, q.right) - Math.max(r.left, q.left), y = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top); if (x > 1 && y > 1) bad.push('overlaps ' + n.tagName); }
    return bad.map(b => [e.dataset.testid || e.className, b]);
})"""
LOOKS = [(w, th, la) for th in ("light", "dark") for la in ("ko", "en") for w in (390, 360)]
BANNER_ITEMS = [("banner text", "[data-testid=offline-banner] p", "text"), ("banner border", "[data-testid=offline-banner]", "border")]
NOTICE_ITEMS = [("notice text", "[data-testid=offline-convert-notice]", "text"), ("notice border", "[data-testid=offline-convert-notice]", "border")]
CARD_ITEMS = [("card title", ".offline-card .offline-title", "text"), ("card desc", ".offline-card .offline-card-desc", "text"), ("card state", "[data-testid=offline-readiness-state]", "text")]


def look(pg, scene, items, width, theme, lang):
    """지금 모습에서 넘침 0·잘림 0·대비·버튼 44px·단일 알림 영역을 본다."""
    settle_frames(pg, 3)
    no_overflow(pg)
    assert pg.evaluate(FIT_JS, ["[data-testid=offline-banner]", "[data-testid=offline-readiness]", "[data-testid=offline-convert-notice]", ".offline-card-text", ".offline-card button"]) == [], (scene, width, theme, lang)
    for r in pg.evaluate(CONTRAST_JS, [{"name": n, "sel": q, "kind": k} for n, q, k in items]):
        CONTRAST.append({"scene": scene, "width": width, "theme": theme, "lang": lang, **r})
        assert not r.get("missing") and r["pass"] is True, (scene, width, theme, lang, r)
    for name, w, h in pg.evaluate(CARD_JS):
        assert w >= 44 and h >= 44, (scene, name, w, h)
    # 알림 영역은 기존 한 곳(원본 보기는 기존 쪽 표시까지 둘). 오프라인 표시에는 없다
    regions = pg.evaluate("() => [...document.querySelectorAll('[role=status], [aria-live]')].map(e => e.dataset.testid)")
    assert regions == (["original-page", "live-region"] if pg.get_by_test_id("original-view").count() else ["live-region"]), regions
    (EVID / "shots").mkdir(parents=True, exist_ok=True)
    path = EVID / "shots" / f"{scene}-{width}-{theme}-{lang}.png"
    if scene == "card-preparing":  # pg.screenshot은 글꼴을 모두 받을 때까지 기다려 연결을 멈춘 장면에서 끝나지 않는다
        path.write_bytes(base64.b64decode(pg.context.new_cdp_session(pg).send("Page.captureScreenshot", {"format": "png"})["data"]))
    else:
        pg.screenshot(path=str(path))


def every_look(pg, scene, items, check=None):
    for width, theme, lang in LOOKS:
        pg.set_viewport_size({"width": width, "height": 844 if width == 390 else 800})
        pick_menu(pg, "theme-group", theme)
        pick_menu(pg, "lang-group", lang)
        if check:
            check(lang)
        look(pg, scene, items, width, theme, lang)
    pg.set_viewport_size({"width": 390, "height": 844})
    pick_menu(pg, "theme-group", "light")
    pick_menu(pg, "lang-group", "ko")


def card_in_every_look(pg, state):
    extra = {"preparing": [("cancel text", "[data-testid=offline-cancel]", "text"), ("cancel border", "[data-testid=offline-cancel]", "border")], "ready": [],
             "failed": [("failed border", "[data-testid=offline-readiness]", "border"), ("retry text", "[data-testid=offline-retry]", "text"), ("retry border", "[data-testid=offline-retry]", "border")],
             "notReady": [("retry text", "[data-testid=offline-retry]", "text"), ("retry border", "[data-testid=offline-retry]", "border")], "updateWaiting": [("apply text", "[data-testid=offline-apply]", "text")]}[state]

    def check(lang):
        assert readiness(pg) == state and pg.get_by_test_id("offline-readiness-state").inner_text() == STATE[lang][state]
        if state not in ("failed", "updateWaiting"):  # DR-07 문구: 홈 화면 추가와는 별도
            assert {"ko": "홈 화면 추가와는 별도", "en": "Separate from Home Screen install"}[lang] in pg.get_by_test_id("offline-readiness").inner_text()

    every_look(pg, f"card-{state}", CARD_ITEMS + extra, check)


# ---------------------------------------------------------------- C6 불완전 준비

FORGET_JS = "async () => { for (const r of await navigator.serviceWorker.getRegistrations()) await r.unregister(); for (const k of await caches.keys()) await caches.delete(k); }"


def without_setup(launch, profile):
    """문서는 저장돼 있지만 오프라인 준비는 한 적 없는 기기로 만든다(등록·앱 캐시·HTTP 캐시 삭제)."""
    pg = launch(profile)
    wait_ready(pg, "ready")
    pg.evaluate(FORGET_JS)
    pg.context.new_cdp_session(pg).send("Network.clearBrowserCache")
    launch.quit()


def no_restart(pg, link, ms=3000, queued=False):
    """가만히 두면 준비가 다시 시작되지 않는다(앱 파일 요청 0). `queued`: 받는 중에 새로 불러와 브라우저가 줄 세워 둔 업데이트 확인이
    취소 뒤에 한 번 돈다. 그때도 바로 멈추므로 파일을 몇 개 넘게 받지 않고, 그 뒤로는 요청이 없다."""
    n = len(link.requests)
    pg.wait_for_timeout(ms)
    files = [r for r in link.requests[n:] if not r[1].startswith("/api/")]
    if not queued:
        assert files == []
        return
    assert files.count(("GET", "/sw.js")) <= 1 and len(files) <= 5, files
    RESULTS["cancel_then_browser_update_check"] = {"requests": len(files)}
    no_restart(pg, link, ms)


def complete(pg, site, name):
    """활성 캐시 하나가 그 빌드의 파일과 1:1이다."""
    held = pg.evaluate(CACHES_JS)
    assert len(held) == 1, list(held)
    assert {e["url"][len(BASE):]: e["sha"] for e in next(iter(held.values()))} == files_of(site.get(name))


def test_q_r3_offline_2_real_c6_c9_first_setup_cut_off_or_cancelled(link, site, profile, launch):
    """처음 준비하는 중 ① 사용자가 취소 → 준비 안 됨, 자동 재시작 0, 다음 실행에서는 준비 ② 연결 끊김 → 실패, 다시 준비로 복구. 저장한 문서·북마크는 그대로."""
    without_setup(launch, profile)
    link.stall()
    pg = launch(profile)
    wait_ready(pg, "preparing")
    pg.wait_for_function("async () => (await caches.keys()).length > 0")
    before = kept(pg)
    assert before["documents"] and before["bookmarks"]
    card_in_every_look(pg, "preparing")
    assert link.stalled() and readiness(pg) == "preparing"
    pg.get_by_test_id("offline-cancel").click()
    wait_ready(pg, "notReady")
    announced(pg, "오프라인 읽기 준비 · 준비 안 됨")
    link.restore()
    card_in_every_look(pg, "notReady")
    no_restart(pg, link)
    assert readiness(pg) == "notReady" and pg.evaluate(CACHE_SIZES_JS) == {} and [r for r in pg.evaluate(REGS_JS) if r["active"] or r["installing"]] == []
    assert kept(pg) == before

    launch.quit()
    link.stall()
    pg = launch(profile)  # 다음 실행: 평소처럼 다시 준비한다
    wait_ready(pg, "preparing")
    deadline = time.time() + 60
    while not link.stalled() and time.time() < deadline:
        pg.wait_for_timeout(100)
    assert link.stalled()
    link.cut()
    wait_ready(pg, "failed")
    announced(pg, "오프라인 읽기 준비 · 실패")
    assert pg.evaluate(CACHE_SIZES_JS) == {} and kept(pg) == before
    link.restore()
    card_in_every_look(pg, "failed")
    no_restart(pg, link)
    assert readiness(pg) == "failed"
    pg.get_by_test_id("offline-retry").click()
    wait_ready(pg, "ready")
    complete(pg, site, "A")
    assert kept(pg) == before and pg.errors == []
    card_in_every_look(pg, "ready")
    RESULTS["c6_first_setup"] = {"cancel": "notReady", "cut": "failed", "retry": "ready"}


def test_q_r3_offline_2_real_c6_storage_quota_exceeded(link, site, profile, launch):
    """용량 부족: 출처 용량을 지금 쓰는 양 + 3 MB로 줄이면 준비는 실패, 문서·북마크는 그대로. 늘리면 다시 준비로 끝난다."""
    without_setup(launch, profile)
    session = {}

    def limit(pg):
        cdp = session["cdp"] = pg.context.new_cdp_session(pg)
        used = cdp.send("Storage.getUsageAndQuota", {"origin": BASE})["usage"]
        cdp.send("Storage.overrideQuotaForOrigin", {"origin": BASE, "quotaSize": used + 3_000_000})
        session["used"] = used

    pg = launch(profile, prepare=limit)
    wait_ready(pg, "failed")
    before = kept(pg)
    assert before["documents"] and before["segments"] and before["bookmarks"]
    assert pg.evaluate(CACHE_SIZES_JS) == {}
    open_doc(pg)
    assert pg.locator("[data-testid=reader-body] [data-block-id]").count() > 0  # 읽기는 계속된다
    pg.get_by_test_id("reader-back").click()
    session["cdp"].send("Storage.overrideQuotaForOrigin", {"origin": BASE})
    pg.get_by_test_id("offline-retry").click()
    wait_ready(pg, "ready")
    complete(pg, site, "A")
    assert kept(pg) == before and pg.errors == []
    RESULTS["c6_quota"] = {"usedBytes": session["used"], "extraBytes": 3_000_000, "state": "failed"}


def test_q_r3_offline_2_real_c6_cached_files_or_document_store_removed(link, site, profile, launch):
    """① 준비한 파일 일부가 지워짐 → 준비 안 됨, 남은 것으로 앱·문서는 열리고 다시 준비하면 1:1로 채워짐 ② 문서 저장소가 지워짐 → 준비 안 됨."""
    pg = launch(profile)
    wait_ready(pg, "ready")
    before = kept(pg)
    gone = pg.evaluate("""async () => { const c = await caches.open((await caches.keys())[0]); const ks = (await c.keys()).filter(r => /pdf\\.worker|\\/pdfjs\\/cmaps\\/H/.test(r.url)); for (const k of ks) await c.delete(k); return ks.length; }""")
    assert gone > 1
    launch.quit()
    link.cut()
    pg = launch(profile, offline=True)
    wait_ready(pg, "notReady")
    open_doc(pg)
    pg.get_by_test_id("reader-back").click()
    pg.get_by_test_id("offline-retry").click()  # 오프라인에서는 채울 수 없다
    wait_ready(pg, "failed")
    reconnect(pg, link)
    no_restart(pg, link)
    assert readiness(pg) == "failed"
    pg.get_by_test_id("offline-retry").click()
    wait_ready(pg, "ready")
    complete(pg, site, "A")
    assert kept(pg) == before

    launch.quit()
    pg = launch(profile, prepare=lambda p: p.context.new_cdp_session(p).send("Storage.clearDataForOrigin", {"origin": BASE, "storageTypes": "indexeddb"}))
    wait_ready(pg, "notReady")
    assert pg.get_by_test_id("library").count() == 0 and kept(pg)["documents"] == []
    assert kept(pg)["bookmarks"] == before["bookmarks"]
    pg.get_by_test_id("offline-retry").click()
    wait_ready(pg, "ready")
    assert pg.errors == []
    RESULTS["c6_removed"] = {"filesDeleted": gone, "afterFiles": "notReady", "afterIndexedDB": "notReady"}


# ---------------------------------------------------------------- C6 업데이트 중단·C7 업데이트 전환·해제

def build_of(pg):
    return pg.evaluate("document.documentElement.dataset.build ?? 'A'")


def hold_update(link, launch, profile):
    """빌드 B를 받는 도중에 멈춘 상태로 만든다."""
    link.stall(200_000)  # sw.js(파일 목록 포함 약 90 KB)는 지나가고 B의 화면 스크립트에서 멈춘다
    pg = launch(profile)
    wait_ready(pg, "preparing")
    deadline = time.time() + 60
    while not link.stalled() and time.time() < deadline:
        pg.wait_for_timeout(100)
    assert link.stalled() and readiness(pg) == "preparing"
    return pg


def test_q_r3_offline_2_real_c6_c7_update_waits_for_every_file_then_switches_on_next_launch(link, site, profile, launch):
    """빌드 B를 받는 동안·취소·중단에는 A가 그대로 일하고, 모두 받은 뒤에만 대기 → 앱을 닫았다 열면 B, 옛 캐시 삭제, 문서·북마크 그대로."""
    pg = launch(profile)
    wait_ready(pg, "ready")
    before, old = kept(pg), list(pg.evaluate(CACHE_SIZES_JS))
    launch.quit()
    site.deploy("B")
    pg = hold_update(link, launch, profile)
    assert build_of(pg) == "A" and set(old) < set(pg.evaluate(CACHE_SIZES_JS))
    pg.reload()  # 아직 다 받지 않았으면 새로 불러와도 A
    pg.get_by_test_id("app-root").wait_for()
    assert build_of(pg) == "A"
    pg.get_by_test_id("library-open").first.wait_for()
    open_doc(pg)
    assert pg.locator("[data-testid=reader-body] [data-block-id]").count() > 0
    pg.get_by_test_id("reader-back").click()
    wait_ready(pg, "preparing")
    pg.get_by_test_id("offline-cancel").click()
    wait_ready(pg, "ready")  # 이전에 끝까지 준비한 버전이 있으므로(DEC-411)
    link.restore()
    no_restart(pg, link, queued=True)
    assert readiness(pg) == "ready" and list(pg.evaluate(CACHE_SIZES_JS)) == old

    launch.quit()
    pg = hold_update(link, launch, profile)  # 다음 실행에서 다시 받다가 이번에는 연결이 끊긴다
    link.cut()
    wait_ready(pg, "failed")
    assert build_of(pg) == "A" and list(pg.evaluate(CACHE_SIZES_JS)) == old and kept(pg) == before
    launch.quit()
    pg = launch(profile, offline=True)
    wait_ready(pg, "ready")
    complete(pg, site, "A")
    open_doc(pg)
    assert build_of(pg) == "A"
    launch.quit()

    link.restore()
    pg = launch(profile)
    wait_ready(pg, "updateWaiting")
    assert build_of(pg) == "A" and len(pg.evaluate(CACHE_SIZES_JS)) == 2
    card_in_every_look(pg, "updateWaiting")
    launch.quit()
    pg = launch(profile)
    wait_ready(pg, "ready")
    assert build_of(pg) == "B"
    complete(pg, site, "B")
    assert kept(pg) == before and pg.errors == []
    RESULTS["c7_next_launch"] = {"whileDownloading": "A", "waiting": "A", "nextLaunch": "B", "cachesAfter": 1}


def test_q_r3_offline_2_real_c7_apply_now_and_release_switch(link, site, profile, launch):
    """`지금 적용`: 파일을 여는 동안은 누를 수 없고, 누르면 새로고침되어 B. 이어서 해제 빌드를 내면 등록·앱 캐시가 스스로 사라지고 문서·북마크는 남는다."""
    pg = launch(profile)
    wait_ready(pg, "ready")
    before = kept(pg)
    launch.quit()
    site.deploy("B")
    pg = launch(profile)
    wait_ready(pg, "updateWaiting")
    link.stall(0, api=True)
    pg.set_input_files('[data-testid="file-input"]', str(OTHER))
    pg.get_by_test_id("open-status").wait_for()
    assert pg.get_by_test_id("offline-apply").is_disabled()
    link.cut()
    pg.get_by_test_id("open-error").wait_for()
    link.restore()
    assert pg.get_by_test_id("offline-apply").is_enabled() and build_of(pg) == "A"
    with pg.expect_navigation():
        pg.get_by_test_id("offline-apply").click()
    wait_ready(pg, "ready")
    assert build_of(pg) == "B"
    complete(pg, site, "B")
    assert kept(pg) == before
    launch.quit()

    site.deploy("off")
    pg = launch(profile)
    pg.wait_for_function("async () => (await navigator.serviceWorker.getRegistrations()).length === 0 && (await caches.keys()).length === 0", timeout=30_000)
    pg.wait_for_function("!navigator.serviceWorker.controller && !!document.querySelector('[data-testid=app-root]')")
    pg.get_by_test_id("library-open").first.wait_for()
    pg.wait_for_timeout(1500)
    assert pg.get_by_test_id("offline-readiness").count() == 0 and build_of(pg) == "A"
    assert pg.evaluate(REGS_JS) == [] and pg.evaluate(CACHE_SIZES_JS) == {} and kept(pg) == before
    open_doc(pg)
    launch.quit()
    site.deploy("A")  # 다시 켜면 평소처럼 준비한다
    pg = launch(profile)
    wait_ready(pg, "ready")
    complete(pg, site, "A")
    assert kept(pg) == before and pg.errors == []
    RESULTS["c7_apply_release"] = {"apply": "B", "release": {"registrations": 0, "caches": 0}, "reenabled": "ready"}


# ---------------------------------------------------------------- C8·C15 변환 불가 안내와 연결 회복

def user_posts(pg):
    """사용자가 일으킨 전송: 업로드와 `purpose` 없는 구간 요청."""
    return [("upload",) if u == "/api/documents" else ("segment", d["startPage"], d["endPage"]) for m, u, d in pg.api if m == "POST" and (u == "/api/documents" or (u.endswith("/segments") and not (d or {}).get("purpose")))]


def go_search(pg):
    do_search(pg, "헬멧은")
    pg.locator('[data-testid=search-result][data-kind=preview][data-page="7"] [data-testid=search-go]').click()


def go_sheet(kind, selector):
    def press(pg):
        open_sheet(pg, kind)
        pg.locator(selector).click()

    return press


def go_inline(selector):
    def press(pg):
        # 가장 불리한 자리: 버튼이 하단 독 바로 위에 있다(안내는 버튼 아래에 생긴다)
        show_chrome(pg)
        pg.evaluate("(s) => { const dock = () => document.querySelector('[data-testid=reader-dock]').getBoundingClientRect().top; window.scrollBy(0, document.querySelector(s).getBoundingClientRect().bottom - dock() + 6); }", selector)
        settle_frames(pg, 3)
        show_chrome(pg)
        pg.locator(selector).click()

    return press


# 경로: 누르는 법, 안내가 들어가는 자리, 시트
PATHS = {
    "panel": (go_inline("[data-testid=next-segment]"), "[data-testid=segment-panel]", None),
    "gap": (go_inline("[data-testid=segment-gap-load]"), "[data-testid=segment-gap]", None),
    "chip": (go_sheet("segments", '[data-testid=segment-chip][data-start="6"]'), "[data-testid=sheet-segments]", "segments"),
    "sheet-next": (go_sheet("segments", "[data-testid=sheet-next-segment]"), "[data-testid=sheet-segments]", "segments"),
    "search": (go_search, '[data-testid=search-result][data-page="7"]', "search"),
    "bookmark": (go_sheet("bookmarks", '[data-testid=bookmark-item][data-page="7"] [data-testid=bookmark-go]'), '[data-testid=bookmark-item][data-page="7"]', "bookmarks"),
}


@pytest.fixture()
def known(link, site):
    """서버가 샘플 문서를 알고 있게 한다(업로드만, 변환 아님). 그러면 다시 누를 때 요청이 정확히 1회다."""
    with open(SAMPLE, "rb") as f:
        assert httpx.post(BASE + "/api/documents", files={"file": (SAMPLE.name, f, "application/pdf")}, timeout=60).status_code in (200, 201)


@pytest.mark.parametrize("path", list(PATHS))
def test_q_r3_offline_2_real_c8_c9_c15_unready_segment_paths(link, site, profile, known, launch, path):
    """미준비 구간 경로마다: 오프라인이면 전송 0·누른 자리에 안내 하나·시트 유지·알림 1회·토스트 0, 연결이 돌아와도 안내는 남고 전송 0, 다시 누르면 1회 요청되고 사라진다."""
    press, place, sheet = PATHS[path]
    pg = launch(profile)
    open_doc(pg)
    disconnect(pg, link)
    pg.wait_for_function("!document.querySelector('[data-testid=toast]')")  # 끊긴 순간의 토스트가 끝난 뒤부터 본다
    pg.evaluate("window.__live = []; window.__toasts = []")
    press(pg)
    notice = pg.get_by_test_id("offline-convert-notice")
    notice.wait_for()
    pg.wait_for_timeout(500)
    assert notice.count() == 1 and pg.locator(f"{place} [data-testid=offline-convert-notice]").count() == 1
    assert notice.inner_text() == NO_SEGMENT["ko"]
    if sheet:
        assert pg.get_by_test_id(f"sheet-{sheet}").is_visible()
    # 누른 자리에서 바로 보인다: 위·아래 끝이 화면 안이고 독·상단 바·시트에 가리지 않는다
    seen = notice.evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.top + 2, r.bottom - 2].map(y => e.contains(document.elementFromPoint(r.left + r.width / 2, y))); }")
    assert seen == [True, True], (seen, notice.bounding_box())
    live, toasts = pg.evaluate("window.__live"), pg.evaluate("window.__toasts")
    assert live.count(NO_SEGMENT["ko"]) == 1 and live[-1] == NO_SEGMENT["ko"]
    assert NO_SEGMENT["ko"] not in toasts and (path == "search" or toasts == []), toasts  # 검색 경로는 검색 결과 수 토스트가 먼저 나온다(기존 동작)
    assert user_posts(pg) == []

    reconnect(pg, link)
    pg.wait_for_timeout(3000)
    assert user_posts(pg) == [] and [r for r in pg.api if r[1] == "/api/warmup" and r[0] == "POST"][1:] == []
    assert notice.count() == 1  # "다시 눌러 주세요"가 지금 필요하다
    AGAIN[path](pg)
    pg.wait_for_function("document.querySelector('[data-testid=reader-body] section[data-page=\"6\"]')", timeout=60_000)
    assert user_posts(pg) == [("segment", 6, 10)]
    assert notice.count() == 0 and pg.errors == []
    RESULTS.setdefault("c15", {})[path] = {"offlineRequests": 0, "autoResent": 0, "pressedAgain": 1}


def _click(selector):
    return lambda pg: pg.locator(selector).click()


AGAIN = {  # 같은 자리의 원래 버튼을 다시 누른다
    "panel": _click("[data-testid=next-segment]"),
    "gap": _click("[data-testid=segment-gap-load]"),
    "chip": _click('[data-testid=segment-chip][data-start="6"]'),
    "sheet-next": _click("[data-testid=sheet-next-segment]"),
    "search": _click('[data-testid=search-result][data-page="7"] [data-testid=search-go]'),
    "bookmark": _click('[data-testid=bookmark-item][data-page="7"] [data-testid=bookmark-go]'),
}


def test_q_r3_offline_2_real_c8_c15_new_pdf(link, site, profile, launch):
    """새 PDF: 오프라인이면 선택 창을 열지 않고 버튼 바로 아래에 안내. 창을 연 사이 끊기면 고른 파일을 보내지 않는다. 연결이 돌아와도 업로드 0, 다시 골라야 1회."""
    pg = launch(profile)
    wait_ready(pg, "ready")
    with pg.expect_file_chooser() as fc:
        pg.get_by_test_id("choose-file").click()
    disconnect(pg, link)
    pg.evaluate("window.__live = []")
    fc.value.set_files(str(OTHER))
    notice = pg.locator("[data-testid=choose-file] + [data-testid=offline-convert-notice]")
    notice.wait_for()
    assert notice.inner_text() == NO_FILE["ko"] and pg.evaluate("window.__live") == [NO_FILE["ko"]]
    pg.locator('nav [data-screen="reader"]').click()  # 화면을 바꾸면 사라진다
    pg.locator('nav [data-screen="open"]').click()
    assert pg.get_by_test_id("offline-convert-notice").count() == 0

    opened = []
    pg.on("filechooser", lambda c: opened.append(c))
    pg.get_by_test_id("choose-file").click()
    notice.wait_for()
    pg.wait_for_timeout(500)
    assert opened == [] and pg.get_by_test_id("choose-file").is_enabled()
    reconnect(pg, link)
    pg.wait_for_timeout(3000)
    assert user_posts(pg) == [] and notice.count() == 1
    pg.get_by_test_id("choose-file").click()
    notice.wait_for(state="detached")
    assert len(opened) == 1 and user_posts(pg) == []
    opened[0].set_files(str(OTHER))
    wait_status(pg, "1–3쪽 준비 완료")
    assert user_posts(pg) == [("upload",), ("segment", 1, 5)] or user_posts(pg) == [("upload",), ("segment", 1, 3)], user_posts(pg)
    assert pg.errors == []
    RESULTS["c15_file"] = {"offlineUploads": 0, "autoResent": 0, "pressedAgain": user_posts(pg)}


def test_q_r3_offline_2_real_c15_notice_goes_with_its_place(link, site, profile, launch):
    """안내는 화면에 하나뿐이고, 시트를 닫거나 화면·문서를 바꾸면 사라진다. 다른 경로를 누르면 그 자리로 옮겨 간다."""
    pg = launch(profile)
    open_doc(pg)
    disconnect(pg, link)
    notice = pg.get_by_test_id("offline-convert-notice")
    for path in ("panel", "chip", "gap", "search", "bookmark"):
        press, place, sheet = PATHS[path]
        press(pg)
        pg.locator(f"{place} [data-testid=offline-convert-notice]").wait_for()
        assert notice.count() == 1, path
        if sheet:
            close_sheet(pg)
            assert notice.count() == 0, path
    PATHS["panel"][0](pg)
    notice.wait_for()
    show_chrome(pg)
    pg.get_by_test_id("dock-original").click()
    pg.get_by_test_id("back-to-reader").click()
    settle_frames(pg, 3)
    assert notice.count() == 0
    PATHS["gap"][0](pg)
    notice.wait_for()
    show_chrome(pg)
    pg.get_by_test_id("reader-back").click()
    open_doc(pg)
    assert notice.count() == 0 and user_posts(pg) == [] and pg.errors == []


def test_q_r3_offline_2_real_c15_saved_document_without_ready_segments(link, site, profile, launch):
    """저장된 구간이 없는 문서(파서 버전이 바뀐 뒤와 같은 상태)는 다시 올려 변환해야 하므로 오프라인에서는 열지 않고 그 항목에 안내한다."""
    pg = launch(profile)
    wait_ready(pg, "ready")
    launch.quit()
    pg = launch(profile, offline=True)
    pg.evaluate("""async () => { const db = await new Promise(r => { const q = indexedDB.open('flowreader'); q.onsuccess = () => r(q.result); }); const tx = db.transaction(['segments', 'assets'], 'readwrite');
        tx.objectStore('segments').clear(); tx.objectStore('assets').clear(); await new Promise(r => { tx.oncomplete = r; }); db.close(); }""")
    pg.reload()
    pg.get_by_test_id("library-open").first.click()
    pg.locator("[data-testid=library-item] [data-testid=offline-convert-notice]").wait_for()
    assert pg.get_by_test_id("screen-open").is_visible() and user_posts(pg) == [] and pg.get_by_test_id("open-error").count() == 0
    no_overflow(pg)


# ---------------------------------------------------------------- C9 읽기·원본·시트의 모습

def test_q_r3_offline_2_real_c9_banner_and_notices_in_every_look(link, site, profile, launch):
    """오프라인 배너(문서 열기·읽기·원본)와 변환 불가 안내(버튼 아래·구간 카드·빈칸·시트 3종)를 390·360 × 라이트·다크 × ko·en에서 본다."""
    pg = launch(profile)
    wait_ready(pg, "ready")
    disconnect(pg, link)
    pg.get_by_test_id("choose-file").click()

    def words(lang):
        assert pg.get_by_test_id("offline-banner").inner_text().replace("\n", "") == BANNER[lang]
        assert pg.get_by_test_id("offline-convert-notice").inner_text() == (NO_FILE if pg.get_by_test_id("screen-open").count() else NO_SEGMENT)[lang]

    every_look(pg, "offline-open", BANNER_ITEMS + NOTICE_ITEMS, words)
    nav = pg.evaluate("() => ['.app-top', '[data-testid=offline-banner]', '.nav'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.top, r.bottom]; })")
    assert nav[0][1] <= nav[1][0] and nav[1][1] <= nav[2][0], nav  # 머리글 바로 아래, .nav 위
    open_doc(pg)
    for path in ("panel", "gap"):
        PATHS[path][0](pg)
        pg.get_by_test_id("offline-convert-notice").wait_for()
        every_look(pg, f"offline-reader-{path}", BANNER_ITEMS + NOTICE_ITEMS, words)
    for width, theme, lang in LOOKS:
        pg.set_viewport_size({"width": width, "height": 844 if width == 390 else 800})
        pick_menu(pg, "theme-group", theme)
        pick_menu(pg, "lang-group", lang)
        pg.evaluate("window.scrollTo(0, 0)")
        show_chrome(pg)
        box = pg.evaluate("() => ['.app-top', '[data-testid=offline-banner]', '[data-testid=doc-info]'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.top, r.bottom]; })")
        assert 0 <= box[1][0] - box[0][1] <= 8.5 and box[1][1] <= box[2][0], (width, lang, box)  # 상단 바 바로 아래, 본문 위
        for path in ("chip", "search", "bookmark"):
            PATHS[path][0](pg)
            pg.get_by_test_id("offline-convert-notice").wait_for()
            words(lang)
            look(pg, f"offline-sheet-{path}", NOTICE_ITEMS, width, theme, lang)
            close_sheet(pg)
        show_chrome(pg)
        pg.get_by_test_id("dock-original").click()
        pg.wait_for_function("document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage")
        assert pg.get_by_test_id("offline-banner").inner_text().replace("\n", "") == BANNER[lang]
        look(pg, "offline-original", BANNER_ITEMS, width, theme, lang)
        box = pg.evaluate("() => ['.orig-top', '[data-testid=offline-banner]', '[data-testid=original-canvas]'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.top, r.bottom]; })")
        assert box[0][1] <= box[1][0] and box[1][1] <= box[2][0], (width, lang, box)
        pg.mouse.click(width // 2, 420)  # 캔버스 1회 탭: 상단이 숨으면 배너도 함께 나간다
        pg.wait_for_function("document.querySelector('[data-testid=original-view]').dataset.chrome === 'hidden' && document.querySelector('[data-testid=offline-banner]').getBoundingClientRect().bottom <= 0")
        pg.mouse.click(width // 2, 420)
        pg.wait_for_function("document.querySelector('[data-testid=original-view]').dataset.chrome === 'shown' && document.querySelector('[data-testid=offline-banner]').getBoundingClientRect().top >= 51")
        pg.get_by_test_id("back-to-reader").click()
    assert user_posts(pg) == [] and pg.errors == []


# ---------------------------------------------------------------- C16 읽던 위치·C14 오프라인 전환

@pytest.mark.parametrize("width,chrome_hidden,sheet", [(390, True, None), (390, False, None), (360, True, None), (390, False, "settings")])
def test_q_r3_offline_2_real_c14_c16_reading_place_stays_when_the_connection_changes(link, site, profile, launch, width, chrome_hidden, sheet):
    """읽는 중 끊김·회복으로 배너가 생기고 사라져도 읽던 블록의 화면 위치 변화 ≤ 2px. 끊긴 순간 토스트. 끝까지 읽어도 미리 준비·서버 준비 요청 0."""
    pg = launch(profile)
    pg.set_viewport_size({"width": width, "height": 800})
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.warmState !== 'idle'")
    open_doc(pg)
    pg.evaluate("window.scrollTo(0, 1500)")
    settle_frames(pg, 5)
    pg.wait_for_timeout(400)
    if not chrome_hidden:
        show_chrome(pg)
    else:
        pg.mouse.wheel(0, 120)
        pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.chrome === 'hidden'")
    if sheet:
        open_sheet(pg, sheet)
    settle_frames(pg, 5)
    pg.wait_for_function("!document.querySelector('[data-testid=toast]')")
    n, a = len(pg.api), pg.evaluate(TOP_JS)
    pg.evaluate("window.__toasts = []; window.__live = []")
    disconnect(pg, link)
    settle_frames(pg, 5)
    b = pg.evaluate(TOP_JS)
    text = "오프라인 상태 · 저장한 구간·그림·원본 보기는 계속 읽을 수 있습니다."
    live = pg.evaluate("window.__live")
    assert pg.evaluate("window.__toasts") == [text] and live.count(text) == 1 and live[-1] == text, live
    pg.wait_for_timeout(500)
    b2 = pg.evaluate(TOP_JS)
    reconnect(pg, link)
    settle_frames(pg, 5)
    c = pg.evaluate(TOP_JS)
    for now in (b, b2, c):
        assert now["id"] == a["id"] and abs(now["top"] - a["top"]) <= 2, (a, b, b2, c)
    assert pg.locator("[data-testid=app-root]").get_attribute("data-chrome") == ("hidden" if chrome_hidden else "shown")
    if sheet:
        close_sheet(pg)
    disconnect(pg, link)
    for page in (3, 4, 5):  # 1–5쪽을 다 읽는다: 연결돼 있으면 6–10쪽을 미리 준비할 위치
        pg.locator(f'[data-testid="reader-body"] section[data-page="{page}"]').evaluate("e => e.scrollIntoView({ block: 'end' })")
        settle_frames(pg, 5)
    pg.wait_for_timeout(1000)
    assert [r for r in pg.api[n:] if r[1].endswith("/segments") or r[1] == "/api/warmup"] == [] and pg.errors == []
    RESULTS.setdefault("c16", []).append({"width": width, "chromeHidden": chrome_hidden, "sheet": sheet, "shiftOffline": round(b["top"] - a["top"], 2), "shiftOnline": round(c["top"] - a["top"], 2)})
