"""T27 · R2-001 본문 검색 + R2-008 순서 무관 구간 로드 e2e (R: 실제 서버 + 실제 Docling + 시스템 Chrome + samples/sample-11p.pdf 사본).

판정 대상(docs/tasks/T27.md): K1 순서 무관, K2 자동 요청 0, K3 다음 구간, K4 정확 검색, K5 미리보기, K8 검색어 비전송, K9 화면 규칙.
다른 e2e(test_open_read·test_segments·test_original 등)는 원본 샘플의 6–10·11쪽 첫 변환을 자기 몫으로 단언한다. 이 파일은
샘플 끝에 주석 한 줄을 붙인 사본 두 개(서로 다른 documentId)를 연다(T23·T29·T31 사본과 같은 방식, 커밋·samples 변경 0, DEC-240):
  사본 A(COPY_A): K1·K2·K3·K9 — 1–5 → 칩 [11] → 빈칸 → 빈칸 버튼 [6–10]
  사본 B(COPY_B): K4·K5·K8 — 6–10을 미리보기 결과로 처음 변환해야 하므로 A와 따로 둔다
C-09: 로그 단언은 시작 스냅샷과의 차이로 쓴다. 증거: docs/evidence/T27/ (measure.json, contrast.json, shots/*.png). Git 제외.
정답표(samples/sample-11p.answer.json)는 읽기만 한다.
"""
import json
import re
import urllib.parse
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from conftest import close_sheet, open_sheet, settle_frames, show_chrome
from test_dr03_immersive import ENVS, new_page
from test_t14_design import CONTRAST_JS
from prefetch_rules import assert_user_unchanged, converted, is_prefetch_body, log_counts, user_events

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
KEY = json.loads((ROOT / "samples" / "sample-11p.answer.json").read_text(encoding="utf-8"))
COPY_A = b"\n% t27-search-segments copy A\n"
COPY_B = b"\n% t27-search-segments copy B\n"
EVID = ROOT / "docs" / "evidence" / "T27"
SHOTS = EVID / "shots"
MEASURE = {}
CONTRAST = {}
SLOW = 240_000  # SLOW: 사본의 각 창 첫 실제 Docling 변환

# 정답표에서 고른 구절(정답표 수정 없음). 4쪽 p04-b026, 8쪽 p08-b056에만 있다(아래 key_block으로 고유성 확인)
Q4 = "첫차가 다리를 건널 때"
Q4_VARIANT = "  첫차가   다리를\t건널   때 "  # 공백을 바꾼 형태(한국어 구절이라 대소문자 변형은 Vitest K7에서 확인)
Q8 = "언덕 위 주택가"
ALLOWED_LOG_KEYS = {"ts", "event", "documentId", "totalPages", "start", "end", "inputPages", "processedPages", "parserVersion", "code", "elapsedMs", "blockCount", "skippedItems", "source"}  # 14개(DEC-385)
GAP_TEXT = {"ko": "6–10쪽 준비 안 됨", "en": "Pages 6–10 not ready"}
GAP_LOAD = {"ko": "이 구간 변환", "en": "Convert this segment"}


def ns(s):
    return re.sub(r"\s+", "", s or "")


def key_block(q):
    hits = [b for b in KEY["blocks"] if ns(q) in ns(b.get("text", ""))]
    assert len(hits) == 1, (q, [b["id"] for b in hits])
    return hits[0]


