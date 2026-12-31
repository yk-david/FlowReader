"""T08a 원본 보기 `<` `>` 쪽 이동 e2e (R). 실제 서버(Docling) + 시스템 Chrome 390px + 실제 PDF.js.

서버는 세션당 1회 기동이고 같은 샘플의 로그가 테스트 사이에 누적되므로 로그 단언은 시작 스냅샷과의 차이로만 한다(C-09).
"""
import base64
import io
import re
import sys
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_original import (  # noqa: E402
    KEY, PAIR, SAMPLES, SLOW_MS, count, entry_button, in_viewport, log_events, ns, open_app, pick, wait_rendered, watch,
)
from conftest import open_menu  # noqa: E402
from prefetch_rules import assert_prefetch_at_most_next, log_counts  # noqa: E402


def canvas_sig(page, w=48, h=64):
    u = page.evaluate("document.querySelector('[data-testid=original-canvas]').toDataURL('image/png')")
    img = Image.open(io.BytesIO(base64.b64decode(u.split(",")[1]))).convert("L")
    return list(img.resize((w, h), Image.BILINEAR).getdata())


def ref_sig(n, w=48, h=64):
    pdf = pdfium.PdfDocument(str(SAMPLES / "sample-11p.pdf"))
    return list(pdf[n - 1].render(scale=1.5).to_pil().convert("L").resize((w, h), Image.BILINEAR).getdata())


