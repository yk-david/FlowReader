"""T40 e2e (R: 실제 uvicorn + 실제 Docling + 시스템 Chrome + 실제 IndexedDB). Q-R3-STORE-1·Q-R3-REUSE-1, docs/tasks/T40.md G4 C1~C9·C13, H6 C15.

- T26과 같은 전용 백엔드(8013, 빌드한 프런트를 직접 서빙)와 헬퍼를 쓴다. `server.restart()` = 서버가 문서를 잊은 상태.
- 화면이 보낸 요청은 `Traffic`이 모두 모은다(`/api/documents*`: 업로드·구간·그림·미리 준비). 로그 조회는 `pg.request`라 여기에 섞이지 않는다.
- C-09: 로그 단언은 시작 스냅샷과의 차이로 쓴다. 이름에 mock이 있는 테스트는 실패를 주입한 것(M)이고 나머지는 R이다.
증거: docs/evidence/T40/e2e/ (network.json, idb-keys.json). PDF·본문 원문은 남기지 않는다(키·건수만).
"""
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
from pathlib import Path

import pytest

from conftest import bar_toggle, close_sheet, move_segment, open_sheet, pick_menu, settle_frames
from prefetch_rules import is_prefetch_request
from test_t26_library import (  # noqa: F401  (static_dist·server·browser는 fixture)
    BASE, DOM_BLOCKS, INIT_JS, KEY, OTHER, SAMPLE, SAVE_FAILED, SLOW_MS, STALE_JS, assert_matches_key, block_id_by_text, browser, goto, idb,
    log_counts, new_page, next_segment, ns, pick_file, server, static_dist, to_open, top_of, wait_idb, wait_library, wait_status,
)
from test_t27_search_segments import open_search

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "docs" / "evidence" / "T40" / "e2e"
OLD_REV = "383a55d"  # T40 구현 직전 커밋: 이 화면이 저장한 값에는 schemaVersion이 없다(C2)
MARK = KEY["designated"]["bookmarkBlock"]
NETWORK, KEYS = {}, {}
FIGS = {(g["start"], g["end"]): sum(1 for f in KEY["figurePairs"] if g["start"] <= f["page"] <= g["end"]) for g in KEY["segments"]}
BLOCKS = {(g["start"], g["end"]): sum(1 for b in KEY["blocks"] if g["start"] <= b["page"] <= g["end"]) for g in KEY["segments"]}

# 구간 값의 필드 이름과 schemaVersion까지 읽는다(원문 제외)
SEG_JS = """async () => {
    const db = await new Promise((res, rej) => { const r = indexedDB.open('flowreader'); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
    const s = db.transaction('segments').objectStore('segments'); const k = s.getAllKeys(), v = s.getAll();
    await new Promise((res, rej) => { s.transaction.oncomplete = res; s.transaction.onerror = () => rej(s.transaction.error); });
    const version = db.version; db.close();
    return { version, segments: k.result.map((key, i) => ({ key, fields: Object.keys(v.result[i]).sort(), schemaVersion: v.result[i].schemaVersion ?? null })) };
}"""
# 그 문서의 1–5쪽 구간과 그림만 지운다(첫 구간 저장이 실패한 것과 같은 저장 상태, C9)
DROP_FIRST_JS = """async (id) => {
    const db = await new Promise((res, rej) => { const r = indexedDB.open('flowreader'); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
    const tx = db.transaction(['segments', 'assets'], 'readwrite');
    const s = tx.objectStore('segments'), a = tx.objectStore('assets'); const sk = s.getAllKeys(), ak = a.getAllKeys();
    sk.onsuccess = () => sk.result.filter(k => k[0] === id && k[2] === 1).forEach(k => s.delete(k));
    ak.onsuccess = () => ak.result.filter(k => k[0] === id && Number(/^p(\\d+)f/.exec(k[2])[1]) <= 5).forEach(k => a.delete(k));
    await new Promise((res, rej) => { tx.oncomplete = res; tx.onerror = () => rej(tx.error); });
    db.close();
}"""
# M: 켜면 그림 저장(assets put)만 실패한다. 구간 put은 같은 트랜잭션에서 먼저 성공한 상태다(C6)
FAIL_ASSET_PUT_JS = """(() => { const put = IDBObjectStore.prototype.put; IDBObjectStore.prototype.put = function (...a) {
    if (window.__failAssets && this.name === 'assets') throw new DOMException('injected', 'QuotaExceededError'); return put.apply(this, a); }; })()"""


