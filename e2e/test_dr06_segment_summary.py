"""T31 · DR-06 구간 패널 한 줄 요약 e2e (R: 실제 서버 + 실제 Docling + 시스템 Chrome + samples/sample-11p.pdf). `-k t31`로 단독 실행한다.

판정 대상(docs/tasks/T31.md): K1 구조, K2 남은 쪽 수, K3 읽은 위치, K4 1줄·끝 슬롯, K5 떨어진 구간 공존(DEC-213 (d)),
K6 넘침·줄 수, K7 대비, K8 변환 0, K11 스크린샷.
샘플 사본(samples/sample-11p.pdf + 주석 한 줄, 고유 documentId)을 연다(세션 첫 회만 실제 변환, 이후 cache_hit). C-09: 로그 단언은 시작 스냅샷과의 차이로 쓴다.
증거: docs/evidence/T31/ (measure.json, contrast.json, shots/*.png). Git 제외.
"""
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from conftest import open_sheet, set_lang, settle_frames
from test_dr03_immersive import ENVS, counts23, hex_to_rgb, new_page, wheel
from test_t14_design import CONTRAST_JS
from prefetch_rules import assert_user_unchanged, is_prefetch_request, user_delta

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
# 다른 e2e(test_open_read·test_original·test_segments)는 원본 샘플의 6–10·11쪽 첫 변환을 자기 몫으로 단언한다.
# 이 파일이 먼저 돌아도 그 상태를 건드리지 않게, 끝에 주석 한 줄을 붙인 사본(다른 documentId)을 연다(T23·T29 사본과 같은 방식, 커밋·samples 변경 0).
COPY_SUFFIX31 = b"\n% t31-dr06 copy\n"
EVID = ROOT / "docs" / "evidence" / "T31"
SHOTS = EVID / "shots"
MEASURE = {}
CONTRAST = {}

# DR-06 §7(+DEC-214) 문구와 기존 segment.done·rangeLabel 결합
STATUS = {
    "ko": {"1-5": "1–5쪽 준비 완료", "1-10": "1–10쪽 준비 완료", "1-11": "1–11쪽 준비 완료", "1-5+11": "1–5쪽 준비 완료, 11쪽 준비 완료"},
    "en": {"1-5": "Pages 1–5 ready", "1-10": "Pages 1–10 ready", "1-11": "Pages 1–11 ready", "1-5+11": "Pages 1–5 ready, Page 11 ready"},
}
REMAIN = {"1-5": 6, "1-10": 1, "1-11": 0, "1-5+11": 5}
POS_RE = {"ko": r"읽은 위치 (\d+)쪽", "en": r"Reading p\.(\d+)"}
ALL_READY = {"ko": "마지막 구간까지 준비되었습니다.", "en": "All segments are ready."}
# T27(DEC-159 (6), DEC-237): 떨어진 구간(1–5·11)에서 다음 구간은 읽던 쪽 기준. 11쪽을 읽으면 뒤쪽 완료 글자, 1–5쪽을 읽으면 6–10 버튼
ALL_AFTER_READY = {"ko": "뒤쪽 구간이 모두 준비되었습니다.", "en": "All later segments are ready."}
NEXT_6_10 = {"ko": "다음 구간 읽기 · 6–10쪽", "en": "Read next segment · Pages 6–10"}


def pending_text(lang, k):
    if lang == "ko":
        return f"남은 {k}쪽은 필요할 때 준비"
    return "1 more page loads on demand" if k == 1 else f"{k} more pages load on demand"


