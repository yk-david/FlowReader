"""T11 읽기 설정 3종 e2e (Q-UI003~005). 실제 서버 + 시스템 Chrome 390px + 실제 샘플 PDF (R).

서버는 세션당 1회 기동(conftest)이라 로그가 테스트 사이에 누적된다(C-09): 로그 단언은 시작 스냅샷과의 차이로 한다.
"""
import json
import re
from pathlib import Path

import pytest
from conftest import MENU_TRIGGER, close_sheet, open_sheet, pick_menu, show_chrome
from prefetch_rules import assert_user_unchanged, log_counts

URL = "http://127.0.0.1:5173/"
ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
KEY = json.loads((SAMPLES / "sample-11p.answer.json").read_text(encoding="utf-8"))
SLOW_MS = 240_000
TARGET_TEXT = re.sub(r"\s+", "", KEY["designated"]["bookmarkBlock"]["text"])  # 4쪽 문단(정답표 본문)
TARGET = None  # 실제 blockId는 화면에서 본문으로 찾는다(find_target)
# 계산값은 브라우저가 따옴표를 정규화하므로 따옴표를 뺀 문자열로 비교한다
SANS = 'IBM Plex Sans KR, system-ui, Malgun Gothic, Noto Sans KR, sans-serif'
SERIF = 'Batang, Noto Serif KR, Times New Roman, serif'
SIZES = [16, 18, 20, 22, 24]
LHS = ["1.4", "1.6", "1.8", "2"]  # 버튼 data-value (String(숫자))


def log_events(page, doc_id):
    r = page.request.get(f"http://127.0.0.1:5173/api/documents/{doc_id}/log")
    assert r.status == 200
    return r.json()["events"]


def counts(page, doc_id):
    ev = log_events(page, doc_id)
    return log_counts(ev)  # T54: 사용자 요청 수 + 미리 준비로 변환한 창


def open_sample(page):
    page.goto(URL)
    page.get_by_test_id("app-root").wait_for()
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        page.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    return up.value.json()["documentId"]


def panel(page):
    # T23: 읽기 설정 패널 = 하단 독 `가 설정` 칸(`reading-settings-toggle`)으로 여는 바텀시트 안 내용
    if page.get_by_test_id("reading-settings-panel").count() == 0:
        open_sheet(page, "settings")
    page.get_by_test_id("reading-settings-panel").wait_for()


def pick(page, group, value):
    if group in MENU_TRIGGER:  # T22: 테마·언어 버튼은 머리글 팝오버 안 -> 트리거로 열고 고른다(DEC-095 같은 의미)
        pick_menu(page, group, value)
        return
    page.get_by_test_id(group).locator(f'[data-value="{value}"]').click()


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


BODY_P = '[data-testid="reader-body"] p[data-kind="paragraph"]'
CAPTION = '[data-testid="reader-body"] figcaption'


def find_target(page):
    """정답표 본문과 같은 문단의 DOM blockId를 찾아 전역에 저장한다."""
    global TARGET
    TARGET = page.evaluate(
        """(want) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] p[data-kind="paragraph"]')]
            .find(x => x.textContent.replace(/\s+/g, '') === want); return e ? e.dataset.blockId : null; }""",
        TARGET_TEXT,
    )
    assert TARGET


def anchor_top(page):
    return page.evaluate(
        """(id) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id);
            return e ? e.getBoundingClientRect().top : null; }""",
        TARGET,
    )


def scroll_to_target(page):
    # 대상 블록이 뷰포트 상단에 걸친 읽던 블록이 되게 스크롤한다
    find_target(page)
    page.evaluate(
        """(id) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id);
            window.scrollTo(0, window.scrollY + e.getBoundingClientRect().top - 2);; }""",
        TARGET,
    )
    page.wait_for_timeout(150)


