"""T08 원본 쪽 보기와 왕복 e2e. 실제 서버 + 시스템 Chrome 390px.

R = 실제 샘플 PDF + 실제 서버(Docling) + 실제 PDF.js 렌더. M = 응답·요청을 route로 가로챈 것(인수 증거 아님).
서버는 세션당 1회 기동(conftest). 느린 R 테스트 이유는 각 테스트에 적었다.
"""
import json
import re
from pathlib import Path
from conftest import open_menu
from prefetch_rules import assert_prefetch_at_most_next, is_prefetch_request, log_counts, user_events

URL = "http://127.0.0.1:5173/"
ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
KEY = json.loads((SAMPLES / "sample-11p.answer.json").read_text(encoding="utf-8"))
SLOW_MS = 240_000  # 첫 요청의 Docling 모델 로드·변환 대기 상한
PAIR = KEY["designated"]["figurePair"]


def ns(s):
    return re.sub(r"\s+", "", s or "")


def open_app(page):
    page.goto(URL)
    page.get_by_test_id("app-root").wait_for()


def pick(page, path):
    page.set_input_files('[data-testid="file-input"]', str(path))


def log_events(page, doc_id):
    r = page.request.get(f"http://127.0.0.1:5173/api/documents/{doc_id}/log")
    assert r.status == 200
    return r.json()["events"]


def count(events, name):
    return sum(1 for e in user_events(events) if e["event"] == name)  # T54: 사용자 요청만


def in_viewport(page, loc):
    b = loc.bounding_box()
    vh = page.evaluate("window.innerHeight")
    return b is not None and b["y"] >= 0 and b["y"] + b["height"] <= vh


def wait_rendered(page, n):
    page.wait_for_function(f"document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '{n}'", timeout=60_000)


def inked_pixels(page):
    """canvas에서 흰색이 아닌 화소 수(비어 있지 않은지 확인)."""
    return page.evaluate(
        """() => { const c = document.querySelector('[data-testid=original-canvas]'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
        let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 0 && (d[i] < 250 || d[i + 1] < 250 || d[i + 2] < 250)) n++; return n; }"""
    )


def entry_button(loc):
    """블록 요소 바로 뒤 형제인 원본 진입 버튼."""
    return loc.locator("xpath=following-sibling::button[1]")


def page_entry(page, n):
    """쪽 n의 머리줄 원본 진입 버튼(T15, DEC-091·092)."""
    return page.locator(f'[data-testid="reader-body"] section.page[data-page="{n}"] [data-entry-kind="page"]')


def watch(page):
    reqs = []
    page.on("request", lambda r: reqs.append((r.method, r.url)) if not is_prefetch_request(r) else None)  # T54: 미리 준비는 로그로 따로 판정한다
    return reqs


