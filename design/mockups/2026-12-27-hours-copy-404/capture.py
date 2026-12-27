"""Before/after captures for office/hours-copy-404-1227 (390px phone width, plus 320/1280 for the 404 page).
usage: python capture.py <label: before|after> <outdir> [base-url]
Writes <label>-*.png and <label>-measurements.json into outdir. Read-only against the local demo server."""
import json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

LABEL, OUT = sys.argv[1], Path(sys.argv[2])
BASE = sys.argv[3] if len(sys.argv) > 3 else 'http://127.0.0.1:8084'
DATE = '2026-12-27'
OUT.mkdir(parents=True, exist_ok=True)
LS = {
    'photospot.personal-preview.v1': json.dumps({"profile": {"gender": "female", "birth_year": None, "height_cm": None, "pc_season": "summer_cool", "pc_subtone": None, "body_type": "wave", "mbti": None, "profile_exists": True, "height_band": None, "saju_enabled": False, "saju_element": None, "saju_percents": None}, "saju": None, "bookmarks": [], "feedback": {}}),
    'photospot.demo.tokens': json.dumps({"access": "personal-preview-access", "refresh": "personal-preview-refresh"}),
}
SEED = "const seed = %s; for (const [k, v] of Object.entries(seed)) if (!localStorage.getItem(k)) localStorage.setItem(k, v);" % json.dumps(LS)
M = {'label': LABEL, 'base': BASE, 'date': DATE}
shot = lambda pg, name, **kw: pg.screenshot(path=str(OUT / f'{LABEL}-{name}.png'), **kw)

CARD_JS = """c => { const h = c.querySelector('[data-testid=hours-summary]'); const r = c.getBoundingClientRect(); const hr = h?.getBoundingClientRect();
  return { name: c.querySelector('[data-testid=place-name]')?.textContent, hours: h?.textContent ?? null, ariaLabel: c.getAttribute('aria-label'),
    cardHeight: Math.round(r.height), hoursHeight: hr ? Math.round(hr.height) : null, hoursLines: hr ? Math.round(hr.height / 19) : null,
    hoursFontPx: h ? parseFloat(getComputedStyle(h).fontSize) : null,
    hoursClipped: h ? h.scrollHeight > h.clientHeight + 1 : null }; }"""
POSE_JS = """() => { const img = document.querySelector('[data-testid=pose-place-photo]');
  const texts = Array.from(document.querySelectorAll('[data-testid=place-pose-guide] *')).filter(e => e.children.length === 0).map(e => e.textContent);
  return { heroLoaded: !!img && img.complete && img.naturalWidth > 0, loadingText: texts.includes('사진을 불러오는 중…'),
    tipsRow: !!document.querySelector('[data-testid=pose-tips]'),
    galleryThumbsLoaded: Array.from(document.querySelectorAll('img')).filter(i => i !== img && i.complete && i.naturalWidth > 0).length }; }"""


def context(browser, width=390, height=844, dpr=2, seed=True):
    ctx = browser.new_context(viewport={'width': width, 'height': height}, device_scale_factor=dpr, is_mobile=width < 700, has_touch=width < 700, locale='ko-KR')
    if seed: ctx.add_init_script(SEED)
    return ctx


def cards(pg):
    pg.locator('[data-testid=place-card]').first.wait_for(timeout=60000)
    pg.wait_for_timeout(3500)
    return pg.locator('[data-testid=place-card]')


def card_named(pg, name):
    return pg.locator('[data-testid=place-card]').filter(has=pg.locator('[data-testid=place-name]', has_text=re.compile(f'^{re.escape(name)}$'))).first