def test_q_ui003_1_q_ui004_1_q_ui005_1_real_defaults_and_values_apply_with_zero_parse(page):
    doc = open_sample(page)
    page.get_by_test_id("reader-body").wait_for()
    base = counts(page, doc)
    assert base["open"] >= 1 and base["parse"] >= 1

    # 저장값 없음: 산세리프 · 18px · 1.6배, 캡션은 본문 0.9배 크기에 같은 1.6배
    assert page.evaluate("Object.keys(localStorage).filter(k => k.startsWith('flowreader.font')||k.startsWith('flowreader.line'))") == []
    p = style(page, BODY_P)
    c = style(page, CAPTION)
    assert p["font"] == SANS and p["size"] == 18 and abs(p["lh"] - 28.8) < 0.1
    assert abs(c["size"] - 16.2) < 0.1 and abs(c["lh"] - 16.2 * 1.6) < 0.1 and c["font"] == SANS

    panel(page)
    # 글꼴: 세리프를 고르면 한글·영문 본문 모두(본문·캡션) 즉시 적용, 자기 키만 저장
    pick(page, "font-group", "serif")
    assert style(page, BODY_P)["font"] == SERIF and style(page, CAPTION)["font"] == SERIF
    assert page.get_by_test_id("font-group").locator('[data-value="serif"]').get_attribute("aria-pressed") == "true"
    assert page.evaluate("localStorage.getItem('flowreader.font')") == "serif"

    # 글자 크기: 16에서 줄이기 비활성, 24에서 키우기 비활성, 2px 단위, 캡션 비례, 기본값 복원
    for px in SIZES:
        set_size(page, px)
        assert style(page, BODY_P)["size"] == px
        assert abs(style(page, CAPTION)["size"] - px * 0.9) < 0.1
        assert page.get_by_test_id("size-smaller").is_disabled() == (px == 16)
        assert page.get_by_test_id("size-larger").is_disabled() == (px == 24)
    page.get_by_test_id("size-reset").click()
    assert style(page, BODY_P)["size"] == 18 and page.get_by_test_id("size-value").inner_text() == "18px"

    # 줄 간격: 크기를 바꿔도 각자 글자 크기의 배수 유지, 복원 1.6
    for v in LHS:
        pick(page, "lh-group", v)
        for px in (16, 24):
            set_size(page, px)
            p, c = style(page, BODY_P), style(page, CAPTION)
            assert abs(p["lh"] - px * float(v)) < 0.1 and abs(c["lh"] - px * 0.9 * float(v)) < 0.1
    page.get_by_test_id("lh-reset").click()
    page.get_by_test_id("size-reset").click()
    assert abs(style(page, BODY_P)["lh"] - 28.8) < 0.1
    assert page.get_by_test_id("lh-group").locator('[data-value="1.6"]').get_attribute("aria-pressed") == "true"

    # 설정 변경·복원 동안 변환 로그 증가 0
    assert_user_unchanged(base, counts(page, doc))


@pytest.mark.parametrize("lang,theme", [("ko", "light"), ("ko", "dark"), ("en", "light"), ("en", "dark")])
def test_q_ui005_2_real_all_40_combos_no_overflow_clip_or_overlap(page, lang, theme):
    doc = open_sample(page)
    page.get_by_test_id("reader-body").wait_for()
    base = counts(page, doc)
    pick(page, "lang-group", lang)
    pick(page, "theme-group", theme)
    assert page.evaluate("document.documentElement.dataset.theme") == theme
    panel(page)
    check = """() => {
        const out = [];
        const W = document.documentElement.clientWidth;
        if (document.documentElement.scrollWidth > W) out.push('page scrollWidth ' + document.documentElement.scrollWidth);
        if (document.body.scrollWidth > W) out.push('body scrollWidth ' + document.body.scrollWidth);
        const body = document.querySelector('[data-testid="reader-body"]');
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
        const pn = document.querySelector('[data-testid="reading-settings-panel"]');
        if (pn.scrollWidth > pn.clientWidth + 1) out.push('panel clipped');
        const pr = pn.getBoundingClientRect();
        if (pr.right > W + 0.5 || pr.left < -0.5) out.push('panel outside');
        return out;
    }"""
    n = 0
    for font in ("sans", "serif"):
        pick(page, "font-group", font)
        for px in SIZES:
            set_size(page, px)
            for v in LHS:
                pick(page, "lh-group", v)
                bad = page.evaluate(check)
                assert bad == [], f"{lang}/{theme}/{font}/{px}px/{v}: {bad[:5]}"
                n += 1
    assert n == 40
    # 맨 아래까지 가도 고정 버튼이 마지막 내용을 가리지 않는다(읽기 화면 아래 여백)
    # T23: 고정 버튼 = 하단 독 전체(설정 칸 포함). 패널(시트)은 닫기 버튼으로 닫는다. 최하단에서는 안 C가 독을 자동 복귀시킨다
    close_sheet(page)  # 패널 닫기
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_timeout(100)
    show_chrome(page)
    page.wait_for_function("document.querySelector('[data-testid=reader-dock]').getBoundingClientRect().bottom <= innerHeight")
    tg = page.get_by_test_id("reader-dock").bounding_box()
    last = page.evaluate(
        """() => { const bs = [...document.querySelectorAll('[data-testid="reader-pane"] button')].filter(b => b.offsetParent);
            const r = bs[bs.length - 1].getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; }"""
    )
    assert last["y"] + last["h"] <= tg["y"] + 1 or last["x"] + last["w"] <= tg["x"] or tg["x"] + tg["w"] <= last["x"]
    assert_user_unchanged(base, counts(page, doc))


