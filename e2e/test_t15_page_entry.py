"""T15 쪽 단위 원본 진입 + 북마크 토글 정리 e2e (Q-UI-PAGEENTRY-1·Q-UI-BMCOMPACT-1). 실제 서버 + 실제 샘플 PDF + 시스템 Chrome (R).

- 서버는 세션당 1회 기동이라 로그가 누적된다(C-09): 로그 단언은 시작 스냅샷과의 차이로 한다.
- 스크린샷 매트릭스: 테마 2 x 언어 2 x 폭 2(390x844, 360x800) x 장면 6 -> docs/evidence/T15/<theme>-<lang>-<width>-<shot>.png (뷰포트 캡처).
- 사람이 봐야 하는 판단(끊김, 눈에 띔)은 이 파일이 판정하지 않는다(T15 완료 조건 12).
"""
import json

import pytest
from playwright.sync_api import sync_playwright
from conftest import bar_toggle, close_sheet, open_sheet, select_paragraph

from test_t14_design import (  # 헬퍼만 가져온다(테스트 함수는 가져오지 않는다)
    BODY_MIN, KEY, ROOT, URL, counts, find_target, header_bottom, new_page, open_sample, pick, scroll_block_to, settle, tid, top_of,
)
from prefetch_rules import assert_user_unchanged

EVID = ROOT / "docs" / "evidence" / "T15"
BODY_P = '[data-testid="reader-body"] p[data-kind="paragraph"]'
TEXT_PAGES = [1, 2, 3, 4, 5]  # 샘플 1–5쪽 모두 텍스트층 있음(정답표)
FIG_PAGES = [2, 4]
READING_JS = """() => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.getBoundingClientRect().bottom > 1); return e ? e.dataset.blockId : null; }"""


@pytest.fixture()
def browser(servers):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


def start(browser, width=390, lang="ko", theme="light"):
    pg = new_page(browser, width)
    pg.goto(URL)
    tid(pg, "app-root").wait_for()
    doc = open_sample(pg)
    pick(pg, "theme-group", theme)
    pick(pg, "lang-group", lang)
    settle(pg, 300)
    return pg, doc


def page_btn(pg, n):
    return pg.locator(f'[data-testid="reader-body"] section.page[data-page="{n}"] [data-entry-kind="page"]')


def reading_block(pg):
    return pg.evaluate(READING_JS)


def visible_below_header(pg, bid):
    t = top_of(pg, bid)
    return t is not None and t >= header_bottom(pg) - 1 and t < pg.viewport_size["height"]


def test_q_ui_pageentry_1_real_entry_structure_pages_match_answer_and_no_paragraph_buttons(browser):
    pg, doc = start(browser)
    kinds = pg.evaluate("[...document.querySelectorAll('[data-testid=open-original]')].map(b => b.dataset.entryKind)")
    assert set(kinds) <= {"page", "figure", "no-text"}, kinds
    assert kinds.count("page") == len(TEXT_PAGES) and kinds.count("figure") == len(FIG_PAGES) and kinds.count("no-text") == 0
    assert len(kinds) == len(TEXT_PAGES) + len(FIG_PAGES)
    for k in ("paragraph", "heading", "caption"):
        assert pg.locator(f'[data-entry-kind="{k}"]').count() == 0
    base = counts(pg, doc)
    answer_pages = {b["page"] for b in KEY["blocks"] if b["page"] <= 5}
    for n in TEXT_PAGES:
        assert n in answer_pages
        sec = pg.locator(f'[data-testid="reader-body"] section.page[data-page="{n}"]')
        assert sec.locator('[data-entry-kind="page"]').count() == 1
        btn = page_btn(pg, n)
        assert btn.get_attribute("data-page") == str(n) and btn.get_attribute("data-for-block") is None
        assert btn.inner_text() == f"원본 {n}쪽 보기"
        assert btn.bounding_box()["height"] >= 44 and btn.bounding_box()["width"] >= 44
        btn.click()  # 실제 클릭: 화면 밖이면 Playwright가 스크롤한다
        tid(pg, "screen-original").wait_for()
        assert tid(pg, "original-page").inner_text() == f"원본 {n}/11쪽"  # T24(DEC-151): original.pageShort
        tid(pg, "back-to-reader").click()
        tid(pg, "reader-body").wait_for()
        settle(pg, 250)
    assert_user_unchanged(base, counts(pg, doc))  # 왕복 동안 open·parse·segment_request·cache_hit 증가 0
    assert pg.page_errors == []
    pg.context.close()


