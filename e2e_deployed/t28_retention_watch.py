"""T28 K6 배포본 30분 삭제 관찰 도구 (Q-R2-RETENTION-1 배포본 관찰, DEC-147·156). pytest 수집 대상이 아니다.

사용(저장소 루트, 환경 변수 FLOWREADER_BASE_URL·FLOWREADER_PASSWORD는 conftest와 같음, 값은 출력·파일에 쓰지 않는다):
  backend/.venv/bin/python e2e_deployed/t28_retention_watch.py start
      샘플 사본(새 documentId)을 올리고 로그를 한 번 읽어(마지막 접근) 시각을 기록한다.
  backend/.venv/bin/python e2e_deployed/t28_retention_watch.py check [--wait] [--keepalive]
      마지막 접근 + 보관 1800초 + 청소 주기 60초 + 여유 60초가 지난 뒤 /api/health(깨우기 시간 기록) → 로그인 →
      GET /api/documents/{id}/log 한 번 → 404 document_not_found면 관찰 성공(종료 코드 0), 200이면 실패(1), 아직이면 2.
      --wait: 기한까지 기다린다. --keepalive: 기다리는 동안 60초마다 /api/health만 보내 서비스가 잠들지 않게 한다
      (health는 문서 접근이 아니므로 마지막 접근을 갱신하지 않는다 → "30분 청소" 경로). 없으면 잠들 수 있다("잠들 때 삭제" 경로).
      기한 전에는 그 문서에 어떤 요청도 보내지 않는다(로그 읽기도 접근 갱신이다, documents.document_dir → retention.touch).
상태·결과: docs/evidence/T28/deployed/k6-state.json, k6-result.json (문서 ID·시각·상태 코드만, 비밀 값 없음).
"""

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "sample-11p.pdf"
EVID = ROOT / "docs" / "evidence" / "T28" / "deployed"
STATE = EVID / "k6-state.json"
RESULT = EVID / "k6-result.json"
RETENTION_S, SWEEP_S, MARGIN_S = 1800, 60, 60  # 서버 기본값(backend/app/retention.py), 배포본에서 바꾸지 않음(docs/DEPLOY.md 2절)
TIMEOUT_S = 330  # T25 요청 상한


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")


def settings():
    base = os.environ.get("FLOWREADER_BASE_URL", "").strip().rstrip("/")
    pw = os.environ.get("FLOWREADER_PASSWORD", "")
    if not base or not pw:
        sys.exit("FLOWREADER_BASE_URL와 FLOWREADER_PASSWORD를 둘 다 설정해야 한다")
    return base, pw


def login(c, pw):
    r = c.post("/api/session", json={"password": pw})
    if r.status_code != 204:
        sys.exit(f"login failed: {r.status_code}")


def wake(base):
    t0, attempts, last = time.perf_counter(), 0, None
    while time.perf_counter() - t0 < 600:
        attempts += 1
        try:
            r = httpx.get(f"{base}/api/health", timeout=60)
            last = r.status_code
            if r.status_code == 200:
                return round(time.perf_counter() - t0, 2), attempts
        except httpx.HTTPError as e:
            last = type(e).__name__
        time.sleep(5)
    sys.exit(f"health did not return 200 (last {last})")


def start():
    base, pw = settings()
    data = SAMPLE.read_bytes() + f"\n% t28 k6 {time.time_ns()}\n".encode()
    doc = hashlib.sha256(data).hexdigest()[:16]
    wake(base)
    with httpx.Client(base_url=base, timeout=TIMEOUT_S) as c:
        login(c, pw)
        r = c.post("/api/documents", files={"file": ("sample-11p.pdf", data, "application/pdf")})
        assert r.status_code == 201 and r.json()["documentId"] == doc, r.status_code
        r = c.get(f"/api/documents/{doc}/log")
        assert r.status_code == 200, r.status_code
        last = time.time()  # 마지막 접근(로그 읽기 응답 직후)
    st = {"documentId": doc, "lastAccess": iso(last), "lastAccessEpoch": round(last, 1), "due": iso(last + RETENTION_S + SWEEP_S + MARGIN_S),
          "dueEpoch": round(last + RETENTION_S + SWEEP_S + MARGIN_S, 1), "events": [e["event"] for e in r.json()["events"]]}
    EVID.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(st, ensure_ascii=False))


def check(wait, keepalive):
    base, pw = settings()
    st = json.loads(STATE.read_text(encoding="utf-8"))
    pings = []
    while time.time() < st["dueEpoch"]:
        if not wait:
            print(f"not due: {round(st['dueEpoch'] - time.time())}s left (due {st['due']})")
            return 2
        if keepalive:
            try:
                pings.append(httpx.get(f"{base}/api/health", timeout=60).status_code)
            except httpx.HTTPError as e:
                pings.append(type(e).__name__)
        time.sleep(min(60, max(1, st["dueEpoch"] - time.time())))
    wake_s, attempts = wake(base)
    with httpx.Client(base_url=base, timeout=TIMEOUT_S) as c:
        login(c, pw)
        t = time.time()
        r = c.get(f"/api/documents/{st['documentId']}/log")
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    code = (body.get("error") or {}).get("code")
    ok = r.status_code == 404 and code == "document_not_found"
    res = {"documentId": st["documentId"], "lastAccess": st["lastAccess"], "checkedAt": iso(t), "minutesAfterLastAccess": round((t - st["lastAccessEpoch"]) / 60, 1),
           "mode": "keepalive (30-min sweep path)" if keepalive else "no keepalive (sleep or sweep path)", "keepalivePings": len(pings),
           "keepaliveNon200": [p for p in pings if p != 200], "wakeSeconds": wake_s, "wakeAttempts": attempts,
           "logStatus": r.status_code, "errorCode": code, "observedDeletion": ok}
    cur = json.loads(RESULT.read_text(encoding="utf-8")) if RESULT.is_file() else []
    cur.append(res)
    RESULT.write_text(json.dumps(cur, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("start")
    ck = sub.add_parser("check")
    ck.add_argument("--wait", action="store_true")
    ck.add_argument("--keepalive", action="store_true")
    a = ap.parse_args()
    if a.cmd == "start":
        start()
        return 0
    return check(a.wait, a.keepalive)


if __name__ == "__main__":
    sys.exit(main())
