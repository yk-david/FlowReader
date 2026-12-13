"""배포본 정적 화면 캐시 헤더 확인 (T33 K3·K4, Q-R2-PWA-4, DEC-235). 서버를 띄우지 않고 주어진 주소에 요청한다.

- 받은 index.html의 실제 `<script src>`·`<link rel=stylesheet href>`에서 `/assets/...` 이름을 읽어(JS ≥ 1, CSS ≥ 1)
  `Cache-Control: public, max-age=31536000, immutable`을 본다.
- `/`·`/reader`(SPA 폴백)·`/assets/no-such-file-t33.js`(폴백)·`/manifest.webmanifest`·`/apple-touch-icon.png`는 `no-cache`.
- 쿠키 없는 `GET /api/documents/0123456789abcdef/log` 401과 `/api/health` 200에는 `Cache-Control`이 없다(현행).
  401은 본문 없는 요청으로 확인한다(C-18).
비밀번호는 쓰지 않는다(정적 파일·health는 인증 밖). 환경 변수 규칙은 conftest(둘 다 없으면 skip).
`FLOWREADER_BASE_URL`에 로컬 실서버(예: http://127.0.0.1:8015)를 주면 로컬 R 확인에도 쓴다.
실행: `backend/.venv/bin/python -m pytest e2e_deployed/test_deployed_cache_headers.py -rA`
"""

from html.parser import HTMLParser

import httpx

from conftest import REQUEST_TIMEOUT_S, RESULTS

IMMUTABLE = "public, max-age=31536000, immutable"
REVALIDATE = "no-cache"
REVALIDATE_PATHS = ("/", "/reader", "/assets/no-such-file-t33.js", "/manifest.webmanifest", "/apple-touch-icon.png")


class _AssetRefs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.js, self.css = [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and (a.get("src") or "").startswith("/assets/"):
            self.js.append(a["src"])
        elif tag == "link" and "stylesheet" in (a.get("rel") or "").split() and (a.get("href") or "").startswith("/assets/"):
            self.css.append(a["href"])


def test_deployed_cache_headers_static_and_api(base_url, awake):
    seen = {}
    with httpx.Client(base_url=base_url, timeout=REQUEST_TIMEOUT_S) as c:  # 쿠키 없음
        r = c.get("/")
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
        refs = _AssetRefs()
        refs.feed(r.text)
        assert len(refs.js) >= 1 and len(refs.css) >= 1, (refs.js, refs.css)
        for path in refs.js + refs.css:
            r = c.get(path)
            assert r.status_code == 200, path
            assert not r.headers["content-type"].startswith("text/html"), (path, r.headers["content-type"])  # 폴백 아님
            assert r.headers.get("cache-control") == IMMUTABLE, (path, r.headers.get("cache-control"))
            seen[path] = r.headers.get("cache-control")
        for path in REVALIDATE_PATHS:
            r = c.get(path)
            assert r.status_code == 200, path
            assert r.headers.get("cache-control") == REVALIDATE, (path, r.headers.get("cache-control"))
            seen[path] = r.headers.get("cache-control")
        r = c.get("/reader")
        assert r.headers["content-type"].startswith("text/html")  # SPA 폴백
        r = c.get("/assets/no-such-file-t33.js")
        assert r.headers["content-type"].startswith("text/html")  # 없는 자산은 index.html 폴백
        r = c.get("/api/documents/0123456789abcdef/log")  # 본문 없는 요청(C-18)
        assert r.status_code == 401 and r.json()["error"]["code"] == "auth_required"
        assert "cache-control" not in r.headers, r.headers.get("cache-control")
        r = c.get("/api/health")
        assert r.status_code == 200 and r.json()["status"] == "ok"
        assert "cache-control" not in r.headers, r.headers.get("cache-control")
        assert not c.cookies  # 정적·health 응답이 쿠키를 주지 않는다
    RESULTS["cache_headers"] = seen
