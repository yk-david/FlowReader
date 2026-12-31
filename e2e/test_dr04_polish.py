"""T29 · DR-04 e2e (R: 실제 서버 + 실제 Docling + 시스템 Chrome). `-k t29`로 단독 실행한다.

판정 대상(docs/tasks/T29.md): K1 세로 가운데(16:9 슬라이드·A4 세로), K2 탭 지면 이동 0, K3 확대 스크롤, K4 지면·스테이지,
K5 문서 없는 원본, K6 상태 알림 시각 숨김과 상태 표시 대응표(DEC-199), K7 미니 배지 경량 칩, K8 토큰·토스트 대비,
K9 숨김 이동량, K10 reduced-motion, K11 넘침, K15 스크린샷.
16:9 입력은 실행 중 reportlab으로 960x540pt 2쪽 텍스트 PDF를 pytest 임시 폴더에 만든다(커밋·samples 변경 0, DEC-200).
A4 세로 입력은 samples/sample-11p.pdf 4쪽(T23 사본과 같은 바이트 → 같은 documentId, 세션 첫 회만 실제 변환).
증거: docs/evidence/T29/ (measure.json, contrast.json, shots/*.png). Git 제외.
C-09: 서버는 세션당 1회 기동이라 로그 단언은 시작 스냅샷과의 차이로 쓴다. 16:9 문서는 이 파일만 연다.
"""
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

import test_t25_auth_retention as t25
from conftest import bar_toggle, open_sheet, close_sheet, settle_frames
from test_dr03_immersive import (
    CANVAS_EDGE_JS,
    COPY_SUFFIX,
    ENVS,
    SIZES,
    URL,
    VISIBLE_FIXED_JS,
    counts23,
    enter_original_page,
    fixed_rect,
    hex_to_rgb,
    new_page,
    no_overflow,
    open23,
    orig_state,
    wait_hidden_geometry,
    wait_orig_hidden,
    wait_orig_shown,
    wait_shown_geometry,
    wait_toast_gone,
    wheel,
)
from test_t14_design import CONTRAST_JS
from prefetch_rules import assert_user_unchanged, is_prefetch_request

# 비밀번호 화면(K6)은 T25와 같은 별도 서버 구성(8011, 빌드 결과 정적 서빙)을 쓴다
auth_server = t25.auth_server
static_dist = t25.static_dist

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "docs" / "evidence" / "T29"
SHOTS = EVID / "shots"
MEASURE = {}
CONTRAST = {}
# T24 기록(docs/tasks/T29.md K4): 라이트 원본 4쪽 스테이지 가시 높이
T24_STAGE = {390: 792, 360: 748}
CENTER_TOL = 20  # DR-04 §9 ①
DICT = {
    "ko": {"uploading": "파일을 여는 중", "preparing": "{r} 준비 중", "done": "{r} 준비 완료", "failed": "{r} 준비 실패.",
           "failedMore": "{r} 준비 실패. 앞 구간은 계속 읽을 수 있습니다. 다시 시도해 주세요.",
           "parse_failed": "본문을 변환하지 못했습니다. 같은 파일을 다시 선택하거나 다른 파일을 선택해 주세요.",
           "added": "{p}쪽 북마크를 추가했습니다.", "removed": "{p}쪽 북마크를 해제했습니다.", "status": "상태 알림",
           "noFile": "원본 PDF가 열려 있지 않습니다. 문서 열기 화면에서 파일을 선택해 주세요.", "miniAria": "현재 {p}쪽, 메뉴 열기",
           "authRequired": "이 FlowReader를 쓰려면 공유 비밀번호를 입력해야 합니다.", "authFailed": "비밀번호가 맞지 않습니다. 다시 입력해 주세요."},
    "en": {"uploading": "Opening the file", "preparing": "{r} preparing", "done": "{r} ready", "failed": "{r} failed.",
           "failedMore": "{r} failed. You can keep reading the earlier segments. Please try again.",
           "parse_failed": "Could not convert the text. Choose the same file again or choose another file.",
           "added": "Bookmark added on page {p}.", "removed": "Bookmark removed on page {p}.", "status": "Status announcements",
           "noFile": "The original PDF is not open. Choose a file on the Open document screen.", "miniAria": "Page {p}, open menu",
           "authRequired": "This FlowReader requires the shared password.", "authFailed": "The password is incorrect. Please enter it again."},
}
RANGE = {"ko": "{a}–{b}쪽", "en": "Pages {a}–{b}"}
# 원본 화면에 없어야 하는 조작부(문서 없음, DR-04 권장안 ①)
NO_FILE_GONE = ("original-pill", "original-pill-page", "zoom-fit", "zoom-in", "zoom-out", "zoom-level", "page-prev", "page-next")
# 기준점(docs/evidence/T29/apply/baseline.json): 화면별 [aria-live]·[role=status] 수, .toast 계산 배경
BASE_COUNTS = {"open": (1, 1), "reader": (1, 1), "original": (2, 1)}
BASE_TOAST_BG = {"light": "rgba(27, 29, 33, 0.82)", "dark": "rgba(38, 41, 45, 0.92)"}
PILL_GLASS = {"light": "rgba(27, 29, 33, 0.72)", "dark": "rgba(38, 41, 45, 0.85)"}  # DR-04 §3
TOAST_GLASS = {"light": "rgba(27, 29, 33, 0.82)", "dark": "rgba(38, 41, 45, 0.92)"}  # DEC-198