with sync_playwright() as p:
    b = p.chromium.launch()

    # ---- 1. 없는 주소(404) ----
    M['notFound'] = {}
    for width, height in [(390, 844), (320, 640), (1280, 800)]:
        ctx = context(b, width, height, 2 if width < 700 else 1, seed=False); pg = ctx.new_page()
        response = pg.goto(BASE + '/no-such-page', wait_until='networkidle', timeout=60000)
        pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(800)
        M['notFound'][str(width)] = pg.evaluate("""() => { const s = e => getComputedStyle(e), a = document.querySelector('a'), h = document.querySelector('h1'), pp = document.querySelector('p'), r = a.getBoundingClientRect();
          const loaded = f => document.fonts.check(f);
          return { title: document.title, bodyBg: s(document.body).backgroundColor, bodyFont: s(document.body).fontFamily, h1: h.textContent, h1Color: s(h).color, h1Font: s(h).fontFamily, h1Px: s(h).fontSize, h1Weight: s(h).fontWeight,
            p: pp.textContent, pColor: s(pp).color, pPx: s(pp).fontSize, link: a.textContent, linkHref: a.getAttribute('href'), linkBg: s(a).backgroundColor, linkColor: s(a).color, linkBorder: s(a).borderTopWidth + ' ' + s(a).borderTopColor,
            linkRadius: s(a).borderTopLeftRadius, linkPx: s(a).fontSize, linkWeight: s(a).fontWeight, linkBox: [Math.round(r.width), Math.round(r.height)], linkTop: Math.round(r.top), h1Top: Math.round(h.getBoundingClientRect().top),
            plexLoaded: loaded('600 16px "IBM Plex Sans KR"'), hScroll: document.documentElement.scrollWidth > document.documentElement.clientWidth }; }""")
        M['notFound'][str(width)]['httpStatus'] = response.status
        shot(pg, f'404-{width}')
        if width == 390:
            pg.keyboard.press('Tab'); pg.wait_for_timeout(200)
            M['notFound']['390']['tabFocus'] = pg.evaluate("() => { const e = document.activeElement, s = getComputedStyle(e); return { tag: e.tagName, text: e.textContent, outline: s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.outlineColor, offset: s.outlineOffset }; }")
            shot(pg, '404-390-focus')
        ctx.close()

    # ---- 2. 둘러보기 카드 ----
    ctx = context(b); pg = ctx.new_page()
    errors = []; pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(f'{BASE}/browse?city=seoul&date={DATE}', wait_until='domcontentloaded', timeout=120000)
    cs = cards(pg)
    M['browseCards'] = [c for c in cs.evaluate_all(f'els => els.map({CARD_JS})') if c['hours']]
    M['browseTitle'] = pg.title()
    for key, name in [('reviewed', '경복궁'), ('osm', '국립현대미술관 서울관')]:
        card = card_named(pg, name)
        if card.count():
            card.scroll_into_view_if_needed(); pg.wait_for_timeout(1200)
            card.screenshot(path=str(OUT / f'{LABEL}-browse-card-{key}-390.png'))
            pg.evaluate("e => window.scrollTo(0, 0)", None)
            box = card.bounding_box()
            card.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(600)
            shot(pg, f'browse-{key}-390')
            M.setdefault('browseAria', {})[name] = card.aria_snapshot().splitlines()[0]
    # 둘러보기 상세(공개 상세): 방문 정보 카드
    card_named(pg, '경복궁').click()
    pg.locator('[data-testid=public-visit-info]').wait_for(timeout=60000); pg.wait_for_timeout(2500)
    info = pg.locator('[data-testid=public-visit-info]')
    M['browseDetail'] = {'url': pg.url, 'title': pg.title(), 'visitInfo': info.inner_text().split('\n')}
    info.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(500)
    shot(pg, 'browse-detail-visit-390')
    info.get_by_role('button').first.click(); pg.wait_for_timeout(500)
    M['browseDetail']['visitInfoOpen'] = info.inner_text().split('\n')
    info.evaluate("e => e.scrollIntoView({ block: 'start' })"); pg.wait_for_timeout(400)
    shot(pg, 'browse-detail-visit-open-390')
    pg.locator('[data-testid=visit-check-toggle]').click(); pg.wait_for_timeout(400)
    toggle = pg.locator('[data-testid=hours-toggle]')
    M['browseDetail']['hoursRowLabel'] = toggle.get_attribute('aria-label')
    toggle.click(); pg.wait_for_timeout(500)
    M['browseDetail']['hoursOpen'] = pg.locator('[data-testid=place-hours]').inner_text().split('\n')
    pg.locator('[data-testid=visit-check]').evaluate("e => e.scrollIntoView({ block: 'start' })"); pg.wait_for_timeout(400)
    shot(pg, 'browse-detail-hours-open-390')
    ctx.close()

    # ---- 3. 홈 추천 카드 + 장소 상세 ----
    ctx = context(b); pg = ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(BASE + '/home', wait_until='domcontentloaded', timeout=120000)
    cs = cards(pg)
    M['homeCards'] = [c for c in cs.evaluate_all(f'els => els.map({CARD_JS})') if c['hours']]
    M['homeTitle'] = pg.title()
    for key, name in [('reviewed', '국립고궁박물관'), ('osm', '아트선재센터')]:
        card = card_named(pg, name)
        if card.count():
            card.scroll_into_view_if_needed(); pg.wait_for_timeout(1200)
            card.screenshot(path=str(OUT / f'{LABEL}-home-card-{key}-390.png'))
            card.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(600)
            shot(pg, f'home-{key}-390')
            M.setdefault('homeAria', {})[name] = card.aria_snapshot().splitlines()[0]
    # 장소 상세: 같은 장소를 두 번 연다(휴대폰 배율 2에서는 두 번째에 사진이 이미 받아져 있다)
    M['placeLoading'] = {}
    for visit in (1, 2):
        card = card_named(pg, '국립고궁박물관'); card.scroll_into_view_if_needed(); card.click()
        pg.wait_for_url('**/place/**', timeout=30000)
        pg.locator('[data-testid=pose-place-photo]').wait_for(timeout=60000)
        pg.wait_for_function("() => { const i = document.querySelector('[data-testid=pose-place-photo]'); return i && i.complete && i.naturalWidth > 0; }", timeout=60000)
        samples = []
        for t in range(0, 7):
            samples.append({'secondsAfterHeroLoaded': t, **pg.evaluate(POSE_JS)}); pg.wait_for_timeout(1000)
        M['placeLoading'][f'dpr2-visit{visit}'] = samples
        shot(pg, f'place-visit{visit}-6s-390')
        if visit == 2:
            M['placeTitle'] = pg.title()
            row = pg.locator('[data-testid=hours-toggle]')
            M['placeHoursRowLabel'] = row.get_attribute('aria-label')
            M['placeHoursRowText'] = row.inner_text().split('\n')
            M['placeHoursRowDetailClipped'] = row.evaluate("e => { const d = e.querySelectorAll('div[dir=auto]')[1]; return d ? d.scrollWidth > d.clientWidth + 1 : null; }")
            row.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(400)
            shot(pg, 'place-hours-row-390')
            row.click(); pg.wait_for_timeout(500)
            M['placeHoursOpen'] = pg.locator('[data-testid=place-hours]').inner_text().split('\n')
            pg.locator('[data-testid=place-hours]').evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(400)
            shot(pg, 'place-hours-open-390')
        pg.go_back(); pg.locator('[data-testid=place-card]').first.wait_for(timeout=30000); pg.wait_for_timeout(1500)
    ctx.close()

    # ---- 4. 일반 모니터 배율(1배)에서 목록 → 상세 첫 진입 ----
    ctx = context(b, dpr=1); pg = ctx.new_page()
    pg.goto(BASE + '/home', wait_until='domcontentloaded', timeout=120000)
    cards(pg)
    for name in ['청계천공원', '국립고궁박물관']:
        card = card_named(pg, name)
        if not card.count(): continue
        card.scroll_into_view_if_needed(); pg.wait_for_timeout(1500); card.click()
        pg.wait_for_url('**/place/**', timeout=30000)
        pg.wait_for_function("() => { const i = document.querySelector('[data-testid=pose-place-photo]'); return i && i.complete && i.naturalWidth > 0; }", timeout=60000)
        samples = []
        for t in range(0, 7):
            samples.append({'secondsAfterHeroLoaded': t, **pg.evaluate(POSE_JS)}); pg.wait_for_timeout(1000)
        M['placeLoading'][f'dpr1-first-open-{name}'] = samples
        if name == '청계천공원': shot(pg, 'place-dpr1-first-open-6s-390')
        pg.go_back(); pg.locator('[data-testid=place-card]').first.wait_for(timeout=30000); pg.wait_for_timeout(1200)
    ctx.close()
    M['pageErrors'] = errors
    b.close()

(OUT / f'{LABEL}-measurements.json').write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding='utf-8')
brief = {k: M[k] for k in ['browseCards', 'homeCards', 'placeHoursRowLabel', 'placeHoursOpen', 'pageErrors'] if k in M}
print(json.dumps(brief, ensure_ascii=False, indent=1))
for key, samples in M['placeLoading'].items(): print(key, [(s['loadingText'], s['tipsRow']) for s in samples])
print(json.dumps(M['notFound']['390'], ensure_ascii=False))
print(json.dumps(M['browseDetail'], ensure_ascii=False, indent=1))