@pytest.mark.parametrize("width", [390, 360])
def test_q_ui_pageentry_1_real_return_to_reading_block_after_paging_and_top_of_document_to_page_section(browser, width):
    pg, doc = start(browser, width)
    base = counts(pg, doc)
    # (a) 4쪽 문단 하나를 뷰포트 상단에 두고 쪽 버튼 -> > > 이동 -> 복귀: 같은 문단이 고정 머리글 아래
    bid = find_target(pg)
    scroll_block_to(pg, f'[data-block-id="{bid}"]', 0)
    assert reading_block(pg) == bid
    page_btn(pg, 4).dispatch_event("click")  # 머리 버튼이 화면 밖이라 dispatch(읽던 블록을 바꾸지 않는다)
    tid(pg, "screen-original").wait_for()
    assert tid(pg, "original-page").inner_text() == "원본 4/11쪽"
    tid(pg, "page-next").click()
    tid(pg, "page-next").click()
    tid(pg, "original-canvas").wait_for(timeout=60_000)
    assert tid(pg, "original-page").inner_text() == "원본 6/11쪽"
    tid(pg, "back-to-reader").click()
    tid(pg, "reader-body").wait_for()
    settle(pg, 400)
    assert visible_below_header(pg, bid), (top_of(pg, bid), header_bottom(pg))
    # (b) 문서 맨 위: 1쪽 머리 버튼 -> 복귀하면 1쪽 구분(쪽 표시)이 보인다
    pg.evaluate("window.scrollTo(0, 0)")
    settle(pg, 200)
    page_btn(pg, 1).click()
    tid(pg, "screen-original").wait_for()
    tid(pg, "back-to-reader").click()
    tid(pg, "reader-body").wait_for()
    settle(pg, 400)
    mark = pg.locator('section.page[data-page="1"] [data-testid="page-mark"]')
    b = mark.bounding_box()
    assert b is not None and b["y"] + b["height"] > 0 and b["y"] < pg.viewport_size["height"]
    # (c) 그림 출처 -> 왕복 -> 같은 그림이 보인다
    fig = pg.locator('figure.fig[data-page="4"]')
    fb = fig.locator("xpath=following-sibling::button[1]")
    fb.scroll_into_view_if_needed()
    fb.click()
    tid(pg, "screen-original").wait_for()
    assert tid(pg, "original-page").inner_text() == "원본 4/11쪽"
    tid(pg, "back-to-reader").click()
    tid(pg, "reader-body").wait_for()
    settle(pg, 400)
    fid = fig.get_attribute("data-block-id")
    assert visible_below_header(pg, fid)
    # (d) 상단 메뉴 진입 -> 읽던 블록 복귀
    scroll_block_to(pg, f'[data-block-id="{bid}"]', 0)
    r = reading_block(pg)
    # T23(DEC-140, D-2): 읽기 화면의 메뉴 진입은 세그먼트 트랙 대신 하단 독 `원본` 칸(같은 navTo). 안 C로 숨었을 수 있어 dispatch
    tid(pg, "dock-original").dispatch_event("click")
    tid(pg, "screen-original").wait_for()
    tid(pg, "back-to-reader").click()
    tid(pg, "reader-body").wait_for()
    settle(pg, 400)
    assert visible_below_header(pg, r)
    assert_user_unchanged(base, counts(pg, doc))
    assert pg.page_errors == []
    pg.context.close()


