"""T26 e2e (R: 실제 uvicorn + 실제 Docling + 시스템 Chrome + 실제 IndexedDB). Q-R2-LIB-1~3, docs/tasks/T26.md K1~K9.

- 기본 하네스(8000·5173)의 서버 캐시·로그를 건드리지 않도록 이 파일은 자기 전용 백엔드(8013)만 쓴다(T31 교훈: 공유 샘플의 "첫 변환"을 가로채지 않음).
  `npm --prefix frontend run build` 결과를 `FLOWREADER_STATIC_DIR`로 백엔드가 직접 서빙한다(T25와 같은 한 서비스 모양).
  IndexedDB는 출처(127.0.0.1:8013)별이라, 같은 브라우저 컨텍스트를 유지한 채 백엔드만 새로 띄우면 "서버가 문서를 잊은 상태"(빈 캐시·빈 세션)가 된다.
- 서버 임시 폴더(TMPDIR/TEMP/TMP)는 기동마다 새 테스트 폴더로 돌린다. 비밀번호는 끈다(`FLOWREADER_PASSWORD=""`).
- C-09: 로그 단언은 기동마다 새 서버라 그 서버의 절대값을 쓰되, 같은 서버 안에서는 시작 스냅샷과의 차이로 쓴다.
- K8(저장 실패)은 IndexedDB 쓰기 예외를 주입하는 M이다(이름에 mock). 나머지는 R.
증거: docs/evidence/T26/ (idb-summary.json, contrast.json, shots/*.png). PDF 바이트 원문은 남기지 않는다(크기·개수만).
"""
import json
import os
import re
import subprocess
import shutil
import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from conftest import _stop_backend, _wait, bar_toggle, open_sheet, close_sheet, settle_frames
from test_dr03_immersive import hits, no_overflow
from test_t14_design import CONTRAST_JS
from prefetch_rules import is_prefetch_request, user_events

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
SAMPLE = SAMPLES / "sample-11p.pdf"
OTHER = SAMPLES / "sample-other-3p.pdf"
KEY = json.loads((SAMPLE.with_name("sample-11p.answer.json")).read_text(encoding="utf-8"))
EVID = ROOT / "docs" / "evidence" / "T26"
SHOTS = EVID / "shots"
DIST = ROOT / "frontend" / "dist"
PORT = 8013
BASE = f"http://127.0.0.1:{PORT}"
SLOW_MS = 240_000  # Docling 모델 로드·변환 대기 상한(다른 e2e와 같은 값)
SIZES = {390: 844, 360: 800}

DEVICE_NOTICE = {
    "ko": "연 PDF와 변환 결과는 다시 열 수 있도록 이 기기의 브라우저에 저장됩니다. 오래 사용하지 않거나 기기 저장 공간이 부족하면 브라우저가 지울 수 있으며, 목록에서 직접 삭제할 수 있습니다.",
    "en": "Opened PDFs and converted text are saved in this device's browser so you can reopen them. The browser may clear them if unused for a long time or if storage runs low. You can delete them from the list.",
}
SAVE_FAILED = "이 기기에 저장하지 못했습니다. 지금 읽기는 계속할 수 있지만 목록에서 다시 열지 못할 수 있습니다."
DELETED = "{name} 저장본을 이 기기에서 삭제했습니다."
TEXT = {
    "ko": {"pages": "총 {n}쪽", "ready": "준비: {r}", "last": "마지막으로 연 시각 ", "empty": "아직 이 기기에 저장된 PDF가 없습니다.", "title": "이 기기에 저장된 PDF", "open": "열기", "delete": "삭제"},
    "en": {"pages": "{n} pages", "ready": "Ready: {r}", "last": "Last opened ", "empty": "No PDFs are saved on this device yet.", "title": "PDFs saved on this device", "open": "Open", "delete": "Delete"},
}
CONTRAST = {}
SUMMARY = {}
RESULTS = {}

# 화면에 보이는 블록(정답표와 같은 모양): T05 test_segments.dom_blocks와 같은 방식
DOM_BLOCKS = """() => [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].map(e => ({
    id: e.dataset.blockId, kind: e.dataset.kind, page: Number(e.dataset.page), text: e.dataset.kind === 'figure' ? '' : e.textContent }))"""

