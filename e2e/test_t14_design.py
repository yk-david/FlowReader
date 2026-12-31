"""T14 화면 시안 스타일 e2e (Q-UI-DESIGN-1·Q-UI-CONTRAST-1·Q-UI-STICKY-1). 실제 서버 + 실제 샘플 PDF + 시스템 Chrome (R).

- 스크린샷 매트릭스: 테마 2 x 언어 2 x 폭 2(390x844, 360x800) x 장면 8 -> docs/evidence/T14/<theme>-<lang>-<width>-<shot>.png (뷰포트 캡처).
- 대비 수치: 390px 4조합에서 계산한 WCAG 비율을 docs/evidence/T14/contrast.json에 모아 단언한다.
- 모양이 시안과 닮았는지는 사람이 같은 폴더에서 본다(이 파일은 판정하지 않는다).
서버는 세션당 1회 기동이라 로그가 테스트 사이에 누적된다(C-09): 로그 단언은 시작 스냅샷과의 차이로 한다.
같은 문서는 서버 캐시에 적중하므로 첫 테스트만 실제 변환(느림)이다(SLOW 주석: 첫 구간·6–10쪽 변환).
"""
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright
from conftest import MENU_TRIGGER, bar_toggle, chrome_state, close_menu, close_sheet, move_segment, open_menu, open_sheet, pick_menu, show_chrome
from prefetch_rules import assert_user_unchanged, log_counts

URL = "http://127.0.0.1:5173/"
ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
KEY = json.loads((SAMPLES / "sample-11p.answer.json").read_text(encoding="utf-8"))
EVID = ROOT / "docs" / "evidence" / "T14"
SLOW_MS = 240_000
TARGET_TEXT = re.sub(r"\s+", "", KEY["designated"]["bookmarkBlock"]["text"])
BODY_P = '[data-testid="reader-body"] p[data-kind="paragraph"]'
HEADER_MAX = 120
BODY_MIN = {390: 340, 360: 310}
SIZES = {390: 844, 360: 800}
CONTRAST = {}  # (lang, theme) -> 측정 목록


