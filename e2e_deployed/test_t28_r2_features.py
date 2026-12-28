"""T28 K4 배포본 R2 기능 각 1회 이상 (시스템 Chrome 390x844, 운영 주소, 실제 Docling, 정답표).

- T25 Q-R2-AUTH-1·Q-UI-NOTICE-1: 쿠키 없는 첫 화면 = 비밀번호 화면, 틀리면 글자 안내, 맞으면 문서 열기 + 보관 안내 문구.
- T22 R2-004·005: 머리글 팝오버(테마·언어)와 문서 열기 화면(주 버튼·칩·안내).
- T23 R2-006: 안 C 숨김(휠)·미니 배지 복귀·독 → 시트 3종.
- T24 R2-007: 원본 상단 1줄·플로팅 필·캔버스 탭 토글.
- T26 R2-002: 새로고침 뒤 목록에서 열기 = /api/documents* 요청 0, 정답표 일치, 그림 blob, 삭제.
- T27 R2-001·008: 사본(새 documentId) 칩 [11] → 11쪽만 parse·빈칸 6–10 → 정확 검색 이동(/api 0) → 미리보기(근사치, /api 0)
  → 결과 누르면 6–10만 parse → 정답표 블록, 검색어 비전송.
PR 미리보기·자동 배포(T25)는 T25 증거와 test_t28_api_acceptance K1(이번 배포 커밋 상태)로 본다.
증거: docs/evidence/T28/deployed/r2-features.json, shots/*.png
실행: `backend/.venv/bin/python -m pytest e2e_deployed/test_t28_r2_features.py -rA`
"""

import re
import secrets
import urllib.parse

import pytest
from playwright.sync_api import sync_playwright

from conftest import RESULTS
from t28_lib import (EVID, KEY, NOTICE, SAMPLE, SIZES, api_paths, assert_dom_matches_key, assert_no_overflow, close_sheet, counts,
                     enter_original_page, events, goto, live, login_context, merge_evidence, new_page, ns, open_pdf, open_sheet, parses, prefetch_rules,
                     pick_menu, record_requests, settle_frames, show_chrome, unique_copy, wait_status)

assert_user_unchanged = prefetch_rules.assert_user_unchanged
converted = prefetch_rules.converted
user_events = prefetch_rules.user_events

REC: dict = {}
SHOTS = EVID / "shots"
Q4 = "첫차가 다리를 건널 때"  # 정답표 4쪽 p04-b026에만 있음(T27과 같은 구절, 아래 key_block으로 고유성 확인)
Q8 = "언덕 위 주택가"  # 정답표 8쪽 p08-b056에만 있음
AUTH_FAILED = "비밀번호가 맞지 않습니다. 다시 입력해 주세요."
CHIPS = ("PDF 전용 · 최대 30MB", "5쪽씩 빠른 변환")


@pytest.fixture(scope="module")
def browser(awake):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


@pytest.fixture(scope="module", autouse=True)
def _evidence():
    REC.clear()
    SHOTS.mkdir(parents=True, exist_ok=True)
    yield
    for k, v in REC.items():
        merge_evidence("r2-features.json", k, v)
    RESULTS["t28_r2_features"] = sorted(REC)


def key_block(q):
    hits = [b for b in KEY["blocks"] if ns(q) in ns(b.get("text", ""))]
    assert len(hits) == 1, (q, [b["id"] for b in hits])
    return hits[0]


def rect(pg, sel):
    return pg.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, h: r.height, w: r.width }; }", sel)


