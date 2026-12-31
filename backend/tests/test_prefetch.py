"""T54 다음 한 구간 서버 미리 준비 테스트(Q-R3-PREFETCH-1·2, docs/tasks/T54.md C3~C5·C8·C10·C14의 U 몫, DEC-385·431).

이름의 mock = 가짜 파서(인수 증거 아님). real = 실제 샘플 PDF + 실제 Docling(세션 공유 파서 출력, conftest.RealParseMemo).
"기다리지 않는다"는 시간을 재지 않고 다른 변환을 붙잡아 둔 채로 응답이 오는지로 확인한다.
"""

import importlib.util
import json
import secrets
import tempfile
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import documents, retention, segments
from app.main import app
from app.parser.base import NoTextLayer, ParsedSegment, ParseFailed

from test_segments import (
    ALLOWED_EVENTS, ALLOWED_LOG_KEYS, KEY, TOP_KEYS, assert_error, assert_matches_answer_key, events, not_cached, of, reread, seg,
)

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
WAIT_S = 10
LIMIT = 1800.0
SOURCED = {"segment_request", "parse", "cache_hit", "parse_failed", "prefetch_skipped"}


class GateParser:
    """쪽마다 문단 하나를 돌려준다. `hold(start)`로 그 창의 변환을 붙잡고, `errors`에 넣은 예외를 앞에서부터 던진다."""

    def __init__(self):
        self.calls = []
        self.errors = []
        self.active = self.max_active = 0
        self._gates = {}
        self._lock = threading.Lock()

    def hold(self, start):
        entered, release = threading.Event(), threading.Event()
        self._gates[start] = (entered, release)
        return entered, release

    def release_all(self):
        for _, release in self._gates.values():
            release.set()

    def parse(self, source_pdf_path, start, end):
        with self._lock:
            self.calls.append((start, end))
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            if start in self._gates:
                entered, release = self._gates[start]
                entered.set()
                assert release.wait(WAIT_S)
            if self.errors:
                raise self.errors.pop(0)
            pages = list(range(start, end + 1))
            blocks = [{"page": p, "kind": "paragraph", "bbox": [0.1, 0.1, 0.9, 0.2], "text": f"본문 {p}"} for p in pages]
            return ParsedSegment(blocks=blocks, input_pages=len(pages), processed_pages=pages)
        finally:
            with self._lock:
                self.active -= 1


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture
def env(tmp_path, monkeypatch):
    for name in ("FLOWREADER_PASSWORD", "FLOWREADER_RETENTION_SECONDS", segments.PREFETCH_ENV):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FLOWREADER_SWEEP_SECONDS", "3600")  # 청소는 sweep()을 직접 부른다
    base = tmp_path / "tmp"
    base.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(base))


@pytest.fixture
def client(env):
    with TestClient(app) as c:
        c.session_dir = documents._session_dir
        yield c


@pytest.fixture
def parser(monkeypatch):
    p = GateParser()
    monkeypatch.setattr(segments, "get_adapter", lambda: p)
    yield p
    p.release_all()


def upload(client, tag=""):
    data = SAMPLE.read_bytes() + (f"\n% {tag}\n".encode() if tag else b"")
    r = client.post("/api/documents", files={"file": ("a.pdf", data, "application/pdf")})
    assert r.status_code == 201, r.text
    return r.json()["documentId"]


def pre(client, doc, start, end):
    return client.post(f"/api/documents/{doc}/segments", json={"startPage": start, "endPage": end, "purpose": "prefetch"})


def done(doc, start, end, hit):
    return {"documentId": doc, "startPage": start, "endPage": end, "status": "done", "cacheHit": hit}


def skipped(doc, start, end, reason):
    return {"documentId": doc, "startPage": start, "endPage": end, "status": "skipped", "reason": reason}


def assert_body(r, body):
    assert r.status_code == 200, r.text
    assert r.json() == body


def rows(evs, *names):
    return [(e["event"], e["source"], e["start"], e["end"]) for e in evs if e["event"] in (names or SOURCED)]