@pytest.fixture(scope="module", autouse=True)
def _evidence27():
    SHOTS.mkdir(parents=True, exist_ok=True)
    MEASURE.clear()
    CONTRAST.clear()
    yield
    if MEASURE:
        (EVID / "measure.json").write_text(json.dumps(dict(sorted(MEASURE.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if CONTRAST:
        out = {"method": "WCAG 2.x relative luminance; background = alpha-composited ancestor backgrounds (CONTRAST_JS of T14). text 4.5, non-text 3",
               "results": dict(sorted(CONTRAST.items()))}
        (EVID / "contrast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture()
def browser(servers):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


@pytest.fixture(scope="module")
def copy_a(tmp_path_factory):
    p = tmp_path_factory.mktemp("t27a") / "sample-11p.pdf"
    p.write_bytes(SAMPLE.read_bytes() + COPY_A)
    return p


@pytest.fixture(scope="module")
def copy_b(tmp_path_factory):
    p = tmp_path_factory.mktemp("t27b") / "sample-11p.pdf"
    p.write_bytes(SAMPLE.read_bytes() + COPY_B)
    return p


def open_copy(pg, pdf):
    with pg.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as up:
        pg.set_input_files('[data-testid="file-input"]', str(pdf))
    pg.get_by_test_id("screen-reader").wait_for(timeout=SLOW)
    pg.locator('[data-testid="reader-body"] p[data-kind="paragraph"]').first.wait_for(timeout=SLOW)
    return up.value.json()["documentId"]


def events(pg, doc):
    r = pg.request.get(f"http://127.0.0.1:5173/api/documents/{doc}/log")
    assert r.status == 200
    return r.json()["events"]


def counts(ev):
    return log_counts(ev)  # T54: 사용자 요청 수 + 미리 준비로 변환한 창


def wait_status(pg, text):
    pg.wait_for_function("(t) => document.querySelector('[data-testid=segment-status]')?.textContent === t", arg=text, timeout=SLOW)


def live(pg):
    return pg.get_by_test_id("live-region").text_content()


def dom_blocks(pg):
    return pg.evaluate("""() => [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].map(e => ({
        id: e.dataset.blockId, kind: e.dataset.kind, page: Number(e.dataset.page), text: e.dataset.kind === 'figure' ? '' : e.textContent }))""")


def assert_blocks_match_key(pg, pages):
    exp = [b for b in KEY["blocks"] if b["page"] in pages]
    got = dom_blocks(pg)
    assert len({g["id"] for g in got}) == len(got)  # blockId 중복 0
    assert [(g["kind"], g["page"], ns(g["text"])) for g in got] == [(x["kind"], x["page"], ns(x.get("text", ""))) for x in exp]


def body_order(pg):
    """reader-body 안 쪽 구분·빈칸의 표시 순서."""
    return pg.evaluate("""() => [...document.querySelectorAll('[data-testid="reader-body"] section.page, [data-testid="segment-gap"]')]
        .map(e => e.dataset.testid === 'segment-gap' ? `gap${e.dataset.start}-${e.dataset.end}` : Number(e.dataset.page))""")


def open_search(pg):
    if not pg.get_by_test_id("sheet-search").is_visible():
        close_sheet(pg)
        show_chrome(pg)
        pg.get_by_test_id("search-open").click()
    pg.get_by_test_id("sheet-search").wait_for(state="visible")
    pg.wait_for_function("() => { const e = document.querySelector('[data-testid=sheet-search]'); return !!e && e.getAnimations().every(a => a.playState !== 'running'); }")


def do_search(pg, q):
    """검색어를 넣고 실행, 상태 글자가 나올 때까지(정확 결과·미리보기 끝) 기다린다. 걸린 시간(ms)을 돌려준다."""
    open_search(pg)
    pg.get_by_test_id("search-input").fill(q)
    t0 = pg.evaluate("performance.now()")
    pg.get_by_test_id("search-submit").click()
    pg.wait_for_function("() => { const s = document.querySelector('[data-testid=search-status]')?.textContent || ''; return s && !/검색 중|Searching/.test(s); }", timeout=60_000)
    return round(pg.evaluate("performance.now()") - t0, 1)


def results(pg):
    return pg.evaluate("() => [...document.querySelectorAll('[data-testid=search-result]')].map(e => ({ kind: e.dataset.kind, page: Number(e.dataset.page), block: e.dataset.forBlock || null, text: e.textContent }))")


def in_view_below_bar(pg, block_text):
    """정답표 블록 글자와 같은 reader-body 블록이 뷰포트 안이고 상단 바 아래인가."""
    return pg.evaluate("""(t) => { const n = (s) => s.replace(/\\s+/g, '');
        const e = [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id]')].find(x => n(x.textContent) === n(t));
        if (!e) return { found: false };
        const r = e.getBoundingClientRect(), bar = document.querySelector('.app-top').getBoundingClientRect();
        return { found: true, id: e.dataset.blockId, top: r.top, bottom: r.bottom, barBottom: bar.bottom, vh: innerHeight, ok: r.top >= bar.bottom - 1 && r.top < innerHeight - 1 }; }""", block_text)


def record_requests(pg):
    reqs = []

    def on(r):
        try:
            body = r.post_data_buffer or b""
        except Exception:  # 본문을 읽을 수 없으면 비어 있는 것으로 본다
            body = b""
        reqs.append({"url": r.url, "method": r.method, "body": body})

    pg.on("request", on)
    return reqs


def assert_query_not_sent(reqs, *queries):
    for q in queries:
        forms = {q, q.strip(), ns(q), urllib.parse.quote(q), urllib.parse.quote(q.strip()), urllib.parse.quote_plus(q.strip())}
        for r in reqs:
            for f in forms:
                if not f:
                    continue
                assert f not in urllib.parse.unquote(r["url"]) and f not in r["url"], (q, r["url"])
                assert f.encode("utf-8") not in r["body"], (q, r["url"])


# ------------------------------------------------------------------------------------------------
def test_t27_k1_k2_k3_real_any_order_windows_gap_and_next_rule(browser, copy_a):
    """K1: 1–5 → 칩 [11] → 11쪽만 parse, 빈칸 6–10, 빈칸 버튼 → 6–10만 parse, 정답표 순서. K2: 스크롤·대기로 요청 0. K3: 4쪽 읽는 중 다음 = 6–10."""
    pg = new_page(browser, 390, "light", "ko")
    reqs = record_requests(pg)
    doc = open_copy(pg, copy_a)
    wait_status(pg, "1–5쪽 준비 완료")
    ev0 = events(pg, doc)
    assert [e for e in ev0 if e["event"] == "parse" and set(e["processedPages"]) - set(range(1, 6))] == []

    # 칩 [11]: 11쪽만 parse, 6–10 parse 0
    open_sheet(pg, "segments")
    assert pg.locator('[data-testid="segment-chip"][data-start="11"]').get_attribute("data-state") == "pending"
    pg.locator('[data-testid="segment-chip"][data-start="11"]').click()
    wait_status(pg, "1–5쪽 준비 완료, 11쪽 준비 완료")
    ev1 = events(pg, doc)
    new = user_events(ev1)[len(user_events(ev0)):]
    assert [(e["start"], e["end"], e["processedPages"]) for e in new if e["event"] == "parse"] == [(11, 11, [11])], new
    assert [(e["start"], e["end"]) for e in new if e["event"] == "segment_request"] == [(11, 11)]
    assert not any(e["event"] == "parse" and set(e["processedPages"]) & set(range(6, 11)) for e in user_events(ev1))
    # 화면 순서: 1–5 블록 → 빈칸(6–10) → 11쪽 블록, 블록은 정답표(1–5·11쪽)와 같은 순서·글자
    order = body_order(pg)
    assert order == [p for p in order if isinstance(p, int) and p <= 5] + ["gap6-10", 11], order
    assert_blocks_match_key(pg, set(range(1, 6)) | {11})
    gap = pg.get_by_test_id("segment-gap")
    assert gap.count() == 1 and gap.locator("p").inner_text() == GAP_TEXT["ko"]
    assert pg.get_by_test_id("segment-gap-load").inner_text() == GAP_LOAD["ko"]
    pg.get_by_test_id("toast").wait_for(state="detached", timeout=10_000)
    pg.screenshot(path=str(SHOTS / "k1-after-chip11-light-ko-390.png"))
    pg.get_by_test_id("segment-gap").scroll_into_view_if_needed()
    settle_frames(pg, 4)
    pg.screenshot(path=str(SHOTS / "k1-gap-light-ko-390.png"))

    # K2: 빈칸이 있는 상태에서 문서 끝까지·처음까지 스크롤(휠)하고 5초 대기 → 사용자 segment_request 증가 0
    c_before = counts(events(pg, doc))
    api_before = len(reqs)
    pg.evaluate("window.scrollTo(0, 0)")
    for _ in range(40):
        pg.mouse.wheel(0, 400)
        settle_frames(pg, 2)
    pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    settle_frames(pg, 4)
    for _ in range(40):
        pg.mouse.wheel(0, -400)
        settle_frames(pg, 2)
    pg.evaluate("window.scrollTo(0, 0)")
    pg.wait_for_timeout(5_000)  # K2 판정 기준의 5초 대기(자동 요청이 없음을 보려면 시간이 지나야 한다)
    pg.wait_for_function("document.querySelector('[data-testid=app-root]').dataset.prefetch === 'done'", timeout=SLOW)  # T54: 스크롤로 시작된 미리 준비가 끝난 뒤 센다
    c_after = counts(events(pg, doc))
    assert_user_unchanged(c_before, c_after)
    assert c_after["prefetched"] == [(6, 10)]  # T54: 1–5쪽을 끝까지 읽었으므로 바로 다음 창(빈칸) 하나만 미리 준비된다
    assert [r["url"] for r in reqs[api_before:] if "/api/" in r["url"] and not is_prefetch_body(r["body"])] == []
    MEASURE["k2"] = {"countsBefore": c_before, "countsAfter": c_after, "apiRequestsDuringScroll": 0}

    # K3: 4쪽 첫 블록을 맨 위에 두면 읽은 위치 4쪽, 다음 구간 = 6–10(DEC-159 (6))
    pg.evaluate("() => { const e = document.querySelector('[data-testid=reader-body] [data-block-id][data-page=\"4\"]'); window.scrollTo(0, scrollY + e.getBoundingClientRect().top); }")
    pg.wait_for_function("document.querySelector('[data-testid=reading-position]')?.textContent === '읽은 위치 4쪽'")
    assert pg.get_by_test_id("next-segment").inner_text() == "다음 구간 읽기 · 6–10쪽"
    open_sheet(pg, "segments")
    assert pg.get_by_test_id("sheet-next-segment").inner_text() == "다음 구간 읽기 · 6–10쪽"
    close_sheet(pg)
    # 문서 끝(11쪽 쪽): 읽은 위치에 따라 결정적 — 1–5쪽이면 6–10, 11쪽이면 "뒤쪽 구간 모두 준비" 글자
    pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    settle_frames(pg, 6)
    rp = int(re.search(r"\d+", pg.get_by_test_id("reading-position").text_content()).group())
    if rp == 11:
        assert pg.get_by_test_id("next-segment").count() == 0
        assert pg.get_by_test_id("segment-all-ready").inner_text() == "뒤쪽 구간이 모두 준비되었습니다."
    else:
        assert rp <= 5 and pg.get_by_test_id("next-segment").inner_text() == "다음 구간 읽기 · 6–10쪽"
    MEASURE["k3-bottom-reading-page"] = rp
    assert_user_unchanged(c_after, counts(events(pg, doc)))  # K3 확인 동안에도 요청 0

    # 빈칸 버튼 → 6–10만 parse 1, 빈칸 사라짐, 전체 순서 = 정답표
    pg.get_by_test_id("segment-gap").scroll_into_view_if_needed()
    show_chrome(pg)
    snap = len(user_events(events(pg, doc)))
    pg.get_by_test_id("segment-gap-load").click()
    wait_status(pg, "1–11쪽 준비 완료")
    ev_all = events(pg, doc)
    new = user_events(ev_all)[snap:]
    assert [e["processedPages"] for e in converted(ev_all, 6, 10)] == [[6, 7, 8, 9, 10]], ev_all  # T54: 누가 요청했든 정확히 한 번
    assert [(e["start"], e["end"]) for e in new if e["event"] in ("parse", "cache_hit")] == [(6, 10)], new
    assert [(e["start"], e["end"]) for e in new if e["event"] == "segment_request"] == [(6, 10)]
    assert pg.get_by_test_id("segment-gap").count() == 0
    assert_blocks_match_key(pg, set(range(1, 12)))
    assert pg.get_by_test_id("segment-all-ready").inner_text() == "마지막 구간까지 준비되었습니다."
    for e in events(pg, doc):
        assert set(e) <= ALLOWED_LOG_KEYS, e
    assert pg.page_errors == []
    pg.context.close()


def test_t27_k4_k5_k8_real_exact_search_preview_and_query_not_sent(browser, copy_b):
    """K4: 4쪽 구절(공백 변형) 정확 결과 → 이동, 요청 0. K5: 1–5만 준비 상태에서 8쪽 구절 → 미리보기(근사치), /api 0 → 누르면 6–10만 parse 1 → 그 블록. K8: 검색어 비전송·로그 키."""
    b4, b8 = key_block(Q4), key_block(Q8)
    assert (b4["page"], b8["page"]) == (4, 8)
    pg = new_page(browser, 390, "light", "ko")
    reqs = record_requests(pg)
    doc = open_copy(pg, copy_b)
    wait_status(pg, "1–5쪽 준비 완료")
    base = counts(events(pg, doc))

    # K4 정확 검색
    n0 = len(reqs)
    ms4 = do_search(pg, Q4_VARIANT)
    r4 = results(pg)
    exact = [r for r in r4 if r["kind"] == "exact"]
    assert [r["page"] for r in exact] == [4], r4
    assert exact[0]["text"].startswith("정확 · 4쪽 · ")
    assert [r for r in r4 if r["kind"] == "preview"] == []  # 고유 구절: 미준비 쪽 텍스트층에도 없다
    assert live(pg) == "정확 1건 · 미리보기 0건"
    assert pg.locator('[role="status"]').count() == 1
    assert [r["url"] for r in reqs[n0:] if "/api/" in r["url"] and not is_prefetch_body(r["body"])] == []
    pg.screenshot(path=str(SHOTS / "k4-results-light-ko-390.png"))
    pg.locator('[data-testid=search-result][data-kind=exact] [data-testid=search-go]').first.click()
    pg.get_by_test_id("sheet-search").wait_for(state="detached")
    pg.wait_for_function("document.querySelector('[data-testid=live-region]')?.textContent === '4쪽 검색 결과로 이동했습니다.'")
    settle_frames(pg, 4)
    v4 = in_view_below_bar(pg, b4["text"])
    assert v4["found"] and v4["ok"], v4
    assert_user_unchanged(base, counts(events(pg, doc)))  # 검색·이동 동안 parse·segment_request·cache_hit 증가 0
    assert [r["url"] for r in reqs[n0:] if "/api/" in r["url"] and not is_prefetch_body(r["body"])] == []
    MEASURE["k4"] = {"searchMs": ms4, "landing": v4}

    # K5 미리보기: 1–5만 준비된 상태에서 8쪽 구절
    n1 = len(reqs)
    ms8 = do_search(pg, Q8)
    r8 = results(pg)
    assert [(r["kind"], r["page"]) for r in r8] == [("preview", 8)], r8
    assert r8[0]["text"].startswith("미리보기(근사치) · 8쪽 · ")
    assert ns(Q8) in ns(r8[0]["text"])
    assert live(pg) == "정확 0건 · 미리보기 1건"
    during = [r["url"] for r in reqs[n1:] if "/api/" in r["url"] and not is_prefetch_body(r["body"])]
    assert during == [], during  # 텍스트층 읽기는 서버 요청 0
    assert_user_unchanged(base, counts(events(pg, doc)))  # parse 0
    pg.screenshot(path=str(SHOTS / "k5-preview-light-ko-390.png"))
    snap = len(user_events(events(pg, doc)))
    pg.locator('[data-testid=search-result][data-kind=preview] [data-testid=search-go]').first.click()
    pg.wait_for_function("document.querySelector('[data-testid=live-region]')?.textContent === '8쪽 검색 결과로 이동했습니다.'", timeout=SLOW)
    settle_frames(pg, 4)
    ev_all = events(pg, doc)
    new = user_events(ev_all)[snap:]
    assert [e["processedPages"] for e in converted(ev_all, 6, 10)] == [[6, 7, 8, 9, 10]], ev_all  # T54: 누가 요청했든 정확히 한 번
    assert [(e["start"], e["end"]) for e in new if e["event"] in ("parse", "cache_hit")] == [(6, 10)], new
    assert [(e["start"], e["end"]) for e in new if e["event"] == "segment_request"] == [(6, 10)]
    assert not any(e["event"] == "parse" and 11 in e["processedPages"] for e in user_events(events(pg, doc)))
    v8 = in_view_below_bar(pg, b8["text"])
    assert v8["found"] and v8["ok"], v8
    assert pg.get_by_test_id("segment-status").inner_text() == "1–10쪽 준비 완료"
    pg.screenshot(path=str(SHOTS / "k5-landing-light-ko-390.png"))
    MEASURE["k5"] = {"searchMs": ms8, "landing": v8, "note": "searchMs includes PDF.js text-layer read of pages 6–11 (first search reads 6–11 once; memory cache)"}

    # K8: 모든 요청 URL·본문에 검색어 0, 로그 키 허용 14개 안
    assert_query_not_sent(reqs, Q4, Q4_VARIANT, Q8)
    for e in events(pg, doc):
        assert set(e) <= ALLOWED_LOG_KEYS, e
    MEASURE["k8"] = {"requests": len(reqs), "apiRequests": sorted({urllib.parse.urlparse(r["url"]).path for r in reqs if "/api/" in r["url"]})}
    assert pg.page_errors == []
    pg.context.close()


SHEET_LAYOUT_JS = """() => {
    const out = [];
    const de = document.documentElement, W = de.clientWidth;
    if (de.scrollWidth > W) out.push('page scrollWidth ' + de.scrollWidth);
    if (document.body.scrollWidth > W) out.push('body scrollWidth ' + document.body.scrollWidth);
    const sh = document.querySelector('[data-testid=sheet-search]');
    if (sh.scrollWidth > sh.clientWidth + 1) out.push('sheet scrollWidth ' + sh.scrollWidth + '/' + sh.clientWidth);
    const els = [...sh.querySelectorAll('p, label, input, button, li')].filter(e => e.getClientRects().length);
    for (const e of els) {
        const r = e.getBoundingClientRect();
        if (r.right > W + 0.5 || r.left < -0.5) out.push('outside ' + (e.dataset.testid || e.tagName));
        if (e.tagName !== 'INPUT' && e.scrollWidth > e.clientWidth + 1) out.push('clipped ' + (e.dataset.testid || e.tagName));
        if (e.tagName === 'BUTTON' && r.height < 43.99) out.push('button height ' + r.height + ' ' + (e.dataset.testid || ''));
    }
    const leaf = els.filter(e => e.tagName !== 'LI');
    for (let i = 0; i < leaf.length; i++) for (let j = i + 1; j < leaf.length; j++) {
        if (leaf[i].contains(leaf[j]) || leaf[j].contains(leaf[i])) continue;
        const a = leaf[i].getBoundingClientRect(), b = leaf[j].getBoundingClientRect();
        if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1) out.push('overlap ' + (leaf[i].dataset.testid || leaf[i].tagName) + ' / ' + (leaf[j].dataset.testid || leaf[j].tagName));
    }
    const so = document.querySelector('[data-testid=search-open]').getBoundingClientRect();
    if (so.width < 43.99 || so.height < 43.99) out.push('search-open ' + so.width + 'x' + so.height);
    return out;
}"""

BODY_CHECK_JS = """() => {
    const out = [];
    const W = document.documentElement.clientWidth;
    if (document.documentElement.scrollWidth > W) out.push('page scrollWidth ' + document.documentElement.scrollWidth);
    const body = document.querySelector('[data-testid="reader-body"]');
    if (body.scrollWidth - body.clientWidth !== 0) out.push('reader-body overflow');
    const els = [...body.querySelectorAll('p, h3, img, figcaption, button')].filter(e => e.offsetParent !== null);
    const rects = els.map(e => ({ e, r: e.getBoundingClientRect() }));
    for (const { e, r } of rects) {
        if (r.right > W + 0.5 || r.left < -0.5) out.push('outside ' + e.tagName + ' ' + (e.dataset.blockId || e.dataset.testid || ''));
        if (e.scrollWidth > e.clientWidth + 1 && e.tagName !== 'IMG') out.push('clipped ' + e.tagName + ' ' + (e.dataset.blockId || e.dataset.testid || ''));
        if (e.tagName === 'BUTTON' && r.height < 43.99) out.push('button height ' + (e.dataset.testid || ''));
    }
    for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
        const a = rects[i].r, b = rects[j].r;
        if (rects[i].e.contains(rects[j].e) || rects[j].e.contains(rects[i].e)) continue;
        const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (w > 1 && h > 1) out.push('overlap ' + rects[i].e.tagName + (rects[i].e.dataset.blockId || rects[i].e.dataset.testid || '') + ' / ' + rects[j].e.tagName + (rects[j].e.dataset.blockId || rects[j].e.dataset.testid || ''));
    }
    const g = document.querySelector('[data-testid=segment-gap]');
    if (!g) out.push('gap missing');
    else { const r = g.getBoundingClientRect(); if (r.right > W + 0.5 || r.left < -0.5 || g.scrollWidth > g.clientWidth + 1) out.push('gap overflow'); }
    return out;
}"""

SHEET_ITEMS = [
    ("search label", '[data-testid=sheet-search] label', "text"),
    ("search input text", '[data-testid=search-input]', "text"),
    ("search input border", '[data-testid=search-input]', "border"),
    ("search submit (primary)", '[data-testid=search-submit]', "text"),
    ("search submit fill", '[data-testid=search-submit]', "fill"),
    ("search status note", '[data-testid=search-status]', "text"),
    ("exact result", '[data-testid=search-result][data-kind=exact] button', "text"),
    ("preview result", '[data-testid=search-result][data-kind=preview] button', "text"),
    ("result border", '[data-testid=search-result] button', "border"),
]
BODY_ITEMS = [
    ("gap text", '[data-testid=segment-gap] p', "text"),
    ("gap border (dashed)", '[data-testid=segment-gap]', "border"),
    ("gap button", '[data-testid=segment-gap-load]', "text"),
    ("gap button border", '[data-testid=segment-gap-load]', "border"),
    ("search-open icon", '[data-testid=search-open] svg', "icon"),
]


def gap_state(pg, pdf):
    """사본 A를 새로 열어(1–5 cache_hit) 칩 [11](cache_hit)로 빈칸 6–10을 만든다(변환 0)."""
    doc = open_copy(pg, pdf)
    first = pg.get_by_test_id("segment-status").text_content()
    assert first in ("1–5쪽 준비 완료", "Pages 1–5 ready"), first
    open_sheet(pg, "segments")
    pg.locator('[data-testid="segment-chip"][data-start="11"]').click()
    pg.get_by_test_id("segment-gap").wait_for(timeout=SLOW)
    return doc


@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("theme,lang", ENVS)
def test_t27_k9_real_sheet_results_gap_layout_contrast(browser, copy_a, theme, lang, width):
    """K9: 검색 시트·결과·빈칸 가로 넘침 0, 잘림·겹침 0, 버튼 ≥ 44px, 대비, 시트 접근성(role=dialog·ESC·초점 복귀). 변환 0."""
    pg = new_page(browser, width, theme, lang)
    doc = gap_state(pg, copy_a)
    base = counts(events(pg, doc))
    pg.get_by_test_id("segment-gap").scroll_into_view_if_needed()
    settle_frames(pg, 4)
    assert pg.get_by_test_id("segment-gap").locator("p").inner_text() == GAP_TEXT[lang]
    assert pg.get_by_test_id("segment-gap-load").inner_text() == GAP_LOAD[lang]
    assert pg.evaluate(BODY_CHECK_JS) == []
    show_chrome(pg)
    res = pg.evaluate(CONTRAST_JS, [{"name": n, "sel": s, "kind": k} for n, s, k in BODY_ITEMS])
    for r in res:
        assert r.get("pass") is True, r
        CONTRAST[f"{r['name']}|{theme}"] = r
    pg.get_by_test_id("toast").wait_for(state="detached", timeout=10_000)
    pg.screenshot(path=str(SHOTS / f"k9-gap-{theme}-{lang}-{width}.png"))

    # 검색 시트: 정확 + 미리보기가 함께 나오는 흔한 낱말
    word = "정거장"
    do_search(pg, word)
    rs = results(pg)
    kinds = [r["kind"] for r in rs]
    assert "exact" in kinds and "preview" in kinds, kinds
    assert kinds == sorted(kinds, key=lambda k: 0 if k == "exact" else 1)  # 정확 결과가 미리보기보다 앞
    sheet = pg.get_by_test_id("sheet-search")
    assert sheet.get_attribute("role") == "dialog"
    assert sheet.get_attribute("aria-label") == ("본문 검색" if lang == "ko" else "Search text")
    assert pg.get_by_test_id("search-input").get_attribute("type") == "search"
    assert pg.evaluate(SHEET_LAYOUT_JS) == []
    res = pg.evaluate(CONTRAST_JS, [{"name": n, "sel": s, "kind": k} for n, s, k in SHEET_ITEMS])
    for r in res:
        assert r.get("pass") is True, r
        CONTRAST[f"{r['name']}|{theme}"] = r
    pg.screenshot(path=str(SHOTS / f"k9-sheet-{theme}-{lang}-{width}.png"))
    pg.keyboard.press("Escape")
    sheet.wait_for(state="detached")
    assert pg.evaluate("document.activeElement?.dataset.testid") == "search-open"
    assert_user_unchanged(base, counts(events(pg, doc)))  # 검색·화면 확인 동안 변환·요청 0
    MEASURE[f"k9|{theme}|{lang}|{width}"] = {"results": {"exact": kinds.count("exact"), "preview": kinds.count("preview")}}
    assert pg.page_errors == []
    pg.context.close()


@pytest.mark.parametrize("width,theme,lang", [(390, "light", "ko"), (360, "dark", "en")])
def test_t27_k9_real_40_reading_combos_with_gap_no_clip_or_overlap(browser, copy_a, width, theme, lang):
    """K9: 빈칸이 있는 본문에서 글꼴 2 × 크기 5 × 줄 간격 4 = 40조합 가로 넘침·잘림·겹침 0(빈칸 포함). 변환 0."""
    pg = new_page(browser, width, theme, lang)
    doc = gap_state(pg, copy_a)
    base = counts(events(pg, doc))
    open_sheet(pg, "settings")
    n = 0
    for font in ("sans", "serif"):
        pg.get_by_test_id("font-group").locator(f'[data-value="{font}"]').click()
        for px in (16, 18, 20, 22, 24):
            while True:
                cur = int(pg.get_by_test_id("size-value").inner_text().replace("px", ""))
                if cur == px:
                    break
                pg.get_by_test_id("size-larger" if cur < px else "size-smaller").click()
            for v in ("1.4", "1.6", "1.8", "2"):
                pg.get_by_test_id("lh-group").locator(f'[data-value="{v}"]').click()
                settle_frames(pg, 2)
                bad = pg.evaluate(BODY_CHECK_JS)
                assert bad == [], f"{font}/{px}/{v}: {bad[:5]}"
                n += 1
    assert n == 40
    close_sheet(pg)
    assert_user_unchanged(base, counts(events(pg, doc)))
    MEASURE[f"k9-40|{theme}|{lang}|{width}"] = {"combos": n, "problems": 0}
    pg.context.close()


@pytest.mark.parametrize("width", [390, 360])
@pytest.mark.parametrize("lang", ["ko", "en"])
def test_t27_k14_real_search_input_font_16px_no_ios_focus_zoom(browser, copy_a, width, lang):
    """K14 재작업 1: 검색 입력 계산 글자 크기 ≥ 16px(iOS Safari 포커스 확대 방지), viewport 확대 제한 없음,
    입력+검색 버튼이 한 줄에 놓이고 가로 넘침·잘림 0(390·360px). 변환 0."""
    pg = new_page(browser, width, "light", lang)
    doc = open_copy(pg, copy_a)
    base = counts(events(pg, doc))
    open_search(pg)
    inp = pg.get_by_test_id("search-input")
    inp.focus()
    fs = pg.evaluate("parseFloat(getComputedStyle(document.querySelector('[data-testid=search-input]')).fontSize)")
    assert fs >= 16, fs
    vp = pg.evaluate("document.querySelector('meta[name=viewport]')?.content || ''")
    assert "maximum-scale" not in vp and "user-scalable" not in vp, vp
    inp.fill("정거장" if lang == "ko" else "station")
    assert pg.evaluate(SHEET_LAYOUT_JS) == []
    row = pg.evaluate("""() => { const i = document.querySelector('[data-testid=search-input]').getBoundingClientRect(),
        b = document.querySelector('[data-testid=search-submit]').getBoundingClientRect();
        return { iTop: i.top, iRight: i.right, iW: i.width, bTop: b.top, bLeft: b.left, bRight: b.right, W: document.documentElement.clientWidth }; }""")
    assert abs(row["iTop"] - row["bTop"]) < 1 and row["iRight"] <= row["bLeft"] and row["bRight"] <= row["W"], row
    MEASURE[f"k14-input|{lang}|{width}"] = {"fontSize": fs, **row}
    pg.screenshot(path=str(SHOTS / f"k14-input-{lang}-{width}.png"))
    assert_user_unchanged(base, counts(events(pg, doc)))
    assert pg.page_errors == []
    pg.context.close()


SHEET_SCROLL_JS = "(t) => { const e = document.querySelector(`[data-testid=\"${t}\"]`); return { top: e.scrollTop, max: e.scrollHeight - e.clientHeight }; }"


def gesture(pg, cdp, kind, x, y, dy):
    """(x, y)에서 dy만큼 아래(+)/위(-)로 스크롤 입력: wheel은 마우스 휠, touch는 CDP 터치 이벤트로 손가락 끌기(touchStart→touchMove 15회→touchEnd).
    T27 재개 1(DEC-249): `Input.synthesizeScrollGesture`(touch)는 Linux 시스템 Chrome(헤드리스·헤드 모두)에서 문서·시트 어느 쪽도
    스크롤하지 않아(잠금 없는 문서도 scrollY 변화 0, 확인됨) 실제 touchstart/touchmove를 보내는 `Input.dispatchTouchEvent`로 바꿨다.
    touchmove 가드(scrollLock.ts)도 실제 이벤트로 지나간다. 단언은 그대로다."""
    if kind == "wheel":
        pg.mouse.move(x, y)
        pg.mouse.wheel(0, dy)
        settle_frames(pg, 12)
    else:
        # 손가락을 위로 끌면(dy 양수) 내용이 아래로 스크롤된다
        n = 15
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        for i in range(1, n + 1):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y - dy * i / n}]})
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        settle_frames(pg, 12)


def check_sheet_keeps_body(pg, cdp, kind, tid, y0, label):
    """시트 안(끝까지 내리고 더, 다시 맨 위까지 올리고 더)과 백드롭에서 스크롤 입력 → 본문 scrollY 변화 0."""
    box = pg.get_by_test_id(tid).bounding_box()
    x, ys = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    s = pg.evaluate(SHEET_SCROLL_JS, tid)
    steps = max(3, int(s["max"] // 250) + 3)  # 끝에 닿은 뒤에도 2회 이상 더(경계에서 본문으로 넘어가는지)
    for _ in range(steps):
        gesture(pg, cdp, kind, x, ys, 300)
        assert pg.evaluate("window.scrollY") == y0, (label, "down")
    end = pg.evaluate(SHEET_SCROLL_JS, tid)
    assert end["top"] >= end["max"] - 1, (label, end)  # 시트 안 목록은 그대로 끝까지 스크롤된다
    for _ in range(steps):
        gesture(pg, cdp, kind, x, ys, -300)
        assert pg.evaluate("window.scrollY") == y0, (label, "up")
    assert pg.evaluate(SHEET_SCROLL_JS, tid)["top"] == 0, label
    for dy in (300, -300, 300):  # 백드롭(시트 위 빈 영역)
        gesture(pg, cdp, kind, x, max(box["y"] - 60, 20), dy)
        assert pg.evaluate("window.scrollY") == y0, (label, "backdrop", dy)
    return {"sheetMax": s["max"], "steps": steps}


@pytest.mark.parametrize("kind", ["wheel", "touch"])
def test_t27_k14_real_sheet_scroll_does_not_move_body_and_position_kept(browser, copy_a, kind):
    """K14 재작업 2: 읽기 화면 중간에서 검색 시트(결과 목록)·구간 시트를 열고 시트 안·백드롭을 휠/터치로 끝까지 스크롤해도
    본문 scrollY 변화 0, 닫은 뒤 scrollY가 열기 전과 같다. 잠금이 풀린 뒤 같은 입력은 본문을 움직인다(입력이 실제로 스크롤함을 대조). 변환 0."""
    pg = new_page(browser, 390, "light", "ko")
    cdp = pg.context.new_cdp_session(pg)
    doc = open_copy(pg, copy_a)
    base = counts(events(pg, doc))
    pg.evaluate("() => window.scrollTo(0, Math.round((document.documentElement.scrollHeight - innerHeight) / 2))")
    settle_frames(pg, 4)
    y0 = pg.evaluate("window.scrollY")
    assert y0 > 300, y0
    # 검색 시트: 결과가 시트 높이를 넘게(목록 스크롤 가능)
    do_search(pg, "정거장")
    assert pg.evaluate("window.scrollY") == y0
    assert len(results(pg)) >= 8
    assert pg.evaluate("document.documentElement.hasAttribute('data-scroll-lock')")
    assert pg.evaluate("getComputedStyle(document.querySelector('[data-testid=sheet-search]')).overscrollBehaviorY") == "contain"
    assert pg.evaluate(SHEET_SCROLL_JS, "sheet-search")["max"] > 100
    m_search = check_sheet_keeps_body(pg, cdp, kind, "sheet-search", y0, "search")
    close_sheet(pg)
    settle_frames(pg, 4)
    assert pg.evaluate("window.scrollY") == y0
    assert not pg.evaluate("document.documentElement.hasAttribute('data-scroll-lock')")
    # 구간 시트도 같은 확인
    open_sheet(pg, "segments")
    m_seg = check_sheet_keeps_body(pg, cdp, kind, "sheet-segments", y0, "segments")
    close_sheet(pg)
    settle_frames(pg, 4)
    assert pg.evaluate("window.scrollY") == y0
    # 대조: 잠금이 풀린 뒤 같은 입력은 본문을 움직인다
    gesture(pg, cdp, kind, 195, 422, 300)
    assert pg.evaluate("window.scrollY") > y0
    MEASURE[f"k14-sheet-scroll|{kind}"] = {"y0": y0, "search": m_search, "segments": m_seg}
    assert_user_unchanged(base, counts(events(pg, doc)))
    assert pg.page_errors == []
    pg.context.close()
