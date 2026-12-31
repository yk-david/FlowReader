"""T28 K3 배포본 Must 브라우저 회귀 (시스템 Chrome 390x844·360x800, 운영 주소, 실제 Docling, 정답표).

판정 근거(Q-ID는 테스트 이름에):
- Q-FR001-1~3, Q-FR002-2~4, Q-FR003-1(화면): 사본(새 documentId)으로 첫 변환·다음 구간을 화면과 로그로 본다.
- Q-FR004-1~3, Q-UI001-1·2, Q-UI002-1·2(DEC-152 해석: 읽기 화면에서 바꾼 뒤 원본 왕복), Q-UI003~005, Q-UI-CACHE-1, Q-UI-INDEP-1:
  원본 샘플(서버 캐시가 있을 수 있음)로 보고, 로그는 시작 스냅샷과의 차이로 단언한다(C-09).
- Q-UI005-2 40조합은 390 ko 라이트·360 en 다크 두 환경(지시서 K3).
문단 선택은 Range로 만든다(터치 선택은 실기기 K8). 증거: docs/evidence/T28/deployed/browser-must.json
실행: `backend/.venv/bin/python -m pytest e2e_deployed/test_t28_browser_must.py -rA`
"""

import re

import pytest
from playwright.sync_api import sync_playwright

from conftest import RESULTS
from t28_lib import (BODY_P, INVALID, KEY, OTHER, SAMPLE, SIZES, assert_dom_matches_key, assert_no_overflow, back_to_reader, bar_toggle,
                     block_id_by_text, close_sheet, counts, enter_original_page, events, goto, in_viewport, live, login_context, merge_evidence,
                     new_page, ns, open_pdf, open_sheet, parses, pick_menu, pick_setting, prefetch_rules, scroll_block_to_top, select_paragraph, set_size,
                     settings_panel, settle_frames, show_chrome, top_of, unique_copy, wait_status)

assert_prefetch_at_most_next = prefetch_rules.assert_prefetch_at_most_next
assert_user_log_unchanged = prefetch_rules.assert_user_log_unchanged
assert_user_unchanged = prefetch_rules.assert_user_unchanged
converted = prefetch_rules.converted
is_prefetch_request = prefetch_rules.is_prefetch_request
user_events = prefetch_rules.user_events

PAIR = KEY["designated"]["figurePair"]  # fig-2, 4쪽
TARGET = KEY["designated"]["bookmarkBlock"]  # p04-b026, 4쪽
CAPTION = '[data-testid="reader-body"] figcaption'
REC: dict = {}

STYLE_JS = """(sel) => { const e = document.querySelector(sel); const c = getComputedStyle(e);
    return { font: c.fontFamily.replace(/"/g, ''), size: parseFloat(c.fontSize), lh: parseFloat(c.lineHeight) }; }"""

LAYOUT_JS = """() => {
    const out = [], W = document.documentElement.clientWidth;
    if (document.documentElement.scrollWidth > W) out.push('page scrollWidth ' + document.documentElement.scrollWidth);
    if (document.body.scrollWidth > W) out.push('body scrollWidth ' + document.body.scrollWidth);
    const body = document.querySelector('[data-testid="reader-body"]');
    if (body.scrollWidth - body.clientWidth > 0) out.push('reader-body overflow');
    const rs = [...body.querySelectorAll('p, h3, img, figcaption, button')].filter(e => e.offsetParent !== null).map(e => ({ e, r: e.getBoundingClientRect() }));
    for (const { e, r } of rs) {
        if (r.right > W + 0.5 || r.left < -0.5) out.push('outside ' + e.tagName + ' ' + (e.dataset.blockId || e.dataset.testid || ''));
        if (e.tagName !== 'IMG' && e.scrollWidth > e.clientWidth + 1) out.push('clipped ' + e.tagName + ' ' + (e.dataset.blockId || e.dataset.testid || ''));
    }
    for (let i = 0; i < rs.length; i++) for (let j = i + 1; j < rs.length; j++) {
        if (rs[i].e.contains(rs[j].e) || rs[j].e.contains(rs[i].e)) continue;
        const a = rs[i].r, b = rs[j].r;
        if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1)
            out.push('overlap ' + rs[i].e.tagName + (rs[i].e.dataset.blockId || '') + ' / ' + rs[j].e.tagName + (rs[j].e.dataset.blockId || ''));
    }
    for (const f of body.querySelectorAll('figure')) {
        const img = f.querySelector('img'), cap = f.querySelector('figcaption');
        if (img && cap && cap.getBoundingClientRect().top < img.getBoundingClientRect().bottom - 0.5) out.push('caption above image end');
    }
    const pn = document.querySelector('[data-testid="reading-settings-panel"]');
    if (pn && pn.scrollWidth > pn.clientWidth + 1) out.push('settings panel clipped');
    return out;
}"""


