"""T10 문단 북마크 e2e (Q-FR004-1~3). 실제 서버 + 시스템 Chrome 390px, 실제 샘플 PDF·정답표.

R = 실제 샘플 + 실제 서버(Docling) + 실제 브라우저. 서버는 세션당 1회 기동(conftest)이라 로그가 테스트 사이에 누적된다(C-09):
로그 단언은 시작 스냅샷과의 차이로 한다. 글꼴·크기·줄 간격 UI는 T11 범위라 없다: 해당 설정 키를 저장소에 직접 써서
"설정과 무관하게 같은 blockId" 부분만 확인한다(실제 적용 조합은 T11·T12).
"""
import json
import sys
import re
from pathlib import Path

from conftest import bar_toggle, close_sheet, dock_bookmark_count, open_menu, open_sheet, select_paragraph, show_chrome
from prefetch_rules import assert_prefetch_at_most_next, assert_user_log_unchanged, is_prefetch_request, log_counts, user_events

URL = "http://127.0.0.1:5173/"
ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
KEY = json.loads((SAMPLES / "sample-11p.answer.json").read_text(encoding="utf-8"))
SLOW_MS = 240_000  # Docling 모델 로드·변환 대기 상한
TARGET = KEY["designated"]["bookmarkBlock"]  # 4쪽 왼쪽 칸 두 번째 문단


def ns(s):
    return re.sub(r"\s+", "", s or "")


def log_events(page, doc_id):
    r = page.request.get(f"http://127.0.0.1:5173/api/documents/{doc_id}/log")
    assert r.status == 200
    return r.json()["events"]


def open_sample(page, name="sample-11p.pdf"):
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        page.set_input_files('[data-testid="file-input"]', str(SAMPLES / name))
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    return up.value.json()["documentId"]


def fresh(page):
    page.goto(URL)
    page.get_by_test_id("app-root").wait_for()


def block_id_for(page, text):
    """DOM의 문단 중 본문이 정답표 text와 같은 것의 blockId."""
    want = ns(text)
    return page.evaluate(
        """(want) => { const els = [...document.querySelectorAll('[data-testid="reader-body"] p[data-kind="paragraph"]')];
            const e = els.find(x => x.textContent.replace(/\\s+/g, '') === want); return e ? e.dataset.blockId : null; }""",
        want,
    )


def in_viewport(page, block_id):
    return page.evaluate(
        """(id) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id);
            if (!e) return false; const r = e.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight && r.bottom > 0; }""",
        block_id,
    )


def block_text(page, block_id):
    return page.evaluate(
        """(id) => { const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => x.dataset.blockId === id);
            return e ? e.textContent : null; }""",
        block_id,
    )


def mark_for(page, block_id):
    return page.locator(f'[data-testid="bookmark-mark"][data-for-block="{block_id}"]')


def open_list(page):
    # T23: 목록은 하단 독 북마크 칸(`bookmark-toggle`, aria-expanded = 시트 열림)으로 여는 바텀시트 안에 있다
    open_sheet(page, "bookmarks")
    assert page.get_by_test_id("bookmark-toggle").get_attribute("aria-expanded") == "true"
    page.get_by_test_id("bookmark-list").wait_for()


def items(page):
    return page.get_by_test_id("bookmark-item").count()


def assert_no_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert page.evaluate("document.body.scrollWidth") <= 390
    opened = page.get_by_test_id("bookmark-panel").count() == 0
    if opened:  # T23: 목록 패널은 시트 안에만 있으므로 닫혀 있으면 열어서 잰 뒤 닫는다
        open_list(page)
    assert page.evaluate("(() => { const b = document.querySelector('[data-testid=bookmark-panel]'); return b.scrollWidth - b.clientWidth; })()") <= 0
    if opened:
        close_sheet(page)
    assert page.evaluate("(() => { const b = document.querySelector('[data-testid=reader-body]'); return b.scrollWidth - b.clientWidth; })()") <= 0


def live(page):
    return page.get_by_test_id("live-region").inner_text()


