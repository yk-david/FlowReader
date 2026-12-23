"""T53 변환기 미리 준비 테스트(Q-R3-WARM-1, docs/tasks/T53.md C1~C4의 U 몫, DEC-383·392~399). 배포본 측정 도구의 호출 상한(C8)도 여기서 본다.

- 이름의 mock = 가짜 변환기 생성기(`_build_converter`만 바꾼다). 락·생성 횟수·알림·상태·기록은 제품 코드 그대로다. 인수 증거가 아니다.
- real 1건은 새 파이썬 프로세스에서 실제 Docling으로 본다. pytest 프로세스에는 다른 real 테스트가 만든 변환기가 이미 있을 수 있어
  "처음 만드는 과정"과 생성 횟수를 여기서 셀 수 없다.
"""

import importlib.util
import json
import logging
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import documents, segments, warmup
from app.main import app
from app.parser import docling_adapter
from app.parser.base import ParsedSegment, ParseFailed

from test_segments import ALLOWED_EVENTS, ALLOWED_LOG_KEYS, assert_error, assert_matches_answer_key, events, of, seg

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
SERVER_LOG_KEYS = {"ts", "event", "trigger", "elapsedMs", "code"}
WAIT_S = 10
# conftest.real_memo는 세션이 끝날 때까지 `_get_converter`를 바꿔 둔다. 수집 시점(픽스처 이전)의 제품 함수를 잡아 둔다.
PRODUCT_GET_CONVERTER = docling_adapter._get_converter


class FakeConverter:
    def __init__(self, log):
        self._log = log

    def convert(self, *_a, **_kw):
        self._log.append("convert")


class Builder:
    """`_build_converter` 대역. `gate`를 닫아 두면 생성이 그동안 끝나지 않는다."""

    def __init__(self):
        self.calls = 0
        self.converts = []
        self.errors = []  # 앞에서부터 하나씩 꺼내 실패시킨다
        self.delay = 0.0
        self.entered = threading.Event()
        self.gate = threading.Event()
        self.gate.set()

    def __call__(self):
        self.calls += 1
        self.entered.set()
        time.sleep(self.delay)
        assert self.gate.wait(WAIT_S)
        if self.errors:
            raise self.errors.pop(0)
        return FakeConverter(self.converts)


class BuilderAdapter:
    """제품의 `_get_converter()`로 변환기를 얻은 뒤 쪽마다 문단 하나를 돌려주는 가짜 파서. 어댑터처럼 실패를 ParseFailed로 바꾼다."""

    def __init__(self):
        self.converters = []

    def parse(self, source_pdf_path, start, end):
        try:
            self.converters.append(docling_adapter._get_converter())
        except Exception as e:
            raise ParseFailed() from e
        pages = list(range(start, end + 1))
        return ParsedSegment(
            blocks=[{"page": p, "kind": "paragraph", "bbox": [0.1, 0.1, 0.9, 0.2], "text": f"p{p}"} for p in pages],
            input_pages=len(pages), processed_pages=pages,
        )


def _join_warm_thread():
    t = warmup._thread
    if t is not None:
        t.join(WAIT_S)
        assert not t.is_alive()


@pytest.fixture
def builder(monkeypatch, tmp_path):
    """변환기가 없는 프로세스처럼 만든다. 끝나면 뒤 스레드를 먼저 마치고 되돌려 다른 테스트의 실제 변환기를 건드리지 않는다."""
    b = Builder()
    base = tmp_path / "tmp"
    base.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(base))
    monkeypatch.delenv("FLOWREADER_PASSWORD", raising=False)
    monkeypatch.delenv(warmup.WARMUP_ENV, raising=False)
    monkeypatch.setattr(docling_adapter, "_get_converter", PRODUCT_GET_CONVERTER)
    monkeypatch.setattr(docling_adapter, "_build_converter", b)
    monkeypatch.setattr(docling_adapter, "_converter", None)
    monkeypatch.setattr(docling_adapter, "_converter_builds", 0)
    monkeypatch.setattr(warmup, "_thread", None)
    yield b
    b.gate.set()
    _join_warm_thread()


@pytest.fixture
def adapter(monkeypatch):
    a = BuilderAdapter()
    monkeypatch.setattr(segments, "get_adapter", lambda: a)
    return a


@pytest.fixture
def client(builder, adapter):
    with TestClient(app) as c:
        c.session_dir = documents._session_dir
        yield c