def rng(lang, a, b):
    return RANGE[lang].format(a=a, b=b)


@pytest.fixture(scope="module", autouse=True)
def _evidence29():
    SHOTS.mkdir(parents=True, exist_ok=True)
    MEASURE.clear()
    CONTRAST.clear()
    yield
    if MEASURE:
        (EVID / "measure.json").write_text(json.dumps(dict(sorted(MEASURE.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if CONTRAST:
        out = {"method": "WCAG 2.x relative luminance; background = alpha-composited ancestor backgrounds over the page background (CONTRAST_JS of T14). text 4.5",
               "results": dict(sorted(CONTRAST.items()))}
        (EVID / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture()
def browser(servers):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


@pytest.fixture(scope="module")
def a4_pdf(tmp_path_factory):
    p = tmp_path_factory.mktemp("t29a4") / "sample-11p.pdf"
    p.write_bytes((ROOT / "samples" / "sample-11p.pdf").read_bytes() + COPY_SUFFIX)
    return p


@pytest.fixture(scope="module")
def slide_pdf(tmp_path_factory):
    """16:9 가로 슬라이드 960x540pt, 2쪽, 텍스트층 있음(자체 제작, 실행 중 생성, DEC-200). invariant=1로 바이트가 매번 같다."""
    from reportlab.pdfgen import canvas  # 설치하지 않는다(이미 있는 reportlab만 사용)

    p = tmp_path_factory.mktemp("t29slide") / "slide-16x9.pdf"
    c = canvas.Canvas(str(p), pagesize=(960, 540), invariant=1)
    for n in (1, 2):
        c.setFont("Helvetica-Bold", 30)
        c.drawString(60, 460, f"Wide slide {n}: reading test")
        c.setFont("Helvetica", 18)
        y = 400
        for i in range(6):
            c.drawString(60, y, f"Slide {n} line {i + 1}. This landscape page checks vertical centering in the original view.")
            y -= 34
        c.showPage()
    c.save()
    return p


def shot(pg, name):
    pg.screenshot(path=str(SHOTS / f"{name}.png"))


ORIG_GEOM_JS = """() => { const c = document.querySelector('[data-testid=original-canvas]').getBoundingClientRect();
    const cv = document.querySelector('[data-testid=original-canvas]'), s = document.querySelector('.orig-scroll'), sr = s.getBoundingClientRect();
    const t = document.querySelector('.orig-top').getBoundingClientRect(), p = document.querySelector('[data-testid=original-pill]').getBoundingClientRect();
    const main = getComputedStyle(document.querySelector('main[data-testid=screen-original]'));
    const vh = innerHeight;
    return { canvas: { top: c.top, bottom: c.bottom, left: c.left, right: c.right, w: c.width, h: c.height, center: c.top + c.height / 2,
                       styleW: parseFloat(cv.style.width), styleH: parseFloat(cv.style.height) },
             viewportCenter: vh / 2, vh, vw: document.documentElement.clientWidth, topBar: { top: t.top, bottom: t.bottom }, pill: { top: p.top, bottom: p.bottom },
             stage: { top: sr.top, bottom: sr.bottom, left: sr.left, right: sr.right, visible: Math.max(0, Math.min(vh, sr.bottom) - Math.max(0, sr.top)),
                      scrollLeft: s.scrollLeft, scrollWidth: s.scrollWidth, clientWidth: s.clientWidth, bg: getComputedStyle(s).backgroundColor,
                      display: getComputedStyle(s).display, paddingTop: getComputedStyle(s).paddingTop, paddingBottom: getComputedStyle(s).paddingBottom },
             mainPaddingTop: main.paddingTop, panel: getComputedStyle(document.documentElement).getPropertyValue('--panel').trim(),
             pillTransform: getComputedStyle(document.querySelector('[data-testid=original-pill]')).transform,
             scrollY: window.scrollY, zoom: document.querySelector('[data-testid=zoom-level]').textContent }; }"""

LIVE_JS = """() => { const e = document.querySelector('[data-testid=live-region]'), r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return { w: r.width, h: r.height, clip: cs.clip, position: cs.position, overflow: cs.overflow, role: e.getAttribute('role'), live: e.getAttribute('aria-live'),
             label: e.getAttribute('aria-label'), text: e.textContent,
             ariaLive: document.querySelectorAll('[aria-live]').length, roleStatus: document.querySelectorAll('[role="status"]').length }; }"""

# 화면 맨 아래 띠(뷰포트 아래 60px)에 알림 글자와 같은 글자를 가진 보이는 글자 요소가 있는지(live-region 자신 제외)
BOTTOM_TEXT_JS = """(txt) => { if (!txt) return []; const vh = innerHeight, out = [];
    for (const e of document.querySelectorAll('body *')) { if (e.closest('[data-testid=live-region]') || e.children.length) continue;
        const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2 || r.bottom <= vh - 60 || r.top >= vh) continue;
        if (e.textContent.trim() && txt.includes(e.textContent.trim())) out.push(e.dataset.testid || e.className || e.tagName); }
    return out; }"""


def wait_rendered(pg, n):
    pg.wait_for_function(f"document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '{n}'", timeout=60_000)


def check_live(pg, lang, screen):
    """K6: 알림 영역은 1x1 이하·clip, role·aria-live·aria-label 유지, 화면별 수 = 기준점. 맨 아래 같은 글자 노출 0."""
    lv = pg.evaluate(LIVE_JS)
    assert lv["w"] <= 1 and lv["h"] <= 1 and lv["clip"] in ("rect(0px, 0px, 0px, 0px)", "rect(0px 0px 0px 0px)") and lv["position"] == "absolute", lv
    assert lv["role"] == "status" and lv["live"] == "polite" and lv["label"] == DICT[lang]["status"], lv
    assert (lv["ariaLive"], lv["roleStatus"]) == BASE_COUNTS[screen], (screen, lv)
    assert pg.evaluate(BOTTOM_TEXT_JS, lv["text"].strip()) == [], (screen, lv["text"])
    return lv


def live_text(pg):
    return pg.get_by_test_id("live-region").text_content().strip()


def pump_until(pg, held, n=1, tries=400):
    """route 핸들러는 Playwright 이벤트 처리 중에 돈다: 가벼운 evaluate로 이벤트를 처리하며 요청이 잡힐 때까지(고정 대기 없음)."""
    for _ in range(tries):
        if len(held) >= n:
            return
        pg.evaluate("1")
    raise AssertionError("request was not intercepted")


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["slide", "a4"])
@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_t29_k1_k2_k4_k9_k11_k15_real_original_vertical_center_no_jump_stage(browser, a4_pdf, slide_pdf, theme, lang, width, kind):
    pg = new_page(browser, width, theme, lang)
    pdf, page_no = (slide_pdf, 1) if kind == "slide" else (a4_pdf, 4)
    doc = open23(pg, pdf)
    base, ev0 = counts23(pg, doc)
    if kind == "slide":  # 16:9 입력 첫 변환은 열기 때 1회만(이 파일만 여는 문서), 1–2쪽만
        assert base["parse"] == 1 and base["prefetched"] == [], base
        assert all(set(e["processedPages"]) <= {1, 2} for e in ev0 if e["event"] == "parse"), ev0
    enter_original_page(pg, page_no)
    tag = f"{kind}-{theme}-{lang}-{width}"
    m = {}

    # K1: 표시 상태 100%, 캔버스 중심 - 뷰포트 중심 ±20, 위 끝 >= 상단 1줄 아래 끝, 아래 끝 <= 필 위 끝
    g = pg.evaluate(ORIG_GEOM_JS)
    assert g["zoom"] == "100%" and orig_state(pg) == "shown", g
    d = g["canvas"]["center"] - g["viewportCenter"]
    assert abs(d) <= CENTER_TOL, g
    assert g["canvas"]["top"] >= g["topBar"]["bottom"] - 0.5 and g["canvas"]["bottom"] <= g["pill"]["top"] + 0.5, g
    assert abs(g["canvas"]["w"] - g["canvas"]["styleW"]) <= 0.5 and abs(g["canvas"]["h"] - g["canvas"]["styleH"]) <= 0.5, g  # 늘림 0
    assert abs(g["canvas"]["left"] - g["stage"]["left"]) <= 0.5, g  # 가로는 왼쪽 시작
    m["shown100"] = {**g, "centerMinusViewportCenter": round(d, 2)}
    # K4: main 위쪽 패딩 0, 스테이지 배경 --panel, 캔버스 가장자리 #ffffff(다크 포함), 가시 높이 기록(T24 비교)
    assert g["mainPaddingTop"] == "0px", g
    assert g["stage"]["bg"] == hex_to_rgb(g["panel"]), g
    edge = pg.evaluate(CANVAS_EDGE_JS)
    assert edge["samples"] == ["#ffffff"] * 5 and edge["css"] == "rgb(255, 255, 255)", edge
    m["stageVisible"] = {"now": g["stage"]["visible"], "t24": T24_STAGE[width], "diff": round(g["stage"]["visible"] - T24_STAGE[width], 1)}
    no_overflow(pg)
    shot(pg, f"original-{tag}-100-shown")

    # K2: 1회 탭 → 숨김, 캔버스 top 변화 0(±0.5), 상단 1줄·필 뷰포트 밖. 다시 탭 → 복귀, top 변화 0
    cv = pg.get_by_test_id("original-canvas")
    box = cv.bounding_box()
    cv.click(position={"x": box["width"] / 2, "y": box["height"] / 2})
    wait_orig_hidden(pg)
    h = pg.evaluate(ORIG_GEOM_JS)
    assert abs(h["canvas"]["top"] - g["canvas"]["top"]) <= 0.5, (g["canvas"], h["canvas"])
    assert h["topBar"]["bottom"] <= 0 and h["pill"]["top"] >= h["vh"], h  # K9: 숨김 시 필 위 끝 >= 뷰포트 높이(잔상 0)
    m["hidden100"] = {"canvasTop": h["canvas"]["top"], "topBarBottom": h["topBar"]["bottom"], "pillTop": h["pill"]["top"], "pillTransform": h["pillTransform"]}
    no_overflow(pg)
    shot(pg, f"original-{tag}-100-hidden")
    cv.click(position={"x": box["width"] / 2, "y": box["height"] / 2})
    wait_orig_shown(pg)
    s2 = pg.evaluate(ORIG_GEOM_JS)
    assert abs(s2["canvas"]["top"] - g["canvas"]["top"]) <= 0.5, (g["canvas"], s2["canvas"])
    # T24 K4 회귀: 버튼 위 클릭은 토글하지 않는다, 숨김 중 상단 1줄 키보드 초점 → 복귀
    for i in ("page-next", "page-prev"):
        pg.get_by_test_id(i).click()
        wait_rendered(pg, page_no + 1 if i == "page-next" else page_no)
        assert orig_state(pg) == "shown", i
    cv = pg.get_by_test_id("original-canvas")
    cv.click(position={"x": box["width"] / 2, "y": box["height"] / 2})
    wait_orig_hidden(pg)
    pg.focus(".orig-scroll")
    pg.keyboard.press("Shift+Tab")
    assert pg.evaluate("document.activeElement.dataset.testid") == "back-to-reader"
    wait_orig_shown(pg)

    # K15: 200% 표시·숨김 스크린샷(K3은 별도 테스트에서 판정)
    pg.get_by_test_id("zoom-in").click()
    pg.get_by_test_id("zoom-in").click()
    pg.get_by_test_id("zoom-in").click()
    pg.wait_for_function("document.querySelector('[data-testid=zoom-level]').textContent === '200%'")
    wait_rendered(pg, page_no)
    g2 = pg.evaluate(ORIG_GEOM_JS)
    box_h = g2["vh"] - 52 - 76  # 콘텐츠 상자(위 52px·아래 76px, safe-area 0)
    if g2["canvas"]["h"] > box_h:  # 상자보다 크면 위 끝 52(스크롤 0)
        assert g2["scrollY"] == 0 and abs(g2["canvas"]["top"] - 52) <= 1, g2
    else:  # 작으면 여전히 가운데
        assert abs(g2["canvas"]["center"] - g2["viewportCenter"]) <= CENTER_TOL and g2["canvas"]["top"] >= 52 - 0.5, g2
    no_overflow(pg)
    shot(pg, f"original-{tag}-200-shown")
    pg.get_by_test_id("original-canvas").click(position={"x": 40, "y": 40})
    wait_orig_hidden(pg)
    h2 = pg.evaluate(ORIG_GEOM_JS)
    assert abs(h2["canvas"]["top"] - g2["canvas"]["top"]) <= 0.5, (g2["canvas"], h2["canvas"])
    assert h2["pill"]["top"] >= h2["vh"], h2
    shot(pg, f"original-{tag}-200-hidden")
    m["zoom200"] = {"shownCanvasTop": g2["canvas"]["top"], "hiddenCanvasTop": h2["canvas"]["top"], "canvasH": g2["canvas"]["h"]}

    # Q-UI-CACHE-1: 원본 왕복·쪽 이동·확대·탭 동안 변환 로그 증가 0
    pg.get_by_test_id("original-canvas").click(position={"x": 40, "y": 40})
    wait_orig_shown(pg)
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("screen-reader").wait_for()
    c1, _ = counts23(pg, doc)
    assert_user_unchanged(base, c1)
    assert pg.page_errors == []
    MEASURE[f"k1-{tag}"] = m
    pg.context.close()


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
def test_t29_k3_real_zoom_scroll_top_52_covers_top_band_no_stretch_no_left_clip(browser, a4_pdf, slide_pdf, width):
    pg = new_page(browser, width, "light", "ko")
    doc = open23(pg, a4_pdf)
    base, _ = counts23(pg, doc)
    enter_original_page(pg, 4)
    res = {}
    steps = {"150%": 2, "200%": 1, "400%": 2}  # 100 → 125 → 150 → 200 → 300 → 400
    for z, clicks in steps.items():
        for _ in range(clicks):
            pg.get_by_test_id("zoom-in").click()
        pg.wait_for_function(f"document.querySelector('[data-testid=zoom-level]').textContent === '{z}'")
        wait_rendered(pg, 4)
        pg.evaluate("window.scrollTo(0, 0)")
        settle_frames(pg, 2)
        g = pg.evaluate(ORIG_GEOM_JS)
        assert g["scrollY"] == 0 and g["stage"]["scrollLeft"] == 0, g
        assert abs(g["canvas"]["top"] - 52) <= 1, (z, g)  # 스크롤 0에서 위 끝 = 52
        assert abs(g["canvas"]["w"] - g["canvas"]["styleW"]) <= 0.5 and abs(g["canvas"]["h"] - g["canvas"]["styleH"]) <= 0.5, (z, g)  # 늘림 0
        assert abs(g["canvas"]["left"] - g["stage"]["left"]) <= 0.5, (z, g)  # scrollLeft 0에서 좌측 잘림 0
        if z == "150%":  # C-12: 확대 직후 비백색 픽셀
            nonwhite = pg.evaluate("""() => { const c = document.querySelector('[data-testid=original-canvas]'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
                let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] < 250 || d[i + 1] < 250 || d[i + 2] < 250) n++; return n; }""")
            assert nonwhite > 0, nonwhite
        # 아래로 스크롤 → 캔버스가 y=0~52 띠를 덮는다
        pg.evaluate("window.scrollBy(0, 120)")
        settle_frames(pg, 2)
        s = pg.evaluate(ORIG_GEOM_JS)
        assert s["scrollY"] > 52, s
        assert s["canvas"]["top"] <= 0 and s["canvas"]["bottom"] >= 52, (z, s)
        res[z] = {"top0": g["canvas"]["top"], "w": g["canvas"]["w"], "styleW": g["canvas"]["styleW"], "afterScroll": {"scrollY": s["scrollY"], "canvasTop": s["canvas"]["top"]}}
        pg.evaluate("window.scrollTo(0, 0)")
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("screen-reader").wait_for()
    assert_user_unchanged(base, counts23(pg, doc)[0])
    pg.context.close()

    # 16:9 슬라이드 200%: 가로 스크롤로 오른쪽 끝 도달, 왼쪽 시작
    pg = new_page(browser, width, "light", "ko")
    doc = open23(pg, slide_pdf)
    base, _ = counts23(pg, doc)
    enter_original_page(pg, 1)
    for _ in range(3):
        pg.get_by_test_id("zoom-in").click()
    pg.wait_for_function("document.querySelector('[data-testid=zoom-level]').textContent === '200%'")
    wait_rendered(pg, 1)
    g = pg.evaluate(ORIG_GEOM_JS)
    assert abs(g["canvas"]["left"] - g["stage"]["left"]) <= 0.5 and g["stage"]["scrollWidth"] > g["stage"]["clientWidth"], g
    pg.evaluate("(() => { const s = document.querySelector('.orig-scroll'); s.scrollLeft = s.scrollWidth; })()")
    settle_frames(pg, 2)
    r = pg.evaluate(ORIG_GEOM_JS)
    assert r["stage"]["scrollLeft"] > 0 and abs(r["canvas"]["right"] - r["stage"]["right"]) <= 1, r  # 오른쪽 끝 도달
    assert abs(r["canvas"]["center"] - r["viewportCenter"]) <= CENTER_TOL, r  # 200% 슬라이드(약 440px 높이)는 여전히 가운데
    res["slide200"] = {"canvasRight": r["canvas"]["right"], "stageRight": r["stage"]["right"], "scrollLeft": r["stage"]["scrollLeft"], "canvasTop": r["canvas"]["top"]}
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("screen-reader").wait_for()
    assert_user_unchanged(base, counts23(pg, doc)[0])
    MEASURE[f"k3-{width}"] = res
    pg.context.close()


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_t29_k5_k6_k11_k15_real_original_without_file_has_no_pill_or_fit(browser, theme, lang, width):
    pg = new_page(browser, width, theme, lang)
    # 문서 열기 화면: 알림 영역 시각 숨김, 수 1·1, 화면 맨 아래 알림 글자 0
    check_live(pg, lang, "open")
    no_overflow(pg)
    shot(pg, f"open-{theme}-{lang}-{width}")
    pg.locator('.nav button[data-screen="original"]').click()
    pg.get_by_test_id("screen-original").wait_for()
    settle_frames(pg, 3)
    assert pg.get_by_test_id("original-view").get_attribute("data-bars") == "inline"
    for i in NO_FILE_GONE:
        assert pg.get_by_test_id(i).count() == 0, i
    assert pg.locator(".orig-pill, .orig-fit").count() == 0
    active = pg.evaluate("[...document.querySelectorAll('[data-testid=original-view] button')].filter(b => !b.disabled).map(b => b.dataset.testid)")
    assert active == ["back-to-reader"], active  # 활성 줌 버튼 0
    err = pg.get_by_test_id("original-error")
    assert err.get_attribute("data-kind") == "no-file" and err.inner_text().strip() == DICT[lang]["noFile"] and err.is_visible()
    assert pg.get_by_test_id("back-to-reader").is_visible()
    assert pg.locator(".app-top").count() == 1 and pg.locator(".nav").is_visible()  # 기존 머리글·세그먼트 트랙(DEC-193)
    assert pg.get_by_test_id("original-page").inner_text() == "" and pg.get_by_test_id("original-page").get_attribute("aria-live") == "polite"
    check_live(pg, lang, "original")
    no_overflow(pg)
    shot(pg, f"original-nofile-{theme}-{lang}-{width}")
    pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    settle_frames(pg, 2)
    shot(pg, f"original-nofile-bottom-{theme}-{lang}-{width}")
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_t29_k7_k8_k11_k15_real_mini_badge_light_chip_and_tokens(browser, a4_pdf, theme, lang, width):
    pg = new_page(browser, width, theme, lang)
    vh = SIZES[width]
    # K8 토큰·토스트 배경(새 문서 없이도 계산 가능)
    tok = pg.evaluate("() => { const s = getComputedStyle(document.documentElement); return { pill: s.getPropertyValue('--pill-glass').trim(), toast: s.getPropertyValue('--toast-glass').trim(), fg: s.getPropertyValue('--pill-fg').trim() }; }")
    assert tok["pill"] == PILL_GLASS[theme] and tok["toast"] == TOAST_GLASS[theme], tok
    doc = open23(pg, a4_pdf)
    check_live(pg, lang, "reader")
    pg.mouse.move(width / 2, vh / 2)
    wheel(pg, 700)
    wait_hidden_geometry(pg)
    settle_frames(pg, 3)
    mini = pg.get_by_test_id("dock-mini")
    info = pg.evaluate("""() => { const b = document.querySelector('[data-testid=dock-mini]'), c = b.querySelector('.mini-menu-chip'), br = b.getBoundingClientRect(), cr = c.getBoundingClientRect();
        const bs = getComputedStyle(b), cs = getComputedStyle(c);
        return { text: b.innerText.trim(), chipText: c.textContent, aria: b.getAttribute('aria-label'), btn: { w: br.width, h: br.height, left: br.left, right: br.right, top: br.top, bottom: br.bottom, bg: bs.backgroundColor, shadow: bs.boxShadow },
                 chip: { w: cr.width, h: cr.height, left: cr.left, right: cr.right, top: cr.top, bottom: cr.bottom, bg: cs.backgroundColor, color: cs.color, fontSize: cs.fontSize, fontWeight: cs.fontWeight, radius: cs.borderTopLeftRadius },
                 dockPage: document.querySelector('[data-testid=dock-segments] .dock-main')?.textContent, vw: document.documentElement.clientWidth }; }""")
    mt = re.fullmatch(r"(\d+)/11", info["text"])
    assert mt and info["chipText"] == info["text"], info  # {page}/{total}, ko·en 같음
    p = mt.group(1)
    assert info["aria"] == DICT[lang]["miniAria"].format(p=p), info
    assert info["btn"]["w"] >= 44 and info["btn"]["h"] >= 44, info
    assert abs(info["chip"]["h"] - 28) <= 1, info
    assert info["btn"]["bg"] == "rgba(0, 0, 0, 0)" and info["chip"]["bg"] == PILL_GLASS[theme], info
    for k in ("btn", "chip"):
        assert info[k]["left"] >= -0.5 and info[k]["right"] <= info["vw"] + 0.5 and info[k]["top"] >= -0.5 and info[k]["bottom"] <= vh + 0.5, (k, info)
    wait_toast_gone(pg)  # 열기 직후 `1–5쪽 준비 완료` 토스트(2.4초)가 끝난 뒤(T23 K4와 같은 순서)
    vis = pg.evaluate(VISIBLE_FIXED_JS)
    assert sorted(set(vis)) == ["dock-mini", "read-progress"], vis  # T23 K4 회귀
    pr = fixed_rect(pg, "read-progress")
    assert (vh - pr["h"]) / vh >= 0.99
    # K8/K7 대비: 칩 글자(4.5), 토스트 글자(실제 .toast 계산 스타일, 4.5)
    c = pg.evaluate(CONTRAST_JS, [{"name": "mini badge chip text", "sel": '[data-testid="dock-mini"] .mini-menu-chip', "kind": "text"}])
    toast = pg.evaluate("""() => { const d = document.createElement('div'); d.className = 'toast'; d.dataset.testid = 't29-toast-probe'; d.textContent = 'x'; document.querySelector('.app').appendChild(d);
        const cs = getComputedStyle(d); return { bg: cs.backgroundColor, fg: cs.color }; }""")
    c += pg.evaluate(CONTRAST_JS, [{"name": "toast text", "sel": '[data-testid="t29-toast-probe"]', "kind": "text"}])
    pg.evaluate("document.querySelector('[data-testid=t29-toast-probe]').remove()")
    assert toast["bg"] == BASE_TOAST_BG[theme], toast  # 기준점과 같음(DEC-198)
    for r in c:
        assert r.get("missing") is not True and r["pass"] is True, r
    CONTRAST[f"{theme}/{lang}/{width}"] = {"tokens": tok, "toastComputed": toast, "results": c}
    no_overflow(pg)
    shot(pg, f"reader-hidden-mini-{theme}-{lang}-{width}")
    MEASURE[f"k7-{theme}-{lang}-{width}"] = {**info, "chipWidthVsDrEstimate48": round(info["chip"]["w"] - 48, 1), "baselineBadge390": {"w": 108.7, "h": 44, "text": "1 / 11쪽 · 메뉴"}}
    # 탭 → 바 복귀
    mini.click()
    wait_shown_geometry(pg)
    assert pg.get_by_test_id("dock-mini").count() == 0
    no_overflow(pg)
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("lang", ["ko", "en"])
def test_t29_k6_real_status_texts_visible_while_live_region_is_visually_hidden(browser, a4_pdf, lang):
    """DEC-199 상태 표시 대응표: 각 상태가 표의 시각 글자 요소에 선택 언어로 보이고, 같은 글자가 알림 영역(시각 숨김)에 있다."""
    T = DICT[lang]
    pg = new_page(browser, 390, "light", lang)
    check_live(pg, lang, "open")
    # 업로드 중 → open-status
    held_up = []
    pg.route("**/api/documents", lambda route: held_up.append(route) if route.request.method == "POST" else route.continue_())
    pg.set_input_files('[data-testid="file-input"]', str(a4_pdf))
    pg.wait_for_function("(t) => document.querySelector('[data-testid=open-status]')?.textContent.includes(t)", arg=T["uploading"])
    assert pg.get_by_test_id("open-status").is_visible() and T["uploading"] in pg.get_by_test_id("open-status").inner_text()
    assert live_text(pg) == T["uploading"]
    check_live(pg, lang, "open")
    shot(pg, f"k6-open-uploading-{lang}")
    # 첫 구간 준비 중 → open-status
    held_seg = []
    pg.route("**/api/documents/*/segments", lambda route: held_seg.append(route))
    pump_until(pg, held_up)
    held_up[0].continue_()
    prep = T["preparing"].format(r=rng(lang, 1, 5))
    pg.wait_for_function("(t) => document.querySelector('[data-testid=open-status]')?.textContent.includes(t)", arg=prep)
    assert pg.get_by_test_id("open-status").is_visible() and live_text(pg) == prep
    check_live(pg, lang, "open")
    shot(pg, f"k6-open-preparing-{lang}")
    # 첫 구간 실패 → open-error (서버에 닿지 않는 가짜 실패 응답, 인수 증거는 화면 글자 대응)
    pump_until(pg, held_seg)
    did = held_seg[0].request.url.split("/documents/")[1].split("/")[0]
    failed = {"documentId": did, "startPage": 1, "endPage": 5, "status": "failed", "cacheHit": False, "noTextPages": [], "blocks": [], "error": {"code": "parse_failed", "message": "x"}}
    held_seg[0].fulfill(status=500, content_type="application/json", body=json.dumps(failed))
    pg.get_by_test_id("open-error").wait_for()
    assert pg.get_by_test_id("open-error").is_visible() and pg.get_by_test_id("open-error").inner_text().strip() == T["parse_failed"]
    assert live_text(pg) == f'{T["failed"].format(r=rng(lang, 1, 5))} {T["parse_failed"]}'
    check_live(pg, lang, "open")
    shot(pg, f"k6-open-failed-{lang}")
    pg.unroute("**/api/documents/*/segments")
    pg.unroute("**/api/documents")
    # 구간 완료 → segment-status(구간 시트) + 토스트
    doc = open23(pg, a4_pdf)
    done = T["done"].format(r=rng(lang, 1, 5))
    assert live_text(pg) == done
    toast = pg.get_by_test_id("toast")
    toast.wait_for(state="visible")
    assert toast.inner_text().strip() == done
    check_live(pg, lang, "reader")
    open_sheet(pg, "segments")
    assert pg.get_by_test_id("segment-status").is_visible() and done in pg.get_by_test_id("segment-status").inner_text()
    # 추가 구간 준비 중 → segment-more-status + 토스트, 실패 → segment-more-error + 토스트 (가짜 응답: 실제 변환 없음)
    held_more = []
    pg.route("**/api/documents/*/segments", lambda route: route.continue_() if is_prefetch_request(route.request) else held_more.append(route))
    pg.get_by_test_id("sheet-next-segment").click()
    prep2 = T["preparing"].format(r=rng(lang, 6, 10))
    pg.wait_for_function("(t) => document.querySelector('[data-testid=segment-more-status]')?.textContent.includes(t)", arg=prep2)
    assert pg.get_by_test_id("segment-more-status").is_visible() and live_text(pg) == prep2
    pg.wait_for_function("(t) => document.querySelector('[data-testid=toast]')?.textContent === t", arg=prep2)
    check_live(pg, lang, "reader")
    shot(pg, f"k6-reader-more-preparing-{lang}")
    pump_until(pg, held_more)
    failed2 = {"documentId": doc, "startPage": 6, "endPage": 10, "status": "failed", "cacheHit": False, "noTextPages": [], "blocks": [], "error": {"code": "parse_failed", "message": "x"}}
    held_more[0].fulfill(status=500, content_type="application/json", body=json.dumps(failed2))
    fm = T["failedMore"].format(r=rng(lang, 6, 10))
    pg.get_by_test_id("segment-more-error").wait_for()
    assert pg.get_by_test_id("segment-more-error").is_visible() and fm in pg.get_by_test_id("segment-more-error").inner_text()
    assert live_text(pg) == fm
    pg.wait_for_function("(t) => document.querySelector('[data-testid=toast]')?.textContent === t", arg=fm)
    check_live(pg, lang, "reader")
    shot(pg, f"k6-reader-more-failed-{lang}")
    pg.unroute("**/api/documents/*/segments")
    close_sheet(pg)
    # 북마크 추가·해제 → 토스트
    bid = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] p[data-kind=paragraph]')].find(p => p.closest('section.page')?.dataset.page === '2').dataset.blockId")
    bar_toggle(pg, bid)
    added = T["added"].format(p=2)
    pg.wait_for_function("(t) => document.querySelector('[data-testid=toast]')?.textContent === t", arg=added)
    assert live_text(pg) == added and pg.get_by_test_id("toast").is_visible()
    bar_toggle(pg, bid)
    removed = T["removed"].format(p=2)
    pg.wait_for_function("(t) => document.querySelector('[data-testid=toast]')?.textContent === t", arg=removed)
    assert live_text(pg) == removed
    check_live(pg, lang, "reader")
    # 원본(파일 있음): 수 2·1, 화면 맨 아래 상태 문구 비노출
    pg.get_by_test_id("dock-original").dispatch_event("click")
    pg.get_by_test_id("original-view").wait_for()
    pg.wait_for_function("(() => { const c = document.querySelector('[data-testid=original-canvas]'); return !!c && c.dataset.renderedPage !== ''; })()", timeout=60_000)
    wait_orig_shown(pg)
    lv = check_live(pg, lang, "original")
    assert lv["text"].strip() != ""  # 화면 전환 알림은 DOM에 있다(시각 표시 없음, DEC-197)
    pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    settle_frames(pg, 2)
    shot(pg, f"k6-original-bottom-{lang}")
    assert pg.page_errors == []
    pg.context.close()


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_t29_k6_real_password_screen_live_region_hidden_and_texts_visible(auth_server, browser, lang):
    T = DICT[lang]
    pg = t25.new_page(browser, 390, 844, {"flowreader.lang": lang})
    t25.goto_settled(pg, auth_server["base"] + "/")
    pg.get_by_test_id("screen-auth").wait_for()
    lv = pg.evaluate(LIVE_JS)
    assert lv["w"] <= 1 and lv["h"] <= 1 and lv["position"] == "absolute" and lv["role"] == "status" and lv["live"] == "polite" and lv["label"] == T["status"], lv
    assert pg.evaluate("document.querySelectorAll('[role=status],[aria-live],[role=alert]').length") == 1  # T25 기준 그대로
    assert lv["text"].strip() == T["authRequired"] and pg.get_by_test_id("auth-desc").is_visible() and pg.get_by_test_id("auth-desc").inner_text().strip() == T["authRequired"]
    pg.get_by_test_id("auth-password").fill("wrong-t29")
    pg.get_by_test_id("auth-submit").click()
    pg.get_by_test_id("auth-error").wait_for()
    assert pg.get_by_test_id("auth-error").is_visible() and pg.get_by_test_id("auth-error").inner_text().strip() == T["authFailed"]
    assert live_text(pg) == T["authFailed"]
    assert pg.evaluate(BOTTOM_TEXT_JS, T["authFailed"]) in ([], ["auth-error"]), "auth-error는 화면 글자이고 알림 영역은 맨 아래에 보이지 않는다"
    lv2 = pg.evaluate(LIVE_JS)
    assert lv2["w"] <= 1 and lv2["h"] <= 1, lv2
    shot(pg, f"k6-auth-{lang}")
    pg.context.close()


# ------------------------------------------------------------------------------------------------
def test_t29_k10_real_reduced_motion_original_and_reader_switch_immediately_and_no_jump(browser, a4_pdf):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="light", reduced_motion="reduce")
    pg = ctx.new_page()
    pg.set_default_timeout(60_000)
    pg.goto(URL)
    pg.get_by_test_id("app-root").wait_for()
    open23(pg, a4_pdf)
    dur = pg.evaluate("() => ['.app-top', '[data-testid=reader-dock]', '[data-testid=dock-mini]'].filter(s => document.querySelector(s)).map(s => getComputedStyle(document.querySelector(s)).transitionDuration)")
    assert all(all(float(x.rstrip('s')) == 0 for x in d.split(',')) for d in dur), dur
    enter_original_page(pg, 4)
    d2 = pg.evaluate("() => ['.orig-top', '[data-testid=original-pill]'].map(s => getComputedStyle(document.querySelector(s)).transitionDuration)")
    assert all(all(float(x.rstrip('s')) == 0 for x in d.split(',')) for d in d2), d2
    g = pg.evaluate(ORIG_GEOM_JS)
    pg.get_by_test_id("original-canvas").click(position={"x": 100, "y": 150})
    wait_orig_hidden(pg)
    h = pg.evaluate(ORIG_GEOM_JS)
    assert abs(h["canvas"]["top"] - g["canvas"]["top"]) <= 0.5, (g["canvas"], h["canvas"])
    MEASURE["k10-reduce"] = {"readerDurations": dur, "originalDurations": d2, "canvasTopShown": g["canvas"]["top"], "canvasTopHidden": h["canvas"]["top"]}
    ctx.close()
