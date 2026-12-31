"""scripts/prefetch_stats.py 단위 테스트 (Q-R3-PREFETCH-1·2, T54 C5, 합성 로그 = M).

실행: backend/.venv/bin/python -m pytest scripts/test_prefetch_stats.py -q
실제 앱이 남긴 로그로 세는 확인은 backend/tests/test_prefetch.py에 있다.
"""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("prefetch_stats", ROOT / "scripts" / "prefetch_stats.py")
ps = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ps)


def log(*rows, doc="a" * 16):
    """(이벤트, 시작 쪽, source, 초[, code]) 목록을 로그 줄로 바꾼다. source가 None이면 키를 쓰지 않는다(옛 줄)."""
    out = []
    for event, start, source, second, *code in rows:
        e = {"ts": f"2026-12-28T00:{second // 60:02d}:{second % 60:02d}.250Z", "event": event, "documentId": doc}
        e |= {"totalPages": 16} if event == "open" else {"start": start, "end": start + 4}
        if code:
            e["code"] = code[0]
        if source:
            e["source"] = source
        out.append(e)
    return out


FIRST = [("open", 0, None, 0), ("segment_request", 1, "user", 1), ("parse", 1, "user", 5)]
READY_6 = [("segment_request", 6, "prefetch", 20), ("parse", 6, "prefetch", 24)]


def test_q_r3_prefetch_2_mock_opened_ratio_counts_windows_not_requests():
    s = ps.stats(log(*FIRST, *READY_6,
                     ("segment_request", 6, "user", 60), ("cache_hit", 6, "user", 60),
                     ("segment_request", 6, "user", 70), ("cache_hit", 6, "user", 70),  # 되읽기는 더 세지 않는다
                     ("segment_request", 11, "prefetch", 80), ("parse", 11, "prefetch", 83)))
    assert (s["prefetchedWindows"], s["openedWindows"], s["openedRatio"]) == (2, 1, 0.5)
    assert s["nextWindows"] == [{"documentId": "a" * 16, "start": 6, "prepared": True, "serverMs": 0}]
    assert s["preparedRatio"] == 1.0 and s["uploads"] == 1 and s["converts"] == {"user": 1, "prefetch": 2}


def test_q_r3_prefetch_2_mock_not_ready_when_the_user_asks_first_or_during_conversion():
    s = ps.stats(log(*FIRST,
                     ("segment_request", 6, "prefetch", 20), ("segment_request", 6, "user", 22),
                     ("parse", 6, "prefetch", 25), ("cache_hit", 6, "user", 25),  # 변환 중 합쳐짐: 열었지만 준비되기 전
                     ("segment_request", 11, "user", 40), ("parse", 11, "user", 44)))
    assert (s["prefetchedWindows"], s["openedWindows"], s["openedRatio"]) == (1, 1, 1.0)
    assert [(r["start"], r["prepared"], r["serverMs"]) for r in s["nextWindows"]] == [(6, False, 3000), (11, False, 4000)]
    assert s["preparedRatio"] == 0.0


def test_q_r3_prefetch_2_mock_skips_failures_jumps_and_old_lines():
    s = ps.stats(log(("open", 0, None, 0), ("segment_request", 1, None, 1), ("parse", 1, None, 5),  # source 없는 옛 줄 = user
                     ("segment_request", 6, "prefetch", 9), ("prefetch_skipped", 6, "prefetch", 9, "busy"),
                     ("segment_request", 6, "prefetch", 15), ("parse_failed", 6, "prefetch", 16, "parse_failed"),
                     ("segment_request", 16, "user", 20), ("parse", 16, "user", 21),  # 앞 창을 열지 않은 건너뛰기는 "다음 구간"이 아니다
                     ("segment_request", 6, "user", 30), ("parse_failed", 6, "user", 31, "parse_failed")))
    assert (s["prefetchedWindows"], s["openedWindows"], s["openedRatio"]) == (0, 0, None)
    assert s["prefetchFailed"] == 1 and s["prefetchSkipped"] == {"busy": 1}
    assert s["converts"] == {"user": 3, "prefetch": 1}
    assert s["nextWindows"] == [{"documentId": "a" * 16, "start": 6, "prepared": False, "serverMs": None}]
    empty = ps.stats([])
    assert empty["openedRatio"] is None and empty["preparedRatio"] is None and empty["nextWindows"] == []


def test_q_r3_prefetch_2_mock_not_cached_reread_is_not_a_next_window_request():
    """이미 화면에 있는 구간의 되읽기(T40, DEC-452)는 준비율 분모에도 첫 요청 시각에도 들지 않는다."""
    reread = ("segment_request", 6, "user", 20, "not_cached")
    s = ps.stats(log(*FIRST, reread))
    assert s["nextWindows"] == [] and s["preparedRatio"] is None and s["converts"] == {"user": 1, "prefetch": 0}
    s = ps.stats(log(*FIRST, reread, ("segment_request", 6, "user", 60), ("parse", 6, "user", 64)))
    assert [(r["start"], r["prepared"], r["serverMs"]) for r in s["nextWindows"]] == [(6, False, 4000)]
    s = ps.stats(log(*FIRST, reread, *READY_6, ("segment_request", 6, "user", 60), ("cache_hit", 6, "user", 60)))
    assert s["preparedRatio"] == 1.0 and s["openedRatio"] == 1.0


def test_q_r3_prefetch_2_mock_documents_are_counted_apart():
    a = log(*FIRST, *READY_6)
    b = log(*FIRST, ("segment_request", 6, "user", 30), ("parse", 6, "user", 33), doc="b" * 16)
    s = ps.stats(a + b)
    assert (s["prefetchedWindows"], s["openedWindows"]) == (1, 0)  # b에서 연 6쪽은 a의 미리 준비와 상관없다
    assert [(r["documentId"][0], r["prepared"]) for r in s["nextWindows"]] == [("b", False)]


def test_q_r3_prefetch_2_mock_cli_reads_both_formats_and_rejects_broken_files(tmp_path, capsys):
    rows = log(*FIRST, *READY_6, ("cache_hit", 6, "user", 60))
    jsonl, api, single = tmp_path / "convert.log.jsonl", tmp_path / "log.json", tmp_path / "one.jsonl"
    jsonl.write_text("".join(json.dumps(e) + "\n" for e in rows), encoding="utf-8")
    api.write_text(json.dumps({"events": rows}), encoding="utf-8")
    single.write_text(json.dumps(rows[0]) + "\n", encoding="utf-8")
    results = []
    for f in (jsonl, api):
        assert ps.main([str(f)]) == 0
        results.append(json.loads(capsys.readouterr().out))
    assert results[0] == results[1] == ps.stats(rows)
    assert ps.main([str(single)]) == 0 and json.loads(capsys.readouterr().out)["uploads"] == 1
    broken = tmp_path / "broken.jsonl"
    broken.write_text('{"event": "parse"', encoding="utf-8")
    assert ps.main([str(broken)]) == 2 and ps.main([str(tmp_path / "missing")]) == 2 and ps.main([]) == 2


@pytest.mark.parametrize("name", ["openai", "httpx", "requests", "urllib"])
def test_q_r3_prefetch_2_static_no_network(name):
    assert name not in (ROOT / "scripts" / "prefetch_stats.py").read_text(encoding="utf-8")
