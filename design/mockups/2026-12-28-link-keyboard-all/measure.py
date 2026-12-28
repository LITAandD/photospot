"""화면마다 role=link를 모두 찾아 Tab → Enter와 마우스로 눌러 열리는 횟수와 주소를 재고, 320·390·1280px 모양을 캡처한다.
사용: python measure.py <before|after> <저장 폴더> [주소] [화면 이름 일부,...]
바깥 주소의 문서는 빈 화면으로 채우고 사진은 막는다(글꼴만 받는다): 출처 사이트에 접속하지 않고, 전·후 캡처가 사진 도착 시점에 흔들리지 않는다.
시험용 프로필은 ../2026-12-27-unrated-label/capture.py 를 그대로 쓴다."""
import importlib.util, json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ONLY = sys.argv.pop(4).split(',') if len(sys.argv) > 4 else None
spec = importlib.util.spec_from_file_location('base', Path(__file__).resolve().parent.parent / '2026-12-27-unrated-label' / 'capture.py')
base = importlib.util.module_from_spec(spec); spec.loader.exec_module(base)
LABEL, OUT, BASE = base.LABEL, base.OUT, base.BASE
DATE = '2027-01-05'
SAJU = """const k = 'photospot.personal-preview.v1', v = JSON.parse(localStorage.getItem(k)); if (!v.saju) localStorage.setItem(k, JSON.stringify({ ...v,
  saju: { percents: { wood: 30, fire: 0, earth: 30, metal: 20, water: 20 }, dominant_element: 'wood' } }));"""
LINKS = """() => { document.querySelectorAll('[data-n]').forEach(e => delete e.dataset.n); let n = 0;
  return [...document.querySelectorAll('[role=link]')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden').map(e => { e.dataset.n = n++;
    const t = e.querySelector('[dir]') || e, c = getComputedStyle(t), s = getComputedStyle(e), r = e.getBoundingClientRect(), box = e.closest('[data-testid]');
    return { text: (e.getAttribute('aria-label') || e.textContent).trim(), where: box && box.dataset.testid, tag: e.tagName, href: e.getAttribute('href'), target: e.getAttribute('target'), rel: e.getAttribute('rel'),
      look: [r.x, r.y, r.width, r.height].map(v => +v.toFixed(1)).join(' '), style: [c.color, c.fontSize, c.lineHeight, c.fontFamily.slice(0, 20), c.textDecorationLine, s.cursor].join(' / ') }; }); }"""
BEFORE_IT = "e => { const all = [...document.querySelectorAll('a[href],button,input,[tabindex=\"0\"]')].filter(x => x.getClientRects().length && getComputedStyle(x).visibility !== 'hidden'); const i = all.indexOf(e); if (i > 0) all[i - 1].focus(); else document.activeElement.blur(); }"
RING = "e => { const s = getComputedStyle(e); return [s.outlineStyle, s.outlineWidth, s.outlineColor, s.outlineOffset].join(' '); }"


def expand(pg):
    for _ in range(40):
        todo = [b for b in pg.locator('[aria-expanded=false]').locator('visible=true').all() if not re.search('달력|날짜|검토용|촬영일', b.inner_text() or b.get_attribute('aria-label') or '')]
        if not todo: return
        todo[0].click(); pg.wait_for_timeout(200)


def go(path, wait=None, more=None):
    def run(pg):
        pg.goto(BASE + path, wait_until='domcontentloaded')
        if wait: pg.get_by_test_id(wait).locator('visible=true').last.wait_for(timeout=60000)
        pg.wait_for_timeout(2500)
        if more: more(pg)
        pg.evaluate('document.fonts.ready')
    return run


def near(pg):
    pg.get_by_test_id('condition-place').locator('visible=true').last.click()
    pg.get_by_role('button', name='내 주변에서 찾기', exact=True).locator('visible=true').last.click(); pg.wait_for_timeout(400)


def saju(pg):
    pg.get_by_role('button').filter(has_text=re.compile('이 날짜로|저장된|추천')).filter(has_not_text='기본 추천').locator('visible=true').first.click(); pg.wait_for_timeout(5000)


def shot_catalog(route):      # 합성 자료를 실제 자료처럼 보이게 바꿔 Google 지도 링크를 그린다
    r = route.fetch(); d = r.json(); d['mode'] = 'catalog'; route.fulfill(json=d)


def place(id): return go(f'/place/{id}?date={DATE}', 'score-details', expand)
def browse(id, city): return go(f'/browse/{id}?city={city}&date={DATE}', 'visit-check', expand)


