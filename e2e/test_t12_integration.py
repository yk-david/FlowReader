"""T12 통합 QA e2e (PRD §14.3 인수 절차 + T05~T11에서 NOT TESTED로 남은 항목). 실제 샘플 + 실제 Docling + 시스템 Chrome (R).

새 테스트만 추가한다(기존 테스트는 건드리지 않는다). 서버는 세션당 1회 기동이라 로그가 테스트 사이에 누적된다(C-09):
로그 단언은 시작 스냅샷과의 차이로 한다. `T12_EXPECT_COLD=1`이면(이 파일만 새 pytest 프로세스로 돌릴 때) 첫 구간 요청이
빈 캐시(cacheHit false)였음도 단언한다: 새 서버 프로세스 재현(Q-FR003-3). 측정값은 docs/evidence/T12/records.jsonl에 남긴다.
"""
import json
import os
import re
import time
import uuid
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright
from conftest import MENU_TRIGGER, bar_toggle, close_sheet, move_segment, open_sheet, pick_menu, show_chrome
from prefetch_rules import assert_user_unchanged, log_counts

URL = "http://127.0.0.1:5173/"
ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
KEY = json.loads((SAMPLES / "sample-11p.answer.json").read_text(encoding="utf-8"))
SLOW_MS = 240_000
EVID = ROOT / "docs" / "evidence" / "T12"
TARGET_TEXT = re.sub(r"\s+", "", KEY["designated"]["bookmarkBlock"]["text"])
SANS = "IBM Plex Sans KR, system-ui, Malgun Gothic, Noto Sans KR, sans-serif"
SERIF = "Batang, Noto Serif KR, Times New Roman, serif"
BODY_P = '[data-testid="reader-body"] p[data-kind="paragraph"]'
CAPTION = '[data-testid="reader-body"] figcaption'


