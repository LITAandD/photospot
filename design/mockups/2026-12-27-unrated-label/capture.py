"""office/unrated-label-1227 전·후 캡처와 측정 (390px 휴대폰 폭, 배율 2). 네 갈래를 동시에 돌린다.
사용: python capture.py <before|after> <저장 폴더> [주소]
운영과 같은 빌드(app/dist)를 deploy.vercel.index 로 띄운 주소를 읽기만 한다."""
import json, re, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from playwright.sync_api import sync_playwright

LABEL, OUT = sys.argv[1], Path(sys.argv[2])
BASE = sys.argv[3] if len(sys.argv) > 3 else 'http://127.0.0.1:8084'
OUT.mkdir(parents=True, exist_ok=True)
# 자체 검수(12-27)와 같은 시험용 프로필: 여름 쿨 · 웨이브 · INFP
PROFILE = {"gender": "female", "birth_year": 1995, "height_cm": 165, "pc_season": "summer_cool", "pc_subtone": None, "body_type": "wave", "mbti": "INFP",
           "profile_exists": True, "height_band": None, "saju_enabled": False, "saju_element": None, "saju_percents": None}
LS = {
    'photospot.personal-preview.v1': json.dumps({"profile": PROFILE, "saju": None, "bookmarks": [], "feedback": {}}),
    'photospot.demo.tokens': json.dumps({"access": "personal-preview-access", "refresh": "personal-preview-refresh"}),
}
SEED = "const seed = %s; for (const [k, v] of Object.entries(seed)) if (!localStorage.getItem(k)) localStorage.setItem(k, v);" % json.dumps(LS)
M = {}
CARD = """els => els.map(c => { const t = id => c.querySelector(`[data-testid=${id}]`), r = t('recommendation-reason'), b = t('recommendation-badge');
  return { name: t('place-name')?.textContent, badge: b?.textContent, reason: r?.textContent, evidence: t('recommendation-evidence')?.textContent,
    reasonLines: r ? Math.round(r.getBoundingClientRect().height / 19) : null, reasonClipped: r ? r.scrollHeight > r.clientHeight + 1 : null,
    badgeClipped: b ? b.scrollWidth > b.clientWidth + 1 : null, height: Math.round(c.getBoundingClientRect().height) }; })"""


def shot(pg, name, **kw): pg.screenshot(path=str(OUT / f'{LABEL}-{name}.png'), **kw)


def ctx(b, width=390, height=844):
    c = b.new_context(viewport={'width': width, 'height': height}, device_scale_factor=2 if width < 700 else 1, is_mobile=width < 700, has_touch=width < 700, locale='ko-KR')
    c.add_init_script(SEED)
    return c


def ready(pg):
    pg.locator('[data-testid=place-card]').locator('visible=true').first.wait_for(timeout=60000)
    pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(2500)
    return pg.locator('[data-testid=place-card]').locator('visible=true')


def detail(pg, key):
    pg.wait_for_url('**/place/**', timeout=30000)
    box = pg.locator('[data-testid=score-details]').locator('visible=true').last
    box.wait_for(timeout=60000); pg.wait_for_timeout(3000)
    badge = pg.locator('[data-testid=recommendation-badge]').locator('visible=true').last
    M[key] = {'url': re.sub(r'\?.*', '', pg.url.replace(BASE, '')), 'badge': badge.inner_text(), 'score': box.inner_text().split('\n'),
              'pieName': box.locator('[data-testid=score-pie]').get_attribute('aria-label'), 'aria': box.aria_snapshot().splitlines()[:14]}
    shot(pg, f'{key}-top-390')
    box.evaluate("e => e.scrollIntoView({ block: 'start' })"); pg.wait_for_timeout(500)
    shot(pg, f'{key}-score-390')
    # 정합도 영역 전체를 한 장에 (머리의 '평가 전'과 아래 건축·자연 줄을 함께 본다)
    pg.set_viewport_size({'width': 390, 'height': 1500}); pg.wait_for_timeout(400)
    box.evaluate("e => e.scrollIntoView({ block: 'start' })"); pg.wait_for_timeout(300)
    box.screenshot(path=str(OUT / f'{LABEL}-{key}-box-390.png'))


