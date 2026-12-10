"""DEC-114 머리글·도구막대 자동 숨김 e2e. 실제 서버 + 실제 샘플 PDF + 시스템 Chrome (390x844).

사용자 스크롤(휠)로 아래로 읽으면 .app-top·.nav·.reading-toggle이 화면 밖으로 나가고,
위로 조금 올리거나 읽기 설정·키보드 포커스가 오면 다시 화면 안에 들어온다.
프로그램 스크롤(원본 복귀·북마크 이동·scrollTo)만으로는 숨기지 않는다.
"""
from test_t14_design import browser, new_page, open_sample, tid, settle, innerheight  # noqa: F401

CHROME = ".app-top, .nav, .reading-toggle"


def boxes(page):
    return page.evaluate(
        """(sel) => [...document.querySelectorAll(sel)].map(e => { const r = e.getBoundingClientRect(); return { n: e.className, top: r.top, bottom: r.bottom }; })""",
        CHROME,
    )


def all_in_view(page):
    h = innerheight(page)
    return all(b["bottom"] > 0 and b["top"] < h and b["top"] >= -1 and b["bottom"] <= h + 1 for b in boxes(page))


def all_out_of_view(page):
    h = innerheight(page)
    return all(b["bottom"] <= 0 or b["top"] >= h for b in boxes(page))


def test_dec114_scroll_down_hides_scroll_up_shows(browser):
    pg = new_page(browser, 390)
    pg.goto("http://127.0.0.1:5173/")
    open_sample(pg)
    assert all_in_view(pg)
    pg.evaluate("window.scrollTo(0, 600)")  # 프로그램 스크롤은 숨기지 않는다
    settle(pg, 400)
    assert all_in_view(pg)
    pg.mouse.move(195, 400)
    for _ in range(4):
        pg.mouse.wheel(0, 120)
        settle(pg, 80)
    settle(pg, 400)
    assert pg.evaluate("document.querySelector('[data-testid=app-root]').dataset.chrome") == "hidden"
    assert all_out_of_view(pg), boxes(pg)
    pg.mouse.wheel(0, -60)
    settle(pg, 400)
    assert all_in_view(pg), boxes(pg)
    assert pg.page_errors == []


def test_dec114_keyboard_focus_and_reading_panel_show_chrome(browser):
    pg = new_page(browser, 390)
    pg.goto("http://127.0.0.1:5173/")
    open_sample(pg)
    pg.evaluate("window.scrollTo(0, 400)")
    pg.mouse.move(195, 400)
    for _ in range(4):
        pg.mouse.wheel(0, 120)
        settle(pg, 80)
    settle(pg, 400)
    assert all_out_of_view(pg), boxes(pg)
    pg.locator('.nav button[data-screen="reader"]').focus()  # Tab으로 메뉴에 오면 보인다
    settle(pg, 400)
    assert all_in_view(pg), boxes(pg)
    tid(pg, "reading-settings-toggle").click()  # 설정 패널이 열려 있는 동안은 숨기지 않는다
    for _ in range(4):
        pg.mouse.wheel(0, 120)
        settle(pg, 80)
    settle(pg, 400)
    assert all_in_view(pg), boxes(pg)
    assert pg.page_errors == []
