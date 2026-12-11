"""배포본 최소 확인 러너 (T25, DEC-161). 서버를 띄우지 않고 이미 배포된 주소에 요청한다.

환경 변수(값은 파일·로그·출력에 쓰지 않는다):
  FLOWREADER_BASE_URL   배포 주소(예: https://<서비스>.up.railway.app). 끝의 / 는 없어도 된다.
  FLOWREADER_PASSWORD   배포본 서비스 변수와 같은 공유 비밀번호.
둘 다 없으면 모든 테스트를 건너뛴다(skip, 이유 표시). 하나만 있으면 설정 오류로 멈춘다.
기존 `pytest e2e`(로컬 서버 자동 기동)와 섞지 않는다. 실행: `backend/.venv/bin/python -m pytest e2e_deployed -rA`
"""

import os
import time

import httpx
import pytest

BASE_ENV = "FLOWREADER_BASE_URL"
PASSWORD_ENV = "FLOWREADER_PASSWORD"

# 대기 상한(초). 잠든 서비스는 첫 요청에 깨어나며 502가 먼저 올 수 있다(Railway Serverless 문서).
WAKE_TIMEOUT_S = 600  # /api/health가 200이 될 때까지 재시도하는 총 시간
WAKE_RETRY_S = 5
REQUEST_TIMEOUT_S = 330  # 한 요청의 상한. Railway 엣지는 5분 동안 데이터가 없으면 연결을 닫는다
UPLOAD_TIMEOUT_S = 330  # 30 MiB 전송. Railway 엣지는 요청 본문을 5분 안에 다 받아야 한다

RESULTS: dict = {}  # 측정값(구현 보고·증거용). 비밀 값은 넣지 않는다


def _settings():
    base = os.environ.get(BASE_ENV, "").strip().rstrip("/")
    password = os.environ.get(PASSWORD_ENV, "")
    return base, password


def pytest_collection_modifyitems(config, items):
    base, password = _settings()
    if not base and not password:
        skip = pytest.mark.skip(reason=f"{BASE_ENV}·{PASSWORD_ENV} 미설정: 배포본 확인을 건너뜀")
        for item in items:
            item.add_marker(skip)
        return
    if not base or not password:
        raise pytest.UsageError(f"{BASE_ENV}와 {PASSWORD_ENV}를 둘 다 설정해야 한다(하나만 설정됨)")


def pytest_terminal_summary(terminalreporter):
    if RESULTS:
        import json

        terminalreporter.write_sep("-", "T25 deployed results")
        terminalreporter.write_line(json.dumps(RESULTS, ensure_ascii=False, sort_keys=True))


@pytest.fixture(scope="session")
def base_url():
    return _settings()[0]


@pytest.fixture(scope="session")
def password():
    return _settings()[1]


@pytest.fixture(scope="session")
def awake(base_url):
    """서비스가 깨어 /api/health가 200을 낼 때까지 기다린다. 걸린 시간을 기록한다."""
    t0 = time.perf_counter()
    last = None
    attempts = 0
    while time.perf_counter() - t0 < WAKE_TIMEOUT_S:
        attempts += 1
        try:
            r = httpx.get(f"{base_url}/api/health", timeout=60)
            last = r.status_code
            if r.status_code == 200:
                RESULTS["wake_seconds"] = round(time.perf_counter() - t0, 2)
                RESULTS["wake_attempts"] = attempts
                return r.json()
        except httpx.HTTPError as e:
            last = type(e).__name__
        time.sleep(WAKE_RETRY_S)
    pytest.fail(f"/api/health did not return 200 within {WAKE_TIMEOUT_S}s (last: {last})")
