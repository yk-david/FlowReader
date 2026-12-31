"""DR-03 몰입형 셸 e2e. T22 부분(1단계: 52px 머리글 팝오버·문서 열기). 실제 서버 + 시스템 Chrome (R).

T22 판정 대상(docs/tasks/T22.md): K1 토큰(브라우저 계산값), K2 머리글, K3 팝오버, K4 테마·언어 전환 시 위치·로그 불변,
K5 문서 열기(세그먼트·주 버튼·칩·보관 안내), K6 드래그&드롭 처리기 없음, K8 대비, K9 가로 넘침, K12 스크린샷.
매개변수: 390x844·360x800 x 라이트·다크 x ko·en. 증거는 docs/evidence/T22/ (Git 제외).
T23·T24가 같은 파일에 이어 쓴다.
C-09: 서버는 세션당 1회 기동이라 로그는 시작 스냅샷과의 차이로 단언한다.
"""
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from conftest import MENU_TRIGGER, close_menu, open_menu, set_lang, set_theme
from test_t14_design import CONTRAST_JS, counts, find_target, scroll_block_to, settle, top_of
from prefetch_rules import assert_prefetch_at_most_next, assert_user_unchanged, converted, is_prefetch_request, log_counts, user_delta, user_events, watch_prefetch

URL = "http://127.0.0.1:5173/"
ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "docs" / "evidence" / "T22"
SIZES = {390: 844, 360: 800}
ENVS = [("light", "ko"), ("dark", "ko"), ("light", "en"), ("dark", "en")]
CHIPS = {"ko": ("PDF 전용 · 최대 30MB", "5쪽씩 빠른 변환"), "en": ("PDF only · up to 30 MB", "Fast 5-page chunks")}
TRIGGERS = {"ko": ("화면 모드", "언어"), "en": ("Appearance", "Language")}
NOTICE = {
    "ko": "올린 PDF와 변환 결과는 읽는 동안에만 서버에 임시로 보관됩니다. 마지막으로 사용한 뒤 30분이 지나거나 서버가 쉬는 상태가 되면 삭제됩니다.",
    "en": "Uploaded PDFs and converted text are kept on the server only while you read. They are deleted 30 minutes after last use, or when the server goes to sleep.",
}
# K1: docs/tasks/T22.md 토큰 표(라이트, 다크)
TOKENS = {
    "--muted": ("#555c65", "#a0a6ae"),
    "--border-strong": ("#767d87", "#6e747d"),
    "--sel-bg": ("#eaf1fb", "#1d2c42"),
    "--panel": ("#eceef2", "#23262b"),
    "--top-h": ("52px", "52px"),
    "--accent-ink": ("#1d4885", "#a8c7f5"),
    "--glass": ("rgba(255, 255, 255, 0.94)", "rgba(28, 30, 33, 0.94)"),
    "--shadow-sm": ("0 2px 8px rgba(20, 22, 26, 0.08)", "0 2px 10px rgba(0, 0, 0, 0.4)"),
    "--shadow-lg": ("0 8px 24px rgba(20, 22, 26, 0.14)", "0 8px 28px rgba(0, 0, 0, 0.55)"),
}
# T23(DEC-140)에서 넣은 토큰. T22 시점에는 비어 있어야 했으나(NOT_YET) T23부터는 이 값이어야 한다(같은 의미: 토큰 반영 시점 계약)
T23_TOKENS = {
    # T29(DR-04 §3, DEC-095 같은 의미 수정): --pill-glass는 DR-04 값으로 낮아지고, 이전 T23 값은 토스트용 --toast-glass로 그대로 남는다(DEC-198)
    "--pill-glass": ("rgba(27, 29, 33, 0.72)", "rgba(38, 41, 45, 0.85)"),
    "--toast-glass": ("rgba(27, 29, 33, 0.82)", "rgba(38, 41, 45, 0.92)"),
    "--pill-fg": ("#ffffff", "#e6e7e9"),
    "--dock-h": ("54px", "54px"),
}
NOT_YET = tuple(T23_TOKENS)
CONTRAST = {}


@pytest.fixture(scope="module", autouse=True)
def _evidence():
    EVID.mkdir(parents=True, exist_ok=True)
    CONTRAST.clear()
    yield
    if CONTRAST:
        out = {"method": "WCAG 2.x relative luminance over composited background (CONTRAST_JS of T14; --glass alpha composited); text 4.5, non-text 3",
               "results": dict(sorted(CONTRAST.items()))}
        (EVID / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture()
def browser(servers):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


def new_page(browser, width, theme, lang):
    ctx = browser.new_context(viewport={"width": width, "height": SIZES[width]}, color_scheme=theme)
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.page_errors = errors
    pg.goto(URL)
    pg.get_by_test_id("app-root").wait_for()
    set_theme(pg, theme)
    if lang != "ko":
        set_lang(pg, lang)
    assert pg.evaluate("document.documentElement.dataset.theme") == theme
    assert pg.evaluate("document.documentElement.lang") == lang
    return pg


def shot(pg, theme, lang, width, name):
    pg.screenshot(path=str(EVID / f"{name}-{theme}-{lang}-{width}.png"))


def rect(pg, sel):
    return pg.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, top: r.top, bottom: r.bottom, left: r.left, right: r.right }; }", sel)


def hits(a, b):
    return min(a["right"], b["right"]) - max(a["left"], b["left"]) > 0.5 and min(a["bottom"], b["bottom"]) - max(a["top"], b["top"]) > 0.5


def no_overflow(pg):
    de = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth, document.body.scrollWidth]")
    assert de[0] <= de[1] and de[2] <= de[1], de


HEADER_JS = """() => {
    const top = document.querySelector('.app-top').getBoundingClientRect();
    const h1 = document.querySelector('.app-top h1').getBoundingClientRect();
    const out = { h: top.height, top: top.top, h1: { top: h1.top, mid: h1.top + h1.height / 2, right: h1.right }, triggers: [] };
    for (const id of ['theme-menu-trigger', 'lang-menu-trigger']) {
        const b = document.querySelector(`[data-testid="${id}"]`), r = b.getBoundingClientRect(), s = b.querySelector('span');
        const lh = parseFloat(getComputedStyle(s).lineHeight) || parseFloat(getComputedStyle(s).fontSize) * 1.3;
        const rg = document.createRange(); rg.selectNodeContents(s);
        const lines = new Set([...rg.getClientRects()].map(q => Math.round(q.top))).size;
        out.triggers.push({ id, w: r.width, h: r.height, top: r.top, mid: r.top + r.height / 2, left: r.left, right: r.right, lines, text: b.textContent, sh: s.getBoundingClientRect().height, lh });
    }
    out.badRoles = document.querySelectorAll('[role="menu"], [role="menuitem"], [aria-haspopup]').length;
    out.vw = document.documentElement.clientWidth;
    return out;
}"""


def check_header(pg, lang, scene):
    hd = pg.evaluate(HEADER_JS)
    assert hd["top"] == 0 and hd["h"] <= 52, (scene, hd)
    assert hd["badRoles"] == 0
    for t, want in zip(hd["triggers"], TRIGGERS[lang]):
        assert t["text"] == want, (scene, t)
        assert t["w"] >= 44 and t["h"] >= 44, (scene, t)
        assert t["lines"] == 1, (scene, t)  # 트리거 글자 한 줄
        assert abs(t["mid"] - hd["h1"]["mid"]) <= 2, (scene, t, hd["h1"])  # 브랜드와 한 줄(세로 중심 차 <= 2px)
        assert abs(t["top"] - hd["triggers"][0]["top"]) <= 2
        assert t["right"] <= hd["vw"] + 0.5 and t["left"] >= hd["h1"]["right"] - 0.5, (scene, t)
    return hd


POP_JS = """(group) => {
    const g = document.querySelector(`[data-testid="${group}"]`), pop = g.closest('[popover]'), r = pop.getBoundingClientRect();
    const root = getComputedStyle(document.documentElement);
    return { open: pop.matches(':popover-open'), rect: { top: r.top, left: r.left, right: r.right, bottom: r.bottom }, vw: document.documentElement.clientWidth, vh: document.documentElement.clientHeight,
             items: [...g.querySelectorAll('button[data-value]')].map(b => { const c = b.querySelector('svg'); const cr = c ? c.getBoundingClientRect() : null;
                 return { v: b.dataset.value, pressed: b.getAttribute('aria-pressed'), bg: getComputedStyle(b).backgroundColor, color: getComputedStyle(b).color, weight: getComputedStyle(b).fontWeight,
                          check: !!(c && cr.width > 0 && cr.height > 0 && c.getAttribute('aria-hidden') === 'true') }; }),
             selBg: root.getPropertyValue('--sel-bg').trim() };
}"""


def hex_to_rgb(h):
    h = h.lstrip("#")
    return f"rgb({int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)})"


def check_popover(pg, group, current, scene):
    p = pg.evaluate(POP_JS, group)
    assert p["open"], (scene, group)
    r = p["rect"]
    assert r["top"] >= 0 and r["left"] >= 0 and r["right"] <= p["vw"] + 0.5 and r["bottom"] <= p["vh"] + 0.5, (scene, group, r)  # 잘림 0
    assert r["top"] >= 52 - 0.5, (scene, group, r)  # 머리글 아래
    for it in p["items"]:
        if it["v"] == current:
            assert it["pressed"] == "true" and it["check"], (scene, it)
            assert it["bg"] == hex_to_rgb(p["selBg"]), (scene, it, p["selBg"])
            assert int(it["weight"]) >= 600
        else:
            assert it["pressed"] == "false" and not it["check"], (scene, it)
    return p


# K5 재작업 2(PO 디자인 검토 4): 세그먼트 3칸 라벨은 한 줄. 접근성 이름 = 보이는 라벨(WCAG 2.5.3, aria-label 없음).
NAV_LABELS = {"ko": ("문서 열기", "한 열 읽기", "원본 보기"), "en": ("Open", "1-column", "Original")}
NAV_LINES_JS = """() => [...document.querySelectorAll('.nav button')].map(b => {
  const r = document.createRange(); r.selectNodeContents(b);
  const tops = new Set([...r.getClientRects()].filter(x => x.width > 0).map(x => Math.round(x.top)));
  const br = b.getBoundingClientRect(); const tr = r.getBoundingClientRect();
  return { s: b.dataset.screen, text: b.innerText, aria: b.getAttribute('aria-label'), lines: tops.size,
           sw: b.scrollWidth, cw: b.clientWidth, sh: b.scrollHeight, ch: b.clientHeight,
           inside: tr.left >= br.left - 0.5 && tr.right <= br.right + 0.5 && tr.top >= br.top - 0.5 && tr.bottom <= br.bottom + 0.5,
           to: getComputedStyle(b).textOverflow, w: br.width, h: br.height };
})"""