class Call(threading.Thread):
    """요청 하나를 다른 스레드에서 보낸다."""

    def __init__(self, fn):
        super().__init__(daemon=True)
        self._fn, self._r = fn, None
        self.start()

    def run(self):
        self._r = self._fn()

    def result(self):
        self.join(WAIT_S)
        assert not self.is_alive()
        return self._r


# ---------- 기본 흐름과 서버 제한 (C3) ----------

def test_q_r3_prefetch_1_mock_prefetch_then_user_opens_from_cache(client, parser):
    d = upload(client)
    assert seg(client, d, 1, 5).status_code == 200
    assert_body(pre(client, d, 6, 10), done(d, 6, 10, False))
    assert_body(pre(client, d, 6, 10), done(d, 6, 10, True))
    r = seg(client, d, 6, 10).json()
    assert set(r) == TOP_KEYS and r["cacheHit"] is True and [b["page"] for b in r["blocks"]] == [6, 7, 8, 9, 10]
    assert parser.calls == [(1, 5), (6, 10)]
    evs = events(client, d)
    assert rows(evs) == [
        ("segment_request", "user", 1, 5), ("parse", "user", 1, 5),
        ("segment_request", "prefetch", 6, 10), ("parse", "prefetch", 6, 10),
        ("segment_request", "prefetch", 6, 10), ("cache_hit", "prefetch", 6, 10),
        ("segment_request", "user", 6, 10), ("cache_hit", "user", 6, 10),
    ]
    assert of(evs, "parse")[1]["processedPages"] == [6, 7, 8, 9, 10]


BAD_WINDOWS = [
    (1, 5),  # 첫 창
    (6, 9), (7, 10), (7, 11), (6, 11), (6, 15), (5, 9), (6, 6),  # 5쪽 창이 아님
    (11, 15), (11, 12),  # 마지막 창은 11쪽 하나다. 사용자 경로와 달리 잘라 주지 않는다
    (16, 20), (0, 4), (-4, 0), (10, 6),
]


@pytest.mark.parametrize("start, end", BAD_WINDOWS)
def test_q_r3_prefetch_1_mock_only_exact_later_windows(client, parser, start, end):
    d = upload(client)
    seg(client, d, 1, 5), seg(client, d, 6, 10)
    assert_error(pre(client, d, start, end), 400, "range_invalid")
    assert parser.calls == [(1, 5), (6, 10)]
    assert rows(events(client, d))[-1] == ("segment_request", "prefetch", start, end)


def test_q_r3_prefetch_1_mock_needs_the_previous_window_opened_by_the_user(client, parser):
    d = upload(client)
    assert_body(pre(client, d, 6, 10), skipped(d, 6, 10, "not_adjacent"))  # 아직 아무 창도 열지 않음
    parser.errors.append(ParseFailed())
    assert seg(client, d, 1, 5).status_code == 500
    assert_body(pre(client, d, 6, 10), skipped(d, 6, 10, "not_adjacent"))  # 실패는 연 것이 아님
    assert seg(client, d, 1, 5).status_code == 200
    assert_body(pre(client, d, 11, 11), skipped(d, 11, 11, "not_adjacent"))  # 한 창을 건너뜀
    assert_body(pre(client, d, 6, 10), done(d, 6, 10, False))
    for _ in range(3):  # 미리 준비된 창은 다시 요청해 적중해도 디딤돌이 아니다
        assert_body(pre(client, d, 11, 11), skipped(d, 11, 11, "not_adjacent"))
        assert_body(pre(client, d, 6, 10), done(d, 6, 10, True))
    assert parser.calls == [(1, 5), (1, 5), (6, 10)]
    assert seg(client, d, 6, 10).json()["cacheHit"] is True  # 사용자가 열면 그 뒤 창이 열린다
    assert_body(pre(client, d, 11, 11), done(d, 11, 11, False))
    assert parser.calls[3:] == [(11, 11)]