def test_q_fr001_2_q_fr002_4_q_ui_cache_1_real_figure_source_opens_answer_page_and_returns_to_same_figure(page):
    # 느린 이유: 실제 Docling 변환(1–5쪽)이 서버 세션에서 처음이면 한 번 일어난다. 이후 단언은 모두 그 결과를 공유한다.
    reqs = watch(page)
    open_app(page)
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as upload:
        pick(page, SAMPLES / "sample-11p.pdf")
    doc_id = upload.value.json()["documentId"]
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    page.wait_for_function("[...document.querySelectorAll('.fig img')].length === 2 && [...document.querySelectorAll('.fig img')].every(i => i.complete && i.naturalWidth > 0)")

    before = log_events(page, doc_id)
    # 같은 서버 세션에서 같은 샘플을 앞선 테스트가 이미 열었을 수 있어 절대값이 아니라 파싱이 있었다는 것과 이후 증가 0만 본다
    assert count(before, "parse") == 1 and count(before, "open") >= 1
    n_reqs = len(reqs)

    # 정답표의 지정 그림 쌍(4쪽 fig-2)의 "출처" 버튼
    cap = page.locator("figcaption", has_text=re.compile(r"\s*".join(map(re.escape, ns(PAIR["captionText"])[:8]))))
    assert cap.count() == 1 and ns(cap.inner_text()) == ns(PAIR["captionText"])
    fig = page.locator("figure.fig", has=cap)
    src = entry_button(fig)
    assert src.inner_text() == f"그림 출처 · 원본 {PAIR['page']}쪽 보기"
    src.scroll_into_view_if_needed()
    src.click()

    # 원본 보기: 화면의 쪽 표시 == 정답표의 쪽 == PDF.js가 실제로 그린 쪽
    page.get_by_test_id("screen-original").wait_for()
    assert page.get_by_test_id("original-page").inner_text() == f"원본 {PAIR['page']}/11쪽"  # T24(DEC-151): original.pageShort
    wait_rendered(page, PAIR["page"])
    canvas = page.get_by_test_id("original-canvas")
    assert canvas.get_attribute("data-requested-page") == str(PAIR["page"])
    assert inked_pixels(page) > 500  # 비어 있지 않은 canvas
    assert page.get_by_test_id("original-error").count() == 0
    # 지면이 화면 너비에 맞고 가로 넘침 0
    cw = canvas.bounding_box()["width"]
    assert 300 <= cw <= 390
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    # 확대: 버튼으로 125% → 폭이 커지고, 큰 지면은 컨테이너 안에서 가로 스크롤(문서 가로 넘침 0)
    page.get_by_test_id("zoom-in").click()
    page.get_by_test_id("zoom-in").click()
    assert page.get_by_test_id("zoom-level").inner_text() == "150%"
    page.wait_for_function(f"Math.abs(document.querySelector('[data-testid=original-canvas]').getBoundingClientRect().width - {cw * 1.5}) < 3")
    wait_rendered(page, PAIR["page"])
    assert inked_pixels(page) > 500
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert page.evaluate("(() => { const s = document.querySelector('.orig-scroll'); return s.scrollWidth > s.clientWidth; })()")
    page.get_by_test_id("zoom-fit").click()
    assert page.get_by_test_id("zoom-level").inner_text() == "100%"

    # 복귀: 같은 그림·캡션이 뷰포트 안
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    assert page.get_by_test_id("original-view").count() == 0
    img = fig.locator("img")
    assert img.is_visible() and cap.is_visible()
    assert in_viewport(page, img) and in_viewport(page, cap)
    assert cap.bounding_box()["y"] > img.bounding_box()["y"]
    assert page.evaluate("document.querySelector('figure.fig:has(figcaption)').dataset.blockId") is not None

    # 추가 /documents·/segments·POST 0, 로그의 parse·segment_request·open·cache_hit 증가 0, 모든 요청이 127.0.0.1
    extra = reqs[n_reqs:]
    assert [(m, u) for m, u in extra if m == "POST" or "/segments" in u or u.endswith("/api/documents")] == []
    after = log_events(page, doc_id)
    for name in ("parse", "segment_request", "open", "cache_hit"):
        assert count(after, name) == count(before, name), name
    assert_prefetch_at_most_next(log_counts(before), log_counts(after))
    assert all(u.startswith(("http://127.0.0.1", "data:", "blob:")) for _, u in reqs), [u for _, u in reqs if not u.startswith("http://127.0.0.1")]

    # Q-FR002-4: 다른 쪽(2쪽)의 문단 블록에서도 진입점이 있고 원본 쪽 번호가 맞다
    p2 = next(b for b in KEY["blocks"] if b["page"] == 2 and b["kind"] == "paragraph")
    para = page.locator('[data-testid="reader-body"] p[data-kind="paragraph"][data-page="2"]').first
    assert ns(para.inner_text()) == ns(p2["text"])
    pbtn = page_entry(page, 2)
    assert pbtn.inner_text() == "원본 2쪽 보기"
    n2 = len(reqs)

    # Q-UI-CACHE-1(테마·언어): 바꾼 뒤 원본을 왕복해도 같은 블록이 남고 parse 0
    open_menu(page, "theme-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="어둡게").dispatch_event("click")
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="English").dispatch_event("click")
    page.wait_for_function("document.documentElement.lang === 'en'")
    para.scroll_into_view_if_needed()
    pbtn = page_entry(page, 2)
    assert pbtn.inner_text() == "View original page 2"
    pbtn.click()
    page.get_by_test_id("original-view").wait_for()
    assert page.get_by_test_id("original-page").inner_text() == "Original p.2/11"  # T24(DEC-151)
    assert page.get_by_test_id("back-to-reader").inner_text() == "Back to reading"
    wait_rendered(page, 2)
    assert inked_pixels(page) > 500
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    # T24(DEC-152): 원본 화면에는 테마·언어 메뉴가 없다 → 읽기 화면으로 돌아가 한국어로 바꾼 뒤 같은 쪽을 다시 연다(언어 전환은 UI 문구에만)
    assert page.get_by_test_id("lang-menu-trigger").count() == 0
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    assert para.is_visible() and in_viewport(page, para)
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="한국어").click()
    page.wait_for_function("document.documentElement.lang === 'ko'")
    pbtn = page_entry(page, 2)
    pbtn.scroll_into_view_if_needed()
    pbtn.click()
    page.get_by_test_id("original-view").wait_for()
    assert page.get_by_test_id("original-page").inner_text() == "원본 2/11쪽"
    wait_rendered(page, 2)
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    assert para.is_visible() and in_viewport(page, para)
    assert ns(para.inner_text()) == ns(p2["text"])
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    assert [(m, u) for m, u in reqs[n2:] if m == "POST" or "/segments" in u or u.endswith("/api/documents")] == []
    final = log_events(page, doc_id)
    for name in ("parse", "segment_request", "open", "cache_hit"):
        assert count(final, name) == count(before, name), name
    assert_prefetch_at_most_next(log_counts(before), log_counts(final))
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