# ------------------------------------------------------------------------------------------------
def test_t28_k4_t25_q_r2_auth_1_q_ui_notice_1_real_password_screen_then_open_screen_notice(browser, base_url, password):
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    pg = new_page(ctx)
    pg.goto(base_url + "/")
    pg.get_by_test_id("screen-auth").wait_for()
    assert pg.get_by_test_id("screen-open").is_hidden()
    assert pg.locator('[data-testid="screen-auth"] h2').inner_text().strip() == "비밀번호 입력"
    assert pg.get_by_test_id("auth-password").get_attribute("type") == "password"
    r = pg.request.get(f"{base_url}/api/documents/0123456789abcdef/log")
    assert r.status == 401 and r.json()["error"]["code"] == "auth_required"
    pg.get_by_test_id("auth-password").fill("wrong-" + secrets.token_hex(4))
    with pg.expect_response(lambda r: r.url.endswith("/api/session") and r.request.method == "POST") as resp:
        pg.get_by_test_id("auth-submit").click()
    assert resp.value.status == 401
    pg.get_by_test_id("auth-error").wait_for()
    assert pg.get_by_test_id("auth-error").inner_text().strip() == AUTH_FAILED
    pg.get_by_test_id("auth-password").fill(password.reveal())
    with pg.expect_response(lambda r: r.url.endswith("/api/session") and r.request.method == "POST") as resp:
        pg.get_by_test_id("auth-submit").click()
    assert resp.value.status == 204
    pg.get_by_test_id("screen-open").wait_for(state="visible")
    assert pg.get_by_test_id("screen-auth").count() == 0
    c = [c for c in ctx.cookies() if c["name"] == "flowreader_session"]
    assert len(c) == 1 and c[0]["httpOnly"] is True and c[0]["sameSite"] == "Lax" and c[0]["secure"] is True
    assert pg.get_by_test_id("open-retention-notice").inner_text() == NOTICE["ko"]
    if password.found_in(pg.content()):
        pytest.fail("password value found in page DOM", pytrace=False)
    pg.screenshot(path=str(SHOTS / "t25-open-after-login-390.png"))
    assert pg.page_errors == []
    REC["t25"] = {"authScreen": True, "wrongPassword": 401, "login": 204, "cookie": {"httpOnly": True, "sameSite": "Lax", "secure": True}, "notice": "ko exact"}
    ctx.close()


def test_t28_k4_t22_real_header_popovers_and_open_screen(browser, base_url, password):
    ctx = login_context(browser, base_url, password, 390, color_scheme="light")
    pg = new_page(ctx, base_url)
    pg.get_by_test_id("screen-open").wait_for()
    for group, trig in (("theme-group", "theme-menu-trigger"), ("lang-group", "lang-menu-trigger")):
        pg.get_by_test_id(trig).click()
        pg.get_by_test_id(group).wait_for(state="visible")
        pg.keyboard.press("Escape")
        pg.get_by_test_id(group).wait_for(state="hidden")
    pick_menu(pg, "theme-group", "dark")
    assert pg.evaluate("document.documentElement.dataset.theme") == "dark"
    pick_menu(pg, "lang-group", "en")
    assert pg.evaluate("document.documentElement.lang") == "en"
    assert pg.get_by_test_id("open-retention-notice").inner_text() == NOTICE["en"]
    pick_menu(pg, "lang-group", "ko")
    pick_menu(pg, "theme-group", "light")
    cta = rect(pg, '[data-testid="choose-file"]')
    assert cta["h"] >= 52 and cta["bottom"] <= SIZES[390], cta
    assert (pg.get_by_test_id("open-chip-limit").inner_text(), pg.get_by_test_id("open-chip-chunk").inner_text()) == CHIPS
    assert pg.get_by_test_id("open-retention-notice").inner_text() == NOTICE["ko"]
    assert pg.evaluate("document.documentElement.scrollWidth") <= 390
    pg.screenshot(path=str(SHOTS / "t22-open-390.png"))
    # 읽기 화면에도 같은 팝오버(테마)가 있다
    open_pdf(pg, SAMPLE)
    wait_status(pg, "1–5쪽 준비 완료")
    pick_menu(pg, "theme-group", "dark")
    assert pg.evaluate("document.documentElement.dataset.theme") == "dark"
    assert pg.page_errors == []
    REC["t22"] = {"popovers": ["theme-group", "lang-group"], "chooseFileHeight": cta["h"], "chips": list(CHIPS)}
    ctx.close()


