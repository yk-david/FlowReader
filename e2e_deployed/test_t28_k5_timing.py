"""T28 K5 배포본 시간 기록 (Q-NF-PERF-1: 합격 기준 아님, 기록 존재로 판정. C-08: 환경·상태를 함께 적는다).

한 번 실행에 다음을 잰다(시스템 Chrome 390x844, 운영 주소):
- 깨우기: conftest `awake`의 /api/health 200까지 시간·시도 수(잠들어 있었으면 길다).
- 첫 열기: 사본(새 documentId, 서버 캐시 없음) 파일 선택 → 첫 문단 표시 시간, 그 변환의 로그 elapsedMs.
- 다음 구간: 버튼 → "1–10쪽 준비 완료" 시간, 로그 elapsedMs.
- 되읽기: 같은 파일을 다시 골라(서버 캐시 적중) 파일 선택 → 첫 문단 시간.
상태 이름: 환경 변수 `T28_TIMING_LABEL`(예: after-wake·warm)이 있으면 그 값, 없으면 깨우기 시간이 3초 이상이면 after-wake, 아니면 warm.
"깨운 직후"를 재려면 30분 넘게 아무 요청도 보내지 않아 서비스가 잠든 뒤(docs/DEPLOY.md 운영 메모) 이 파일을 가장 먼저 실행한다.
증거: docs/evidence/T28/deployed/timing.json (실행마다 키 추가). 사용량 화면의 누적 비용은 사용자가 따로 알려 준다(K5).
실행: `backend/.venv/bin/python -m pytest e2e_deployed/test_t28_k5_timing.py -rA`
"""

import os
import time
from datetime import datetime, timezone

import pytest
from playwright.sync_api import sync_playwright

from conftest import RESULTS
from t28_lib import events, login_context, merge_evidence, new_page, open_pdf, parses, show_chrome, unique_copy, wait_status

AFTER_WAKE_S = 3.0  # 깨우기 시간이 이보다 길면 "잠들어 있었음"으로 이름 붙인다(기록용 구분, 합격 기준 아님)


@pytest.fixture(scope="module")
def browser(awake):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        yield b
        b.close()


def test_t28_k5_q_nf_perf_1_real_first_open_next_and_reread_times(browser, base_url, password, awake, tmp_path):
    wake_s, attempts = RESULTS.get("wake_seconds"), RESULTS.get("wake_attempts")
    label = os.environ.get("T28_TIMING_LABEL") or ("after-wake" if (wake_s or 0) >= AFTER_WAKE_S or (attempts or 1) > 1 else "warm")
    ctx = login_context(browser, base_url, password, 390)
    pg = new_page(ctx, base_url)
    copy = unique_copy(tmp_path, "k5")
    doc, first_s = open_pdf(pg, copy)
    wait_status(pg, "1–5쪽 준비 완료")
    first_parse = parses(events(pg, base_url, doc))
    ev = events(pg, base_url, doc)
    p1 = [e for e in ev if e["event"] == "parse"]
    assert [(e["start"], e["end"]) for e in p1] == [(1, 5)], first_parse
    show_chrome(pg)
    t0 = time.perf_counter()
    pg.get_by_test_id("next-segment").click()
    wait_status(pg, "1–10쪽 준비 완료")
    next_s = round(time.perf_counter() - t0, 2)
    ev = events(pg, base_url, doc)
    p2 = [e for e in ev if e["event"] == "parse" and (e["start"], e["end"]) == (6, 10)]
    assert len(p2) == 1
    show_chrome(pg)
    pg.get_by_test_id("reader-back").click()
    pg.get_by_test_id("screen-open").wait_for()
    snap = len(ev)
    doc2, reread_s = open_pdf(pg, copy)
    wait_status(pg, "1–5쪽 준비 완료")
    assert doc2 == doc
    new = events(pg, base_url, doc)[snap:]
    assert [e["event"] for e in new if e["event"] in ("parse", "cache_hit")] == ["cache_hit"], new  # 되읽기 = 서버 캐시 적중, 변환 0
    rec = {
        "label": label, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "wakeSeconds": wake_s, "wakeAttempts": attempts,
        "fileSelectToFirstParagraphS": first_s, "firstParseElapsedMs": p1[0]["elapsedMs"],
        "nextSegmentS": next_s, "nextParseElapsedMs": p2[0]["elapsedMs"], "rereadFileSelectToFirstParagraphS": reread_s,
        "env": "운영 Railway(Hobby, Singapore), 이 Mac 시스템 Chrome 390x844, 샘플 11쪽 사본(빈 서버 캐시), 다른 테스트 동시 실행 없음",
    }
    merge_evidence("timing.json", f"{rec['at']}-{label}", rec)
    RESULTS["t28_k5_timing"] = rec
    assert pg.page_errors == []
    ctx.close()