def test_q_r3_prefetch_1_mock_a_cached_window_is_still_not_adjacent(client, parser):
    d = upload(client)
    assert seg(client, d, 11, 11).status_code == 200  # 사용자가 건너뛰어 연 창
    assert_body(pre(client, d, 11, 11), skipped(d, 11, 11, "not_adjacent"))  # 앞 창 확인이 캐시 확인보다 먼저다


def test_q_r3_prefetch_1_mock_documents_and_wider_requests_do_not_open_the_next_window(client, parser):
    a, b = upload(client), upload(client, "b")
    assert seg(client, a, 1, 5).status_code == 200
    assert_body(pre(client, b, 6, 10), skipped(b, 6, 10, "not_adjacent"))
    assert seg(client, b, 1, 4).status_code == 200 and seg(client, b, 1, 10).status_code == 200
    assert_body(pre(client, b, 6, 10), skipped(b, 6, 10, "not_adjacent"))  # 앞 창과 정확히 같은 범위만 센다


@pytest.mark.parametrize("value, off", [("0", True), (" 0 ", True), ("1", False), ("", False), ("false", False)])
def test_q_r3_prefetch_1_mock_switch_off_only_with_zero(client, parser, monkeypatch, value, off):
    d = upload(client)
    seg(client, d, 1, 5)
    monkeypatch.setenv(segments.PREFETCH_ENV, value)
    r = pre(client, d, 6, 10)
    assert_body(r, skipped(d, 6, 10, "disabled") if off else done(d, 6, 10, False))
    if off:
        assert_body(pre(client, d, 1, 3), skipped(d, 1, 3, "disabled"))  # 범위 확인보다 먼저다
        assert seg(client, d, 6, 10).json()["cacheHit"] is False  # 사용자 요청은 그대로 변환한다
    assert parser.calls == [(1, 5), (6, 10)]


def test_q_r3_prefetch_1_mock_unknown_document_bad_body_and_missing_login(env, parser, monkeypatch):
    with TestClient(app) as c:
        for doc in ("0123456789abcdef", "ZZZ"):
            assert_error(pre(c, doc, 6, 10), 404, "document_not_found")
        d = upload(c)
        for body in ({"purpose": "prefetch"}, {"startPage": "6", "endPage": 10, "purpose": "prefetch"}):
            assert_error(c.post(f"/api/documents/{d}/segments", json=body), 400, "range_invalid")
        monkeypatch.setenv("FLOWREADER_PASSWORD", "pw-" + secrets.token_hex(8))
        assert_error(pre(c, d, 6, 10), 401, "auth_required")
    assert parser.calls == []


# ---------- 사용자 우선과 합치기 (C4) ----------

def test_q_r3_prefetch_1_mock_user_joins_the_window_being_prefetched(client, parser):
    d = upload(client)
    seg(client, d, 1, 5)
    entered, release = parser.hold(6)
    prefetch = Call(lambda: pre(client, d, 6, 10))
    assert entered.wait(WAIT_S)
    user = Call(lambda: seg(client, d, 6, 10))
    user.join(0.3)
    assert user.is_alive()  # 새로 변환하지 않고 같은 변환을 기다린다
    release.set()
    r = user.result()
    assert_body(prefetch.result(), done(d, 6, 10, False))
    assert r.status_code == 200 and r.json()["cacheHit"] is True and len(r.json()["blocks"]) == 5
    assert parser.calls == [(1, 5), (6, 10)]
    new = rows(events(client, d))[2:]
    assert sorted(new[:2]) == [("segment_request", "prefetch", 6, 10), ("segment_request", "user", 6, 10)]
    assert new[2:] == [("parse", "prefetch", 6, 10), ("cache_hit", "user", 6, 10)]
    assert_body(pre(client, d, 11, 11), done(d, 11, 11, False))  # 합쳐진 요청도 사용자가 연 것이다