@pytest.fixture(scope="module")
def browser(awake):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


@pytest.fixture(scope="module", autouse=True)
def _evidence():
    REC.clear()
    yield
    for k, v in REC.items():
        merge_evidence("browser-must.json", k, v)
    RESULTS["t28_browser_must"] = sorted(REC)


def style(pg, sel):
    return pg.evaluate(STYLE_JS, sel)


def caption_loc(pg, text):
    return pg.locator("figcaption", has_text=re.compile(r"\s*".join(map(re.escape, ns(text)[:8]))))


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
def test_t28_k3_q_fr001_1_2_q_fr002_2_3_4_q_fr003_1_real_open_read_figure_original_next(browser, base_url, password, width, tmp_path):
    """사본(빈 캐시): 열기(총 11쪽) → 1–5 정답표·넘침 0·그림 비율·캡션 → 쪽 머리·그림 출처 진입점 → fig-2 출처 → 원본 4쪽 → 복귀 같은 그림
    → 다음 구간 버튼 1회 → 6–10만 parse, 11쪽 0, 1–10 정답표."""
    ctx = login_context(browser, base_url, password, width)
    pg = new_page(ctx, base_url)
    reqs = []
    pg.on("request", lambda r: reqs.append((r.method, r.url)) if "/api/" in r.url and not is_prefetch_request(r) else None)
    doc, first_s = open_pdf(pg, unique_copy(tmp_path, f"must{width}"))
    wait_status(pg, "1–5쪽 준비 완료")
    assert pg.get_by_test_id("total-pages").inner_text() == "총 11쪽"
    assert live(pg) == "1–5쪽 준비 완료"
    ev = events(pg, base_url, doc)
    assert [e["event"] for e in ev] == ["open", "segment_request", "parse"] and parses(ev) == [(1, 5, [1, 2, 3, 4, 5])], ev
    assert_dom_matches_key(pg, set(range(1, 6)))
    assert pg.get_by_test_id("page-mark").all_inner_texts() == [f"{p}쪽" for p in range(1, 6)]
    pg.wait_for_function("[...document.querySelectorAll('.fig img')].length === 2 && [...document.querySelectorAll('.fig img')].every(i => i.complete && i.naturalWidth > 0)", timeout=120_000)
    assert_no_overflow(pg, width)  # Q-FR002-2
    for w, h, nw, nh in pg.evaluate("[...document.querySelectorAll('.fig img')].map(i => { const b = i.getBoundingClientRect(); return [b.width, b.height, i.naturalWidth, i.naturalHeight]; })"):
        assert abs((w / h) / (nw / nh) - 1) <= 0.01, (w, h, nw, nh)
    # Q-FR002-3: fig-2 그림·캡션이 한 화면에, 캡션이 그림 바로 아래
    cap = caption_loc(pg, PAIR["captionText"])
    assert cap.count() == 1 and ns(cap.inner_text()) == ns(PAIR["captionText"])
    fig = pg.locator("figure.fig", has=cap)
    img = fig.locator("img")
    cap.scroll_into_view_if_needed()
    settle_frames(pg, 3)
    ib, cb = img.bounding_box(), cap.bounding_box()
    assert ib["y"] >= 0 and cb["y"] + cb["height"] <= SIZES[width], (ib, cb)
    assert -1 <= cb["y"] - (ib["y"] + ib["height"]) <= 24, (ib, cb)
    # Q-FR002-4: 쪽마다 쪽 머리 원본 진입점(T15), 그림마다 출처 버튼(정답표 쪽)
    for p in range(1, 6):
        assert pg.locator(f'[data-testid="reader-body"] section.page[data-page="{p}"] [data-entry-kind="page"]').count() == 1, p
    for fp in KEY["figurePairs"][:2]:
        f = pg.locator("figure.fig", has=caption_loc(pg, fp["captionText"]))
        assert f.locator("xpath=following-sibling::button[1]").inner_text() == f"그림 출처 · 원본 {fp['page']}쪽 보기"
    # Q-FR001-2: fig-2 출처 → 원본 4쪽(정답표) → 복귀 같은 그림 뷰포트 안, 로그 증가 0
    base = counts(events(pg, base_url, doc))
    n0 = len(reqs)
    src = fig.locator("xpath=following-sibling::button[1]")
    src.scroll_into_view_if_needed()
    show_chrome(pg)
    src.click()
    pg.get_by_test_id("screen-original").wait_for()
    assert pg.get_by_test_id("original-page").inner_text() == f"원본 {PAIR['page']}/11쪽"
    pg.wait_for_function(f"document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '{PAIR['page']}'", timeout=120_000)
    assert pg.evaluate("document.documentElement.scrollWidth") <= width
    back_to_reader(pg)
    assert img.is_visible() and cap.is_visible()
    vb, cb2 = img.bounding_box(), cap.bounding_box()
    assert vb["y"] + vb["height"] > 0 and cb2["y"] < SIZES[width], (vb, cb2)
    assert [(m, u) for m, u in reqs[n0:] if m == "POST"] == []
    assert_user_unchanged(base, counts(events(pg, base_url, doc)))
    # Q-FR003-1(화면): 다음 구간 1회 → 6–10만 parse, 11쪽 0
    show_chrome(pg)
    snap = len(events(pg, base_url, doc))
    t0 = pg.evaluate("performance.now()")
    pg.get_by_test_id("next-segment").click()
    wait_status(pg, "1–10쪽 준비 완료")
    next_ms = round(pg.evaluate("performance.now()") - t0)
    ev = events(pg, base_url, doc)
    # T54: 그림·버튼까지 스크롤하면 미리 준비가 먼저 변환할 수 있다. 6–10은 누가 요청했든 정확히 한 번, 사용자 요청은 결과 1건
    assert [e["processedPages"] for e in converted(ev, 6, 10)] == [[6, 7, 8, 9, 10]], ev
    assert [(e["start"], e["end"]) for e in user_events(ev[snap:]) if e["event"] in ("parse", "cache_hit")] == [(6, 10)], ev[snap:]
    assert not any(11 in e["processedPages"] for e in ev if e["event"] == "parse")
    assert_dom_matches_key(pg, set(range(1, 11)))
    assert_no_overflow(pg, width)
    assert pg.page_errors == []
    REC[f"fr001_fr002_fr003_{width}"] = {"documentId": doc, "fileSelectToFirstParagraphS": first_s, "nextSegmentMs": next_ms,
                                         "parse": parses(ev), "overflow": 0}
    ctx.close()


