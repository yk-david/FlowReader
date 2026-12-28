"""T07 문서 열기·첫 구간 한 열 읽기 e2e. 실제 서버 + 시스템 Chrome 390px.

R = 실제 샘플 PDF + 실제 서버(Docling) + 실제 브라우저. M = /segments(또는 /documents) 응답을 route로 가로챈 가짜 응답.
M 테스트는 인수 증거가 아니다. 서버는 세션당 1회 기동(conftest), 실제 변환은 R 핵심 테스트 1건에서만 일어난다.
"""
import json
import re
from pathlib import Path

import pytest
from conftest import open_menu
from prefetch_rules import assert_prefetch_at_most_next, is_prefetch_request, log_counts, prefetched, user_events

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
URL = "http://127.0.0.1:5173/"
KEY = json.loads((SAMPLES / "sample-11p.answer.json").read_text(encoding="utf-8"))
SLOW_MS = 240_000  # 첫 요청의 Docling 모델 로드·변환 대기 상한


def ns(s):
    return re.sub(r"\s+", "", s or "")


def open_app(page):
    page.goto(URL)
    page.get_by_test_id("app-root").wait_for()


def pick(page, path):
    page.set_input_files('[data-testid="file-input"]', str(path))


def live(page):
    return page.get_by_test_id("live-region").inner_text()


def blocks_in_dom(page):
    return page.evaluate(
        """() => [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].map(e => ({
            id: e.dataset.blockId, kind: e.dataset.kind, page: Number(e.dataset.page),
            text: e.dataset.kind === 'figure' ? '' : e.textContent }))"""
    )


def log_events(page, doc_id):
    r = page.request.get(f"http://127.0.0.1:5173/api/documents/{doc_id}/log")
    assert r.status == 200
    return r.json()["events"]


def count(events, name):
    return sum(1 for e in user_events(events) if e["event"] == name)  # T54: 사용자 요청만


