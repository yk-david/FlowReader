"""T30 · DR-05 e2e (R: 실제 서버 + 실제 Docling + 시스템 Chrome). `-k t30`으로 단독 실행한다.

판정 대상(docs/tasks/T30.md): K1 문서 열기 제목 시각 숨김, K2 정보 칩, K3 보관 안내 수납(대리 기준, DEC-205·208),
K4 그림 가운데·트리거·배지, K5 열기·초점, K6 확대, K7 앨범 넘기기, K8 닫기·초점 복귀, K9 원본 연결, K10 스크롤·안 C 무간섭,
K11 선택 막대, K12 서버 요청·변환 0, K13 대비, K14 넘침·조합·줄임 동작, K17 스크린샷.
입력: samples/sample-11p.pdf 바이트 + T23 사본 접미사(COPY_SUFFIX) = T23·T29 e2e와 같은 documentId(세션 첫 회만 실제 변환, 이후 캐시 적중).
정답표상 그림 3개(2·4·8쪽)라 1–5쪽 준비 때 2장, 6–10쪽까지 준비하면 3장으로 앨범을 본다(DEC-205 (f)). 자체 제작 입력 없음.
증거: docs/evidence/T30/ (measure.json, contrast.json, shots/*.png). Git 제외.
C-09: 서버는 세션당 1회 기동이라 로그 단언은 시작 스냅샷과의 차이로 쓴다.
"""
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from conftest import dock_bookmark_count, select_paragraph, set_lang, settle_frames, show_chrome
from test_dr03_immersive import (
    COPY_SUFFIX,
    CHIPS,
    ENVS,
    NOTICE,
    SIZES,
    URL,
    counts23,
    hits,
    new_page,
    no_overflow,
    open23,
    rect,
    wait_hidden_geometry,
    wait_toast_gone,
    wheel,
)
from test_t14_design import CONTRAST_JS, next_segment_to_10
from prefetch_rules import assert_user_unchanged, is_prefetch_request

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "docs" / "evidence" / "T30"
SHOTS = EVID / "shots"
MEASURE = {}
CONTRAST = {}
BASELINE = json.loads((EVID / "apply" / "baseline.json").read_text(encoding="utf-8")) if (EVID / "apply" / "baseline.json").exists() else None
PROXY = {390: 664, 360: 640}  # Safari 가시 영역 대리 높이(DEC-205 (c))
TITLE = {"ko": "문서 열기", "en": "Open document"}
L = {
    "ko": {"aria": "그림 크게 보기", "openAria": "{page}쪽 그림 크게 보기", "close": "닫기", "prev": "이전 그림", "next": "다음 그림",
           "zoomAria": "확대 배율 {zoom}% (눌러서 변경)", "originalShort": "원본 {page}쪽", "page": "{page}쪽"},
    "en": {"aria": "Image viewer", "openAria": "Enlarge figure on page {page}", "close": "Close", "prev": "Previous figure", "next": "Next figure",
           "zoomAria": "Zoom {zoom}% (press to change)", "originalShort": "Original p.{page}", "page": "Page {page}"},
}
# DR-05 §3 토큰(라이트·다크 같은 값)
TOKENS = {
    "--lightbox-bg": "rgba(11, 13, 17, 0.94)",
    "--lightbox-fg": "#f3f4f6",
    "--lightbox-btn-bg": "rgba(255, 255, 255, 0.12)",
    "--lightbox-btn-border": "#7b8290",
    "--lightbox-orig-bg": "rgba(127, 169, 232, 0.22)",
    "--lightbox-orig-fg": "#d8e7ff",
    "--lightbox-orig-border": "#7fa9e8",
    "--fig-badge-bg": "rgba(18, 20, 24, 0.78)",
}
# DR-05 §3 대비 수치(기록용 비교)
DR_RATIO = {"lightbox fg on bg": {"light": 15.52, "dark": 17.67}, "button text on btn bg": 11.94, "button border": 4.42,
            "original text on orig bg": 9.06, "original border": 7.11, "badge icon": 9.17, "chip text": {"light": 5.92, "dark": 5.96}}