@pytest.mark.parametrize("width", [390, 360])
def test_t28_k3_q_fr001_3_real_invalid_inputs_show_reason_and_reselect(browser, base_url, password, width):
    ctx = login_context(browser, base_url, password, width)
    pg = new_page(ctx, base_url)
    seen = {}
    for name, text in (("not-a-pdf.pdf", "PDF 파일이 아닙니다"), ("corrupt.pdf", "손상된 PDF"), ("encrypted.pdf", "암호로 보호된 PDF"), ("no-text-layer.pdf", "텍스트층이 없는 PDF")):
        goto(pg, base_url)
        with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
            pg.set_input_files('[data-testid="file-input"]', str(INVALID / name))
        err = pg.get_by_test_id("open-error")
        err.wait_for(timeout=120_000)
        assert text in err.inner_text(), (name, err.inner_text())
        assert pg.get_by_test_id("screen-open").is_visible()
        assert pg.get_by_test_id("screen-reader").count() == 0 and pg.get_by_test_id("segment-status").count() == 0
        assert pg.get_by_test_id("choose-file").inner_text() == "다른 파일 선택" and pg.get_by_test_id("choose-file").is_enabled()
        assert text in live(pg) and "준비 실패" in live(pg)
        assert pg.evaluate("document.documentElement.scrollWidth") <= width
        seen[name] = up.value.status
        if name == "no-text-layer.pdf":
            doc = up.value.json()["documentId"]
            now = counts(events(pg, base_url, doc))
            assert now["parse"] == 0 and now["prefetched"] == []  # Docling 호출 0
    assert seen["not-a-pdf.pdf"] == 415 and seen["no-text-layer.pdf"] == 201
    assert pg.page_errors == []
    REC[f"fr001_3_{width}"] = seen
    ctx.close()


