"""T53 배포본의 변환기 미리 준비 계약 확인 (Q-R3-WARM-1 배포본, DEC-383). 업로드·변환 0, 화면 없음.

- 쿠키 없는 POST·GET은 401이고 서버 준비 기록이 늘지 않는다. 로그인 뒤 POST는 바로 응답하고, 준비가 끝나면 변환기 1개, 다시 불러도 그대로다.
- T53 배포 측정 기간에는 이 확인도 진행 중인 묶음(diag-a 또는 c8-2)의 깨우기 상한에 들어간다(t53_wake_measure.py의 장부에 먼저 적고 시작한다, DEC-424).
  이때는 이 파일만 돌린다. 배포 주소인데 진행 중인 묶음이 없으면 건너뛴다. 마지막 묶음 c8-2까지 끝났으면 세지 않고 돈다
  (재지 않는 기기에서는 `t53_wake_measure.py init --set c8-2` 다음 `close --set c8-2`를 한 번 한다).
  주소가 127.0.0.1·localhost면 장부를 쓰지 않는다.
실행: `backend/.venv/bin/python -m pytest e2e_deployed/test_deployed_warmup.py -rA`
"""

import time

import httpx
import pytest

from conftest import REQUEST_TIMEOUT_S, RESULTS
from t53_wake_measure import AWAKE_S, PREPARE_PHASES, Stop, is_local, open_ledger

READY_WAIT_S = 180
EVENTS = {"warm_start", "warm_ready", "warm_failed"}
EVENT_KEYS = {"ts", "event", "trigger", "elapsedMs", "code"}


@pytest.fixture
def counted(base_url):
    """첫 요청 전에 깨우기 한 번을 장부에 적는다. 서버가 아직 깨어 있을 시간이면 적지 않는다."""
    if is_local(base_url):
        yield
        return
    try:
        ledger = open_ledger(base_url)
    except Stop as e:
        pytest.skip(str(e))
    if ledger is None:
        yield
        return
    if ledger.idle_s() > AWAKE_S:
        ledger.reserve("wake", run="contract-test")  # 상한이면 LimitReached로 실패하고 요청은 0회다
    ledger.add("touch")
    yield
    ledger.add("touch")


def test_q_r3_warm_1_real_deployed_warmup_contract(counted, base_url, password, request):
    request.getfixturevalue("awake")  # 장부에 적은 뒤에 깨운다
    with httpx.Client(base_url=base_url, timeout=REQUEST_TIMEOUT_S) as c:
        def unauthenticated():
            for method in ("POST", "GET"):  # 본문 없는 요청(C-18)
                r = httpx.request(method, base_url + "/api/warmup", timeout=REQUEST_TIMEOUT_S)
                assert r.status_code == 401 and r.json()["error"]["code"] == "auth_required"

        unauthenticated()
        assert c.post("/api/session", json={"password": password.reveal()}).status_code == 204
        before = c.get("/api/warmup").json()
        assert set(before) == {"state", "elapsedMs", "converterBuilds", "events"}  # 매개변수가 없으면 timings도 없다(DEC-419)
        unauthenticated()
        if before["state"] != "warming":  # 이미 준비 중이면 기록이 그 때문에 늘 수 있다
            assert c.get("/api/warmup").json() == before

        t0 = time.perf_counter()
        r = c.post("/api/warmup")
        post_s = time.perf_counter() - t0
        assert r.status_code == 200 and set(r.json()) == {"state", "elapsedMs"} and r.json()["state"] in ("warming", "ready")
        while (st := c.get("/api/warmup").json())["state"] == "warming" and time.perf_counter() - t0 < READY_WAIT_S:
            time.sleep(1)
        assert st["state"] == "ready" and st["converterBuilds"] == 1, st
        assert st["events"][-1]["event"] == "warm_ready" and st["events"][-1]["elapsedMs"] > 0
        assert all(e["event"] in EVENTS and set(e) <= EVENT_KEYS for e in st["events"])
        assert c.post("/api/warmup").json()["state"] == "ready"
        assert c.get("/api/warmup").json() == st
        timed = c.get("/api/warmup", params={"timings": "1"}).json()
        timings = timed.pop("timings")
        assert timed == st and set(timings) == {"cpuCount", "prepare", "converts"}
        assert [row["phase"] for row in timings["prepare"]] == PREPARE_PHASES
        assert httpx.get(base_url + "/api/warmup?timings=1", timeout=REQUEST_TIMEOUT_S).status_code == 401
    RESULTS["t53_warmup"] = {"stateBefore": before["state"], "postSeconds": round(post_s, 3), "server": st, "timings": timings}