def reset_converter():
    """같은 앱에서 "변환기가 아직 없는" 상태로 돌린다(반복 시험용)."""
    _join_warm_thread()
    docling_adapter._converter = None
    docling_adapter._converter_builds = 0
    warmup.open_session()


def post(client):
    r = client.post("/api/warmup")
    assert r.status_code == 200 and set(r.json()) == {"state", "elapsedMs"}, r.text
    return r.json()


def get(client):
    r = client.get("/api/warmup")
    assert r.status_code == 200 and set(r.json()) == {"state", "elapsedMs", "converterBuilds", "events"}, r.text
    return r.json()


def wait_state(client, *states):
    end = time.monotonic() + WAIT_S
    while (body := get(client))["state"] not in states:
        assert time.monotonic() < end, body
        time.sleep(0.01)
    return body


def upload(client, tag=""):
    data = SAMPLE.read_bytes() + (f"\n% t53 {tag}\n".encode() if tag else b"")
    r = client.post("/api/documents", files={"file": ("secret-name.pdf", data, "application/pdf")})
    assert r.status_code == 201, r.text
    return r.json()["documentId"]


def pairs(evs):
    return [(e["event"], e["trigger"]) for e in evs]


# ---------- C1 준비 동작 ----------

def test_q_r3_warm_1_mock_post_starts_once_in_background_and_logs_outside_documents(client, builder):
    builder.gate.clear()
    before = get(client)
    assert before == {"state": "idle", "elapsedMs": None, "converterBuilds": 0, "events": []}
    assert not (client.session_dir / "server.log.jsonl").exists()

    assert post(client) == {"state": "warming", "elapsedMs": None}  # 생성이 막혀 있어도 바로 응답한다
    assert builder.entered.wait(WAIT_S)
    assert post(client) == {"state": "warming", "elapsedMs": None}  # 준비 중 다시 불러도 새로 시작하지 않는다
    during = get(client)
    assert during["state"] == "warming" and during["elapsedMs"] is None and during["converterBuilds"] == 0
    assert pairs(during["events"]) == [("warm_start", "warmup")]
    assert client.get("/api/health").status_code == 200

    builder.gate.set()
    done = wait_state(client, "ready", "failed")
    assert done["state"] == "ready" and done["converterBuilds"] == 1
    assert type(done["elapsedMs"]) is int and done["elapsedMs"] >= 0
    assert pairs(done["events"]) == [("warm_start", "warmup"), ("warm_ready", "warmup")]
    start, ready = done["events"]
    assert set(start) == {"ts", "event", "trigger"}
    assert set(ready) == {"ts", "event", "trigger", "elapsedMs"} and ready["elapsedMs"] == done["elapsedMs"]

    assert post(client) == {"state": "ready", "elapsedMs": done["elapsedMs"]}
    assert get(client) == done
    assert builder.calls == 1 and builder.converts == []  # 변환 호출 0
    assert [p.name for p in client.session_dir.iterdir()] == ["server.log.jsonl"]  # 문서 폴더 0


def test_q_r3_warm_1_mock_startup_status_and_health_do_not_start(client, builder):
    for _ in range(3):
        assert get(client)["state"] == "idle"
        assert client.get("/api/health").status_code == 200
    upload(client)
    assert get(client)["state"] == "idle" and builder.calls == 0 and warmup._thread is None


# ---------- C2 인증 ----------

def test_q_r3_warm_1_mock_unauthenticated_requests_never_start(builder, adapter, monkeypatch):
    password = "pw-" + secrets.token_hex(8)
    monkeypatch.setenv("FLOWREADER_PASSWORD", password)
    with TestClient(app) as c:
        for headers in ({}, {"cookie": "flowreader_session=" + "0" * 64}):
            for method in ("POST", "GET"):
                assert_error(c.request(method, "/api/warmup", headers=headers), 401, "auth_required")
        assert warmup.status() == {"state": "idle", "elapsedMs": None, "converterBuilds": 0, "events": []}
        assert builder.calls == 0 and warmup._thread is None

        assert c.post("/api/session", json={"password": password}).status_code == 204
        assert get(c)["state"] == "idle"  # 로그인만으로도 시작하지 않는다
        assert post(c)["state"] == "warming"
        assert pairs(wait_state(c, "ready")["events"]) == [("warm_start", "warmup"), ("warm_ready", "warmup")]