@pytest.mark.parametrize("width", [390, 360])
def test_t28_k3_q_fr004_1_2_3_real_bookmark_add_go_remove_reload_other_pdf_no_parse(browser, base_url, password, width):
    ctx = login_context(browser, base_url, password, width)
    pg = new_page(ctx, base_url)
    doc, _ = open_pdf(pg, SAMPLE)
    wait_status(pg, "1–5쪽 준비 완료")
    bid = block_id_by_text(pg, TARGET["text"])
    assert bid.endswith(":p4:b2"), bid
    base = events(pg, base_url, doc)
    # Q-FR004-1: 추가(선택 → 막대) → 같은 문단 다시 선택하면 해제 버튼(중복 추가 불가) → 목록 1건 → 이동 → 해제 0건
    bar_toggle(pg, bid)
    select_paragraph(pg, bid)
    assert pg.get_by_test_id("bookmark-selection-action").inner_text() == "북마크 해제"
    pg.evaluate("getSelection().removeAllRanges()")
    pg.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")
    open_sheet(pg, "bookmarks")
    assert pg.get_by_test_id("bookmark-item").count() == 1
    assert pg.get_by_test_id("bookmark-item").first.get_attribute("data-block-id") == bid
    close_sheet(pg)
    pg.evaluate("window.scrollTo(0, 0)")
    settle_frames(pg, 3)
    assert not in_viewport(pg, bid)
    open_sheet(pg, "bookmarks")
    pg.get_by_test_id("bookmark-go").click()
    pg.wait_for_function("(id) => { const e=[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x=>x.dataset.blockId===id); const r=e.getBoundingClientRect(); return r.top>=0 && r.top<innerHeight; }", arg=bid)
    assert live(pg) == "4쪽 북마크로 이동했습니다."
    bar_toggle(pg, bid)
    open_sheet(pg, "bookmarks")
    assert pg.get_by_test_id("bookmark-item").count() == 0
    close_sheet(pg)
    bar_toggle(pg, bid)
    assert_no_overflow(pg, width)
    assert_user_log_unchanged(base, events(pg, base_url, doc))  # Q-FR004-3: 저장·목록·이동·해제 동안 사용자 요청 로그 증가 0, 미리 준비는 바로 다음 창 1건 이하(T54)
    # Q-FR004-2: 설정 3종을 바꾼 뒤 새로고침 → 같은 파일 재선택 → 목록 1건 → 이동 → 같은 문단(정답표 글자), [1–5] 밖 요청 0
    settings_panel(pg)
    pick_setting(pg, "font-group", "serif")
    set_size(pg, 24)
    pick_setting(pg, "lh-group", "2")
    close_sheet(pg)
    snap = events(pg, base_url, doc)
    posts = []
    pg.on("request", lambda r: posts.append(r.post_data_json) if r.method == "POST" and r.url.endswith("/segments") and not is_prefetch_request(r) else None)
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    assert open_pdf(pg, SAMPLE)[0] == doc
    wait_status(pg, "1–5쪽 준비 완료")
    open_sheet(pg, "bookmarks")
    assert pg.get_by_test_id("bookmark-item").count() == 1
    close_sheet(pg)
    pg.evaluate("window.scrollTo(0, 0)")
    open_sheet(pg, "bookmarks")
    pg.get_by_test_id("bookmark-go").click()
    pg.wait_for_function("(id) => { const e=[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x=>x.dataset.blockId===id); const r=e.getBoundingClientRect(); return r.top>=0 && r.top<innerHeight; }", arg=bid)
    assert ns(pg.evaluate("(id) => [...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x => x.dataset.blockId === id).textContent", bid)) == ns(TARGET["text"])
    now = events(pg, base_url, doc)
    assert_prefetch_at_most_next(counts(snap), counts(now))
    new = user_events(now)[len(user_events(snap)):]
    assert all(e.get("end", 0) <= 5 for e in new) and all((s, e) == (1, 5) for s, e, _ in parses(new)), new
    assert [(p["startPage"], p["endPage"]) for p in posts] == [(1, 5)]
    assert_no_overflow(pg, width)
    # 다른 PDF(자체 제작 3쪽)는 목록 0건, 원래 PDF로 돌아오면 1건
    show_chrome(pg)
    pg.get_by_test_id("reader-back").click()
    pg.get_by_test_id("screen-open").wait_for()
    open_pdf(pg, OTHER)
    open_sheet(pg, "bookmarks")
    assert pg.get_by_test_id("bookmark-item").count() == 0
    close_sheet(pg)
    assert pg.page_errors == []
    REC[f"fr004_{width}"] = {"documentId": doc, "afterReloadEvents": [e["event"] for e in new], "segmentPosts": posts}
    ctx.close()