def session(work):
    M.clear(); errors = []
    with sync_playwright() as p:
        b = p.chromium.launch(); c = ctx(b); pg = c.new_page(); pg.on('pageerror', lambda e: errors.append(str(e)))
        work(b, pg); b.close()
    return {**M, 'pageErrors': errors}


def open_home(pg):
    pg.goto(BASE + '/home', wait_until='domcontentloaded', timeout=120000)
    return ready(pg)


def part_home(b, pg):      # 홈 카드와 점수 있는 상세
    cards = open_home(pg); M['home'] = cards.evaluate_all(CARD)
    cards.first.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(1000); shot(pg, 'home-390')
    cards.first.click(); detail(pg, 'scored')


def part_cafe(b, pg):      # 카페 및 식당 목록과 평가 전 상세, 좁은 폭의 줄 수
    open_home(pg)
    with pg.expect_response(lambda r: r.url.endswith('/preview/evaluate') and r.request.post_data_json.get('place_group') == 'cafe', timeout=60000) as res:
        pg.get_by_text('카페 및 식당', exact=True).locator('visible=true').last.click()
    items = res.value.json()['recommendations']['items']
    M['cafeApi'] = [[i['place_name'], i['place_id'], i['fit_score'], i['score'], i['scoring']['score']] for i in items]
    cards = ready(pg); M['cafe'] = cards.evaluate_all(CARD)
    for width in (360, 320):
        pg.set_viewport_size({'width': width, 'height': 800}); pg.wait_for_timeout(500)
        M[f'cafe{width}'] = [[c['name'], c['reasonLines'], c['reasonClipped'], c['badgeClipped']] for c in cards.evaluate_all(CARD)]
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.wait_for_timeout(500)
    target = cards.filter(has=pg.get_by_test_id('place-name').filter(has_text='티테라피')).first
    target.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(1000); shot(pg, 'cafe-390')
    M['cafeCardAria'] = target.aria_snapshot().splitlines()[0]
    target.click(); detail(pg, 'unrated')


def part_screens(b, pg):   # 설정과 성향 화면
    pg.goto(BASE + '/settings', wait_until='domcontentloaded', timeout=60000)
    group = pg.get_by_test_id('settings-group-account'); group.wait_for(timeout=60000); pg.wait_for_timeout(1500)
    M['settings'] = group.inner_text().split('\n'); shot(pg, 'settings-390', full_page=True)
    pg.goto(BASE + '/onboarding/traits', wait_until='domcontentloaded', timeout=60000)
    pg.get_by_text('성향을 더해볼까요').locator('visible=true').first.wait_for(timeout=60000); pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(1000)
    M['traits'] = pg.locator('body').inner_text().split('\n'); shot(pg, 'traits-390')


def part_direct(b, pg):    # 주소를 직접 쳤을 때: 프로필이 있는 사람 / 없는 방문자
    fresh = b.new_context(viewport={'width': 390, 'height': 844}, locale='ko-KR').new_page()
    for key, page in (('direct', pg), ('directNoProfile', fresh)):
        M[key] = {}
        for route in ['/admin', '/support', '/accounts']:
            page.goto(BASE + route, wait_until='domcontentloaded', timeout=60000); page.wait_for_timeout(1800)
            M[key][route] = {'end': page.url.replace(BASE, ''), 'title': page.title()}


PARTS = {'home': part_home, 'cafe': part_cafe, 'screens': part_screens, 'direct': part_direct}
def run(name): return session(PARTS[name])


if __name__ == '__main__':
    result = {'label': LABEL, 'profile': 'summer_cool / wave / INFP', 'pageErrors': []}
    with ProcessPoolExecutor(4) as pool:
        for part in pool.map(run, PARTS):
            result['pageErrors'] += part.pop('pageErrors'); result.update(part)
    (OUT / f'{LABEL}-measurements.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('settings', 'direct', 'directNoProfile', 'pageErrors', 'cafeCardAria')}, ensure_ascii=False))
    print('home', [(x['name'], x['badge'], x['reason'], x['reasonLines'], x['reasonClipped']) for x in result['home'][:8]])
    print('cafe', [(x['name'], x['badge'], x['reason'], x['evidence'], x['reasonLines']) for x in result['cafe'][:8]], len(result['cafe']))
    for k in ('scored', 'unrated'): print(k, result[k]['url'], result[k]['badge'], result[k]['score'][:16], result[k]['pieName'], result[k]['aria'][:8])