@pytest.mark.parametrize("busy_window", [(6, 10), (11, 11)])
def test_q_r3_prefetch_1_mock_prefetch_never_waits_for_a_user_conversion(client, parser, busy_window):
    d = upload(client)
    seg(client, d, 1, 5)
    entered, release = parser.hold(busy_window[0])
    user = Call(lambda: seg(client, d, *busy_window))
    assert entered.wait(WAIT_S)
    r = Call(lambda: pre(client, d, 6, 10)).result()  # 사용자 변환이 아직 붙잡혀 있는데 응답이 온다
    assert user.is_alive() and not release.is_set()
    assert_body(r, skipped(d, 6, 10, "busy"))
    release.set()
    assert user.result().json()["cacheHit"] is False
    assert parser.calls == [(1, 5), busy_window]
    assert of(events(client, d), "prefetch_skipped")[0]["code"] == "busy"


def test_q_r3_prefetch_1_mock_only_one_conversion_across_documents(client, parser):
    a, b = upload(client), upload(client, "b")
    seg(client, a, 1, 5), seg(client, b, 1, 5)
    entered, release = parser.hold(6)
    first = Call(lambda: pre(client, a, 6, 10))
    assert entered.wait(WAIT_S)
    assert_body(Call(lambda: pre(client, a, 6, 10)).result(), skipped(a, 6, 10, "busy"))
    assert_body(Call(lambda: pre(client, b, 6, 10)).result(), skipped(b, 6, 10, "busy"))
    assert first.is_alive()
    release.set()
    assert_body(first.result(), done(a, 6, 10, False))
    assert_body(pre(client, b, 6, 10), done(b, 6, 10, False))  # 비면 다시 받는다
    assert parser.max_active == 1


def test_q_r3_prefetch_1_mock_busy_while_a_user_request_is_registered_but_not_converting_yet(client, parser):
    """사용자 요청이 등록되고 변환 락을 잡기 직전의 순간. 락이 비어 있어도 미리 준비가 앞지르지 않는다."""
    d = upload(client)
    seg(client, d, 1, 5)
    other = ("b" * 16, "v", 1, 5)
    segments._inflight[other] = segments._Flight()
    assert_body(pre(client, d, 6, 10), skipped(d, 6, 10, "busy"))
    del segments._inflight[other]
    assert_body(pre(client, d, 6, 10), done(d, 6, 10, False))


def test_q_r3_prefetch_1_mock_user_asks_for_another_window_while_prefetching(client, parser):
    d = upload(client)
    seg(client, d, 1, 5)
    entered, release = parser.hold(6)
    prefetch = Call(lambda: pre(client, d, 6, 10))
    assert entered.wait(WAIT_S)
    user = Call(lambda: seg(client, d, 11, 11))
    user.join(0.3)
    assert user.is_alive() and parser.calls == [(1, 5), (6, 10)]  # 진행 중인 변환은 끊지 않는다
    release.set()
    assert prefetch.result().json()["status"] == "done"
    assert user.result().json()["cacheHit"] is False
    assert parser.calls == [(1, 5), (6, 10), (11, 11)] and parser.max_active == 1


def test_q_r3_prefetch_1_mock_simultaneous_user_and_prefetch_convert_once(client, parser):
    """시작 순서를 정하지 않고 30번. 어느 쪽이 먼저든 변환은 한 번이고 사용자 요청은 늘 성공한다."""
    for i in range(30):
        d = upload(client, f"race {i}")
        seg(client, d, 1, 5)
        n, barrier = len(parser.calls), threading.Barrier(3)

        def go(fn):
            barrier.wait(WAIT_S)
            return fn(client, d, 6, 10)

        calls = [Call(lambda fn=fn: go(fn)) for fn in (seg, pre, pre)]
        user, *prefetches = [c.result() for c in calls]
        assert user.status_code == 200 and user.json()["status"] == "done", i
        assert all(p.json()["status"] == "done" or p.json()["reason"] == "busy" for p in prefetches), i
        assert parser.calls[n:] == [(6, 10)], i
    assert parser.max_active == 1 and segments._inflight == {} and not segments._parse_lock.locked()


