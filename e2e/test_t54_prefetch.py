"""T54 다음 한 구간 서버 미리 준비 e2e. Q-R3-PREFETCH-1·2, docs/tasks/T54.md C1·C2·C3·C4(a)(c)·C8, C6 판정 함수와 C9 규칙의 반례.

- 기본 하네스(8000·5173, 미리 준비 켜짐). 테스트마다 샘플 끝에 주석을 붙인 새 사본을 열어 빈 캐시에서 시작한다(C-09, samples 변경 0).
- real: 실제 서버 + 실제 Docling + 시스템 Chrome. 화면 숨김은 헤드리스에서 실제로 일어나지 않아 visibilityState를 바꾸고 이벤트를 보낸다(M).
  문서 전환은 이전 문서의 요청을 붙잡아 두어(M 지연) 끊기는지 본다. mock은 서버·브라우저 없이 규칙 함수만 본다.
- 증거: docs/evidence/T54/e2e/prefetch.json (요청 수·대기 시간. PDF 원문 없음)
"""
import json
import time
from datetime import datetime
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

import t54_wait_sim as sim
from conftest import bar_toggle, move_segment, open_sheet, close_sheet, pick_menu, settle_frames, show_chrome
from prefetch_rules import assert_user_log_unchanged, assert_user_unchanged, converted, is_prefetch_request, log_counts, prefetched, user_delta
from test_dr03_immersive import enter_original_page, new_page
from test_t27_search_segments import SAMPLE, assert_blocks_match_key, events, open_copy, wait_status

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "docs" / "evidence" / "T54" / "e2e"
MEASURE = {}
QUIET_MS = 2500  # "새 요청 0"을 볼 때 기다리는 시간. 요청은 스크롤한 다음 프레임에 나간다


