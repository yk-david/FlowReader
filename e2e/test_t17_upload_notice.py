"""T17 e2e (R: 실제 uvicorn + Vite 프록시 + 시스템 Chrome). Q-NF-UPLOAD-1 · Q-UI-NOTICE-1.

- 상한+1 바이트 PDF(실제 샘플 바이트 + `%` 주석 패딩, 파일 경로로 set_input_files)를 Chrome에서 고르면
  프런트 사전 검사(DEC-109)로 업로드 요청 0, file_too_large 문구, 읽기 화면 미진입·segment 요청 0·세션 폴더/로그 불변, 재선택 복구.
- 같은 파일을 Vite 프록시(5173 /api)로 직접 HTTP 전송하면 413·정확한 오류 JSON·세션 폴더/로그 불변(C-11).
- 정확히 상한 크기 PDF는 HTTP(httpx, 파일 스트리밍)로 201.
- 안내 단락: 문구 정확 일치, 4조합 x 폭 2개 x (기본 / 24px·2.0 저장) 넘침·겹침 0, 대비 >= 4.5 -> docs/evidence/T17/contrast.json.
- 정상 종료 시 세션 폴더 삭제 재확인(별도 포트 8010의 서버를 CTRL_BREAK로 종료).
C-09: 서버는 세션 공유이므로 로그·폴더는 시작 스냅샷과의 차이로 단언한다.
"""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import sync_playwright

from conftest import _stop_backend, _wait
from test_t14_design import CONTRAST_JS

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
EVID = ROOT / "docs" / "evidence" / "T17"
LIMIT = 30 * 1024 * 1024  # 31,457,280 (DEC-104)
SLOW_MS = 240_000
FRONT = "http://127.0.0.1:5173"
BACK = "http://127.0.0.1:8000"
CHUNK = (b"%" + b"x" * 1022 + b"\n") * 1024
NOTICE = {
    "ko": "올린 PDF와 변환 결과는 읽는 동안에만 서버에 임시로 보관됩니다. 마지막으로 사용한 뒤 30분이 지나거나 서버가 쉬는 상태가 되면 삭제됩니다.",
    "en": "Uploaded PDFs and converted text are kept on the server only while you read. They are deleted 30 minutes after last use, or when the server goes to sleep.",
}
TOO_LARGE = {"ko": "PDF가 30MB를 넘어 열 수 없습니다. 30MB 이하 파일을 선택해 주세요.", "en": "This PDF is larger than 30 MB, so it cannot be opened. Choose a file of 30 MB or less."}
CONTRAST = {}
RESULTS = {}  # 구현 보고용 측정(프록시 경유 413 화면 결과 등)


def write_sized(path: Path, base: bytes, size: int) -> Path:
    remaining = size - len(base)
    assert remaining >= 0
    with open(path, "wb") as f:
        f.write(base)
        while remaining > 0:
            n = min(remaining, len(CHUNK))
            f.write(CHUNK[:n])
            remaining -= n
    return path