def make_partial_pdf(path: Path):
    """텍스트 쪽(1·3) 사이에 이미지 전용 쪽(2)이 있는 3쪽 PDF. 제품·샘플 폴더에는 쓰지 않고 tmp_path에만 만든다."""
    from PIL import Image, ImageDraw
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    img = Image.new("RGB", (1240, 1754), "white")
    d = ImageDraw.Draw(img)
    for i in range(30):
        d.text((100, 100 + i * 40), f"scanned line {i} this page is only an image without a text layer", fill="black")
    png = path.with_suffix(".png")
    img.save(png)
    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4

    def text_page(title, n):
        c.setFont("Helvetica-Bold", 20)
        c.drawString(60, h - 80, title)
        c.setFont("Helvetica", 11)
        y = h - 120
        for p in range(4):
            for ln in range(6):
                c.drawString(60, y, f"Paragraph {p} line {ln} of page {n}: the quick brown fox jumps over the lazy dog again.")
                y -= 16
            y -= 14
        c.showPage()

    text_page("First text page", 1)
    c.drawImage(str(png), 0, 0, w, h)
    c.showPage()
    text_page("Third text page", 3)
    c.save()


def test_q_fr001_2_real_no_text_page_notice_has_original_entry_and_returns_to_that_page(page, tmp_path):
    # 느린 이유: 직접 만든 3쪽 PDF를 실제로 업로드하고 Docling이 1–3쪽을 변환한다(샘플과 다른 문서라 캐시 없음).
    pdf = tmp_path / "partial-notext.pdf"
    make_partial_pdf(pdf)
    reqs = watch(page)
    open_app(page)
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as upload:
        pick(page, pdf)
    doc_id = upload.value.json()["documentId"]
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    notice = page.get_by_test_id("no-text-notice")
    assert notice.count() == 1
    sec = notice.locator("xpath=ancestor::section")
    assert sec.get_attribute("data-page") == "2"
    btn = sec.get_by_test_id("open-original")
    assert btn.inner_text() == "원본 2쪽 보기"
    before = log_events(page, doc_id)
    n = len(reqs)
    btn.click()
    page.get_by_test_id("original-view").wait_for()
    assert page.get_by_test_id("original-page").inner_text() == "원본 2/3쪽"  # T24(DEC-151): original.pageShort
    wait_rendered(page, 2)
    assert inked_pixels(page) > 500  # 이미지 전용 쪽도 원본으로는 보인다
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    assert in_viewport(page, page.get_by_test_id("no-text-notice")) and notice.is_visible()
    assert [(m, u) for m, u in reqs[n:] if m == "POST" or "/segments" in u or u.endswith("/api/documents")] == []
    after = log_events(page, doc_id)
    for name in ("parse", "segment_request", "open"):
        assert count(after, name) == count(before, name), name
    assert_prefetch_at_most_next(log_counts(before), log_counts(after))