# ---------- C3 준비 중 요청 ----------

def test_q_r3_warm_1_mock_segment_during_warmup_waits_for_the_same_converter(client, builder, adapter):
    doc = upload(client)
    builder.gate.clear()
    post(client)
    assert builder.entered.wait(WAIT_S)
    out = {}
    t = threading.Thread(target=lambda: out.update(r=seg(client, doc, 1, 5)))
    t.start()
    t.join(0.3)
    assert t.is_alive()  # 실패시키지 않고 준비가 끝나기를 기다린다
    builder.gate.set()
    t.join(WAIT_S)
    assert out["r"].status_code == 200 and out["r"].json()["cacheHit"] is False
    st = get(client)
    assert st["state"] == "ready" and st["converterBuilds"] == 1 and builder.calls == 1
    assert pairs(st["events"]) == [("warm_start", "warmup"), ("warm_ready", "warmup")]
    assert adapter.converters == [docling_adapter._converter]
    evs = events(client, doc)  # 문서 로그의 이벤트·키는 그대로다
    assert {e["event"] for e in evs} <= ALLOWED_EVENTS and all(set(e) <= ALLOWED_LOG_KEYS for e in evs)
    assert len(of(evs, "parse")) == 1


def test_q_r3_warm_1_mock_concurrent_warmup_and_segment_20_rounds_build_once(client, builder, adapter):
    """느린 생성기로 준비와 구간 요청을 동시에 20회. 누가 먼저 락을 얻든 생성 1회, 오류 0."""
    builder.delay = 0.02
    for i in range(20):
        reset_converter()
        seen = len(get(client)["events"])
        doc = upload(client, f"round {i}")
        barrier = threading.Barrier(2)
        out = {}

        def run(name, call):
            barrier.wait(WAIT_S)
            out[name] = call()

        ts = [threading.Thread(target=run, args=("post", lambda: client.post("/api/warmup"))),
              threading.Thread(target=run, args=("seg", lambda: seg(client, doc, 1, 5)))]
        [t.start() for t in ts]
        [t.join(WAIT_S) for t in ts]
        assert out["post"].status_code == 200 and out["post"].json()["state"] in ("warming", "ready"), i
        assert out["seg"].status_code == 200 and out["seg"].json()["status"] == "done", i
        _join_warm_thread()
        st = get(client)
        assert st["state"] == "ready" and st["converterBuilds"] == 1, (i, st)
        new = pairs(st["events"][seen:])
        assert new in ([("warm_start", t), ("warm_ready", t)] for t in ("warmup", "segment")), (i, new)
    assert builder.calls == 20


def test_q_r3_warm_1_mock_20_simultaneous_requests_build_once(client, builder, adapter):
    builder.delay = 0.1
    docs = [upload(client, f"sim {i}") for i in range(10)]
    barrier = threading.Barrier(20)
    out = []

    def run(call):
        barrier.wait(WAIT_S)
        out.append(call())

    calls = [lambda: client.post("/api/warmup")] * 10 + [lambda d=d: seg(client, d, 1, 5) for d in docs]
    ts = [threading.Thread(target=run, args=(c,)) for c in calls]
    [t.start() for t in ts]
    [t.join(WAIT_S) for t in ts]
    assert [r.status_code for r in out] == [200] * 20
    _join_warm_thread()
    st = get(client)
    assert builder.calls == 1 and st["converterBuilds"] == 1 and len(st["events"]) == 2
    assert len({id(c) for c in adapter.converters}) == 1 and len(adapter.converters) == 10


# ---------- C4 준비 실패 격리 ----------

