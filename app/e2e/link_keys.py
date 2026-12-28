"""링크를 실제 키보드와 마우스로 눌러 보는 공용 검사. 새 탭의 문서는 빈 화면으로 채워 출처 사이트에 접속하지 않는다."""
import re

OUTSIDE = re.compile(r'^https://')
# 바로 앞의 누를 수 있는 것에 초점을 둔다. 여기서 Tab을 한 번 누르면 링크에 닿아야 한다.
FOCUS_PREVIOUS = '''link => { const all = [...document.querySelectorAll('a[href],button,input,[tabindex="0"]')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden');
  const at = all.indexOf(link); if (at > 0) all[at - 1].focus(); else document.activeElement.blur(); }'''


def every_link_has_address(page):
    """주소 없는 role=link는 키보드 Enter로 열리지 않는다 (react-native-web)"""
    bare = page.locator('[role=link]:not([href])').all_inner_texts()
    assert not bare, f'Links without an address do not open with Enter: {bare}'


def tab_to(page, link):
    link.evaluate(FOCUS_PREVIOUS)
    page.keyboard.press('Tab')
    assert link.evaluate('link => link === document.activeElement'), 'Tab must reach the link'


def opens_one_tab(page, link):
    """Tab → Enter와 클릭이 각각 새 탭 하나만 열고 보던 화면은 그대로다"""
    context, here, address = page.context, page.url, link.evaluate('link => link.href')

    def blank(route):
        if route.request.resource_type == 'document':
            route.fulfill(content_type='text/html', body='')
        else:
            route.fallback()

    def enter():
        tab_to(page, link)
        page.keyboard.press('Enter')

    context.route(OUTSIDE, blank)
    for how, action in (('Enter', enter), ('click', link.click)):
        tabs = len(context.pages)
        with context.expect_page() as opened:
            action()
        page.wait_for_timeout(300)
        assert len(context.pages) == tabs + 1, f'{how} must open exactly one tab: {address}'
        assert opened.value.url == address and page.url == here, (how, opened.value.url, page.url)
        opened.value.close()
    context.unroute(OUTSIDE, blank)