def test_q_fr001_1_q_fr002_2_3_real_open_sample_reads_first_segment_in_one_column(page):
    # 느린 이유: 실제 Docling 변환(1–5쪽)이 한 번 일어난다. 모든 단언이 이 한 번의 결과를 공유한다.
    reqs = []
    page.on("request", lambda r: reqs.append((r.method, r.url)) if "/api/" in r.url and not is_prefetch_request(r) else None)
    open_app(page)
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as upload:
        pick(page, SAMPLES / "sample-11p.pdf")
    assert upload.value.status == 201
    doc_id = upload.value.json()["documentId"]

    # 열기: 총 쪽수는 변환 없이 표시된다
    page.get_by_test_id("total-pages").wait_for()
    assert page.get_by_test_id("total-pages").inner_text() == "총 11쪽"
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    assert page.get_by_test_id("segment-status").inner_text() == "1–5쪽 준비 완료"
    assert page.get_by_test_id("total-pages").inner_text() == "총 11쪽"
    assert live(page) == "1–5쪽 준비 완료"
    posts = [u.split("/api")[1] for m, u in reqs if m == "POST"]
    # T53(DEC-383·384): 앱을 열면 서버 준비 POST가 정확히 1번 더 나간다. 그것을 뺀 나머지는 기존 단언과 같다(문서 요청은 업로드와 [1–5] 한 번뿐)
    assert posts.count("/warmup") == 1, posts
    assert [p for p in posts if p != "/warmup"] == ["/documents", f"/documents/{doc_id}/segments"]

    # 정답표 1–5쪽 블록이 같은 순서·같은 쪽·같은 텍스트로 DOM에 있다(Q-FR001-1, 공백 정규화)
    exp = [b for b in KEY["blocks"] if b["page"] <= 5]
    got = blocks_in_dom(page)
    assert len(got) == len(exp)
    for i, (g, x) in enumerate(zip(got, exp)):
        assert (g["kind"], g["page"], ns(g["text"])) == (x["kind"], x["page"], ns(x.get("text", ""))), i
    # 쪽마다 원본 쪽 표시가 있다
    assert page.get_by_test_id("page-mark").all_inner_texts() == [f"{p}쪽" for p in range(1, 6)]
    assert page.get_by_test_id("no-text-notice").count() == 0

    # 이미지가 모두 로드됨(그림 2·4쪽 두 개)
    page.wait_for_function("[...document.querySelectorAll('.fig img')].length === 2 && [...document.querySelectorAll('.fig img')].every(i => i.complete && i.naturalWidth > 0)")

    # 가로 넘침 0 (Q-FR002-2)
    assert page.evaluate("(() => { const b = document.querySelector('[data-testid=reader-body]'); return b.scrollWidth - b.clientWidth; })()") <= 0
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert page.evaluate("document.body.scrollWidth") <= 390

    # 그림 비율 ±1%: 두 그림 모두
    for r in page.evaluate("[...document.querySelectorAll('.fig img')].map(i => { const b = i.getBoundingClientRect(); return [b.width, b.height, i.naturalWidth, i.naturalHeight]; })"):
        w, h, nw, nh = r
        assert abs((w / h) / (nw / nh) - 1) <= 0.01, r

    # 지정 그림 쌍(4쪽 fig-2): 그림과 캡션이 같은 뷰포트 안, 캡션이 그림 바로 아래 (Q-FR002-3)
    pair = next(p for p in KEY["figurePairs"] if p["figureKey"] == "fig-2")
    assert pair["page"] == 4
    cap = page.locator("figcaption", has_text=re.compile(r"\s*".join(map(re.escape, ns(pair["captionText"])[:8]))))
    assert cap.count() == 1
    assert ns(cap.inner_text()) == ns(pair["captionText"])
    fig = page.locator("figure.fig", has=cap)
    img = fig.locator("img")
    cap.scroll_into_view_if_needed()
    ib, cb = img.bounding_box(), cap.bounding_box()
    vh = page.evaluate("window.innerHeight")
    assert ib["y"] >= 0 and cb["y"] + cb["height"] <= vh  # 한 쌍이 같은 화면에 함께 보인다
    gap = cb["y"] - (ib["y"] + ib["height"])
    assert -1 <= gap <= 24, gap  # 캡션이 그림 바로 아래
    # T30(DR-05 §4, DEC-211 승인, DEC-095 같은 의미): 그림이 카드 가운데로 와서 "왼쪽 x 일치" 대신 "가로 중심 일치 + 그림 가로 범위가 캡션 폭 안"
    assert abs((ib["x"] + ib["width"] / 2) - (cb["x"] + cb["width"] / 2)) <= 2, (ib, cb)
    assert ib["x"] >= cb["x"] - 2 and ib["x"] + ib["width"] <= cb["x"] + cb["width"] + 2, (ib, cb)
    # T30(DEC-211): img는 확대 트리거 버튼 안. figure 직계 자식 = [BUTTON, FIGCAPTION], 버튼의 직계 자식 중 IMG는 정확히 1개이고 위에서 잰 img와 같은 요소(장식 배지 span은 허용)
    assert fig.locator("> *").evaluate_all("els => els.map(e => e.tagName)") == ["BUTTON", "FIGCAPTION"]
    assert fig.locator("> button > img").count() == 1
    assert img.evaluate("(i) => { const b = i.closest('figure').querySelector(':scope > button'); return [...b.children].filter(c => c.tagName === 'IMG').length === 1 && i.parentElement === b; }")

    # 테마·언어를 읽기 화면에서 바꿔도 같은 블록, 추가 요청 0, 본문 불변 (Q-UI001-2·Q-UI002-2 의 읽기 화면 부분)
    before_events = log_events(page, doc_id)
    assert count(before_events, "parse") == 1 and count(before_events, "open") == 1
    n_reqs = len(reqs)
    body_before = page.evaluate("document.querySelector('[data-testid=reader-body]').innerText")  # 쪽 표시 포함 화면 텍스트(언어 전환 전)
    text_before = [(b["id"], b["kind"], b["page"], b["text"]) for b in blocks_in_dom(page)]
    # 읽던 자리(캡션이 화면 안)에서 바꾸는 상황을 만들려고 스크롤하지 않는 click 이벤트를 쓴다
    # (Playwright의 click()은 버튼을 보이려고 맨 위로 스크롤한다. 머리글 스크롤 보정은 T11 앵커 범위)
    cap_y_before = cap.bounding_box()["y"]
    open_menu(page, "theme-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="어둡게").dispatch_event("click")
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="English").dispatch_event("click")
    page.wait_for_function("document.documentElement.lang === 'en'")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    assert page.get_by_test_id("total-pages").inner_text() == "11 pages total"
    assert page.get_by_test_id("segment-status").inner_text() == "Pages 1–5 ready"
    assert live(page) == "Pages 1–5 ready"
    assert page.get_by_test_id("page-mark").all_inner_texts() == [f"Page {p}" for p in range(1, 6)]
    assert [(b["id"], b["kind"], b["page"], b["text"]) for b in blocks_in_dom(page)] == text_before  # PDF 본문은 원문 그대로
    assert cap.is_visible() and ns(cap.inner_text()) == ns(pair["captionText"])  # 같은 그림 쌍이 계속 보임
    cb2 = cap.bounding_box()
    assert 0 <= cb2["y"] and cb2["y"] + cb2["height"] <= vh  # 같은 자리에서 같은 그림 쌍이 화면 안에 있다
    assert abs(cb2["y"] - cap_y_before) <= 2  # 읽던 자리가 화면에서 움직이지 않는다(브라우저 스크롤 고정)
    open_menu(page, "theme-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="Light").dispatch_event("click")
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="한국어").dispatch_event("click")
    page.wait_for_function("document.documentElement.lang === 'ko'")
    assert page.get_by_test_id("segment-status").inner_text() == "1–5쪽 준비 완료"
    assert [(b["id"], b["kind"], b["page"], b["text"]) for b in blocks_in_dom(page)] == text_before
    assert page.evaluate("document.querySelector('[data-testid=reader-body]').innerText") == body_before
    # 추가 /documents·/segments 요청 0, 로그의 parse·segment_request·open 증가 0
    assert [(m, u) for m, u in reqs[n_reqs:] if m == "POST" or "/segments" in u or u.endswith("/api/documents")] == []
    after_events = log_events(page, doc_id)
    for name in ("parse", "segment_request", "open", "cache_hit"):
        assert count(after_events, name) == count(before_events, name), name
    assert_prefetch_at_most_next(log_counts(before_events), log_counts(after_events))
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


