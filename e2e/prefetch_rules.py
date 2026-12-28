"""T54 미리 준비(R3-013)가 켜진 상태에서 "그 조작이 일으킨 변환 0회"를 판정하는 공용 규칙(T54 C9, DEC-095·377·385·386).

기존 e2e·e2e_deployed는 미리 준비를 끄지 않고 제품 기본값으로 돈다. 그래서 조작 전후 비교는 두 조건을 함께 본다.
1. 사용자 요청(`source`가 prefetch가 아닌 로그)의 open·segment_request·parse·cache_hit 증가가 0이다.
2. 미리 준비 변환(`parse`, source=prefetch)은 사용자가 이미 연 창의 바로 뒤 창만, 창마다 한 번뿐이고, 비교 구간에서 1건 이하로 늘었다.
화면·서버를 쓰지 않는 순수 함수만 둔다. 반례 시험은 test_t54_prefetch.py의 mock 절에 있다.
"""

COUNTED = ("parse", "cache_hit", "segment_request", "open")
WINDOW = 5


def by_prefetch(event):
    return event.get("source", "user") == "prefetch"  # source가 없는 옛 줄은 사용자 요청이다(DEC-385)


def user_events(events):
    return [e for e in events if not by_prefetch(e)]


def converted(events, start, end):
    """[start, end] 창을 변환한 parse 이벤트(누가 요청했든)."""
    return [e for e in events if e["event"] == "parse" and (e["start"], e["end"]) == (start, end)]


def prefetched(events):
    """미리 준비로 변환한 창 목록(로그 순서). 규칙을 어긴 변환이 하나라도 있으면 실패한다."""
    opened, out = set(), []
    for e in events:
        if by_prefetch(e):
            if e["event"] == "parse":
                s, t = e["start"], e["end"]
                assert s > WINDOW and s % WINDOW == 1 and s <= t < s + WINDOW, ("prefetch outside a following 5-page window", e)
                assert s - WINDOW in opened, ("prefetch of a window whose previous window the user never opened", e)
                assert e["processedPages"] == list(range(s, t + 1)), e
                assert (s, t) not in out, ("window prefetched twice", e)
                out.append((s, t))
        elif e["event"] in ("parse", "cache_hit"):
            opened.add(e["start"])
    return out


def log_counts(events):
    """사용자 요청의 이벤트 수 4종 + 미리 준비로 변환한 창 목록."""
    users = user_events(events)
    return {**{k: sum(1 for e in users if e["event"] == k) for k in COUNTED}, "prefetched": prefetched(events)}


def user_delta(before, after):
    """log_counts 두 개의 사용자 이벤트 증가 수."""
    return {k: after[k] - before[k] for k in COUNTED}


def assert_prefetch_at_most_next(before, after):
    """log_counts 두 개 사이에 미리 준비가 변환한 창은 1건 이하다(어느 창인지는 prefetched가 판정했다)."""
    old, new = before["prefetched"], after["prefetched"]
    assert new[: len(old)] == old and len(new) - len(old) <= 1, (old, new)


def assert_user_unchanged(before, after, note=""):
    """log_counts 두 개: 사용자 요청 증가 0 그리고 미리 준비 변환 1건 이하."""
    assert user_delta(before, after) == dict.fromkeys(COUNTED, 0), (note, before, after)
    assert_prefetch_at_most_next(before, after)


def assert_user_log_unchanged(before, after, note=""):
    """로그 전체 비교판: 사용자 이벤트 줄이 글자 그대로 같고 미리 준비 변환 1건 이하."""
    assert user_events(after) == user_events(before), (note, user_events(after)[len(user_events(before)):])
    assert_prefetch_at_most_next(log_counts(before), log_counts(after))


def is_prefetch_body(body):
    return b'"purpose":"prefetch"' in (body if isinstance(body, bytes) else (body or "").encode())


def is_prefetch_request(request):
    """Playwright 요청이 미리 준비 요청인가. 사용자 요청만 세거나 붙잡는 테스트가 쓴다."""
    return request.method == "POST" and request.url.endswith("/segments") and is_prefetch_body(request.post_data_buffer)


def watch_prefetch(page):
    """이 화면이 보낸 미리 준비 요청의 (시작, 끝) 목록. 돌려준 목록은 요청이 나갈 때마다 늘어난다."""
    sent = []

    def on(r):
        if is_prefetch_request(r):
            b = r.post_data_json
            sent.append((b["startPage"], b["endPage"]))

    page.on("request", on)
    return sent