def corr(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = sum((x - ma) ** 2 for x in a) ** 0.5
    db = sum((y - mb) ** 2 for y in b) ** 0.5
    return num / (da * db) if da and db else 0


def open_reader(page):
    reqs = watch(page)
    open_app(page)
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        pick(page, SAMPLES / "sample-11p.pdf")
    doc_id = up.value.json()["documentId"]
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    page.wait_for_function("[...document.querySelectorAll('.fig img')].length === 2 && [...document.querySelectorAll('.fig img')].every(i => i.complete && i.naturalWidth > 0)")
    return doc_id, reqs


def figure_source(page):
    cap = page.locator("figcaption", has_text=re.compile(r"\s*".join(map(re.escape, ns(PAIR["captionText"])[:8]))))
    fig = page.locator("figure.fig", has=cap)
    return fig, cap, entry_button(fig)


def test_q_fr001_2_q_ui_cache_1_real_paging_from_figure_source_matches_pdfium_keeps_logs_and_returns_to_figure(page):
    # 느린 이유: 세션에서 처음이면 실제 Docling 1–5쪽 변환 1회. 이후는 그 결과를 공유한다.
    doc_id, reqs = open_reader(page)
    fig, cap, src = figure_source(page)
    src.scroll_into_view_if_needed()
    src.click()
    page.get_by_test_id("screen-original").wait_for()
    assert page.get_by_test_id("original-page").inner_text() == "원본 4/11쪽"  # T24(DEC-151): original.pageShort
    wait_rendered(page, 4)
    before, n0 = log_events(page, doc_id), len(reqs)
    page.get_by_test_id("zoom-in").click()
    zoom = page.get_by_test_id("zoom-level").inner_text()
    wait_rendered(page, 4)

    # > : 5쪽
    page.get_by_test_id("page-next").click()
    assert page.get_by_test_id("original-page").inner_text() == "원본 5/11쪽"
    wait_rendered(page, 5)
    assert page.get_by_test_id("zoom-level").inner_text() == zoom  # 배율 유지
    s5 = canvas_sig(page)
    c = {p: corr(s5, ref_sig(p)) for p in (4, 5, 6)}  # pypdfium2 독립 렌더와 상관: 5쪽이 가장 높다
    assert c[5] > c[4] and c[5] > c[6], c
    # < 두 번: 3쪽
    page.get_by_test_id("page-prev").click()
    page.get_by_test_id("page-prev").click()
    assert page.get_by_test_id("original-page").inner_text() == "원본 3/11쪽"
    wait_rendered(page, 3)
    # 다시 6쪽까지 > 세 번
    for _ in range(3):
        page.get_by_test_id("page-next").click()
    assert page.get_by_test_id("original-page").inner_text() == "원본 6/11쪽"
    wait_rendered(page, 6)
    assert page.get_by_test_id("original-error").count() == 0

    # 쪽 이동은 서버 요청·로그 증가 0
    after = log_events(page, doc_id)
    for name in ("parse", "cache_hit", "segment_request", "open"):
        assert count(after, name) == count(before, name), name
    assert_prefetch_at_most_next(log_counts(before), log_counts(after))
    extra = reqs[n0:]
    assert [(m, u) for m, u in extra if m == "POST" or "/segments" in u or u.endswith("/api/documents")] == []

    # 복귀: 진입한 그림(6쪽에서 돌아가도 같은 그림)이 뷰포트 안
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    img = fig.locator("img")
    assert in_viewport(page, img) and in_viewport(page, cap)
    final = log_events(page, doc_id)
    for name in ("parse", "cache_hit", "segment_request", "open"):
        assert count(final, name) == count(before, name), name
    assert_prefetch_at_most_next(log_counts(before), log_counts(final))


def test_q_fr001_2_real_paging_bounds_disable_prev_on_1_and_next_on_11_and_return_to_entry_paragraph(page):
    doc_id, reqs = open_reader(page)
    # 4쪽 문단 버튼으로 진입
    p4 = next(b for b in KEY["blocks"] if b["page"] == 4 and b["kind"] == "paragraph")
    para = page.locator('[data-testid="reader-body"] p[data-kind="paragraph"][data-page="4"]').first
    assert ns(para.inner_text()) == ns(p4["text"])
    btn = page.locator('[data-testid="reader-body"] section.page[data-page="4"] [data-entry-kind="page"]')  # T15: 문단 버튼 -> 쪽 머리 버튼
    btn.scroll_into_view_if_needed()
    page.wait_for_timeout(200)
    block = page.evaluate(  # 진입 순간 읽던 블록(topBlock 정의와 같은 기준, DEC-093)
        """() => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.getBoundingClientRect().bottom > 1); return e ? e.dataset.blockId : null; }"""
    )
    assert block
    btn.click()
    page.get_by_test_id("screen-original").wait_for()
    wait_rendered(page, 4)
    prev, nxt = page.get_by_test_id("page-prev"), page.get_by_test_id("page-next")
    page.get_by_test_id("page-next").click()
    page.get_by_test_id("page-next").click()
    wait_rendered(page, 6)
    # 1쪽까지, 11쪽까지 이동하며 경계 단언
    for _ in range(5):
        prev.click()
    wait_rendered(page, 1)
    assert page.get_by_test_id("original-page").inner_text() == "원본 1/11쪽"
    assert prev.is_disabled() and not nxt.is_disabled()
    for _ in range(10):
        nxt.click()
    wait_rendered(page, 11)
    assert page.get_by_test_id("original-page").inner_text() == "원본 11/11쪽"
    assert nxt.is_disabled() and not prev.is_disabled()
    assert page.get_by_test_id("original-page").get_attribute("aria-live") == "polite"
    # 복귀: 진입한 문단이 뷰포트 안
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    target = page.locator(f'[data-testid="reader-body"] [data-block-id="{block}"]')
    assert in_viewport(page, target)


def test_q_nf_a11y_1_q_ui_cache_1_real_paging_names_follow_language_and_390_no_overflow_dark_english(page):
    doc_id, reqs = open_reader(page)
    fig, cap, src = figure_source(page)
    src.scroll_into_view_if_needed()
    src.click()
    page.get_by_test_id("screen-original").wait_for()
    wait_rendered(page, 4)
    assert page.get_by_role("button", name="이전 쪽").count() == 1 and page.get_by_role("button", name="다음 쪽").count() == 1
    before = log_events(page, doc_id)
    page.get_by_test_id("page-next").click()
    wait_rendered(page, 5)
    # T24(DEC-152): 원본 화면에는 테마·언어 메뉴가 없다 → 읽기 화면에서 바꾼 뒤 같은 그림 출처로 다시 들어가 같은 쪽(5쪽)으로 간다
    assert page.get_by_test_id("theme-menu-trigger").count() == 0 and page.get_by_test_id("lang-menu-trigger").count() == 0
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    open_menu(page, "theme-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="어둡게").dispatch_event("click")
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="English").dispatch_event("click")
    page.wait_for_function("document.documentElement.lang === 'en'")
    src.scroll_into_view_if_needed()
    src.click()
    page.get_by_test_id("screen-original").wait_for()
    page.get_by_test_id("page-next").click()
    wait_rendered(page, 5)
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    assert page.get_by_role("button", name="Previous page").count() == 1 and page.get_by_role("button", name="Next page").count() == 1
    assert page.get_by_test_id("original-page").inner_text() == "Original p.5/11"  # 바뀐 언어로 같은 쪽(T24, DEC-151·152)
    for tid in ("page-prev", "page-next"):
        box = page.get_by_test_id(tid).bounding_box()
        assert box["width"] >= 44 and box["height"] >= 44, (tid, box)
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    after = log_events(page, doc_id)
    for name in ("parse", "cache_hit", "segment_request", "open"):
        assert count(after, name) == count(before, name), name
    assert_prefetch_at_most_next(log_counts(before), log_counts(after))
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    assert in_viewport(page, fig.locator("img"))