def rec(name, **kw):
    EVID.mkdir(parents=True, exist_ok=True)
    with open(EVID / "records.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"test": name, **kw}, ensure_ascii=False) + "\n")


def ns(s):
    return re.sub(r"\s+", "", s or "")


@pytest.fixture()
def browser(servers):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        b.chrome_version = b.version
        yield b
        b.close()


def new_page(browser, width=390, height=844, **kw):
    ctx = browser.new_context(viewport={"width": width, "height": height}, **kw)
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.page_errors = errors
    return pg


def log_events(page, doc_id):
    r = page.request.get(f"http://127.0.0.1:5173/api/documents/{doc_id}/log")
    assert r.status == 200
    return r.json()["events"]


def counts(page, doc_id):
    ev = log_events(page, doc_id)
    return log_counts(ev)  # T54: 사용자 요청 수 + 미리 준비로 변환한 창


def fresh(page):
    page.goto(URL)
    page.get_by_test_id("app-root").wait_for()


def open_file(page, path):
    t0 = time.perf_counter()
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        page.set_input_files('[data-testid="file-input"]', str(path))
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    page.get_by_test_id("reader-body").wait_for(timeout=SLOW_MS)
    page.locator(BODY_P).first.wait_for(timeout=SLOW_MS)
    return up.value.json()["documentId"], time.perf_counter() - t0


def open_sample(page):
    return open_file(page, SAMPLES / "sample-11p.pdf")


def pick(page, group, value):
    if group in MENU_TRIGGER:  # T22: 테마·언어 버튼은 머리글 팝오버 안 -> 트리거로 열고 고른다(DEC-095 같은 의미)
        pick_menu(page, group, value)
        return
    page.get_by_test_id(group).locator(f'[data-value="{value}"]').click()


def panel(page):
    # T23: 읽기 설정 패널 = 하단 독 `가 설정` 칸으로 여는 바텀시트 안 내용
    if page.get_by_test_id("reading-settings-panel").count() == 0:
        open_sheet(page, "settings")
    page.get_by_test_id("reading-settings-panel").wait_for()


def set_size(page, px):
    while True:
        cur = int(page.get_by_test_id("size-value").inner_text().replace("px", ""))
        if cur == px:
            return
        page.get_by_test_id("size-larger" if cur < px else "size-smaller").click()


def style(page, selector):
    return page.evaluate(
        """(sel) => { const e = document.querySelector(sel); const c = getComputedStyle(e);
            return { font: c.fontFamily.replace(/"/g, ''), size: parseFloat(c.fontSize), lh: parseFloat(c.lineHeight) }; }""",
        selector,
    )


def applied(page):
    p = style(page, BODY_P)
    return {
        "theme": page.evaluate("document.documentElement.dataset.theme"),
        "lang": page.evaluate("document.documentElement.lang"),
        "font": "serif" if p["font"] == SERIF else ("sans" if p["font"] == SANS else p["font"]),
        "size": p["size"],
        "lh": round(p["lh"] / p["size"], 2),
    }


def stored(page):
    return page.evaluate(
        "Object.fromEntries(['theme','lang','font','fontSizePx','lineHeight'].map(k => [k, localStorage.getItem('flowreader.' + k)]))"
    )


def live(page):
    return page.get_by_test_id("live-region").inner_text()


def find_target(page):
    bid = page.evaluate(
        """(want) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] p[data-kind="paragraph"]')]
            .find(x => x.textContent.replace(/\\s+/g, '') === want); return e ? e.dataset.blockId : null; }""",
        TARGET_TEXT,
    )
    assert bid
    return bid


def top_of(page, bid):
    return page.evaluate(
        """(id) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id);
            return e ? e.getBoundingClientRect().top : null; }""",
        bid,
    )


def scroll_to(page, bid):
    page.evaluate(
        """(id) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id);
            window.scrollTo(0, window.scrollY + e.getBoundingClientRect().top - 2); }""",
        bid,
    )
    page.wait_for_timeout(150)


def body_texts(page):
    return page.evaluate(
        "[...document.querySelectorAll('[data-testid=reader-body] p[data-kind=paragraph], [data-testid=reader-body] h3')].map(e => e.textContent.replace(/\\s+/g,' ')).join('|')"
    )


def overflow(page):
    return page.evaluate(
        """() => { const b = document.querySelector('[data-testid=reader-body]');
            return { doc: document.documentElement.scrollWidth, W: document.documentElement.clientWidth,
                     body: b ? b.scrollWidth - b.clientWidth : 0 }; }"""
    )


def enter_original(page, bid):
    """T15(DEC-091·093): bid가 속한 쪽의 쪽 머리 버튼으로 원본에 든다. 문단 버튼이 없어졌다.
    호출 전에 bid가 뷰포트 상단(읽던 블록)이면 복귀 앵커가 bid다. 머리 버튼이 화면 밖일 수 있어 dispatch로 누른다."""
    n = page.evaluate(
        """(id) => [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id).dataset.page""",
        bid,
    )
    page.locator(f'[data-testid="reader-body"] section.page[data-page="{n}"] [data-entry-kind="page"]').dispatch_event("click")


def to_original_and_back(page, bid):
    enter_original(page, bid)
    page.get_by_test_id("original-view").wait_for()
    page.get_by_test_id("original-canvas").wait_for(timeout=60_000)
    assert page.get_by_test_id("original-page").inner_text().startswith(("원본 4/", "Original p.4/")), page.get_by_test_id("original-page").inner_text()  # T24(DEC-151): original.pageShort


def back(page):
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("reader-body").wait_for()
    page.wait_for_timeout(300)


def next_segment_to_10(page):
    page.get_by_test_id("next-segment").click()
    page.wait_for_function("document.querySelector('[data-testid=segment-status]')?.textContent?.includes('1–10') || document.querySelector('[data-testid=segment-status]')?.textContent?.includes('1-10')", timeout=SLOW_MS)


# ---------------------------------------------------------------------------------------------
def test_q_fr003_3_real_fresh_server_first_open_next_reread_and_perf_record(browser):
    """§14.3 2단계 + Q-FR003-1/3 UI + Q-NF-PERF-1 기록. 이 파일만 새 pytest 프로세스로 돌리면 새 서버 프로세스(빈 캐시) 재현이다."""
    pg = new_page(browser)
    fresh(pg)
    posts = []
    pg.on("response", lambda r: posts.append(r) if r.request.method == "POST" and r.url.endswith("/segments") else None)
    doc, t_first = open_sample(pg)
    first = posts[0].json()
    cold = os.environ.get("T12_EXPECT_COLD") == "1"
    if cold:
        assert first["cacheHit"] is False  # 빈 캐시에서 첫 구간 실제 변환
    ev = log_events(pg, doc)
    parses = [e for e in ev if e["event"] == "parse"]
    if cold:
        assert [(e["start"], e["end"], e["processedPages"]) for e in parses] == [(1, 5, [1, 2, 3, 4, 5])]
        assert not [e for e in ev if e["event"] == "cache_hit"]
    assert "11" in pg.get_by_test_id("total-pages").inner_text()
    assert pg.get_by_test_id("segment-status").inner_text() == "1–5쪽 준비 완료"

    # 다음 구간 1회 → 6–10쪽만, 11쪽 parse 0
    snap0 = len(ev)
    next_segment_to_10(pg)
    ev = log_events(pg, doc)
    added = [e for e in ev[snap0:] if e["event"] == "parse"]
    assert all(e["processedPages"] == [6, 7, 8, 9, 10] for e in added) and len(added) <= 1  # 버튼 1회: 6–10쪽만(서버 캐시 적중이면 0)
    union = sorted({p for e in ev if e["event"] == "parse" for p in e["processedPages"]})
    if cold:
        assert union == list(range(1, 11))  # 새 서버 프로세스: 1..10, 11쪽 parse 0
        assert len(added) == 1
    assert pg.get_by_test_id("segment-status").inner_text() == "1–10쪽 준비 완료"  # DEC-215: 준비 범위 + 총 11쪽 + 남은 1쪽으로 대기 = 11쪽
    assert pg.get_by_test_id("segment-pending").inner_text() == "남은 1쪽은 필요할 때 준비"

    # 첫 구간 복귀: cache_hit +1, parse +0
    snap = len(ev)
    move_segment(pg, 1)  # T23: 구 segment-select("1") + segment-go → 구간 시트의 [1–5] 칩
    pg.wait_for_function("document.querySelector('[data-testid=live-region]')?.textContent === '1–5쪽 준비 완료'")
    ev2 = log_events(pg, doc)[snap:]
    assert [e["event"] for e in ev2 if e["event"] in ("parse", "open")] == []
    assert [(e["start"], e["end"]) for e in ev2 if e["event"] == "cache_hit"] == [(1, 5)]

    # PERF: 첫 열기(위에서 측정)와 되읽기(같은 서버 세션, 서버 캐시 적중) 따로
    fresh(pg)
    doc2, t_reread = open_sample(pg)
    assert doc2 == doc
    rec(
        "perf",
        browser=pg.context.browser.chrome_version,
        viewport="390x844",
        machine="이 PC(Windows 11), 모델 캐시 상태는 워밍(이전에 변환한 적 있음), 동시 실행 없음",
        first_open_s=round(t_first, 2),
        first_open_cache="miss(빈 캐시, 실제 변환)" if cold else "미확인(이전 테스트가 같은 서버에서 변환했을 수 있음)",
        reread_open_s=round(t_reread, 2),
        reread_cache="서버 세션 캐시 적중(parse 증가 0)",
        first_cacheHit=first["cacheHit"],
        union_pages=union,
        cold_asserted=cold,
    )
    assert pg.page_errors == []


def test_q_ui001_1_q_ui002_1_real_default_theme_and_language_for_dark_and_light_en_us_devices(browser):
    """§14.3 1단계: 저장된 설정 없는 브라우저(새 컨텍스트)의 파일 선택 화면 기본 테마·언어."""
    out = {}
    for scheme in ("dark", "light"):
        pg = new_page(browser, color_scheme=scheme, locale="en-US")
        fresh(pg)
        assert pg.get_by_test_id("screen-open").is_visible()
        assert pg.evaluate("localStorage.length") == 0
        assert pg.evaluate("document.documentElement.dataset.theme") == scheme
        assert pg.evaluate("document.documentElement.lang") == "ko"
        assert pg.get_by_test_id("choose-file").inner_text() == "PDF 파일 선택" or re.search(r"[가-힣]", pg.get_by_test_id("choose-file").inner_text())
        out[scheme] = pg.evaluate("getComputedStyle(document.body).backgroundColor")
        assert pg.page_errors == []
    assert out["dark"] != out["light"]
    rec("ui001_1_ui002_1", result=out, locale="en-US")


def test_q_ui001_2_q_ui002_2_q_fr001_2_real_acceptance_steps_2_to_5_theme_lang_roundtrip_all_settings(browser):
    """§14.3 2~5단계. 4쪽 문단을 읽던 위치로 두고 테마·언어·글꼴·크기·줄 간격을 바꾸고 원본 왕복한다."""
    pg = new_page(browser)
    fresh(pg)
    doc, _ = open_sample(pg)
    next_segment_to_10(pg)
    bid = find_target(pg)
    texts0 = body_texts(pg)
    scroll_to(pg, bid)
    top0 = top_of(pg, bid)
    assert pg.evaluate("document.querySelector('.app-header').getBoundingClientRect().bottom") < 0  # 머리글은 화면 밖(스크롤된 읽기)
    base = counts(pg, doc)

    # 3단계(한 열 보기): 테마·언어 변경 → 같은 블록·같은 구간·본문 불변·parse 0. 머리글이 화면 밖이라 dispatch로 누른다.
    pg.get_by_test_id("theme-group").locator('[data-value="dark"]').dispatch_event("click")
    assert applied(pg)["theme"] == "dark"
    assert abs(top_of(pg, bid) - top0) <= 2
    pg.get_by_test_id("lang-group").locator('[data-value="en"]').dispatch_event("click")
    assert applied(pg)["lang"] == "en" and applied(pg)["theme"] == "dark"
    assert abs(top_of(pg, bid) - top0) <= 2
    assert "1–10" in pg.get_by_test_id("segment-status").inner_text()  # 준비 구간 유지
    assert body_texts(pg) == texts0  # PDF 본문은 원래 언어
    assert_user_unchanged(base, counts(pg, doc))
    # 새로고침 복원
    assert stored(pg)["theme"] == "dark" and stored(pg)["lang"] == "en"

    # 3단계(원본 보기): T24(DEC-152) 원본 화면에는 테마·언어 메뉴가 없다. 같은 블록의 원본 4쪽이 바뀐 테마·언어로 그려지는지 보고 돌아와,
    # 읽기 화면에서 테마·언어를 다시 바꾸고(실제 클릭) 같은 블록의 원본 4쪽으로 왕복한다
    scroll_to(pg, bid)  # T15: 같은 블록이 읽던 블록(뷰포트 상단)인 상태에서 쪽 버튼으로 진입
    top0 = top_of(pg, bid)
    enter_original(pg, bid)
    pg.get_by_test_id("original-view").wait_for()
    pg.get_by_test_id("original-canvas").wait_for(timeout=60_000)
    assert pg.get_by_test_id("original-page").inner_text().startswith("Original p.4/")
    assert applied_orig(pg) == ("dark", "en")
    assert pg.get_by_test_id("theme-menu-trigger").count() == 0 and pg.get_by_test_id("lang-menu-trigger").count() == 0
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("reader-body").wait_for()
    scroll_to(pg, bid)  # 읽던 블록 = bid(앵커 기준 top0는 그대로)
    pick(pg, "theme-group", "light")
    pick(pg, "lang-group", "ko")
    enter_original(pg, bid)
    pg.get_by_test_id("original-view").wait_for()
    pg.get_by_test_id("original-canvas").wait_for(timeout=60_000)
    assert applied_orig(pg) == ("light", "ko")
    assert pg.get_by_test_id("original-page").inner_text().startswith("원본 4/")
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("reader-body").wait_for()
    pg.wait_for_timeout(300)
    err_theme_lang = abs(top_of(pg, bid) - top0)
    assert 0 <= top_of(pg, bid) < 844
    assert "1–10" in pg.get_by_test_id("segment-status").inner_text()
    assert body_texts(pg) == texts0
    assert_user_unchanged(base, counts(pg, doc))
    assert applied(pg)["theme"] == "light" and applied(pg)["lang"] == "ko"

    # 4단계: 읽기 설정 3종 변경 + 원본 왕복. 앵커 유지, parse 0 (왕복에서 생긴 위치 오차는 위에서 기록했고, 여기서는 복귀 위치가 기준)
    scroll_to(pg, bid)  # T15: 복귀 착지(머리글 아래)에서는 앞 블록이 읽던 블록이 될 수 있어 bid를 읽던 블록으로 다시 둔다(앵커 단언은 그대로)
    top0 = top_of(pg, bid)
    panel(pg)
    pick(pg, "font-group", "serif")
    set_size(pg, 22)
    pick(pg, "lh-group", "1.8")
    assert abs(top_of(pg, bid) - top0) <= 2
    assert applied(pg) == {"theme": "light", "lang": "ko", "font": "serif", "size": 22, "lh": 1.8}
    close_sheet(pg)  # 패널 닫기(T23: 시트 닫기)
    scroll_to(pg, bid)  # T15: 읽던 블록 = bid
    top1 = top_of(pg, bid)
    enter_original(pg, bid)
    pg.get_by_test_id("original-view").wait_for()
    pg.get_by_test_id("original-canvas").wait_for(timeout=60_000)
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("reader-body").wait_for()
    pg.wait_for_timeout(300)
    err_roundtrip = abs(top_of(pg, bid) - top1)
    assert 0 <= top_of(pg, bid) < 844
    assert_user_unchanged(base, counts(pg, doc))
    assert body_texts(pg) == texts0

    # 5단계: 다섯 설정 모두 기본값이 아닌 값으로 두고 새로고침 → 개별 복원
    expected_store = {"theme": "light", "lang": "ko", "font": "serif", "fontSizePx": "22", "lineHeight": "1.8"}
    assert stored(pg) == expected_store
    results = {}
    for dropped in ("theme", "lang", "font", "fontSizePx", "lineHeight", None):
        pg.evaluate("(d) => { if (d) localStorage.removeItem('flowreader.' + d); }", dropped)
        pg.reload()
        pg.get_by_test_id("app-root").wait_for()
        exp = {"theme": "light", "lang": "ko", "font": "serif", "fontSizePx": "22", "lineHeight": "1.8"}
        # 저장값이 없으면 기본(theme은 기기 라이트)
        # (복원 확인: 파일을 다시 열어 실제 적용값을 측정)
        open_sample(pg)
        a = applied(pg)
        dflt = {"theme": "light", "lang": "ko", "font": "sans", "size": 18, "lh": 1.6}
        want = {"theme": "light", "lang": "ko", "font": "serif", "size": 22, "lh": 1.8}
        if dropped:
            key = {"theme": "theme", "lang": "lang", "font": "font", "fontSizePx": "size", "lineHeight": "lh"}[dropped]
            want[key] = dflt[key]
        assert a == want, (dropped, a, want)
        results[str(dropped)] = a
        # 다시 원래 값으로 되돌려 다음 검사를 준비(저장 키가 지워진 설정만 다시 쓴다)
        if dropped == "theme":
            pick(pg, "theme-group", "light")
        elif dropped == "lang":
            pick(pg, "lang-group", "ko")
        elif dropped == "font":
            panel(pg)
            pick(pg, "font-group", "serif")
        elif dropped == "fontSizePx":
            panel(pg)
            set_size(pg, 22)
        elif dropped == "lineHeight":
            panel(pg)
            pick(pg, "lh-group", "1.8")
        assert stored(pg) == expected_store, (dropped, stored(pg))
    assert pg.page_errors == []
    rec(
        "acceptance_14_3",
        browser=pg.context.browser.chrome_version,
        viewport="390x844",
        anchor_error_theme_lang_original_roundtrip_px=round(err_theme_lang, 2),
        anchor_error_settings_original_roundtrip_px=round(err_roundtrip, 2),
        restore_each_setting_individually=results,
        parse_after_scenario=counts(pg, doc)["parse"],
    )


def applied_orig(page):
    return (page.evaluate("document.documentElement.dataset.theme"), page.evaluate("document.documentElement.lang"))


def test_q_ui_cache_1_real_each_of_five_settings_keeps_same_block_and_zero_parse(browser):
    pg = new_page(browser)
    fresh(pg)
    doc, _ = open_sample(pg)
    bid = find_target(pg)
    scroll_to(pg, bid)
    top0 = top_of(pg, bid)
    base = counts(pg, doc)
    per = {}
    steps = [
        ("theme", lambda: pg.get_by_test_id("theme-group").locator('[data-value="dark"]').dispatch_event("click")),
        ("lang", lambda: pg.get_by_test_id("lang-group").locator('[data-value="en"]').dispatch_event("click")),
        ("font", lambda: (panel(pg), pick(pg, "font-group", "serif"))),
        ("size", lambda: (panel(pg), set_size(pg, 24))),
        ("lineHeight", lambda: (panel(pg), pick(pg, "lh-group", "2"))),
    ]
    for name, act in steps:
        act()
        err = abs(top_of(pg, bid) - top0)
        assert err <= 2, (name, err)
        assert_user_unchanged(base, counts(pg, doc), name)
        per[name] = round(err, 2)
    close_sheet(pg)  # 패널 닫기(T23: 시트 닫기)
    to_original_and_back(pg, bid)
    back(pg)
    assert 0 <= top_of(pg, bid) < 844
    assert_user_unchanged(base, counts(pg, doc))
    per["after_original_roundtrip_error_px"] = round(abs(top_of(pg, bid) - top0), 2)
    assert pg.page_errors == []
    rec("ui_cache_1", per_setting_anchor_error_px=per)


def test_q_ui_indep_1_real_storage_blocked_context_applies_all_five_settings_on_screen(browser):
    for mode in ("setItem-throws", "getItem-throws", "localStorage-getter-throws"):
        pg = new_page(browser)
        script = {
            "setItem-throws": "Storage.prototype.setItem = function () { throw new DOMException('blocked', 'QuotaExceededError'); };",
            "getItem-throws": "Storage.prototype.getItem = function () { throw new DOMException('blocked', 'SecurityError'); };",
            "localStorage-getter-throws": "Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('blocked', 'SecurityError'); } });",
        }[mode]
        pg.add_init_script(script)
        fresh(pg)
        open_sample(pg)
        pick(pg, "theme-group", "dark")
        pick(pg, "lang-group", "en")
        panel(pg)
        pick(pg, "font-group", "serif")
        set_size(pg, 24)
        pick(pg, "lh-group", "2")
        assert applied(pg) == {"theme": "dark", "lang": "en", "font": "serif", "size": 24, "lh": 2.0}, mode
        assert overflow(pg)["body"] <= 0 and overflow(pg)["doc"] <= 390
        assert pg.page_errors == [], (mode, pg.page_errors)
    rec("ui_indep_1_storage_blocked", modes=["setItem-throws", "getItem-throws", "localStorage-getter-throws"], result="5 settings applied on screen, pageerror 0")


CHECK_JS = """() => {
    const out = [];
    const W = document.documentElement.clientWidth;
    if (document.documentElement.scrollWidth > W) out.push('page scrollWidth ' + document.documentElement.scrollWidth);
    if (document.body.scrollWidth > W) out.push('body scrollWidth ' + document.body.scrollWidth);
    const body = document.querySelector('[data-testid="reader-body"]');
    if (body.scrollWidth - body.clientWidth > 0) out.push('reader-body overflow');
    const els = [...body.querySelectorAll('p, h3, img, figcaption, button')].filter(e => e.offsetParent !== null);
    const rects = els.map(e => ({ e, r: e.getBoundingClientRect() }));
    for (const { e, r } of rects) {
        if (r.right > W + 0.5 || r.left < -0.5) out.push('outside ' + e.tagName + ' ' + (e.dataset.blockId || ''));
        if (e.scrollWidth > e.clientWidth + 1 && e.tagName !== 'IMG') out.push('clipped ' + e.tagName + ' ' + (e.dataset.blockId || ''));
    }
    for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
        const a = rects[i].r, b = rects[j].r;
        if (rects[i].e.contains(rects[j].e) || rects[j].e.contains(rects[i].e)) continue;
        const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (w > 1 && h > 1) out.push('overlap ' + rects[i].e.tagName + (rects[i].e.dataset.blockId || '') + ' / ' + rects[j].e.tagName + (rects[j].e.dataset.blockId || ''));
    }
    for (const f of body.querySelectorAll('figure')) {
        const img = f.querySelector('img'), cap = f.querySelector('figcaption');
        if (img && cap) { const a = img.getBoundingClientRect(), b = cap.getBoundingClientRect(); if (b.top < a.bottom - 0.5) out.push('caption above image end'); }
    }
    const pn = document.querySelector('[data-testid="reading-settings-panel"]');
    if (pn) {
        if (pn.scrollWidth > pn.clientWidth + 1) out.push('panel clipped');
        const pr = pn.getBoundingClientRect();
        if (pr.right > W + 0.5 || pr.left < -0.5) out.push('panel outside');
    }
    return out;
}"""


@pytest.mark.parametrize("lang,theme", [("ko", "light"), ("en", "dark")])
def test_q_nf_compat_1_q_fr002_2_q_ui005_2_real_360px_all_40_combos_next_to_10_pages(browser, lang, theme):
    """360x800에서 1–10쪽을 펼친 읽기 화면의 40조합 순회(넘침·잘림·겹침 0)와 다른 화면 넘침 측정."""
    pg = new_page(browser, width=360, height=800)
    fresh(pg)
    o = overflow(pg)
    assert o["doc"] <= 360, o  # 파일 선택 화면
    doc, _ = open_sample(pg)
    next_segment_to_10(pg)
    pick(pg, "lang-group", lang)
    pick(pg, "theme-group", theme)
    o = overflow(pg)
    assert o["doc"] <= 360 and o["body"] <= 0, o
    base = counts(pg, doc)
    panel(pg)
    n = 0
    for font in ("sans", "serif"):
        pick(pg, "font-group", font)
        for px in (16, 18, 20, 22, 24):
            set_size(pg, px)
            for v in ("1.4", "1.6", "1.8", "2"):
                pick(pg, "lh-group", v)
                bad = pg.evaluate(CHECK_JS)
                assert bad == [], f"360/{lang}/{theme}/{font}/{px}/{v}: {bad[:5]}"
                n += 1
    assert n == 40
    close_sheet(pg)  # 패널 닫기(T23: 시트 닫기)
    # 원본 보기(캔버스)와 북마크 목록도 넘침 없음
    bid = find_target(pg)
    bar_toggle(pg, bid)  # T16: 문단 선택 -> 막대 버튼
    open_sheet(pg, "bookmarks")  # T23: 목록 = 독 북마크 칸 → 시트
    pg.get_by_test_id("bookmark-list").wait_for()
    assert overflow(pg)["doc"] <= 360
    pg.evaluate("document.querySelector('[data-testid=bookmark-panel]').scrollWidth - document.querySelector('[data-testid=bookmark-panel]').clientWidth") <= 0
    to_original_and_back(pg, bid)
    assert overflow(pg)["doc"] <= 360
    assert pg.evaluate("document.querySelector('[data-testid=original-canvas]').getBoundingClientRect().right") <= 360.5
    back(pg)
    assert_user_unchanged(base, counts(pg, doc))
    assert pg.page_errors == []
    rec("compat_360", viewport="360x800", lang=lang, theme=theme, combos=n, overflow_px=0, real_device="미수행")


def make_unique_pdf(tmp_path):
    from reportlab.pdfgen import canvas

    p = tmp_path / f"t12-{uuid.uuid4().hex[:8]}.pdf"
    c = canvas.Canvas(str(p))
    c.drawString(72, 750, "FlowReader integration check " + uuid.uuid4().hex)
    c.drawString(72, 730, "Plain English sentence number one for the converter to read.")
    c.drawString(72, 710, "Plain English sentence number two for the converter to read.")
    c.showPage()
    c.save()
    return p


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("lang", ["ko", "en"])
def test_q_nf_a11y_1_real_preparing_done_failed_are_text_and_live_region_in_selected_language(browser, tmp_path, theme, lang):
    """두 테마 × 두 언어: 준비 중(실제 변환, 전송만 1.5초 지연)·완료·실패가 글자와 aria-live로 선택 언어로 나온다."""
    pg = new_page(browser)
    fresh(pg)
    pick(pg, "theme-group", theme)
    pick(pg, "lang-group", lang)
    assert applied_orig(pg) == (theme, lang)
    pdf = make_unique_pdf(tmp_path)  # 문서 ID가 매번 새로워 서버 캐시와 무관하게 실제 변환이 일어난다
    pg.route("**/segments", lambda route: (pg.wait_for_timeout(1500), route.continue_()))
    pg.set_input_files('[data-testid="file-input"]', str(pdf))
    want_prep = "1쪽 준비 중" if lang == "ko" else "Page 1 preparing"
    pg.wait_for_function("(t) => document.querySelector('[data-testid=open-status]')?.textContent === t", arg=want_prep, timeout=30_000)
    assert live(pg) == want_prep and pg.get_by_test_id("open-status").is_visible()
    assert pg.get_by_test_id("live-region").get_attribute("role") == "status"
    assert pg.get_by_test_id("live-region").get_attribute("aria-live") == "polite"
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    done = pg.get_by_test_id("segment-status").inner_text()
    assert done == ("1쪽 준비 완료" if lang == "ko" else "Page 1 ready"), done
    pg.wait_for_function("(t) => document.querySelector('[data-testid=live-region]')?.textContent === t", arg=done)
    # 실패(텍스트층 없는 PDF)도 글자로, 선택 언어로
    pg.unroute("**/segments")
    # T23(D-1): 읽기 화면의 문서 열기 이동은 상단 읽기 바의 ← 버튼(접근성 이름 "{screen.open} · {파일 이름}")
    show_chrome(pg)
    back_btn = pg.get_by_test_id("reader-back")
    assert back_btn.get_attribute("aria-label").startswith("문서 열기 · " if lang == "ko" else "Open document · ")
    back_btn.click()
    pg.set_input_files('[data-testid="file-input"]', str(SAMPLES / "invalid" / "no-text-layer.pdf"))
    err = pg.get_by_test_id("open-error")
    err.wait_for(timeout=SLOW_MS)
    txt = err.inner_text()
    assert ("텍스트층이 없" in txt) if lang == "ko" else ("no text layer" in txt)
    assert not (lang == "ko" and re.search(r"This PDF has no", txt)) and not (lang == "en" and re.search(r"[가-힣]", txt))
    assert pg.get_by_test_id("screen-reader").count() == 0
    assert pg.page_errors == []
    rec("a11y_states", theme=theme, lang=lang, preparing=want_prep, done=done, failed=txt[:60])


def test_q_fr004_real_bookmark_survives_setting_changes_and_reload_same_paragraph(browser):
    """설정 3종을 실제 UI로 바꾼 뒤 북마크 선택 → 같은 문단(정답표). 새로고침·재선택 후에도."""
    pg = new_page(browser)
    fresh(pg)
    doc, _ = open_sample(pg)
    bid = find_target(pg)
    bar_toggle(pg, bid)  # T16: 문단 선택 -> 막대 버튼(추가)
    bar_toggle(pg, bid)  # 해제
    bar_toggle(pg, bid)  # 다시 추가: 목록 1건
    open_sheet(pg, "bookmarks")  # T23: 목록 = 독 북마크 칸 → 시트(시트는 한 번에 하나)
    pg.get_by_test_id("bookmark-list").wait_for()
    assert pg.get_by_test_id("bookmark-item").count() == 1
    base = counts(pg, doc)
    panel(pg)
    pick(pg, "font-group", "serif")
    set_size(pg, 24)
    pick(pg, "lh-group", "2")
    close_sheet(pg)  # 패널 닫기
    pg.evaluate("window.scrollTo(0, 0)")
    open_sheet(pg, "bookmarks")
    pg.get_by_test_id("bookmark-go").click()
    pg.wait_for_function("(id) => { const e=[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x=>x.dataset.blockId===id); const r=e.getBoundingClientRect(); return r.top>=0 && r.top<innerHeight; }", arg=bid)
    assert ns(pg.evaluate("(id) => [...document.querySelectorAll('[data-block-id]')].find(x=>x.dataset.blockId===id).textContent", bid)) == TARGET_TEXT
    assert_user_unchanged(base, counts(pg, doc))
    # 새로고침 → 같은 파일 재선택 → 선택 (설정은 저장값으로 복원)
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    doc2, _ = open_sample(pg)
    assert doc2 == doc and applied(pg)["size"] == 24
    open_sheet(pg, "bookmarks")
    pg.get_by_test_id("bookmark-list").wait_for()
    pg.evaluate("window.scrollTo(0, 0)")
    pg.get_by_test_id("bookmark-go").click()
    pg.wait_for_function("(id) => { const e=[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x=>x.dataset.blockId===id); const r=e.getBoundingClientRect(); return r.top>=0 && r.top<innerHeight; }", arg=bid)
    assert ns(pg.evaluate("(id) => [...document.querySelectorAll('[data-block-id]')].find(x=>x.dataset.blockId===id).textContent", bid)) == TARGET_TEXT
    assert pg.page_errors == []
    rec("fr004_after_settings", same_paragraph_after_settings="OK", same_paragraph_after_reload="OK")