@pytest.mark.parametrize("width", [390, 360])
def test_q_ui_bmcompact_1_real_toggle_geometry_state_text_and_roundtrip_logs(browser, width):
    # T16(DEC-097, 사용자 결정)으로 문단 토글은 "문단 선택 -> 막대 버튼 + 아이콘 표식"이 되었다. 같은 의미(터치 44px, 겹침 0, 문단 폭 불변, 상태 글자, 언어 전환)를 옮겨 판정한다.
    pg, doc = start(browser, width)
    base = counts(pg, doc)
    bid = find_target(pg)
    para = f'{BODY_P}[data-block-id="{bid}"]'
    mark = f'[data-testid="bookmark-mark"][data-for-block="{bid}"]'
    act = pg.get_by_test_id("bookmark-selection-action")
    assert pg.locator('[data-testid="bookmark-toggle-block"]').count() == 0
    select_paragraph(pg, bid)
    w0 = pg.evaluate("(s) => document.querySelector(s).getBoundingClientRect().width", para)
    assert act.get_attribute("aria-pressed") == "false" and act.inner_text() == "북마크 추가"
    bar = pg.get_by_test_id("bookmark-selection-bar").bounding_box()
    ab = act.bounding_box()
    assert bar["height"] >= 56 and ab["height"] >= 44 and ab["width"] >= 44, (bar, ab)
    act.click()
    pg.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")
    geo = """([s, p]) => { const t = document.querySelector(s), r = document.querySelector('.reader').getBoundingClientRect(), b = t.getBoundingClientRect();
        const pe = document.querySelector(p), pr = pe.getBoundingClientRect(), n = pe.nextElementSibling ? pe.nextElementSibling.getBoundingClientRect() : null;
        const rg = document.createRange(); rg.selectNodeContents(pe);
        let textInter = 0;
        for (const q of rg.getClientRects()) { const w = Math.min(b.right, q.right) - Math.max(b.left, q.left), h = Math.min(b.bottom, q.bottom) - Math.max(b.top, q.top); if (w > 1 && h > 1) textInter++; }
        return { h: b.height, w: b.width, rightGap: r.right - b.right, leftGap: b.left - r.left, nextInter: n ? Math.min(b.bottom, n.bottom) - Math.max(b.top, n.top) : -1, textInter, pw: pr.width,
                 filled: t.querySelector('svg').dataset.filled, decor: t.querySelector('svg').getAttribute('aria-hidden'), visibleText: t.textContent }; }"""
    g = pg.evaluate(geo, [mark, para])
    # T23(DR-03 §4, DEC-141): 표식은 오른쪽 float 대신 문단 위 1줄 배지(본문 왼쪽 끝에 붙음, 왼쪽 3px 선과 함께). 보이는 글자 `북마크됨`
    assert g["h"] >= 44 and g["w"] >= 44 and g["leftGap"] <= 2 and g["leftGap"] >= -0.5 and g["rightGap"] >= -0.5, g
    assert g["nextInter"] <= 0 and g["textInter"] == 0, g  # 바로 다음 블록·문단 글자와 교차 0
    assert g["decor"] == "true" and g["filled"] == "true" and g["visibleText"] == "북마크됨" and g["pw"] == w0
    assert "북마크됨" in pg.locator(mark).get_attribute("aria-label")
    select_paragraph(pg, bid)
    assert act.get_attribute("aria-pressed") == "true" and act.inner_text() == "북마크 해제"
    pg.evaluate("getSelection().removeAllRanges()")
    pick(pg, "lang-group", "en")
    assert "Bookmarked" in pg.locator(mark).get_attribute("aria-label")
    select_paragraph(pg, bid)
    assert act.inner_text() == "Remove bookmark"
    act.click()
    pg.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")
    assert pg.locator(mark).count() == 0
    select_paragraph(pg, bid)
    assert act.get_attribute("aria-pressed") == "false" and act.inner_text() == "Add bookmark"
    pg.evaluate("getSelection().removeAllRanges()")
    de = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    assert de[0] <= de[1]
    assert pg.evaluate("(() => { const b = document.querySelector('[data-testid=reader-body]'); return b.scrollWidth - b.clientWidth; })()") == 0
    assert pg.evaluate("document.querySelector('[data-testid=reader-body]').clientWidth") >= BODY_MIN[width]
    # 영어에서 모든 쪽 머리의 쪽 표시와 버튼이 겹치지 않는다
    for n in TEXT_PAGES:
        a = pg.locator(f'section.page[data-page="{n}"] [data-testid="page-mark"]').bounding_box()
        b = page_btn(pg, n).bounding_box()
        assert (a["x"] + a["width"] <= b["x"] + 0.5) or (a["y"] + a["height"] <= b["y"] + 0.5), (n, a, b)
        assert b["height"] >= 44
    assert_user_unchanged(base, counts(pg, doc))
    pg.context.close()


