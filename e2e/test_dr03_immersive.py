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
NOT_YET = ("--pill-glass", "--pill-fg", "--dock-h")  # T23에서 처음 넣는다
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
    for k in NOT_YET:
        assert got[k] == "", (k, got[k])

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
            ("chip border", '[data-testid="open-chip-limit"]', "border"),
            ("retention notice", '[data-testid="open-retention-notice"]', "text"),
        ]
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
    assert counts(pg, doc) == base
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
