"""T54 배포본 10분 읽기 직후 변환 로그 수집 (C7, Q-R3-PREFETCH-2, PRD3 K46·K47). pytest 수집 대상이 아니다.

사용(저장소 루트, 환경 변수 FLOWREADER_BASE_URL·FLOWREADER_PASSWORD는 conftest와 같음. 값은 출력·파일에 쓰지 않는다):
  backend/.venv/bin/python e2e_deployed/t54_collect_log.py 읽은_사본.pdf [다른_사본.pdf ...]

읽기가 끝나면 바로 돌린다. 서버가 잠들거나 마지막 접근 뒤 30분이 지나면 로그가 지워져 404가 된다(DEC-147).
문서 ID는 읽을 때 올린 것과 똑같은 파일의 바이트에서 계산한다(SHA-256 앞 16자리, 서버와 같음).
보내는 요청은 로그인 1회와 파일마다 로그 조회 1회뿐이다. 업로드·변환·깨우기 요청은 없고 다시 시도하지 않는다.
로그 조회는 그 문서의 마지막 접근을 갱신한다. 잠든 서버에 돌리면 로그인 요청이 서버를 깨운다.

결과: docs/evidence/T54/deployed/<문서 ID>-log.json(이벤트와 집계. PDF 파일 이름·본문·비밀 값 없음).
집계는 scripts/prefetch_stats.py의 stats()이고 화면 표시 대기는 들어 있지 않다. 종료 코드: 모두 수집 0, 하나라도 실패 1.
"""

import argparse
import hashlib
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "docs" / "evidence" / "T54" / "deployed"
TIMEOUT_S = 60

_spec = importlib.util.spec_from_file_location("prefetch_stats", ROOT / "scripts" / "prefetch_stats.py")
prefetch_stats = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(prefetch_stats)


def document_id(pdf: Path) -> str:
    return hashlib.sha256(pdf.read_bytes()).hexdigest()[:16]


def collect(client: httpx.Client, password: str, pdfs: list[Path], out_dir: Path) -> bool:
    """로그인한 뒤 문서마다 로그를 한 번 읽어 저장한다. 모두 성공하면 True."""
    ids = [document_id(p) for p in pdfs]  # 파일이 없으면 요청을 보내기 전에 멈춘다
    status = client.post("/api/session", json={"password": password}).status_code
    if status != 204:
        print(f"로그인 실패: {status}")
        return False
    ok = True
    for doc in dict.fromkeys(ids):
        r = client.get(f"/api/documents/{doc}/log")
        if r.status_code != 200:
            print(f"{doc}: 로그 없음({r.status_code})")
            ok = False
            continue
        events = r.json()["events"]
        record = {
            "documentId": doc,
            "collectedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "stats": prefetch_stats.stats(events),
            "events": events,
        }
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{doc}-log.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({"documentId": doc, **record["stats"]}, ensure_ascii=False))
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description="읽은 PDF 사본의 변환 로그를 배포본에서 한 번 읽어 저장한다")
    ap.add_argument("pdf", nargs="+", type=Path, help="읽을 때 올린 것과 같은 파일")
    pdfs = ap.parse_args().pdf
    base = os.environ.get("FLOWREADER_BASE_URL", "").strip().rstrip("/")
    password = os.environ.get("FLOWREADER_PASSWORD", "")
    if not base or not password:
        sys.exit("FLOWREADER_BASE_URL와 FLOWREADER_PASSWORD를 둘 다 설정해야 한다")
    missing = sum(not p.is_file() for p in pdfs)
    if missing:
        sys.exit(f"파일 {missing}개를 찾을 수 없다")
    try:
        with httpx.Client(base_url=base, timeout=TIMEOUT_S) as client:
            return 0 if collect(client, password, pdfs, EVID) else 1
    except httpx.HTTPError as e:
        sys.exit(f"서버에 연결하지 못했다: {type(e).__name__}")


if __name__ == "__main__":
    sys.exit(main())