@pytest.mark.parametrize("error, status, code", [
    (ParseFailed("C:\\secret"), 500, "parse_failed"), (NoTextLayer(), 422, "no_text_layer"), (RuntimeError("secret"), 500, "parse_failed"),
])
def test_q_r3_prefetch_1_mock_failure_is_not_cached_and_matches_the_user_failure(client, parser, error, status, code):
    d = upload(client)
    seg(client, d, 1, 5)
    parser.errors = [error, error]
    r, u = pre(client, d, 6, 10), seg(client, d, 6, 10)
    assert r.status_code == u.status_code == status and "secret" not in r.text
    user_body = {k: v for k, v in u.json().items() if k not in ("blocks", "noTextPages")}
    assert r.json() == user_body and r.json()["status"] == "failed" and r.json()["error"]["code"] == code
    failed = of(events(client, d), "parse_failed")
    assert [(e["code"], e["source"]) for e in failed] == [(code, "prefetch"), (code, "user")]
    assert_body(pre(client, d, 6, 10), done(d, 6, 10, False))  # 락이 풀렸고 실패가 캐시되지 않았다


def test_q_r3_prefetch_1_mock_joined_user_gets_the_same_failure_then_retry_converts(client, parser):
    d = upload(client)
    seg(client, d, 1, 5)
    entered, release = parser.hold(6)
    parser.errors = [ParseFailed()]
    prefetch = Call(lambda: pre(client, d, 6, 10))
    assert entered.wait(WAIT_S)
    user = Call(lambda: seg(client, d, 6, 10))
    user.join(0.3)
    release.set()
    assert prefetch.result().status_code == 500
    assert user.result().status_code == 500 and user.result().json()["error"]["code"] == "parse_failed"
    assert rows(events(client, d), "parse_failed") == [("parse_failed", "prefetch", 6, 10)]
    assert seg(client, d, 6, 10).json()["cacheHit"] is False


# ---------- 결과만 확인하는 되읽기 (T40 C16, DEC-451·452) ----------

@pytest.mark.parametrize("source", ["user", "prefetch"])
def test_q_fr003_3_mock_cached_only_never_waits_for_a_running_conversion(client, parser, source):
    """6–10쪽 변환을 붙잡아 둔 채 같은 구간·다른 구간·다른 문서를 확인한다."""
    a, b = upload(client), upload(client, "b")
    seg(client, a, 1, 5), seg(client, b, 1, 5)
    entered, release = parser.hold(6)
    owner = Call(lambda: (seg if source == "user" else pre)(client, a, 6, 10))
    assert entered.wait(WAIT_S)
    waiter = Call(lambda: seg(client, a, 6, 10))  # 같은 변환을 기다리는 사용자 요청
    waiter.join(0.3)
    inflight = dict(segments._inflight)

    def ask(doc, start, end):
        return Call(lambda: reread(client, doc, start, end)).result()

    for doc, start, end in ((a, 6, 10), (a, 11, 11), (b, 6, 10)):
        assert_body(ask(doc, start, end), not_cached(doc, start, end))
    for doc in (a, b):
        r = ask(doc, 1, 5)
        assert r.status_code == 200 and r.json()["cacheHit"] is True and len(r.json()["blocks"]) == 5
    assert owner.is_alive() and waiter.is_alive() and not release.is_set()
    assert segments._inflight == inflight and len(inflight) == 1
    release.set()
    done_body, joined = owner.result(), waiter.result()
    assert done_body.status_code == joined.status_code == 200
    assert done_body.json()["status"] == "done" and done_body.json()["cacheHit"] is False
    assert joined.json()["cacheHit"] is True and len(joined.json()["blocks"]) == 5
    assert parser.calls == [(1, 5), (1, 5), (6, 10)] and parser.max_active == 1
    evs = events(client, a)
    assert rows(evs, "parse") == [("parse", "user", 1, 5), ("parse", source, 6, 10)]
    assert [(e["start"], e["source"]) for e in of(evs, "segment_request") if e.get("code") == "not_cached"] == [(6, "user"), (11, "user")]
    assert ask(a, 6, 10).json()["blocks"] == joined.json()["blocks"]