@pytest.fixture(scope="module", autouse=True)
def _evidence():
    CONTRAST.clear()
    yield
    EVID.mkdir(parents=True, exist_ok=True)
    if CONTRAST:
        out = {"method": "WCAG 2.x relative luminance ratio of getComputedStyle color over composited background (same JS as T14); criterion 4.5", "results": dict(sorted(CONTRAST.items()))}
        (EVID / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("T17 RESULTS", json.dumps(RESULTS, ensure_ascii=False))


@pytest.fixture(scope="module")
def big_pdfs(tmp_path_factory):
    d = tmp_path_factory.mktemp("t17-e2e")
    base = (SAMPLES / "sample-11p.pdf").read_bytes()
    t0 = time.perf_counter()
    plus = write_sized(d / "limit_plus_1.pdf", base, LIMIT + 1)
    RESULTS["write_limit_plus_1_seconds"] = round(time.perf_counter() - t0, 3)
    exact = write_sized(d / "limit_exact.pdf", base, LIMIT)
    assert plus.stat().st_size == LIMIT + 1 and exact.stat().st_size == LIMIT
    return {"plus": plus, "exact": exact}


@pytest.fixture()
def browser(servers):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


def new_page(browser, width=390, height=844, storage=None):
    ctx = browser.new_context(viewport={"width": width, "height": height})
    if storage:
        ctx.add_init_script("".join(f"try{{localStorage.setItem({k!r},{v!r})}}catch(e){{}};" for k, v in storage.items()))
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    return pg


def session_of(doc_id):
    hits = sorted(Path(tempfile.gettempdir()).glob(f"flowreader-*/{doc_id}/source.pdf"), key=lambda p: p.stat().st_mtime)
    assert hits, "session dir for the uploaded document not found"
    return hits[-1].parent.parent


def snapshot(session: Path):
    return sorted(str(p.relative_to(session)) for p in session.rglob("*"))


def temp_names():
    return sorted(p.name for p in Path(tempfile.gettempdir()).glob("flowreader-*"))


def http_upload(path: Path, name="a.pdf"):
    with open(path, "rb") as f:  # 스트리밍(바이트로 통째로 읽지 않음)
        return httpx.post(f"{BACK}/api/documents", files={"file": (name, f, "application/pdf")}, timeout=120)


def events(doc_id):
    r = httpx.get(f"{BACK}/api/documents/{doc_id}/log")
    assert r.status_code == 200
    return r.json()["events"]


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_q_nf_upload_1_real_limit_plus_1_rejected_in_browser_without_request(browser, big_pdfs, lang):
    # DEC-109: 상한+1 선택은 프런트 사전 검사로 거절되어 POST가 나가지 않는다(C-11). 서버 413은 아래 HTTP 테스트가 맡는다.
    anchor = http_upload(SAMPLES / "sample-other-3p.pdf")  # 열기만(변환 아님): 세션 폴더·로그 기준점
    assert anchor.status_code == 201
    doc_id = anchor.json()["documentId"]
    session = session_of(doc_id)
    snap_before, temps_before, ev_before = snapshot(session), temp_names(), len(events(doc_id))

    pg = new_page(browser, storage={"flowreader.lang": lang})
    seg_requests = []
    api_requests = []
    pg.on("request", lambda r: "/segments" in r.url and seg_requests.append(r.url))
    pg.on("request", lambda r: "/api/" in r.url and api_requests.append((r.method, r.url)))
    pg.goto(FRONT + "/")
    pg.get_by_test_id("file-input").wait_for(state="attached")
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.warmState !== 'idle'")  # T53: 앱 시작 때 1번 나가는 서버 준비 POST가 끝난 뒤부터 센다(아래 단언은 그대로)
    api_requests.clear()
    pg.set_input_files('[data-testid="file-input"]', str(big_pdfs["plus"]))  # 경로로 전달(버퍼 아님)
    pg.get_by_test_id("open-error").wait_for(timeout=60_000)
    err = pg.get_by_test_id("open-error")
    pg.wait_for_timeout(500)  # 늦게 나가는 요청이 있으면 잡히도록 잠시 둔다
    uploads = [r for r in api_requests if r[0] == "POST" or "/api/documents" in r[1]]
    RESULTS[f"precheck_limit_plus_1_{lang}"] = {"upload_requests": len(uploads), "data_code": err.get_attribute("data-code"), "text": err.inner_text()}
    assert uploads == []  # 업로드 요청 0건
    assert err.get_attribute("data-code") == "file_too_large"
    assert err.inner_text().strip() == TOO_LARGE[lang]
    assert pg.get_by_test_id("screen-reader").count() == 0
    assert pg.get_by_test_id("segment-status").count() == 0
    assert seg_requests == []
    assert pg.get_by_test_id("open-retention-notice").inner_text().strip() == NOTICE[lang]  # 오류 중에도 유지

    assert snapshot(session) == snap_before  # 세션 폴더(문서 폴더·source.pdf(.tmp)·로그 파일) 불변
    assert temp_names() == temps_before
    assert len(events(doc_id)) == ev_before

    # 다른 파일 선택 -> 정상 읽기 (SLOW: 첫 구간 변환이 이 서버 세션에서 처음일 수 있음)
    assert pg.get_by_test_id("choose-file").inner_text().strip() in ("다른 파일 선택", "Choose another file")
    pg.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    assert pg.get_by_test_id("open-retention-notice").count() == 0  # 읽기 화면에는 없음
    assert pg.get_by_test_id("open-error").count() == 0


def test_q_nf_upload_1_real_limit_plus_1_http_via_vite_proxy_is_413_and_not_stored(servers, big_pdfs):
    # 브라우저 사전 검사를 거치지 않는 직접 요청으로 서버 413·정확한 오류 JSON·비저장을 Vite 프록시 경유로 확인한다(C-11).
    anchor = http_upload(SAMPLES / "sample-other-3p.pdf")  # 열기만(변환 아님): 세션 폴더·로그 기준점
    assert anchor.status_code == 201
    doc_id = anchor.json()["documentId"]
    session = session_of(doc_id)
    snap_before, temps_before, ev_before = snapshot(session), temp_names(), len(events(doc_id))

    with open(big_pdfs["plus"], "rb") as f:  # 스트리밍, 프런트 dev 서버(/api 프록시)로 보낸다
        r = httpx.post(f"{FRONT}/api/documents", files={"file": ("plus.pdf", f, "application/pdf")}, timeout=120)
    RESULTS["proxy_413_http"] = {"http_status": r.status_code, "body": r.text}
    assert r.status_code == 413
    assert r.json() == {"error": {"code": "file_too_large", "message": "The file is larger than the 30 MB limit."}}

    assert snapshot(session) == snap_before  # 세션 폴더(문서 폴더·source.pdf(.tmp)·로그 파일) 불변
    assert temp_names() == temps_before
    assert len(events(doc_id)) == ev_before


def test_q_nf_upload_1_real_exact_limit_http_is_accepted_without_conversion(servers, big_pdfs):
    r = http_upload(big_pdfs["exact"], name="exact.pdf")
    assert r.status_code == 201, r.text
    doc_id = r.json()["documentId"]
    assert r.json()["totalPages"] == 11
    ev = events(doc_id)
    assert [e["event"] for e in ev if e["event"] in ("segment_request", "parse")] == []  # 열기는 변환이 아니다
    r2 = http_upload(big_pdfs["plus"], name="plus.pdf")
    assert r2.status_code == 413 and r2.json() == {"error": {"code": "file_too_large", "message": "The file is larger than the 30 MB limit."}}


@pytest.mark.parametrize("stored", [False, True], ids=["default", "24px-2.0"])
@pytest.mark.parametrize("width,height", [(390, 844), (360, 800)])
@pytest.mark.parametrize("lang", ["ko", "en"])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_q_ui_notice_1_real_text_layout_contrast(browser, tmp_path, theme, lang, width, height, stored):
    storage = {"flowreader.theme": theme, "flowreader.lang": lang}
    if stored:
        storage.update({"flowreader.fontSizePx": "24", "flowreader.lineHeight": "2"})
    pg = new_page(browser, width, height, storage)
    pg.goto(FRONT + "/")
    notice = pg.get_by_test_id("open-retention-notice")
    notice.wait_for()
    assert pg.evaluate("document.documentElement.dataset.theme") == theme
    assert notice.inner_text().strip() == NOTICE[lang]
    assert notice.evaluate("e => e.tagName") == "P"
    assert notice.evaluate("e => e.closest('[role=status],[aria-live],[role=alert]') === null && !e.hasAttribute('role') && !e.hasAttribute('aria-live')")
    live_with = pg.evaluate("document.querySelectorAll('[role=status],[aria-live],[role=alert]').length")
    live_without = pg.evaluate("(() => { const n = document.querySelector('[data-testid=open-retention-notice]'); n.remove(); const k = document.querySelectorAll('[role=status],[aria-live],[role=alert]').length; return k; })()")
    assert live_with == live_without  # 안내가 알림 영역을 늘리지 않는다
    pg.reload()
    # 오류가 떠 있는 상태: 비PDF 선택 -> 415 -> open-error
    bad = tmp_path / "not-a-pdf.txt"
    bad.write_text("hello", encoding="utf-8")
    pg.set_input_files('[data-testid="file-input"]', str(bad))
    pg.get_by_test_id("open-error").wait_for()
    assert pg.get_by_test_id("open-retention-notice").inner_text().strip() == NOTICE[lang]
    problems = pg.evaluate(
        """() => {
        const out = [], de = document.documentElement;
        if (de.scrollWidth > de.clientWidth) out.push('horizontal overflow ' + de.scrollWidth + '>' + de.clientWidth);
        if (document.body.scrollWidth > de.clientWidth) out.push('body overflow');
        const q = (t) => document.querySelector('[data-testid="' + t + '"]');
        const els = ['choose-file', 'open-error', 'open-retention-notice'].map(t => ({ t, e: q(t) }));
        for (const { t, e } of els) {
            if (!e) { out.push('missing ' + t); continue; }
            const r = e.getBoundingClientRect();
            if (r.left < -0.5 || r.right > de.clientWidth + 0.5) out.push('outside ' + t);
            if (e.scrollWidth > e.clientWidth + 1) out.push('clipped ' + t);
        }
        for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
            if (!els[i].e || !els[j].e) continue;
            const a = els[i].e.getBoundingClientRect(), b = els[j].e.getBoundingClientRect();
            const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
            if (w > 0.5 && h > 0.5) out.push('overlap ' + els[i].t + ' / ' + els[j].t);
        }
        return out;
    }"""
    )
    assert problems == []
    res = pg.evaluate(CONTRAST_JS, [{"name": "retention notice", "sel": '[data-testid="open-retention-notice"]', "kind": "text"}])
    CONTRAST[f"{lang}/{theme}/{width}px/{'24px-2.0' if stored else 'default'}"] = res
    assert res[0]["ratio"] >= 4.5 and res[0]["pass"] is True, res


def test_q_ui_notice_1_real_normal_shutdown_deletes_session_folder(tmp_path):
    log_path = tmp_path / "backend8010.log"
    log_file = open(log_path, "wb")
    p = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8010"],
        cwd=ROOT / "backend",
        stdout=log_file,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    try:
        _wait("http://127.0.0.1:8010/api/health")
        with open(SAMPLES / "sample-other-3p.pdf", "rb") as f:
            r = httpx.post("http://127.0.0.1:8010/api/documents", files={"file": ("a.pdf", f, "application/pdf")}, timeout=60)
        assert r.status_code == 201
        session = session_of(r.json()["documentId"])
        assert (session / r.json()["documentId"] / "source.pdf").is_file()
    finally:
        try:
            _stop_backend(p, log_path)  # CTRL_BREAK 정상 종료 + 'Application shutdown complete' 확인
        finally:
            log_file.close()
    assert not session.exists()  # 정상 종료로 세션 폴더가 사라졌다


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_q_nf_upload_1_real_dec109_45mb_file_is_rejected_before_any_request(browser, tmp_path, lang):
    # DEC-109: 상한+64KiB를 한참 넘는 파일은 서버 413(연결 종료로 보임) 대신 선택 직후 프런트가 거절한다.
    base = (SAMPLES / "sample-11p.pdf").read_bytes()
    big = write_sized(tmp_path / "big45.pdf", base, 45 * 1024 * 1024)  # 스트리밍 패딩, 경로로 전달
    pg = new_page(browser, storage={"flowreader.lang": lang})
    api_requests = []
    pg.on("request", lambda r: "/api/" in r.url and api_requests.append((r.method, r.url)))
    pg.goto(FRONT + "/")
    pg.get_by_test_id("file-input").wait_for(state="attached")
    api_requests.clear()
    pg.set_input_files('[data-testid="file-input"]', str(big))
    err = pg.get_by_test_id("open-error")
    err.wait_for(timeout=30_000)
    assert err.get_attribute("data-code") == "file_too_large"
    assert err.inner_text().strip() == TOO_LARGE[lang]
    pg.wait_for_timeout(500)
    assert [r for r in api_requests if "/api/documents" in r[1]] == []  # 업로드 요청 0건
    assert pg.get_by_test_id("screen-reader").count() == 0
    assert pg.get_by_test_id("open-retention-notice").inner_text().strip() == NOTICE[lang]
    pg.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))  # SLOW: 첫 구간 변환일 수 있음
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    assert pg.get_by_test_id("open-error").count() == 0