# ---------- M: 요청 가로채기 ----------

def fake_segment(doc_id, page_no):
    return {
        "documentId": doc_id, "startPage": 1, "endPage": 5, "status": "done", "cacheHit": False, "noTextPages": [],
        "blocks": [
            {"blockId": f"{doc_id}:p1:b0", "kind": "paragraph", "readingOrder": 0, "page": 1, "bbox": [0.1, 0.1, 0.9, 0.2], "text": "정상 쪽 문단"},
            {"blockId": f"{doc_id}:p{page_no}:b1", "kind": "paragraph", "readingOrder": 1, "page": page_no, "bbox": [0.1, 0.2, 0.9, 0.3], "text": "범위 밖 쪽 문단"},
        ],
    }


def enter_with_fake_segment(page, page_no):
    held = []
    page.route("**/api/documents/*/segments", lambda route: held.append(route))
    open_app(page)
    pick(page, SAMPLES / "sample-11p.pdf")  # 업로드는 실제 서버(변환 없음), 구간 응답만 가짜
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(100)
    assert held, "segments request was not seen"
    did = held[0].request.url.split("/documents/")[1].split("/")[0]
    held[0].fulfill(status=200, content_type="application/json", body=json.dumps(fake_segment(did, page_no)))
    page.get_by_test_id("screen-reader").wait_for()


def test_q_fr001_2_mock_invalid_original_page_number_shows_message_and_back(page):
    enter_with_fake_segment(page, 99)  # 11쪽 문서에 99쪽
    page_entry(page, 99).click()
    err = page.get_by_test_id("original-error")
    err.wait_for()
    assert err.get_attribute("data-kind") == "bad-page"
    assert "원본에 99쪽이 없습니다(총 11쪽)" in err.inner_text()
    assert page.get_by_test_id("original-canvas").count() == 0
    # T24(DEC-152): 언어는 읽기 화면에서 바꾸고 같은 쪽으로 다시 들어간다
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="English").click()
    page_entry(page, 99).click()
    err.wait_for()
    assert "The original has no page 99" in err.inner_text()
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    assert page.locator('p[data-page="99"]').is_visible()


def test_q_fr001_2_mock_pdfjs_failure_shows_message_retry_and_back(page):
    # 워커 파일 요청을 막아 PDF.js가 문서를 열지 못하는 상황을 만든다
    enter_with_fake_segment(page, 2)
    page.route(re.compile(r".*pdf\.worker.*"), lambda route: route.abort())
    page_entry(page, 1).click()
    err = page.get_by_test_id("original-error")
    err.wait_for(timeout=30_000)
    assert err.get_attribute("data-kind") in ("load", "render")
    assert "원본" in err.inner_text() and "다시 시도" in err.inner_text()
    assert page.get_by_test_id("original-retry").is_visible()
    # T24(DEC-152): 언어는 읽기 화면에서 바꾸고 같은 쪽으로 다시 들어간다(워커 차단은 그대로라 다시 실패)
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="English").click()
    page_entry(page, 1).click()
    err.wait_for(timeout=30_000)
    assert "original" in err.inner_text().lower() and "Try again" in err.inner_text()
    page.get_by_test_id("back-to-reader").click()
    page.get_by_test_id("screen-reader").wait_for()
    assert page.get_by_test_id("reader-body").is_visible()  # 읽기 상태는 그대로(읽기 완료 표시 유지)
    assert page.get_by_test_id("segment-status").inner_text() in ("1–5쪽 준비 완료", "Pages 1–5 ready")