def test_q_fr004_1_2_3_real_page4_bookmark_add_list_remove_reopen_other_pdf_no_parse(page):
    # 느린 이유: 실제 Docling 변환(첫 구간 [1–5], 앞선 테스트가 이미 했으면 서버 캐시). 모든 단언이 이 한 흐름을 공유한다.
    fresh(page)
    doc_id = open_sample(page)
    bid = block_id_for(page, TARGET["text"])
    assert bid and bid.endswith(":p4:b2"), bid  # 정답표 4쪽 지정 문단 == DOM 문단, 쪽 안 순번 2
    base = log_events(page, doc_id)
    assert dock_bookmark_count(page) == "북마크 0"  # T23: 독 북마크 칸의 개수 글자(구 "북마크 목록 (0)")

    # 추가(T16: 문단 선택 -> 막대 버튼): 목록에 1건, 같은 문단을 다시 선택하면 막대 버튼은 글자로 "북마크 해제", 알림, 추가 버튼은 없음(중복 추가 불가)
    assert page.locator('[data-testid="bookmark-toggle-block"]').count() == 0
    bar_toggle(page, bid)
    select_paragraph(page, bid)
    assert page.get_by_test_id("bookmark-selection-action").inner_text() == "북마크 해제"
    assert page.get_by_test_id("bookmark-selection-action").get_attribute("aria-pressed") == "true"
    assert mark_for(page, bid).count() == 1 and "북마크됨" in mark_for(page, bid).get_attribute("aria-label")
    page.evaluate("getSelection().removeAllRanges()")
    assert live(page) == "4쪽 북마크를 추가했습니다."
    assert dock_bookmark_count(page) == "북마크 1"
    open_list(page)
    assert items(page) == 1
    item = page.get_by_test_id("bookmark-item").first
    assert item.get_attribute("data-block-id") == bid and item.get_attribute("data-page") == "4"
    assert ns(page.get_by_test_id("bookmark-go").inner_text()).startswith("4쪽·" + ns(TARGET["text"])[:10])
    stored = page.evaluate(f"JSON.parse(localStorage.getItem('flowreader.bookmarks.{doc_id}'))")
    assert [(b["documentId"], b["page"], b["blockId"]) for b in stored] == [(doc_id, 4, bid)]
    assert_no_overflow(page)

    # 선택: 다른 쪽으로 올라갔다가 목록 선택 → 같은 문단이 뷰포트 안
    page.evaluate("window.scrollTo(0, 0)")
    assert not in_viewport(page, bid)
    open_list(page)
    page.get_by_test_id("bookmark-go").click()
    page.wait_for_function("(id) => { const e=[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x=>x.dataset.blockId===id); const r=e.getBoundingClientRect(); return r.top>=0 && r.top<innerHeight; }", arg=bid)
    assert ns(block_text(page, bid)) == ns(TARGET["text"])
    assert live(page) == "4쪽 북마크로 이동했습니다."

    # 해제 → 사라짐, 다시 추가 (이동하면 시트는 닫힌다. 선택 막대는 시트가 닫혀 있을 때만 보인다)
    assert page.get_by_test_id("sheet-bookmarks").count() == 0
    bar_toggle(page, bid)
    open_list(page)
    assert items(page) == 0
    assert page.get_by_test_id("bookmark-empty").inner_text() == "저장한 북마크가 없습니다."
    assert live(page) == "4쪽 북마크를 해제했습니다."
    close_sheet(page)
    bar_toggle(page, bid)
    assert dock_bookmark_count(page) == "북마크 1"

    # Q-FR004-3: 저장·해제·목록·선택(준비된 구간) 동안 서버 로그가 하나도 늘지 않았다(parse 0 포함)
    assert_user_log_unchanged(base, log_events(page, doc_id))  # T54: 사용자 요청 줄은 그대로, 미리 준비는 바로 다음 창 1건 이하

    # 새로고침 → 같은 파일 재선택(+설정 키를 바꿔 둠: 적용 UI는 T11) → 목록 복원 → 선택 → 같은 문단
    page.evaluate("localStorage.setItem('flowreader.fontSizePx','24'); localStorage.setItem('flowreader.lineHeight','2'); localStorage.setItem('flowreader.font','serif')")
    snap = log_events(page, doc_id)
    posts = []
    page.on("request", lambda r: posts.append(json.loads(r.post_data or "{}")) if r.method == "POST" and r.url.endswith("/segments") and not is_prefetch_request(r) else None)
    page.reload()
    page.get_by_test_id("app-root").wait_for()
    assert open_sample(page) == doc_id  # 같은 PDF는 같은 documentId
    open_list(page)
    assert items(page) == 1
    page.evaluate("window.scrollTo(0, 0)")
    page.get_by_test_id("bookmark-go").click()
    page.wait_for_function("(id) => { const e=[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x=>x.dataset.blockId===id); const r=e.getBoundingClientRect(); return r.top>=0 && r.top<innerHeight; }", arg=bid)
    assert ns(block_text(page, bid)) == ns(TARGET["text"])  # 재열기 후 같은 문단 == 정답표
    now = log_events(page, doc_id)
    assert_prefetch_at_most_next(log_counts(snap), log_counts(now))
    ev = user_events(now)[len(user_events(snap)):]
    parses = [e for e in ev if e["event"] == "parse"]
    assert all((e["start"], e["end"]) == (1, 5) for e in parses) and len(parses) <= 1  # [1–5]만(서버 캐시 적중이면 0)
    assert all(e.get("end", 0) <= 5 for e in ev)  # 6–10·11쪽 요청·변환 없음
    assert [(p["startPage"], p["endPage"]) for p in posts] == [(1, 5)]  # 북마크 선택은 추가 구간 요청 없음
    assert_no_overflow(page)

    # 다른 PDF(자체 제작 2번째 샘플)에서는 이 목록이 없다. 다시 원래 PDF를 열면 돌아온다.
    # T23: 읽기 화면의 "문서 열기"는 상단 읽기 바의 ← 버튼(접근성 이름 "문서 열기 · {파일 이름}", D-1). 안 C로 숨었으면 먼저 복귀
    show_chrome(page)
    page.get_by_role("button", name="문서 열기").click()
    other = open_sample(page, "sample-other-3p.pdf")
    assert other != doc_id
    assert dock_bookmark_count(page) == "북마크 0"
    open_list(page)
    assert items(page) == 0
    close_sheet(page)
    show_chrome(page)
    page.get_by_role("button", name="문서 열기").click()
    assert open_sample(page) == doc_id
    assert dock_bookmark_count(page) == "북마크 1"

    # 언어 전환: 문구·알림이 영어로, 본문은 원문 그대로, 추가 서버 로그 0
    snap = log_events(page, doc_id)
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="English").dispatch_event("click")
    assert dock_bookmark_count(page) == "Bookmarks 1"
    select_paragraph(page, bid)
    assert page.get_by_test_id("bookmark-selection-action").inner_text() == "Remove bookmark"
    assert "Bookmarked" in mark_for(page, bid).get_attribute("aria-label")
    page.evaluate("getSelection().removeAllRanges()")
    assert ns(block_text(page, bid)) == ns(TARGET["text"])
    assert_user_log_unchanged(snap, log_events(page, doc_id))
    assert_no_overflow(page)


