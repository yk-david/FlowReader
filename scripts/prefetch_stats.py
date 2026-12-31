"""변환 로그에서 미리 준비(R3-013)한 창 수와 그중 사용자가 연 비율을 센다 (T54, PRD3 K47, DEC-385).

사용(저장소 루트): backend/.venv/bin/python scripts/prefetch_stats.py 로그파일 [로그파일 ...]
  로그파일은 서버의 `convert.log.jsonl` 또는 `GET /api/documents/{id}/log` 응답(`{"events": [...]}`)이다.
결과는 JSON으로 표준 출력에만 쓴다. 읽을 수 없는 파일이 있으면 종료 코드 2.

- prefetchedWindows: `parse(source=prefetch)`가 있는 창 수. openedWindows: 그 뒤 사용자가 연(`cache_hit(source=user)`) 창 수.
  openedRatio = 연 수 / 미리 준비한 수. 미리 준비한 창이 없으면 null.
- nextWindows: 사용자가 앞 창을 받은 뒤 바로 다음 창을 처음 요청한 기록. prepared는 그 요청 전에 미리 준비가 끝났는지,
  serverMs는 그 요청부터 결과 기록까지의 서버 시간이다(화면 표시 시간이 아님, 실패하면 null).
  preparedRatio = 준비돼 있던 수 / nextWindows 수. 없으면 null.
  `code`가 not_cached인 요청은 이미 화면에 있는 구간의 되읽기라 세지 않는다(T40, DEC-452).
- `source`가 없는 옛 줄은 user로 읽는다.
"""

import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

WINDOW_PAGES = 5


def read_events(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    try:
        whole = json.loads(text)
    except ValueError:
        whole = None  # 여러 줄 JSONL
    if isinstance(whole, dict) and "events" in whole:
        return whole["events"]
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _ms_between(first: dict, last: dict) -> int:
    a, b = (datetime.fromisoformat(e["ts"].replace("Z", "+00:00")) for e in (first, last))
    return round((b - a).total_seconds() * 1000)


def _ratio(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def stats(events: list[dict]) -> dict:
    """이벤트는 문서별로 기록된 순서여야 한다. 여러 문서가 섞여 있어도 된다."""
    prefetched, opened, user_done = set(), set(), set()  # (문서, 시작 쪽)
    parses, skipped, failed = Counter(), Counter(), Counter()
    asked: dict[tuple, dict] = {}  # 바로 다음 창의 첫 사용자 요청
    next_windows: dict[tuple, dict] = {}
    for e in events:
        if e["event"] == "open":
            continue
        doc, start, source = e["documentId"], e["start"], e.get("source", "user")
        window = (doc, start)
        if e["event"] == "parse":
            parses[source] += 1
        elif e["event"] == "parse_failed":
            failed[source] += 1
        elif e["event"] == "prefetch_skipped":
            skipped[e["code"]] += 1

        if source == "prefetch":
            if e["event"] == "parse":
                prefetched.add(window)
        elif e["event"] == "segment_request":
            if e.get("code") == "not_cached":
                continue
            if (doc, start - WINDOW_PAGES) in user_done and window not in user_done and window not in asked:
                asked[window] = e
                next_windows[window] = {"documentId": doc, "start": start, "prepared": window in prefetched, "serverMs": None}
        elif e["event"] in ("parse", "cache_hit"):
            if window in prefetched:
                opened.add(window)
            if window in asked and window not in user_done:
                next_windows[window]["serverMs"] = _ms_between(asked[window], e)
            user_done.add(window)
    rows = list(next_windows.values())
    prepared = sum(r["prepared"] for r in rows)
    return {
        "prefetchedWindows": len(prefetched),
        "openedWindows": len(opened),
        "openedRatio": _ratio(len(opened), len(prefetched)),
        "nextWindows": rows,
        "preparedRatio": _ratio(prepared, len(rows)),
        "uploads": sum(e["event"] == "open" for e in events),
        "converts": {s: parses[s] + failed[s] for s in ("user", "prefetch")},
        "prefetchFailed": failed["prefetch"],
        "prefetchSkipped": dict(sorted(skipped.items())),
    }


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    events: list[dict] = []
    try:
        for name in argv:
            events += read_events(Path(name))
        result = stats(events)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"로그를 읽을 수 없다: {type(e).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