@pytest.fixture(scope="module", autouse=True)
def _contrast_file():
    EVID.mkdir(parents=True, exist_ok=True)
    CONTRAST.clear()
    yield
    if CONTRAST:
        out = {k: v for k, v in sorted(CONTRAST.items())}
        (EVID / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture()
def browser(servers):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


def new_page(browser, width):
    ctx = browser.new_context(viewport={"width": width, "height": SIZES[width]})
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.page_errors = errors
    return pg


def tid(page, t):
    return page.get_by_test_id(t)


def pick(page, group, value):
    if group in MENU_TRIGGER:  # T22: 테마·언어 버튼은 머리글 팝오버 안 -> 트리거로 열고 고른다(DEC-095 같은 의미)
        pick_menu(page, group, value)
        return
    page.get_by_test_id(group).locator(f'[data-value="{value}"]').click()


def settle(page, ms=250):
    page.wait_for_timeout(ms)


def log_events(page, doc_id):
    r = page.request.get(f"http://127.0.0.1:5173/api/documents/{doc_id}/log")
    assert r.status == 200
    return r.json()["events"]


def counts(page, doc_id):
    ev = log_events(page, doc_id)
    return log_counts(ev)  # T54: 사용자 요청 수 + 미리 준비로 변환한 창


def open_sample(page):
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        page.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    tid(page, "screen-reader").wait_for(timeout=SLOW_MS)
    page.locator(BODY_P).first.wait_for(timeout=SLOW_MS)
    return up.value.json()["documentId"]


def next_segment_to_10(page):
    tid(page, "next-segment").click()  # SLOW: 6–10쪽 첫 변환(이후 캐시 적중)
    page.wait_for_function(
        "(document.querySelector('[data-testid=segment-status]')?.textContent || '').match(/1[–-]10/)", timeout=SLOW_MS
    )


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


def header_bottom(page):
    # T24(DR-03 §4): 문서가 열린 원본 화면은 공통 머리글(.app-top) 대신 원본 상단 1줄(.orig-top)이 고정 영역이다(같은 의미)
    return page.evaluate("(document.querySelector('.app-top') || document.querySelector('.orig-top')).getBoundingClientRect().bottom")


def scroll_block_to(page, selector, y):
    """selector의 첫 요소 위쪽을 뷰포트 y 위치로 가져온다."""
    page.evaluate(
        """([sel, y]) => { const e = document.querySelector(sel); window.scrollTo(0, window.scrollY + e.getBoundingClientRect().top - y); }""",
        [selector, y],
    )
    settle(page, 200)


# ------------------------------------------------------------------------------------------------
# 측정 스크립트
LAYOUT_JS = """(minBody) => {
    const out = [];
    const de = document.documentElement;
    if (de.scrollWidth > de.clientWidth) out.push('page scrollWidth ' + de.scrollWidth + ' > ' + de.clientWidth);
    if (document.body.scrollWidth > de.clientWidth) out.push('body scrollWidth ' + document.body.scrollWidth);
    const rb = document.querySelector('[data-testid="reader-body"]');
    if (rb && rb.offsetParent !== null) {
        if (rb.scrollWidth - rb.clientWidth !== 0) out.push('reader-body overflow ' + (rb.scrollWidth - rb.clientWidth));
        if (rb.clientWidth < minBody) out.push('reader-body clientWidth ' + rb.clientWidth + ' < ' + minBody);
    }
    for (const b of document.querySelectorAll('button')) {
        if (!b.getClientRects().length) continue;
        const r = b.getBoundingClientRect();
        if (r.height < 43.99) out.push('button height ' + r.height + ' ' + (b.dataset.testid || b.textContent.trim().slice(0, 12)));
        if (r.right > de.clientWidth + 0.5 || r.left < -0.5) out.push('button outside ' + (b.dataset.testid || b.textContent.trim().slice(0, 12)));
    }
    // T24(DR-03 §4): 문서가 열린 원본 화면의 고정 머리글은 원본 상단 1줄(.orig-top)이다(같은 의미)
    const at = document.querySelector('.app-top') || document.querySelector('.orig-top');
    const hd = at.getBoundingClientRect();
    if (hd.height > 120) out.push('header height ' + hd.height);
    if (at.scrollHeight > at.clientHeight + 1 || at.scrollWidth > at.clientWidth + 1) out.push('app-top content clipped ' + at.scrollHeight + '/' + at.clientHeight);
    if (document.querySelector('.app-header').getBoundingClientRect().top + window.scrollY < 0) out.push('header offset');
    // T23(DR-03 §4): 고정 요소 = 상단 바(.app-top)·하단 독·미니 배지·선택 막대·토스트(뷰포트 안에 있는 것만). 바텀시트는 독 위를 덮는 설계라 제외
    const inView = (r) => r.bottom > 0.5 && r.top < innerHeight - 0.5;
    const fixed = [...document.querySelectorAll('.reader-dock, .dock-mini, .selection-bar, .toast')].filter(e => e.getClientRects().length && inView(e.getBoundingClientRect())).map(e => ({ n: e.className, r: e.getBoundingClientRect() }));
    const sticky = [...(inView(hd) ? [{ n: 'app-top', r: hd }] : []), ...fixed];
    for (let i = 0; i < sticky.length; i++) for (let j = i + 1; j < sticky.length; j++) {
        const a = sticky[i].r, b = sticky[j].r;
        const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (w > 1 && h > 1) out.push('fixed overlap ' + sticky[i].n + ' / ' + sticky[j].n);
    }
    const scope = rb && rb.offsetParent !== null ? rb : null;
    if (scope) {
        const els = [...scope.querySelectorAll('p, h3, img, figcaption, button')].filter(e => e.getClientRects().length);
        const rects = els.map(e => ({ e, r: e.getBoundingClientRect() }));
        for (const { e, r } of rects) {
            if (r.right > de.clientWidth + 0.5 || r.left < -0.5) out.push('outside ' + e.tagName);
            if (e.scrollWidth > e.clientWidth + 1 && e.tagName !== 'IMG') out.push('clipped ' + e.tagName);
        }
        for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
            const a = rects[i].r, b = rects[j].r;
            if (rects[i].e.contains(rects[j].e) || rects[j].e.contains(rects[i].e)) continue;
            // T16: 북마크 표식(.bm-mark)은 바로 뒤 문단 위에 떠 있어 상자가 겹친다. 상자 대신 문단 글줄과 교차 0을 본다(글자 가림 0).
            const mk = rects[i].e.classList.contains('bm-mark') && rects[i].e.nextElementSibling === rects[j].e ? [rects[i], rects[j]] : (rects[j].e.classList.contains('bm-mark') && rects[j].e.nextElementSibling === rects[i].e ? [rects[j], rects[i]] : null);
            if (mk) {
                const rg = document.createRange(); rg.selectNodeContents(mk[1].e);
                for (const q of rg.getClientRects()) { const ww = Math.min(mk[0].r.right, q.right) - Math.max(mk[0].r.left, q.left), hh = Math.min(mk[0].r.bottom, q.bottom) - Math.max(mk[0].r.top, q.top); if (ww > 1 && hh > 1) { out.push('mark covers text'); break; } }
                continue;
            }
            const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
            if (w > 1 && h > 1) out.push('overlap ' + rects[i].e.tagName + ' / ' + rects[j].e.tagName);
        }
    }
    return out;
}"""

CONTRAST_JS = """(items) => {
    const parse = (s) => { const m = s.match(/rgba?\\(([^)]+)\\)/); if (!m) return null; const p = m[1].split(/[ ,\\/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
    const over = (top, bot) => ({ r: top.r * top.a + bot.r * (1 - top.a), g: top.g * top.a + bot.g * (1 - top.a), b: top.b * top.a + bot.b * (1 - top.a), a: 1 });
    const bgOf = (el) => {
        const layers = [];
        for (let e = el; e; e = e.parentElement) { const c = parse(getComputedStyle(e).backgroundColor); if (c && c.a > 0) { layers.push(c); if (c.a >= 1) break; } }
        let base = { r: 255, g: 255, b: 255, a: 1 };
        if (!layers.length || layers[layers.length - 1].a < 1) base = parse(getComputedStyle(document.documentElement).backgroundColor) || base;
        for (let i = layers.length - 1; i >= 0; i--) base = over(layers[i], base);
        return base;
    };
    const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
    const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
    const hex = (c) => '#' + [c.r, c.g, c.b].map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
    const res = [];
    for (const it of items) {
        const el = [...document.querySelectorAll(it.sel)].find(e => e.getClientRects().length);
        if (!el) { res.push({ name: it.name, selector: it.sel, missing: true }); continue; }
        const cs = getComputedStyle(el);
        const parentBg = bgOf(el.parentElement || el);
        let fg, bg, crit;
        if (it.kind === 'text') { fg = parse(cs.color); bg = bgOf(el); fg = over(fg, bg); crit = 4.5; }
        else if (it.kind === 'border') { fg = parse(cs.borderTopColor); bg = parentBg; crit = 3; }
        else if (it.kind === 'border-left') { fg = parse(cs.borderLeftColor); bg = parentBg; crit = 3; }
        else if (it.kind === 'fill') { fg = parse(cs.backgroundColor); bg = parentBg; crit = 3; }
        else if (it.kind === 'icon') { fg = parse(cs.color); bg = bgOf(el); crit = 3; }
        else if (it.kind === 'outline') { fg = parse(cs.outlineColor); bg = parentBg; crit = 3; if (parseFloat(cs.outlineWidth) < 3 || cs.outlineStyle === 'none') { res.push({ name: it.name, selector: it.sel, kind: it.kind, outlineWidth: cs.outlineWidth, outlineStyle: cs.outlineStyle, pass: false }); continue; } }
        const r = ratio(fg, bg);
        res.push({ name: it.name, selector: it.sel, kind: it.kind, fg: hex(fg), bg: hex(bg), ratio: Math.round(r * 100) / 100, criterion: crit, disabled: !!el.disabled, pass: el.disabled ? 'exempt(disabled)' : r >= crit });
    }
    return res;
}"""

COMMON_ITEMS = [
    ("brand h1", ".app-top h1", "text"),
    ("seg selected", '[data-testid="theme-group"] button[aria-pressed="true"]', "text"),
    ("seg unselected", '[data-testid="theme-group"] button[aria-pressed="false"]', "text"),
    ("seg selected border", '[data-testid="theme-group"] button[aria-pressed="true"]', "border"),
    ("seg unselected border", '[data-testid="theme-group"] button[aria-pressed="false"]', "border"),
    ("nav current", ".nav button[aria-current='page']", "text"),
    ("nav other", ".nav button:not([aria-current])", "text"),
    ("nav current border", ".nav button[aria-current='page']", "border"),
    ("screen title h2", "main > h2", "text"),
    ("live region", '[data-testid="live-region"]', "text"),
]
OPEN_ITEMS = [
    ("open desc", ".open-desc", "text"),
    ("primary choose-file", '[data-testid="choose-file"]', "text"),
    ("primary choose-file fill", '[data-testid="choose-file"]', "fill"),
]
ERROR_ITEMS = [("error box", '[data-testid="open-error"]', "text")]
# T23(DR-03 2단계, DEC-095 같은 의미): 그림 출처 칩은 채움 대신 틴트 면 + 1.5px 강조 테두리(비글자 3:1은 테두리로), 쪽 원본 버튼은 테두리 없는
# 글자 버튼(비글자 3:1은 ↗ 아이콘으로), 북마크 표식은 배지 글자(4.5:1)·리본 아이콘(3:1)·왼쪽 3px 선(3:1)(DEC-141), 구간 선택+이동(select·go)은 시트 칩
# (칩 대비는 e2e/test_dr03_immersive.py contrast.json)이라 인라인 카드의 주 버튼 next-segment로, 북마크·읽기 설정 토글은 하단 독 칸·독 테두리로 잰다.
READER_FIG_ITEMS = [
    ("reader paragraph", ".reader p[data-kind='paragraph']", "text"),
    ("reader heading h3", ".reader h3", "text"),
    ("reader caption", ".reader figcaption", "text"),
    ("page mark", ".page-mark", "text"),
    ("doc-info", '[data-testid="doc-info"]', "text"),
    ("figure source button", ".orig-btn[data-entry-kind='figure']", "text"),
    ("figure source chip border", ".orig-btn[data-entry-kind='figure']", "border"),
    ("orig-btn page", ".orig-btn[data-entry-kind='page']", "text"),
    ("orig-btn page arrow icon", ".orig-btn[data-entry-kind='page'] svg", "icon"),
]
READER_PANEL_ITEMS = [
    ("bm-mark badge text 4.5 (DEC-141)", ".bm-mark .bm-badge", "text"),
    ("bm-mark ribbon icon 3", ".bm-mark .bm-badge svg", "icon"),
    ("bm-mark left rule 3", ".bm-mark", "border-left"),
    ("segment panel text", '[data-testid="segment-status"]', "text"),
    ("primary next-segment", '[data-testid="next-segment"]', "text"),
    ("primary next-segment fill", '[data-testid="next-segment"]', "fill"),
    ("bookmark dock slot", '[data-testid="bookmark-toggle"] .dock-main', "text"),
    ("bookmark item", '[data-testid="bookmark-go"]', "text"),
    ("bookmark remove", '[data-testid="bookmark-item-remove"]', "text"),
    ("reading dock slot", '[data-testid="reading-settings-toggle"] .dock-sub', "text"),
    ("dock border", '[data-testid="reader-dock"]', "border"),
]
# 읽기 화면 머리글(T23): 브랜드 h1·세그먼트 트랙 대신 읽기 바의 ← 파일 이름과 테마·언어 메뉴
READER_HEADER_ITEMS = [
    ("reader bar back (file name)", '[data-testid="reader-back"]', "text"),
    ("reader bar back arrow icon", '[data-testid="reader-back"] svg', "icon"),
] + COMMON_ITEMS[1:5]
SETTINGS_ITEMS = [
    ("reading panel button selected", '[data-testid="font-group"] button[aria-pressed="true"]', "text"),
    ("reading panel button", '[data-testid="font-group"] button[aria-pressed="false"]', "text"),
    ("reading panel size value", '[data-testid="size-value"]', "text"),
    ("reading panel reset", '[data-testid="size-reset"]', "text"),
    ("reading panel button border", '[data-testid="size-reset"]', "border"),
]
# T24(DR-03 §4): 원본 상단 1줄의 `← 읽기로 돌아가기`는 채운 주 버튼이 아니라 읽기 바와 같은 글자 버튼(채움 없음) → 비글자 대비는 채움 대신 화살표 아이콘(3:1)으로 잰다.
# 필 테두리(비글자)와 `맞춤` 글자를 더한다
ORIGINAL_ITEMS = [
    ("primary back-to-reader", '[data-testid="back-to-reader"]', "text"),
    ("back-to-reader arrow icon (T24: replaces primary fill)", '[data-testid="back-to-reader"] svg', "icon"),
    ("original fit (disabled at 100%, exempt)", '[data-testid="zoom-fit"]', "text"),
    ("original pill border", '[data-testid="original-pill"]', "border"),
    ("original page label", '[data-testid="original-page"]', "text"),
    ("original nav button", '[data-testid="page-prev"]', "text"),
    ("original zoom (disabled, exempt)", '[data-testid="zoom-out"]', "text"),
    ("zoom level", '[data-testid="zoom-level"]', "text"),
]


def collect(page, bucket, scene, items):
    menu = any("theme-group" in s for _, s, _ in items)
    if menu:  # T22: 테마 버튼은 팝오버 안에 있으므로 열어 둔 상태에서 잰다
        open_menu(page, "theme-group")
    res = page.evaluate(CONTRAST_JS, [{"name": n, "sel": s, "kind": k} for n, s, k in items])
    if menu:
        close_menu(page, "theme-group")
    for r in res:
        r["scene"] = scene
    bucket.extend(res)


def layout(page, width, scene):
    bad = page.evaluate(LAYOUT_JS, BODY_MIN[width])
    assert bad == [], f"{scene} {width}px: {bad[:6]}"


def shot(page, theme, lang, width, name):
    page.screenshot(path=str(EVID / f"{theme}-{lang}-{width}-{name}.png"))


def bar_vs_track(page):
    """대기 막대: 조각 대 트랙 대비(실제 대기 순간은 짧으므로 같은 클래스의 요소를 잠시 만들어 계산 스타일을 읽는다)."""
    return page.evaluate(
        """() => {
        const h = document.createElement('div'); h.className = 'preparing';
        h.innerHTML = '<div class="preparing-bar"><div class="preparing-bar-chunk"></div></div>';
        document.querySelector('main').appendChild(h);
        const parse = (s) => { const p = s.match(/[\\d.]+/g).map(Number); return { r: p[0], g: p[1], b: p[2] }; };
        const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
        const a = parse(getComputedStyle(h.querySelector('.preparing-bar-chunk')).backgroundColor), b = parse(getComputedStyle(h.querySelector('.preparing-bar')).backgroundColor);
        const x = lum(a), y = lum(b); h.remove();
        return { name: 'waiting bar chunk vs track (constructed)', selector: '.preparing-bar-chunk', kind: 'fill', ratio: Math.round((Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05) * 100) / 100, criterion: 3 };
    }"""
    )


def focus_ring(page, bucket, scene, selector, name):
    page.keyboard.press("Tab")  # :focus-visible이 켜지도록 키보드 상호작용을 한 번 한다
    page.evaluate("(s) => document.querySelector(s).focus()", selector)
    bucket.extend(
        [
            dict(scene=scene, **r)
            for r in page.evaluate(CONTRAST_JS, [{"name": name, "sel": selector, "kind": "outline"}])
        ]
    )
    page.evaluate("document.activeElement.blur()")


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("lang,theme", [("ko", "light"), ("ko", "dark"), ("en", "light"), ("en", "dark")])
def test_q_ui_design_1_q_ui_contrast_1_q_ui_sticky_1_real_screenshots_layout_and_contrast(browser, lang, theme, width):
    pg = new_page(browser, width)
    pg.goto(URL)
    tid(pg, "app-root").wait_for()
    pick(pg, "lang-group", lang)
    pick(pg, "theme-group", theme)
    assert pg.evaluate("document.documentElement.dataset.theme") == theme
    bucket = []
    sh = lambda n: shot(pg, theme, lang, width, n)

    # 1) open
    settle(pg)
    layout(pg, width, "open")
    collect(pg, bucket, "open", COMMON_ITEMS + OPEN_ITEMS)
    focus_ring(pg, bucket, "open", '[data-testid="choose-file"]', "focus ring on primary button")
    open_menu(pg, "theme-group")  # T22: 팝오버 안 버튼의 초점 링
    focus_ring(pg, bucket, "open", '[data-testid="theme-group"] button:last-child', "focus ring on seg button")
    close_menu(pg, "theme-group")
    sh("open")
    # 2) open-error: PDF가 아닌 파일
    pg.set_input_files('[data-testid="file-input"]', str(SAMPLES / "invalid" / "not-a-pdf.pdf"))
    tid(pg, "open-error").wait_for()
    settle(pg)
    layout(pg, width, "open-error")
    collect(pg, bucket, "open-error", ERROR_ITEMS)
    sh("open-error")
    # 3) reader-top: 1–10쪽 준비
    doc = open_sample(pg)
    next_segment_to_10(pg)
    tid(pg, "reader-body").wait_for()
    pg.evaluate("window.scrollTo(0, 0)")
    settle(pg)
    layout(pg, width, "reader-top")
    sh("reader-top")
    # 4) reader-fig: 4쪽 그림+캡션+원본 쪽 보기 버튼
    fig = 'figure.fig[data-page="4"]'
    pg.locator(fig + " img").wait_for()
    pg.wait_for_function("(s) => { const i = document.querySelector(s + ' img'); return i && i.complete && i.naturalWidth > 0; }", arg=fig)
    scroll_block_to(pg, fig, 130)
    y = pg.evaluate("scrollY")
    assert y > 1000
    # T23(DEC-141): 아래로 스크롤하면 안 C가 상단 바를 숨긴다(뷰포트 밖). 고정 영역 판정은 표시 상태(미니 배지 1탭 복귀)에서 한다
    assert chrome_state(pg) == "hidden"
    assert pg.evaluate("document.querySelector('.app-top').getBoundingClientRect().bottom") <= 0.5
    show_chrome(pg)
    hd = pg.evaluate("(() => { const r = document.querySelector('.app-top').getBoundingClientRect(); return { top: r.top, h: r.height }; })()")
    assert hd["top"] == 0 and hd["h"] <= HEADER_MAX, hd  # Q-UI-STICKY-1 (1)
    # T22: 고정 머리글의 테마·언어 트리거가 보이고 머리글 안에 있으며, 열면 팝오버 버튼이 보인다
    for trig, group in (("theme-menu-trigger", "theme-group"), ("lang-menu-trigger", "lang-group")):
        tb = tid(pg, trig).bounding_box()
        assert tid(pg, trig).is_visible() and 0 <= tb["y"] and tb["y"] + tb["height"] <= HEADER_MAX, (trig, tb)
        assert open_menu(pg, group).locator("button").first.is_visible()
        close_menu(pg, group)
    assert pg.locator(".nav").count() == 0  # (5) T23(DEC-140): 읽기 화면은 세그먼트 트랙 대신 읽기 바(← 문서 열기)·하단 독(원본)
    layout(pg, width, "reader-fig")
    collect(pg, bucket, "reader-fig", READER_HEADER_ITEMS + READER_FIG_ITEMS)
    sh("reader-fig")
    # 5) reader-panel: 북마크 추가 -> 구간 패널·북마크 목록
    bid = find_target(pg)
    bar_toggle(pg, bid)  # T16: 문단 선택 -> 막대 버튼
    open_sheet(pg, "bookmarks")  # T23: 목록 = 독 북마크 칸 → 시트
    tid(pg, "bookmark-list").wait_for()
    scroll_block_to(pg, '[data-testid="segment-panel"]', 110)
    settle(pg)
    layout(pg, width, "reader-panel")
    collect(pg, bucket, "reader-panel", READER_PANEL_ITEMS)
    sh("reader-panel")
    # 6) reader-settings
    open_sheet(pg, "settings")  # T23: 읽기 설정 = 독 `가 설정` 칸 → 시트
    tid(pg, "reading-settings-panel").wait_for()
    settle(pg)
    layout(pg, width, "reader-settings")
    collect(pg, bucket, "reader-settings", SETTINGS_ITEMS)
    focus_ring(pg, bucket, "reader-settings", '[data-testid="size-reset"]', "focus ring in reading panel")
    sh("reader-settings")
    # 7) reader-24-20: 24px, 줄 간격 2.0, 세리프
    pick(pg, "font-group", "serif")
    while tid(pg, "size-larger").is_enabled():
        tid(pg, "size-larger").click()  # 18 -> 24 (한계에서 비활성)
    pick(pg, "lh-group", "2")
    assert tid(pg, "size-value").inner_text().replace("px", "").strip() == "24"
    layout(pg, width, "reader-24-20-panel-open")
    close_sheet(pg)  # 패널 닫기(T23: 시트 닫기)
    scroll_block_to(pg, f'[data-block-id="{bid}"]', 130)
    settle(pg)
    layout(pg, width, "reader-24-20")
    sh("reader-24-20")
    # 8) original: 4쪽 (그림 진입)
    pg.evaluate("window.scrollTo(0, 0)")
    pg.locator(f'{fig} + .orig-btn').scroll_into_view_if_needed()
    pg.locator(f'{fig} + .orig-btn').click()
    tid(pg, "original-view").wait_for()
    tid(pg, "original-canvas").wait_for(timeout=60_000)
    pg.wait_for_function("document.querySelector('[data-testid=original-canvas]').dataset.renderedPage === '4'", timeout=60_000)
    settle(pg, 400)
    assert pg.evaluate("scrollY") == 0
    cv = pg.evaluate("document.querySelector('[data-testid=original-canvas]').getBoundingClientRect().top")
    assert cv >= header_bottom(pg) - 1  # (6) 고정 영역이 원본 canvas를 가리지 않는다
    assert pg.evaluate("getComputedStyle(document.querySelector('[data-testid=original-canvas]')).backgroundColor") == "rgb(255, 255, 255)"
    layout(pg, width, "original")
    collect(pg, bucket, "original", ORIGINAL_ITEMS)
    sh("original")
    # 대기 막대 조각 대 트랙(비글자 3:1)
    bar = dict(scene="constructed", **bar_vs_track(pg))
    bar["pass"] = bar["ratio"] >= bar["criterion"]
    bucket.append(bar)
    assert pg.page_errors == []
    # 로그 확인: 구간 요청은 열기 1회(+6–10쪽 1회)뿐, 파서는 문서 처리 쪽만(여기서는 증가량만 기록)
    assert counts(pg, doc)["open"] >= 1

    if width == 390:
        CONTRAST[f"{lang}/{theme}"] = bucket
    missing = [r["name"] for r in bucket if r.get("missing")]
    assert missing == [], missing
    failed = [r for r in bucket if r.get("pass") is False]
    assert failed == [], failed[:6]
    pg.context.close()


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
def test_q_ui_sticky_1_real_toggle_theme_lang_while_scrolled_and_landing_below_header(browser, width):
    """(2) 스크롤 상태에서 테마·언어 전환(본문 위치 0px 변화, 서버 호출 증가 0) (3) 복귀·북마크·구간 이동 착지가 고정 영역 아래 (5) nav 접근."""
    pg = new_page(browser, width)
    pg.goto(URL)
    tid(pg, "app-root").wait_for()
    doc = open_sample(pg)
    next_segment_to_10(pg)
    bid = find_target(pg)
    scroll_block_to(pg, f'[data-block-id="{bid}"]', 130)
    assert pg.evaluate("scrollY") > 1000
    base = counts(pg, doc)
    t0 = top_of(pg, bid)  # scrollY는 위쪽 nav 줄바꿈 변화를 브라우저가 보정하므로 블록 위치로 판정한다
    # T23(DEC-141): 스크롤로 안 C가 상단 바를 숨겼으면 미니 배지 1탭으로 복귀한 표시 상태에서 판정한다(복귀는 본문 위치를 바꾸지 않는다)
    show_chrome(pg)
    assert top_of(pg, bid) == t0
    for group, value in (("theme-group", "dark"), ("lang-group", "ko"), ("theme-group", "light"), ("lang-group", "en"), ("theme-group", "system")):
        show_chrome(pg)
        tb = tid(pg, MENU_TRIGGER[group]).bounding_box()  # T22: 트리거는 고정 머리글 안
        assert 0 <= tb["y"] and tb["y"] + tb["height"] <= HEADER_MAX
        btn = open_menu(pg, group).locator(f'[data-value="{value}"]')
        assert btn.is_visible()
        box = btn.bounding_box()
        assert 0 <= box["y"] and box["y"] + box["height"] <= SIZES[width]  # 열린 팝오버 버튼은 뷰포트 안
        btn.click()
        settle(pg, 150)
        assert top_of(pg, bid) == t0, (group, value, top_of(pg, bid), t0)  # 본문 블록 위치 변화 0px
    pick(pg, "theme-group", "dark")
    assert pg.evaluate("document.documentElement.dataset.theme") == "dark"
    pick(pg, "lang-group", "ko")
    assert pg.evaluate("document.documentElement.lang") == "ko"
    assert_user_unchanged(base, counts(pg, doc))  # parse·cache_hit·segment_request·open 증가 0

    # 원본 보기 -> 읽기로 돌아가기 : 착지 블록이 고정 영역 아래
    # T15: 문단 버튼 -> bid가 읽던 블록인 상태에서 그 쪽의 쪽 머리 버튼(화면 밖이라 dispatch)
    scroll_block_to(pg, f'[data-block-id="{bid}"]', 0)  # bid가 읽던 블록(뷰포트 상단)
    bpage = pg.evaluate("(id) => [...document.querySelectorAll('[data-testid=\"reader-body\"] [data-block-id]')].find(x => x.dataset.blockId === id).dataset.page", bid)
    pg.locator(f'[data-testid="reader-body"] section.page[data-page="{bpage}"] [data-entry-kind="page"]').dispatch_event("click")
    tid(pg, "original-canvas").wait_for(timeout=60_000)
    assert pg.evaluate("scrollY") == 0
    assert pg.evaluate("document.querySelector('[data-testid=original-canvas]').getBoundingClientRect().top") >= header_bottom(pg) - 1
    tid(pg, "back-to-reader").click()
    tid(pg, "reader-body").wait_for()
    settle(pg, 400)
    assert top_of(pg, bid) >= header_bottom(pg) - 1, (top_of(pg, bid), header_bottom(pg))

    # 북마크 이동
    bar_toggle(pg, bid)  # T16: 문단 선택 -> 막대 버튼(추가)
    pg.evaluate("window.scrollTo(0, 0)")
    open_sheet(pg, "bookmarks")  # T23: 목록 = 독 북마크 칸 → 시트
    scroll_block_to(pg, '[data-testid="bookmark-panel"]', 300)
    tid(pg, "bookmark-go").click()
    settle(pg, 500)
    assert top_of(pg, bid) >= header_bottom(pg) - 1, ("bookmark", top_of(pg, bid), header_bottom(pg))

    # 구간 이동(6–10쪽 칸 선택 -> 이동). T23: 구간 시트의 [6–10] 칩 1회
    pg.evaluate("window.scrollTo(0, 0)")
    move_segment(pg, 6)
    settle(pg, 500)
    page6 = pg.evaluate("document.querySelector('[data-testid=reader-body] section.page[data-page=\"6\"]').getBoundingClientRect().top")
    assert page6 >= header_bottom(pg) - 1, ("segment", page6, header_bottom(pg))

    # (5) 화면 이동: T23(DEC-140)에서 읽기 화면의 세그먼트 트랙은 읽기 바(← 문서 열기)·하단 독(원본)으로 대체된다.
    # 스크롤하면 안 C로 밖으로 숨고, 미니 배지 1탭으로 다시 접근 가능 → 원본으로 갔다가 원본 화면의 이동 수단으로 읽기에 돌아온다
    # (T24, DEC-140 (b): 원본 화면의 세그먼트 트랙은 상단 1줄의 `읽기로 돌아가기`로 대체)
    assert pg.locator(".nav").count() == 0
    pg.evaluate("window.scrollTo(0, 0)")  # 맨 위(표시)에서
    settle(pg)
    pg.evaluate("window.scrollTo(0, 1500)")  # 아래로 스크롤
    settle(pg)
    assert chrome_state(pg) == "hidden"
    assert pg.evaluate("document.querySelector('[data-testid=reader-dock]').getBoundingClientRect().top") >= SIZES[width] - 0.5
    show_chrome(pg)
    for t in ("reader-back", "dock-original"):
        nb = tid(pg, t).bounding_box()
        assert nb and nb["y"] >= 0 and nb["y"] + nb["height"] <= SIZES[width], (t, nb)
    tid(pg, "dock-original").click()
    tid(pg, "original-view").wait_for()
    assert pg.locator(".nav").count() == 0
    nb = tid(pg, "back-to-reader").bounding_box()
    assert nb and nb["y"] >= 0 and nb["y"] + nb["height"] <= SIZES[width]
    tid(pg, "back-to-reader").click()
    tid(pg, "screen-reader").wait_for()
    assert counts(pg, doc)["open"] == base["open"]
    assert pg.page_errors == []
    pg.context.close()