class Traffic:
    """이 화면이 보낸 문서 API 요청."""

    def __init__(self, pg):
        self.sent, self.bodies = [], []  # bodies: 사용자 구간 요청의 본문 그대로(C15)
        pg.on("request", self._on)

    def _on(self, r):
        if "/api/documents" not in r.url:
            return
        body = r.post_data_json if r.url.endswith("/segments") else None
        kind = "prefetch" if is_prefetch_request(r) else "segment" if body else "asset" if "/assets/" in r.url else "upload" if r.method == "POST" else r.method
        self.sent.append([kind, body["startPage"], body["endPage"]] if body else [kind])
        if kind == "segment":
            self.bodies.append(body)

    def take(self):
        out, self.sent[:] = list(self.sent), []
        return out


@pytest.fixture(scope="module", autouse=True)
def _evidence40():
    NETWORK.clear()
    KEYS.clear()
    yield
    EVID.mkdir(parents=True, exist_ok=True)
    for name, data in (("network.json", NETWORK), ("idb-keys.json", KEYS)):
        if data:
            (EVID / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def parses(ev):
    return [(e["start"], e["end"], e.get("source", "user")) for e in ev if e["event"] == "parse"]


def numbers(ev):
    return {k: sum(1 for e in ev if e["event"] == k) for k in ("open", "segment_request", "parse", "cache_hit")}


def reload_app(pg):
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()


def open_from_list(pg, doc_id):
    pg.locator(f'[data-testid=library-item][data-document-id="{doc_id}"] [data-testid=library-open]').click()
    pg.get_by_test_id("screen-reader").wait_for()
    pg.get_by_test_id("reader-body").wait_for()
    settle_frames(pg, 3)


def assert_pages_match_key(pg, first, last):
    exp = [(b["kind"], b["page"], ns(b.get("text", ""))) for b in KEY["blocks"] if first <= b["page"] <= last]
    got = pg.evaluate(DOM_BLOCKS)
    assert len({g["id"] for g in got}) == len(got)
    assert [(g["kind"], g["page"], ns(g["text"])) for g in got] == exp


def wait_saved(pg, doc_id, windows):
    want = sorted(windows)
    return wait_idb(pg, lambda d: sorted(tuple(s["key"][2:]) for s in d["segments"] if s["key"][0] == doc_id) == want, f"saved {want}")


def page_top(pg, page):
    return pg.evaluate("(p) => document.querySelector(`[data-testid=reader-body] section.page[data-page=\"${p}\"]`).getBoundingClientRect().top", page)


def tap_ready_chip(pg, doc_id, start, traffic, label):
    """준비 완료 칩을 누르고 요청·로그 변화를 남긴 뒤 판정한다: 요청 0, 로그 줄 증가 0, 그 구간으로 이동, 실패 문구 0."""
    before = log_counts(pg, doc_id)
    earlier = traffic.take()  # 목록에서 연 뒤 칩을 누르기 전까지 보낸 것(버리지 않고 함께 판정)
    assert earlier == [], (label, "before the chip", earlier)
    move_segment(pg, start)
    pg.wait_for_function("document.querySelector('[data-testid=segment-more-status]') === null && !document.querySelector('[data-testid=dock-segments]').disabled", timeout=SLOW_MS)
    settle_frames(pg, 5)
    pg.wait_for_timeout(500)  # 늦게 나가는 요청이 없는지 본다
    sent, after = traffic.take(), log_counts(pg, doc_id)
    NETWORK[label] = {"chip": start, "requests": sent, "newLog": [[e["event"], e.get("start"), e.get("source")] for e in after[len(before):]]}
    assert sent == [], (label, sent)
    assert after == before, (label, after[len(before):])
    assert -1 <= page_top(pg, start) < 844, (label, page_top(pg, start))
    assert pg.locator("[data-testid=segment-more-error]").count() == 0


def assert_no_result_on_server(ev, start, end):
    """C13 전제: 서버에 문서는 있고(open) 그 구간 결과는 없다(누가 요청했든 parse 0)."""
    assert numbers(ev)["open"] >= 1 and (start, end) not in [(s, e) for s, e, _ in parses(ev)], ev


def open_and_save(pg, starts):
    """파일로 열고 칩으로 뒤 구간을 더 받아 모두 저장될 때까지 기다린다. 칩은 구간 첫머리로 가므로 미리 준비 시작값(70%)을 넘지 않는다."""
    doc_id = pick_file(pg, SAMPLE)["documentId"]
    wait_status(pg, "1–5쪽 준비 완료")
    windows = [(1, 5)]
    for s in starts:
        e = min(s + 4, 11)
        move_segment(pg, s)
        wait_status(pg, f"1–{e}쪽 준비 완료")
        windows.append((s, e))
    wait_saved(pg, doc_id, windows)
    return doc_id


# ------------------------------------------------------------------------------------------------ C13
def test_t40_c13a_real_ready_chips_after_reupload_and_reopen_send_nothing(browser, server):
    """C13 (a): 서버가 문서를 잊음 → 새 구간(11쪽) 요청으로 재업로드 → 저장 목록에서 다시 열기 → 서버에 결과가 없는 준비 완료 칩(1–5·6–10) 전부. 새로고침 뒤에도 한 번 더.
    느린 이유: 실제 변환 3회와 백엔드 재기동."""
    server.restart()
    pg = new_page(browser)
    goto(pg)
    doc_id = open_and_save(pg, [6])
    server.restart()  # 문서를 잊음
    net = Traffic(pg)
    move_segment(pg, 11)
    wait_status(pg, "1–11쪽 준비 완료")
    assert [r for r in net.take() if r[0] != "prefetch"] == [["segment", 11, 11], ["upload"], ["segment", 11, 11]]
    wait_saved(pg, doc_id, [(1, 5), (6, 10), (11, 11)])
    to_open(pg)
    for how in ("same page", "after reload"):
        if how == "after reload":
            reload_app(pg)
        wait_library(pg, 1)
        open_from_list(pg, doc_id)
        for start, end in ((6, 10), (1, 5)):
            assert_no_result_on_server(log_counts(pg, doc_id), start, end)
            tap_ready_chip(pg, doc_id, start, net, f"c13a/{how}/{start}-{end}")
        assert_matches_key(pg, 11)
        assert pg.get_by_test_id("segment-status").inner_text() == "1–11쪽 준비 완료"
        to_open(pg)
    assert pg.page_errors == []
    pg.context.close()


def test_t40_c13b_real_ready_chip_after_picking_the_file_again_and_reopen_sends_nothing(browser, server):
    """C13 (b): 1–5·6–10쪽이 저장된 문서를 서버가 잊음 → 파일 선택으로 새로 올림(서버에는 1–5쪽만) → 70%를 읽기 전에 저장 목록에서 열기 → 6–10쪽 칩. 새로고침 뒤에도 한 번 더.
    느린 이유: 실제 변환 3회와 백엔드 재기동."""
    server.restart()
    pg = new_page(browser)
    goto(pg)
    doc_id = open_and_save(pg, [6])
    server.restart()
    reload_app(pg)
    wait_library(pg, 1)
    net = Traffic(pg)
    saved_at = lambda d: next(s["savedAt"] for s in d["segments"] if s["key"][2] == 1)  # noqa: E731
    old = saved_at(idb(pg))
    assert pick_file(pg, SAMPLE)["documentId"] == doc_id
    wait_status(pg, "1–5쪽 준비 완료")
    wait_idb(pg, lambda d: saved_at(d) != old, "1-5 saved again")  # 저장용 그림 요청까지 끝난 뒤 센다
    to_open(pg)
    assert [r for r in net.take() if r[0] != "asset"] == [["upload"], ["segment", 1, 5]]
    for how in ("same page", "after reload"):
        if how == "after reload":
            reload_app(pg)
        wait_library(pg, 1)
        open_from_list(pg, doc_id)
        assert_no_result_on_server(log_counts(pg, doc_id), 6, 10)
        tap_ready_chip(pg, doc_id, 6, net, f"c13b/{how}/6-10")
        assert_matches_key(pg, 10)
        assert pg.get_by_test_id("segment-status").inner_text() == "1–10쪽 준비 완료"
        to_open(pg)
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------ C15 (P5)
def other_device_opens(browser, doc_id):
    """다른 기기(새 컨텍스트 = 빈 저장소)가 같은 파일을 파일 선택으로 연다. 스크롤하지 않아 서버에는 1–5쪽 결과만 생긴다."""
    pg = new_page(browser)
    goto(pg)
    assert pick_file(pg, SAMPLE)["documentId"] == doc_id
    wait_status(pg, "1–5쪽 준비 완료")
    wait_saved(pg, doc_id, [(1, 5)])
    assert pg.page_errors == []
    pg.context.close()


def tap_kept_chip(pg, doc_id, start, end, last, net, label, hit):
    """띄워 둔 화면의 준비 완료 칩을 누른다. 서버에 결과가 있으면(hit) `cache_hit` +1, 없으면 `not_cached` 한 줄뿐이고 어느 쪽이든 변환·업로드·그림 요청 0.
    수정 전 코드에서는 첫 단언(parse 증가)에서 실패해야 하므로 요청 모양보다 먼저 본다."""
    before = log_counts(pg, doc_id)
    assert net.take() == [], (label, "before the chip")
    net.bodies.clear()
    shown = pg.evaluate(DOM_BLOCKS)
    move_segment(pg, start)
    pg.wait_for_function("document.querySelector('[data-testid=segment-more-status]') === null && !document.querySelector('[data-testid=dock-segments]').disabled", timeout=SLOW_MS)
    settle_frames(pg, 5)
    pg.wait_for_timeout(500)  # 늦게 나가는 요청이 없는지 본다
    after, sent = log_counts(pg, doc_id), net.take()
    new = after[len(before):]
    lines = [[e["event"], e.get("start"), e.get("end"), e.get("source", "user"), e.get("code")] for e in new]
    NETWORK[label] = {"chip": [start, end], "requests": sent, "bodies": list(net.bodies), "newLog": lines}
    assert parses(new) == [], (label, "the ready chip converted again", parses(new))
    assert [e for e in new if e["event"] in ("parse_failed", "open")] == [], (label, lines)
    assert sent == [["segment", start, end]], (label, sent)
    assert net.bodies == [{"startPage": start, "endPage": end, "cachedOnly": True}], (label, net.bodies)
    ask = ["segment_request", start, end, "user"]
    assert lines == ([[*ask, None], ["cache_hit", start, end, "user", None]] if hit else [[*ask, "not_cached"]]), (label, lines)
    assert -1 <= page_top(pg, start) < 844, (label, page_top(pg, start))
    assert pg.evaluate(DOM_BLOCKS) == shown
    assert_matches_key(pg, last)
    assert pg.get_by_test_id("segment-status").inner_text() == f"1–{last}쪽 준비 완료"
    assert pg.locator("[data-testid=segment-more-error]").count() == 0


def test_t40_c15a_real_kept_screen_ready_chips_after_another_device_uploads_convert_nothing(browser, server):
    """C15 (a): 파일로 열어 1–5·6–10쪽을 준비한 화면을 그대로 둠 → 서버가 문서를 잊음 → 다른 기기가 같은 파일을 엶 → 6–10쪽 칩 두 번(서버에 결과 없음) → 1–5쪽 칩(결과 있음).
    느린 이유: 실제 변환 3회와 백엔드 재기동."""
    server.restart()
    pg = new_page(browser)
    goto(pg)
    doc_id = open_and_save(pg, [6])
    server.restart()  # 문서를 잊음
    net = Traffic(pg)
    other_device_opens(browser, doc_id)
    for i in (1, 2):
        assert_no_result_on_server(log_counts(pg, doc_id), 6, 10)
        tap_kept_chip(pg, doc_id, 6, 10, 10, net, f"c15a/6-10 #{i}", hit=False)
    assert parses(log_counts(pg, doc_id)) == [(1, 5, "user")]  # 다른 기기가 연 1–5쪽뿐
    tap_kept_chip(pg, doc_id, 1, 5, 10, net, "c15a/1-5", hit=True)
    assert pg.page_errors == []
    pg.context.close()


def test_t40_c15b_real_segment_fetched_after_reopening_converts_nothing_after_another_device_uploads(browser, server):
    """C15 (b): 저장 목록에서 다시 연 뒤 6–10쪽을 새로 받은 화면을 그대로 둠 → 서버가 문서를 잊음 → 다른 기기가 같은 파일을 엶 → 6–10쪽 칩.
    느린 이유: 실제 변환 3회와 백엔드 재기동."""
    server.restart()
    pg = new_page(browser)
    goto(pg)
    doc_id = open_and_save(pg, [])
    to_open(pg)
    wait_library(pg, 1)
    net = Traffic(pg)
    open_from_list(pg, doc_id)
    move_segment(pg, 6)
    wait_status(pg, "1–10쪽 준비 완료")
    wait_saved(pg, doc_id, [(1, 5), (6, 10)])
    assert [r for r in net.take() if r[0] != "asset"] == [["segment", 6, 10]]
    assert net.bodies == [{"startPage": 6, "endPage": 10}]  # 화면에 없는 구간의 본문은 그대로
    server.restart()  # 문서를 잊음
    other_device_opens(browser, doc_id)
    assert_no_result_on_server(log_counts(pg, doc_id), 6, 10)
    tap_kept_chip(pg, doc_id, 6, 10, 10, net, "c15b/6-10", hit=False)
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------ C1·C4·C5·C6·C8·C13(c)
def test_t40_c1_c4_c5_c6_c8_c13c_real_save_reread_reopen_and_reuse_without_requests(browser, server):
    """저장 키·값과 블록·그림 수(C1·C6), 파일로 연 문서의 되읽기는 cache_hit(C13 (c)), 다시 연 뒤 검색·북마크·설정 5종·라이트박스·원본 왕복 요청 0(C8), 같은 문단 복귀(C4), 삭제(C5).
    느린 이유: 실제 변환 3회."""
    server.restart()
    pg = new_page(browser)
    goto(pg)
    doc_id = open_and_save(pg, [6, 11])
    version = idb(pg)["documents"][0]["parserVersion"]
    dump, st = pg.evaluate(SEG_JS), idb(pg)
    KEYS["c1_after_1_11"] = {"segments": dump, "assets": [a["key"] for a in st["assets"]]}
    assert dump["version"] == 1
    assert [(s["key"], s["schemaVersion"], s["fields"]) for s in dump["segments"]] == [([doc_id, version, s, e], 1, ["blocks", "noTextPages", "savedAt", "schemaVersion"]) for s, e in BLOCKS]
    assert {tuple(s["key"][2:]): s["blocks"] for s in st["segments"]} == BLOCKS
    got = {w: sum(1 for a in st["assets"] if w[0] <= int(re.match(r"p(\d+)f", a["key"][2]).group(1)) <= w[1]) for w in FIGS}
    assert got == FIGS and all(a["key"][:2] == [doc_id, version] and a["size"] > 0 for a in st["assets"])

    # C13 (c): 파일로 연 문서의 되읽기는 그대로 서버에 묻는다
    net = Traffic(pg)
    before = numbers(log_counts(pg, doc_id))
    move_segment(pg, 6)
    pg.wait_for_function("document.querySelector('[data-testid=segment-more-status]') === null")
    settle_frames(pg, 5)
    after = numbers(log_counts(pg, doc_id))
    assert {k: after[k] - before[k] for k in after} == {"open": 0, "segment_request": 1, "parse": 0, "cache_hit": 1}
    assert net.take() == [["segment", 6, 10]]
    bid = block_id_by_text(pg, MARK["text"])
    bar_toggle(pg, bid)

    # C8: 목록에서 다시 열어 쓰는 동안
    to_open(pg)
    reload_app(pg)
    wait_library(pg, 1)
    log0 = log_counts(pg, doc_id)
    net.take()
    open_from_list(pg, doc_id)
    wait_status(pg, "1–11쪽 준비 완료")
    pg.wait_for_function("[...document.querySelectorAll('[data-testid=reader-body] img')].filter(i => i.complete && i.naturalWidth > 0 && i.src.startsWith('blob:')).length === 3")
    open_search(pg)
    pg.get_by_test_id("search-input").fill("언덕 위 주택가")
    pg.get_by_test_id("search-submit").click()
    pg.locator("[data-testid=search-result][data-kind=exact] [data-testid=search-go]").first.click()
    pg.get_by_test_id("sheet-search").wait_for(state="detached")
    settle_frames(pg, 3)
    open_sheet(pg, "bookmarks")
    pg.locator(f'[data-testid=bookmark-item][data-block-id="{bid}"] [data-testid=bookmark-go]').click()
    settle_frames(pg, 3)
    assert 0 <= top_of(pg, bid) < 844
    assert block_id_by_text(pg, MARK["text"]) == bid
    pick_menu(pg, "theme-group", "dark")
    pick_menu(pg, "lang-group", "en")
    pick_menu(pg, "lang-group", "ko")
    open_sheet(pg, "settings")
    pg.get_by_test_id("font-group").locator('[data-value="serif"]').click()
    pg.get_by_test_id("size-larger").click()
    pg.get_by_test_id("lh-group").locator('[data-value="1.8"]').click()
    close_sheet(pg)
    pg.get_by_test_id("fig-trigger").first.click()
    pg.get_by_test_id("lightbox").wait_for()
    pg.get_by_test_id("lightbox-next").click()
    pg.get_by_test_id("lightbox-close").click()
    pg.get_by_test_id("lightbox").wait_for(state="detached")
    pg.locator('[data-testid="reader-body"] section.page[data-page="4"] [data-entry-kind="page"]').dispatch_event("click")
    pg.wait_for_function("document.querySelector('[data-testid=original-canvas]')?.dataset.renderedPage === '4'", timeout=60_000)
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("reader-body").wait_for()
    settle_frames(pg, 3)
    NETWORK["c8"] = {"requests": list(net.sent), "log": [numbers(log0), numbers(log_counts(pg, doc_id))]}
    assert net.take() == []
    assert log_counts(pg, doc_id) == log0
    for start in (6, 11, 1):  # 서버에 결과가 있어도 다시 연 문서의 칩은 묻지 않는다(DEC-445)
        tap_ready_chip(pg, doc_id, start, net, f"c8/chip {start}")
    assert_matches_key(pg, 11)
    assert net.take() == [] and log_counts(pg, doc_id) == log0

    # C5: 삭제하면 세 저장소와 목록에서 사라진다
    to_open(pg)
    pg.get_by_test_id("library-delete").click()
    pg.get_by_test_id("library-empty").wait_for()
    st = idb(pg)
    KEYS["c5_after_delete"] = {k: len(st[k]) for k in ("documents", "segments", "assets")}
    assert KEYS["c5_after_delete"] == {"documents": 0, "segments": 0, "assets": 0}
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------ C9·C4
def test_t40_c9_c4_real_reopen_without_the_first_segment(browser, server):
    """C9: 6–10·11쪽만 저장된 문서를 서버가 잊은 뒤 다시 연다 → 업로드·1–5 자동 요청 0, 빈칸 표시, 1–5쪽 검색 미리보기 요청 0, 결과 선택 때 그 구간만(재업로드 1회 포함).
    서버가 문서를 아는 경우는 빈칸 버튼으로 요청 1회. C4: 첫 구간이 없던 문서에서도 지정 북마크가 같은 문단으로 간다. 느린 이유: 실제 변환 4회."""
    server.restart()
    pg = new_page(browser)
    goto(pg)
    doc_id = open_and_save(pg, [6, 11])
    bid = block_id_by_text(pg, MARK["text"])
    bar_toggle(pg, bid)
    pg.evaluate(DROP_FIRST_JS, doc_id)
    server.restart()
    reload_app(pg)
    assert " · 준비: 6–11쪽 · " in wait_library(pg, 1)[0]["meta"]
    net = Traffic(pg)
    open_from_list(pg, doc_id)
    wait_status(pg, "6–11쪽 준비 완료")
    assert_pages_match_key(pg, 6, 11)
    gap = pg.get_by_test_id("segment-gap")
    assert (gap.get_attribute("data-start"), gap.get_attribute("data-end"), gap.get_attribute("data-state")) == ("1", "5", "pending")
    tap = lambda q: (open_search(pg), pg.get_by_test_id("search-input").fill(q), pg.get_by_test_id("search-submit").click())  # noqa: E731
    tap("첫차가 다리를 건널 때")
    hit = pg.locator("[data-testid=search-result][data-kind=preview]")
    hit.wait_for()
    assert hit.get_attribute("data-page") == "4"
    pg.wait_for_timeout(500)
    NETWORK["c9/open and preview"] = net.take()
    assert NETWORK["c9/open and preview"] == []
    assert pg.request.get(f"{BASE}/api/documents/{doc_id}/log").status == 404  # 업로드도 없었다
    hit.get_by_test_id("search-go").click()
    wait_status(pg, "1–11쪽 준비 완료")
    settle_frames(pg, 3)
    assert 0 <= top_of(pg, bid) < 844
    sent = [r for r in net.take() if r[0] != "asset"]
    NETWORK["c9/pick, server forgot"] = sent
    assert sent == [["segment", 1, 5], ["upload"], ["segment", 1, 5]]
    assert parses(log_counts(pg, doc_id)) == [(1, 5, "user")]
    assert_matches_key(pg, 11)
    pg.evaluate("window.scrollTo(0, 0)")
    open_sheet(pg, "bookmarks")
    pg.locator(f'[data-testid=bookmark-item][data-block-id="{bid}"] [data-testid=bookmark-go]').click()
    settle_frames(pg, 3)
    assert 0 <= top_of(pg, bid) < 844 and block_id_by_text(pg, MARK["text"]) == bid
    wait_saved(pg, doc_id, [(1, 5), (6, 10), (11, 11)])

    # 서버가 문서를 아는 경우: 요청 1회뿐
    to_open(pg)
    pg.evaluate(DROP_FIRST_JS, doc_id)
    reload_app(pg)
    wait_library(pg, 1)
    net.take()
    open_from_list(pg, doc_id)
    wait_status(pg, "6–11쪽 준비 완료")
    assert net.take() == []
    pg.get_by_test_id("segment-gap-load").click()
    wait_status(pg, "1–11쪽 준비 완료")
    sent = [r for r in net.take() if r[0] != "asset"]
    NETWORK["c9/pick, server has it"] = sent
    assert sent == [["segment", 1, 5]]
    assert_matches_key(pg, 11)
    # 다시 연 뒤 새로 받은 구간의 되읽기는 현행대로 서버에 묻는다(DEC-445)
    before = numbers(log_counts(pg, doc_id))
    move_segment(pg, 1)
    settle_frames(pg, 5)
    pg.wait_for_function("document.querySelector('[data-testid=segment-more-status]') === null")
    after = numbers(log_counts(pg, doc_id))
    assert (after["cache_hit"] - before["cache_hit"], after["parse"] - before["parse"]) == (1, 0)
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------ C2·C3
@pytest.fixture(scope="module")
def old_dist(tmp_path_factory):
    """T40 직전 커밋의 프런트를 임시 폴더에서 빌드한다(작업 트리는 건드리지 않음). 커밋이 없는 얕은 복제에서는 건너뛴다."""
    tar = subprocess.run(["git", "-C", str(ROOT), "archive", OLD_REV, "frontend"], capture_output=True)
    if tar.returncode != 0:
        pytest.skip(f"{OLD_REV} is not in this clone")
    root = tmp_path_factory.mktemp("t40-old")
    tarfile.open(fileobj=io.BytesIO(tar.stdout)).extractall(root)
    os.symlink(ROOT / "frontend" / "node_modules", root / "frontend" / "node_modules", target_is_directory=True)
    r = subprocess.run([shutil.which("npm"), "--prefix", str(root / "frontend"), "run", "build"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    return root / "frontend" / "dist"


def test_t40_c2_c3_real_old_build_data_survives_new_build_and_only_a_confirmed_version_change_deletes(browser, server, old_dist):
    """C2: 이전 빌드가 저장한 데이터(schemaVersion 없음)를 새 빌드로 열면 건수·북마크가 같고 요청 0으로 다시 열린다.
    C3: (b) 저장 버전이 달라도 `/api/health`가 끊김·401·500이면 삭제 0 (a) 응답으로 확인되면 구간·그림만 삭제 (c) PDF·북마크는 모든 단계에서 유지. 느린 이유: 실제 변환 2회와 이전 빌드 1회."""
    new = server.dist
    pg = new_page(browser)
    try:
        server.stop()
        server.dist = old_dist
        server.start()
        goto(pg)
        doc_id = open_and_save(pg, [6])
        bar_toggle(pg, block_id_by_text(pg, MARK["text"]))
        old_js = pg.evaluate("[...document.scripts].map(s => s.src)")
    finally:
        server.stop()
        server.dist = new
        server.start()
    before, fields = idb(pg), pg.evaluate(SEG_JS)
    assert fields["version"] == 1 and [s["schemaVersion"] for s in fields["segments"]] == [None, None]
    bm_key = f"flowreader.bookmarks.{doc_id}"
    bm = pg.evaluate("(k) => localStorage.getItem(k)", bm_key)
    assert len(json.loads(bm)["items"] if isinstance(json.loads(bm), dict) else json.loads(bm)) == 1

    net = Traffic(pg)
    reload_app(pg)
    assert pg.evaluate("[...document.scripts].map(s => s.src)") != old_js  # 새 빌드가 떴다
    assert "준비: 1–10쪽" in wait_library(pg, 1)[0]["meta"]
    assert idb(pg) == before and pg.evaluate(SEG_JS) == fields
    open_from_list(pg, doc_id)
    wait_status(pg, "1–10쪽 준비 완료")
    assert_matches_key(pg, 10)
    assert pg.evaluate("(k) => localStorage.getItem(k)", bm_key) == bm
    assert net.take() == []
    KEYS["c2_old_build_then_new"] = {"documents": 1, "segments": fields["segments"], "assets": len(before["assets"])}

    # C3 (b): 버전이 달라도 확인하지 못하면 지우지 않고, 그 상태로도 열린다
    pg.evaluate(STALE_JS, "stale-parser-0")
    stale = {k: v for k, v in idb(pg).items() if k != "documents"}
    fails = {"network": lambda r: r.abort(), "401": lambda r: r.fulfill(status=401, json={"error": {"code": "auth_required", "message": "x"}}), "500": lambda r: r.fulfill(status=500, body="x")}
    for how, handler in fails.items():
        pg.route("**/api/health", handler)
        reload_app(pg)
        assert "준비: 1–10쪽" in wait_library(pg, 1)[0]["meta"], how
        now = idb(pg)
        assert {k: v for k, v in now.items() if k != "documents"} == stale and len(now["documents"]) == 1, how
        open_from_list(pg, doc_id)
        wait_status(pg, "1–10쪽 준비 완료")
        assert net.take() == [], how
        pg.unroute("**/api/health")
    # C3 (a)
    reload_app(pg)
    meta = wait_library(pg, 1)[0]["meta"]
    st = wait_idb(pg, lambda d: d["segments"] == [] and d["assets"] == [], "invalidated")
    assert "준비" not in meta and [(d["id"], d["blobSize"]) for d in st["documents"]] == [(doc_id, SAMPLE.stat().st_size)]
    assert pg.evaluate("(k) => localStorage.getItem(k)", bm_key) == bm
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------ C6 (M 주입)
def test_t40_c6_mock_injected_figure_write_failure_rolls_back_the_segment_and_keeps_saved_ones(browser, server):
    """C6(M 주입): 6–10쪽의 그림 저장만 실패시키면 먼저 쓴 구간 값도 되돌려져 목록은 1–5쪽만 준비됨으로 보인다. 저장 실패 글자 1회, 읽기는 계속."""
    pg = new_page(browser, init=(INIT_JS, FAIL_ASSET_PUT_JS))
    goto(pg)
    doc_id = open_and_save(pg, [])
    before = idb(pg)
    pg.evaluate("window.__failAssets = true")
    move_segment(pg, 6)
    wait_status(pg, "1–10쪽 준비 완료")
    pg.get_by_test_id("library-save-error").wait_for()
    assert pg.locator("[data-testid=library-save-error]").all_inner_texts() == [SAVE_FAILED]
    assert idb(pg) == before
    to_open(pg)
    # 화면을 바꾼 직후에는 지난 목록이 잠깐 보이므로 다시 읽은 목록이 뜰 때까지 기다린다
    pg.wait_for_function("document.querySelector('[data-testid=library-meta]')?.textContent.includes('준비: ')")
    assert " · 준비: 1–5쪽 · " in wait_library(pg, 1)[0]["meta"]
    reload_app(pg)  # 주입이 풀린 새 화면: 저장된 1–5쪽만 열린다
    wait_library(pg, 1)
    open_from_list(pg, doc_id)
    wait_status(pg, "1–5쪽 준비 완료")
    assert_matches_key(pg, 5)
    assert pg.page_errors == []
    pg.context.close()


# ------------------------------------------------------------------------------------------------ C7
def test_t40_c7_real_simultaneous_requests_convert_once(browser, server):
    """C7: 같은 화면에서 두 번 연달아 누르면 요청 1회, 두 탭이 동시에 요청하면 요청 2회에 parse 1회. 블록 중복 0. 느린 이유: 실제 변환 2회."""
    server.restart()
    pg = new_page(browser)
    goto(pg)
    doc_id = open_and_save(pg, [])
    tab = pg.context.new_page()
    tab.set_default_timeout(60_000)
    goto(tab)
    wait_library(tab, 1)
    open_from_list(tab, doc_id)
    nets = [Traffic(pg), Traffic(tab)]
    for p in (pg, tab):
        p.evaluate("() => { const b = document.querySelector('[data-testid=next-segment]'); b.click(); b.click(); }")  # 스크롤하지 않아 미리 준비가 나가지 않는다
    for p, net in zip((pg, tab), nets):
        wait_status(p, "1–10쪽 준비 완료")
        assert_matches_key(p, 10)
        assert [r for r in net.take() if r[0] != "asset"] == [["segment", 6, 10]]
    ev = log_counts(pg, doc_id)
    NETWORK["c7/two tabs"] = numbers(ev)
    assert parses(ev) == [(1, 5, "user"), (6, 10, "user")], ev
    assert pg.page_errors == []
    pg.context.close()


def test_t40_c7_real_late_response_after_switching_documents_is_dropped(browser, server):
    """C7(R 서버 + 응답 지연 주입): 6–10쪽 응답을 붙잡아 둔 채 ① 다른 문서 ② 같은 문서를 다시 열고 나서 늦게 보내도, 지금 화면과 저장소에 섞이지 않는다. 느린 이유: 실제 변환 3회."""
    pg = new_page(browser)
    goto(pg)
    other_id = pick_file(pg, OTHER)["documentId"]
    wait_status(pg, "1–3쪽 준비 완료")
    wait_saved(pg, other_id, [(1, 3)])
    to_open(pg)
    doc_id = open_and_save(pg, [])
    held = []

    def hold(route):
        if json.loads(route.request.post_data)["startPage"] == 6:
            held.append((route, route.fetch(timeout=SLOW_MS)))  # 서버는 이미 답했고 화면에는 아직 닿지 않았다
        else:
            route.continue_()

    pg.route("**/segments", hold)
    for target, status in ((other_id, "1–3쪽 준비 완료"), (doc_id, "1–5쪽 준비 완료")):
        move_segment(pg, 6)
        for _ in range(SLOW_MS // 100):
            if held:
                break
            pg.wait_for_timeout(100)
        assert len(held) == 1
        to_open(pg)
        wait_library(pg, 2)
        open_from_list(pg, target)
        wait_status(pg, status)
        shown, saved = pg.evaluate(DOM_BLOCKS), idb(pg)
        route, response = held.pop()
        route.fulfill(response=response)
        pg.wait_for_timeout(1000)
        assert pg.evaluate(DOM_BLOCKS) == shown and all(b["id"].startswith(target) for b in shown)
        assert pg.get_by_test_id("segment-status").inner_text() == status
        now = idb(pg)
        assert (now["segments"], now["assets"]) == (saved["segments"], saved["assets"])
        assert pg.locator("[data-testid=segment-more-status], [data-testid=segment-more-error]").count() == 0
        if target == other_id:
            to_open(pg)
            wait_library(pg, 2)
            open_from_list(pg, doc_id)
            wait_status(pg, "1–5쪽 준비 완료")
    pg.unroute("**/segments")
    move_segment(pg, 6)  # 버린 뒤에도 다시 요청하면 정상으로 열린다
    wait_status(pg, "1–10쪽 준비 완료")
    assert_matches_key(pg, 10)
    assert pg.page_errors == []
    pg.context.close()