# IndexedDB 내용 요약(PDF·그림 바이트는 크기만). 앱이 DB를 만들기 전에 열면 빈 v1 DB가 생기므로 존재할 때만 연다.
IDB_JS = """async () => {
    if (!(await indexedDB.databases()).some(d => d.name === 'flowreader')) return null;
    const db = await new Promise((res, rej) => { const r = indexedDB.open('flowreader'); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
    const all = (name) => new Promise((res, rej) => { const tx = db.transaction(name); const s = tx.objectStore(name); const k = s.getAllKeys(); const v = s.getAll();
        tx.oncomplete = () => res({ keys: k.result, vals: v.result }); tx.onerror = () => rej(tx.error); });
    const d = await all('documents'), g = await all('segments'), a = await all('assets');
    db.close();
    return {
        version: db.version,
        documents: d.vals.map(x => ({ id: x.documentId, fileName: x.fileName, totalPages: x.totalPages, parserVersion: x.parserVersion, lastOpenedAt: x.lastOpenedAt, size: x.size, blobSize: x.pdf.size, blobType: x.pdf.type })),
        segments: g.keys.map((k, i) => ({ key: k, blocks: g.vals[i].blocks.length, noTextPages: g.vals[i].noTextPages, savedAt: g.vals[i].savedAt })),
        assets: a.keys.map((k, i) => ({ key: k, size: a.vals[i].size, type: a.vals[i].type })),
    };
}"""

# 저장된 parserVersion을 다른 값으로 바꾼다(K6 무효화 준비). 키 성분이라 지우고 새 키로 다시 넣는다.
STALE_JS = """async (stale) => {
    const db = await new Promise((res, rej) => { const r = indexedDB.open('flowreader'); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
    const tx = db.transaction(['documents', 'segments', 'assets'], 'readwrite');
    const rekey = (name) => { const s = tx.objectStore(name); const k = s.getAllKeys(); const v = s.getAll();
        v.onsuccess = () => k.result.forEach((key, i) => { s.delete(key); const nk = [...key]; nk[1] = stale; s.put(v.result[i], nk); }); };
    rekey('segments'); rekey('assets');
    const d = tx.objectStore('documents'); const dv = d.getAll(); dv.onsuccess = () => dv.result.forEach(x => d.put({ ...x, parserVersion: stale }));
    await new Promise((res, rej) => { tx.oncomplete = res; tx.onerror = () => rej(tx.error); });
    db.close();
}"""

# persist 호출 횟수(페이지 수명)와 상태 알림 글자 변화 기록
INIT_JS = """(() => {
    window.__persistCalls = 0;
    const s = navigator.storage;
    if (s && typeof s.persist === 'function') { const orig = s.persist.bind(s); s.persist = () => { window.__persistCalls++; return orig(); }; }
    window.__live = [];
    const hook = () => { const el = document.querySelector('[data-testid=live-region]'); if (!el) return false;
        new MutationObserver(() => window.__live.push(el.textContent)).observe(el, { childList: true, characterData: true, subtree: true }); return true; };
    const t = setInterval(() => { if (hook()) clearInterval(t); }, 10);
})()"""

# K8(M): IndexedDB 쓰기 예외 주입. put이 항상 QuotaExceededError를 던진다.
FAIL_PUT_JS = """IDBObjectStore.prototype.put = function () { throw new DOMException('injected', 'QuotaExceededError'); };"""


def ns(s):
    return re.sub(r"\s+", "", s or "")