# ---------- 오류 입력 (R, 변환 없음) ----------

INVALID = [
    ("not-a-pdf.pdf", "PDF 파일이 아닙니다"),
    ("corrupt.pdf", "손상된 PDF"),
    ("encrypted.pdf", "암호로 보호된 PDF"),
]


def assert_error_screen(page, ko_text):
    err = page.get_by_test_id("open-error")
    err.wait_for()
    assert ko_text in err.inner_text()
    assert page.get_by_test_id("screen-open").is_visible()
    assert page.get_by_test_id("screen-reader").count() == 0  # 읽기 화면 미진입
    assert page.get_by_test_id("segment-status").count() == 0  # 읽기 완료 표시 없음
    assert page.get_by_test_id("reader-body").count() == 0
    choose = page.get_by_test_id("choose-file")
    assert choose.inner_text() == "다른 파일 선택" and choose.is_enabled()
    assert ko_text in live(page) and "준비 실패" in live(page)


@pytest.mark.parametrize("name,ko_text", INVALID)
def test_q_fr001_3_real_invalid_input_shows_reason_and_reselect_path(page, name, ko_text):
    open_app(page)
    pick(page, SAMPLES / "invalid" / name)
    assert_error_screen(page, ko_text)
    if name == "encrypted.pdf":
        assert page.locator("input[type=password]").count() == 0  # 비밀번호 입력은 지원하지 않는다(DEC-033)
    # 다른 파일 선택 경로: 같은 입력으로 다른 오류 파일을 고르면 그 오류로 바뀐다(같은 파일 재선택도 허용)
    other = "corrupt.pdf" if name != "corrupt.pdf" else "not-a-pdf.pdf"
    other_text = dict(INVALID)[other]
    pick(page, SAMPLES / "invalid" / other)
    page.wait_for_function("t => document.querySelector('[data-testid=open-error]')?.textContent.includes(t)", arg=other_text)
    pick(page, SAMPLES / "invalid" / other)  # 같은 파일 재선택
    page.wait_for_function("t => document.querySelector('[data-testid=open-error]')?.textContent.includes(t)", arg=other_text)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


def test_q_fr001_3_real_english_ui_error_text(page):
    open_app(page)
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="English").click()
    pick(page, SAMPLES / "invalid" / "encrypted.pdf")
    err = page.get_by_test_id("open-error")
    err.wait_for()
    assert "password-protected" in err.inner_text()
    assert page.get_by_test_id("choose-file").inner_text() == "Choose another file"
    assert "password-protected" in live(page) and "failed" in live(page)
    assert page.get_by_test_id("screen-reader").count() == 0


def test_q_fr001_3_real_no_text_layer_fails_without_parser_and_not_ready(page):
    open_app(page)
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as upload:
        pick(page, SAMPLES / "invalid" / "no-text-layer.pdf")
    assert upload.value.status == 201
    doc_id = upload.value.json()["documentId"]
    assert_error_screen(page, "텍스트층이 없는 PDF")
    assert page.get_by_test_id("total-pages").inner_text() == "총 1쪽"
    ev = log_events(page, doc_id)
    assert count(ev, "parse") == 0 and prefetched(ev) == []  # Docling 호출 0
    assert count(ev, "open") >= 1


