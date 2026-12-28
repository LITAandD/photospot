"""개인정보 안내의 문의 메일 링크: 창이 아니라 메일 앱을 여는 주소라 window.open 호출을 센다. 사용: python mail.py <주소> (EXPO_PUBLIC_SUPPORT_EMAIL이 있는 빌드)"""
import sys
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch()
    for width in (390, 1280):
        pg = b.new_page(viewport={'width': width, 'height': 844}); pg.goto(sys.argv[1] + '/privacy'); e = pg.get_by_role('link').filter(has_text='문의:'); e.wait_for(); pg.wait_for_timeout(1000)
        pg.evaluate("window.calls = []; window.open = (...a) => { window.calls.push(a.join(' ')); return null; }; 0")
        for how, act in {'Enter': lambda: (e.focus(), pg.keyboard.press('Enter')), 'Space': lambda: (e.focus(), pg.keyboard.press('Space')), '클릭': e.click}.items():
            pg.evaluate('window.calls = []'); act(); pg.wait_for_timeout(400); print(width, how, pg.evaluate('window.calls'), pg.url.replace(sys.argv[1], ''))
        pg.close()
    b.close()
