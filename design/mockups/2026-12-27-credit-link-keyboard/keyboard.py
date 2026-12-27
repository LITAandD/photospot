"""사진 출처 링크 3개를 실제 키보드·마우스로 눌러 열리는 횟수와 주소를 잰다. 같은 화면의 캡처와 위치도 함께 남긴다.
사용: python keyboard.py <before|after> <저장 폴더> [주소]
새 창은 빈 화면으로 바꿔 채우므로 출처 사이트에는 접속하지 않는다. 시험용 프로필은 ../2026-12-27-unrated-label/capture.py 를 그대로 쓴다."""
import importlib.util, json
from pathlib import Path
from playwright.sync_api import sync_playwright

spec = importlib.util.spec_from_file_location('base', Path(__file__).resolve().parent.parent / '2026-12-27-unrated-label' / 'capture.py')
base = importlib.util.module_from_spec(spec); spec.loader.exec_module(base)
LABEL, OUT, BASE = base.LABEL, base.OUT, base.BASE
PLACE = '3e425403-dffd-54ed-8d4c-eecb2223c763'   # 경복궁: 사진 177장, 모두 링크 3개
LINKS = ['사진 출처', '사진 이용 조건', '원본 사진']
SPY = "window.__opens = []; const real = window.open; window.open = function (...a) { window.__opens.push(a.map(String)); return real.apply(this, a); };"
FOCUS = "() => { const e = document.activeElement; return { text: (e.getAttribute('aria-label') || e.textContent || '').trim(), role: e.getAttribute('role'), tag: e.tagName }; }"
LOOK = """e => { const r = e.getBoundingClientRect(), t = e.firstElementChild || e, c = getComputedStyle(t), s = getComputedStyle(e), box = e.closest('[data-testid=photo-credit]').getBoundingClientRect();
  return { x: +(r.x - box.x).toFixed(1), y: +(r.y - box.y).toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1), color: c.color, font: c.fontSize + '/' + c.lineHeight, line: c.textDecorationLine, cursor: s.cursor }; }"""
RING = "e => { const s = getComputedStyle(e); return [s.outlineStyle, s.outlineWidth, s.outlineColor, s.outlineOffset].join(' '); }"
ATTR = "e => ({ tag: e.tagName, role: e.getAttribute('role'), href: e.getAttribute('href'), target: e.getAttribute('target'), rel: e.getAttribute('rel') })"


def screens(b, name, width):
    """화면을 열고 (페이지, 출처 묶음)을 돌려준다"""
    c = base.ctx(b, width, 844); c.add_init_script(SPY)
    pg = c.new_page()
    if name == 'browse':
        pg.goto(f'{BASE}/browse/{PLACE}?city=seoul&date=2027-01-05', wait_until='domcontentloaded')
    else:
        pg.goto(f'{BASE}/place/{PLACE}?date=2027-01-05', wait_until='domcontentloaded')
    credit = pg.get_by_test_id('photo-credit').locator('visible=true')
    credit.first.wait_for(timeout=60000); pg.wait_for_timeout(2500)
    if name == 'gallery':
        pg.get_by_test_id('gallery-toggle').locator('visible=true').last.click()
        credit = pg.get_by_test_id('place-gallery').locator('visible=true').last.get_by_test_id('photo-credit')
        credit.wait_for(); pg.wait_for_timeout(1500)
    else:
        credit = credit.first
    if name == 'browse':
        credit.get_by_role('button', name='사진 안내').click(); pg.wait_for_timeout(300)
    return c, pg, credit


def press(c, pg, act):
    """act 를 하고 1.2초 동안 열린 새 창의 주소를 센다"""
    popups = []; listen = lambda p: popups.append(p)
    c.on('page', listen); here = pg.url; pg.evaluate('window.__opens = []')
    act(); pg.wait_for_timeout(1200); c.remove_listener('page', listen)
    urls = []
    for p in popups:
        try: p.wait_for_load_state('domcontentloaded', timeout=5000)
        except Exception: pass
        urls.append(p.url); p.close()
    return {'opened': len(popups), 'urls': urls, 'windowOpen': pg.evaluate('window.__opens'), 'sameTabMoved': pg.url != here}


result = {'label': LABEL, 'errors': []}
with sync_playwright() as p:
    b = p.chromium.launch()
    for name in ('place', 'gallery', 'browse'):
        for width in (390, 1280):
            c, pg, credit = screens(b, name, width)
            pg.on('pageerror', lambda e: result['errors'].append(str(e)))
            rows = {}
            for label in LINKS:
                link = credit.get_by_role('link', name=label, exact=True)
                rows[label] = {'attr': link.evaluate(ATTR), 'look': link.evaluate(LOOK)}
            credit.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(700)
            pg.screenshot(path=str(OUT / f'{LABEL}-{name}-{width}.png')); credit.screenshot(path=str(OUT / f'{LABEL}-{name}-{width}-credit.png'))
            rows['boxHeight'] = credit.evaluate('e => e.getBoundingClientRect().height'); rows['overflow'] = pg.evaluate('() => document.documentElement.scrollWidth - document.documentElement.clientWidth')
            # 여기부터 새 창은 빈 화면으로 채운다 (출처 사이트에 접속하지 않음)
            c.route(lambda u: not u.startswith(BASE), lambda r: r.fulfill(status=200, content_type='text/html', body='<title>빈 화면</title>') if r.request.resource_type == 'document' else r.abort())
            credit.get_by_role('link', name=LINKS[0], exact=True).evaluate("e => { const all = [...document.querySelectorAll('a[href],button,[tabindex=\"0\"],input')].filter(x => x.getClientRects().length); const i = all.indexOf(e); (all[i - 1] || document.body).focus(); }")
            order = []
            for label in LINKS:
                for _ in range(3):
                    pg.keyboard.press('Tab'); f = pg.evaluate(FOCUS); order.append(f['text'])
                    if f['text'] == label: break
                link = credit.get_by_role('link', name=label, exact=True)
                rows[label]['focused'] = link.evaluate('e => e === document.activeElement'); rows[label]['ring'] = link.evaluate(RING)
                if width == 390 and label == LINKS[0]: credit.screenshot(path=str(OUT / f'{LABEL}-{name}-{width}-focus.png'))
                rows[label]['enter'] = press(c, pg, lambda: pg.keyboard.press('Enter'))
                rows[label]['space'] = press(c, pg, lambda: pg.keyboard.press('Space'))
                link.focus()
            for label in LINKS:
                link = credit.get_by_role('link', name=label, exact=True)
                rows[label]['mouse'] = press(c, pg, lambda: link.click())
                if width == 390: rows[label]['touch'] = press(c, pg, lambda: link.tap())
            rows['tabOrder'] = order; result[f'{name}-{width}'] = rows; c.close()
    b.close()
(OUT / f'{LABEL}-keyboard.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
for key, rows in result.items():
    if not isinstance(rows, dict): continue
    print(key, 'Tab:', ' > '.join(rows['tabOrder']))
    for label in LINKS:
        r = rows[label]; print('  ', label, r['attr']['tag'], '| Enter', r['enter']['opened'], '| Space', r['space']['opened'], '| 마우스', r['mouse']['opened'], '| 터치', r.get('touch', {}).get('opened', '-'), '| 탭 이동', any(r[k]['sameTabMoved'] for k in ('enter', 'mouse')), '|', r['ring'], '|', r['mouse']['urls'][:1])
print('오류', result['errors'])