def test_t28_k3_q_ui001_1_q_ui002_1_real_device_theme_default_ko_and_english_switch(browser, base_url, password):
    out = {}
    for scheme in ("dark", "light"):
        ctx = login_context(browser, base_url, password, 390, color_scheme=scheme, locale="en-US")
        pg = new_page(ctx, base_url)
        pg.get_by_test_id("screen-open").wait_for()
        assert pg.evaluate("document.documentElement.dataset.theme") == scheme
        assert pg.evaluate("document.documentElement.lang") == "ko"
        out[scheme] = pg.evaluate("getComputedStyle(document.body).backgroundColor")
        if scheme == "light":
            open_pdf(pg, SAMPLE)
            wait_status(pg, "1–5쪽 준비 완료")
            texts = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].map(e => e.textContent)")
            pick_menu(pg, "theme-group", "dark")
            assert pg.evaluate("document.documentElement.dataset.theme") == "dark"
            assert pg.evaluate("getComputedStyle(document.body).backgroundColor") != out["light"]
            pick_menu(pg, "lang-group", "en")
            pg.wait_for_function("document.documentElement.lang === 'en'")
            assert pg.get_by_test_id("total-pages").inner_text() == "11 pages total"
            assert pg.get_by_test_id("segment-status").inner_text() == "Pages 1–5 ready"
            assert live(pg) == "Pages 1–5 ready"
            assert pg.get_by_test_id("page-mark").all_inner_texts() == [f"Page {p}" for p in range(1, 6)]
            assert pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].map(e => e.textContent)") == texts  # 본문 원문
            assert pg.page_errors == []
        ctx.close()
    assert out["dark"] != out["light"]
    REC["ui001_1_ui002_1"] = out