def check_nav_one_line(pg, lang, ctx):
    nav = pg.evaluate(NAV_LINES_JS)
    assert [n["s"] for n in nav] == ["open", "reader", "original"], (ctx, nav)
    assert tuple(n["text"] for n in nav) == NAV_LABELS[lang], (ctx, nav)  # 말줄임·생략 없이 전체 라벨
    for n in nav:
        assert n["lines"] == 1, (ctx, n)  # 줄바꿈 0
        assert n["sw"] <= n["cw"] and n["sh"] <= n["ch"] and n["inside"], (ctx, n)  # 잘림 0
        assert n["to"] != "ellipsis", (ctx, n)
        assert n["h"] >= 44, (ctx, n)
        assert n["aria"] is None, (ctx, n)  # 접근성 이름 = 보이는 라벨
    assert max(n["w"] for n in nav) - min(n["w"] for n in nav) <= 1, (ctx, nav)
    for name in NAV_LABELS[lang]:
        assert pg.get_by_role("button", name=name, exact=True).count() == 1, (ctx, name)
    return nav


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_dr03_t22_k1_k2_k3_k5_k8_k9_k12_real_header_popover_open_screen(browser, theme, lang, width):
    pg = new_page(browser, width, theme, lang)
    settle(pg)

    # K1: 브라우저 계산 토큰
    idx = 0 if theme == "light" else 1
    got = pg.evaluate("(names) => Object.fromEntries(names.map(n => [n, getComputedStyle(document.documentElement).getPropertyValue(n).trim()]))", list(TOKENS) + list(NOT_YET))
    for k, v in TOKENS.items():
        assert got[k].lower() == v[idx], (k, got[k], v[idx])
    for k in NOT_YET:  # T23: 이제 정의되어 있다(값은 T23_TOKENS)
        assert got[k].lower() == T23_TOKENS[k][idx], (k, got[k])

    # K2: 세 화면 머리글
    check_header(pg, lang, "open")
    no_overflow(pg)
    check_nav_one_line(pg, lang, (theme, lang, width, "open"))
    for s in ("reader", "original"):
        pg.locator(f'.nav button[data-screen="{s}"]').click()
        pg.get_by_test_id(f"screen-{s}").wait_for()
        settle(pg, 150)
        check_header(pg, lang, s)
        no_overflow(pg)
        check_nav_one_line(pg, lang, (theme, lang, width, s))
        shot(pg, theme, lang, width, f"screen-{s}")
    pg.locator('.nav button[data-screen="open"]').click()
    pg.get_by_test_id("screen-open").wait_for()
    pg.evaluate("window.scrollTo(0, 0)")
    settle(pg, 150)

    # K5: 세그먼트 트랙 3칸 같은 폭, data-screen·aria-current
    nav = pg.evaluate("[...document.querySelectorAll('.nav button')].map(b => ({ s: b.dataset.screen, cur: b.getAttribute('aria-current'), w: b.getBoundingClientRect().width, h: b.getBoundingClientRect().height }))")
    assert [n["s"] for n in nav] == ["open", "reader", "original"]
    assert [n["cur"] for n in nav] == ["page", None, None]
    assert max(n["w"] for n in nav) - min(n["w"] for n in nav) <= 1, nav
    assert all(n["h"] >= 44 for n in nav), nav
    # 주 버튼·칩·보관 안내
    cta = rect(pg, '[data-testid="choose-file"]')
    assert cta["h"] >= 52, cta
    chips = [pg.get_by_test_id("open-chip-limit").inner_text(), pg.get_by_test_id("open-chip-chunk").inner_text()]
    assert tuple(chips) == CHIPS[lang]
    notice = pg.get_by_test_id("open-retention-notice")
    assert notice.inner_text() == NOTICE[lang]
    assert notice.get_attribute("role") is None and notice.get_attribute("aria-live") is None
    assert pg.evaluate("document.querySelector('[data-testid=open-retention-notice]').closest('.open-notice-box') !== null")
    assert pg.evaluate("document.querySelectorAll('[role=status]').length") == 1
    parts = [rect(pg, s) for s in ('[data-testid="open-chip-limit"]', '[data-testid="open-chip-chunk"]', '[data-testid="open-retention-notice"]', '[data-testid="choose-file"]')]
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            assert not hits(parts[i], parts[j]), (i, j, parts)
    # 열기 카드 수직 균형: 카드는 머리글 아래, 주 버튼은 뷰포트 안
    assert cta["bottom"] <= SIZES[width] and cta["top"] >= 52
    no_overflow(pg)
    shot(pg, theme, lang, width, "screen-open")

    # K3: 팝오버 열고(트리거) 닫기(ESC·바깥 클릭·트리거 재클릭)
    cur = {"theme-group": theme, "lang-group": lang}
    bucket = []
    for group in ("theme-group", "lang-group"):
        trig = pg.get_by_test_id(MENU_TRIGGER[group])
        trig.click()
        pg.get_by_test_id(group).wait_for(state="visible")
        assert pg.get_by_test_id(group).locator("[data-value]").count() == (3 if group == "theme-group" else 2)
        check_popover(pg, group, cur[group], f"{group} open")
        check_header(pg, lang, f"{group} open")
        no_overflow(pg)
        shot(pg, theme, lang, width, f"popover-{group.split('-')[0]}")
        if width == 390:  # K8: 팝오버 열림 대비
            sel = f'[data-testid="{group}"]'
            bucket += [dict(scene=f"popover-{group}", **r) for r in pg.evaluate(CONTRAST_JS, [
                {"name": "menu selected text", "sel": f'{sel} button[aria-pressed="true"]', "kind": "text"},
                {"name": "menu unselected text", "sel": f'{sel} button[aria-pressed="false"]', "kind": "text"},
                {"name": "menu selected border", "sel": f'{sel} button[aria-pressed="true"]', "kind": "border"},
                {"name": "menu unselected border", "sel": f'{sel} button[aria-pressed="false"]', "kind": "border"},
                {"name": "menu check icon", "sel": f'{sel} button[aria-pressed="true"] svg', "kind": "icon"},
                {"name": "popover border", "sel": f'#{group.split("-")[0]}-menu', "kind": "border"},
            ])]
        pg.keyboard.press("Escape")
        pg.get_by_test_id(group).wait_for(state="hidden")
        trig.click()
        pg.get_by_test_id(group).wait_for(state="visible")
        pg.mouse.click(width // 2, SIZES[width] - 6)  # 바깥 클릭
        pg.get_by_test_id(group).wait_for(state="hidden")
        trig.click()
        pg.get_by_test_id(group).wait_for(state="visible")
        trig.click()  # 트리거 재클릭
        pg.get_by_test_id(group).wait_for(state="hidden")

    # K8: 열기 화면 대비(390px, 테마별. 언어 무관이지만 4환경 모두 기록)
    if width == 390:
        items = [
            ("brand h1", ".app-top h1", "text"),
            ("theme trigger text", '[data-testid="theme-menu-trigger"]', "text"),
            ("lang trigger text", '[data-testid="lang-menu-trigger"]', "text"),
            ("trigger border", '[data-testid="theme-menu-trigger"]', "border"),
            ("trigger chevron", '[data-testid="theme-menu-trigger"] svg', "icon"),
            ("nav current", ".nav button[aria-current='page']", "text"),
            ("nav other", ".nav button:not([aria-current])", "text"),
            ("nav current border", ".nav button[aria-current='page']", "border"),
            ("screen title h2", "main > h2", "text"),
            ("open headline", ".open-headline", "text"),
            ("open desc", ".open-desc", "text"),
            ("primary choose-file", '[data-testid="choose-file"]', "text"),
            ("primary choose-file fill", '[data-testid="choose-file"]', "fill"),
            ("chip text", '[data-testid="open-chip-limit"]', "text"),
            # T30(DR-05 §4, DEC-205 (a), DEC-095 같은 의미): 칩은 테두리 없는 비대화형 정보 배지가 되어 "chip border 3:1"은
            # currentColor로 헛통과한다. 같은 칩의 "네 변 border-width 0(아래 단언) + 글자 4.5:1"로 대체한다(삭제 아님).
            ("chip border -> chip text (DR-05 border 0)", '[data-testid="open-chip-limit"]', "text"),
            ("retention notice", '[data-testid="open-retention-notice"]', "text"),
        ]
        bw = pg.evaluate("[...document.querySelectorAll('.open-chips .chip')].map(c => { const cs = getComputedStyle(c); return [cs.borderTopWidth, cs.borderRightWidth, cs.borderBottomWidth, cs.borderLeftWidth]; })")
        assert len(bw) == 2 and all(w == ["0px"] * 4 for w in bw), bw  # T30: chip border 항목의 대체 단언
        bucket += [dict(scene="open", **r) for r in pg.evaluate(CONTRAST_JS, [{"name": n, "sel": s, "kind": k} for n, s, k in items])]
        pg.keyboard.press("Tab")
        pg.evaluate("document.querySelector('[data-testid=theme-menu-trigger]').focus()")
        bucket += [dict(scene="open", **r) for r in pg.evaluate(CONTRAST_JS, [{"name": "focus ring on trigger", "sel": '[data-testid="theme-menu-trigger"]', "kind": "outline"}])]
        pg.evaluate("document.activeElement.blur()")
        CONTRAST[f"{theme}/{lang}"] = bucket
        assert [r["name"] for r in bucket if r.get("missing")] == []
        bad = [r for r in bucket if r.get("pass") is False]
        assert bad == [], bad[:6]
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
def test_dr03_t22_k5_real_error_keeps_notice_and_recovers(browser, width):
    pg = new_page(browser, width, "light", "ko")
    pg.set_input_files('[data-testid="file-input"]', str(ROOT / "samples" / "invalid" / "not-a-pdf.pdf"))
    pg.get_by_test_id("open-error").wait_for()
    assert pg.get_by_test_id("open-retention-notice").inner_text() == NOTICE["ko"]
    assert pg.get_by_test_id("choose-file").inner_text().strip() == "다른 파일 선택"
    parts = [rect(pg, s) for s in ('[data-testid="open-chip-limit"]', '[data-testid="open-chip-chunk"]', '[data-testid="open-retention-notice"]', '[data-testid="choose-file"]', '[data-testid="open-error"]')]
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            assert not hits(parts[i], parts[j]), (i, j, parts)
    check_header(pg, "ko", "open-error")
    no_overflow(pg)
    shot(pg, "light", "ko", width, "screen-open-error")
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------
def test_dr03_t22_k4_real_theme_lang_via_popover_keeps_block_position_and_log(browser, tmp_path):
    """4쪽 읽는 중 팝오버로 테마·언어 전환: 같은 블록 위치 변화 <= 2px, 본문 글자 불변, parse·cache_hit·segment_request·open 증가 0.

    C-09: 이 파일은 test_open_read.py보다 먼저 돌므로 같은 샘플(같은 documentId)을 열면 그 테스트의 절대 개수 단언을 깬다.
    그래서 샘플 바이트 뒤에 PDF 주석 한 줄을 붙인 사본(쪽·본문 동일, documentId만 다름)을 쓴다.
    """
    src = ROOT / "samples" / "sample-11p.pdf"
    copy = tmp_path / "sample-11p.pdf"
    copy.write_bytes(src.read_bytes() + b"\n% t22-dr03 copy\n")
    pg = new_page(browser, 390, "light", "ko")
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        pg.set_input_files('[data-testid="file-input"]', str(copy))
    doc = up.value.json()["documentId"]
    pg.get_by_test_id("screen-reader").wait_for(timeout=240_000)  # SLOW: 사본의 첫 구간 실제 변환
    pg.locator('[data-testid="reader-body"] p[data-kind="paragraph"]').first.wait_for(timeout=240_000)
    bid = find_target(pg)
    scroll_block_to(pg, f'[data-block-id="{bid}"]', 130)
    assert pg.evaluate("(id) => [...document.querySelectorAll('[data-testid=\"reader-body\"] [data-block-id]')].find(x => x.dataset.blockId === id).dataset.page", bid) == "4"  # 4쪽 읽는 중
    pages0 = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] section.page')].map(e => e.dataset.page).join(',')")
    base = counts(pg, doc)
    text0 = pg.evaluate("document.querySelector('[data-testid=reader-body]').innerText")
    t0 = top_of(pg, bid)
    for fn, v in ((set_theme, "dark"), (set_lang, "en"), (set_theme, "light"), (set_lang, "ko"), (set_theme, "system")):
        fn(pg, v)
        settle(pg, 150)
        assert abs(top_of(pg, bid) - t0) <= 2, (v, top_of(pg, bid), t0)
        # 고른 뒤 팝오버가 닫히고 초점이 트리거로 돌아온다(D-1)
        assert pg.evaluate("document.activeElement && document.activeElement.dataset.testid") in ("theme-menu-trigger", "lang-menu-trigger")
    assert pg.evaluate("document.querySelector('[data-testid=reader-body]').innerText") == text0
    assert pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] section.page')].map(e => e.dataset.page).join(',')") == pages0  # 준비 구간 유지
    assert_user_unchanged(base, counts(pg, doc))
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------
def test_dr03_t22_k6_static_no_drag_and_drop_handlers():
    """K6: frontend/src에 dragover·drop 처리기 0 (DEC-137)."""
    pat = re.compile(r"onDragOver|onDrop|['\"]dragover['\"]|['\"]drop['\"]")
    hits_ = []
    for p in (ROOT / "frontend" / "src").rglob("*"):
        if p.suffix in (".ts", ".tsx") and p.is_file():
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if pat.search(line):
                    hits_.append(f"{p.relative_to(ROOT)}:{i}")
    assert hits_ == []