def test_q_r3_prefetch_1_mock_only_a_served_reread_opens_the_next_window(client, parser):
    d = upload(client)
    assert_body(reread(client, d, 1, 5), not_cached(d, 1, 5))
    assert_body(pre(client, d, 6, 10), skipped(d, 6, 10, "not_adjacent"))
    assert seg(client, d, 1, 5).status_code == 200
    assert_body(pre(client, d, 6, 10), done(d, 6, 10, False))
    assert_body(pre(client, d, 11, 11), skipped(d, 11, 11, "not_adjacent"))
    assert reread(client, d, 6, 10).json()["cacheHit"] is True  # 결과를 내줬으므로 사용자가 연 창이다
    assert_body(pre(client, d, 11, 11), done(d, 11, 11, False))
    assert parser.calls == [(1, 5), (6, 10), (11, 11)]


def test_q_r3_prefetch_2_mock_stats_ignore_not_cached_in_a_real_log(client, parser):
    d = upload(client)
    seg(client, d, 1, 5), reread(client, d, 6, 10)
    stats = load(ROOT / "scripts" / "prefetch_stats.py").stats
    s = stats(assert_log_contract(client, d, ["본문"]))
    assert s["nextWindows"] == [] and s["preparedRatio"] is None and s["converts"] == {"user": 1, "prefetch": 0}
    pre(client, d, 6, 10), seg(client, d, 6, 10)
    s = stats(assert_log_contract(client, d, ["본문"]))
    assert [(r["start"], r["prepared"]) for r in s["nextWindows"]] == [(6, True)] and s["preparedRatio"] == 1.0


# ---------- 로그 (C5) ----------

def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def assert_log_contract(client, doc, secrets_=()):
    """이벤트 6종·키 14개 밖 0, `open`을 뺀 모든 줄에 source, 본문·파일 이름·경로 0."""
    text = (client.session_dir / doc / "convert.log.jsonl").read_text(encoding="utf-8")
    evs = [json.loads(line) for line in text.splitlines()]
    for e in evs:
        assert e["event"] in ALLOWED_EVENTS and set(e) <= ALLOWED_LOG_KEYS, e
        assert e.get("source") in (("user", "prefetch") if e["event"] in SOURCED else (None,)), e
    for word in ("a.pdf", "source.pdf", ".pdf", str(client.session_dir), "flowreader-", *secrets_):
        assert word not in text, word
    return evs


def test_q_r3_prefetch_1_mock_log_has_source_on_every_event_kind(client, parser, monkeypatch):
    assert len(ALLOWED_EVENTS) == 6 and len(ALLOWED_LOG_KEYS) == 14
    d = upload(client)
    pre(client, d, 6, 10)  # not_adjacent
    seg(client, d, 1, 5), seg(client, d, 1, 5)
    parser.errors = [ParseFailed("본문 비밀"), ParseFailed("본문 비밀")]
    pre(client, d, 6, 10), seg(client, d, 6, 10)
    pre(client, d, 6, 10), pre(client, d, 6, 10), seg(client, d, 6, 10)
    monkeypatch.setenv(segments.PREFETCH_ENV, "0")
    pre(client, d, 11, 11)
    evs = assert_log_contract(client, d, ["본문"])
    kinds = {(e["event"], e.get("source")) for e in evs}
    both = {(name, s) for name in SOURCED - {"prefetch_skipped"} for s in ("user", "prefetch")}
    assert kinds == both | {("open", None), ("prefetch_skipped", "prefetch")}
    skips = of(evs, "prefetch_skipped")
    assert [e["code"] for e in skips] == ["not_adjacent", "disabled"]
    assert all(set(e) == {"ts", "event", "documentId", "start", "end", "code", "source"} for e in skips)
    s = load(ROOT / "scripts" / "prefetch_stats.py").stats(evs)  # 실제 앱이 남긴 로그로 센다
    assert (s["prefetchedWindows"], s["openedWindows"], s["openedRatio"]) == (1, 1, 1.0)
    assert s["prefetchFailed"] == 1 and s["prefetchSkipped"] == {"disabled": 1, "not_adjacent": 1}
    assert s["converts"] == {"user": 2, "prefetch": 2}


