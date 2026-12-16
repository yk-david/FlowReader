"""T36 serve.py 단위 테스트(M): 경로 해석·격리 헤더·gzip. 소켓을 열지 않는다."""

import gzip
from pathlib import Path

import serve


def mounts(tmp_path):
    web = tmp_path / "web"
    (web / "sub").mkdir(parents=True)
    (web / "index.html").write_text("<p>bench</p>")
    (web / "sub" / "engine.wasm").write_bytes(b"\0asm" + b"x" * 1000)
    samples = tmp_path / "samples"
    samples.mkdir()
    (samples / "a.pdf").write_bytes(b"%PDF-1.4")
    (tmp_path / "secret.txt").write_text("no")
    return [("/samples/", samples), ("/", web)], web, samples


def test_c6_mock_resolve_mounts_and_index(tmp_path):
    m, web, samples = mounts(tmp_path)
    assert serve.resolve("/", m) == (web / "index.html").resolve()
    assert serve.resolve("/sub/engine.wasm?x=1", m) == (web / "sub" / "engine.wasm").resolve()
    assert serve.resolve("/samples/a.pdf", m) == (samples / "a.pdf").resolve()
    assert serve.resolve("/missing.js", m) is None


def test_c9_mock_resolve_blocks_traversal_and_symlink_escape(tmp_path):
    m, web, _ = mounts(tmp_path)
    for bad in ("/../secret.txt", "/samples/../../secret.txt", "/%2e%2e/secret.txt", "/sub/..%2f..%2fsecret.txt",
                "/a%00.html", "/..\\secret.txt"):
        r = serve.resolve(bad, m)
        assert r is None or str(r).startswith(str(web.resolve())), bad
        assert r is None or r.name != "secret.txt", bad
    (web / "link.txt").symlink_to(tmp_path / "secret.txt")
    assert serve.resolve("/link.txt", m) is None


def test_c6_mock_isolation_headers_and_types():
    h = serve.security_headers(True)
    assert h["Cross-Origin-Opener-Policy"] == "same-origin"
    assert h["Cross-Origin-Embedder-Policy"] == "require-corp"
    assert h["Cache-Control"] == "no-store"
    assert "Cross-Origin-Embedder-Policy" not in serve.security_headers(False)
    assert serve.content_type(Path("x.wasm")) == "application/wasm"
    assert serve.content_type(Path("x.mjs")).startswith("text/javascript")


def test_c5_mock_gzip_only_when_accepted_and_text_like(tmp_path):
    p = tmp_path / "e.wasm"
    data = b"\0asm" + b"a" * 5000
    body, enc = serve.encode_body(p, data, "gzip, deflate", True)
    assert enc == "gzip" and gzip.decompress(body) == data and len(body) < len(data)
    assert serve.encode_body(p, data, "", True) == (data, None)
    assert serve.encode_body(p, data, "gzip", False) == (data, None)
    assert serve.encode_body(tmp_path / "a.pdf", data, "gzip", True) == (data, None)
    # mtime=0이라 같은 입력이면 같은 바이트(전송량 재현)
    assert serve.encode_body(p, data, "gzip", True)[0] == body


def test_c9_mock_default_port_and_loopback_only():
    assert serve.DEFAULT_PORT == 8020
    assert serve.main(["--host", "0.0.0.0"]) == 2
