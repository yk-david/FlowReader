"""T06 설정(테마·언어) e2e. 실제 서버 + 시스템 Chrome 390px (R). 서버는 세션당 1회(conftest)."""
import pytest
from conftest import close_menu, open_menu

URL = "http://127.0.0.1:5173/"
KEYS = ["flowreader.theme", "flowreader.lang", "flowreader.font", "flowreader.fontSizePx", "flowreader.lineHeight"]


def new_page(page, **opts):
    """같은 브라우저에서 새 컨텍스트(저장소·미디어 설정이 비어 있음)를 연다."""
    ctx = page.context.browser.new_context(viewport={"width": 390, "height": 844}, **opts)
    pg = ctx.new_page()
    pg.goto(URL)
    pg.get_by_test_id("app-root").wait_for()
    return pg


def theme(pg):
    return pg.evaluate("document.documentElement.dataset.theme")


def bg(pg):
    return pg.evaluate("getComputedStyle(document.body).backgroundColor")


def stored(pg):
    return pg.evaluate("Object.fromEntries(Object.keys(localStorage).map(k => [k, localStorage.getItem(k)]))")


def no_overflow(pg):
    assert pg.evaluate("document.documentElement.scrollWidth") <= 390
    assert pg.evaluate("document.body.scrollWidth") <= 390


def test_q_ui001_1_real_follows_device_theme_then_manual_choice_restores(page):
    light = new_page(page, color_scheme="light")
    dark = new_page(page, color_scheme="dark")
    assert theme(light) == "light" and theme(dark) == "dark"
    assert bg(light) != bg(dark)
    assert stored(light) == {} and stored(dark) == {}  # 보기만 해서는 저장하지 않는다

    # 기기가 밝아도 수동 어둡게가 우선, 즉시 반영
    before = bg(light)
    open_menu(light, "theme-group")  # T22: 테마 버튼은 머리글 팝오버 안
    light.get_by_role("button", name="어둡게").click()
    assert theme(light) == "dark" and bg(light) != before
    assert stored(light) == {"flowreader.theme": "dark"}
    light.reload()
    light.get_by_test_id("app-root").wait_for()
    assert theme(light) == "dark"  # 새로고침 복원
    open_menu(light, "theme-group")
    assert light.get_by_role("button", name="어둡게").get_attribute("aria-pressed") == "true"

    # 기기 따르기로 되돌리면 다시 기기(밝음)를 따른다
    light.get_by_role("button", name="기기 따르기").click()  # 위에서 연 팝오버 안
    assert theme(light) == "light"
    light.reload()
    light.get_by_test_id("app-root").wait_for()
    assert theme(light) == "light"

    # 기기 테마가 바뀌면 system일 때 즉시 따라간다
    dark.emulate_media(color_scheme="light")
    dark.wait_for_function("document.documentElement.dataset.theme === 'light'")
    no_overflow(light)
    no_overflow(dark)


def test_q_ui002_1_real_default_ko_en_switch_labels_live_region_and_restore(page):
    pg = new_page(page, locale="en-US")  # 기기 언어가 영어여도 저장값이 없으면 한국어
    assert pg.evaluate("document.documentElement.lang") == "ko"
    assert pg.get_by_role("heading", name="문서 열기").is_visible()
    assert pg.get_by_role("navigation", name="화면 이동").is_visible()
    open_menu(pg, "theme-group")  # T22: 그룹은 팝오버 안
    assert pg.get_by_role("group", name="테마").is_visible()
    close_menu(pg, "theme-group")
    assert stored(pg) == {}

    open_menu(pg, "lang-group")
    pg.get_by_role("button", name="English").click()
    assert pg.evaluate("document.documentElement.lang") == "en"
    assert pg.get_by_role("heading", name="Open document").is_visible()
    assert pg.get_by_role("navigation", name="Switch screen").is_visible()
    open_menu(pg, "theme-group")
    assert pg.get_by_role("group", name="Theme").is_visible()
    assert pg.get_by_role("button", name="Follow device").is_visible()
    close_menu(pg, "theme-group")
    open_menu(pg, "lang-group")
    assert pg.get_by_role("group", name="Language").is_visible()
    close_menu(pg, "lang-group")
    live = pg.get_by_test_id("live-region")
    assert live.get_attribute("aria-live") == "polite"
    assert live.get_attribute("aria-label") == "Status announcements"

    # 화면 3개 전환과 알림 문구(글자). 영어 선택 상태의 live 영역은 영어
    pg.get_by_role("button", name="1-column", exact=True).click()
    assert pg.get_by_test_id("screen-reader").is_visible()
    assert live.inner_text() == "Single-column reading screen"
    pg.get_by_role("button", name="Original", exact=True).click()
    assert live.inner_text() == "Original view screen"
    no_overflow(pg)

    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    assert pg.evaluate("document.documentElement.lang") == "en"
    assert pg.get_by_role("navigation", name="Switch screen").is_visible()
    assert stored(pg) == {"flowreader.lang": "en"}

    open_menu(pg, "lang-group")
    pg.get_by_role("button", name="한국어").click()
    pg.get_by_role("button", name="한 열 읽기").click()
    assert pg.get_by_test_id("live-region").inner_text() == "한 열 읽기 화면"
    assert pg.get_by_test_id("live-region").get_attribute("aria-label") == "상태 알림"


def test_q_ui_indep_1_real_settings_stored_independently(page):
    pg = new_page(page)
    open_menu(pg, "theme-group")
    pg.get_by_role("button", name="밝게").click()
    assert stored(pg) == {"flowreader.theme": "light"}  # 언어 등 다른 키는 생기지 않는다
    open_menu(pg, "lang-group")
    pg.get_by_role("button", name="English").click()
    assert stored(pg) == {"flowreader.theme": "light", "flowreader.lang": "en"}
    assert set(stored(pg)) <= set(KEYS)

    # 하나가 잘못 저장되어도 다른 설정은 유지된다
    pg.evaluate("localStorage.setItem('flowreader.theme', 'purple')")
    pg.reload()
    pg.get_by_test_id("app-root").wait_for()
    assert pg.evaluate("document.documentElement.lang") == "en"  # 언어 유지
    assert theme(pg) in ("light", "dark")  # 테마는 기본(system)으로


@pytest.mark.parametrize("mode", ["setItem_throws", "localStorage_getter_throws"])
def test_q_ui_indep_1_real_blocked_storage_still_applies_on_screen(page, mode):
    ctx = page.context.browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="light")
    if mode == "setItem_throws":
        ctx.add_init_script("Storage.prototype.setItem = function () { throw new DOMException('quota', 'QuotaExceededError'); };")
    else:
        ctx.add_init_script("Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('denied', 'SecurityError'); } });")
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(URL)
    pg.get_by_test_id("app-root").wait_for()
    assert theme(pg) == "light"
    open_menu(pg, "theme-group")
    pg.get_by_role("button", name="어둡게").click()
    assert theme(pg) == "dark"
    open_menu(pg, "lang-group")
    pg.get_by_role("button", name="English").click()
    assert pg.evaluate("document.documentElement.lang") == "en"
    assert pg.get_by_role("navigation", name="Switch screen").is_visible()
    assert errors == []
    no_overflow(pg)
