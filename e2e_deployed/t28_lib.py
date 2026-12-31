"""T28 배포본 최종 인수 공용 도구 (DEC-161 배포본 R: 운영 주소 + 배포 컨테이너의 실제 Docling + 시스템 Chrome + 정답표).

- 로컬 `e2e/` 하네스를 가져오지 않는다(배포본용으로 따로 쓴다). 예외는 화면·서버를 쓰지 않는 T54 로그 판정 규칙 `e2e/prefetch_rules.py`뿐이다. 화면 조작 순서는 각 작업 지시서의 사용자 동작을 따른다.
- 비밀번호는 conftest의 `Secret`으로만 다루고 요청 본문에 넣을 때만 꺼낸다. 증거 파일에는 비밀 값·쿠키 값을 쓰지 않는다.
- 배포 서버는 세션 동안 같은 문서(같은 바이트 = 같은 documentId)를 이미 갖고 있을 수 있다(30분 보관). 첫 변환을 확인해야 하는
  시나리오는 샘플 끝에 주석 한 줄(실행마다 다른 토큰)을 붙인 사본을 쓴다(T27 사본과 같은 방식, samples 변경 0). 사본은 별도 삭제
  API가 없어 서버의 30분 보관 청소로 지워진다(DEC-147). 로그 단언은 시작 스냅샷과의 차이로 쓴다(C-09).
- 증거: docs/evidence/T28/deployed/ (Git 제외).
"""

import importlib.util
import json
import re
import secrets
import time
from pathlib import Path

from conftest import REQUEST_TIMEOUT_S

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("prefetch_rules", ROOT / "e2e" / "prefetch_rules.py")
prefetch_rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(prefetch_rules)
SAMPLES = ROOT / "samples"
SAMPLE = SAMPLES / "sample-11p.pdf"
OTHER = SAMPLES / "sample-other-3p.pdf"
INVALID = SAMPLES / "invalid"
KEY = json.loads((SAMPLES / "sample-11p.answer.json").read_text(encoding="utf-8"))
EVID = ROOT / "docs" / "evidence" / "T28" / "deployed"
SLOW_MS = REQUEST_TIMEOUT_S * 1000  # 첫 구간 대기 상한 = T25 요청 상한(330초)
SIZES = {390: 844, 360: 800}
EXPECTED_PARSER = "docling-2.157.0"
ALLOWED_LOG_KEYS = {"ts", "event", "documentId", "totalPages", "start", "end", "inputPages", "processedPages", "parserVersion", "code", "elapsedMs", "blockCount", "skippedItems", "source"}  # 14개(DEC-385)
RUN_TOKEN = secrets.token_hex(4)  # 이 pytest 실행의 사본 구분용(비밀 아님)
BODY_P = '[data-testid="reader-body"] p[data-kind="paragraph"]'
NOTICE = {
    "ko": "올린 PDF와 변환 결과는 읽는 동안에만 서버에 임시로 보관됩니다. 마지막으로 사용한 뒤 30분이 지나거나 서버가 쉬는 상태가 되면 삭제됩니다.",
    "en": "Uploaded PDFs and converted text are kept on the server only while you read. They are deleted 30 minutes after last use, or when the server goes to sleep.",
}


def ns(s):
    return re.sub(r"\s+", "", s or "")


def unique_copy(dir_path: Path, tag: str) -> Path:
    """샘플 끝에 PDF 주석 한 줄을 붙인 사본(본문·쪽 동일, documentId만 다름). 파일 이름은 원본과 같게 둔다."""
    d = dir_path / f"{tag}-{RUN_TOKEN}"
    d.mkdir(parents=True, exist_ok=True)
    p = d / "sample-11p.pdf"
    p.write_bytes(SAMPLE.read_bytes() + f"\n% t28 {tag} {RUN_TOKEN} {time.time_ns()}\n".encode())
    return p


# ---------- 증거 ----------

