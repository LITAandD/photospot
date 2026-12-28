"""드문 누름을 전·후로 비교: Enter 길게, Space, 터치, 가운데 클릭, Ctrl+클릭, Shift+클릭. 창 수와 원래 화면의 이동을 센다.
사용: python extras.py <주소>"""
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1]
WAYS = {
    'Enter 길게': lambda pg, e: (e.focus(), pg.keyboard.down('Enter'), pg.keyboard.down('Enter'), pg.keyboard.down('Enter'), pg.keyboard.up('Enter')),
    'Space': lambda pg, e: (e.focus(), pg.keyboard.press('Space')),
    '클릭': lambda pg, e: e.click(), '터치': lambda pg, e: e.tap(), '가운데 클릭': lambda pg, e: e.click(button='middle'),
    'Ctrl+클릭': lambda pg, e: e.click(modifiers=['Control']), 'Shift+클릭': lambda pg, e: e.click(modifiers=['Shift']), 'Ctrl+Enter': lambda pg, e: (e.focus(), pg.keyboard.press('Control+Enter'))}
LINKS = [('이용 조건 ↗ (바깥, 새 탭)', '이용 조건 ↗'), ('약관 전문 보기 (새 탭)', '[필수] 서비스 이용약관 동의 전문 보기'), ('개인정보 안내 (같은 화면)', '개인정보 및 서비스 안내 읽기')]
with sync_playwright() as p:
    b = p.chromium.launch()
    for title, name in LINKS:
        print('##', title)
        for how, act in WAYS.items():
            c = b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, locale='ko-KR'); pg = c.new_page()
            c.route(lambda u: not u.startswith(BASE), lambda r: r.fulfill(content_type='text/html', body='<title>빈 화면</title>') if r.request.resource_type == 'document' else r.abort())
            pg.goto(BASE + '/login', wait_until='domcontentloaded'); e = pg.get_by_role('link', name=name, exact=True); e.wait_for(); pg.wait_for_timeout(700); pg.evaluate('window.__same = 1'); top = pg.evaluate('scrollY')
            act(pg, e); pg.wait_for_timeout(4500 if how == '가운데 클릭' else 900); others = [x for x in c.pages if x != pg]
            here = '그대로' if pg.url == BASE + '/login' else ('앱 안 이동 ' if pg.evaluate('window.__same === 1') else '새로고침 ') + pg.url.replace(BASE, '')
            print(f'   {how:10} 새 창 {len(others)} {[x.url.replace(BASE, "") for x in others]} | 원래 화면 {here}'); c.close()
    b.close()