def test_q_fr004_3_real_unprepared_segment_bookmark_requests_only_that_segment(page):
    # 느린 이유: 실제 Docling [6–10] 변환(서버 캐시에 있으면 적중). 새로고침 후 선택 시 요청 범위를 네트워크로 직접 센다.
    fresh(page)
    doc_id = open_sample(page)
    p8 = [b for b in KEY["blocks"] if b["page"] == 8 and b["kind"] == "paragraph"][0]
    page.get_by_test_id("next-segment").click()
    page.wait_for_function("document.querySelector('[data-testid=segment-status]')?.textContent === '1–10쪽 준비 완료'", timeout=SLOW_MS)
    bid = block_id_for(page, p8["text"])
    assert bid and ":p8:" in bid
    bar_toggle(page, bid)
    assert dock_bookmark_count(page) == "북마크 1"

    # 새 세션: 1–5쪽만 준비된 상태에서 8쪽 북마크 선택 → [6–10]만 요청, 11쪽·1–5 재요청 없음
    snap = log_events(page, doc_id)
    posts = []
    page.on("request", lambda r: posts.append(json.loads(r.post_data or "{}")) if r.method == "POST" and r.url.endswith("/segments") and not is_prefetch_request(r) else None)
    page.reload()
    page.get_by_test_id("app-root").wait_for()
    open_sample(page)
    assert page.get_by_test_id("segment-status").inner_text() == "1–5쪽 준비 완료"
    open_list(page)
    assert items(page) == 1
    page.get_by_test_id("bookmark-go").click()
    page.wait_for_function("document.querySelector('[data-testid=segment-status]')?.textContent === '1–10쪽 준비 완료'", timeout=SLOW_MS)
    page.wait_for_function("(id) => { const e=[...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x=>x.dataset.blockId===id); if(!e) return false; const r=e.getBoundingClientRect(); return r.top>=0 && r.top<innerHeight; }", arg=bid)
    assert ns(block_text(page, bid)) == ns(p8["text"])
    assert [(p["startPage"], p["endPage"]) for p in posts] == [(1, 5), (6, 10)]
    now = log_events(page, doc_id)
    assert_prefetch_at_most_next(log_counts(snap), log_counts(now))
    ev = user_events(now)[len(user_events(snap)):]
    assert all(e.get("end", 0) <= 10 for e in ev) and not any(e["event"] == "parse" and e["end"] >= 11 for e in ev)
    assert page.get_by_test_id("segment-pending").inner_text() == "남은 1쪽은 필요할 때 준비"
    assert live(page) == "8쪽 북마크로 이동했습니다."
    assert_no_overflow(page)
