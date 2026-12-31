"""T11a 구간 요청 대기 표시 e2e (Q-NF-A11Y-1, Q-UI-CACHE-1 부분, Q-FR003 회귀). 실제 서버 + 시스템 Chrome 390px, 실제 샘플 PDF.

R = 실제 샘플 + 실제 서버(Docling) + 실제 브라우저. 표시 판정은 R이다.
지연 route는 요청을 약 1.5초 붙잡았다가 그대로 실제 서버로 보낸다(응답은 실제 서버 것, R). 실패 주입(500 parse_failed)은 M이다.
서버는 세션당 1회 기동이라 로그가 테스트 사이에 누적된다(C-09): 로그 단언은 시작 스냅샷과의 차이로 한다.
"""
import json
import re
from pathlib import Path

import pytest

from conftest import bar_toggle, close_sheet, move_segment, open_sheet, pick_menu
from prefetch_rules import assert_prefetch_at_most_next, is_prefetch_request, log_counts, user_events

URL = "http://127.0.0.1:5173/"
ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
SLOW_MS = 240_000  # Docling 모델 로드·변환 대기 상한 (첫 구간이 서버 캐시에 없을 때)
DELAY_MS = 1500


def log_events(page, doc_id):
    r = page.request.get(f"http://127.0.0.1:5173/api/documents/{doc_id}/log")
    assert r.status == 200
    return r.json()["events"]


def delta(before, after):
    """시작 스냅샷 대비 사용자 요청의 이벤트 이름별 증가 수와 새 이벤트. 미리 준비 변환은 바로 다음 창 1건 이하인지 본다(T54)."""
    assert_prefetch_at_most_next(log_counts(before), log_counts(after))
    new = user_events(after)[len(user_events(before)):]
    out = {}
    for e in new:
        out[e["event"]] = out.get(e["event"], 0) + 1
    return out, new


def fresh(page):
    page.goto(URL)
    page.get_by_test_id("app-root").wait_for()


def delay_segments(page, ms=DELAY_MS):
    def handler(route):
        if is_prefetch_request(route.request):  # T54: 미리 준비 요청은 붙잡거나 바꾸지 않고 서버로 보낸다
            route.continue_()
            return
        page.wait_for_timeout(ms)
        route.continue_()

    page.route("**/segments", handler)
    return handler


def open_sample_wait(page):
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        page.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    return up.value.json()["documentId"]


def n_ind(page):
    return page.get_by_test_id("preparing-indicator").count()


def no_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    assert page.evaluate("document.body.scrollWidth <= document.documentElement.clientWidth")


def live(page):
    return page.get_by_test_id("live-region").inner_text()


def set_theme(page, value):
    pick_menu(page, "theme-group", value)  # T22: 머리글 팝오버를 열고 고른다
    page.wait_for_function(f"document.documentElement.dataset.theme === '{value}'")


def set_lang(page, value):
    pick_menu(page, "lang-group", value)  # T22: 머리글 팝오버를 열고 고른다


def chunk_info(page):
    return page.evaluate(
        """() => { const c = document.querySelector('[data-testid="preparing-bar-chunk"]'); const s = getComputedStyle(c);
            const bar = document.querySelector('[data-testid="preparing-bar"]'); const b = getComputedStyle(bar);
            return { name: s.animationName, tf: s.transform, bg: s.backgroundColor, img: s.backgroundImage, barBg: b.backgroundColor,
                     pageBg: getComputedStyle(document.body).backgroundColor, h: bar.getBoundingClientRect().height,
                     w: bar.getBoundingClientRect().width, chunkW: c.getBoundingClientRect().width,
                     hasRole: !!document.querySelector('[data-testid="preparing-indicator"] [role], [data-testid="preparing-indicator"] [aria-live]'),
                     hidden: bar.getAttribute('aria-hidden'),
                     dur: s.animationDuration, iter: s.animationIterationCount, opacity: parseFloat(s.opacity) }; }"""
    )