def test_q_r3_warm_1_mock_failed_warmup_is_not_cached_and_segment_succeeds(client, builder, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    builder.errors = [RuntimeError("/Users/secret/model.bin missing")]
    post(client)
    st = wait_state(client, "failed", "ready")
    assert st["state"] == "failed" and type(st["elapsedMs"]) is int and st["converterBuilds"] == 0
    assert pairs(st["events"]) == [("warm_start", "warmup"), ("warm_failed", "warmup")]
    assert set(st["events"][1]) == SERVER_LOG_KEYS and st["events"][1]["code"] == "converter_init_failed"
    assert docling_adapter._converter is None

    r = seg(client, upload(client), 1, 5)  # 기존 구간 요청 경로가 다시 만든다
    assert r.status_code == 200 and r.json()["status"] == "done"
    st = get(client)
    assert st["state"] == "ready" and st["converterBuilds"] == 1
    assert pairs(st["events"]) == [("warm_start", "warmup"), ("warm_failed", "warmup"), ("warm_start", "segment"), ("warm_ready", "segment")]
    out, err = capfd.readouterr()
    log = (client.session_dir / "server.log.jsonl").read_text(encoding="utf-8")
    for text in (json.dumps(st), log, caplog.text, out, err):  # 예외 이름·문자열이 어디에도 없다(DEC-396)
        assert "secret" not in text and "RuntimeError" not in text


def test_q_r3_warm_1_mock_post_after_failure_starts_again(client, builder):
    builder.errors = [RuntimeError("x")]
    post(client)
    wait_state(client, "failed")
    _join_warm_thread()
    assert post(client) == {"state": "warming", "elapsedMs": None}
    st = wait_state(client, "ready")
    assert st["converterBuilds"] == 1 and builder.calls == 2
    assert [e["event"] for e in st["events"]] == ["warm_start", "warm_failed", "warm_start", "warm_ready"]


# ---------- DEC-393~399 ----------

def test_q_r3_warm_1_mock_segment_build_uses_the_same_state(client, builder):
    """DEC-395: 준비 없이 온 첫 구간 요청도 상태를 바꾸고 trigger는 segment다. 그동안의 POST는 새로 시작하지 않는다."""
    doc = upload(client)
    builder.gate.clear()
    out = {}
    t = threading.Thread(target=lambda: out.update(r=seg(client, doc, 1, 5)))
    t.start()
    assert builder.entered.wait(WAIT_S)
    assert post(client) == {"state": "warming", "elapsedMs": None}
    assert warmup._thread is None
    builder.gate.set()
    t.join(WAIT_S)
    assert out["r"].status_code == 200
    st = get(client)
    assert st["state"] == "ready" and builder.calls == 1
    assert pairs(st["events"]) == [("warm_start", "segment"), ("warm_ready", "segment")]


def test_q_r3_warm_1_mock_failed_segment_build_reports_failed_state(client, builder):
    builder.errors = [RuntimeError("x")]
    doc = upload(client)
    r = seg(client, doc, 1, 5)
    assert r.status_code == 500 and r.json()["error"]["code"] == "parse_failed"
    st = get(client)
    assert st["state"] == "failed" and st["converterBuilds"] == 0
    assert pairs(st["events"]) == [("warm_start", "segment"), ("warm_failed", "segment")]
    assert seg(client, doc, 1, 5).status_code == 200


def test_q_r3_warm_1_mock_new_session_keeps_builds_and_reports_ready_without_elapsed(builder, adapter):
    """DEC-393·394: 같은 프로세스에서 세션이 다시 시작돼도 생성 횟수는 이어지고, 이미 있는 변환기는 ready에 null이다."""
    with TestClient(app) as c:
        post(c)
        wait_state(c, "ready")
    with TestClient(app) as c:
        assert get(c) == {"state": "ready", "elapsedMs": None, "converterBuilds": 1, "events": []}
        assert post(c) == {"state": "ready", "elapsedMs": None}
    assert builder.calls == 1


def test_q_r3_warm_1_mock_shutdown_does_not_wait_and_writes_nothing_after(builder, adapter):
    """DEC-397: 준비가 끝나지 않아도 종료는 기다리지 않고, 뒤늦게 끝난 준비가 지운 세션 폴더에 다시 쓰지 않는다."""
    builder.gate.clear()
    with TestClient(app) as c:
        session = documents._session_dir
        post(c)
        assert builder.entered.wait(WAIT_S)
        assert (session / "server.log.jsonl").is_file()
        assert warmup._thread.daemon
        t0 = time.monotonic()
    assert time.monotonic() - t0 < WAIT_S / 2 and warmup._thread.is_alive()
    assert not session.exists()
    session.mkdir()  # 폴더가 아직 남아 있는 순간에 준비가 끝난 경우
    builder.gate.set()
    _join_warm_thread()
    assert list(session.iterdir()) == []


def test_q_r3_warm_1_mock_log_write_error_does_not_block(client, builder):
    """DEC-398: 기록 파일을 열 수 없어도(같은 이름의 폴더) 준비와 구간 변환은 된다."""
    (client.session_dir / "server.log.jsonl").mkdir()
    post(client)
    st = wait_state(client, "ready", "failed")
    assert st["state"] == "ready" and st["converterBuilds"] == 1 and st["events"] == []
    assert seg(client, upload(client), 1, 5).status_code == 200


def test_q_r3_warm_1_mock_switch_off_only_with_zero(client, builder, monkeypatch):
    """DEC-399: 요청마다 읽고 정확히 0(앞뒤 공백 제외)일 때만 꺼진다. 꺼져 있어도 구간 요청이 남긴 기록과 횟수는 보인다."""
    for value in ("0", " 0 "):
        monkeypatch.setenv(warmup.WARMUP_ENV, value)
        assert post(client) == {"state": "disabled", "elapsedMs": None}
        assert get(client) == {"state": "disabled", "elapsedMs": None, "converterBuilds": 0, "events": []}
    assert builder.calls == 0 and warmup._thread is None
    assert seg(client, upload(client), 1, 5).status_code == 200
    st = get(client)
    assert st["state"] == "disabled" and st["elapsedMs"] is None and st["converterBuilds"] == 1
    assert pairs(st["events"]) == [("warm_start", "segment"), ("warm_ready", "segment")]
    for value in ("false", "off", "00", "", "1"):
        reset_converter()
        monkeypatch.setenv(warmup.WARMUP_ENV, value)
        assert post(client)["state"] == "warming", value
        assert wait_state(client, "ready", "failed")["state"] == "ready", value


# ---------- real: 새 프로세스 + 실제 Docling (C1·C3) ----------

CHILD = r"""
import json, sys, time
from pathlib import Path
from fastapi.testclient import TestClient
from app import documents
from app.main import app
from app.parser import docling_adapter

mode, sample = sys.argv[1], Path(sys.argv[2])
calls, options = [], []
build = docling_adapter._build_converter

def counted():
    c = build()
    inner = c.convert
    c.convert = lambda *a, **kw: (calls.append(1), inner(*a, **kw))[1]
    o = next(v.pipeline_options for k, v in c.format_to_options.items() if k.value == "pdf")
    options.append([o.do_ocr, o.generate_picture_images])
    return c

docling_adapter._build_converter = counted
out = {}
with TestClient(app) as c:
    session = documents.current_session_dir()
    get = lambda: c.get("/api/warmup").json()
    out["idle"] = get()
    out["doclingBefore"] = "docling" in sys.modules
    if mode == "segment":
        doc = c.post("/api/documents", files={"file": ("a.pdf", sample.read_bytes(), "application/pdf")}).json()["documentId"]
    out["post"] = c.post("/api/warmup").json()
    if mode == "segment":
        r = c.post(f"/api/documents/{doc}/segments", json={"startPage": 1, "endPage": 5})
        out["segmentStatus"], out["segment"] = r.status_code, r.json()
        out["docEvents"] = c.get(f"/api/documents/{doc}/log").json()["events"]
    end = time.monotonic() + 300
    while get()["state"] == "warming" and time.monotonic() < end:
        time.sleep(0.1)
    out["done"] = get()
    out["again"] = c.post("/api/warmup").json()
    out["final"] = get()
    out["files"] = sorted(p.name for p in session.iterdir())
out["convertCalls"], out["options"], out["sessionLeft"] = len(calls), options, session.exists()
Path(sys.argv[3]).write_text(json.dumps(out), encoding="utf-8")
"""


def _fresh_process(tmp_path, mode):
    out = tmp_path / f"{mode}.json"
    env = {k: v for k, v in os.environ.items() if k not in ("FLOWREADER_PASSWORD", "FLOWREADER_WARMUP")}
    r = subprocess.run(
        [sys.executable, "-c", CHILD, mode, str(SAMPLE), str(out)],
        cwd=str(ROOT / "backend"), env={**env, "TMPDIR": str(tmp_path)}, capture_output=True, text=True, timeout=600,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.mark.real
def test_q_r3_warm_1_real_fresh_process_warms_without_documents_and_segment_joins(tmp_path):
    """느린 이유: "처음 만드는 과정"은 프로세스마다 한 번뿐이라 새 프로세스를 두 번 띄워 모델을 각각 올린다."""
    warm = _fresh_process(tmp_path, "warm")  # C1: 문서 없이 준비만
    assert warm["idle"] == {"state": "idle", "elapsedMs": None, "converterBuilds": 0, "events": []}
    assert warm["doclingBefore"] is False
    assert warm["post"] == {"state": "warming", "elapsedMs": None}
    done = warm["done"]
    assert done["state"] == "ready" and done["converterBuilds"] == 1 and done["elapsedMs"] > 0
    assert pairs(done["events"]) == [("warm_start", "warmup"), ("warm_ready", "warmup")]
    assert all(set(e) <= SERVER_LOG_KEYS for e in done["events"])
    assert warm["again"] == {"state": "ready", "elapsedMs": done["elapsedMs"]} and warm["final"] == done
    assert warm["convertCalls"] == 0 and warm["files"] == ["server.log.jsonl"]
    assert warm["options"] == [[False, True]]  # 검증된 옵션(DEC-001) 그대로
    assert warm["sessionLeft"] is False

    joined = _fresh_process(tmp_path, "segment")  # C3: 준비 시작 직후 1–5쪽
    assert joined["post"]["state"] == "warming"
    assert joined["segmentStatus"] == 200 and joined["segment"]["cacheHit"] is False
    assert_matches_answer_key(joined["segment"], 1, 5)
    assert joined["done"]["state"] == "ready" and joined["done"]["converterBuilds"] == 1
    assert [e["event"] for e in joined["done"]["events"]] == ["warm_start", "warm_ready"]
    assert joined["convertCalls"] == 1 and joined["options"] == [[False, True]]
    parse = of(joined["docEvents"], "parse")
    assert len(parse) == 1 and parse[0]["processedPages"] == [1, 2, 3, 4, 5]
    assert {e["event"] for e in joined["docEvents"]} == {"open", "segment_request", "parse"}


# ---------- C8 측정 도구의 호출 상한과 집계 (배포본 요청 0) ----------

@pytest.fixture
def tool():
    pytest.importorskip("fcntl", reason="측정 도구의 장부 잠금은 macOS·Linux 전용")
    spec = importlib.util.spec_from_file_location("t53_wake_measure", ROOT / "e2e_deployed" / "t53_wake_measure.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def ledger(tool, tmp_path):
    clock = {"t": 1_000_000.0}
    led = tool.Ledger(tmp_path / "deployed" / "ledger.jsonl", now=lambda: clock["t"])
    led.clock = clock
    led.init()
    return led


def run_result(condition, n, picks=True, ok=True, wait=1.0, **over):
    return {"run": f"{condition}-{n}", "condition": condition, "picksFile": picks, "ok": ok, "error": None if ok else "x", "newProcess": True,
            "wakeS": 3.0, "firstParagraphS": wait if picks and ok else None, "server": {"elapsedMs": 4000} if ok else None, "visibleErrors": [], **over}


def full_runs(asleep=1.2, ready=1.0):
    return ([run_result("asleep", i, wait=asleep) for i in range(5)] + [run_result("asleep", i + 5, picks=False) for i in range(5)]
            + [run_result("ready", i, wait=ready) for i in range(5)])


def test_q_r3_warm_2_mock_call_limits_hold_across_separate_executions(tool, ledger):
    assert tool.CAPS == {"wake": 12, "upload": 12, "convert": 12}  # DEC-390 승인값
    for kind in tool.CAPS:
        for _ in range(12):
            tool.Ledger(ledger.path).reserve(kind)  # 매번 새로 읽는다 = 따로 실행한 것과 같다
        size = ledger.path.stat().st_size
        with pytest.raises(tool.LimitReached):
            tool.Ledger(ledger.path).reserve(kind)
        assert ledger.path.stat().st_size == size
    assert ledger.used() == tool.CAPS


def test_q_r3_warm_2_mock_call_limit_holds_for_simultaneous_executions(tool, ledger, monkeypatch):
    """장부를 따로 연 실행 24개가 동시에 예약해도 12개만 얻는다(파일 잠금). 세는 시간을 늘려 겹치게 한다."""
    used = tool.Ledger.used

    def slow_used(self):
        out = used(self)
        time.sleep(0.005)
        return out

    monkeypatch.setattr(tool.Ledger, "used", slow_used)
    barrier, got = threading.Barrier(24), []

    def run():
        barrier.wait(WAIT_S)
        try:
            tool.Ledger(ledger.path).reserve("convert")
            got.append(True)
        except tool.LimitReached:
            got.append(False)

    ts = [threading.Thread(target=run) for _ in range(24)]
    [t.start() for t in ts]
    [t.join(WAIT_S) for t in ts]
    assert len(got) == 24 and got.count(True) == 12 and ledger.used()["convert"] == 12


def test_q_r3_warm_2_mock_missing_broken_or_closed_ledger_stops(tool, tmp_path, ledger):
    with pytest.raises(tool.Stop):
        tool.Ledger(tmp_path / "none.jsonl").reserve("wake")
    assert not (tmp_path / "none.jsonl").exists()  # 없는 장부를 0회로 새로 만들지 않는다
    with pytest.raises(tool.Stop):
        ledger.init()  # 있는 장부를 처음부터 다시 세지 않는다
    ledger.add("close")
    with pytest.raises(tool.Stop):
        ledger.reserve("wake")
    ledger.path.write_text("{broken\n", encoding="utf-8")
    with pytest.raises(tool.Stop):
        ledger.reserve("wake")
    assert tool.ledger_for("https://x.up.railway.app").path != tool.ledger_for("http://127.0.0.1:8018").path


def test_q_r3_warm_2_mock_round_is_refused_before_any_request(tool, ledger):
    """35분이 안 지났거나 남은 상한이 회차에 모자라면 브라우저를 띄우기 전에 멈춘다."""
    ledger.clock["t"] += 34 * 60
    with pytest.raises(tool.Stop, match="35분"):
        tool.run_round("https://x.up.railway.app", "pw", ledger, False, "")
    for _ in range(11):
        ledger.reserve("upload")
    with pytest.raises(tool.LimitReached):
        tool.run_round("https://x.up.railway.app", "pw", ledger, False, "")
    assert ledger.used() == {"wake": 0, "upload": 11, "convert": 0}


def test_q_r3_warm_2_mock_plan_fits_the_limits_and_interrupted_run_counts_as_failed(tool, ledger):
    plan = []
    while (picks := tool.next_round(ledger.runs())) is not None:
        tool.check_budget(ledger, picks)
        plan.append(picks)
        for condition in ("asleep", "ready") if picks else ("asleep",):
            res = run_result(condition, len(plan), picks=picks)
            if condition == "asleep":
                ledger.reserve("wake")
            if picks:
                ledger.reserve("upload")
                ledger.reserve("convert")
            ledger.add("run_start", run=res["run"], condition=condition, picksFile=picks)
            ledger.add("run_end", run=res["run"], result=res)
    assert plan == [True, False] * 5
    assert ledger.used() == {"wake": 10, "upload": 10, "convert": 10}
    assert tool.build_report(ledger.runs(), ledger.used())["k43VisibleErrors"]["result"] == "충족"
    ledger.add("run_start", run="cut", condition="asleep", picksFile=True)
    assert tool.build_report(ledger.runs(), ledger.used())["failedRuns"] == ["cut"]


def test_q_r3_warm_2_mock_report_verdicts(tool):
    used = {"wake": 10, "upload": 10, "convert": 10}

    def verdicts(runs):
        r = tool.build_report(runs, used)
        return r["k43VisibleErrors"]["result"], r["k44Wait"]["result"]

    assert verdicts(full_runs()) == ("충족", "충족")
    assert verdicts(full_runs(asleep=1.25)) == ("충족", "충족")
    assert verdicts(full_runs(asleep=1.2501)) == ("충족", "초과")  # 반올림하면 1.25지만 넘은 값이다
    assert verdicts(full_runs()[1:]) == ("부족", "부족")
    assert verdicts([]) == ("부족", "부족")
    # 실패 회차: 값만 보면 통과여도 충족으로 적지 않고, 거기서 보인 오류도 센다
    assert verdicts(full_runs() + [run_result("asleep", 99, ok=False)]) == ("확인 필요(실패 회차 있음)",) * 2
    assert verdicts(full_runs() + [run_result("asleep", 99, ok=False, visibleErrors=["navigation: 502"])])[0] == "미충족"
    # 서버가 실제로 새로 뜨지 않은 회차는 잠든 조건으로 세지 않는다
    awake = full_runs()
    awake[0]["newProcess"] = False
    assert verdicts(awake) == ("부족", "부족")
    assert tool.build_report(awake, used)["notAsleepRuns"] == ["asleep-0"]
