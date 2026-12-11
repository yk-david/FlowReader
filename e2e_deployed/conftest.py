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
MASK = "<redacted>"


class Secret:
    """비밀번호 감싸개. repr·str·format이 값을 드러내지 않는다(실패 traceback의 함수 인자·지역 변수 표시 포함).
    원문은 요청 본문·입력 칸에 넣을 때만 `reveal()`로 꺼내고 지역 변수·assert 식에 두지 않는다."""

    __slots__ = ("_value",)

    def __init__(self, value: str):
        self._value = value

    def reveal(self) -> str:
        return self._value

    def found_in(self, text: str) -> bool:
        return bool(self._value) and self._value in (text or "")

    def __bool__(self):
        return bool(self._value)

    def __repr__(self):
        return MASK

    __str__ = __repr__

    def __format__(self, spec):
        return MASK

    def __reduce__(self):  # 직렬화로 값이 새지 않게 한다
        raise TypeError("Secret is not serializable")


def _settings():
    base = os.environ.get(BASE_ENV, "").strip().rstrip("/")
    password = os.environ.get(PASSWORD_ENV, "")
    return base, password


def _redact(text):
    """보고서 문자열에서 비밀번호 원문을 가린다. 라이브러리 내부 프레임의 인자(예: fill(value=...), json={...})까지 덮는 마지막 방어선."""
    pw = _settings()[1]
    if pw and isinstance(text, str) and pw in text:
        return text.replace(pw, MASK)
    return text


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """모든 단계(setup·call·teardown) 보고서의 실패 내용과 캡처 출력에서 비밀번호 원문을 지운다."""
    outcome = yield
    rep = outcome.get_result()
    if not _settings()[1]:
        return
    if rep.longrepr is not None:
        text = str(rep.longrepr)
        red = _redact(text)
        if red is not text:
            rep.longrepr = red
    rep.sections = [(title, _redact(content)) for title, content in rep.sections]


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
    return Secret(_settings()[1])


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