def rect(page, tid, nth=0):
    return page.evaluate(
        """([t, n]) => { const r = document.querySelectorAll(`[data-testid="${t}"]`)[n].getBoundingClientRect(); return { x: r.x, y: r.y + scrollY, w: r.width, h: r.height, r: r.right, b: r.bottom + scrollY }; }""",
        [tid, nth],
    )


def overlap(a, b):
    return not (a["r"] <= b["x"] or b["r"] <= a["x"] or a["b"] <= b["y"] or b["b"] <= a["y"])


def live_regions(page):
    return page.evaluate("document.querySelectorAll('[role=status], [aria-live]').length")


def test_q_nf_a11y_1_real_first_segment_indicator_moves_text_light_ko(page):
    # 느린 이유: 첫 구간 요청을 실제 서버로 보낸다(서버 캐시가 비어 있으면 실제 Docling 변환). 지연 route로 표시가 안정적으로 보인다.
    fresh(page)
    delay_segments(page)
    page.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    page.wait_for_function(
        "(document.querySelector('[data-testid=open-status]')||{}).textContent?.includes('준비 중')", timeout=SLOW_MS
    )
    assert n_ind(page) == 1
    assert "1–5쪽 준비 중" == page.get_by_test_id("open-status").inner_text()
    assert page.get_by_test_id("preparing-indicator").locator("[data-testid=open-status]").count() == 1
    assert live(page) == "1–5쪽 준비 중"
    assert live_regions(page) == 1  # 알림 영역 한 곳뿐(컴포넌트 안 0)
    info = chunk_info(page)
    assert info["name"] != "none" and info["hidden"] == "true" and not info["hasRole"]
    assert abs(info["h"] - 6) <= 1
    assert info["bg"] != info["barBg"] and info["barBg"] != info["pageBg"]  # 두 색이 배경과 구분됨
    assert "%" not in page.get_by_test_id("preparing-indicator").inner_text()
    t1 = info["tf"]
    page.wait_for_timeout(300)
    t2 = chunk_info(page)["tf"]
    assert t1 != t2, (t1, t2)  # 막대 조각이 움직인다
    no_overflow(page)
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    assert n_ind(page) == 0


@pytest.mark.parametrize("theme,lang", [("dark", "en"), ("light", "ko"), ("light", "en"), ("dark", "ko")])
def test_q_nf_a11y_1_real_reduced_motion_indicator_pulses_without_moving(page, theme, lang):
    # T16(DEC-096): reduce에서도 대기 표시가 "살아 있음"을 보인다: 이동·크기 변화 없이 불투명도만 2초 주기로 오간다.
    # (옛 이름 ..._dark_english_reduced_motion_indicator_static: 정지 줄무늬 단언을 같은 의미로 옮김. 글자·구조 단언은 그대로.)
    fresh(page)
    set_theme(page, theme)
    set_lang(page, lang)
    page.emulate_media(reduced_motion="reduce")
    delay_segments(page, 6000)  # 1.6초 샘플링 동안 대기 표시가 남도록 기본(1.5초)보다 길게
    page.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    want = "preparing" if lang == "en" else "준비 중"
    page.wait_for_function(
        "(w) => (document.querySelector('[data-testid=open-status]')||{}).textContent?.includes(w)", arg=want, timeout=SLOW_MS
    )
    assert n_ind(page) == 1
    text = page.get_by_test_id("open-status").inner_text()
    assert text == ("Pages 1–5 preparing" if lang == "en" else "1–5쪽 준비 중") and live(page) == text
    assert live_regions(page) == 1
    a = chunk_info(page)
    # 이동 애니메이션이 아니고(preparing-slide 아님), 2초 이상 주기로 무한 반복
    assert a["name"] not in ("none", "preparing-slide"), a
    assert max(float(x.strip().rstrip("s")) for x in a["dur"].split(",")) >= 2.0 and a["iter"] == "infinite", a
    assert abs(a["chunkW"] - a["w"]) <= 1  # 이동 없는 트랙 전체 폭
    assert a["barBg"] != a["pageBg"] and a["img"] == "none"  # 줄무늬 0
    assert a["bg"] != a["barBg"]  # 조각색이 트랙색과 구분됨
    ops, tfs = [], set()
    for _ in range(5):  # 0, 400, 800, 1200, 1600ms
        c = chunk_info(page)
        ops.append(c["opacity"])
        tfs.add(c["tf"])
        page.wait_for_timeout(400)
    assert len(tfs) == 1, tfs  # 이동 없음(transform 동일)
    assert max(ops) - min(ops) >= 0.4, ops  # 깜박임이 실제로 일어남
    assert page.get_by_test_id("open-status").is_visible()  # 글자는 그대로
    assert abs(a["h"] - 6) <= 1
    assert a["hidden"] == "true" and not a["hasRole"]
    assert page.locator('[role=progressbar]').count() == 0 and "%" not in page.get_by_test_id("preparing-indicator").inner_text()
    no_overflow(page)
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)
    assert n_ind(page) == 0