def test_q_ui004_2_real_anchor_kept_while_changing_settings_and_panel_reachable_when_scrolled(page):
    doc = open_sample(page)
    page.get_by_test_id("reader-body").wait_for()
    base = counts(page, doc)
    scroll_to_target(page)
    y0 = page.evaluate("scrollY")
    assert y0 > 1000  # 읽기 화면 중간까지 스크롤됨(머리글은 화면 밖)
    assert page.evaluate("document.querySelector('.app-header').getBoundingClientRect().bottom") < 0
    top0 = anchor_top(page)
    assert 0 <= top0 <= 3  # 앵커 = 뷰포트 상단에 걸친 읽던 블록
    # 스크롤된 상태에서 설정 버튼에 바로 접근할 수 있다(T23: 안 C로 숨었으면 미니 배지 1탭으로 복귀한 독의 설정 칸)
    show_chrome(page)
    assert page.get_by_test_id("reading-settings-toggle").is_visible()
    page.wait_for_function("(() => { const r = document.querySelector('[data-testid=reading-settings-toggle]').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; })()")
    assert abs(anchor_top(page) - top0) <= 2  # 복귀(미니 배지)는 본문 위치를 바꾸지 않는다
    panel(page)
    steps = [("font-group", "serif"), ("lh-group", "2"), ("lh-group", "1.4"), ("lh-group", "1.8"), ("font-group", "sans")]
    for g, v in steps:
        pick(page, g, v)
        assert abs(anchor_top(page) - top0) <= 2, (g, v, anchor_top(page), top0)
    for px in (20, 22, 24, 22, 20, 18, 16, 18):
        set_size(page, px)
        assert abs(anchor_top(page) - top0) <= 2, (px, anchor_top(page), top0)
    page.get_by_test_id("lh-reset").click()
    page.get_by_test_id("size-reset").click()
    assert abs(anchor_top(page) - top0) <= 2
    # 앵커 블록은 뷰포트 안(패널이 열려 있어도 DOM 위치 기준)
    assert 0 <= anchor_top(page) < 844
    assert_user_unchanged(base, counts(page, doc))