def test_t28_k4_t23_t24_real_immersive_hide_dock_three_sheets_and_original_top_line_pill(browser, base_url, password):
    ctx = login_context(browser, base_url, password, 390)
    pg = new_page(ctx, base_url)
    doc, _ = open_pdf(pg, SAMPLE)
    wait_status(pg, "1–5쪽 준비 완료")
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.chrome === 'shown'")
    base = counts(events(pg, base_url, doc))
    assert pg.evaluate("document.querySelectorAll('[data-testid=reader-dock] button').length") == 4
    # T23 안 C: 아래로 휠 → 숨김(미니 배지), 미니 배지 탭 → 복귀
    pg.evaluate("window.scrollTo(0, 700)")
    settle_frames(pg, 3)
    show_chrome(pg)
    pg.mouse.move(195, 422)
    for _ in range(3):
        pg.mouse.wheel(0, 60)
        settle_frames(pg, 3)
    pg.wait_for_function("""() => { const a = document.querySelector('[data-testid=app-root]'); if (a.dataset.chrome !== 'hidden') return false;
        const t = document.querySelector('.app-top').getBoundingClientRect(), d = document.querySelector('[data-testid=reader-dock]').getBoundingClientRect();
        return t.bottom <= 0 && d.top >= innerHeight; }""")
    assert pg.get_by_test_id("dock-mini").is_visible()
    pg.screenshot(path=str(SHOTS / "t23-hidden-390.png"))
    pg.get_by_test_id("dock-mini").click()
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.chrome === 'shown'")
    # 독 → 시트 3종
    for kind in ("segments", "bookmarks", "settings"):
        sheet = open_sheet(pg, kind)
        assert sheet.is_visible() and pg.locator('[role="dialog"]').count() == 1
        assert pg.evaluate("document.documentElement.scrollWidth") <= 390
        pg.screenshot(path=str(SHOTS / f"t23-sheet-{kind}-390.png"))
        close_sheet(pg)
    # T24 원본: 상단 1줄(≤52, 한 줄), 필(약 52, 알약), 캔버스 탭 → 숨김, 다시 → 복귀
    enter_original_page(pg, 4)
    pg.wait_for_function("document.querySelector('[data-testid=original-view]').dataset.chrome === 'shown'")
    top = rect(pg, ".orig-top")
    assert top["top"] == 0 and top["h"] <= 52, top
    assert pg.get_by_test_id("back-to-reader").inner_text() == "읽기로 돌아가기"
    assert pg.get_by_test_id("original-page").inner_text() == "원본 4/11쪽"
    pill = rect(pg, '[data-testid="original-pill"]')
    assert abs(pill["h"] - 52) <= 1 and pill["bottom"] <= SIZES[390] and pill["right"] <= 390.5, pill
    assert pg.evaluate("getComputedStyle(document.querySelector('[data-testid=original-pill]')).borderRadius") == "999px"
    assert pg.get_by_test_id("theme-menu-trigger").count() == 0 and pg.get_by_test_id("lang-menu-trigger").count() == 0
    pg.screenshot(path=str(SHOTS / "t24-original-shown-390.png"))
    cv = pg.get_by_test_id("original-canvas")
    cv.click(position={"x": 120, "y": 200})
    pg.wait_for_function("document.querySelector('[data-testid=original-view]').dataset.chrome === 'hidden'")
    cv.click(position={"x": 120, "y": 200})
    pg.wait_for_function("document.querySelector('[data-testid=original-view]').dataset.chrome === 'shown'")
    pg.get_by_test_id("back-to-reader").click()
    pg.get_by_test_id("screen-reader").wait_for()
    assert_user_unchanged(base, counts(events(pg, base_url, doc)))  # 숨김·시트·원본 왕복 동안 변환·요청 로그 증가 0
    assert_no_overflow(pg, 390)
    assert pg.page_errors == []
    REC["t23_t24"] = {"dockButtons": 4, "hiddenThenMini": True, "sheets": ["segments", "bookmarks", "settings"], "origTop": top, "pill": pill}
    ctx.close()