# ================================================================================================
# T23 (DR-03 2단계): 안 C 몰입형 읽기·하단 독·바텀시트·토스트·본문 리듬. docs/tasks/T23.md K1~K14·K19.
# 실제 서버 + 시스템 Chrome (R). 증거는 docs/evidence/T23/ (Git 제외).
# C-09: 이 파일은 test_open_read.py보다 먼저 돌기 때문에 원본 샘플 대신 T22 K4와 같은 바이트의 사본(쪽·본문 동일, documentId만 다름)을 연다.
#        같은 사본이므로 첫 구간 변환은 세션에서 한 번뿐이고 나머지는 서버 캐시 적중이다. 로그는 시작 스냅샷과의 차이로 단언한다.
from conftest import (  # noqa: E402
    chrome_state, clear_selection, close_sheet, open_sheet, select_paragraph, settle_frames, show_chrome,
)
from test_t14_design import BODY_MIN, LAYOUT_JS  # noqa: E402

EVID23 = ROOT / "docs" / "evidence" / "T23"
COPY_SUFFIX = b"\n% t22-dr03 copy\n"  # T22 K4 사본과 같은 바이트(같은 documentId)
CONTRAST23 = {}
MEASURE23 = {}
DOCK_SLOTS = ("dock-segments", "bookmark-toggle", "dock-original", "reading-settings-toggle")
SHEETS = {"segments": ("dock-segments", {"ko": "구간 이동", "en": "Go to segment"}),
          "bookmarks": ("bookmark-toggle", {"ko": "북마크", "en": "Bookmarks"}),
          "settings": ("reading-settings-toggle", {"ko": "읽기 설정", "en": "Reading settings"})}
GUIDE = {"ko": "본문 문단의 글자를 선택하면 하단 막대에서 북마크를 추가할 수 있어요.", "en": "Select any paragraph text to add a bookmark from the bottom bar."}
BADGE = {"ko": "북마크됨", "en": "Bookmarked"}
LABELS = {"ko": ["글꼴", "글자 크기", "줄 간격"], "en": ["Font", "Text size", "Line spacing"]}