def test_q_fr003_1_3_real_next_and_move_indicator_end_of_panel_no_log_change(page):
    fresh(page)
    doc_id = open_sample_wait(page)
    assert n_ind(page) == 0
    delay_segments(page)
    top = {t: rect(page, t) for t in ("reader-body", "reading-position")}
    base = log_events(page, doc_id)

    # 다음 구간 읽기: 요청 중 표시 1개, 패널 맨 끝, 위쪽 요소 y 불변, 겹침 0
    page.get_by_test_id("next-segment").click()
    page.get_by_test_id("segment-more-status").wait_for()
    assert n_ind(page) == 1 and page.get_by_test_id("bookmark-wait-status").count() == 0
    assert page.get_by_test_id("segment-more-status").inner_text() == "6–10쪽 준비 중"
    assert live(page) == "6–10쪽 준비 중" and live_regions(page) == 1
    assert page.evaluate(
        "document.querySelector('[data-testid=segment-panel]').lastElementChild.lastElementChild === document.querySelector('[data-testid=preparing-indicator]')"
    )  # 패널 맨 끝 예약 슬롯(DEC-081) 안의 표시
    during = {t: rect(page, t) for t in ("reader-body", "reading-position")}
    assert during["reader-body"]["y"] == top["reader-body"]["y"]
    assert abs(during["reading-position"]["y"] - top["reading-position"]["y"]) < 1  # 패널 끝에 붙으므로 위쪽이 밀리지 않음
    ind = rect(page, "preparing-indicator")
    for tid in ("next-segment",):  # T23(DEC-140): 인라인 카드의 구간 이동(segment-go)은 시트의 구간 칩으로 옮겨져 카드 안 버튼은 next-segment뿐
        assert not overlap(ind, rect(page, tid)), tid
    assert page.get_by_test_id("next-segment").is_disabled()
    no_overflow(page)
    page.get_by_test_id("segment-status").filter(has_text="1–10쪽").wait_for(timeout=SLOW_MS)
    assert n_ind(page) == 0
    counts, new = delta(base, log_events(page, doc_id))
    assert counts.get("segment_request") == 1 and counts.get("open", 0) == 0
    assert counts.get("parse", 0) + counts.get("cache_hit", 0) == 1
    assert all(set(e["processedPages"]) <= set(range(6, 11)) for e in new if e["event"] == "parse")

    # 구간 이동(준비된 [1–5]로 되읽기): 표시 1개, 완료 뒤 0개, cache_hit +1 / parse +0
    base = log_events(page, doc_id)
    move_segment(page, 1)  # T23: 구 segment-select("1") + segment-go → 구간 시트의 [1–5] 칩
    page.get_by_test_id("segment-more-status").wait_for()
    assert n_ind(page) == 1 and page.get_by_test_id("segment-more-status").inner_text() == "1–5쪽 준비 중"
    no_overflow(page)
    page.get_by_test_id("segment-more-status").wait_for(state="detached", timeout=SLOW_MS)
    assert n_ind(page) == 0
    counts, _ = delta(base, log_events(page, doc_id))
    assert counts.get("cache_hit") == 1 and counts.get("parse", 0) == 0 and counts.get("segment_request") == 1