def test_t28_k4_t26_q_r2_lib_1_2_real_reopen_from_library_zero_server_requests_then_delete(browser, base_url, password):
    ctx = login_context(browser, base_url, password, 390)
    pg = new_page(ctx, base_url)
    doc, _ = open_pdf(pg, SAMPLE)
    wait_status(pg, "1–5쪽 준비 완료")
    pg.wait_for_function("[...document.querySelectorAll('[data-testid=reader-body] img')].every(i => i.complete && i.naturalWidth > 0)")
    show_chrome(pg)
    pg.get_by_test_id("reader-back").click()
    pg.get_by_test_id("screen-open").wait_for()
    pg.wait_for_function("(id) => !!document.querySelector(`[data-testid=library-item][data-document-id=\"${id}\"]`)", arg=doc, timeout=30_000)
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    item = pg.locator(f'[data-testid=library-item][data-document-id="{doc}"]')
    item.wait_for()
    meta = item.get_by_test_id("library-meta").inner_text()
    assert meta.startswith("총 11쪽 · 준비: 1–5쪽 · 마지막으로 연 시각 "), meta
    reqs = record_requests(pg)
    item.get_by_test_id("library-open").click()
    pg.get_by_test_id("screen-reader").wait_for()
    wait_status(pg, "1–5쪽 준비 완료")
    assert_dom_matches_key(pg, set(range(1, 6)))
    pg.wait_for_function("[...document.querySelectorAll('[data-testid=reader-body] img')].length === 2 && [...document.querySelectorAll('[data-testid=reader-body] img')].every(i => i.complete && i.naturalWidth > 0)")
    imgs = pg.evaluate("[...document.querySelectorAll('[data-testid=reader-body] img')].map(i => i.src)")
    assert all(s.startswith("blob:") for s in imgs), imgs
    doc_reqs = [p for p in api_paths(reqs) if p[1].startswith("/api/documents")]
    assert doc_reqs == [], doc_reqs  # 목록에서 열기: 업로드·구간·그림 서버 요청 0
    all_api = api_paths(reqs)
    # 삭제: 목록에서 사라지고 삭제 알림
    show_chrome(pg)
    pg.get_by_test_id("reader-back").click()
    pg.get_by_test_id("screen-open").wait_for()
    item.get_by_test_id("library-delete").click()
    item.wait_for(state="detached")
    pg.wait_for_function("(t) => document.querySelector('[data-testid=live-region]').textContent === t", arg="sample-11p.pdf 저장본을 이 기기에서 삭제했습니다.")
    assert pg.page_errors == []
    REC["t26"] = {"documentId": doc, "libraryMeta": meta, "apiRequestsDuringReopen": all_api, "documentsRequestsDuringReopen": 0, "figureSrc": "blob:", "deleted": True}
    ctx.close()