G, D = '3e425403-dffd-54ed-8d4c-eecb2223c763', '7f590a31-602f-5277-8534-ea1f7d86bc7c'
CASES = [('첫 화면', None, go('/')), ('로그인', None, go('/login')), ('홈', 'profile', go('/home', 'place-card')), ('홈 위치 동의', 'profile', go('/home', 'place-card', near)),
         ('오행 추천', 'saju', go(f'/saju?date={DATE}', None, saju)), ('장소 경복궁', 'profile', place(G)), ('장소 덕수궁', 'profile', place(D)),
         ('장소 어니언', 'profile', place('db7cbb94-59d2-50c1-9c8e-7a748623d60d')), ('장소 네이버리뷰', 'profile', place('318a9d29-0e41-5748-a04d-5a920049f923')),
         ('장소 현대미술관', 'profile', place('28254c57-0812-5663-8078-d7dbbfc738e2')), ('장소 제주목관아', 'profile', place('0815b948-55de-53d5-8484-48fd458eab6a')),
         ('둘러보기 경복궁', None, browse(G, 'seoul')), ('둘러보기 덕수궁', None, browse(D, 'seoul')), ('둘러보기 고궁박물관', None, browse('2e36f567-36c0-542c-924a-11c5cd2d8f0c', 'seoul')),
         ('둘러보기 해운대', None, browse('0bc2406b-96ec-5d8e-8a37-16f6d5d9bc09', 'busan')), ('개인정보 안내', None, go('/privacy')),
         ('오늘의 한 컷', None, go(f'/today-shot?date={DATE}&review=open', 'shot-card'))]


def context(b, seed, width):
    if seed: c = base.ctx(b, width, 844)
    else: c = b.new_context(viewport={'width': width, 'height': 844}, device_scale_factor=2 if width < 700 else 1, is_mobile=width < 700, has_touch=width < 700, locale='ko-KR')
    if seed == 'saju': c.add_init_script(SAJU)
    def outside(route):
        if route.request.resource_type == 'document': route.fulfill(status=200, content_type='text/html', body='<title>빈 화면</title>')
        elif re.match(r'https://fonts\.(googleapis|gstatic)\.com/', route.request.url): route.continue_()
        else: route.abort()
    c.route(lambda u: not u.startswith(BASE), outside)
    return c


def press(c, pg, act):
    """act 뒤 0.7초 동안 새로 열린 창과 같은 창의 이동을 센다"""
    pops = []; listen = lambda x: pops.append(x); c.on('page', listen); here = pg.url; pg.evaluate('window.__same = 1')
    act(); pg.wait_for_timeout(700); c.remove_listener('page', listen); to = []
    for x in pops:
        try: x.wait_for_load_state('domcontentloaded', timeout=5000)
        except Exception: pass
        to.append('새 탭 ' + x.url); x.close()
    if pg.url != here: to.append(('같은 탭 ' if pg.evaluate('window.__same === 1') else '새로고침 ') + pg.url)
    return [t.replace(BASE, '') for t in to]


if __name__ == '__main__':
    result, errors = {}, []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, seed, run in CASES:
            if ONLY and not any(o in name for o in ONLY): continue
            for width in (320, 390, 1280):
                c = context(b, seed, width); pg = c.new_page(); pg.on('pageerror', lambda e: errors.append(str(e)))
                if name == '오늘의 한 컷': pg.route('**/preview/shots?*', shot_catalog)
                run(pg); start = pg.url
                tall = min(14000, 40 + pg.evaluate("Math.max(...[...document.querySelectorAll('*')].map(e => e.scrollHeight))"))
                pg.set_viewport_size({'width': width, 'height': tall}); pg.wait_for_timeout(900)
                links = pg.evaluate(LINKS); pg.mouse.move(0, 0); pg.screenshot(path=str(OUT / f'{LABEL}-{name}-{width}.png'), scale='css')
                overflow = pg.evaluate('() => document.documentElement.scrollWidth - document.documentElement.clientWidth')
                if width != 320:
                    pg.set_viewport_size({'width': width, 'height': 844}); pg.wait_for_timeout(500)
                    for i, link in enumerate(links):
                        for how in ('enter', 'mouse'):
                            if pg.url != start or pg.locator(f'[data-n="{i}"]').count() == 0: run(pg); pg.evaluate(LINKS)
                            e = pg.locator(f'[data-n="{i}"]')
                            if how == 'enter':
                                e.evaluate(BEFORE_IT); pg.keyboard.press('Tab')
                                link['tab'] = e.evaluate('e => e === document.activeElement'); link['ring'] = e.evaluate(RING)
                                link['enter'] = press(c, pg, lambda: pg.keyboard.press('Enter'))
                            else: link['mouse'] = press(c, pg, lambda: e.click(timeout=8000))
                result[f'{name}-{width}'] = {'links': links, 'overflow': overflow}; c.close()
                if width != 320:
                    print(f'## {name} {width} · 링크 {len(links)}개 · 넘침 {overflow}')
                    for l in links: print('  ', l['text'][:44], '|', l['tag'], '| Tab', l['tab'], '| Enter', len(l['enter']), '| 마우스', len(l['mouse']), '|', (l['mouse'] or ['-'])[0][:80], '|', l['look'].split()[3])
                    sys.stdout.flush()
        b.close()
    tag = '-' + ONLY[0] if ONLY else ''
    (OUT / f'{LABEL}-links{tag}.json').write_text(json.dumps({'errors': errors, **result}, ensure_ascii=False, indent=1), encoding='utf-8')
    print('페이지 오류', errors)