def test_q_ui003_2_q_ui004_2_q_ui005_2_real_reload_restores_and_original_roundtrip_same_block_parse_zero(page):
    doc = open_sample(page)
    page.get_by_test_id("reader-body").wait_for()
    panel(page)
    pick(page, "font-group", "serif")
    set_size(page, 24)
    pick(page, "lh-group", "2")
    assert page.evaluate("Object.fromEntries(['font','fontSizePx','lineHeight'].map(k => [k, localStorage.getItem('flowreader.' + k)]))") == {"font": "serif", "fontSizePx": "24", "lineHeight": "2"}

    # 새 설정 상태에서 같은 블록의 원본 보기 왕복
    scroll_to_target(page)
    before = counts(page, doc)
    top0 = anchor_top(page)
    # T15: 문단 버튼이 없어져 대상 블록이 속한 쪽의 쪽 머리 버튼으로 든다(대상은 읽던 블록, 화면 밖이라 dispatch)
    tpage = page.evaluate("(id) => [...document.querySelectorAll('[data-testid=\"reader-body\"] [data-block-id]')].find(x => x.dataset.blockId === id).dataset.page", TARGET)
    page.locator(f'[data-testid="reader-body"] section.page[data-page="{tpage}"] [data-entry-kind="page"]').dispatch_event("click")
    page.get_by_test_id("original-view").wait_for()
    page.get_by_test_id("original-canvas").wait_for(timeout=60_000)
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("reader-body").wait_for()
    page.wait_for_timeout(300)
    t1 = anchor_top(page)
    assert 0 <= t1 < 844, "복귀 후 같은 블록이 화면 안에 있어야 한다"
    assert style(page, BODY_P)["size"] == 24 and style(page, BODY_P)["font"] == SERIF
    assert_user_unchanged(before, counts(page, doc))  # 왕복 동안 변환 0회(parse·cache_hit·segment_request·open 증가 0)

    # 새로고침 복원: 저장값이 남아 있고 파일을 다시 열면 같은 설정으로 그려진다
    page.reload()
    page.get_by_test_id("app-root").wait_for()
    assert page.evaluate("Object.fromEntries(['font','fontSizePx','lineHeight'].map(k => [k, localStorage.getItem('flowreader.' + k)]))") == {"font": "serif", "fontSizePx": "24", "lineHeight": "2"}
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST"):
        page.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    page.get_by_test_id("reader-body").wait_for()
    p = style(page, BODY_P)
    assert p["size"] == 24 and p["font"] == SERIF and abs(p["lh"] - 48) < 0.1
    panel(page)
    assert page.get_by_test_id("font-group").locator('[data-value="serif"]').get_attribute("aria-pressed") == "true"
    assert page.get_by_test_id("lh-group").locator('[data-value="2"]').get_attribute("aria-pressed") == "true"
    assert page.get_by_test_id("size-value").inner_text() == "24px" and page.get_by_test_id("size-larger").is_disabled()
    # 기본값 복원 뒤 새로고침하면 기본값
    page.get_by_test_id("size-reset").click()
    page.get_by_test_id("lh-reset").click()
    pick(page, "font-group", "sans")
    page.reload()
    page.get_by_test_id("app-root").wait_for()
    assert page.evaluate("Object.fromEntries(['font','fontSizePx','lineHeight'].map(k => [k, localStorage.getItem('flowreader.' + k)]))") == {"font": "sans", "fontSizePx": "18", "lineHeight": "1.6"}


def test_q_ui003_1_real_language_switch_changes_only_ui_text(page):
    open_sample(page)
    body = page.get_by_test_id("reader-body")
    body.wait_for()
    txt = body.inner_text()
    pn = lambda: re.sub(r"\s+", " ", page.evaluate("[...document.querySelectorAll('[data-testid=\"reader-body\"] p[data-kind=\"paragraph\"], [data-testid=\"reader-body\"] h3')].map(e => e.textContent).join('|')"))
    before = pn()
    panel(page)
    # T23: 설정 칸의 보이는 이름은 `가`(장식) + `dock.settings`, 접근성 이름은 `dock.settings`(DEC-151). 시트 이름은 기존 `reading.panel.aria`
    assert page.get_by_test_id("reading-settings-toggle").locator(".dock-sub").inner_text() == "설정"
    assert page.get_by_role("button", name="설정", exact=True).get_attribute("data-testid") == "reading-settings-toggle"
    assert page.get_by_test_id("sheet-settings").get_attribute("aria-label") == "읽기 설정"
    close_sheet(page)  # 시트가 열린 동안 백드롭이 머리글을 덮으므로 닫고 언어를 바꾼다
    pick(page, "lang-group", "en")
    panel(page)
    assert page.get_by_test_id("reading-settings-toggle").locator(".dock-sub").inner_text() == "Display"
    assert page.get_by_role("button", name="Display", exact=True).get_attribute("data-testid") == "reading-settings-toggle"
    assert page.get_by_test_id("sheet-settings").get_attribute("aria-label") == "Reading settings"
    assert page.get_by_test_id("size-reset").inner_text() == "Default (18px)"
    assert page.get_by_test_id("size-smaller").get_attribute("aria-label") == "Smaller text"
    assert pn() == before  # PDF 본문은 원문 그대로
    assert txt