def test_t28_k4_t27_q_r2_seg_1_q_r2_search_1_2_real_any_order_gap_exact_preview_only_that_window(browser, base_url, password, tmp_path):
    b4, b8 = key_block(Q4), key_block(Q8)
    assert (b4["page"], b8["page"]) == (4, 8)
    ctx = login_context(browser, base_url, password, 390)
    pg = new_page(ctx, base_url)
    reqs = record_requests(pg)
    doc, _ = open_pdf(pg, unique_copy(tmp_path, "t27"))
    wait_status(pg, "1–5쪽 준비 완료")
    ev0 = events(pg, base_url, doc)
    assert parses(ev0) == [(1, 5, [1, 2, 3, 4, 5])]
    # R2-008: 칩 [11] → 11쪽만 parse, 빈칸 6–10, 화면 순서 1–5 · 빈칸 · 11
    open_sheet(pg, "segments")
    chip = pg.locator('[data-testid="segment-chip"][data-start="11"]')
    assert chip.get_attribute("data-state") == "pending"
    chip.click()
    wait_status(pg, "1–5쪽 준비 완료, 11쪽 준비 완료")
    ev1 = events(pg, base_url, doc)
    assert parses(user_events(ev1)[len(user_events(ev0)):]) == [(11, 11, [11])], ev1[len(ev0):]
    order = pg.evaluate("""() => [...document.querySelectorAll('[data-testid="reader-body"] section.page, [data-testid="segment-gap"]')]
        .map(e => e.dataset.testid === 'segment-gap' ? `gap${e.dataset.start}-${e.dataset.end}` : Number(e.dataset.page))""")
    assert order == [1, 2, 3, 4, 5, "gap6-10", 11], order
    assert pg.get_by_test_id("segment-gap").locator("p").inner_text() == "6–10쪽 준비 안 됨"
    assert_dom_matches_key(pg, set(range(1, 6)) | {11})
    pg.get_by_test_id("segment-gap").scroll_into_view_if_needed()
    settle_frames(pg, 3)
    pg.screenshot(path=str(SHOTS / "t27-gap-390.png"))
    base = counts(events(pg, base_url, doc))

    def search(q):
        close_sheet(pg)
        show_chrome(pg)
        pg.get_by_test_id("search-open").click()
        pg.get_by_test_id("sheet-search").wait_for(state="visible")
        pg.get_by_test_id("search-input").fill(q)
        pg.get_by_test_id("search-submit").click()
        pg.wait_for_function("() => { const s = document.querySelector('[data-testid=search-status]')?.textContent || ''; return s && !/검색 중|Searching/.test(s); }", timeout=120_000)
        return pg.evaluate("() => [...document.querySelectorAll('[data-testid=search-result]')].map(e => ({ kind: e.dataset.kind, page: Number(e.dataset.page), text: e.textContent }))")

    # R2-001 정확 검색: 4쪽 → 이동, /api 0, 로그 증가 0
    n0 = len(reqs)
    r4 = search(Q4)
    assert [(r["kind"], r["page"]) for r in r4] == [("exact", 4)], r4
    assert live(pg) == "정확 1건 · 미리보기 0건"
    pg.locator('[data-testid=search-result][data-kind=exact] [data-testid=search-go]').first.click()
    pg.get_by_test_id("sheet-search").wait_for(state="detached")
    pg.wait_for_function("document.querySelector('[data-testid=live-region]')?.textContent === '4쪽 검색 결과로 이동했습니다.'")
    settle_frames(pg, 4)
    assert pg.evaluate("(t) => { const n = s => s.replace(/\\s+/g, ''); const e = [...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x => n(x.textContent) === n(t)); const r = e.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }", b4["text"])
    assert api_paths(reqs, n0) == []
    assert_user_unchanged(base, counts(events(pg, base_url, doc)))
    # 미리보기: 8쪽(미준비 창) → 근사치 결과, /api 0, parse 0 → 누르면 6–10만 parse → 그 블록
    n1 = len(reqs)
    r8 = search(Q8)
    assert [(r["kind"], r["page"]) for r in r8] == [("preview", 8)], r8
    assert r8[0]["text"].startswith("미리보기(근사치) · 8쪽 · ")
    assert api_paths(reqs, n1) == []
    assert_user_unchanged(base, counts(events(pg, base_url, doc)))
    pg.screenshot(path=str(SHOTS / "t27-preview-390.png"))
    snap = len(user_events(events(pg, base_url, doc)))
    pg.locator('[data-testid=search-result][data-kind=preview] [data-testid=search-go]').first.click()
    pg.wait_for_function("document.querySelector('[data-testid=live-region]')?.textContent === '8쪽 검색 결과로 이동했습니다.'", timeout=330_000)
    settle_frames(pg, 4)
    ev_all = events(pg, base_url, doc)
    new = user_events(ev_all)[snap:]
    assert [e["processedPages"] for e in converted(ev_all, 6, 10)] == [[6, 7, 8, 9, 10]], ev_all  # T54: 누가 요청했든 정확히 한 번
    assert [(e["start"], e["end"]) for e in new if e["event"] in ("parse", "cache_hit")] == [(6, 10)], new
    assert [(e["start"], e["end"]) for e in new if e["event"] == "segment_request"] == [(6, 10)]
    assert pg.evaluate("(t) => { const n = s => s.replace(/\\s+/g, ''); const e = [...document.querySelectorAll('[data-testid=reader-body] [data-block-id]')].find(x => n(x.textContent) === n(t)); const r = e.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }", b8["text"])
    assert pg.get_by_test_id("segment-status").inner_text() == "1–11쪽 준비 완료"
    assert pg.get_by_test_id("segment-gap").count() == 0
    assert_dom_matches_key(pg, set(range(1, 12)))
    # 검색어 비전송(URL·본문)
    for q in (Q4, Q8):
        for r in reqs:
            assert q not in urllib.parse.unquote(r["url"]) and q.encode() not in r["body"], r["url"]
    assert pg.page_errors == []
    REC["t27"] = {"documentId": doc, "parse": parses(events(pg, base_url, doc)), "order": order, "exactApi": 0, "previewApi": 0,
                  "apiPaths": sorted({p for _, p in api_paths(reqs)})}
    ctx.close()