@pytest.fixture(scope="module", autouse=True)
def _evidence30():
    SHOTS.mkdir(parents=True, exist_ok=True)
    MEASURE.clear()
    CONTRAST.clear()
    yield
    if MEASURE:
        (EVID / "measure.json").write_text(json.dumps(dict(sorted(MEASURE.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if CONTRAST:
        out = {"method": "WCAG 2.x relative luminance; rendered background = alpha-composited ancestor backgrounds over the page background (CONTRAST_JS of T14). "
                         "text 4.5, non-text 3. worstWhite = the same layers composited over #ffffff (Python). DR = DR-05 §3 figures.",
               "dr05": DR_RATIO, "worstWhite": worst_white(), "results": dict(sorted(CONTRAST.items()))}
        (EVID / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture()
def browser(servers):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


@pytest.fixture(scope="module")
def pdf30(tmp_path_factory):
    p = tmp_path_factory.mktemp("t30") / "sample-11p.pdf"
    p.write_bytes((ROOT / "samples" / "sample-11p.pdf").read_bytes() + COPY_SUFFIX)
    return p


# ------------------------------------------------------------------------------------------------
# 대비 계산(최악 합성: 아래 바탕 #ffffff)
def _rgba(s):
    if s.startswith("#"):
        return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16), 1.0)
    p = [float(x) for x in re.findall(r"[\d.]+", s)]
    return (p[0], p[1], p[2], p[3] if len(p) > 3 else 1.0)


def _over(top, bot):
    a = top[3]
    return tuple(top[i] * a + bot[i] * (1 - a) for i in range(3)) + (1.0,)


def _lum(c):
    def f(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def _ratio(a, b):
    x, y = _lum(a), _lum(b)
    return round((max(x, y) + 0.05) / (min(x, y) + 0.05), 2)


def worst_white():
    T = {k: _rgba(v) for k, v in TOKENS.items()}
    white = (255, 255, 255, 1.0)
    lb = _over(T["--lightbox-bg"], white)
    btn = _over(T["--lightbox-btn-bg"], lb)
    orig = _over(T["--lightbox-orig-bg"], lb)
    return {
        "lightbox fg on bg": _ratio(T["--lightbox-fg"], lb),
        "button text (--lightbox-fg) on btn bg": _ratio(T["--lightbox-fg"], btn),
        "button text #ffffff on btn bg (DR basis)": _ratio(white, btn),
        "button border on bg": _ratio(T["--lightbox-btn-border"], lb),
        "original text on orig bg": _ratio(T["--lightbox-orig-fg"], orig),
        "original border on bg": _ratio(T["--lightbox-orig-border"], lb),
        "focus ring (--lightbox-orig-border) on bg": _ratio(T["--lightbox-orig-border"], lb),
        "badge icon #ffffff on badge over white": _ratio(white, _over(T["--fig-badge-bg"], white)),
    }


def shot(pg, name, theme, lang, width, h=None):
    pg.screenshot(path=str(SHOTS / f"{name}-{theme}-{lang}-{width}{'x' + str(h) if h else ''}.png"))


def resolve_color(pg, var):
    """CSS 변수를 브라우저 계산 색(rgb 문자열)으로."""
    return pg.evaluate("(v) => { const e = document.createElement('span'); e.style.color = `var(${v})`; document.body.appendChild(e); const c = getComputedStyle(e).color; e.remove(); return c; }", var)


# ------------------------------------------------------------------------------------------------
# K1 K2 K3 K14(문서 열기): 4환경 x 390x844·360x800
OPEN_JS = """() => {
    const h2 = document.querySelector('main[data-testid="screen-open"] > h2'), hr = h2.getBoundingClientRect(), hs = getComputedStyle(h2);
    const st = document.querySelector('.open-stage'), ss = getComputedStyle(st);
    const nb = document.querySelector('.open-notice-box').getBoundingClientRect();
    const chips = [...document.querySelectorAll('.open-chips .chip')].map(c => { const cs = getComputedStyle(c);
        return { text: c.textContent, bw: [cs.borderTopWidth, cs.borderRightWidth, cs.borderBottomWidth, cs.borderLeftWidth], bg: cs.backgroundColor, color: cs.color,
                 padding: cs.padding, fs: cs.fontSize, radius: parseFloat(cs.borderTopLeftRadius), minH: cs.minHeight, tag: c.tagName, tabIndex: c.tabIndex, role: c.getAttribute('role') }; });
    let src = '';
    for (const sh of document.styleSheets) { try { for (const r of sh.cssRules) if (r.selectorText === '.open-stage' && r.style && r.style.paddingBottom) src = r.cssText; } catch (e) {} }
    return { h2: { text: h2.textContent, w: hr.width, h: hr.height, clip: hs.clip, pos: hs.position, overflow: hs.overflow },
             headlines: [...document.querySelectorAll('.open-headline')].filter(e => e.getClientRects().length).length,
             stage: { top: st.getBoundingClientRect().top, pb: ss.paddingBottom, minH: ss.minHeight, src },
             notice: { top: nb.top, bottom: nb.bottom, left: nb.left, right: nb.right }, inner: [innerWidth, innerHeight], scrollY, sh: document.documentElement.scrollHeight,
             chips, roleStatus: document.querySelectorAll('[role=status]').length, dialogs: document.querySelectorAll('dialog').length };
}"""


def check_open_title(pg, lang, ctx):
    o = pg.evaluate(OPEN_JS)
    assert o["h2"]["text"] == TITLE[lang], (ctx, o["h2"])  # K1: DOM·사전 값
    assert pg.get_by_role("heading", name=TITLE[lang], exact=True).count() == 1, ctx  # heading 역할로 찾을 수 있다
    assert pg.get_by_role("heading", name=TITLE[lang], exact=True).evaluate("e => e.matches('main[data-testid=\"screen-open\"] > h2')")
    assert o["h2"]["w"] <= 1 and o["h2"]["h"] <= 1, (ctx, o["h2"])  # 표시 상자 1x1 이하
    assert o["h2"]["clip"].replace(" ", "") in ("rect(0px,0px,0px,0px)",), (ctx, o["h2"])  # clip 적용
    assert o["h2"]["pos"] == "absolute" and o["h2"]["overflow"] == "hidden", (ctx, o["h2"])
    assert o["headlines"] == 1, ctx  # 시각 제목은 .open-headline 하나
    return o


@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_t30_k1_k2_k3_k14_k17_real_open_screen_title_chips_notice(browser, theme, lang, width):
    pg = new_page(browser, width, theme, lang)
    pg.evaluate("window.scrollTo(0, 0)")
    settle_frames(pg, 3)
    ctx = (theme, lang, width)
    o = check_open_title(pg, lang, ctx)

    # K2: 정보 칩 2개
    tint, muted = resolve_color(pg, "--tint"), resolve_color(pg, "--muted")
    assert [c["text"] for c in o["chips"]] == list(CHIPS[lang]), (ctx, o["chips"])
    for c in o["chips"]:
        assert c["bw"] == ["0px"] * 4, (ctx, c)
        assert c["bg"] == tint and c["color"] == muted, (ctx, c, tint, muted)
        assert c["padding"] == "4px 10px" and c["fs"] == "12px" and c["radius"] >= 999 and c["minH"] == "32px", (ctx, c)
        assert c["tag"] == "LI" and c["tabIndex"] == -1 and c["role"] is None, (ctx, c)  # 초점 대상 아님
    chip_c = pg.evaluate(CONTRAST_JS, [{"name": "chip text limit", "sel": '[data-testid="open-chip-limit"]', "kind": "text"},
                                       {"name": "chip text chunk", "sel": '[data-testid="open-chip-chunk"]', "kind": "text"}])
    assert all(r["pass"] is True for r in chip_c), chip_c
    CONTRAST[f"open/{theme}/{lang}/{width}"] = chip_c
    # 칩은 Tab 순서에 없다: 문서 열기 화면을 끝까지 Tab으로 돌아도 칩에 초점이 오지 않는다
    focused = pg.evaluate("""() => { const all = [...document.querySelectorAll('a, button, input, select, textarea, [tabindex]')].filter(e => e.tabIndex >= 0);
        return all.filter(e => e.closest('.open-chips')).length; }""")
    assert focused == 0, ctx

    # K3 ①: 계산 padding-bottom 16px(Chrome env()=0), 원문에 env(safe-area-inset-bottom)
    assert o["stage"]["pb"] == "16px", (ctx, o["stage"])
    assert "env(safe-area-inset-bottom)" in o["stage"]["src"], (ctx, o["stage"])
    # K3 ②: 스크롤 0에서 보관 안내 상자 전체가 뷰포트 안, 아래 끝 <= innerHeight - 16
    vh = SIZES[width]
    assert o["scrollY"] == 0 and o["inner"] == [width, vh], (ctx, o)
    n = o["notice"]
    assert n["top"] >= 0 and n["left"] >= 0 and n["right"] <= width and n["bottom"] <= vh - 16, (ctx, n)
    # K3 ④: 주 버튼·칩·보관 안내 교차 0, T22 K5 회귀(세그먼트 >= 44·주 버튼 >= 52·보관 안내 문구·role=status 1)
    parts = [rect(pg, s) for s in ('[data-testid="open-chip-limit"]', '[data-testid="open-chip-chunk"]', '.open-notice-box', '[data-testid="choose-file"]')]
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            assert not hits(parts[i], parts[j]), (ctx, i, j, parts)
    assert rect(pg, '[data-testid="choose-file"]')["h"] >= 52
    assert all(b["h"] >= 44 for b in pg.evaluate("[...document.querySelectorAll('.nav button')].map(b => ({ h: b.getBoundingClientRect().height }))"))
    assert pg.get_by_test_id("open-retention-notice").inner_text() == NOTICE[lang]
    assert o["roleStatus"] == 1 and o["dialogs"] == 0, ctx
    # K14 ①: 가로 넘침 0
    no_overflow(pg)
    MEASURE[f"open/{theme}/{lang}/{width}x{vh}"] = {"noticeBottom": n["bottom"], "noticeTop": n["top"], "innerHeight": vh, "scrollHeight": o["sh"], "stageTop": o["stage"]["top"],
                                                   "stageMinHeight": o["stage"]["minH"], "paddingBottom": o["stage"]["pb"], "baseline": (BASELINE or {}).get(f"{width}x{vh}", {}).get("open")}
    shot(pg, "open", theme, lang, width, vh)
    assert pg.page_errors == []
    pg.context.close()


@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("lang", ["ko", "en"])
def test_t30_k3_k17_real_open_screen_safari_proxy_heights(browser, lang, width):
    """K3 ③: Safari 가시 영역 대리 높이(390x664·360x640, 라이트)에서 스크롤 0 또는 끝까지 스크롤했을 때 보관 안내 아래 끝 <= innerHeight - 16,
    주 버튼은 스크롤 0에서 뷰포트 안. 스크롤 0 결과도 기록한다."""
    h = PROXY[width]
    ctx = browser.new_context(viewport={"width": width, "height": h}, color_scheme="light")
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    pg.goto(URL)
    pg.get_by_test_id("app-root").wait_for()
    if lang != "ko":
        set_lang(pg, lang)
    pg.evaluate("window.scrollTo(0, 0)")
    settle_frames(pg, 3)
    check_open_title(pg, lang, (lang, width, h))
    at0 = pg.evaluate(OPEN_JS)
    cta0 = rect(pg, '[data-testid="choose-file"]')
    assert cta0["top"] >= 0 and cta0["bottom"] <= h, cta0  # 주 버튼은 뷰포트 안(스크롤 0)
    shot(pg, "open-proxy-top", "light", lang, width, h)
    pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    settle_frames(pg, 3)
    end = pg.evaluate(OPEN_JS)
    shot(pg, "open-proxy-end", "light", lang, width, h)
    ok0 = at0["notice"]["bottom"] <= h - 16 and at0["notice"]["top"] >= 0
    okEnd = end["notice"]["bottom"] <= h - 16 and end["notice"]["top"] >= 0
    MEASURE[f"open-proxy/light/{lang}/{width}x{h}"] = {"scroll0": {"noticeBottom": at0["notice"]["bottom"], "pass": ok0}, "scrollEnd": {"scrollY": end["scrollY"], "noticeBottom": end["notice"]["bottom"], "pass": okEnd},
                                                      "innerHeight": h, "ctaBottomAt0": cta0["bottom"]}
    assert ok0 or okEnd, MEASURE[f"open-proxy/light/{lang}/{width}x{h}"]
    no_overflow(pg)
    ctx.close()


# ------------------------------------------------------------------------------------------------
# 읽기·라이트박스 공통
FIGS_JS = """() => [...document.querySelectorAll('[data-testid="reader-body"] figure.fig')].map(f => {
    const t = f.querySelector('[data-testid="fig-trigger"]'), i = f.querySelector('img'), b = f.querySelector('.fig-expand-badge');
    const cs = getComputedStyle(f), fr = f.getBoundingClientRect();
    const content = { left: fr.left + parseFloat(cs.paddingLeft) + parseFloat(cs.borderLeftWidth), right: fr.right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth) };
    const R = (e) => { if (!e) return null; const r = e.getBoundingClientRect(); return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: r.width, h: r.height }; };
    return { blockId: f.dataset.blockId, kind: f.dataset.kind, page: f.dataset.page, sectionPage: f.closest('section.page').dataset.page,
             trigger: t && { ...R(t), tag: t.tagName, type: t.type, aria: t.getAttribute('aria-label'), forBlock: t.dataset.forBlock },
             img: i && { ...R(i), nw: i.naturalWidth, nh: i.naturalHeight, inTrigger: !!t && t.contains(i) }, badge: b && { ...R(b), hidden: b.getAttribute('aria-hidden'), svgHidden: b.querySelector('svg')?.getAttribute('aria-hidden') },
             content, last: f.lastElementChild.tagName, hasCaption: !!f.querySelector('figcaption'), next: f.nextElementSibling?.dataset.testid, nextKind: f.nextElementSibling?.dataset.entryKind };
})"""
TOP_BLOCK_JS = """() => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.getBoundingClientRect().bottom > 0);
    return e ? { id: e.dataset.blockId, top: e.getBoundingClientRect().top } : null; }"""
LB_JS = """() => {
    const d = document.querySelector('[data-testid="lightbox"]'); if (!d) return null;
    const R = (e) => { if (!e) return null; const r = e.getBoundingClientRect(); return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: r.width, h: r.height }; };
    const q = (t) => d.querySelector(`[data-testid="${t}"]`);
    const st = q('lightbox-stage'), im = q('lightbox-image');
    const btns = ['lightbox-close', 'lightbox-prev', 'lightbox-zoom', 'lightbox-original', 'lightbox-next'].map(t => { const b = q(t); return b && { t, ...R(b), aria: b.getAttribute('aria-label'), text: b.textContent, disabled: b.disabled }; }).filter(Boolean);
    return { open: d.open, modal: d.matches(':modal'), aria: d.getAttribute('aria-label'), parentIsBody: d.parentElement === document.body, tag: d.tagName,
             dataAttrs: d.querySelectorAll('[data-block-id], [data-kind], [data-page]').length,
             counter: q('lightbox-counter').textContent, page: q('lightbox-page').textContent, zoom: q('lightbox-zoom').textContent, caption: q('lightbox-caption')?.textContent ?? null,
             focusInside: d.contains(document.activeElement), active: document.activeElement?.dataset?.testid ?? document.activeElement?.tagName,
             stage: { ...R(st), sw: st.scrollWidth, sh: st.scrollHeight, cw: st.clientWidth, ch: st.clientHeight, sl: st.scrollLeft, stp: st.scrollTop, ai: getComputedStyle(st).alignItems, jc: getComputedStyle(st).justifyContent },
             img: { ...R(im), nw: im.naturalWidth, nh: im.naturalHeight, src: im.getAttribute('src') }, btns, dlg: { ...R(d), sw: d.scrollWidth, cw: d.clientWidth },
             bottom: (() => { const b = d.querySelector('.lb-bottom'); return { sw: b.scrollWidth, cw: b.clientWidth }; })(),
             lock: document.documentElement.getAttribute('data-lightbox'), scrollY, chrome: document.querySelector('[data-testid=app-root]').dataset.chrome, vw: innerWidth, vh: innerHeight };
}"""


def lb(pg):
    return pg.evaluate(LB_JS)


def wait_lb_still(pg):
    """라이트박스 안 애니메이션·전환(열림 페이드·팝·줌 폭)이 끝날 때까지(고정 대기 아님)."""
    pg.wait_for_function("() => { const d = document.querySelector('[data-testid=lightbox]'); return !!d && d.getAnimations({ subtree: true }).every(a => a.playState !== 'running'); }")
    settle_frames(pg, 2)


def wait_figs(pg, n):
    pg.wait_for_function("(n) => { const im = [...document.querySelectorAll('.fig img')]; return im.length === n && im.every(i => i.complete && i.naturalWidth > 0); }", arg=n)


def chrome(pg):
    return pg.evaluate("document.querySelector('[data-testid=app-root]').dataset.chrome")


def trig(pg, i):
    return pg.locator('[data-testid="fig-trigger"]').nth(i)


def scroll_fig(pg, i, y=180):
    pg.evaluate("([i, y]) => { const f = document.querySelectorAll('[data-testid=reader-body] figure.fig')[i]; window.scrollTo(0, window.scrollY + f.getBoundingClientRect().top - y); }", [i, y])
    settle_frames(pg, 3)


def open_lb(pg, i, how="click"):
    t = trig(pg, i)
    if how == "click":
        t.click()
    else:
        t.focus()
        pg.keyboard.press("Enter" if how == "enter" else "Space")
    pg.get_by_test_id("lightbox").wait_for()
    wait_lb_still(pg)


def close_lb(pg, how):
    if how == "close":
        pg.get_by_test_id("lightbox-close").click()
    elif how == "escape":
        pg.keyboard.press("Escape")
    else:  # 스테이지 빈 영역(그림 위쪽 여백)
        s = lb(pg)
        assert s["img"]["top"] - s["stage"]["top"] > 12, s  # 빈 영역이 있어야 한다
        pg.mouse.click(s["stage"]["left"] + s["stage"]["w"] / 2, s["stage"]["top"] + 5)
    pg.get_by_test_id("lightbox").wait_for(state="detached")
    settle_frames(pg, 2)


def opener_focused(pg, block_id):
    return pg.evaluate("(id) => { const a = document.activeElement; return !!a && a.dataset.testid === 'fig-trigger' && a.dataset.forBlock === id; }", block_id)


def same_pos(pg, before, ctx):
    y = pg.evaluate("scrollY")
    tb = pg.evaluate(TOP_BLOCK_JS)
    assert y == before["y"], (ctx, y, before)
    assert tb["id"] == before["top"]["id"] and abs(tb["top"] - before["top"]["top"]) <= 0.5, (ctx, tb, before)


def snap(pg):
    return {"y": pg.evaluate("scrollY"), "top": pg.evaluate(TOP_BLOCK_JS)}


def zoom_width_ok(w, base, z):
    return abs(w - base * z / 100) <= 2


LB_CONTRAST = [
    ("lightbox counter text", '[data-testid="lightbox-counter"]', "text"),
    ("lightbox page text", '[data-testid="lightbox-page"]', "text"),
    ("lightbox caption text", '[data-testid="lightbox-caption"]', "text"),
    ("lightbox zoom button text", '[data-testid="lightbox-zoom"]', "text"),
    ("lightbox next button glyph", '[data-testid="lightbox-next"]', "text"),
    ("lightbox prev button glyph (disabled at first)", '[data-testid="lightbox-prev"]', "text"),
    ("lightbox close icon", '[data-testid="lightbox-close"] svg', "icon"),
    ("lightbox original text", '[data-testid="lightbox-original"]', "text"),
    ("lightbox original arrow icon", '[data-testid="lightbox-original"] svg', "icon"),
    ("lightbox button border", '[data-testid="lightbox-zoom"]', "border"),
    ("lightbox close border", '[data-testid="lightbox-close"]', "border"),
    ("lightbox original border", '[data-testid="lightbox-original"]', "border"),
]
TEXT45 = ("text", "lightbox close icon", "lightbox original arrow icon")  # Q3: 버튼 글자·아이콘 4.5


def check_contrast(rows, ctx):
    assert [r["name"] for r in rows if r.get("missing")] == [], (ctx, rows)
    for r in rows:
        if r.get("disabled"):
            continue  # 면제(수치는 기록)
        need = 4.5 if (r["kind"] == "text" or r["name"] in TEXT45) else 3
        assert r["ratio"] >= need, (ctx, r)


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_t30_k4_k5_k6_k7_k8_k10_k12_k13_k14_k17_real_figure_lightbox(browser, pdf30, theme, lang, width):
    pg = new_page(browser, width, theme, lang)
    doc = open23(pg, pdf30)
    wait_figs(pg, 2)
    wait_toast_gone(pg)
    ctx = (theme, lang, width)
    T = L[lang]
    meas = {}

    # K15(계산값): 새 토큰 8개 = DR-05 §3 (라이트·다크 같은 값)
    got = pg.evaluate("(names) => Object.fromEntries(names.map(n => [n, getComputedStyle(document.documentElement).getPropertyValue(n).trim()]))", list(TOKENS))
    assert {k: v.lower() for k, v in got.items()} == TOKENS, got

    # K4: 그림 가운데·트리거·배지·구조
    figs = pg.evaluate(FIGS_JS)
    assert [(f["page"], f["blockId"].split(":", 1)[1]) for f in figs] == [("2", "p2:b4"), ("4", "p4:b4")], figs  # 기준점(baseline.json)과 같은 블록
    if BASELINE:
        assert [f["blockId"].split(":", 1)[1] for f in BASELINE["390x844"]["figs"]] == ["p2:b4", "p4:b4"]
    for f in figs:
        t, im, b, c = f["trigger"], f["img"], f["badge"], f["content"]
        assert t["tag"] == "BUTTON" and t["type"] == "button" and t["forBlock"] == f["blockId"], (ctx, f)
        assert t["aria"] == T["openAria"].format(page=f["page"]), (ctx, t)
        assert abs((t["left"] + t["right"]) / 2 - (c["left"] + c["right"]) / 2) <= 1, (ctx, t, c)  # 중심 X ±1
        assert im["inTrigger"] and im["w"] <= c["right"] - c["left"] + 0.5, (ctx, im, c)
        assert abs(im["w"] / im["h"] - im["nw"] / im["nh"]) <= 0.02, (ctx, im)  # 비율 유지
        assert abs(b["w"] - 30) <= 1 and abs(b["h"] - 30) <= 1, (ctx, b)
        assert abs(im["right"] - 8 - b["right"]) <= 1 and abs(im["bottom"] - 8 - b["bottom"]) <= 1, (ctx, im, b)  # 그림 상자 안 우하단 8px
        assert b["left"] >= im["left"] and b["top"] >= im["top"], (ctx, im, b)
        assert b["hidden"] == "true" and b["svgHidden"] == "true", (ctx, b)
        assert t["h"] >= 44, (ctx, t)
        assert f["kind"] == "figure" and f["sectionPage"] == f["page"], (ctx, f)
        assert f["next"] == "open-original" and f["nextKind"] == "figure", (ctx, f)  # 출처 칩은 바로 뒤 형제
        if f["hasCaption"]:
            assert f["last"] == "FIGCAPTION", (ctx, f)
    assert any(f["hasCaption"] for f in figs)
    meas["figs"] = [{k: f[k] for k in ("blockId", "page", "trigger", "img", "badge", "content")} for f in figs]
    # 배지 아이콘 대비(DR 기준: 흰 아이콘 대 배지 합성)
    badge_c = pg.evaluate(CONTRAST_JS, [{"name": "badge icon", "sel": ".fig-expand-badge", "kind": "text"}])
    assert badge_c[0]["ratio"] >= 4.5, badge_c
    no_overflow(pg)
    scroll_fig(pg, 0)
    show_chrome(pg)  # 스크롤로 숨었으면 미니 배지로 복귀(표시 상태에서 출발)
    shot(pg, "reader-figure", theme, lang, width)

    # K12: 여기부터 /api/ 요청 0, 로그 증가 0
    base_counts, _ = counts23(pg, doc)
    api = []
    pg.on("request", lambda r: api.append(r.url) if "/api/" in r.url and not is_prefetch_request(r) else None)

    # K5·K10 ④: 트리거 클릭 → 열림(바 토글 없음)
    ch0 = chrome(pg)
    assert ch0 == "shown"
    before = snap(pg)
    cap_idx = next(i for i, f in enumerate(figs) if f["hasCaption"])
    open_lb(pg, 0)
    s = lb(pg)
    assert s["open"] and s["modal"] and s["tag"] == "DIALOG" and s["parentIsBody"] and s["dataAttrs"] == 0, (ctx, s)
    assert s["aria"] == T["aria"] and s["zoom"] == "100%" and s["counter"] == "1 / 2" and s["page"] == T["page"].format(page=figs[0]["page"]), (ctx, s)
    assert s["focusInside"], (ctx, s)
    assert s["lock"] == "open" and s["chrome"] == ch0, (ctx, s)
    assert s["img"]["src"] == pg.evaluate("document.querySelector('.fig img').getAttribute('src')"), s  # 같은 URL
    labels = {b["t"]: b for b in s["btns"]}
    assert labels["lightbox-close"]["aria"] == T["close"] and labels["lightbox-prev"]["aria"] == T["prev"] and labels["lightbox-next"]["aria"] == T["next"], (ctx, labels)
    assert labels["lightbox-zoom"]["aria"] == T["zoomAria"].format(zoom=100), (ctx, labels)
    assert labels["lightbox-original"]["text"] == T["originalShort"].format(page=figs[0]["page"]) and labels["lightbox-original"]["aria"] is None, (ctx, labels)
    assert pg.evaluate("document.querySelector('[data-testid=lightbox-original] svg').getAttribute('aria-hidden')") == "true"
    for b in s["btns"]:
        assert b["w"] >= 44 and b["h"] >= 44, (ctx, b)
    assert labels["lightbox-prev"]["disabled"] and not labels["lightbox-next"]["disabled"], (ctx, labels)
    # 바깥(inert): 독 자리를 눌러도 라이트박스 안 요소가 맞는다
    dock = rect(pg, '[data-testid="reader-dock"]')
    assert pg.evaluate("([x, y]) => document.querySelector('[data-testid=lightbox]').contains(document.elementFromPoint(x, y))", [dock["left"] + dock["w"] / 2, dock["top"] + dock["h"] / 2])
    # K14 ①: 라이트박스 넘침 0, 하단 컨트롤 4개 한 줄·뷰포트 안
    def controls_ok(st, scene):
        row = [b for b in st["btns"] if b["t"] != "lightbox-close"]
        assert len(row) == 4, (ctx, scene, row)
        assert max(b["top"] for b in row) - min(b["top"] for b in row) <= 1, (ctx, scene, row)
        assert all(b["left"] >= 0 and b["right"] <= st["vw"] for b in row), (ctx, scene, row)
        assert st["dlg"]["sw"] <= st["dlg"]["cw"] and st["bottom"]["sw"] <= st["bottom"]["cw"], (ctx, scene, st["dlg"], st["bottom"])
        no_overflow(pg)
    controls_ok(s, "100")
    # 100%: 그림이 스테이지 안에 다 들어간다(가로·세로 넘침 0), 가운데 정렬
    assert s["img"]["w"] <= s["stage"]["w"] + 0.5 and s["img"]["h"] <= s["stage"]["h"] + 0.5 and s["stage"]["sw"] <= s["stage"]["cw"] and s["stage"]["sh"] <= s["stage"]["ch"], (ctx, s)
    assert s["stage"]["ai"] == "center" and s["stage"]["jc"] == "center", s
    w100 = s["img"]["w"]
    meas["lb100"] = {"img": s["img"], "stage": s["stage"]}
    shot(pg, "lightbox-100-first", theme, lang, width)

    # K13: 대비(첫 그림: prev 비활성 수치 기록)
    rows = pg.evaluate(CONTRAST_JS, [{"name": n, "sel": sl, "kind": k} for n, sl, k in LB_CONTRAST if not (n == "lightbox caption text" and not figs[0]["hasCaption"])])
    # 초점 링(키보드 초점): Tab으로 버튼에 초점을 옮겨 :focus-visible 상태에서 잰다
    pg.keyboard.press("Tab")
    pg.wait_for_function("document.activeElement && document.querySelector('[data-testid=lightbox]').contains(document.activeElement) && document.activeElement.matches(':focus-visible')")
    ring = pg.evaluate(CONTRAST_JS, [{"name": "lightbox focus ring", "sel": f'[data-testid="{pg.evaluate("document.activeElement.dataset.testid")}"]', "kind": "outline"}])
    rows += ring
    check_contrast(rows, ctx)
    assert ring[0]["ratio"] >= 3 and ring[0]["fg"] == "#7fa9e8", ring  # DEC-207
    CONTRAST[f"lightbox/{theme}/{lang}/{width}"] = rows + badge_c

    # K6: 줌 버튼으로 100 → 160 → 220 → 100
    for z in (160, 220, 100):
        pg.get_by_test_id("lightbox-zoom").click()
        wait_lb_still(pg)
        s = lb(pg)
        assert s["zoom"] == f"{z}%" and s["btns"][2]["t"] == "lightbox-zoom" and s["btns"][2]["aria"] == T["zoomAria"].format(zoom=z), (ctx, z, s["btns"])
        assert zoom_width_ok(s["img"]["w"], w100, z), (ctx, z, s["img"]["w"], w100)
        assert s["open"] and s["chrome"] == ch0, (ctx, z)  # 버튼 클릭은 닫지 않고 바도 그대로
        if z == 220:
            # 확대하면 가운데 정렬을 풀고 시작점 정렬(Chrome 159는 flex-start를 'flow-start'로 직렬화하기도 한다): 정렬 값이 center가 아니고, 그림 왼쪽·위 끝이 스테이지 시작점에 붙는다
            assert s["stage"]["ai"] not in ("center", "normal") and s["stage"]["jc"] not in ("center", "normal"), (s["stage"]["ai"], s["stage"]["jc"])
            assert abs(s["img"]["left"] - s["stage"]["left"]) <= 1 and abs(s["img"]["top"] - s["stage"]["top"]) <= 1, (ctx, s["img"], s["stage"])
            assert s["img"]["left"] >= s["stage"]["left"] - 1 and s["img"]["top"] >= s["stage"]["top"] - 1, (ctx, s)  # 왼쪽·위 끝 보임(스크롤 0)
            shot(pg, "lightbox-220", theme, lang, width)
            controls_ok(s, "220")
            # 스테이지 스크롤로 오른쪽·아래 끝에 닿는다
            pg.evaluate("() => { const s = document.querySelector('[data-testid=lightbox-stage]'); s.scrollLeft = s.scrollWidth; s.scrollTop = s.scrollHeight; }")
            settle_frames(pg, 2)
            e = lb(pg)
            assert e["stage"]["sw"] > e["stage"]["cw"], e["stage"]
            assert abs(e["img"]["right"] - e["stage"]["right"]) <= 1 and e["img"]["bottom"] <= e["stage"]["bottom"] + 1, (ctx, e["img"], e["stage"])
            # K10 ②: 220% 스크롤 끝에서 휠을 더 굴려도 문서 scrollY 변화 0
            y0 = pg.evaluate("scrollY")
            pg.mouse.move(e["stage"]["left"] + e["stage"]["w"] / 2, e["stage"]["top"] + e["stage"]["h"] / 2)
            pg.mouse.wheel(0, 600)
            pg.mouse.wheel(400, 0)
            settle_frames(pg, 6)
            assert pg.evaluate("scrollY") == y0, ctx
        if z == 160:
            shot(pg, "lightbox-160", theme, lang, width)
    # 그림 탭으로 100 → 160 → 220 → 100
    for z in (160, 220, 100):
        pg.get_by_test_id("lightbox-image").click(position={"x": 4, "y": 4})
        wait_lb_still(pg)
        s = lb(pg)
        assert s["open"] and s["zoom"] == f"{z}%" and zoom_width_ok(s["img"]["w"], w100, z), (ctx, z, s["zoom"], s["img"]["w"])
        assert s["chrome"] == ch0, (ctx, "image tap")
    # K10 ②: 100%에서 스테이지 위 휠 → 문서 scrollY 변화 0
    y0 = pg.evaluate("scrollY")
    pg.mouse.move(s["stage"]["left"] + s["stage"]["w"] / 2, s["stage"]["top"] + 8)
    pg.mouse.wheel(0, 600)
    settle_frames(pg, 6)
    assert pg.evaluate("scrollY") == y0, ctx

    # K7: › → 4쪽, ‹ → 2쪽, → / ← 키. 넘기면 100%로, 경계 버튼 비활성, scrollY 변화 0
    pg.get_by_test_id("lightbox-zoom").click()
    wait_lb_still(pg)
    pg.get_by_test_id("lightbox-next").click()
    wait_lb_still(pg)
    s = lb(pg)
    assert (s["counter"], s["page"], s["zoom"]) == ("2 / 2", T["page"].format(page=figs[1]["page"]), "100%"), (ctx, s)
    labels = {b["t"]: b for b in s["btns"]}
    assert labels["lightbox-next"]["disabled"] and not labels["lightbox-prev"]["disabled"], (ctx, labels)
    assert labels["lightbox-original"]["text"] == T["originalShort"].format(page=figs[1]["page"])
    assert s["focusInside"], (ctx, "focus stays inside after the edge disables the pressed button", s["active"])
    shot(pg, "lightbox-100-last", theme, lang, width)
    pg.keyboard.press("ArrowLeft")
    wait_lb_still(pg)
    assert lb(pg)["counter"] == "1 / 2"
    pg.get_by_test_id("lightbox-zoom").click()
    pg.keyboard.press("ArrowRight")
    wait_lb_still(pg)
    s = lb(pg)
    assert (s["counter"], s["zoom"]) == ("2 / 2", "100%"), s
    pg.get_by_test_id("lightbox-prev").click()
    wait_lb_still(pg)
    s = lb(pg)
    assert s["counter"] == "1 / 2" and s["chrome"] == ch0 and s["scrollY"] == before["y"], (ctx, s)
    if cap_idx == 0:
        assert s["caption"] == pg.evaluate("document.querySelectorAll('[data-testid=reader-body] figure.fig')[0].querySelector('figcaption').textContent"), s
        shot(pg, "lightbox-caption", theme, lang, width)

    # K8: ✕ 로 닫기 → 처음 연 트리거로 초점, 스크롤·상단 블록 그대로, 잠금 해제
    close_lb(pg, "close")
    assert opener_focused(pg, figs[0]["blockId"]), ctx
    same_pos(pg, before, (ctx, "close"))
    assert pg.evaluate("document.documentElement.hasAttribute('data-lightbox')") is False
    assert chrome(pg) == ch0
    # Enter로 열고 넘긴 뒤 Escape → 처음 연 트리거
    open_lb(pg, 0, "enter")
    assert lb(pg)["focusInside"]
    pg.keyboard.press("ArrowRight")
    wait_lb_still(pg)
    close_lb(pg, "escape")
    assert opener_focused(pg, figs[0]["blockId"]), ctx
    same_pos(pg, before, (ctx, "escape"))
    # Space로 열고 220%로 확대한 뒤 넘기고 → 빈 영역 탭으로 닫기
    open_lb(pg, 0, "space")
    pg.get_by_test_id("lightbox-zoom").click()
    pg.get_by_test_id("lightbox-zoom").click()
    wait_lb_still(pg)
    pg.get_by_test_id("lightbox-next").click()
    wait_lb_still(pg)
    close_lb(pg, "stage")
    assert opener_focused(pg, figs[0]["blockId"]), ctx
    same_pos(pg, before, (ctx, "stage"))
    assert chrome(pg) == ch0, ctx

    # K10 ③: 숨김 상태에서 출발 → 트리거·그림 탭·버튼·닫기 뒤에도 숨김 그대로
    wheel(pg, 200)
    wait_hidden_geometry(pg)
    scroll_fig(pg, 1, 300)
    wait_hidden_geometry(pg)
    before_h = snap(pg)
    trig(pg, 1).click()
    pg.get_by_test_id("lightbox").wait_for()
    wait_lb_still(pg)
    assert lb(pg)["chrome"] == "hidden" and lb(pg)["counter"] == "2 / 2"
    pg.get_by_test_id("lightbox-image").click(position={"x": 4, "y": 4})
    pg.get_by_test_id("lightbox-prev").click()
    wait_lb_still(pg)
    assert lb(pg)["chrome"] == "hidden"
    close_lb(pg, "close")
    assert chrome(pg) == "hidden" and opener_focused(pg, figs[1]["blockId"]), ctx
    same_pos(pg, before_h, (ctx, "hidden"))

    # K12: 조작 전체 동안 /api/ 요청 0, 로그 증가 0
    after_counts, _ = counts23(pg, doc)
    assert api == [], (ctx, api)
    assert_user_unchanged(base_counts, after_counts, ctx)
    meas["w100"] = w100
    MEASURE[f"lightbox/{theme}/{lang}/{width}"] = meas
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
def test_t30_k7_k9_k10_k12_real_album_three_figures_end_of_document_and_original(browser, pdf30, width):
    """6–10쪽까지 준비하면 앨범 3장(4쪽 → 8쪽). 문서 끝(마지막 그림)에서 닫기 3종 뒤 scrollY 변화 0.
    원본 연결: 닫히고 그 그림의 쪽(4쪽, 넘긴 뒤면 넘긴 쪽)이 열리며, 읽기로 돌아가면 그 그림 블록이 뷰포트 안. 변환 0."""
    pg = new_page(browser, width, "light", "ko")
    doc = open23(pg, pdf30)
    wait_figs(pg, 2)
    wait_toast_gone(pg)
    next_segment_to_10(pg)  # 사본 6–10쪽(세션 첫 회만 실제 변환)
    wait_figs(pg, 3)
    wait_toast_gone(pg)  # 토스트가 없으면 바로 통과(detached)
    figs = pg.evaluate(FIGS_JS)
    assert [f["page"] for f in figs] == ["2", "4", "8"], figs
    base_counts, _ = counts23(pg, doc)
    api = []
    pg.on("request", lambda r: api.append(r.url) if "/api/" in r.url and not is_prefetch_request(r) else None)

    # 4쪽 그림에서 열어 → 8쪽으로
    scroll_fig(pg, 1)
    open_lb(pg, 1)
    s = lb(pg)
    assert s["counter"] == "2 / 3" and not any(b["disabled"] for b in s["btns"] if b["t"] in ("lightbox-prev", "lightbox-next")), s
    pg.get_by_test_id("lightbox-next").click()
    wait_lb_still(pg)
    s = lb(pg)
    assert (s["counter"], s["page"]) == ("3 / 3", "8쪽"), s
    close_lb(pg, "escape")

    # 문서 끝 가까이(마지막 그림이 보이는 맨 아래)에서 닫기 3종
    pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    settle_frames(pg, 4)
    pg.wait_for_function("Math.abs(scrollY - (document.documentElement.scrollHeight - innerHeight)) < 1")
    last = pg.evaluate("(() => { const f = [...document.querySelectorAll('[data-testid=reader-body] figure.fig')][2].getBoundingClientRect(); return [f.top, f.bottom, innerHeight]; })()")
    if not (last[1] > 0 and last[0] < last[2]):
        scroll_fig(pg, 2, 120)  # 문서 끝에서 마지막 그림이 안 보이면 그림이 보이는 가장 아래쪽 위치로
    for how in ("close", "escape", "stage"):
        before = snap(pg)
        trig(pg, 2).click()
        pg.get_by_test_id("lightbox").wait_for()
        wait_lb_still(pg)
        assert lb(pg)["counter"] == "3 / 3"
        pg.get_by_test_id("lightbox-zoom").click()
        pg.get_by_test_id("lightbox-prev").click()
        wait_lb_still(pg)
        close_lb(pg, how)
        same_pos(pg, before, (width, "end", how))
        assert opener_focused(pg, figs[2]["blockId"]), how
    MEASURE[f"end-of-doc/{width}"] = {"scrollY": pg.evaluate("scrollY"), "max": pg.evaluate("document.documentElement.scrollHeight - innerHeight")}

    # K9: 4쪽 그림에서 원본 연결 → 4쪽, 복귀 시 그 그림 블록이 뷰포트 안
    for start, nav, want in ((1, 0, "4"), (0, 1, "4")):
        scroll_fig(pg, start)
        open_lb(pg, start)
        for _ in range(nav):
            pg.get_by_test_id("lightbox-next").click()
            wait_lb_still(pg)
        assert lb(pg)["page"] == f"{want}쪽"
        assert pg.get_by_test_id("lightbox-original").inner_text().strip() == f"원본 {want}쪽"
        pg.get_by_test_id("lightbox-original").click()
        pg.get_by_test_id("lightbox").wait_for(state="detached")
        pg.get_by_test_id("original-view").wait_for()
        pg.wait_for_function(f"document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '{want}'", timeout=60_000)
        assert want in pg.get_by_test_id("original-page").inner_text(), pg.get_by_test_id("original-page").inner_text()
        assert pg.evaluate("document.documentElement.hasAttribute('data-lightbox')") is False
        pg.get_by_test_id("back-to-reader").click()
        pg.get_by_test_id("screen-reader").wait_for()
        pg.wait_for_function("(id) => { const e = [...document.querySelectorAll('[data-testid=reader-body] figure.fig')].find(x => x.dataset.blockId === id); if (!e) return false; const r = e.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }", arg=figs[1]["blockId"])
        settle_frames(pg, 3)
        r = pg.evaluate("(id) => { const e = [...document.querySelectorAll('[data-testid=reader-body] figure.fig')].find(x => x.dataset.blockId === id).getBoundingClientRect(); return [e.top, e.bottom, innerHeight]; }", figs[1]["blockId"])
        assert r[0] >= 0 and r[0] < r[2], r  # 그림 블록이 뷰포트 안

    after_counts, _ = counts23(pg, doc)
    assert [u for u in api] == [], api  # 원본 왕복은 로컬 PDF(PDF.js), 서버 요청 0
    assert_user_unchanged(base_counts, after_counts)
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_t30_k11_k17_real_selection_bar_cleared_by_trigger(browser, pdf30, theme, lang, width):
    pg = new_page(browser, width, theme, lang)
    open23(pg, pdf30)
    wait_figs(pg, 2)
    wait_toast_gone(pg)
    n0 = dock_bookmark_count(pg)
    # 그림 바로 앞 문단을 선택해 막대를 띄운 뒤(독 자리 교체) 그 그림의 트리거를 누른다
    pid = pg.evaluate("""() => { const f = document.querySelectorAll('[data-testid=reader-body] figure.fig')[0]; const ps = [...document.querySelectorAll('[data-testid=reader-body] p[data-kind=paragraph]')];
        return ps.filter(p => p.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING).pop().dataset.blockId; }""")
    select_paragraph(pg, pid, center=False)
    scroll_fig(pg, 0, 160)
    assert pg.get_by_test_id("bookmark-selection-bar").is_visible()
    trig(pg, 0).click()
    pg.get_by_test_id("lightbox").wait_for()
    pg.get_by_test_id("bookmark-selection-bar").wait_for(state="detached")
    wait_lb_still(pg)
    assert pg.evaluate("getSelection().isCollapsed || getSelection().rangeCount === 0")
    shot(pg, "lightbox-from-selection", theme, lang, width)
    close_lb(pg, "close")
    assert pg.get_by_test_id("bookmark-selection-bar").count() == 0
    pg.wait_for_function("() => { const d = document.querySelector('[data-testid=reader-dock]'); return !!d && d.getBoundingClientRect().bottom <= innerHeight - 11.5; }")
    assert dock_bookmark_count(pg) == n0
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------
MOTION_JS = """() => { const d = document.querySelector('[data-testid=lightbox]'), i = document.querySelector('[data-testid=lightbox-image]');
    const a = getComputedStyle(d), b = getComputedStyle(i);
    return { dlgName: a.animationName, dlgDur: a.animationDuration, imgName: b.animationName, imgDur: b.animationDuration, imgEase: b.animationTimingFunction,
             trProp: b.transitionProperty, trDur: b.transitionDuration }; }"""


@pytest.mark.parametrize("width", [390, 360])
def test_t30_k14_real_reduced_motion_and_extreme_reading_settings(browser, pdf30, width):
    """④ reduced-motion: 대화상자·그림 animation-name none, 줌 transition 0s. 기본: 180·200·180ms.
    ③ 극단 읽기 설정(16px·1.4·sans / 24px·2.0·serif)에서 라이트박스 레이아웃이 같다(읽기 변수 상속 0)."""
    layouts = {}
    for motion, combo in (("no-preference", ("sans", "16", "1.4")), ("reduce", ("serif", "24", "2"))):
        ctx = browser.new_context(viewport={"width": width, "height": SIZES[width]}, color_scheme="light", reduced_motion=motion)
        ctx.add_init_script(f"try {{ localStorage.setItem('flowreader.font', '{combo[0]}'); localStorage.setItem('flowreader.fontSizePx', '{combo[1]}'); localStorage.setItem('flowreader.lineHeight', '{combo[2]}'); }} catch (e) {{}}")
        pg = ctx.new_page()
        pg.set_default_timeout(60_000)
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(URL)
        pg.get_by_test_id("app-root").wait_for()
        open23(pg, pdf30)
        wait_figs(pg, 2)
        rv = pg.evaluate("getComputedStyle(document.querySelector('[data-testid=reader-body]')).fontSize")
        assert rv == f"{combo[1]}px", rv  # 읽기 설정 적용 확인
        scroll_fig(pg, 0)
        trig(pg, 0).click()
        pg.get_by_test_id("lightbox").wait_for()
        m = pg.evaluate(MOTION_JS)
        if motion == "reduce":
            assert m["dlgName"] == "none" and m["imgName"] == "none" and m["trDur"] == "0s", m
        else:
            assert (m["dlgName"], m["dlgDur"]) == ("lb-fade", "0.18s"), m
            assert (m["imgName"], m["imgDur"]) == ("lb-pop", "0.2s") and m["imgEase"] == "cubic-bezier(0.22, 1, 0.36, 1)", m
            assert "width" in m["trProp"] and m["trDur"] == "0.18s", m
        wait_lb_still(pg)
        s = lb(pg)
        fonts = pg.evaluate("[...document.querySelectorAll('[data-testid=lightbox] *')].map(e => getComputedStyle(e).fontFamily + '|' + getComputedStyle(e).fontSize + '|' + getComputedStyle(e).lineHeight)")
        layouts[motion] = {"btns": [(b["t"], round(b["left"], 1), round(b["top"], 1), round(b["w"], 1), round(b["h"], 1)) for b in s["btns"]],
                           "stage": (round(s["stage"]["top"], 1), round(s["stage"]["h"], 1)), "img": (round(s["img"]["w"], 1), round(s["img"]["h"], 1)), "fonts": fonts}
        MEASURE[f"motion/{motion}/{width}"] = {"motion": m, "combo": combo, "layout": {k: v for k, v in layouts[motion].items() if k != "fonts"}}
        no_overflow(pg)
        close_lb(pg, "close")
        assert errors == []
        ctx.close()
    a, b = layouts["no-preference"], layouts["reduce"]
    assert a["btns"] == b["btns"] and a["stage"] == b["stage"] and a["img"] == b["img"] and a["fonts"] == b["fonts"], (a, b)