def test_q_r3_prefetch_2_mock_collect_tool_reads_each_log_once(env, parser, monkeypatch, tmp_path, capsys):
    """배포본 수집 도구를 로컬 앱에 대고 돌린다. 요청은 로그인 1회와 문서마다 로그 조회 1회뿐이다."""
    tool = load(ROOT / "e2e_deployed" / "t54_collect_log.py")
    password = "pw-" + secrets.token_hex(8)
    monkeypatch.setenv("FLOWREADER_PASSWORD", password)
    copy, never = tmp_path / "private name.pdf", tmp_path / "never.pdf"
    copy.write_bytes(SAMPLE.read_bytes())
    never.write_bytes(SAMPLE.read_bytes() + b"\n% never uploaded\n")
    out = tmp_path / "out"
    with TestClient(app) as c:
        assert c.post("/api/session", json={"password": password}).status_code == 204
        d = upload(c)
        seg(c, d, 1, 5), pre(c, d, 6, 10), seg(c, d, 6, 10)
        c.cookies.clear()
        sent = []
        c.event_hooks["request"].append(lambda r: sent.append((r.method, r.url.path)))
        assert tool.collect(c, password, [copy, copy], out) is True
        assert sent == [("POST", "/api/session"), ("GET", f"/api/documents/{d}/log")]
        assert tool.collect(c, password, [never], out) is False
        assert tool.collect(c, "wrong", [copy], out) is False
    assert [p.name for p in out.iterdir()] == [f"{d}-log.json"]
    text = (out / f"{d}-log.json").read_text(encoding="utf-8")
    record = json.loads(text)
    assert record["documentId"] == d and len(record["events"]) == 7
    assert record["stats"]["openedRatio"] == record["stats"]["preparedRatio"] == 1.0 and record["stats"]["uploads"] == 1
    printed = capsys.readouterr()
    for shown in (text, printed.out, printed.err):
        assert password not in shown and "private name" not in shown


# ---------- 보관 (C10)과 깨워 두기 조회 (C14) ----------

@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(retention, "_clock", c)
    return c


def test_q_r2_retention_1_mock_prefetch_refreshes_last_use_then_hidden_document_is_deleted(client, parser, clock):
    d = upload(client)
    seg(client, d, 1, 5)
    for expected in ("done", "done", "skipped"):  # 새 변환, 캐시 적중, 건너뜀 모두 접근이다
        clock.t += LIMIT - 10
        assert retention.sweep() == []
        start, end = (6, 10) if expected == "done" else (11, 11)
        assert pre(client, d, start, end).json()["status"] == expected
        assert retention.tracked()[d] == clock.t
    last = clock.t  # 화면이 숨겨져 요청이 끊긴 시각
    assert retention.sweep(last + LIMIT) == []
    assert retention.sweep(last + LIMIT + 1) == [d]
    assert not (client.session_dir / d).exists()
    assert not [k for k in (*segments._cache, *segments._user_done) if k[0] == d]
    clock.t = last + LIMIT + 2
    assert_error(pre(client, d, 6, 10), 404, "document_not_found")
    assert upload(client) == d  # 다시 올리면 새 세션이다: 앞 창을 다시 열기 전에는 미리 준비하지 않는다
    assert_body(pre(client, d, 6, 10), skipped(d, 6, 10, "not_adjacent"))