@pytest.fixture(scope="module", autouse=True)
def _evidence23():
    EVID23.mkdir(parents=True, exist_ok=True)
    CONTRAST23.clear()
    MEASURE23.clear()
    yield
    if CONTRAST23:
        out = {"method": "WCAG 2.x relative luminance; background = alpha-composited ancestor backgrounds over the page background (CONTRAST_JS of T14). "
                         "--glass/--pill-glass are composited over the page background (--bg), not over the text that may scroll beneath. text 4.5, non-text 3",
               "results": dict(sorted(CONTRAST23.items()))}
        (EVID23 / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if MEASURE23:
        (EVID23 / "measure.json").write_text(json.dumps(dict(sorted(MEASURE23.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture(scope="module")
def copy_pdf(tmp_path_factory):
    p = tmp_path_factory.mktemp("t23") / "sample-11p.pdf"
    p.write_bytes((ROOT / "samples" / "sample-11p.pdf").read_bytes() + COPY_SUFFIX)
    return p


def open23(pg, pdf):
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        pg.set_input_files('[data-testid="file-input"]', str(pdf))
    pg.get_by_test_id("screen-reader").wait_for(timeout=240_000)  # SLOW: 사본 첫 구간(세션 첫 회만 실제 변환)
    pg.locator('[data-testid="reader-body"] p[data-kind="paragraph"]').first.wait_for(timeout=240_000)
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.chrome === 'shown'")
    return up.value.json()["documentId"]


def shot23(pg, theme, lang, width, name):
    pg.screenshot(path=str(EVID23 / f"{name}-{theme}-{lang}-{width}.png"))


def wait_toast_gone(pg):
    pg.get_by_test_id("toast").wait_for(state="detached", timeout=10_000)


def chrome_geometry(pg):
    return pg.evaluate("""() => { const t = document.querySelector('.app-top').getBoundingClientRect(), d = document.querySelector('[data-testid=reader-dock]');
        const dr = d ? d.getBoundingClientRect() : null;
        return { topBottom: t.bottom, topTop: t.top, topH: t.height, dockTop: dr ? dr.top : null, dockBottom: dr ? dr.bottom : null, vh: innerHeight,
                 state: document.querySelector('[data-testid=app-root]').dataset.chrome }; }""")


def wait_hidden_geometry(pg):
    """숨김 상태 + 전환 끝: 상단 바 rect가 뷰포트 위 밖, 독 rect가 뷰포트 아래 밖."""
    pg.wait_for_function("""() => { const a = document.querySelector('[data-testid=app-root]'); if (a.dataset.chrome !== 'hidden') return false;
        const t = document.querySelector('.app-top').getBoundingClientRect(), d = document.querySelector('[data-testid=reader-dock]').getBoundingClientRect();
        return t.bottom <= 0 && d.top >= innerHeight; }""")


def wait_shown_geometry(pg):
    pg.wait_for_function("""() => { const a = document.querySelector('[data-testid=app-root]'); if (a.dataset.chrome !== 'shown') return false;
        const t = document.querySelector('.app-top').getBoundingClientRect(), d = document.querySelector('[data-testid=reader-dock]');
        return Math.abs(t.top) < 0.5 && (!d || d.getBoundingClientRect().bottom <= innerHeight - 11.5); }""")


def wheel(pg, dy):
    """사용자 휠 스크롤 dy(px). 스크롤이 끝날 때(scrollY가 dy만큼 바뀜, 경계에서 clamp)까지 기다린다."""
    y0 = pg.evaluate("scrollY")
    pg.mouse.wheel(0, dy)
    pg.wait_for_function("([y0, dy]) => { const max = document.documentElement.scrollHeight - innerHeight; const want = Math.min(Math.max(y0 + dy, 0), max); return Math.abs(scrollY - want) < 1; }", arg=[y0, dy])
    settle_frames(pg, 3)


BAR_HITS_JS = """(sel) => { const t = document.querySelector(sel).getBoundingClientRect();
    return [...document.querySelectorAll('[data-testid=reader-pane] button')].filter(b => b.getClientRects().length).map(b => ({ b, r: b.getBoundingClientRect() }))
        .filter(({ r }) => Math.min(r.right, t.right) - Math.max(r.left, t.left) > 1 && Math.min(r.bottom, t.bottom) - Math.max(r.top, t.top) > 1)
        .map(({ b }) => b.dataset.testid || b.textContent.trim().slice(0, 16)); }"""


VISIBLE_FIXED_JS = """() => [...document.querySelectorAll('body *')].filter(e => {
        const cs = getComputedStyle(e); if (cs.position !== 'fixed' || cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) === 0) return false;
        const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.bottom > 0.5 && r.top < innerHeight - 0.5 && r.right > 0.5 && r.left < innerWidth - 0.5;
    }).map(e => e.dataset.testid || e.className)"""


def fixed_rect(pg, tid_):
    return pg.evaluate("(t) => { const r = document.querySelector(`[data-testid=\"${t}\"]`).getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, x: r.x, y: r.y, w: r.width, h: r.height }; }", tid_)


def counts23(pg, doc):
    ev = pg.request.get(f"http://127.0.0.1:5173/api/documents/{doc}/log").json()["events"]
    return log_counts(ev), ev  # T54: 사용자 요청 수 + 미리 준비로 변환한 창


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_dr03_t23_k1_k3_k4_k5_k6_k10_k12_k14_k19_real_immersive_chrome_dock_sheets_toast(browser, copy_pdf, theme, lang, width):
    pg = new_page(browser, width, theme, lang)
    doc = open23(pg, copy_pdf)
    vh = SIZES[width]
    idx = 0 if theme == "light" else 1
    meas = {}
    bucket = []

    # K1: 새 토큰 3개(계산값)
    got = pg.evaluate("(names) => Object.fromEntries(names.map(n => [n, getComputedStyle(document.documentElement).getPropertyValue(n).trim()]))", list(T23_TOKENS))
    for k, v in T23_TOKENS.items():
        assert got[k].lower() == v[idx], (k, got[k])

    # 표시 상태: 상단 바 52px, 독 4칸, 진행선. K5 크기, K12 넘침·본문 폭
    wait_toast_gone(pg)
    g = chrome_geometry(pg)
    assert g["state"] == "shown" and g["topTop"] == 0 and g["topH"] <= 52, g  # K13: 표시 상태 상단 바 높이 <= 52
    assert abs(g["dockBottom"] - (vh - 12)) <= 1.5, g
    for t in DOCK_SLOTS:
        r = fixed_rect(pg, t)
        assert r["w"] >= 44 and r["h"] >= 44, (t, r)
    assert pg.evaluate("document.querySelectorAll('[data-testid=reader-dock] button').length") == 4
    assert pg.get_by_test_id("read-progress").get_attribute("aria-hidden") == "true"
    pr = fixed_rect(pg, "read-progress")
    assert pr["top"] == 0 and abs(pr["h"] - 2.5) < 0.01, pr
    # 독 칸 글자는 잘리지 않는다(넘침 0)
    clip = pg.evaluate("[...document.querySelectorAll('.dock-slot span')].filter(s => s.scrollWidth > s.clientWidth + 0.5).map(s => s.textContent)")
    assert clip == [], clip
    no_overflow(pg)
    bw = pg.evaluate("document.querySelector('[data-testid=reader-body]').clientWidth")
    assert bw >= BODY_MIN[width], bw
    meas["readerBodyClientWidth"] = bw
    meas["topBarHeight"] = g["topH"]
    # K13: 표시 상태 상단 바와 본문 조작 버튼 교차 0(맨 위에서 본문은 바 아래 66px부터 시작)
    assert pg.evaluate(BAR_HITS_JS, ".app-top") == [], pg.evaluate(BAR_HITS_JS, ".app-top")
    shot23(pg, theme, lang, width, "shown")

    # K3: 휠 아래 >= 24px → 숨김, 위 40px → 유지, 위 75px 이상 → 복귀
    pg.evaluate("window.scrollTo(0, 700)")
    settle_frames(pg, 3)
    show_chrome(pg)
    wait_shown_geometry(pg)
    pg.mouse.move(width / 2, vh / 2)
    wheel(pg, 60)
    wait_hidden_geometry(pg)
    assert pg.get_by_test_id("dock-mini").is_visible()
    wheel(pg, -40)
    assert chrome_state(pg) == "hidden"
    wheel(pg, -80)
    wait_shown_geometry(pg)
    assert pg.get_by_test_id("dock-mini").count() == 0
    # 본문 빈 곳(왼쪽 여백) 클릭 → 토글
    wheel(pg, 60)
    wait_hidden_geometry(pg)
    pg.mouse.click(5, vh / 2)
    wait_shown_geometry(pg)
    pg.mouse.click(5, vh / 2)
    wait_hidden_geometry(pg)

    # K4: 숨김 상태에서 보이는 고정 요소는 진행선·미니 배지뿐, 면적 >= 99%
    wait_toast_gone(pg)
    vis = pg.evaluate(VISIBLE_FIXED_JS)
    assert sorted(set(vis)) == ["dock-mini", "read-progress"], vis
    ratio = (vh - pr["h"]) / vh
    assert ratio >= 0.99, ratio
    mini = fixed_rect(pg, "dock-mini")
    assert mini["w"] >= 44 and mini["h"] >= 44 and mini["right"] <= width + 0.5 and mini["bottom"] <= vh + 0.5, mini
    meas["hidden"] = {"visibleFixed": sorted(set(vis)), "areaRatio": round(ratio, 4), "miniBadge": mini}
    shot23(pg, theme, lang, width, "hidden")
    # 문단 선택 중 클릭 → 토글하지 않음(선택이 잠금이라 표시 상태)
    bid = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] p[data-kind=paragraph]')].find(p => { const r = p.getBoundingClientRect(); return r.top > 120 && r.bottom < innerHeight - 160; }).dataset.blockId")
    select_paragraph(pg, bid, center=False)
    wait_shown_geometry(pg)
    before = chrome_state(pg)
    p_rect = pg.evaluate("(id) => { const r = [...document.querySelectorAll('[data-block-id]')].find(x => x.dataset.blockId === id).getBoundingClientRect(); return [r.left + 20, r.top + 6]; }", bid)
    pg.mouse.click(p_rect[0], p_rect[1])  # 선택을 푸는 클릭: 토글 안 함
    pg.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")
    assert chrome_state(pg) == before == "shown"
    # 미니 배지 → 복귀 / 최상단 → 복귀 / 최하단 → 복귀
    wheel(pg, 60)
    wait_hidden_geometry(pg)
    pg.get_by_test_id("dock-mini").click()
    wait_shown_geometry(pg)
    wheel(pg, 60)
    wait_hidden_geometry(pg)
    pg.evaluate("window.scrollTo(0, 10)")
    wait_shown_geometry(pg)
    wheel(pg, 300)
    wait_hidden_geometry(pg)
    pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    wait_shown_geometry(pg)
    # K12: 최하단에서 마지막 블록과 독 교차 0
    last = pg.evaluate("""() => { const bs = [...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')]; const r = bs[bs.length - 1].getBoundingClientRect();
        const d = document.querySelector('[data-testid=reader-dock]').getBoundingClientRect(); return { lastBottom: r.bottom, dockTop: d.top }; }""")
    assert last["lastBottom"] <= last["dockTop"] + 0.5, last
    assert pg.evaluate(BAR_HITS_JS, '[data-testid="reader-dock"]') == []  # K13: 최하단에서 독과 본문 조작 버튼 교차 0
    meas["lastBlockVsDockAtBottom"] = last

    # K5: 독 칸 1회 클릭 → 시트, role·aria-modal·aria-label(선택 언어), 시트 안 버튼 >= 44, 시트 열림 중 숨김 잠금, ESC·백드롭·닫기 → 초점 복귀
    pg.evaluate("window.scrollTo(0, 600)")
    settle_frames(pg, 3)
    show_chrome(pg)
    wait_toast_gone(pg)
    closers = {"segments": "esc", "bookmarks": "backdrop", "settings": "close"}
    for kind, (slot, names) in SHEETS.items():
        pg.get_by_test_id(slot).click()
        sh = pg.get_by_test_id(f"sheet-{kind}")
        sh.wait_for(state="visible")
        assert pg.locator('[role="dialog"]').count() == 1
        assert sh.get_attribute("role") == "dialog" and sh.get_attribute("aria-modal") == "false" and sh.get_attribute("aria-label") == names[lang]
        assert pg.get_by_test_id(slot).get_attribute("aria-expanded") == "true"
        pg.wait_for_function("(t) => { const a = document.querySelector(`[data-testid=\"${t}\"]`).getAnimations(); return a.every(x => x.playState !== 'running'); }", arg=f"sheet-{kind}")
        small = pg.evaluate("(t) => [...document.querySelector(`[data-testid=\"${t}\"]`).querySelectorAll('button')].map(b => { const r = b.getBoundingClientRect(); return { t: b.dataset.testid || b.textContent.trim().slice(0, 10), w: r.width, h: r.height }; }).filter(r => r.w < 44 || r.h < 44)", f"sheet-{kind}")
        assert small == [], (kind, small)
        r = fixed_rect(pg, f"sheet-{kind}")
        assert r["h"] <= vh * 0.7 + 1 and r["bottom"] <= vh + 0.5, (kind, r)
        no_overflow(pg)
        shot23(pg, theme, lang, width, f"sheet-{kind}")
        if width == 390:
            items = [{"name": "sheet title", "sel": ".sheet-title", "kind": "text"}, {"name": "sheet close icon", "sel": '[data-testid="sheet-close"]', "kind": "icon"}]
            if kind == "segments":
                items += [{"name": "chip ready text", "sel": '[data-testid="segment-chip"][data-state="ready"] .seg-chip-range', "kind": "text"},
                          {"name": "chip ready state text", "sel": '[data-testid="segment-chip"][data-state="ready"] .seg-chip-state', "kind": "text"},
                          {"name": "chip ready border", "sel": '[data-testid="segment-chip"][data-state="ready"]', "kind": "border"},
                          {"name": "chip pending text", "sel": '[data-testid="segment-chip"][data-state="pending"] .seg-chip-range', "kind": "text"},
                          {"name": "chip pending state text", "sel": '[data-testid="segment-chip"][data-state="pending"] .seg-chip-state', "kind": "text"},
                          {"name": "chip pending border", "sel": '[data-testid="segment-chip"][data-state="pending"]', "kind": "border"},
                          {"name": "sheet next-segment text", "sel": '[data-testid="sheet-next-segment"]', "kind": "text"},
                          {"name": "sheet next-segment fill", "sel": '[data-testid="sheet-next-segment"]', "kind": "fill"}]
            elif kind == "bookmarks":
                items += [{"name": "bookmark guide text", "sel": '[data-testid="bookmark-guide"]', "kind": "text"},
                          {"name": "bookmark empty text", "sel": '[data-testid="bookmark-empty"]', "kind": "text"}]
            else:
                items += [{"name": "settings label", "sel": ".rs-label", "kind": "text"},
                          {"name": "settings button text", "sel": '[data-testid="size-reset"]', "kind": "text"},
                          {"name": "settings button border", "sel": '[data-testid="size-reset"]', "kind": "border"},
                          {"name": "reset-all text", "sel": '[data-testid="reading-reset-all"]', "kind": "text"},
                          {"name": "done text", "sel": '[data-testid="sheet-done"]', "kind": "text"},
                          {"name": "done fill", "sel": '[data-testid="sheet-done"]', "kind": "fill"}]
            bucket += [dict(scene=f"sheet-{kind}", **x) for x in pg.evaluate(CONTRAST_JS, items)]
        # 시트 열림 중 숨김 잠금: 휠로 아래 스크롤해도 표시
        pg.mouse.move(width / 2, 30)
        pg.mouse.wheel(0, 120)
        settle_frames(pg, 6)
        assert chrome_state(pg) == "shown", kind
        how = closers[kind]
        if how == "esc":
            pg.keyboard.press("Escape")
        elif how == "backdrop":
            pg.mouse.click(width / 2, 70)  # 시트 위쪽 백드롭
        else:
            pg.get_by_test_id("sheet-close").click()
        sh.wait_for(state="detached")
        assert pg.evaluate("document.activeElement && document.activeElement.dataset.testid") == slot, (kind, how)
        assert pg.get_by_test_id(slot).get_attribute("aria-expanded") == "false"
        pg.evaluate("document.activeElement.blur()")
    # 시트는 한 번에 하나
    pg.get_by_test_id("dock-segments").click()
    pg.get_by_test_id("sheet-segments").wait_for()
    pg.keyboard.press("Escape")
    pg.get_by_test_id("sheet-segments").wait_for(state="detached")

    # K6: 문단 선택 → 독 비표시·막대가 독 자리(하단 오차 <= 2px), 막대·독 rect 교차 0을 전환 전부터 관측(C-14)
    show_chrome(pg)
    wait_shown_geometry(pg)
    dock0 = fixed_rect(pg, "reader-dock")
    bid = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] p[data-kind=paragraph]')].find(p => { const r = p.getBoundingClientRect(); return r.top > 120 && r.bottom < innerHeight - 160; }).dataset.blockId")
    pg.evaluate("""() => { const log = []; const t0 = performance.now();
        const snap = () => { const d = document.querySelector('[data-testid=reader-dock]'), b = document.querySelector('[data-testid=bookmark-selection-bar]');
            let hit = false; if (d && b) { const x = d.getBoundingClientRect(), y = b.getBoundingClientRect(); hit = Math.min(x.right, y.right) - Math.max(x.left, y.left) > 0.5 && Math.min(x.bottom, y.bottom) - Math.max(x.top, y.top) > 0.5; }
            log.push({ t: +(performance.now() - t0).toFixed(1), dock: !!d, bar: !!b, hit }); };
        snap(); const mo = new MutationObserver(snap); mo.observe(document.body, { childList: true, subtree: true });
        let raf = 0; const loop = () => { snap(); raf = requestAnimationFrame(loop); }; raf = requestAnimationFrame(loop);
        window.__dockBarStop = () => { mo.disconnect(); cancelAnimationFrame(raf); snap(); return log; }; }""")
    select_paragraph(pg, bid, center=False)
    bar = fixed_rect(pg, "bookmark-selection-bar")
    assert pg.get_by_test_id("reader-dock").count() == 0
    assert pg.get_by_test_id("bookmark-selection-bar").get_attribute("data-position") == "bottom"
    assert abs(bar["bottom"] - dock0["bottom"]) <= 2, (bar, dock0)
    shot23(pg, theme, lang, width, "selection")
    if width == 390:
        bucket += [dict(scene="selection", **x) for x in pg.evaluate(CONTRAST_JS, [
            {"name": "selection bar border", "sel": '[data-testid="bookmark-selection-bar"]', "kind": "border"},
            {"name": "selection target text", "sel": '[data-testid="bookmark-selection-target"]', "kind": "text"},
            {"name": "selection action text", "sel": '[data-testid="bookmark-selection-action"]', "kind": "text"}])]
    # K10: 북마크 추가 → 토스트가 독 위에, 2400ms(±200) 뒤 사라짐, live-region 글자 유지, 알림 영역 수 = 기준점(1·1)
    pg.evaluate("""() => { window.__toast = []; const t0 = performance.now(); const mo = new MutationObserver(() => {
            const e = document.querySelector('[data-testid=toast]'); window.__toast.push({ t: performance.now() - t0, text: e ? e.textContent : null, state: e ? e.dataset.state : null }); });
        mo.observe(document.body, { childList: true, subtree: true, attributes: true, characterData: true, attributeFilter: ['data-state'] }); window.__toastStop = () => { mo.disconnect(); return window.__toast; }; }""")
    pg.get_by_test_id("bookmark-selection-action").click()
    pg.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")
    obs = pg.evaluate("window.__dockBarStop()")
    assert obs[0]["dock"] and not obs[0]["bar"], obs[:2]
    assert [o for o in obs if o["dock"] and o["bar"]] == [], [o for o in obs if o["dock"] and o["bar"]][:3]  # 동시 존재 0
    assert [o for o in obs if o["hit"]] == []
    toast = pg.get_by_test_id("toast")
    toast.wait_for(state="visible")
    want = pg.get_by_test_id("live-region").inner_text()
    assert toast.inner_text() == want and toast.get_attribute("aria-hidden") == "true" and toast.get_attribute("aria-live") is None
    assert re.search(r"(북마크를 추가했습니다|Bookmark added)", want), want
    tr = fixed_rect(pg, "toast")
    pg.wait_for_function("document.querySelector('[data-testid=reader-dock]') !== null")
    dr = fixed_rect(pg, "reader-dock")
    assert tr["bottom"] <= dr["top"] + 0.5, (tr, dr)  # 독 위
    assert pg.evaluate("document.querySelectorAll('[aria-live]').length") == 1 and pg.evaluate("document.querySelectorAll('[role=status]').length") == 1
    shot23(pg, theme, lang, width, "toast")
    if width == 390:
        bucket += [dict(scene="toast", **x) for x in pg.evaluate(CONTRAST_JS, [{"name": "toast text", "sel": '[data-testid="toast"]', "kind": "text"}])]
    toast.wait_for(state="detached", timeout=6000)
    tl = pg.evaluate("window.__toastStop()")
    shown_at = next(o["t"] for o in tl if o["text"] == want and o["state"] == "in")
    out_at = next(o["t"] for o in tl if o["state"] == "out" and o["t"] > shown_at)
    meas["toastVisibleMs"] = round(out_at - shown_at, 1)
    assert 2200 <= out_at - shown_at <= 2600, tl[-6:]
    assert pg.get_by_test_id("live-region").inner_text() == want  # 알림 영역 글자는 그대로

    # 북마크 배지·왼쪽 선, 쪽 헤더, 그림 칩(대비·스크린샷)
    if width == 390:
        pg.evaluate("(id) => [...document.querySelectorAll('[data-block-id]')].find(x => x.dataset.blockId === id).scrollIntoView({ block: 'center' })", bid)
        show_chrome(pg)
        bucket += [dict(scene="reader", **x) for x in pg.evaluate(CONTRAST_JS, [
            {"name": "reader bar back text", "sel": '[data-testid="reader-back"]', "kind": "text"},
            {"name": "reader bar back icon", "sel": '[data-testid="reader-back"] svg', "kind": "icon"},
            {"name": "reader bar theme trigger text", "sel": '[data-testid="theme-menu-trigger"]', "kind": "text"},
            {"name": "dock main text", "sel": '[data-testid="dock-segments"] .dock-main', "kind": "text"},
            {"name": "dock sub text", "sel": '[data-testid="dock-segments"] .dock-sub', "kind": "text"},
            {"name": "dock glyph text", "sel": '[data-testid="reading-settings-toggle"] .dock-glyph', "kind": "text"},
            {"name": "dock border", "sel": '[data-testid="reader-dock"]', "kind": "border"},
            {"name": "progress line", "sel": '[data-testid="read-progress"]', "kind": "fill"},
            {"name": "bookmark badge text", "sel": ".bm-badge", "kind": "text"},
            {"name": "bookmark badge icon", "sel": ".bm-badge svg", "kind": "icon"},
            {"name": "bookmark left rule", "sel": ".bm-mark", "kind": "border-left"},
            {"name": "page head mark text", "sel": ".page-head .page-mark", "kind": "text"},
            {"name": "page head original text", "sel": ".orig-btn[data-entry-kind='page']", "kind": "text"},
            {"name": "page head original icon", "sel": ".orig-btn[data-entry-kind='page'] svg", "kind": "icon"},
            {"name": "figure source chip text", "sel": ".orig-btn[data-entry-kind='figure']", "kind": "text"},
            {"name": "figure source chip border", "sel": ".orig-btn[data-entry-kind='figure']", "kind": "border"},
        ])]
        wheel(pg, 60)
        wait_hidden_geometry(pg)
        # T29(DEC-200, DEC-095 같은 의미 수정): 미니 배지 버튼은 투명 히트 영역이라 글자와 면을 가진 안쪽 칩을 잰다
        bucket += [dict(scene="hidden", **x) for x in pg.evaluate(CONTRAST_JS, [{"name": "mini badge text", "sel": '[data-testid="dock-mini"] .mini-menu-chip', "kind": "text"}])]
    mk = pg.locator(f'[data-testid="bookmark-mark"][data-for-block="{bid}"]')
    assert mk.inner_text() == BADGE[lang]
    assert pg.evaluate("(id) => { const p = [...document.querySelectorAll('p[data-block-id]')].find(x => x.dataset.blockId === id); const c = getComputedStyle(p); return [c.borderLeftWidth, c.borderLeftStyle, c.paddingLeft, getComputedStyle(p.previousElementSibling).float]; }", bid) == ["3px", "solid", "12px", "none"]
    assert pg.evaluate(LAYOUT_JS, BODY_MIN[width]) == []
    no_overflow(pg)
    shot23(pg, theme, lang, width, "bookmark")
    mk.click()  # 정리(해제)
    assert pg.page_errors == []
    MEASURE23[f"{theme}-{lang}-{width}"] = meas
    if width == 390:
        CONTRAST23[f"{theme}/{lang}"] = bucket
        assert [r["name"] for r in bucket if r.get("missing")] == []
        bad = [r for r in bucket if r.get("pass") is False]
        assert bad == [], bad[:6]
    pg.context.close()


# ------------------------------------------------------------------------------------------------
def test_dr03_t23_k7_k13_real_segment_chips_and_next_from_sheet_logs(browser, copy_pdf):
    """K7: 칩 = 구간 칸, 상태 글자, 준비된 칩 → segment_request + cache_hit만(parse 0), 다음 구간(시트)은 누를 때만 6–10 1회, 11쪽 parse 0, 칩 [11] → 11만.
    K13: 칩 이동 착지 블록이 상단 바 아래."""
    pg = new_page(browser, 390, "light", "ko")
    asked = watch_prefetch(pg)
    doc = open23(pg, copy_pdf)
    base, ev0 = counts23(pg, doc)
    # 열기만으로 6쪽 이후 변환 0: 사용자 요청 변환 0 + 이 화면이 보낸 미리 준비 요청 0(앞선 테스트의 미리 준비는 같은 서버 로그에 남아 있을 수 있다, C-09)
    assert not any(e["event"] == "parse" and e["end"] >= 6 for e in user_events(ev0)) and asked == []
    sheet = open_sheet(pg, "segments")
    chips = pg.evaluate("[...document.querySelectorAll('[data-testid=segment-chip]')].map(c => ({ start: c.dataset.start, state: c.dataset.state, text: c.innerText.replace(/\\n/g, '|') }))")
    assert chips == [{"start": "1", "state": "ready", "text": "1–5쪽|준비 완료"}, {"start": "6", "state": "pending", "text": "6–10쪽|요청 대기"}, {"start": "11", "state": "pending", "text": "11쪽|요청 대기"}], chips
    assert pg.get_by_test_id("sheet-next-segment").inner_text() == "다음 구간 읽기 · 6–10쪽"
    # 준비된 칩 [1–5] (아래로 내려가 있다가 이동): 시트 닫힘, 1쪽으로, 로그는 segment_request + cache_hit만
    close_sheet(pg)
    pg.evaluate("window.scrollTo(0, 1500)")
    settle_frames(pg, 3)
    open_sheet(pg, "segments")
    pg.locator('[data-testid="segment-chip"][data-start="1"]').click()
    sheet.wait_for(state="detached")
    pg.wait_for_function("document.querySelector('[data-testid=live-region]').textContent === '1–5쪽 준비 완료'")
    pg.wait_for_function("(() => { const r = document.querySelector('[data-testid=reader-body] section.page[data-page=\"1\"]').getBoundingClientRect(); return r.top >= 0 && r.top < 200; })()")
    t1 = pg.evaluate("document.querySelector('[data-testid=reader-body] section.page[data-page=\"1\"]').getBoundingClientRect().top")
    assert t1 >= pg.evaluate("document.querySelector('.app-top').getBoundingClientRect().bottom") - 1  # K13 착지(잠금 중 표시 상태)
    assert chrome_state(pg) == "shown"
    c1, _ = counts23(pg, doc)
    assert user_delta(base, c1) == {"parse": 0, "cache_hit": 1, "segment_request": 1, "open": 0}
    assert_prefetch_at_most_next(base, c1)
    # 다음 구간(시트 버튼): 요청 중 두 다음 구간 버튼·칩 비활성, 끝나면 6–10만 1회
    def hold(route):
        if is_prefetch_request(route.request):  # T54: 미리 준비 요청은 붙잡거나 바꾸지 않고 서버로 보낸다
            route.continue_()
            return
        pg.wait_for_timeout(1500)
        route.continue_()
    pg.route("**/segments", hold)
    open_sheet(pg, "segments")
    pg.get_by_test_id("sheet-next-segment").click()
    pg.wait_for_function("document.querySelector('[data-testid=sheet-next-segment]').disabled")
    assert pg.evaluate("document.querySelector('[data-testid=next-segment]').disabled")
    assert pg.evaluate("[...document.querySelectorAll('[data-testid=segment-chip]')].every(c => c.disabled)")
    pg.get_by_test_id("segment-status").filter(has_text="1–10쪽").wait_for(timeout=240_000)  # SLOW: 사본 6–10쪽 첫 변환
    pg.unroute("**/segments")
    c2, ev2 = counts23(pg, doc)
    assert c2["segment_request"] - c1["segment_request"] == 1 and c2["open"] == c1["open"]
    assert (c2["parse"] - c1["parse"]) + (c2["cache_hit"] - c1["cache_hit"]) == 1
    assert all(set(e["processedPages"]) <= set(range(6, 11)) for e in ev2[len(ev0):] if e["event"] == "parse")
    assert [e["processedPages"] for e in converted(ev2, 6, 10)] == [[6, 7, 8, 9, 10]]  # 누가 요청했든 6–10 변환은 이 서버에서 한 번뿐
    assert not any(e["event"] == "parse" and 11 in e["processedPages"] for e in user_events(ev2))  # 사용자 요청 11쪽 parse 0
    assert_prefetch_at_most_next(c1, c2)
    assert pg.locator('[data-testid="segment-chip"][data-start="6"]').get_attribute("data-state") == "ready"
    # 칩 [11] → 11쪽만
    pg.locator('[data-testid="segment-chip"][data-start="11"]').click()
    pg.get_by_test_id("segment-status").filter(has_text="1–11쪽").wait_for(timeout=240_000)  # SLOW: 사본 11쪽 첫 변환
    c3, ev3 = counts23(pg, doc)
    new = [e for e in user_events(ev3)[len(user_events(ev2)):] if e["event"] in ("parse", "cache_hit")]
    assert [(e["start"], e["end"]) for e in new] == [(11, 11)], new
    assert c3["segment_request"] - c2["segment_request"] == 1
    assert_prefetch_at_most_next(c2, c3)
    assert pg.page_errors == []
    pg.context.close()


@pytest.mark.parametrize("theme,lang", [("light", "ko"), ("dark", "en")])
def test_dr03_t23_k8_k9_k13_real_bookmark_sheet_settings_sheet_and_landing(browser, copy_pdf, theme, lang):
    """K8: 시트의 안내 배너·목록·이동(상단 바 아래 뷰포트 안)·해제, 배지·왼쪽 선, 새로고침 후 같은 문단.
    K9: 가시 라벨, 크기 경계 비활성, 설정별 기본값·통합 초기화(테마·언어 불변), 설정 5종 변경 시 같은 블록 오차 <= 2px·변환 0.
    K13: 원본 복귀 착지가 상단 바 아래."""
    pg = new_page(browser, 390, theme, lang)
    doc = open23(pg, copy_pdf)
    bid = find_target(pg)
    base, _ = counts23(pg, doc)
    # K8 추가 → 배지·선
    select_paragraph(pg, bid)
    pg.get_by_test_id("bookmark-selection-action").click()
    pg.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")
    mk = pg.locator(f'[data-testid="bookmark-mark"][data-for-block="{bid}"]')
    assert mk.inner_text() == BADGE[lang] and mk.locator("svg").get_attribute("aria-hidden") == "true"
    assert pg.evaluate("(id) => { const p = [...document.querySelectorAll('p[data-block-id]')].find(x => x.dataset.blockId === id); const c = getComputedStyle(p); return [c.borderLeftWidth, c.borderLeftStyle, c.borderLeftColor === getComputedStyle(document.querySelector('.bm-mark')).borderLeftColor]; }", bid) == ["3px", "solid", True]
    # 시트: 안내 배너 + 목록, 이동(맨 위에서) → 상단 바 아래 뷰포트 안
    pg.evaluate("window.scrollTo(0, 0)")
    open_sheet(pg, "bookmarks")
    assert pg.get_by_test_id("bookmark-guide").inner_text() == GUIDE[lang]
    assert pg.get_by_test_id("bookmark-item").count() == 1
    pg.get_by_test_id("bookmark-go").click()
    pg.get_by_test_id("sheet-bookmarks").wait_for(state="detached")
    pg.wait_for_function("(id) => { const e = [...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x => x.dataset.blockId === id); const r = e.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }", arg=bid)
    top_bar = pg.evaluate("document.querySelector('.app-top').getBoundingClientRect().bottom")
    assert top_of(pg, bid) >= top_bar - 1 and chrome_state(pg) == "shown", (top_of(pg, bid), top_bar)
    assert pg.evaluate("document.activeElement && document.activeElement.dataset.testid") == "bookmark-toggle"
    # K9: 설정 시트 라벨·경계·초기화
    open_sheet(pg, "settings")
    assert pg.evaluate("[...document.querySelectorAll('[data-testid=sheet-settings] .rs-label')].map(e => e.innerText)") == LABELS[lang]
    assert pg.evaluate("[...document.querySelectorAll('[data-testid=sheet-settings] .rs-label')].every(e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e); return r.width > 0 && r.height > 0 && c.visibility === 'visible' && parseFloat(c.opacity) === 1; })")
    while pg.get_by_test_id("size-smaller").is_enabled():
        pg.get_by_test_id("size-smaller").click()
    assert pg.get_by_test_id("size-value").inner_text() == "16px" and pg.get_by_test_id("size-larger").is_enabled()
    while pg.get_by_test_id("size-larger").is_enabled():
        pg.get_by_test_id("size-larger").click()
    assert pg.get_by_test_id("size-value").inner_text() == "24px" and pg.get_by_test_id("size-smaller").is_enabled()
    pg.get_by_test_id("size-reset").click()
    assert pg.get_by_test_id("size-value").inner_text() == "18px"
    close_sheet(pg)
    # 설정 5종: 같은 블록 오차 <= 2px, 변환 0 (앵커 = 뷰포트 상단에 걸친 읽던 블록, DEC-084 → bid를 상단에 둔다)
    scroll_block_to(pg, f'[data-block-id="{bid}"]', 0)
    t0 = top_of(pg, bid)
    other_theme = "dark" if theme == "light" else "light"
    other_lang = "en" if lang == "ko" else "ko"
    set_theme(pg, other_theme)
    assert abs(top_of(pg, bid) - t0) <= 2
    set_lang(pg, other_lang)
    assert abs(top_of(pg, bid) - t0) <= 2
    open_sheet(pg, "settings")
    pg.get_by_test_id("font-group").locator('[data-value="serif"]').click()
    assert abs(top_of(pg, bid) - t0) <= 2
    pg.get_by_test_id("size-larger").click()
    assert abs(top_of(pg, bid) - t0) <= 2
    pg.get_by_test_id("lh-group").locator('[data-value="2"]').click()
    assert abs(top_of(pg, bid) - t0) <= 2
    # 통합 초기화: 세 읽기 설정만 기본값, 테마·언어 불변, 앵커 유지
    pg.get_by_test_id("reading-reset-all").click()
    assert abs(top_of(pg, bid) - t0) <= 2
    st = pg.evaluate("Object.fromEntries(['theme','lang','font','fontSizePx','lineHeight'].map(k => [k, localStorage.getItem('flowreader.' + k)]))")
    assert st == {"theme": other_theme, "lang": other_lang, "font": "sans", "fontSizePx": "18", "lineHeight": "1.6"}, st
    assert pg.evaluate("[document.documentElement.dataset.theme, document.documentElement.lang]") == [other_theme, other_lang]
    pg.get_by_test_id("sheet-done").click()
    pg.get_by_test_id("sheet-settings").wait_for(state="detached")
    c1, _ = counts23(pg, doc)
    assert_user_unchanged(base, c1)  # 설정 변경·북마크·이동 동안 변환 로그 증가 0
    # K13 원본 복귀 착지
    scroll_block_to(pg, f'[data-block-id="{bid}"]', 0)
    bpage = pg.evaluate("(id) => [...document.querySelectorAll('[data-testid=\"reader-body\"] [data-block-id]')].find(x => x.dataset.blockId === id).dataset.page", bid)
    pg.locator(f'[data-testid="reader-body"] section.page[data-page="{bpage}"] [data-entry-kind="page"]').dispatch_event("click")
    pg.get_by_test_id("original-canvas").wait_for(timeout=60_000)
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("reader-body").wait_for()
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.chrome === 'shown'")
    settle_frames(pg, 3)
    assert top_of(pg, bid) >= pg.evaluate("document.querySelector('.app-top').getBoundingClientRect().bottom") - 1
    # 새로고침 → 같은 파일 → 목록 이동 → 같은 문단(배지 유지)
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    assert open23(pg, copy_pdf) == doc
    open_sheet(pg, "bookmarks")
    pg.get_by_test_id("bookmark-go").click()
    pg.wait_for_function("(id) => { const e = [...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x => x.dataset.blockId === id); const r = e.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }", arg=bid)
    assert mk.count() == 1
    # 해제(표식) → 목록 0
    mk.click()
    open_sheet(pg, "bookmarks")
    assert pg.get_by_test_id("bookmark-item").count() == 0
    close_sheet(pg)
    assert pg.page_errors == []
    pg.context.close()


@pytest.mark.parametrize("theme,lang", [("light", "ko"), ("dark", "en")])
def test_dr03_t23_k11_real_reduced_motion_immediate_transitions(browser, copy_pdf, theme, lang):
    """K11: reduce에서 상단 바·독·토스트 transition-duration 0, 시트 animation none, 숨김·복귀가 즉시."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme=theme, reduced_motion="reduce")
    ctx.add_init_script(f"localStorage.setItem('flowreader.lang', '{lang}')")
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    pg.goto(URL)
    pg.get_by_test_id("app-root").wait_for()
    open23(pg, copy_pdf)
    assert pg.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches")
    # 토스트를 확실히 띄우려고 북마크를 추가한다(알림 갱신)
    bid = find_target(pg)
    select_paragraph(pg, bid)
    pg.get_by_test_id("bookmark-selection-action").click()
    pg.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")
    pg.get_by_test_id("toast").wait_for(state="visible")
    dur = pg.evaluate("""() => { const d = (s) => getComputedStyle(document.querySelector(s)).transitionDuration;
        return { top: d('.app-top'), dock: d('[data-testid=reader-dock]'), toast: d('[data-testid=toast]') }; }""")
    assert dur == {"top": "0s", "dock": "0s", "toast": "0s"}, dur
    # 토스트 사라짐도 페이드 없이: out 상태가 되는 순간 불투명도 0(전환 없음)
    pg.wait_for_function("document.querySelector('[data-testid=toast]')?.dataset.state === 'out'", timeout=6000)
    assert pg.evaluate("(() => { const e = document.querySelector('[data-testid=toast]'); return e ? getComputedStyle(e).opacity : '0'; })()") == "0"
    open_sheet(pg, "settings")
    assert pg.evaluate("getComputedStyle(document.querySelector('[data-testid=sheet-settings]')).animationName") == "none"
    close_sheet(pg)
    # 즉시 전환: 숨김 상태가 되는 같은 프레임 안에 rect가 화면 밖
    pg.evaluate("window.scrollTo(0, 600)")
    settle_frames(pg, 3)
    show_chrome(pg)
    pg.mouse.move(195, 400)
    pg.mouse.wheel(0, 80)
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.chrome === 'hidden'")
    g = chrome_geometry(pg)
    assert g["topBottom"] <= 0 and g["dockTop"] >= g["vh"], g
    pg.get_by_test_id("dock-mini").click()
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.chrome === 'shown'")
    g = chrome_geometry(pg)
    assert g["topTop"] == 0 and abs(g["dockBottom"] - (g["vh"] - 12)) <= 0.5, g
    ctx.close()


@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", [("light", "ko"), ("dark", "en")])
def test_dr03_t23_k12_real_40_combos_with_badge_figure_chip_page_head_and_dock(browser, copy_pdf, theme, lang, width):
    """K12: 40조합(글꼴 2 x 크기 5 x 줄 간격 4)에서 넘침·잘림·겹침 0(북마크 배지·왼쪽 선·그림 칩·쪽 헤더 포함), 최하단 마지막 블록과 독 교차 0."""
    pg = new_page(browser, width, theme, lang)
    doc = open23(pg, copy_pdf)
    bid = find_target(pg)
    select_paragraph(pg, bid)
    pg.get_by_test_id("bookmark-selection-action").click()
    pg.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")
    base, _ = counts23(pg, doc)
    open_sheet(pg, "settings")
    n = 0
    worst = {}
    for font in ("sans", "serif"):
        pg.get_by_test_id("font-group").locator(f'[data-value="{font}"]').click()
        for px in (16, 18, 20, 22, 24):
            while int(pg.get_by_test_id("size-value").inner_text().replace("px", "")) != px:
                cur = int(pg.get_by_test_id("size-value").inner_text().replace("px", ""))
                pg.get_by_test_id("size-larger" if cur < px else "size-smaller").click()
            for v in ("1.4", "1.6", "1.8", "2"):
                pg.get_by_test_id("lh-group").locator(f'[data-value="{v}"]').click()
                bad = pg.evaluate(LAYOUT_JS, BODY_MIN[width])
                assert bad == [], f"{width}/{theme}/{lang}/{font}/{px}/{v}: {bad[:5]}"
                extra = pg.evaluate("""() => { const out = []; const W = document.documentElement.clientWidth;
                    for (const s of ['.bm-mark', '.bm-badge', '.page-head', '.page-rule', ".orig-btn[data-entry-kind='figure']", 'figure.fig']) for (const e of document.querySelectorAll(s)) {
                        const r = e.getBoundingClientRect(); if (r.right > W + 0.5 || r.left < -0.5) out.push('outside ' + s); if (e.scrollWidth > e.clientWidth + 1 && s !== 'figure.fig') out.push('clipped ' + s); }
                    for (const h of document.querySelectorAll('.page-head')) { const [m, rule, b] = [h.querySelector('.page-mark'), h.querySelector('.page-rule'), h.querySelector('.orig-btn')];
                        if (b) { const a = m.getBoundingClientRect(), c = b.getBoundingClientRect(); if (Math.min(a.right, c.right) - Math.max(a.left, c.left) > 0.5 && Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top) > 0.5) out.push('page-head overlap'); } }
                    const max = document.documentElement.scrollHeight - innerHeight; return { out, max }; }""")
                assert extra["out"] == [], f"{width}/{theme}/{lang}/{font}/{px}/{v}: {extra['out'][:5]}"
                n += 1
    assert n == 40
    # 마지막 조합(세리프 24px 2.0)에서 최하단: 마지막 블록·본문 버튼과 독 교차 0
    close_sheet(pg)
    pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    wait_shown_geometry(pg)
    last = pg.evaluate("""() => { const bs = [...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')]; const r = bs[bs.length - 1].getBoundingClientRect();
        const d = document.querySelector('[data-testid=reader-dock]').getBoundingClientRect(); return { lastBottom: r.bottom, dockTop: d.top }; }""")
    assert last["lastBottom"] <= last["dockTop"] + 0.5, last
    assert pg.evaluate(BAR_HITS_JS, '[data-testid="reader-dock"]') == []
    worst["bottom"] = last
    MEASURE23[f"k12-{theme}-{lang}-{width}"] = {"combos": n, "readerBodyClientWidth": pg.evaluate("document.querySelector('[data-testid=reader-body]').clientWidth"), **worst}
    c1, _ = counts23(pg, doc)
    assert_user_unchanged(base, c1)
    assert pg.page_errors == []
    pg.context.close()


# ================================================================================================
# T24 (DR-03 3단계): 원본 보기 상단 1줄·하단 플로팅 필·캔버스 1회 탭 토글. docs/tasks/T24.md K1~K4·K6~K9·K13.
# 실제 서버 + 시스템 Chrome (R). 증거는 docs/evidence/T24/ (Git 제외). T23과 같은 사본 PDF(같은 documentId)를 연다(C-09).
EVID24 = ROOT / "docs" / "evidence" / "T24"
CONTRAST24 = {}
MEASURE24 = {}
PAGE_SHORT = {"ko": "원본 {p}/{t}쪽", "en": "Original p.{p}/{t}"}  # original.pageShort (DEC-151)
FIT_SHORT = {"ko": "맞춤", "en": "Fit"}  # original.fitShort (DEC-151)
FIT_NAME = {"ko": "화면에 맞춤", "en": "Fit to width"}  # original.zoomFit(접근성 이름, 보이는 글자 포함)
BACK = {"ko": "읽기로 돌아가기", "en": "Back to reading"}
# 착수 기준점(docs/evidence/T24/apply/baseline.json, HEAD 3b1eb9a, Orchestrator 측정): 라이트 원본 4쪽 캔버스 스테이지(.orig-scroll) 가시 높이.
# Git 제외 경로라 새 체크아웃에서도 읽을 수 있게 값을 여기에 둔다(C-13).
BASE_STAGE = {390: 488.5, 360: 446.078125}
DR03_ESTIMATE_PX = 120  # DR-03 §4 "PDF 가시 높이 약 +120px"
ORIG_MENU_IDS = ("theme-menu-trigger", "lang-menu-trigger", "theme-group", "lang-group")


@pytest.fixture(scope="module", autouse=True)
def _evidence24():
    EVID24.mkdir(parents=True, exist_ok=True)
    CONTRAST24.clear()
    MEASURE24.clear()
    yield
    if CONTRAST24:
        out = {"method": "WCAG 2.x relative luminance; background = alpha-composited ancestor backgrounds (CONTRAST_JS of T14). "
                         "--glass of the top line and pill is composited over the stage/page background beneath it (--panel), not over the PDF canvas pixels. text 4.5, non-text 3",
               "results": dict(sorted(CONTRAST24.items()))}
        (EVID24 / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if MEASURE24:
        (EVID24 / "measure.json").write_text(json.dumps(dict(sorted(MEASURE24.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def shot24(pg, theme, lang, width, name):
    pg.screenshot(path=str(EVID24 / f"{name}-{theme}-{lang}-{width}.png"))


def orig_state(pg):
    return pg.evaluate("document.querySelector('[data-testid=original-view]').dataset.chrome")


def wait_orig_hidden(pg):
    """숨김 상태 + 전환 끝: 상단 1줄 rect가 뷰포트 위 밖, 필 rect가 뷰포트 아래 밖."""
    pg.wait_for_function("""() => { const v = document.querySelector('[data-testid=original-view]'); if (v.dataset.chrome !== 'hidden') return false;
        const t = document.querySelector('.orig-top').getBoundingClientRect(), p = document.querySelector('[data-testid=original-pill]').getBoundingClientRect();
        return t.bottom <= 0 && p.top >= innerHeight; }""")


def wait_orig_shown(pg):
    pg.wait_for_function("""() => { const v = document.querySelector('[data-testid=original-view]'); if (v.dataset.chrome !== 'shown') return false;
        const t = document.querySelector('.orig-top').getBoundingClientRect(), p = document.querySelector('[data-testid=original-pill]').getBoundingClientRect();
        return Math.abs(t.top) < 0.5 && p.bottom <= innerHeight - 11.5; }""")


def enter_original_page(pg, n):
    """읽기 화면의 n쪽 머리 `원본 n쪽 보기`로 원본에 들어가 n쪽이 그려질 때까지 기다린다."""
    pg.locator(f'[data-testid="reader-body"] section.page[data-page="{n}"] [data-entry-kind="page"]').dispatch_event("click")
    pg.get_by_test_id("original-view").wait_for()
    pg.wait_for_function(f"document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '{n}'", timeout=60_000)
    wait_orig_shown(pg)


TOPLINE_JS = """() => {
    const top = document.querySelector('.orig-top').getBoundingClientRect();
    const lines = (el) => { const r = document.createRange(); r.selectNodeContents(el); return new Set([...r.getClientRects()].filter(x => x.width > 0).map(x => Math.round(x.top))).size; };
    const one = (id) => { const e = document.querySelector(`[data-testid="${id}"]`), r = e.getBoundingClientRect();
        return { id, w: r.width, h: r.height, top: r.top, bottom: r.bottom, left: r.left, right: r.right, mid: r.top + r.height / 2, lines: lines(e.querySelector('span') || e), text: e.innerText,
                 sw: e.scrollWidth, cw: e.clientWidth, aria: e.getAttribute('aria-label') }; };
    return { top: { top: top.top, h: top.height, bottom: top.bottom }, items: ['back-to-reader', 'original-page', 'zoom-fit'].map(one), vw: document.documentElement.clientWidth };
}"""

PILL_JS = """() => {
    const p = document.querySelector('[data-testid=original-pill]'), r = p.getBoundingClientRect();
    const btns = ['page-prev', 'page-next', 'zoom-out', 'zoom-in'].map(id => { const b = document.querySelector(`[data-testid="${id}"]`).getBoundingClientRect(); return { id, w: b.width, h: b.height, left: b.left, right: b.right, top: b.top, bottom: b.bottom }; });
    const txt = (id) => { const e = document.querySelector(`[data-testid="${id}"]`), b = e.getBoundingClientRect(), cs = getComputedStyle(e);
        return { text: e.innerText, w: b.width, h: b.height, visible: b.width > 0 && b.height > 0 && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0, hidden: e.getAttribute('aria-hidden') }; };
    const cs = getComputedStyle(p);
    return { h: r.height, top: r.top, bottom: r.bottom, left: r.left, right: r.right, radius: cs.borderTopLeftRadius, btns, num: txt('original-pill-page'), zoom: txt('zoom-level'),
             vw: document.documentElement.clientWidth, vh: innerHeight };
}"""

CANVAS_EDGE_JS = """() => { const c = document.querySelector('[data-testid=original-canvas]'), x = c.getContext('2d'); const w = c.width, h = c.height;
    const at = (px, py) => { const d = x.getImageData(px, py, 1, 1).data; return '#' + [d[0], d[1], d[2]].map(v => v.toString(16).padStart(2, '0')).join('') + (d[3] === 255 ? '' : '/a' + d[3]); };
    return { samples: [at(1, 1), at(w - 2, 1), at(1, h - 2), at(w - 2, h - 2), at(Math.floor(w / 2), 1)], css: getComputedStyle(c).backgroundColor }; }"""

STAGE_JS = """() => { const s = document.querySelector('.orig-scroll').getBoundingClientRect(), p = document.querySelector('[data-testid=original-pill]').getBoundingClientRect();
    const vh = innerHeight, vis = Math.max(0, Math.min(vh, s.bottom) - Math.max(0, s.top));
    const pillCover = Math.max(0, Math.min(s.bottom, vh, p.bottom) - Math.max(s.top, 0, p.top));
    return { top: s.top, bottom: s.bottom, visible: vis, visibleMinusPillBand: vis - pillCover, bg: getComputedStyle(document.querySelector('.orig-scroll')).backgroundColor,
             panel: getComputedStyle(document.documentElement).getPropertyValue('--panel').trim(), minHeight: getComputedStyle(document.querySelector('.orig-scroll')).minHeight,
             ariaLive: document.querySelectorAll('[aria-live]').length, roleStatus: document.querySelectorAll('[role=status]').length }; }"""


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_dr03_t24_k1_k2_k3_k4_k5_k8_k13_real_original_top_line_pill_stage_and_tap_toggle(browser, copy_pdf, theme, lang, width):
    pg = new_page(browser, width, theme, lang)
    doc = open23(pg, copy_pdf)
    vh = SIZES[width]
    base, _ = counts23(pg, doc)
    enter_original_page(pg, 4)
    meas = {}

    # K1 상단 1줄: 높이 <= 52, 한 줄, 44px, 메뉴 없음(Q-D), 짧은 글자(Q-B), 잘림·넘침 0
    tl = pg.evaluate(TOPLINE_JS)
    assert tl["top"]["top"] == 0 and tl["top"]["h"] <= 52, tl["top"]
    back_, page_, fit_ = tl["items"]
    for it in tl["items"]:
        assert it["lines"] == 1, it
        assert it["bottom"] <= tl["top"]["bottom"] + 0.5 and it["top"] >= -0.5 and it["left"] >= -0.5 and it["right"] <= tl["vw"] + 0.5, it
        assert it["sw"] <= it["cw"] + 1, it  # 잘림 0
        assert abs(it["mid"] - back_["mid"]) <= 2, (it, back_)  # 같은 줄
    for it in (back_, fit_):
        assert it["w"] >= 44 and it["h"] >= 44, it
    assert back_["right"] <= page_["left"] + 0.5 and page_["right"] <= fit_["left"] + 0.5, tl["items"]  # 겹침 0
    assert back_["text"] == BACK[lang]
    assert page_["text"] == PAGE_SHORT[lang].format(p=4, t=11)
    assert fit_["text"] == FIT_SHORT[lang] and fit_["aria"] == FIT_NAME[lang] and FIT_SHORT[lang] in FIT_NAME[lang]
    for i in ORIG_MENU_IDS:
        assert pg.get_by_test_id(i).count() == 0, i
    assert pg.locator(".nav").count() == 0 and pg.locator(".app-top").count() == 0
    no_overflow(pg)
    meas["topLine"] = tl

    # K2 플로팅 필: 52px(±1), 알약, 안 버튼 44px, 쪽 숫자·배율 글자 보임, 뷰포트 안
    pl = pg.evaluate(PILL_JS)
    assert abs(pl["h"] - 52) <= 1, pl
    assert pl["radius"] == "999px", pl
    assert pl["left"] >= -0.5 and pl["right"] <= pl["vw"] + 0.5 and pl["top"] >= 0 and pl["bottom"] <= pl["vh"] + 0.5, pl
    for b in pl["btns"]:
        assert b["w"] >= 44 and b["h"] >= 44, b
        assert b["top"] >= pl["top"] - 0.5 and b["bottom"] <= pl["bottom"] + 0.5, b
    assert pl["num"]["visible"] and pl["num"]["text"] == "4/11" and pl["num"]["hidden"] == "true", pl["num"]  # D-1
    assert pl["zoom"]["visible"] and pl["zoom"]["text"] == "100%", pl["zoom"]
    meas["pill"] = pl

    # K3 지면: 캔버스 가장자리 #ffffff(다크 포함), 스테이지 배경 --panel, 가시 높이 기록
    edge = pg.evaluate(CANVAS_EDGE_JS)
    assert edge["samples"] == ["#ffffff"] * 5 and edge["css"] == "rgb(255, 255, 255)", edge
    st = pg.evaluate(STAGE_JS)
    assert st["bg"] == hex_to_rgb(st["panel"]), st
    assert st["ariaLive"] == 2 and st["roleStatus"] == 1, st  # 기준점과 같음(live-region + original-page). 필의 쪽 숫자는 aria-hidden이라 늘지 않는다(D-1)
    meas["stage"] = {**st, "baselineVisible": BASE_STAGE[width], "increase": round(st["visible"] - BASE_STAGE[width], 1), "dr03EstimateIncrease": DR03_ESTIMATE_PX}
    assert st["visible"] > BASE_STAGE[width], st
    shot24(pg, theme, lang, width, "original-shown")

    # K4 탭 토글: 캔버스 1회 클릭 → 숨김, 다시 → 복귀. 버튼 위 클릭 토글 0. 끌기(10px 초과) 뒤 클릭은 탭 아님(D-2)
    cv = pg.get_by_test_id("original-canvas")
    cv.click(position={"x": 120, "y": 200})
    wait_orig_hidden(pg)
    shot24(pg, theme, lang, width, "original-hidden")
    cv.click(position={"x": 120, "y": 200})
    wait_orig_shown(pg)
    for i in ("zoom-in", "zoom-out", "page-next", "page-prev"):
        pg.get_by_test_id(i).click()
        settle_frames(pg, 3)
        assert orig_state(pg) == "shown", i
    pg.wait_for_function("document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '4'", timeout=60_000)
    box = cv.bounding_box()
    pg.mouse.move(box["x"] + 100, box["y"] + 200)
    pg.mouse.down()
    pg.mouse.move(box["x"] + 130, box["y"] + 200, steps=4)
    pg.mouse.up()
    settle_frames(pg, 3)
    assert orig_state(pg) == "shown"  # 끌기 뒤 클릭은 토글하지 않는다
    # 숨김 중 키보드 초점이 상단 1줄에 들어오면 보인다(:focus-within). 스테이지에서 Shift+Tab → `읽기로 돌아가기`(100%라 `맞춤`은 비활성)
    cv.click(position={"x": 120, "y": 200})
    wait_orig_hidden(pg)
    pg.focus(".orig-scroll")
    pg.keyboard.press("Shift+Tab")
    assert pg.evaluate("document.activeElement.dataset.testid") == "back-to-reader"
    wait_orig_shown(pg)

    # K2 키보드: Tab으로 필·상단 1줄의 모든 버튼에 도달(확대 1단계로 `−`·`맞춤`을 켠다)
    pg.get_by_test_id("zoom-in").click()
    pg.wait_for_function("document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '4'", timeout=60_000)
    pg.focus('[data-testid="back-to-reader"]')
    seen = []
    for _ in range(12):
        seen.append(pg.evaluate("document.activeElement.dataset.testid || document.activeElement.className"))
        pg.keyboard.press("Tab")
    for i in ("back-to-reader", "zoom-fit", "page-prev", "page-next", "zoom-out", "zoom-in"):
        assert i in seen, (i, seen)
    assert orig_state(pg) == "shown"

    # K8 대비(--glass 합성): 상단 1줄·필 글자 4.5, 비글자 3
    bucket = pg.evaluate(CONTRAST_JS, [
        {"name": "top back text", "sel": '[data-testid="back-to-reader"]', "kind": "text"},
        {"name": "top back icon", "sel": '[data-testid="back-to-reader"] svg', "kind": "icon"},
        {"name": "top page text", "sel": '[data-testid="original-page"]', "kind": "text"},
        {"name": "top fit text", "sel": '[data-testid="zoom-fit"]', "kind": "text"},
        {"name": "top fit border", "sel": '[data-testid="zoom-fit"]', "kind": "border"},
        {"name": "pill border", "sel": '[data-testid="original-pill"]', "kind": "border"},
        {"name": "pill prev glyph", "sel": '[data-testid="page-prev"]', "kind": "text"},
        {"name": "pill next glyph", "sel": '[data-testid="page-next"]', "kind": "text"},
        {"name": "pill page number", "sel": '[data-testid="original-pill-page"]', "kind": "text"},
        {"name": "pill zoom out glyph", "sel": '[data-testid="zoom-out"]', "kind": "text"},
        {"name": "pill zoom level", "sel": '[data-testid="zoom-level"]', "kind": "text"},
        {"name": "pill zoom in glyph", "sel": '[data-testid="zoom-in"]', "kind": "text"},
        {"name": "pill separator", "sel": ".pill-sep", "kind": "fill"},
    ])
    CONTRAST24[f"{theme}/{lang}/{width}"] = bucket
    assert [r["name"] for r in bucket if r.get("missing")] == []
    bad = [r for r in bucket if r.get("pass") is not True]
    assert bad == [], bad[:6]

    # K5: 원본 보기·쪽 이동·확대·탭 토글 동안 변환 로그 증가 0. 복귀
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("screen-reader").wait_for()
    c1, _ = counts23(pg, doc)
    assert_user_unchanged(base, c1)
    assert pg.page_errors == []
    MEASURE24[f"{theme}-{lang}-{width}"] = meas
    pg.context.close()


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("theme,lang", [("light", "ko"), ("dark", "en")])
def test_dr03_t24_k7_real_reduced_motion_original_bars_switch_immediately(browser, copy_pdf, theme, lang):
    res = {}
    for motion in ("no-preference", "reduce"):
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme=theme, reduced_motion=motion)
        pg = ctx.new_page()
        pg.set_default_timeout(60_000)
        pg.goto(URL)
        pg.get_by_test_id("app-root").wait_for()
        set_theme(pg, theme)
        if lang != "ko":
            set_lang(pg, lang)
        doc = open23(pg, copy_pdf)
        enter_original_page(pg, 2)
        dur = pg.evaluate("() => ['.orig-top', '[data-testid=original-pill]'].map(s => { const c = getComputedStyle(document.querySelector(s)); return [c.transitionDuration, c.animationName]; })")
        res[motion] = dur
        pg.get_by_test_id("original-canvas").click(position={"x": 100, "y": 150})
        wait_orig_hidden(pg)
        pg.get_by_test_id("original-canvas").click(position={"x": 100, "y": 150})
        wait_orig_shown(pg)
        assert counts23(pg, doc)[0]["parse"] >= 0
        ctx.close()
    for d, a in res["reduce"]:
        assert all(float(x.rstrip("s")) == 0 for x in d.split(",")) and a == "none", res  # 전환 0s(애니메이션도 없음)
    for d, _ in res["no-preference"]:
        assert any(float(x.rstrip("s")) > 0 for x in d.split(",")), res  # 기본에서는 전환이 있다(180ms)
    MEASURE24[f"k7-{theme}-{lang}"] = res


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
def test_dr03_t24_k6_real_theme_lang_changed_in_reader_then_original_roundtrip_keeps_block_and_logs_and_reload_restores(browser, copy_pdf, width):
    """DEC-152 해석(Q-UI001-2·Q-UI002-2): 읽기 화면에서 테마·언어를 바꾼 뒤 원본 왕복 → 같은 블록(오차 <= 2px)·준비 구간 유지·로그 증가 0,
    원본 화면은 바뀐 테마·언어로 그려짐, 새로고침 복원."""
    pg = new_page(browser, width, "light", "ko")
    doc = open23(pg, copy_pdf)
    base, _ = counts23(pg, doc)
    bid = find_target(pg)

    def roundtrip():
        scroll_block_to(pg, f'[data-block-id="{bid}"]', 0)  # bid가 읽던 블록(뷰포트 상단)
        settle_frames(pg, 3)
        pg.get_by_test_id("dock-original").dispatch_event("click")  # 하단 독 `원본`(현재 쪽, 안 C로 숨었을 수 있어 dispatch)
        pg.get_by_test_id("original-view").wait_for()
        pg.wait_for_function("(() => { const c = document.querySelector('[data-testid=original-canvas]'); return !!c && c.dataset.renderedPage !== ''; })()", timeout=60_000)
        wait_orig_shown(pg)
        seen = {"theme": pg.evaluate("document.documentElement.dataset.theme"), "lang": pg.evaluate("document.documentElement.lang"),
                "page": pg.get_by_test_id("original-page").inner_text(), "fit": pg.get_by_test_id("zoom-fit").inner_text(),
                "menus": sum(pg.get_by_test_id(i).count() for i in ORIG_MENU_IDS)}
        pg.get_by_test_id("back-to-reader").click()
        pg.get_by_test_id("screen-reader").wait_for()
        settle_frames(pg, 3)
        return seen, top_of(pg, bid)

    seen0, land0 = roundtrip()  # 바꾸기 전 착지(기준)
    assert seen0["theme"] == "light" and seen0["lang"] == "ko" and seen0["fit"] == FIT_SHORT["ko"] and seen0["menus"] == 0, seen0
    status0 = pg.get_by_test_id("segment-status").inner_text()
    set_theme(pg, "dark")
    set_lang(pg, "en")
    seen1, land1 = roundtrip()
    assert seen1["theme"] == "dark" and seen1["lang"] == "en", seen1  # 원본 화면이 바뀐 테마·언어로 그려짐
    n = int(re.match(r"Original p\.(\d+)/11$", seen1["page"]).group(1))
    assert seen1["page"] == PAGE_SHORT["en"].format(p=n, t=11) and seen1["fit"] == FIT_SHORT["en"] and seen1["menus"] == 0, seen1
    assert abs(land1 - land0) <= 2, (land0, land1)  # 같은 블록, 오차 <= 2px
    assert land1 >= pg.evaluate("document.querySelector('.app-top').getBoundingClientRect().bottom") - 1
    status1 = pg.get_by_test_id("segment-status").inner_text()
    assert re.search(r"1–5", status0) and re.search(r"1–5", status1), (status0, status1)  # 준비 구간 유지
    c1, _ = counts23(pg, doc)
    assert_user_unchanged(base, c1)
    # 새로고침 복원
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    assert pg.evaluate("document.documentElement.dataset.theme") == "dark" and pg.evaluate("document.documentElement.lang") == "en"
    open23(pg, copy_pdf)
    enter_original_page(pg, 4)
    assert pg.get_by_test_id("original-page").inner_text() == PAGE_SHORT["en"].format(p=4, t=11)
    assert pg.evaluate("document.documentElement.dataset.theme") == "dark"
    MEASURE24[f"k6-{width}"] = {"landBefore": land0, "landAfter": land1, "seen": [seen0, seen1]}
    assert pg.page_errors == []
    pg.context.close()