# ---------- M: 응답 가로채기 ----------

def sample_seg(doc_id, **over):
    seg = {
        "documentId": doc_id, "startPage": 1, "endPage": 5, "status": "done", "cacheHit": False, "noTextPages": [],
        "blocks": [
            {"blockId": f"{doc_id}:p1:b0", "kind": "heading", "readingOrder": 0, "page": 1, "bbox": [0.1, 0.1, 0.9, 0.2], "text": "가짜 제목"},
            {"blockId": f"{doc_id}:p1:b1", "kind": "paragraph", "readingOrder": 1, "page": 1, "bbox": [0.1, 0.2, 0.9, 0.3], "text": "가짜 문단"},
        ],
    }
    seg.update(over)
    return seg


def hold_segments(page):
    held = []
    page.route("**/api/documents/*/segments", lambda route: held.append(route))
    return held


def wait_held(page, held):
    for _ in range(100):  # 핸들러는 Playwright가 이벤트를 처리하는 동안 실행된다
        if held:
            return
        page.wait_for_timeout(100)
    raise AssertionError("segments request was not seen")


def test_q_nf_a11y_1_mock_preparing_then_done_text_and_no_text_notice(page):
    held = hold_segments(page)
    open_app(page)
    pick(page, SAMPLES / "sample-11p.pdf")  # 업로드는 실제 서버(변환 없음), 구간 응답만 가짜
    page.get_by_test_id("open-status").wait_for()
    page.wait_for_function("document.querySelector('[data-testid=open-status]').textContent === '1–5쪽 준비 중'")
    assert live(page) == "1–5쪽 준비 중"
    assert page.get_by_test_id("total-pages").inner_text() == "총 11쪽"
    assert page.get_by_test_id("choose-file").is_disabled()
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="English").click()
    assert page.get_by_test_id("open-status").inner_text() == "Pages 1–5 preparing"
    assert live(page) == "Pages 1–5 preparing"
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="한국어").click()
    wait_held(page, held)
    assert len(held) == 1
    doc_id = json.loads(held[0].request.post_data)  # {startPage,endPage}
    assert doc_id == {"startPage": 1, "endPage": 5}
    did = held[0].request.url.split("/documents/")[1].split("/")[0]
    held[0].fulfill(status=200, content_type="application/json", body=json.dumps(sample_seg(did, noTextPages=[2])))
    page.get_by_test_id("screen-reader").wait_for()
    assert page.get_by_test_id("segment-status").inner_text() == "1–5쪽 준비 완료"
    assert live(page) == "1–5쪽 준비 완료"
    assert page.get_by_test_id("page-mark").all_inner_texts() == ["1쪽", "2쪽"]
    notice = page.get_by_test_id("no-text-notice")
    assert "텍스트층이 없" in notice.inner_text()
    assert notice.locator("xpath=ancestor::section").get_attribute("data-page") == "2"
    # T08: 안내가 있는 쪽 구분에 원본 보기 진입 버튼이 있다(안내 문단 자체는 버튼을 품지 않는다)
    assert page.get_by_test_id("no-text-notice").locator("button").count() == 0
    assert page.locator('section[data-page="2"]').get_by_test_id("open-original").inner_text() == "원본 2쪽 보기"


def test_q_fr001_3_mock_segment_failure_shows_failed_text_and_reselect(page):
    held = hold_segments(page)
    open_app(page)
    pick(page, SAMPLES / "sample-11p.pdf")
    page.wait_for_function("document.querySelector('[data-testid=open-status]')?.textContent === '1–5쪽 준비 중'")
    wait_held(page, held)
    did = held[0].request.url.split("/documents/")[1].split("/")[0]
    failed = sample_seg(did, status="failed", blocks=[], error={"code": "parse_failed", "message": "Conversion failed."})
    held[0].fulfill(status=500, content_type="application/json", body=json.dumps(failed))
    assert_error_screen(page, "본문을 변환하지 못했습니다")
    assert "Conversion failed." not in page.get_by_test_id("open-error").inner_text()  # 서버 message가 아니라 코드로 찾은 문구
    assert page.get_by_test_id("total-pages").inner_text() == "총 11쪽"
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="English").click()
    assert "Could not convert the text" in page.get_by_test_id("open-error").inner_text()
    assert "failed" in live(page)


def test_q_fr001_3_mock_network_error_shows_message_and_reselect(page):
    open_app(page)
    page.route("**/api/documents", lambda route: route.abort())
    pick(page, SAMPLES / "sample-11p.pdf")
    assert_error_screen(page, "서버에 연결하지 못했습니다")
