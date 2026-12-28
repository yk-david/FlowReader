"""T09 다음 구간 요청·되읽기 e2e. 실제 서버 + 시스템 Chrome 390px.

R = 실제 샘플 PDF + 실제 서버(Docling) + 실제 브라우저. 서버는 세션당 1회 기동(conftest)이라 로그가 테스트 사이에 누적된다(C-09):
로그 단언은 시작 스냅샷과의 차이로 한다. 실패 주입(첫 6–10쪽 요청을 가짜 500으로 응답)은 M이며 재시도는 실제 서버로 간다.
"""
import json
import re
from pathlib import Path
from conftest import move_segment, open_menu
from prefetch_rules import assert_user_log_unchanged, converted, is_prefetch_request, user_events

URL = "http://127.0.0.1:5173/"
ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
KEY = json.loads((SAMPLES / "sample-11p.answer.json").read_text(encoding="utf-8"))
SLOW_MS = 240_000  # Docling 모델 로드·변환 대기 상한


def ns(s):
    return re.sub(r"\s+", "", s or "")


def log_events(page, doc_id):
    r = page.request.get(f"http://127.0.0.1:5173/api/documents/{doc_id}/log")
    assert r.status == 200
    return r.json()["events"]


def live(page):
    return page.get_by_test_id("live-region").inner_text()


def dom_blocks(page):
    return page.evaluate(
        """() => [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].map(e => ({
            id: e.dataset.blockId, kind: e.dataset.kind, page: Number(e.dataset.page), text: e.dataset.kind === 'figure' ? '' : e.textContent }))"""
    )


def assert_no_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert page.evaluate("document.body.scrollWidth") <= 390
    assert page.evaluate("(() => { const b = document.querySelector('[data-testid=segment-panel]'); return b.scrollWidth - b.clientWidth; })()") <= 0
    assert page.evaluate("(() => { const b = document.querySelector('[data-testid=reader-body]'); return b.scrollWidth - b.clientWidth; })()") <= 0


def assert_matches_key(page, last_page):
    exp = [b for b in KEY["blocks"] if b["page"] <= last_page]
    got = dom_blocks(page)
    assert len(got) == len(exp)
    assert len({g["id"] for g in got}) == len(got)  # blockId 중복 0
    for i, (g, x) in enumerate(zip(got, exp)):
        assert (g["kind"], g["page"], ns(g["text"])) == (x["kind"], x["page"], ns(x.get("text", ""))), i