def test_q_fr003_4_real_failure_removes_indicator_retry_shows_again_dark(page):
    # 실패 주입은 M(1회 500 parse_failed), 표시·소멸·재시도 판정은 R.
    fresh(page)
    open_sample_wait(page)
    set_theme(page, "dark")
    state = {"n": 0}

    def handler(route):
        if is_prefetch_request(route.request):  # T54: 미리 준비 요청은 붙잡거나 바꾸지 않고 서버로 보낸다
            route.continue_()
            return
        page.wait_for_timeout(DELAY_MS)
        state["n"] += 1
        if state["n"] == 1:
            route.fulfill(status=500, content_type="application/json", body=json.dumps({"error": {"code": "parse_failed", "message": "x"}}))
        else:
            route.continue_()

    page.route("**/segments", handler)
    page.get_by_test_id("next-segment").click()
    page.get_by_test_id("segment-more-status").wait_for()
    assert n_ind(page) == 1
    no_overflow(page)
    page.get_by_test_id("segment-more-error").wait_for()
    assert n_ind(page) == 0
    assert page.get_by_test_id("segment-more-error").get_attribute("data-code") == "parse_failed"
    assert page.get_by_test_id("segment-retry").is_visible()
    page.get_by_test_id("segment-retry").click()
    page.get_by_test_id("segment-more-status").wait_for()
    assert n_ind(page) == 1 and page.get_by_test_id("segment-more-error").count() == 0
    info = chunk_info(page)
    assert info["bg"] != info["barBg"] and info["barBg"] != info["pageBg"]
    page.get_by_test_id("segment-status").filter(has_text="1–10쪽").wait_for(timeout=SLOW_MS)
    assert n_ind(page) == 0


def _bookmark_page11_then_reopen(page):
    fresh(page)
    doc_id = open_sample_wait(page)
    move_segment(page, 11)  # T23: 구 segment-select("11") + segment-go → [11] 칩
    page.get_by_test_id("segment-status").filter(has_text="11쪽").wait_for(timeout=SLOW_MS)
    bid = page.evaluate("[...document.querySelectorAll('[data-testid=reader-body] p[data-kind=paragraph]')].pop().dataset.blockId")  # T16: 마지막 문단을 선택해 막대로 추가
    assert bid.startswith(f"{doc_id}:p11:")
    bar_toggle(page, bid)
    fresh(page)  # 세션은 사라지고(구간 모두 미준비) 북마크는 같은 문서 ID의 저장소에서 복원된다
    assert open_sample_wait(page) == doc_id
    assert page.get_by_test_id("segment-status").inner_text() == "1–5쪽 준비 완료"
    return doc_id, bid