@pytest.fixture(scope="module", autouse=True)
def _evidence():
    CONTRAST.clear()
    SUMMARY.clear()
    yield
    EVID.mkdir(parents=True, exist_ok=True)
    if CONTRAST:
        out = {"method": "WCAG 2.x relative luminance ratio of getComputedStyle color over composited background (CONTRAST_JS of T14); text 4.5", "results": dict(sorted(CONTRAST.items()))}
        (EVID / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if SUMMARY:
        (EVID / "idb-summary.json").write_text(json.dumps(SUMMARY, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("T26 RESULTS", json.dumps(RESULTS, ensure_ascii=False))


@pytest.fixture(scope="module")
def static_dist():
    r = subprocess.run([shutil.which("npm"), "--prefix", str(ROOT / "frontend"), "run", "build"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert (DIST / "index.html").is_file()
    return DIST


class Server:
    """8013 전용 백엔드. restart()는 정상 종료(lifespan) 뒤 새 임시 폴더로 다시 띄운다 = 빈 캐시·빈 세션."""

    def __init__(self, dist, root):
        self.dist, self.root, self.n, self.p = dist, root, 0, None

    def start(self):
        self.n += 1
        tmp = self.root / f"run{self.n}" / "tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        env.update({"TMPDIR": str(tmp), "TEMP": str(tmp), "TMP": str(tmp), "FLOWREADER_STATIC_DIR": str(self.dist), "FLOWREADER_PASSWORD": ""})
        self.log_path = tmp.parent / "backend.log"
        self.log_file = open(self.log_path, "wb")
        self.p = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
            cwd=ROOT / "backend", env=env, stdout=self.log_file, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        _wait(f"{BASE}/api/health")

    def stop(self):
        if self.p is None:
            return
        try:
            _stop_backend(self.p, self.log_path)
        finally:
            self.log_file.close()
            self.p = None

    def restart(self):
        self.stop()
        self.start()


@pytest.fixture(scope="module")
def server(static_dist, tmp_path_factory):
    s = Server(static_dist, tmp_path_factory.mktemp("t26"))
    s.start()
    try:
        yield s
    finally:
        s.stop()


@pytest.fixture()
def browser(server):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


def new_page(browser, width=390, height=844, storage=None, init=(INIT_JS,)):
    ctx = browser.new_context(viewport={"width": width, "height": height})
    if storage:
        ctx.add_init_script("".join(f"try{{localStorage.setItem({json.dumps(k)},{json.dumps(v)})}}catch(e){{}};" for k, v in storage.items()))
    for js in init:
        ctx.add_init_script(js)
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.page_errors = errors
    return pg


def goto(pg):
    pg.goto(BASE + "/")
    pg.get_by_test_id("app-root").wait_for()


def idb(pg):
    return pg.evaluate(IDB_JS)


def wait_idb(pg, pred, what, timeout_s=30):
    """저장은 준비 뒤 비동기로 끝난다: 조건이 맞을 때까지 다시 읽는다(최대 timeout_s, 100ms 간격 폴링)."""
    last = None
    for _ in range(timeout_s * 10):
        last = idb(pg)
        if last is not None and pred(last):
            return last
        pg.wait_for_timeout(100)
    raise AssertionError(f"IndexedDB not as expected ({what}): {json.dumps(last, ensure_ascii=False)[:1500]}")


def pick_file(pg, path):
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        pg.set_input_files('[data-testid="file-input"]', str(path))
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    pg.get_by_test_id("reader-body").wait_for(timeout=SLOW_MS)
    return up.value.json()


def to_open(pg):
    pg.get_by_test_id("reader-back").click()
    pg.get_by_test_id("screen-open").wait_for()


def wait_status(pg, text):
    pg.wait_for_function("(t) => document.querySelector('[data-testid=segment-status]')?.textContent === t", arg=text, timeout=SLOW_MS)


def next_segment(pg, status):
    pg.get_by_test_id("next-segment").click()
    wait_status(pg, status)


def log_counts(pg, doc_id):
    r = pg.request.get(f"{BASE}/api/documents/{doc_id}/log")
    assert r.status == 200, r.status
    ev = r.json()["events"]
    return ev


def library_items(pg):
    return pg.evaluate("""() => [...document.querySelectorAll('[data-testid=library-item]')].map(li => ({ id: li.dataset.documentId,
        name: li.querySelector('[data-testid=library-open]').textContent, openAria: li.querySelector('[data-testid=library-open]').getAttribute('aria-label'),
        delAria: li.querySelector('[data-testid=library-delete]').getAttribute('aria-label'), meta: li.querySelector('[data-testid=library-meta]').textContent }))""")


def wait_library(pg, n):
    pg.wait_for_function("(n) => document.querySelectorAll('[data-testid=library-item]').length === n", arg=n)
    return library_items(pg)


def assert_matches_key(pg, last_page):
    exp = [b for b in KEY["blocks"] if b["page"] <= last_page]
    got = pg.evaluate(DOM_BLOCKS)
    assert len(got) == len(exp), (len(got), len(exp))
    assert len({g["id"] for g in got}) == len(got)
    for i, (g, x) in enumerate(zip(got, exp)):
        assert (g["kind"], g["page"], ns(g["text"])) == (x["kind"], x["page"], ns(x.get("text", ""))), i


def block_id_by_text(pg, text):
    bid = pg.evaluate(
        """(want) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] p[data-kind="paragraph"]')].find(x => x.textContent.replace(/\\s+/g, '') === want); return e ? e.dataset.blockId : null; }""",
        ns(text),
    )
    assert bid, text
    return bid


def top_of(pg, bid):
    return pg.evaluate(
        """(id) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id); return e ? e.getBoundingClientRect().top : null; }""",
        bid,
    )


def api_doc_requests(reqs):
    return [r for r in reqs if "/api/documents" in r[1]]


# ------------------------------------------------------------------------------------------------
def test_t26_k1_k2_k3_k4_k5_k7_real_save_list_reopen_after_restart_reupload_bookmark_delete(browser, server):
    """한 브라우저 컨텍스트(같은 IndexedDB)로: 저장(K1) → 목록(K2) → 백엔드 재기동 뒤 목록에서 열기(K3) → 11쪽 재업로드(K4) → 북마크·격리(K5) → 삭제(K7).
    느린 이유: 실제 Docling 변환(1–5, 6–10, 보조 1–3, 재기동 뒤 11) + 백엔드 재기동 1회. 단계가 앞 단계의 저장 상태를 이어 쓰므로 한 흐름으로 둔다."""
    pg = new_page(browser)
    goto(pg)
    assert idb(pg) is None or idb(pg)["documents"] == []  # 새 컨텍스트: 저장 0

    # --- K1: 열기 → 1–5 준비 → documents 1(Blob 크기 = 파일 크기), segments 1, assets 2, 블록 수 = 화면 블록 수, persist 1회
    up = pick_file(pg, SAMPLE)
    doc_id = up["documentId"]
    wait_status(pg, "1–5쪽 준비 완료")
    st = wait_idb(pg, lambda d: len(d["segments"]) == 1 and len(d["assets"]) == 2, "after 1-5")
    size = SAMPLE.stat().st_size
    assert [(d["id"], d["fileName"], d["totalPages"], d["size"], d["blobSize"], d["blobType"]) for d in st["documents"]] == [(doc_id, "sample-11p.pdf", 11, size, size, "application/pdf")]
    assert st["version"] == 1
    assert [s["key"][0] for s in st["segments"]] == [doc_id] and [s["key"][2:] for s in st["segments"]] == [[1, 5]]
    parser_version = st["segments"][0]["key"][1]
    assert parser_version == st["documents"][0]["parserVersion"] == up["parserVersion"]
    shown = pg.evaluate("document.querySelectorAll('[data-testid=reader-body] [data-block-id]').length")
    assert st["segments"][0]["blocks"] == shown
    assert len(st["assets"]) == pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] figure[data-block-id]')].length") == 2
    assert all(a["size"] > 0 and a["type"].startswith("image/") for a in st["assets"])
    assert pg.evaluate("window.__persistCalls") == 1
    persist = pg.evaluate("document.documentElement.dataset.storagePersist")
    assert persist in ("granted", "denied", "unsupported")
    RESULTS["persist"] = persist
    # 다음 구간 뒤 segments 2·assets 3
    next_segment(pg, "1–10쪽 준비 완료")
    st = wait_idb(pg, lambda d: len(d["segments"]) == 2 and len(d["assets"]) == 3, "after 6-10")
    shown = pg.evaluate("document.querySelectorAll('[data-testid=reader-body] [data-block-id]').length")
    assert sum(s["blocks"] for s in st["segments"]) == shown
    figs = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] figure[data-block-id]')].length")
    assert len(st["assets"]) == figs == 3
    SUMMARY["k1_after_1_10"] = st
    # 같은 문서를 다시 골라 저장: documents 1 그대로, persist 재요청 0
    opened0 = st["documents"][0]["lastOpenedAt"]
    to_open(pg)
    pick_file(pg, SAMPLE)
    wait_status(pg, "1–5쪽 준비 완료")
    st = wait_idb(pg, lambda d: d["documents"][0]["lastOpenedAt"] != opened0, "re-save updates lastOpenedAt")  # 재저장이 끝난 뒤 본다
    assert pg.evaluate("window.__persistCalls") == 1  # 같은 문서 재저장: persist 재요청 0
    assert len(st["documents"]) == 1 and len(st["segments"]) == 2 and st["documents"][0]["blobSize"] == size

    # --- K2: 새로고침 뒤 목록 1건(파일명·총 11쪽·마지막 연 시각·준비 1–10쪽), 보조 PDF를 열면 최근순 2건
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    items = wait_library(pg, 1)
    assert items[0]["id"] == doc_id and items[0]["name"] == "sample-11p.pdf"
    assert items[0]["openAria"] == "열기 · sample-11p.pdf" and items[0]["delAria"] == "삭제 · sample-11p.pdf"
    assert items[0]["meta"].startswith("총 11쪽 · 준비: 1–10쪽 · 마지막으로 연 시각 "), items[0]["meta"]
    assert re.search(r"\d{4}\. \d{1,2}\. \d{1,2}\. (오전|오후) \d{1,2}:\d{2}$", items[0]["meta"]), items[0]["meta"]
    other = pick_file(pg, OTHER)
    other_id = other["documentId"]
    wait_status(pg, "1–3쪽 준비 완료")
    wait_idb(pg, lambda d: len(d["documents"]) == 2 and any(s["key"][0] == other_id for s in d["segments"]), "other saved")
    assert pg.evaluate("window.__persistCalls") == 1  # 새로고침한 페이지에서 새 문서 기록을 처음 만들 때 1회(페이지 수명당 최대 1회)
    to_open(pg)
    items = wait_library(pg, 2)
    assert [i["id"] for i in items] == [other_id, doc_id]  # 최근순
    assert items[0]["meta"].startswith("총 3쪽 · 준비: 1–3쪽 · "), items[0]["meta"]
    SHOTS.mkdir(parents=True, exist_ok=True)
    pg.screenshot(path=str(SHOTS / "k2-list-light-ko-390.png"))
    before_restart = idb(pg)

    # --- K3: 백엔드를 새로 띄운 뒤(빈 캐시·빈 세션) 목록에서 샘플 열기 → 서버 요청 0, 1–10 정답표, 그림 3개 Blob URL, 원본 4쪽 왕복
    server.restart()
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    wait_library(pg, 2)
    reqs = []
    pg.on("request", lambda r: reqs.append((r.method, r.url)))
    pg.locator(f'[data-testid=library-item][data-document-id="{doc_id}"] [data-testid=library-open]').click()
    pg.get_by_test_id("screen-reader").wait_for()
    wait_status(pg, "1–10쪽 준비 완료")
    assert_matches_key(pg, 10)
    pg.wait_for_function("[...document.querySelectorAll('[data-testid=reader-body] img')].length === 3 && [...document.querySelectorAll('[data-testid=reader-body] img')].every(i => i.complete && i.naturalWidth > 0)")
    imgs = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] img')].map(i => i.src)")
    assert len(imgs) == 3 and all(s.startswith("blob:") for s in imgs), imgs
    target = KEY["designated"]["bookmarkBlock"]
    bid = block_id_by_text(pg, target["text"])
    pg.evaluate(
        """(id) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id); window.scrollTo(0, window.scrollY + e.getBoundingClientRect().top - 2); }""",
        bid,
    )
    settle_frames(pg, 3)
    pg.locator('[data-testid="reader-body"] section.page[data-page="4"] [data-entry-kind="page"]').dispatch_event("click")
    pg.get_by_test_id("original-view").wait_for()
    pg.wait_for_function("document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '4'", timeout=60_000)
    assert pg.get_by_test_id("original-page").inner_text().startswith("원본 4/")
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("reader-body").wait_for()
    settle_frames(pg, 3)
    t = top_of(pg, bid)
    assert t is not None and 0 <= t < 844, t
    assert api_doc_requests(reqs) == [], api_doc_requests(reqs)  # 목록에서 열기·원본 왕복 동안 /api/documents* 0
    RESULTS["k3_requests_all"] = [r for r in reqs if "/api/" in r[1]]

    # --- K4: 11쪽 요청 → segments 404 → POST /api/documents 1 → segments 재시도 1, 서버 로그 open 1·segment_request(11) 1·parse(11) 1, 1–10 parse 0
    resp = []
    pg.on("response", lambda r: resp.append((r.request.method, r.url.replace(BASE, ""), r.status)) if "/api/documents" in r.url and not is_prefetch_request(r.request) else None)  # T54: 버튼까지 스크롤할 때 나가는 미리 준비(404 뒤 중단)는 세지 않는다
    next_segment(pg, "1–11쪽 준비 완료")
    seq = [x for x in resp if not x[1].endswith("/log")]
    assert seq == [("POST", f"/api/documents/{doc_id}/segments", 404), ("POST", "/api/documents", 201), ("POST", f"/api/documents/{doc_id}/segments", 200)], seq
    ev = log_counts(pg, doc_id)
    kinds = [(e["event"], e.get("start"), e.get("end")) for e in ev]
    assert sum(1 for e in ev if e["event"] == "open") == 1, kinds
    assert [(e["start"], e["end"]) for e in user_events(ev) if e["event"] == "segment_request"] == [(11, 11)], kinds
    assert [(e["start"], e["end"]) for e in ev if e["event"] == "parse"] == [(11, 11)], kinds
    assert [e for e in ev if e["event"] == "parse" and e["start"] <= 10] == []
    assert all(e["documentId"] == doc_id for e in ev)
    st = wait_idb(pg, lambda d: sum(1 for s in d["segments"] if s["key"][0] == doc_id) == 3, "11 saved")
    RESULTS["k4_log"] = kinds

    # --- K5: 재열기 뒤 4쪽 북마크 → 목록 이동 → 같은 문단(정답표). 두 번째 문서의 북마크 목록에 첫 문서 항목 0, 구간 섞임 0
    bar_toggle(pg, bid)
    pg.evaluate("window.scrollTo(0, 0)")
    settle_frames(pg, 3)
    open_sheet(pg, "bookmarks")
    item = pg.locator(f'[data-testid=bookmark-item][data-block-id="{bid}"]')
    assert item.count() == 1
    item.get_by_test_id("bookmark-go").click()
    settle_frames(pg, 3)
    t = top_of(pg, bid)
    assert t is not None and 0 <= t < 844, t
    el_text = pg.evaluate("(id) => [...document.querySelectorAll('[data-testid=reader-body] p[data-block-id]')].find(x => x.dataset.blockId === id).textContent", bid)
    assert ns(el_text) == ns(target["text"])
    bm_key = f"flowreader.bookmarks.{doc_id}"
    assert pg.evaluate("(k) => localStorage.getItem(k)", bm_key)
    to_open(pg)
    reqs.clear()
    pg.locator(f'[data-testid=library-item][data-document-id="{other_id}"] [data-testid=library-open]').click()
    pg.get_by_test_id("screen-reader").wait_for()
    wait_status(pg, "1–3쪽 준비 완료")
    assert pg.get_by_test_id("doc-name").inner_text() == "sample-other-3p.pdf"
    ids = [b["id"] for b in pg.evaluate(DOM_BLOCKS)]
    assert ids and all(i.startswith(other_id) for i in ids) and not any(i.startswith(doc_id) for i in ids)
    open_sheet(pg, "bookmarks")
    assert pg.locator("[data-testid=bookmark-item]").count() == 0
    close_sheet(pg)
    assert api_doc_requests(reqs) == []

    # --- K7: 샘플 삭제 → 목록에서 사라짐, 그 문서 저장분 0, 다른 문서 불변, 북마크 키 유지, 삭제 알림 1회(role=status)
    to_open(pg)
    wait_library(pg, 2)
    before = idb(pg)
    other_before = {k: [x for x in before[k] if (x.get("id") or x["key"][0]) == other_id] for k in ("documents", "segments", "assets")}
    pg.evaluate("window.__live.length = 0")
    pg.locator(f'[data-testid=library-item][data-document-id="{doc_id}"] [data-testid=library-delete]').click()
    items = wait_library(pg, 1)
    assert [i["id"] for i in items] == [other_id]
    after = idb(pg)
    assert [x for x in after["documents"] if x["id"] == doc_id] == []
    assert [x for x in after["segments"] if x["key"][0] == doc_id] == [] and [x for x in after["assets"] if x["key"][0] == doc_id] == []
    assert {k: [x for x in after[k] if (x.get("id") or x["key"][0]) == other_id] for k in ("documents", "segments", "assets")} == other_before
    assert pg.evaluate("(k) => localStorage.getItem(k)", bm_key)
    want = DELETED.format(name="sample-11p.pdf")
    pg.wait_for_function("(t) => document.querySelector('[data-testid=live-region]').textContent === t", arg=want)
    settle_frames(pg, 5)
    assert pg.evaluate("window.__live").count(want) == 1
    assert pg.evaluate("document.querySelectorAll('[role=status]').length") == 1
    SUMMARY["k2_before_restart"] = before_restart
    SUMMARY["k7_after_delete"] = after
    assert pg.page_errors == []
    pg.context.close()


def test_t26_k6_real_parser_version_change_drops_saved_segments_keeps_pdf_and_bookmark_then_converts_1_5_only(browser, server):
    """K6(Q-NF-DATA-1): 저장 parserVersion을 다른 값으로 바꾼 뒤 시작 → 그 문서 segments·assets 0, documents·북마크 유지,
    목록에서 열면 준비 구간 없음으로 시작해 1–5쪽만 parse. 느린 이유: 실제 변환 + parse 횟수를 정확히 보려고 백엔드 재기동 1회."""
    pg = new_page(browser)
    goto(pg)
    up = pick_file(pg, SAMPLE)
    doc_id = up["documentId"]
    wait_status(pg, "1–5쪽 준비 완료")
    wait_idb(pg, lambda d: len(d["segments"]) == 1 and len(d["assets"]) == 2, "saved 1-5")
    bid = block_id_by_text(pg, KEY["designated"]["bookmarkBlock"]["text"])
    bar_toggle(pg, bid)
    bm_key = f"flowreader.bookmarks.{doc_id}"
    bm = pg.evaluate("(k) => localStorage.getItem(k)", bm_key)
    assert bm and bid in bm
    pg.evaluate(STALE_JS, "stale-parser-0")
    st = idb(pg)
    assert {s["key"][1] for s in st["segments"]} == {"stale-parser-0"} and {a["key"][1] for a in st["assets"]} == {"stale-parser-0"}
    server.restart()  # 새 서버: 이 문서의 parse를 처음부터 센다
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    items = wait_library(pg, 1)
    st = wait_idb(pg, lambda d: d["segments"] == [] and d["assets"] == [], "invalidated")
    assert [(d["id"], d["parserVersion"], d["blobSize"]) for d in st["documents"]] == [(doc_id, up["parserVersion"], SAMPLE.stat().st_size)]
    assert pg.evaluate("(k) => localStorage.getItem(k)", bm_key) == bm
    assert items[0]["meta"].startswith("총 11쪽 · 마지막으로 연 시각 ") and "준비" not in items[0]["meta"], items[0]["meta"]
    SUMMARY["k6_after_invalidate"] = st
    reqs = []
    pg.on("request", lambda r: reqs.append((r.method, r.url.replace(BASE, ""))) if "/api/documents" in r.url else None)
    pg.get_by_test_id("library-open").click()
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    wait_status(pg, "1–5쪽 준비 완료")
    assert_matches_key(pg, 5)
    assert [r for r in reqs if "/assets/" not in r[1]] == [("POST", "/api/documents"), ("POST", f"/api/documents/{doc_id}/segments")]
    ev = log_counts(pg, doc_id)
    assert [(e["start"], e["end"]) for e in ev if e["event"] == "parse"] == [(1, 5)], ev
    assert [(e["start"], e["end"]) for e in ev if e["event"] == "segment_request"] == [(1, 5)]
    st = wait_idb(pg, lambda d: len(d["segments"]) == 1, "re-saved 1-5")
    assert [s["key"][1] for s in st["segments"]] == [up["parserVersion"]]
    assert pg.page_errors == []
    pg.context.close()


def test_t26_k8_mock_injected_storage_write_failure_shows_text_once_and_reading_continues(browser, server):
    """K8(M 주입): IndexedDB put이 항상 QuotaExceededError를 던지게 한 컨텍스트. library.saveFailed 글자 1회, 상태 알림 1회,
    읽기·다음 구간 계속, 페이지 오류 0, 저장 0. 서버·파서는 실제(R)지만 저장 실패는 주입이므로 M이다."""
    pg = new_page(browser, init=(INIT_JS, FAIL_PUT_JS))
    goto(pg)
    pick_file(pg, SAMPLE)
    wait_status(pg, "1–5쪽 준비 완료")
    pg.get_by_test_id("library-save-error").wait_for()
    assert pg.locator("[data-testid=library-save-error]").all_inner_texts() == [SAVE_FAILED]
    assert pg.get_by_test_id("library-save-error").get_attribute("role") is None
    next_segment(pg, "1–10쪽 준비 완료")
    assert_matches_key(pg, 10)
    assert pg.locator("[data-testid=library-save-error]").count() == 1
    live = pg.evaluate("window.__live")
    assert live.count(SAVE_FAILED) == 1, live
    st = idb(pg)
    assert st is None or (st["documents"] == [] and st["segments"] == [] and st["assets"] == [])
    assert pg.page_errors == []
    to_open(pg)
    assert pg.get_by_test_id("library").count() == 0  # 저장된 것이 없으므로 목록 카드 없음
    pg.context.close()


LIB_ITEMS = [("library title", "[data-testid=library-title]", "text"), ("library file name (open button)", "[data-testid=library-open]", "text"),
             ("library delete button", "[data-testid=library-delete]", "text"), ("library meta", "[data-testid=library-meta]", "text"),
             ("device notice", "[data-testid=open-device-notice]", "text"), ("retention notice", "[data-testid=open-retention-notice]", "text")]

# 목록·안내 요소의 상자: 뷰포트 가로 안, 글자 잘림(scrollWidth > clientWidth) 0
BOX_JS = """(sels) => sels.flatMap(s => [...document.querySelectorAll(s)].map(e => { const r = e.getBoundingClientRect();
    return { sel: s, left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: r.width, h: r.height, clipX: e.scrollWidth - e.clientWidth, clipY: e.scrollHeight - e.clientHeight, ov: getComputedStyle(e).overflow }; }))"""


@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("lang", ["ko", "en"])
def test_t26_k9_real_list_and_device_notice_layout_contrast(browser, server, lang, theme, width):
    """K9: 목록 2건·기기 저장 안내가 390·360 × 라이트·다크 × ko·en에서 가로 넘침 0·잘림 0·겹침 0, 버튼 >= 44px, 대비 >= 4.5, role=status 1곳.
    마지막 항목까지 지운 뒤 "없음" 글자도 같은 기준. 입력은 실제 샘플 2개(이 서버에서 이미 변환됐으면 캐시 적중)."""
    pg = new_page(browser, width, SIZES[width], storage={"flowreader.theme": theme, "flowreader.lang": lang})
    goto(pg)
    T = TEXT[lang]
    assert pg.get_by_test_id("open-device-notice").inner_text().strip() == DEVICE_NOTICE[lang]
    # 위치: 보관 안내 박스 안, 보관 안내 앞. 보관 안내는 박스의 마지막 요소 그대로. 알림 영역 아님
    assert pg.evaluate("""() => { const d = document.querySelector('[data-testid=open-device-notice]'), r = document.querySelector('[data-testid=open-retention-notice]');
        return d.parentElement === r.parentElement && d.parentElement.classList.contains('open-notice-box') && d.nextElementSibling === r && r === r.parentElement.lastElementChild
            && !d.hasAttribute('role') && !d.hasAttribute('aria-live') && d.closest('[role=status],[aria-live],[role=alert]') === null; }""")
    assert pg.get_by_test_id("library").count() == 0  # 비어 있으면 목록 카드 없음
    for p in (SAMPLE, OTHER):
        pick_file(pg, p)
        pg.get_by_test_id("segment-status").wait_for(timeout=SLOW_MS)
        to_open(pg)
    items = wait_library(pg, 2)
    assert [i["name"] for i in items] == ["sample-other-3p.pdf", "sample-11p.pdf"]
    assert items[1]["meta"].startswith(T["pages"].format(n=11) + " · " + T["ready"].format(r="1–5쪽" if lang == "ko" else "Pages 1–5") + " · " + T["last"]), items[1]["meta"]
    assert items[1]["openAria"] == f"{T['open']} · sample-11p.pdf" and items[1]["delAria"] == f"{T['delete']} · sample-11p.pdf"
    assert pg.get_by_test_id("library-title").inner_text() == T["title"]
    pg.evaluate("window.scrollTo(0, 0)")
    settle_frames(pg, 3)

    def check(ctx, sels):
        no_overflow(pg)
        boxes = pg.evaluate(BOX_JS, sels)
        for b in boxes:
            assert b["left"] >= 0 and b["right"] <= width, (ctx, b)
            assert b["clipX"] <= 0 and b["clipY"] <= 0, (ctx, b)
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, c = boxes[i], boxes[j]
                if a["sel"] == "[data-testid=library]" or c["sel"] == "[data-testid=library]" or {a["sel"], c["sel"]} == {".open-notice-box", "[data-testid=open-device-notice]"} or {a["sel"], c["sel"]} == {".open-notice-box", "[data-testid=open-retention-notice]"}:
                    continue  # 바깥 상자와 그 안의 요소는 겹침 대상이 아님
                assert not hits(a, c), (ctx, a, c)
        assert pg.evaluate("document.querySelectorAll('[role=status]').length") == 1
        return boxes

    ctx = (lang, theme, width)
    sels = ["[data-testid=library-title]", "[data-testid=library-open]", "[data-testid=library-delete]", "[data-testid=library-meta]", "[data-testid=open-device-notice]",
            "[data-testid=open-retention-notice]", "[data-testid=choose-file]", "[data-testid=library]", ".open-notice-box"]
    boxes = check(ctx, sels)
    btns = [b for b in boxes if b["sel"] in ("[data-testid=library-open]", "[data-testid=library-delete]")]
    assert len(btns) == 4 and all(b["h"] >= 44 and b["w"] >= 44 for b in btns), btns
    # 목록 카드는 파일 선택 카드 아래, 보관 안내 박스 위
    lib = next(b for b in boxes if b["sel"] == "[data-testid=library]")
    box = next(b for b in boxes if b["sel"] == ".open-notice-box")
    cta = next(b for b in boxes if b["sel"] == "[data-testid=choose-file]")
    assert cta["bottom"] <= lib["top"] and lib["bottom"] <= box["top"], (cta, lib, box)
    res = pg.evaluate(CONTRAST_JS, [{"name": n, "sel": s, "kind": k} for n, s, k in LIB_ITEMS])
    assert all(r.get("pass") is True for r in res), res
    CONTRAST[f"list/{lang}/{theme}/{width}"] = res
    SHOTS.mkdir(parents=True, exist_ok=True)
    pg.screenshot(path=str(SHOTS / f"k9-list-{theme}-{lang}-{width}.png"), full_page=True)

    # 모두 삭제 → "없음" 글자
    for _ in range(2):
        n = pg.locator("[data-testid=library-item]").count()
        pg.locator("[data-testid=library-delete]").first.click()
        pg.wait_for_function("(n) => document.querySelectorAll('[data-testid=library-item]').length === n - 1", arg=n)
    pg.get_by_test_id("library-empty").wait_for()
    assert pg.get_by_test_id("library-empty").inner_text() == T["empty"]
    check(ctx + ("empty",), ["[data-testid=library-title]", "[data-testid=library-empty]", "[data-testid=open-device-notice]", "[data-testid=open-retention-notice]", "[data-testid=choose-file]"])
    res = pg.evaluate(CONTRAST_JS, [{"name": "library empty", "sel": "[data-testid=library-empty]", "kind": "text"}])
    assert all(r.get("pass") is True for r in res), res
    CONTRAST[f"empty/{lang}/{theme}/{width}"] = res
    st = idb(pg)
    assert st["documents"] == [] and st["segments"] == [] and st["assets"] == []
    pg.screenshot(path=str(SHOTS / f"k9-empty-{theme}-{lang}-{width}.png"), full_page=True)
    assert pg.page_errors == []
    pg.context.close()