def test_q_fr003_1_2_3_4_real_next_segment_stops_at_10_reread_cache_hit_then_explicit_last_segment(page):
    # 느린 이유: 실제 Docling 변환이 구간마다 한 번 일어난다([1–5]는 앞선 테스트가 이미 했으면 캐시, [6–10]·[11] 각 1회). 모든 단언이 이 한 흐름을 공유한다.
    page.goto(URL)
    page.get_by_test_id("app-root").wait_for()
    with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        page.set_input_files('[data-testid="file-input"]', str(SAMPLES / "sample-11p.pdf"))
    doc_id = up.value.json()["documentId"]
    page.get_by_test_id("screen-reader").wait_for(timeout=SLOW_MS)

    # 열기 직후: 준비된 범위·읽은 위치·요청 대기가 따로 글자로 보인다. 11쪽은 "요청 대기"
    assert page.get_by_test_id("segment-status").inner_text() == "1–5쪽 준비 완료"
    assert page.get_by_test_id("reading-position").inner_text() == "읽은 위치 1쪽"
    assert page.get_by_test_id("segment-pending").inner_text() == "남은 6쪽은 필요할 때 준비"
    assert page.get_by_test_id("next-segment").inner_text() == "다음 구간 읽기 · 6–10쪽"
    assert_matches_key(page, 5)
    assert_no_overflow(page)
    base = log_events(page, doc_id)

    # M 실패 주입: 첫 6–10쪽 요청은 서버에 보내지 않고 가짜 실패로 응답한다. 이후 요청은 실제 서버로 간다.
    injected = []

    def handler(route):
        if is_prefetch_request(route.request):  # T54: 미리 준비 요청은 붙잡거나 바꾸지 않고 서버로 보낸다
            route.continue_()
            return
        body = json.loads(route.request.post_data or "{}")
        if body.get("startPage") == 6 and not injected:
            injected.append(body)
            failed = {"documentId": doc_id, "startPage": 6, "endPage": 10, "status": "failed", "cacheHit": False, "noTextPages": [], "blocks": [], "error": {"code": "parse_failed", "message": "x"}}
            route.fulfill(status=500, content_type="application/json", body=json.dumps(failed))
        else:
            route.continue_()

    page.route("**/api/documents/*/segments", handler)
    page.get_by_test_id("next-segment").click()
    page.get_by_test_id("segment-more-error").wait_for()
    assert "6–10쪽 준비 실패" in page.get_by_test_id("segment-more-error").inner_text()
    assert "6–10쪽 준비 실패" in live(page)
    assert page.get_by_test_id("segment-status").inner_text() == "1–5쪽 준비 완료"  # 앞 구간 읽기 유지
    assert_matches_key(page, 5)
    assert_user_log_unchanged(base, log_events(page, doc_id))  # 사용자 요청은 서버에 닿지 않았다(T54: 버튼까지 스크롤하면 미리 준비 1건은 갈 수 있다)

    # 재시도(실제 서버): 6–10쪽만 변환된다
    page.get_by_test_id("segment-retry").click()
    page.wait_for_function("document.querySelector('[data-testid=segment-status]')?.textContent === '1–10쪽 준비 완료'", timeout=SLOW_MS)
    assert page.get_by_test_id("segment-more-error").count() == 0
    assert live(page) == "6–10쪽 준비 완료"
    assert page.get_by_test_id("segment-pending").inner_text() == "남은 1쪽은 필요할 때 준비"
    assert page.get_by_test_id("next-segment").inner_text() == "다음 구간 읽기 · 11쪽"
    ev_all = log_events(page, doc_id)
    ev1 = ev_all[len(base):]
    # T54: 6–10쪽은 누가 요청했든 이 서버에서 정확히 한 번, 그 쪽만 변환됐다. 사용자 재시도는 요청 1 + 결과(변환 또는 캐시) 1
    assert [e["processedPages"] for e in converted(ev_all, 6, 10)] == [[6, 7, 8, 9, 10]]
    assert all((e["start"], e["end"]) == (6, 10) for e in ev1 if e["event"] == "parse")
    mine = user_events(ev1)
    assert [(e["event"], e["start"], e["end"]) for e in mine if e["event"] == "segment_request"] == [("segment_request", 6, 10)]
    assert [(e["start"], e["end"]) for e in mine if e["event"] in ("parse", "cache_hit")] == [(6, 10)]
    assert all(11 not in e["processedPages"] for e in log_events(page, doc_id) if e["event"] == "parse")  # 11쪽 parse 0
    assert not [e for e in ev1 if e["event"] == "open"]
    assert_matches_key(page, 10)  # 블록 중복 0, 정답표 1–10쪽과 일치
    assert_no_overflow(page)

    # 첫 구간 복귀(구간 이동): 서버 조회로 cache_hit만 늘고 parse 증가 0
    snap = len(log_events(page, doc_id))
    move_segment(page, 1)  # T23(DEC-140): 구 segment-select("1") + segment-go → 구간 시트의 [1–5] 칩
    page.wait_for_function("document.querySelector('[data-testid=live-region]')?.textContent === '1–5쪽 준비 완료'")
    ev2 = log_events(page, doc_id)[snap:]
    assert [e["event"] for e in ev2 if e["event"] in ("parse", "open")] == []
    hits = [e for e in ev2 if e["event"] == "cache_hit"]
    assert [(e["start"], e["end"]) for e in hits] == [(1, 5)]
    page.wait_for_function("document.querySelector('[data-testid=reading-position]')?.textContent === '읽은 위치 1쪽'")
    assert_matches_key(page, 10)  # 되읽어도 중복 없음

    # 마지막 구간 명시 요청: 11쪽만 처리
    snap = len(log_events(page, doc_id))
    move_segment(page, 11)  # T23: 구 segment-select("11") + segment-go → [11] 칩
    page.wait_for_function("document.querySelector('[data-testid=segment-status]')?.textContent === '1–11쪽 준비 완료'", timeout=SLOW_MS)
    ev3 = log_events(page, doc_id)[snap:]
    parses = [e for e in ev3 if e["event"] == "parse"]
    assert [(e["start"], e["end"], e["inputPages"], e["processedPages"]) for e in parses] == [(11, 11, 1, [11])]
    assert page.get_by_test_id("segment-pending").count() == 0
    assert page.get_by_test_id("next-segment").count() == 0
    assert page.get_by_test_id("segment-all-ready").inner_text() == "마지막 구간까지 준비되었습니다."
    # 11쪽은 짧아 문서 끝이라 맨 위까지 올라오지 못할 수 있다: 11쪽 구분이 화면 안에 있고 읽은 위치는 10 또는 11쪽
    page.wait_for_function("/^읽은 위치 1[01]쪽$/.test(document.querySelector('[data-testid=reading-position]')?.textContent)")
    assert page.evaluate("(() => { const r = document.querySelector('section.page[data-page=\"11\"]').getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0; })()")
    assert_matches_key(page, 11)
    assert_no_overflow(page)

    # 언어 전환: 패널 문구·aria-live가 영어로 바뀌고 본문은 그대로, 추가 로그 0
    snap = len(log_events(page, doc_id))
    open_menu(page, "lang-group")  # T22: 테마·언어 버튼은 머리글 팝오버 안
    page.get_by_role("button", name="English").dispatch_event("click")
    assert page.get_by_test_id("segment-status").inner_text() == "Pages 1–11 ready"
    assert re.fullmatch(r"Reading p\.1[01]", page.get_by_test_id("reading-position").inner_text())
    assert_no_overflow(page)
    assert len(log_events(page, doc_id)) == snap