@pytest.mark.parametrize("width", [390, 360])
def test_t28_k3_q_ui001_2_q_ui002_2_q_ui003_2_q_ui_cache_1_real_five_settings_same_block_original_roundtrip_reload(browser, base_url, password, width):
    ctx = login_context(browser, base_url, password, width)
    pg = new_page(ctx, base_url)
    doc, _ = open_pdf(pg, SAMPLE)
    wait_status(pg, "1–5쪽 준비 완료")
    bid = block_id_by_text(pg, TARGET["text"])
    scroll_block_to_top(pg, bid, offset=2)  # 읽던 블록 = 뷰포트 상단에 걸친 첫 블록(DEC-084, anchor.ts)
    top0 = top_of(pg, bid)
    base = counts(events(pg, base_url, doc))
    texts0 = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].map(e => e.textContent)")
    errs = {}
    steps = [
        ("theme", lambda: pick_menu(pg, "theme-group", "dark")),
        ("lang", lambda: pick_menu(pg, "lang-group", "en")),
        ("font", lambda: (settings_panel(pg), pick_setting(pg, "font-group", "serif"))),
        ("size", lambda: (settings_panel(pg), set_size(pg, 24))),
        ("lineHeight", lambda: (settings_panel(pg), pick_setting(pg, "lh-group", "2"))),
    ]
    for name, act in steps:
        act()
        settle_frames(pg, 3)
        errs[name] = round(abs(top_of(pg, bid) - top0), 2)
        assert errs[name] <= 2, (name, errs)
        assert_user_unchanged(base, counts(events(pg, base_url, doc)), name)
    close_sheet(pg)
    assert pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].map(e => e.textContent)") == texts0
    # DEC-152: 읽기 화면에서 바꾼 뒤 원본 왕복 → 원본은 바뀐 테마·언어, 복귀 같은 블록, 변환 0
    enter_original_page(pg, 4)
    assert pg.get_by_test_id("original-page").inner_text() == "Original p.4/11"
    assert pg.evaluate("document.documentElement.dataset.theme") == "dark"
    back_to_reader(pg)
    assert in_viewport(pg, bid)
    errs["afterOriginal"] = round(abs(top_of(pg, bid) - top0), 2)
    assert_user_unchanged(base, counts(events(pg, base_url, doc)))
    # 새로고침 복원(5설정)
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    assert pg.evaluate("[document.documentElement.dataset.theme, document.documentElement.lang]") == ["dark", "en"]
    stored = pg.evaluate("Object.fromEntries(['theme','lang','font','fontSizePx','lineHeight'].map(k => [k, localStorage.getItem('flowreader.' + k)]))")
    assert stored == {"theme": "dark", "lang": "en", "font": "serif", "fontSizePx": "24", "lineHeight": "2"}, stored
    open_pdf(pg, SAMPLE)
    s = style(pg, BODY_P)
    assert s["font"].endswith("serif") and not s["font"].endswith("sans-serif") and s["size"] == 24 and abs(s["lh"] - 48) < 0.1, s
    assert pg.page_errors == []
    REC[f"ui_cache_{width}"] = {"anchorErrorPx": errs}
    ctx.close()


def test_t28_k3_q_ui003_1_q_ui004_1_q_ui005_1_real_defaults_steps_and_reset(browser, base_url, password):
    ctx = login_context(browser, base_url, password, 390)
    pg = new_page(ctx, base_url)
    doc, _ = open_pdf(pg, SAMPLE)
    wait_status(pg, "1–5쪽 준비 완료")
    base = counts(events(pg, base_url, doc))
    p, c = style(pg, BODY_P), style(pg, CAPTION)
    assert p["font"].endswith("sans-serif") and p["size"] == 18 and abs(p["lh"] - 28.8) < 0.1, p
    assert abs(c["size"] - 16.2) < 0.1 and abs(c["lh"] - 16.2 * 1.6) < 0.1, c
    settings_panel(pg)
    pick_setting(pg, "font-group", "serif")
    p, c = style(pg, BODY_P), style(pg, CAPTION)
    assert p["font"].endswith("serif") and not p["font"].endswith("sans-serif") and c["font"] == p["font"], (p, c)
    for px in (16, 18, 20, 22, 24):
        set_size(pg, px)
        assert style(pg, BODY_P)["size"] == px and abs(style(pg, CAPTION)["size"] - px * 0.9) < 0.1
        assert pg.get_by_test_id("size-smaller").is_disabled() == (px == 16)
        assert pg.get_by_test_id("size-larger").is_disabled() == (px == 24)
    pg.get_by_test_id("size-reset").click()
    assert style(pg, BODY_P)["size"] == 18 and pg.get_by_test_id("size-value").inner_text() == "18px"
    for v in ("1.4", "1.6", "1.8", "2"):
        pick_setting(pg, "lh-group", v)
        p, c = style(pg, BODY_P), style(pg, CAPTION)
        assert abs(p["lh"] - 18 * float(v)) < 0.1 and abs(c["lh"] - 16.2 * float(v)) < 0.1, (v, p, c)
    pg.get_by_test_id("lh-reset").click()
    assert abs(style(pg, BODY_P)["lh"] - 28.8) < 0.1
    assert_user_unchanged(base, counts(events(pg, base_url, doc)))
    assert pg.page_errors == []
    ctx.close()