def test_q_ui_pageentry_1_real_reader_height_record_after_is_smaller_than_before(browser):
    pg, doc = start(browser)
    h = pg.evaluate("document.querySelector('[data-testid=reader-body]').scrollHeight")
    before = json.loads((EVID / "before-height.json").read_text(encoding="utf-8"))
    (EVID / "after-height.json").write_text(json.dumps({"scrollHeight": h, "openOriginalButtons": pg.locator('[data-testid="open-original"]').count(), "bmToggles": pg.locator('[data-testid="bookmark-toggle-block"]').count()}), encoding="utf-8", newline="\n")
    assert h < before["scrollHeight"], (h, before)
    pg.context.close()


@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("lang", ["ko", "en"])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_q_ui_design_1_real_t15_screenshots(browser, theme, lang, width):
    EVID.mkdir(parents=True, exist_ok=True)
    pg, doc = start(browser, width, lang, theme)
    base = counts(pg, doc)

    def sh(name):
        settle(pg, 250)
        pg.screenshot(path=str(EVID / f"{theme}-{lang}-{width}-{name}.png"))

    pg.evaluate("window.scrollTo(0, 0)")
    sh("reader-pagehead")
    scroll_block_to(pg, 'section.page[data-page="2"]', 100)
    sh("reader-mid")
    fig = 'figure.fig[data-page="4"]'
    pg.wait_for_function("(s) => { const i = document.querySelector(s + ' img'); return i && i.complete && i.naturalWidth > 0; }", arg=fig)
    pg.evaluate("(s) => document.querySelector(s + ' + .orig-btn').scrollIntoView({ block: 'end' })", fig)
    sh("reader-fig")
    bid = find_target(pg)
    bar_toggle(pg, bid)  # T16: 문단 선택 -> 막대 버튼
    scroll_block_to(pg, f'[data-block-id="{bid}"]', 130)
    sh("bookmark-on")
    pg.evaluate("window.scrollTo(0, 0)")
    page_btn(pg, 2).scroll_into_view_if_needed()
    page_btn(pg, 2).click()
    tid(pg, "original-canvas").wait_for(timeout=60_000)
    pg.wait_for_function("document.querySelector('[data-testid=original-canvas]').dataset.renderedPage === '2'", timeout=60_000)
    sh("original-from-page")
    tid(pg, "back-to-reader").click()
    tid(pg, "reader-body").wait_for()
    open_sheet(pg, "settings")  # T23: 읽기 설정 = 독 `가 설정` 칸 → 시트
    pick(pg, "font-group", "serif")
    while tid(pg, "size-larger").is_enabled():
        tid(pg, "size-larger").click()
    pick(pg, "lh-group", "2")
    close_sheet(pg)
    scroll_block_to(pg, f'[data-block-id="{bid}"]', 130)
    sh("reader-24-20")
    # 24px·2.0 세리프에서도 가로 넘침·쪽 버튼 겹침 0
    assert pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    for n in TEXT_PAGES:
        a = pg.locator(f'section.page[data-page="{n}"] [data-testid="page-mark"]').bounding_box()
        b = page_btn(pg, n).bounding_box()
        assert (a["x"] + a["width"] <= b["x"] + 0.5) or (a["y"] + a["height"] <= b["y"] + 0.5)
    assert_user_unchanged(base, counts(pg, doc))
    assert pg.page_errors == []
    pg.context.close()