@pytest.fixture(scope="module", autouse=True)
def _evidence54():
    MEASURE.clear()
    yield
    if MEASURE:
        EVID.mkdir(parents=True, exist_ok=True)
        (EVID / "prefetch.json").write_text(json.dumps(MEASURE, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture()
def browser(servers):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


@pytest.fixture()
def fresh(tmp_path):
    """부를 때마다 documentId가 새로운 사본."""

    def make():
        p = tmp_path / f"copy-{time.time_ns()}.pdf"
        p.write_bytes(SAMPLE.read_bytes() + f"\n% t54-prefetch {time.time_ns()}\n".encode())
        return p

    return make


class Watch:
    """이 화면이 보낸 미리 준비 요청(문서, 시작, 끝)과 동시에 진행 중이던 최대 수."""

    def __init__(self, pg):
        self.sent, self.live, self.peak, self.aborted = [], set(), 0, []
        pg.on("request", self._on)
        pg.on("requestfinished", lambda r: self.live.discard(r))  # 내장 메서드는 Playwright가 핸들러로 받지 못한다
        pg.on("requestfailed", self._failed)

    def _on(self, r):
        if is_prefetch_request(r):
            b = r.post_data_json
            self.sent.append((r.url.split("/")[-2], b["startPage"], b["endPage"]))
            self.live.add(r)
            self.peak = max(self.peak, len(self.live))

    def _failed(self, r):
        if r in self.live:
            self.live.discard(r)
            self.aborted.append(r.url.split("/")[-2])


def ratio(pg, first, last):
    """화면 배치에서 따로 잰 읽은 비율(DEC-386 정의)."""
    return pg.evaluate("""([a, b]) => { const s = n => document.querySelector(`[data-testid=reader-body] section.page[data-page="${n}"]`).getBoundingClientRect();
        const top = s(a).top, h = s(b).bottom - top; return (innerHeight - top) / h; }""", [first, last])


def read_to(pg, first, last, part):
    """[first, last] 창의 읽은 비율이 part가 되도록 스크롤한다."""
    pg.evaluate("""([a, b, part]) => { const s = n => document.querySelector(`[data-testid=reader-body] section.page[data-page="${n}"]`).getBoundingClientRect();
        const top = s(a).top + scrollY, h = s(b).bottom - s(a).top; scrollTo(0, top + part * h - innerHeight); }""", [first, last, part])
    settle_frames(pg, 3)


def attr(pg):
    return pg.evaluate("(() => { const d = document.querySelector('[data-testid=app-root]').dataset; return [d.prefetch, d.prefetchRange ?? null]; })()")


def wait_prefetch(pg, state, rng):
    pg.wait_for_function("([s, r]) => { const d = document.querySelector('[data-testid=app-root]').dataset; return d.prefetch === s && d.prefetchRange === r; }", arg=[state, rng], timeout=240_000)


def set_visibility(pg, value):
    pg.evaluate("(v) => { Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => v }); document.dispatchEvent(new Event('visibilitychange')); }", value)


def open_fresh(browser, fresh):
    pg = new_page(browser, 390, "light", "ko")
    seen = Watch(pg)
    doc = open_copy(pg, fresh())
    wait_status(pg, "1–5쪽 준비 완료")
    return pg, seen, doc


def kinds(ev, name, source):
    return [(e["start"], e["end"]) for e in ev if e["event"] == name and e.get("source") == source]


def tap_chip(pg, start):
    """구간 시트의 칩을 바로 누른다(전환을 기다리지 않아 미리 준비가 도는 동안 닿는다)."""
    pg.evaluate("document.querySelector('[data-testid=dock-segments]').click()")
    pg.locator(f'[data-testid="segment-chip"][data-start="{start}"]').dispatch_event("click")


# ---------- R ----------
def test_q_r3_prefetch_1_real_threshold_next_window_only_then_cache_hit_answer_key_and_rereads(browser, fresh):
    """C1·C3·C8: 70% 아래 0회 → 넘기면 6–10 한 번 → 끝까지 읽어도 11쪽 0 → 눌러서 cache_hit → 6–10을 읽으면 11쪽 한 번 → 76블록·되읽기 parse 0."""
    pg, seen, doc = open_fresh(browser, fresh)
    # C1: 확정값 아래
    read_to(pg, 1, 5, 0.65)
    assert 0.6 < ratio(pg, 1, 5) < 0.7
    pg.wait_for_timeout(QUIET_MS)
    ev = events(pg, doc)
    assert seen.sent == [] and attr(pg) == ["idle", None]
    assert [e["event"] for e in ev] == ["open", "segment_request", "parse"] and ev[2]["processedPages"] == [1, 2, 3, 4, 5]
    # 확정값을 넘김
    read_to(pg, 1, 5, 0.75)
    assert ratio(pg, 1, 5) > 0.7
    wait_prefetch(pg, "done", "6-10")
    ev = events(pg, doc)
    assert kinds(ev, "segment_request", "prefetch") == [(6, 10)] and prefetched(ev) == [(6, 10)]
    assert user_delta(log_counts(ev[:3]), log_counts(ev)) == {"parse": 0, "cache_hit": 0, "segment_request": 0, "open": 0}
    assert pg.get_by_test_id("segment-status").inner_text() == "1–5쪽 준비 완료"  # 화면에는 나타나지 않는다
    assert_blocks_match_key(pg, set(range(1, 6)))
    # C3: 끝까지 읽고 기다려도 두 창 앞은 변환하지 않는다
    read_to(pg, 1, 5, 1)
    pg.wait_for_timeout(QUIET_MS)
    ev = events(pg, doc)
    assert [e["processedPages"] for e in ev if e["event"] == "parse"] == [[1, 2, 3, 4, 5], [6, 7, 8, 9, 10]]
    assert seen.sent == [(doc, 6, 10)]
    # C1: 누르면 캐시로 열린다
    pg.get_by_test_id("next-segment").click()
    wait_status(pg, "1–10쪽 준비 완료")
    after = events(pg, doc)
    assert user_delta(log_counts(ev), log_counts(after)) == {"parse": 0, "cache_hit": 1, "segment_request": 1, "open": 0}
    assert_blocks_match_key(pg, set(range(1, 11)))
    # C3: 끝까지 순서대로 읽으면 창마다 한 번
    read_to(pg, 6, 10, 1)
    wait_prefetch(pg, "done", "11-11")
    pg.get_by_test_id("next-segment").click()
    wait_status(pg, "1–11쪽 준비 완료")
    ev = events(pg, doc)
    assert [e["processedPages"] for e in ev if e["event"] == "parse"] == [[1, 2, 3, 4, 5], [6, 7, 8, 9, 10], [11]]
    assert prefetched(ev) == [(6, 10), (11, 11)]
    # C8: 미리 준비를 거친 세 구간이 정답표 76블록과 같다(그림 3개와 캡션 포함)
    assert_blocks_match_key(pg, set(range(1, 12)))
    assert pg.locator('[data-testid="reader-body"] figure.fig').count() == 3
    # C2: 마지막 창을 끝까지 읽어도 새 요청 0. C8: 되읽기·북마크·설정·원본 왕복에서 로그 그대로
    pg.evaluate("scrollTo(0, document.documentElement.scrollHeight)")
    pg.wait_for_timeout(QUIET_MS)
    block = pg.locator('[data-testid="reader-body"] section.page[data-page="8"] p[data-kind="paragraph"]').first.get_attribute("data-block-id")
    bar_toggle(pg, block)
    open_sheet(pg, "settings")
    close_sheet(pg)
    pick_menu(pg, "theme-group", "dark")
    enter_original_page(pg, 9)
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("screen-reader").wait_for()
    for first, last in ((1, 5), (6, 10)):
        read_to(pg, first, last, 1)
    pg.wait_for_timeout(QUIET_MS)
    assert events(pg, doc) == ev  # 사용자·미리 준비 모두 증가 0
    assert seen.sent == [(doc, 6, 10), (doc, 11, 11)] and seen.peak == 1 and seen.aborted == []
    assert pg.page_errors == []
    MEASURE["c1c3c8"] = {"sent": [r[1:] for r in seen.sent], "peak": seen.peak, "parseMs": [[e["start"], e["end"], e["source"], e["elapsedMs"]] for e in ev if e["event"] == "parse"]}
    pg.context.close()


def test_q_r3_prefetch_1_real_hidden_offline_and_original_screen_send_nothing_until_back_in_reader(browser, fresh):
    """C2: 화면 숨김(M)·오프라인·원본 보기에서 0회. 읽기 화면으로 돌아오면 1회(판정이 살아 있음을 확인)."""
    pg, seen, doc = open_fresh(browser, fresh)
    set_visibility(pg, "hidden")
    read_to(pg, 1, 5, 0.9)
    pg.wait_for_timeout(QUIET_MS)
    assert seen.sent == []
    enter_original_page(pg, 5)
    set_visibility(pg, "visible")  # 원본 보기 화면에서 다시 보임
    pg.wait_for_timeout(QUIET_MS)
    assert seen.sent == []
    pg.context.set_offline(True)
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("screen-reader").wait_for()
    read_to(pg, 1, 5, 0.95)
    pg.wait_for_timeout(QUIET_MS)
    assert seen.sent == []
    pg.context.set_offline(False)
    read_to(pg, 1, 5, 1)
    wait_prefetch(pg, "done", "6-10")
    assert seen.sent == [(doc, 6, 10)]
    pg.context.close()


def test_q_r3_prefetch_1_real_next_window_already_on_screen_sends_nothing(browser, fresh):
    """C2: 다음 창이 이미 준비돼 있으면 그 창도, 그 뒤 창도 요청하지 않는다."""
    pg, seen, doc = open_fresh(browser, fresh)
    move_segment(pg, 6)
    wait_status(pg, "1–10쪽 준비 완료")
    pg.evaluate("scrollTo(0, 0)")
    settle_frames(pg, 3)
    # 5쪽이 화면 위에 걸린 동안만 1–5가 현재 창이다
    for part in (0.75, 0.9, 1):
        read_to(pg, 1, 5, part)
    pg.wait_for_timeout(QUIET_MS)
    assert seen.sent == [] and prefetched(events(pg, doc)) == []
    pg.context.close()


def test_q_r3_prefetch_1_mock_delay_document_switch_aborts_old_request_and_never_asks_again(browser, fresh):
    """C2: 붙잡아 둔(M) 이전 문서의 요청은 문서 전환 때 끊기고, 그 뒤 이전 문서로 새 요청 0. 새 문서는 자기 비율로 판정한다."""
    pg, seen, old = open_fresh(browser, fresh)
    held = []
    pg.route("**/api/documents/*/segments", lambda route: held.append(route) if is_prefetch_request(route.request) and old in route.request.url else route.continue_())
    read_to(pg, 1, 5, 0.9)
    wait_prefetch(pg, "requesting", "6-10")
    assert seen.sent == [(old, 6, 10)]
    show_chrome(pg)
    pg.get_by_test_id("reader-back").click()  # 다른 파일은 문서 열기 화면에서 고른다
    pg.get_by_test_id("screen-open").wait_for()
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        pg.set_input_files('[data-testid="file-input"]', str(fresh()))
    new = up.value.json()["documentId"]
    pg.wait_for_function("(d) => document.querySelector('[data-testid=reader-body] [data-block-id]')?.dataset.blockId.startsWith(d)", arg=new, timeout=240_000)
    wait_status(pg, "1–5쪽 준비 완료")
    assert seen.aborted == [old] and len(held) == 1
    pg.wait_for_timeout(QUIET_MS)
    read_to(pg, 1, 5, 0.9)
    wait_prefetch(pg, "done", "6-10")
    assert seen.sent == [(old, 6, 10), (new, 6, 10)]
    assert prefetched(events(pg, old)) == []
    pg.context.close()


def test_q_r3_prefetch_1_real_user_asks_same_window_while_prefetch_converts_parses_once(browser, fresh):
    """C4 (a): 미리 준비가 6–10을 변환하는 중에 "다음 구간 읽기" → parse 1회, 사용자 응답은 정답표와 같다."""
    pg, seen, doc = open_fresh(browser, fresh)
    read_to(pg, 1, 5, 1)
    pg.evaluate("document.querySelector('[data-testid=next-segment]').click()")
    wait_status(pg, "1–10쪽 준비 완료")
    ev = events(pg, doc)
    order = [(e["event"], e["source"]) for e in ev if e.get("start") == 6]
    assert order == [("segment_request", "prefetch"), ("segment_request", "user"), ("parse", "prefetch"), ("cache_hit", "user")], order
    assert [e["processedPages"] for e in converted(ev, 6, 10)] == [[6, 7, 8, 9, 10]]
    assert_blocks_match_key(pg, set(range(1, 11)))
    assert seen.peak == 1
    pg.context.close()


def test_q_r3_prefetch_2_real_other_window_during_prefetch_succeeds_and_extra_wait_is_recorded(browser, fresh):
    """C4 (c): 6–10을 미리 준비하는 중에 [11] 칩 → 성공. 추가 대기(사용자 요청 기록부터 미리 준비 변환이 끝난 기록까지)를 3회 남긴다."""
    waits = []
    for _ in range(3):
        pg, seen, doc = open_fresh(browser, fresh)
        read_to(pg, 1, 5, 0.9)
        wait_prefetch(pg, "requesting", "6-10")
        tap_chip(pg, 11)
        wait_status(pg, "1–5쪽 준비 완료, 11쪽 준비 완료")
        ev = events(pg, doc)
        at = {(e["event"], e["source"], e["start"]): datetime.fromisoformat(e["ts"].replace("Z", "+00:00")) for e in ev if "source" in e}
        order = [(e["event"], e["source"], e["start"]) for e in ev if e.get("start") in (6, 11)]
        assert order == [("segment_request", "prefetch", 6), ("segment_request", "user", 11), ("parse", "prefetch", 6), ("parse", "user", 11)], order
        asked, freed, done = at["segment_request", "user", 11], at["parse", "prefetch", 6], at["parse", "user", 11]
        waits.append({"extraWaitMs": round((freed - asked).total_seconds() * 1000), "userTotalMs": round((done - asked).total_seconds() * 1000),
                      "prefetchParseMs": next(e["elapsedMs"] for e in converted(ev, 6, 10))})
        pg.context.close()
    assert len(waits) == 3 and all(0 <= w["extraWaitMs"] <= w["userTotalMs"] for w in waits)
    MEASURE["c4c"] = waits


# ---------- mock: 규칙 함수의 반례 (서버·브라우저 없음) ----------
def _e(event, start=None, end=None, source="user"):
    if event == "open":
        return {"event": "open"}
    e = {"event": event, "start": start, "end": end, "source": source}
    return {**e, "processedPages": list(range(start, end + 1))} if event == "parse" else e


OPENED = [_e("open"), _e("segment_request", 1, 5), _e("parse", 1, 5)]
NEXT = [_e("segment_request", 6, 10, "prefetch"), _e("parse", 6, 10, "prefetch")]


def test_q_r3_prefetch_1_mock_rule_allows_only_the_next_window_once():
    assert_user_log_unchanged(OPENED, OPENED + NEXT)
    assert_user_unchanged(log_counts(OPENED), log_counts(OPENED + NEXT))
    old_lines = [{k: v for k, v in e.items() if k != "source"} for e in OPENED]
    assert log_counts(old_lines)["parse"] == 1  # source가 없는 옛 줄은 사용자 요청


@pytest.mark.parametrize("extra", [
    [_e("segment_request", 6, 10), _e("parse", 6, 10)],  # 사용자 변환
    [_e("segment_request", 1, 5), _e("cache_hit", 1, 5)],  # 사용자 되읽기 요청
    [_e("open")],
    NEXT + [_e("parse", 6, 10, "prefetch")],  # 같은 창 두 번
    NEXT + [_e("parse", 11, 11, "prefetch")],  # 두 창 앞
    [_e("parse", 11, 11, "prefetch")],  # 앞 창을 연 적 없음
    [_e("parse", 6, 11, "prefetch")],  # 5쪽 창이 아님
    [_e("parse", 1, 5, "prefetch")],  # 첫 창
], ids=["user-parse", "user-reread", "open", "twice", "two-ahead", "not-next", "not-a-window", "first-window"])
def test_q_r3_prefetch_1_mock_rule_rejects(extra):
    with pytest.raises(AssertionError):
        assert_user_unchanged(log_counts(OPENED), log_counts(OPENED + extra))


def test_q_r3_prefetch_1_mock_rule_rejects_two_prefetches_in_one_comparison():
    before = OPENED + [_e("cache_hit", 6, 10)]
    with pytest.raises(AssertionError):
        assert_user_unchanged(log_counts(before), log_counts(before + NEXT + [_e("parse", 11, 11, "prefetch")]))


# ---------- mock: C6 판정 함수의 반례 (C-20: 실패하거나 일찍 끝난 회차를 충족으로 세지 않는다) ----------
def _row(**kw):
    return {"seconds": 60, "readSeconds": 60.1, "endRatio": 1.0, "prepared": True, "waitMs": 100.0, **kw}


def test_q_r3_prefetch_2_mock_c6_judge_met_not_met_and_recorded():
    ok = [_row() for _ in range(10)]
    assert sim.judge(ok, 60)["verdict"] == "MET"
    eight = ok[:8] + [_row(prepared=False, waitMs=9000.0)] * 2
    assert sim.judge(eight, 60)["verdict"] == "MET" and sim.judge(eight, 60)["medianWaitMsPrepared"] == 100.0
    assert sim.judge(ok[:7] + [_row(prepared=False)] * 3, 60)["verdict"] == "NOT MET"
    assert sim.judge([_row(waitMs=1001.0)] * 10, 60)["verdict"] == "NOT MET"
    assert sim.judge([_row(prepared=False)] * 10, 60)["verdict"] == "NOT MET"
    assert sim.judge([_row(readSeconds=30.1)] * 10, 30)["verdict"] == "RECORDED"


@pytest.mark.parametrize("bad", [{"error": "TimeoutError"}, {"readSeconds": 41.0}, {"readSeconds": 75.0}, {"endRatio": 0.8}, {"waitMs": None}, {"prepared": None}],
                         ids=["failed", "ended-early", "read-too-long", "not-read-to-end", "no-wait", "no-prepared"])
def test_q_r3_prefetch_2_mock_c6_bad_round_never_counts_as_met(bad):
    got = sim.judge([_row() for _ in range(9)] + [_row(**bad)], 60)
    assert got["verdict"] == "INCOMPLETE" and got["prepared"] == 9 and got["valid"] == 9
    assert sim.judge([_row(**bad)] * 10, 60)["prepared"] == 0
    # 나쁜 회차를 빼고 10회를 채워도 그 사실이 남고 충족이 되지 않는다
    assert sim.judge([_row() for _ in range(10)] + [_row(**bad)], 60)["verdict"] == "INCOMPLETE"


def test_q_r3_prefetch_2_mock_c6_too_few_rounds_is_incomplete():
    assert sim.judge([_row() for _ in range(9)], 60)["verdict"] == "INCOMPLETE"
    assert sim.judge([], 60)["verdict"] == "INCOMPLETE"


def test_q_r3_prefetch_2_mock_c6_prepared_means_before_the_user_request():
    assert sim.prepared_before_user(OPENED + NEXT + [_e("segment_request", 6, 10), _e("cache_hit", 6, 10)]) is True
    late = [NEXT[0], _e("segment_request", 6, 10), NEXT[1], _e("cache_hit", 6, 10)]
    assert sim.prepared_before_user(OPENED + late) is False  # 변환 중에 눌렀으면 준비된 것이 아니다
    with pytest.raises(ValueError):
        sim.prepared_before_user(OPENED)