def test_q_r2_retention_1_mock_reread_refreshes_last_use_unless_the_document_is_gone(client, parser, clock):
    d = upload(client)
    seg(client, d, 1, 5)
    for window, status in (((1, 5), "done"), ((6, 10), "skipped")):
        clock.t += LIMIT - 10
        assert retention.sweep() == []
        assert reread(client, d, *window).json()["status"] == status
        assert retention.tracked() == {d: clock.t}
    clock.t += LIMIT + 1
    assert retention.sweep() == [d]
    assert_error(reread(client, d, 1, 5), 404, "document_not_found")
    assert retention.tracked() == {} and not (client.session_dir / d).exists()
    assert upload(client) == d  # 다른 기기가 같은 파일을 올린 뒤(P5): 문서는 있고 결과는 없다
    assert_body(reread(client, d, 1, 5), not_cached(d, 1, 5))
    assert parser.calls == [(1, 5)]


def test_q_r2_retention_1_mock_document_is_kept_while_prefetching(client, parser, clock):
    d = upload(client)
    seg(client, d, 1, 5)
    entered, release = parser.hold(6)
    prefetch = Call(lambda: pre(client, d, 6, 10))
    assert entered.wait(WAIT_S)
    assert retention.sweep(clock.t + LIMIT * 10) == []
    release.set()
    assert prefetch.result().json()["status"] == "done"


def test_q_r3_prefetch_1_mock_warmup_get_does_not_refresh_last_use(client, parser, clock):
    d = upload(client)
    seg(client, d, 1, 5)
    last, before = clock.t, events(client, d)
    for _ in range(7):  # 읽는 동안 4분마다
        clock.t += 240
        r = client.get("/api/warmup")
        assert r.status_code == 200 and r.json()["state"] in ("idle", "ready")  # 조회는 준비를 시작하지 않는다
        assert retention.tracked() == {d: last}
    assert parser.calls == [(1, 5)]
    assert convert_log_lines(client, d) == before  # 구간 요청·변환·업로드 기록이 늘지 않는다
    clock.t = last + LIMIT + 1
    assert client.get("/api/warmup").status_code == 200
    assert retention.sweep() == [d]


def convert_log_lines(client, doc):
    """로그 API는 마지막 접근을 갱신하므로 파일을 직접 읽는다."""
    text = (client.session_dir / doc / "convert.log.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


# ---------- 실제 파서 (C8) ----------

@pytest.mark.real
def test_q_r3_prefetch_2_real_prefetched_segments_match_answer_key_and_reread_converts_nothing(client, real_memo, monkeypatch):
    monkeypatch.setattr(segments, "get_adapter", lambda: real_memo)
    d = upload(client)
    bodies = [seg(client, d, 1, 5).json()]
    for start, end in ((6, 10), (11, 11)):
        assert_body(pre(client, d, start, end), done(d, start, end, False))
        body = seg(client, d, start, end).json()
        assert body["cacheHit"] is True
        bodies.append(body)
    for body, window in zip(bodies, ((1, 5), (6, 10), (11, 11))):
        assert_matches_answer_key(body, *window)  # 종류·순서·글자·좌표·그림-캡션 연결
    blocks = [b for body in bodies for b in body["blocks"]]
    figures = [b for b in blocks if b["kind"] == "figure"]
    assert len(blocks) == len(KEY["blocks"]) == 76
    assert len(figures) == 3 and all(b["captionBlockId"] for b in figures)
    for b in figures:  # 미리 준비한 창의 그림(p8f0)도 같은 자산 API로 나간다
        assert client.get(f"/api/documents/{d}/assets/{b['assetId']}").content[:8] == b"\x89PNG\r\n\x1a\n"

    evs = assert_log_contract(client, d, [b["text"][:20] for b in KEY["blocks"] if len(b.get("text") or "") >= 20])
    assert [(e["source"], e["processedPages"]) for e in of(evs, "parse")] == [
        ("user", [1, 2, 3, 4, 5]), ("prefetch", [6, 7, 8, 9, 10]), ("prefetch", [11])]
    for body, window in zip(bodies, ((1, 5), (6, 10), (11, 11))):
        again = seg(client, d, *window).json()
        assert again["cacheHit"] is True and again["blocks"] == body["blocks"]
    assert len(of(events(client, d), "parse")) == 3  # 되읽기 변환 0