@pytest.mark.parametrize("width,lang,theme", [(390, "ko", "light"), (360, "en", "dark")])
def test_t28_k3_q_ui005_2_q_fr002_2_real_40_combos_no_overflow_clip_overlap(browser, base_url, password, width, lang, theme):
    ctx = login_context(browser, base_url, password, width)
    pg = new_page(ctx, base_url)
    doc, _ = open_pdf(pg, SAMPLE)
    wait_status(pg, "1–5쪽 준비 완료")
    show_chrome(pg)
    pg.get_by_test_id("next-segment").click()
    wait_status(pg, "1–10쪽 준비 완료")
    pick_menu(pg, "lang-group", lang)
    pick_menu(pg, "theme-group", theme)
    base = counts(events(pg, base_url, doc))
    settings_panel(pg)
    n = 0
    for font in ("sans", "serif"):
        pick_setting(pg, "font-group", font)
        for px in (16, 18, 20, 22, 24):
            set_size(pg, px)
            for v in ("1.4", "1.6", "1.8", "2"):
                pick_setting(pg, "lh-group", v)
                bad = pg.evaluate(LAYOUT_JS)
                assert bad == [], f"{width}/{lang}/{theme}/{font}/{px}/{v}: {bad[:5]}"
                n += 1
    assert n == 40
    close_sheet(pg)
    assert_user_unchanged(base, counts(events(pg, base_url, doc)))
    assert pg.page_errors == []
    REC[f"ui005_2_{width}_{lang}_{theme}"] = {"combos": n, "problems": 0}
    ctx.close()


@pytest.mark.parametrize("mode", ["setItem-throws", "getItem-throws", "localStorage-getter-throws"])
def test_t28_k3_q_ui_indep_1_real_storage_blocked_still_applies_five_settings(browser, base_url, password, mode):
    ctx = login_context(browser, base_url, password, 390)
    ctx.add_init_script({
        "setItem-throws": "Storage.prototype.setItem = function () { throw new DOMException('blocked', 'QuotaExceededError'); };",
        "getItem-throws": "Storage.prototype.getItem = function () { throw new DOMException('blocked', 'SecurityError'); };",
        "localStorage-getter-throws": "Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('blocked', 'SecurityError'); } });",
    }[mode])
    pg = new_page(ctx, base_url)
    open_pdf(pg, SAMPLE)
    wait_status(pg, "1–5쪽 준비 완료")
    pick_menu(pg, "theme-group", "dark")
    pick_menu(pg, "lang-group", "en")
    settings_panel(pg)
    pick_setting(pg, "font-group", "serif")
    set_size(pg, 24)
    pick_setting(pg, "lh-group", "2")
    s = style(pg, BODY_P)
    got = {"theme": pg.evaluate("document.documentElement.dataset.theme"), "lang": pg.evaluate("document.documentElement.lang"),
           "serif": s["font"].endswith("serif") and not s["font"].endswith("sans-serif"), "size": s["size"], "lh": round(s["lh"] / s["size"], 2)}
    assert got == {"theme": "dark", "lang": "en", "serif": True, "size": 24, "lh": 2.0}, (mode, got)
    assert_no_overflow(pg, 390)
    assert pg.page_errors == [], (mode, pg.page_errors)
    REC[f"ui_indep_1_{mode}"] = got
    ctx.close()