def test_q_fr004_3_real_bookmark_move_shows_two_indicators_and_one_announcement(page):
    doc_id, _ = _bookmark_page11_then_reopen(page)
    delay_segments(page)
    open_sheet(page, "bookmarks")  # T23: 목록 펼치기 = 독 북마크 칸 → 북마크 시트
    page.get_by_test_id("bookmark-list").wait_for()
    base = log_events(page, doc_id)
    list_items_before = rect(page, "bookmark-item")
    list_top_before = rect(page, "bookmark-list")["y"]
    list_go_before = rect(page, "bookmark-go")
    page.get_by_test_id("bookmark-go").first.click()
    page.get_by_test_id("bookmark-wait-status").wait_for()
    assert n_ind(page) == 2  # 패널 끝 1 + 목록 안 1
    assert page.get_by_test_id("segment-more-status").inner_text() == "11쪽 준비 중"
    assert page.get_by_test_id("bookmark-wait-status").inner_text() == "11쪽 준비 중"
    assert page.get_by_test_id("bookmark-list").locator("[data-testid=preparing-indicator]").count() == 1
    assert live(page) == "11쪽 준비 중" and live_regions(page) == 1  # 알림은 한 번, 영역은 앱 셸 한 곳
    # 지시서 조건 5 / DEC-081: 패널 끝 슬롯이 자리를 예약하므로 표시 전후 북마크 목록·항목의 y 변화는 0px이다.
    assert rect(page, "bookmark-item")["y"] == list_items_before["y"], (rect(page, "bookmark-item")["y"], list_items_before["y"])
    assert rect(page, "bookmark-list")["y"] == list_top_before
    assert rect(page, "bookmark-go")["y"] == list_go_before["y"]
    assert rect(page, "preparing-indicator", 0)["h"] <= rect(page, "segment-end-slot")["h"]  # 표시가 슬롯 안에 들어간다
    ind = rect(page, "preparing-indicator", 1)
    assert not overlap(ind, rect(page, "bookmark-go")) and not overlap(ind, rect(page, "bookmark-item"))
    no_overflow(page)
    page.get_by_test_id("bookmark-wait-status").wait_for(state="detached", timeout=SLOW_MS)
    assert n_ind(page) == 0
    counts, new = delta(base, log_events(page, doc_id))
    assert counts.get("segment_request") == 1 and counts.get("open", 0) == 0
    assert all(set(e["processedPages"]) <= {11} for e in new if e["event"] == "parse")
    assert "11쪽" in live(page)


def test_q_fr004_3_real_bookmark_move_failure_and_collapsed_list_have_no_list_indicator(page):
    _bookmark_page11_then_reopen(page)
    state = {"n": 0}

    def handler(route):
        if is_prefetch_request(route.request):  # T54: 미리 준비 요청은 붙잡거나 바꾸지 않고 서버로 보낸다
            route.continue_()
            return
        page.wait_for_timeout(DELAY_MS)
        state["n"] += 1
        if state["n"] == 1:
            route.fulfill(status=500, content_type="application/json", body=json.dumps({"error": {"code": "parse_failed", "message": "x"}}))
        else:
            route.continue_()

    page.route("**/segments", handler)
    # 목록을 펼쳐 북마크 이동 요청 → 요청 중 접으면 목록 안 표시 0, 패널 끝 1
    open_sheet(page, "bookmarks")  # T23: 펼치기 = 북마크 시트 열기
    page.get_by_test_id("bookmark-go").first.click()
    page.get_by_test_id("bookmark-wait-status").wait_for()
    assert n_ind(page) == 2
    close_sheet(page)  # 요청 중 접기(T23: 시트 닫기)
    assert page.get_by_test_id("bookmark-wait-status").count() == 0 and n_ind(page) == 1
    page.get_by_test_id("segment-more-error").wait_for(timeout=SLOW_MS)  # 실패 주입: 둘 다 소멸
    assert n_ind(page) == 0
    # 패널의 다음 구간·재시도(북마크 출처 아님): 목록을 펼쳐 둬도 목록 안 표시 0, 패널 끝 1
    # T23: 시트가 열린 동안 백드롭이 본문 카드를 덮으므로 재시도를 누른 뒤 요청 중에 목록 시트를 펼쳐 같은 상태(목록 펼침 + 패널 재시도 대기)를 만든다
    page.get_by_test_id("segment-retry").click()
    open_sheet(page, "bookmarks")
    page.get_by_test_id("bookmark-list").wait_for()
    page.get_by_test_id("segment-more-status").wait_for()
    assert n_ind(page) == 1 and page.get_by_test_id("bookmark-wait-status").count() == 0
    page.get_by_test_id("segment-more-status").wait_for(state="detached", timeout=SLOW_MS)
    assert n_ind(page) == 0
