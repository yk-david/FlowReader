def test_t03_smoke_real_browser_390(page):
    """인프라 스모크(T03). 시스템 Chrome, 390x844. 제품 인수 증거 아님."""
    print("browser version:", page.chrome_version)
    page.goto("http://127.0.0.1:5173/")
    root = page.get_by_test_id("app-root")
    root.wait_for()
    assert page.get_by_role("heading", name="FlowReader").is_visible()
    assert page.viewport_size == {"width": 390, "height": 844}
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    health = page.evaluate("fetch('/api/health').then(r => r.json())")
    assert health["status"] == "ok"