@pytest.fixture(scope="module", autouse=True)
def _evidence31():
    SHOTS.mkdir(parents=True, exist_ok=True)
    MEASURE.clear()
    CONTRAST.clear()
    yield
    if MEASURE:
        (EVID / "measure.json").write_text(json.dumps(dict(sorted(MEASURE.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if CONTRAST:
        out = {"method": "WCAG 2.x relative luminance; background = alpha-composited ancestor backgrounds over the page background (CONTRAST_JS of T14). text 4.5. "
                         "DR-06 §6 reference 5.92 (light) / 5.96 (dark) was measured on other backgrounds; compare only",
               "results": dict(sorted(CONTRAST.items()))}
        (EVID / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture()
def browser(servers):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


@pytest.fixture(scope="module")
def copy31(tmp_path_factory):
    p = tmp_path_factory.mktemp("t31") / "sample-11p.pdf"
    p.write_bytes(SAMPLE.read_bytes() + COPY_SUFFIX31)
    return p


def open_sample(pg, pdf):
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        pg.set_input_files('[data-testid="file-input"]', str(pdf))
    pg.get_by_test_id("screen-reader").wait_for(timeout=240_000)  # SLOW: 세션 첫 회만 실제 1–5쪽 변환
    pg.locator('[data-testid="reader-body"] p[data-kind="paragraph"]').first.wait_for(timeout=240_000)
    return up.value.json()["documentId"]


def wait_status(pg, text):
    pg.wait_for_function("(t) => document.querySelector('[data-testid=segment-status]')?.textContent === t", arg=text, timeout=240_000)  # SLOW: 세션 첫 회 6–10·11쪽 실제 변환


# K1 구조·글자색·aria, K6 줄 수·넘침을 한 번에 읽는다
STRUCT_JS = """() => {
    const panel = document.querySelector('[data-testid=segment-panel]');
    const pos = document.querySelector('[data-testid=reading-position]');
    const pend = document.querySelector('[data-testid=segment-pending]');
    const line = pos.parentElement;
    const kids = [...line.children];
    const cs = getComputedStyle(line);
    const muted = cs.getPropertyValue('--muted').trim();
    const r = document.createRange(); r.selectNodeContents(line);
    const rects = [...r.getClientRects()].filter(x => x.width > 0 && x.height > 0);
    const tops = []; for (const x of rects) if (!tops.some(t => Math.abs(t - x.top) < 2)) tops.push(x.top);
    const lhRaw = cs.lineHeight; let lh = parseFloat(lhRaw); const lhSource = isNaN(lh) ? 'first-rect' : 'computed';
    if (isNaN(lh)) lh = rects.length ? rects[0].height : NaN;
    const st = document.querySelector('[data-testid=segment-status]');
    const sr = document.createRange(); sr.selectNodeContents(st);
    const stRects = [...sr.getClientRects()].filter(x => x.width > 0 && x.height > 0);
    const stTops = []; for (const x of stRects) if (!stTops.some(t => Math.abs(t - x.top) < 2)) stTops.push(x.top);
    let stLh = parseFloat(getComputedStyle(st).lineHeight); if (isNaN(stLh)) stLh = stRects.length ? stRects[0].height : NaN;  // line-height: normal이면 첫 글자 줄 상자 높이
    return {
        lineTag: line.tagName, lineClass: line.className, lineParentIsPanel: line.parentElement === panel,
        pendParentIsLine: pend ? pend.parentElement === line : null, posTag: pos.tagName, pendTag: pend ? pend.tagName : null,
        kids: kids.map(k => ({ tag: k.tagName, testid: k.dataset.testid || null, ariaHidden: k.getAttribute('aria-hidden'), text: k.textContent })),
        ariaLabels: [line, ...line.querySelectorAll('*')].filter(e => e.hasAttribute('aria-label')).length,
        lineText: line.textContent, color: cs.color, spanColors: kids.map(k => getComputedStyle(k).color), muted,
        directP: [...panel.children].filter(e => e.tagName === 'P').map(e => e.dataset.testid || e.className),
        firstChild: panel.firstElementChild.dataset.testid, lastChild: panel.lastElementChild.dataset.testid,
        lineH: line.getBoundingClientRect().height, lineHeight: lh, lineHeightRaw: lhRaw, lineHeightSource: lhSource, lines: tops.length,
        statusH: st.getBoundingClientRect().height, statusLineHeight: stLh, statusLines: stTops.length,
        fontSize: cs.fontSize,
        docOverflow: [document.documentElement.scrollWidth, document.documentElement.clientWidth, document.body.scrollWidth],
        panelOverflow: [panel.scrollWidth, panel.clientWidth],
    };
}"""


def check_state(pg, theme, lang, width, state):
    """한 구간 상태의 K1·K2·K3·K4·K6을 단언하고 측정·스크린샷을 남긴다."""
    k = REMAIN[state]
    assert pg.get_by_test_id("segment-status").inner_text() == STATUS[lang][state]  # 상태마다 segment-status 정확 일치(K2·K4)
    pos = pg.get_by_test_id("reading-position").text_content()
    m = re.fullmatch(POS_RE[lang], pos)
    assert m, pos  # K3 글자 형식
    if k:
        assert pg.get_by_test_id("segment-pending").text_content() == pending_text(lang, k)  # K2
    else:
        assert pg.get_by_test_id("segment-pending").count() == 0
    s = pg.evaluate(STRUCT_JS)
    # K1 ① 같은 p.seg-summary, 그 p는 segment-panel 직계 자식
    assert (s["lineTag"], s["lineClass"], s["lineParentIsPanel"], s["posTag"]) == ("P", "seg-summary", True, "SPAN"), s
    # K1 ②·③ 자식 순서와 대기 없음
    if k:
        assert s["pendParentIsLine"] is True and s["pendTag"] == "SPAN"
        assert [(c["testid"], c["ariaHidden"]) for c in s["kids"]] == [("reading-position", None), (None, "true"), ("segment-pending", None)], s["kids"]
        assert s["kids"][1]["tag"] == "SPAN" and s["kids"][1]["text"].strip() == "·" and s["kids"][1]["text"] == " · "
        assert s["lineText"] == f"{pos} · {pending_text(lang, k)}"
    else:
        assert [(c["testid"], c["ariaHidden"]) for c in s["kids"]] == [("reading-position", None)], s["kids"]
        assert s["lineText"] == pos
    assert s["ariaLabels"] == 0  # K1 ④
    # K1 ⑤ 글자색 = --muted (라이트·다크)
    want = hex_to_rgb(s["muted"])
    assert s["color"] == want and all(c == want for c in s["spanColors"]), (s["color"], s["spanColors"], s["muted"])
    # K1 ⑥ 직계 p 수: 다음 구간 버튼이 있으면 2(변경 전 3), 없으면 3(segment-status·요약·segment-all-ready)
    # T27(DEC-159 (6)): 1–5·11 상태는 읽던 쪽이 1–5쪽이면 다음 구간(6–10) 버튼이 있다(11쪽이면 없음)
    has_next = state in ("1-5", "1-10") or (state == "1-5+11" and int(m.group(1)) <= 5)
    assert s["directP"] == (["segment-status", "seg-summary"] if has_next else ["segment-status", "seg-summary", "segment-all-ready"]), s["directP"]
    # K4 1줄이 첫 자식, 끝 슬롯이 마지막 자식
    assert (s["firstChild"], s["lastChild"]) == ("segment-status", "segment-end-slot")
    # K6 ① 가로 넘침 0
    d = s["docOverflow"]
    assert d[0] <= d[1] and d[2] <= d[1], d
    assert s["panelOverflow"][0] <= s["panelOverflow"][1], s["panelOverflow"]
    # K6 ② 390: 요약 줄 한 줄, segment-status 한 줄 / ③ 360: 기록만
    if width == 390:
        assert s["lines"] == 1 and s["lineH"] <= s["lineHeight"] * 1.5, s
        assert s["statusLines"] == 1 and s["statusH"] <= s["statusLineHeight"] * 1.5, s
    MEASURE[f"{state}|{theme}|{lang}|{width}"] = {
        "status": STATUS[lang][state], "line": s["lineText"], "readingPage": int(m.group(1)), "remaining": k,
        "lines": s["lines"], "lineH": round(s["lineH"], 2), "lineHeight": s["lineHeight"], "lineHeightSource": s["lineHeightSource"],
        "statusLines": s["statusLines"], "color": s["color"], "muted": s["muted"], "fontSize": s["fontSize"],
        "docOverflow": d, "panelOverflow": s["panelOverflow"], "directP": s["directP"],
    }
    # K7 대비: 요약 줄 글자 대 실제 패널 합성 배경
    res = pg.evaluate(CONTRAST_JS, [{"name": "seg-summary", "sel": "[data-testid=segment-panel] .seg-summary", "kind": "text"}])
    assert res[0].get("pass") is True and res[0]["ratio"] >= 4.5, res
    CONTRAST.setdefault(f"seg-summary|{theme}", res[0])
    # K11 스크린샷: 패널이 보이도록 문서 끝으로 내린 뒤(토스트가 사라진 다음) 화면 그대로
    pg.get_by_test_id("toast").wait_for(state="detached", timeout=10_000)
    pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    settle_frames(pg, 4)
    pg.get_by_test_id("segment-panel").scroll_into_view_if_needed()
    settle_frames(pg, 4)
    pg.screenshot(path=str(SHOTS / f"{state}-{theme}-{lang}-{width}.png"))
    return s


@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_t31_k1_k2_k3_k4_k5_k6_k7_k11_real_summary_line_states(browser, copy31, theme, lang, width):
    """1–5 → 다음 구간 → 1–10 → 칩 [11] → 1–11, 다시 열어 1–5 → 칩 [11] → 1–5·11. 상태마다 구조·문구·넘침·대비·스크린샷."""
    pg = new_page(browser, width, theme, lang)
    open_sample(pg, copy31)
    wait_status(pg, STATUS[lang]["1-5"])
    assert pg.get_by_test_id("reading-position").text_content() == ("읽은 위치 1쪽" if lang == "ko" else "Reading p.1")  # K3 열기 직후 1쪽
    check_state(pg, theme, lang, width, "1-5")

    pg.get_by_test_id("next-segment").click()
    wait_status(pg, STATUS[lang]["1-10"])
    settle_frames(pg, 4)
    if (theme, lang, width) == ("light", "ko", 390):
        # docs/DEMO.md 26행 상태 칸용: 본문 끝 "다음 구간" 버튼 직후 화면의 요약 줄 그대로
        MEASURE["demo-row26|after-next-click"] = {"line": pg.evaluate("document.querySelector('[data-testid=segment-panel] .seg-summary').textContent")}
    check_state(pg, theme, lang, width, "1-10")

    open_sheet(pg, "segments")
    pg.locator('[data-testid="segment-chip"][data-start="11"]').click()
    wait_status(pg, STATUS[lang]["1-11"])
    settle_frames(pg, 4)
    check_state(pg, theme, lang, width, "1-11")
    assert pg.get_by_test_id("segment-all-ready").inner_text() == ALL_READY[lang]

    # 떨어진 구간(DEC-213 (d)): 다시 열어 1–5 상태에서 칩 [11]
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    assert pg.evaluate("[document.documentElement.dataset.theme, document.documentElement.lang]") == [theme, lang]
    open_sample(pg, copy31)
    wait_status(pg, STATUS[lang]["1-5"])
    open_sheet(pg, "segments")
    pg.locator('[data-testid="segment-chip"][data-start="11"]').click()
    wait_status(pg, STATUS[lang]["1-5+11"])
    settle_frames(pg, 4)
    check_state(pg, theme, lang, width, "1-5+11")
    # K5: 남은 5쪽 요약과 다음 구간 자리가 함께 보인다(DEC-213 (d)). T27(DEC-159 (6), DEC-030 ① 대체): 다음 구간 자리는 읽던 쪽 기준 —
    # 11쪽을 읽는 중이면 버튼 없이 "뒤쪽 구간 모두 준비" 글자, 1–5쪽을 읽는 중이면 6–10 버튼(어느 쪽인지는 칩 이동 뒤 배치가 정하므로 관측한 읽은 위치로 판정)
    rp = int(re.fullmatch(POS_RE[lang], pg.get_by_test_id("reading-position").text_content()).group(1))
    assert pg.get_by_test_id("segment-pending").is_visible()
    if rp == 11:
        assert pg.get_by_test_id("segment-all-ready").is_visible() and pg.get_by_test_id("segment-all-ready").inner_text() == ALL_AFTER_READY[lang]
        assert pg.get_by_test_id("next-segment").count() == 0
    else:
        assert rp <= 5, rp
        assert pg.get_by_test_id("next-segment").is_visible() and pg.get_by_test_id("next-segment").inner_text() == NEXT_6_10[lang]
        assert pg.get_by_test_id("segment-all-ready").count() == 0
    MEASURE[f"k5-reading-page|{theme}|{lang}|{width}"] = rp
    assert pg.page_errors == []
    pg.context.close()


def test_t31_k3_k8_real_reading_position_scroll_and_language_toggle_no_requests(browser, copy31):
    """K8: 스크롤로 읽은 위치가 바뀌는 동안과 ko↔en 전환 동안 /api/ 요청 0, 로그 open·segment_request·parse·cache_hit 증가 0. K3: 위치 글자 갱신."""
    pg = new_page(browser, 390, "light", "ko")
    doc = open_sample(pg, copy31)
    wait_status(pg, STATUS["ko"]["1-5"])
    pg.get_by_test_id("next-segment").click()
    wait_status(pg, STATUS["ko"]["1-10"])
    pg.get_by_test_id("toast").wait_for(state="detached", timeout=10_000)
    base, _ = counts23(pg, doc)
    api = []
    pg.on("request", lambda r: api.append(r.url) if "/api/" in r.url and not is_prefetch_request(r) else None)

    seen = []
    pg.evaluate("window.scrollTo(0, 0)")
    pg.wait_for_function("document.querySelector('[data-testid=reading-position]').textContent === '읽은 위치 1쪽'")
    seen.append(pg.get_by_test_id("reading-position").text_content())
    for _ in range(12):  # 사용자 휠 스크롤로 아래로 내려가며 읽은 위치가 바뀌는 것을 본다
        wheel(pg, 700)
        seen.append(pg.get_by_test_id("reading-position").text_content())
    pages = [int(re.fullmatch(POS_RE["ko"], t).group(1)) for t in seen]
    assert pages[0] == 1 and max(pages) > 1, seen
    assert pages == sorted(pages), seen  # 아래로만 내렸으므로 줄지 않는다
    assert pg.get_by_test_id("segment-pending").text_content() == "남은 1쪽은 필요할 때 준비"

    set_lang(pg, "en")
    now = pg.get_by_test_id("reading-position").text_content()
    assert re.fullmatch(POS_RE["en"], now) and int(re.fullmatch(POS_RE["en"], now).group(1)) == pages[-1], (now, pages)
    assert pg.get_by_test_id("segment-pending").text_content() == "1 more page loads on demand"
    assert pg.get_by_test_id("segment-status").inner_text() == "Pages 1–10 ready"
    set_lang(pg, "ko")
    assert pg.get_by_test_id("reading-position").text_content() == f"읽은 위치 {pages[-1]}쪽"
    settle_frames(pg, 4)

    after, _ = counts23(pg, doc)
    assert api == [], api
    assert_user_unchanged(base, after)
    MEASURE["k8|light|ko|390"] = {"readingPages": pages, "apiRequests": len(api), "logDelta": user_delta(base, after), "prefetched": after["prefetched"]}
    assert pg.page_errors == []
    pg.context.close()
