"""처리방침 개정: 처리방침 페이지와 개인정보 안내 화면의 전·후 캡처와 가로 넘침. 사용: python capture.py <before|after> <저장 폴더> <주소>
시계를 고정해 1월 10일과 11일의 안내 화면을 찍고, 바깥 사이트에는 글꼴 말고는 접속하지 않는다."""
import re, sys
from datetime import datetime
from pathlib import Path
from playwright.sync_api import sync_playwright

LABEL, OUT, BASE = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
OUT.mkdir(parents=True, exist_ok=True)
WIDE = '() => document.documentElement.scrollWidth - document.documentElement.clientWidth'
# 화면에서 잘리지 않고 옆으로 삐져나온 요소 (표는 자기 칸 안에서 옆으로 밀린다)
OUTSIDE = '''() => [...document.querySelectorAll('body *')].filter(e => e.getClientRects().length && !e.closest('.wide') && e.getBoundingClientRect().right > innerWidth + 0.5).map(e => e.tagName + ' ' + e.textContent.trim().slice(0, 30))'''
SMALL = '''() => [...document.querySelectorAll('nav a, footer a, .note a')].map(e => e.textContent + ' ' + Math.round(e.getBoundingClientRect().height)).join(' · ')'''

with sync_playwright() as p:
    b = p.chromium.launch()
    for width in (320, 390, 1280):
        c = b.new_context(viewport={'width': width, 'height': 844}, device_scale_factor=2 if width < 700 else 1, is_mobile=width < 700, has_touch=width < 700, locale='ko-KR', timezone_id='Asia/Seoul')
        c.route(lambda u: not u.startswith(BASE), lambda r: r.continue_() if re.match(r'https://fonts\.(googleapis|gstatic)\.com/', r.request.url) else r.abort())
        pg = c.new_page(); errors = []; pg.on('pageerror', lambda e: errors.append(str(e)))
        pg.goto(BASE + '/policies/privacy.html'); pg.wait_for_timeout(500)
        pg.screenshot(path=str(OUT / f'{LABEL}-policy-{width}-top.png'))
        pg.screenshot(path=str(OUT / f'{LABEL}-policy-{width}-full.png'), full_page=True, scale='css')
        print(f'{LABEL} 처리방침 {width}px 넘침 {pg.evaluate(WIDE)} 삐져나옴 {pg.evaluate(OUTSIDE)} 링크 높이 {pg.evaluate(SMALL)}')
        for number in (1, 2, 3, 5, 6, 7, 13):
            box = pg.evaluate('''n => { const heads = [...document.querySelectorAll('h2')], at = heads.findIndex(h => h.textContent.startsWith(n + '. ')), top = heads[at].getBoundingClientRect().top + scrollY, end = (heads[at + 1] || document.querySelector('footer')).getBoundingClientRect().top + scrollY; return [top, end]; }''', number)
            pg.screenshot(path=str(OUT / f'{LABEL}-policy-{width}-s{number}.png'), full_page=True, clip={'x': 0, 'y': box[0] - 8, 'width': width, 'height': box[1] - box[0]})
        # 5항 표는 좁은 화면에서 옆으로 민다. 바뀐 두 칸(이전 항목, 이전 시기)이 보이는 자리도 찍는다
        if width < 700:
            box = pg.evaluate('''() => { const r = [...document.querySelectorAll('tr')].find(r => r.cells[0].textContent.includes('접수 메일')); if (!r) return null; const b = r.getBoundingClientRect(); return [b.top + scrollY, b.height]; }''')
            if box: pg.screenshot(path=str(OUT / f'{LABEL}-policy-{width}-s5-mail-left.png'), full_page=True, clip={'x': 0, 'y': box[0] - 8, 'width': width, 'height': box[1] + 16})
            pg.evaluate('''() => { const t = [...document.querySelectorAll('table.wide')].find(t => t.textContent.includes('Neon Inc.')); t.scrollLeft = t.rows[0].cells[2].offsetLeft - t.offsetLeft; }''')
            for name, who in (('neon', 'Neon Inc.'), ('mail', '접수 메일')):
                box = pg.evaluate('''who => { const r = [...document.querySelectorAll('tr')].find(r => r.cells[0].textContent.includes(who)); if (!r) return null; const b = r.getBoundingClientRect(); return [b.top + scrollY, b.height]; }''', who)
                if box: pg.screenshot(path=str(OUT / f'{LABEL}-policy-{width}-s5-{name}.png'), full_page=True, clip={'x': 0, 'y': box[0] - 8, 'width': width, 'height': box[1] + 16})
        for day, when in (('0110', '2027-01-10T23:59:00+09:00'), ('0111', '2027-01-11T00:00:00+09:00')) if LABEL == 'after' else (('0110', '2027-01-10T23:59:00+09:00'),):
            pg = c.new_page(); pg.on('pageerror', lambda e: errors.append(str(e))); pg.clock.set_fixed_time(datetime.fromisoformat(when))
            pg.goto(BASE + '/privacy'); pg.get_by_role('heading', level=1).wait_for(); pg.wait_for_timeout(1500); pg.evaluate('document.fonts.ready')
            card = pg.get_by_test_id('privacy-revision'); link = card.get_by_role('link')
            pg.screenshot(path=str(OUT / f'{LABEL}-screen-{width}-{day}.png'))
            print(f'{LABEL} 안내 화면 {width}px {when} 카드 {card.count()} 넘침 {pg.evaluate(WIDE)}', card.bounding_box() if card.count() else '', link.bounding_box() if link.count() else '')
            if link.count():
                for how in (lambda: (link.focus(), pg.keyboard.press('Enter')), link.click):
                    with c.expect_page() as tab: how()
                    pg.wait_for_timeout(400); tab.value.wait_for_load_state(); print('   열린 탭', len(c.pages) - 2, tab.value.url.replace(BASE, ''), tab.value.title()); tab.value.close()
        print('   오류', errors); c.close()
    # 5항 표 때문에 넘치는 중간 폭 (고치기 전부터 있던 문제)
    pg = b.new_page(); pg.route(lambda u: not u.startswith(BASE), lambda r: r.abort())
    for width in (480, 481, 600, 768, 900, 1024, 1138, 1139, 1200, 1280):
        pg.set_viewport_size({'width': width, 'height': 844}); pg.goto(BASE + '/policies/privacy.html'); print(f'{LABEL} 중간 폭 {width}px 넘침 {pg.evaluate(WIDE)}')
    b.close()