def write_evidence(name: str, data) -> None:
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / name).write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def merge_evidence(name: str, key: str, value) -> None:
    """여러 테스트가 같은 파일에 키별로 덧쓴다(같은 키는 마지막 실행 값)."""
    EVID.mkdir(parents=True, exist_ok=True)
    path = EVID / name
    cur = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    cur[key] = value
    path.write_text(json.dumps(cur, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


# ---------- 브라우저 ----------

def login_context(browser, base_url, password, width=390, **kw):
    """새 브라우저 컨텍스트(새 저장소)를 만들고 컨텍스트 요청으로 로그인한다(쿠키가 컨텍스트에 저장되어 화면은 바로 문서 열기).
    비밀번호 화면 자체는 test_t28_r2_features의 T25 시나리오가 화면으로 확인한다."""
    ctx = browser.new_context(viewport={"width": width, "height": SIZES[width]}, **kw)
    r = ctx.request.post(f"{base_url}/api/session", data={"password": password.reveal()})
    assert r.status == 204, r.status
    return ctx


def new_page(ctx, base_url=None):
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.page_errors = errors
    if base_url:
        goto(pg, base_url)
    return pg


def goto(pg, base_url):
    pg.goto(base_url + "/")
    pg.get_by_test_id("app-root").wait_for()


def open_pdf(pg, path):
    """파일 선택 → 읽기 화면 첫 문단까지. (documentId, 파일 선택~첫 문단 초)."""
    t0 = time.perf_counter()
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST", timeout=SLOW_MS) as up:
        pg.set_input_files('[data-testid="file-input"]', str(path))
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    pg.locator(BODY_P).first.wait_for(timeout=SLOW_MS)
    elapsed = time.perf_counter() - t0
    assert up.value.status == 201, up.value.status
    return up.value.json()["documentId"], round(elapsed, 2)


def events(pg, base_url, doc):
    r = pg.request.get(f"{base_url}/api/documents/{doc}/log")
    assert r.status == 200, r.status
    return r.json()["events"]


def counts(ev):
    return prefetch_rules.log_counts(ev)  # T54: 사용자 요청 수 + 미리 준비로 변환한 창


def parses(ev):
    return [(e["start"], e["end"], e["processedPages"]) for e in ev if e["event"] == "parse"]


def wait_status(pg, text, timeout=SLOW_MS):
    pg.wait_for_function("(t) => document.querySelector('[data-testid=segment-status]')?.textContent === t", arg=text, timeout=timeout)


def live(pg):
    return pg.get_by_test_id("live-region").text_content()


DOM_BLOCKS_JS = """() => [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].map(e => ({
    id: e.dataset.blockId, kind: e.dataset.kind, page: Number(e.dataset.page), text: e.dataset.kind === 'figure' ? '' : e.textContent }))"""


def assert_dom_matches_key(pg, pages):
    """화면 블록 = 정답표(해당 쪽): 종류·쪽·글자(공백 정규화)·순서·개수, blockId 중복 0."""
    exp = [b for b in KEY["blocks"] if b["page"] in pages]
    got = pg.evaluate(DOM_BLOCKS_JS)
    assert len({g["id"] for g in got}) == len(got)
    assert [(g["kind"], g["page"], ns(g["text"])) for g in got] == [(x["kind"], x["page"], ns(x.get("text", ""))) for x in exp]


def overflow(pg):
    return pg.evaluate("""() => { const b = document.querySelector('[data-testid=reader-body]');
        return { doc: document.documentElement.scrollWidth, W: document.documentElement.clientWidth, body: b ? b.scrollWidth - b.clientWidth : 0,
                 bodyEl: document.body.scrollWidth }; }""")


def assert_no_overflow(pg, width):
    o = overflow(pg)
    assert o["doc"] <= width and o["bodyEl"] <= width and o["body"] <= 0, o


def settle_frames(pg, n=2):
    pg.evaluate("(n) => new Promise(r => { const f = (k) => k ? requestAnimationFrame(() => f(k - 1)) : r(); f(n); })", n)


CHROME_JS = "document.querySelector('[data-testid=app-root]')?.dataset.chrome"


def show_chrome(pg):
    """안 C로 숨은 상단 바·독을 미니 배지 탭으로 되돌리고 상단 바가 제자리에 올 때까지 기다린다."""
    settle_frames(pg)
    state = pg.evaluate(CHROME_JS)
    if state == "hidden":
        pg.get_by_test_id("dock-mini").click()
        pg.wait_for_function(f"({CHROME_JS}) !== 'hidden'")
    if state is not None:
        pg.wait_for_function("Math.abs(document.querySelector('.app-top').getBoundingClientRect().top) < 0.5")


MENU_TRIGGER = {"theme-group": "theme-menu-trigger", "lang-group": "lang-menu-trigger"}


def pick_menu(pg, group, value):
    """머리글 팝오버(T22)를 트리거로 열고 항목을 누른다. 고르면 닫힌다."""
    panel = pg.get_by_test_id(group)
    if not panel.is_visible():
        show_chrome(pg)
        pg.get_by_test_id(MENU_TRIGGER[group]).click()
    panel.wait_for(state="visible")
    panel.locator(f'[data-value="{value}"]').click()
    panel.wait_for(state="hidden")


SHEET_SLOT = {"segments": "dock-segments", "bookmarks": "bookmark-toggle", "settings": "reading-settings-toggle"}


def close_sheet(pg):
    if pg.locator('[role="dialog"]').count():
        pg.get_by_test_id("sheet-close").click()
        pg.locator('[role="dialog"]').wait_for(state="detached")


def open_sheet(pg, kind):
    sheet = pg.get_by_test_id(f"sheet-{kind}")
    if not sheet.is_visible():
        close_sheet(pg)
        show_chrome(pg)
        pg.get_by_test_id(SHEET_SLOT[kind]).click()
    sheet.wait_for(state="visible")
    pg.wait_for_function("(t) => { const e = document.querySelector(`[data-testid=\"${t}\"]`); return !!e && e.getAnimations().every(a => a.playState !== 'running'); }", arg=f"sheet-{kind}")
    return sheet


def settings_panel(pg):
    if pg.get_by_test_id("reading-settings-panel").count() == 0:
        open_sheet(pg, "settings")
    pg.get_by_test_id("reading-settings-panel").wait_for()


def pick_setting(pg, group, value):
    pg.get_by_test_id(group).locator(f'[data-value="{value}"]').click()


def set_size(pg, px):
    while True:
        cur = int(pg.get_by_test_id("size-value").inner_text().replace("px", ""))
        if cur == px:
            return
        pg.get_by_test_id("size-larger" if cur < px else "size-smaller").click()


def select_paragraph(pg, block_id, center=True):
    """문단 글자를 Range로 선택해 북마크 선택 막대(T16)가 그 문단을 대상으로 뜰 때까지 기다린다(터치 선택 자체는 실기기 K8)."""
    pg.evaluate(
        """([id, center]) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] p[data-block-id]')].find(x => x.dataset.blockId === id);
            if (center) e.scrollIntoView({ block: "center" });
            const r = document.createRange(); r.selectNodeContents(e);
            const s = getSelection(); s.removeAllRanges(); s.addRange(r); }""",
        [block_id, center],
    )
    pg.locator(f'[data-testid="bookmark-selection-bar"][data-for-block="{block_id}"]').wait_for()


def bar_toggle(pg, block_id):
    select_paragraph(pg, block_id)
    pg.get_by_test_id("bookmark-selection-action").click()
    pg.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")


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


def scroll_block_to_top(pg, bid, offset=0):
    pg.evaluate(
        """([id, off]) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id);
            window.scrollTo(0, window.scrollY + e.getBoundingClientRect().top - off); }""",
        [bid, offset],
    )
    pg.wait_for_timeout(200)  # 스크롤 이벤트로 읽은 위치가 갱신되도록 짧게 기다린다(안 C 판정 포함)
    settle_frames(pg, 3)


def in_viewport(pg, bid):
    return pg.evaluate(
        """(id) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id);
            if (!e) return false; const r = e.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight; }""",
        bid,
    )


def enter_original_page(pg, n):
    """n쪽 머리 `원본 n쪽 보기`(T15)로 원본에 들어가 n쪽이 그려질 때까지 기다린다."""
    pg.locator(f'[data-testid="reader-body"] section.page[data-page="{n}"] [data-entry-kind="page"]').dispatch_event("click")
    pg.get_by_test_id("original-view").wait_for()
    pg.wait_for_function(f"document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '{n}'", timeout=120_000)


def back_to_reader(pg):
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("screen-reader").wait_for()
    pg.get_by_test_id("reader-body").wait_for()
    settle_frames(pg, 4)


def record_requests(pg):
    reqs = []

    def on(r):
        try:
            body = r.post_data_buffer or b""
        except Exception:  # 본문을 읽을 수 없으면 비어 있는 것으로 본다
            body = b""
        reqs.append({"url": r.url, "method": r.method, "body": body})

    pg.on("request", on)
    return reqs


def api_paths(reqs, since=0):
    """/api 요청 목록. 미리 준비 요청은 빼고 로그(`counts`의 prefetched)로 따로 판정한다(T54)."""
    from urllib.parse import urlparse

    return [(r["method"], urlparse(r["url"]).path) for r in reqs[since:] if "/api/" in r["url"] and not prefetch_rules.is_prefetch_body(r["body"])]
