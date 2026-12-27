"""Extra after-checks: (1) how long the loading text stays after the hero photo is ready (50 ms polling),
(2) hours line width vs. column width on home/browse cards at 390 and 320, and which shorter copies would fit on one line."""
import json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8084'
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent
LS = {
    'photospot.personal-preview.v1': json.dumps({"profile": {"gender": "female", "birth_year": None, "height_cm": None, "pc_season": "summer_cool", "pc_subtone": None, "body_type": "wave", "mbti": None, "profile_exists": True, "height_band": None, "saju_enabled": False, "saju_element": None, "saju_percents": None}, "saju": None, "bookmarks": [], "feedback": {}}),
    'photospot.demo.tokens': json.dumps({"access": "personal-preview-access", "refresh": "personal-preview-refresh"}),
}
SEED = "const seed = %s; for (const [k, v] of Object.entries(seed)) if (!localStorage.getItem(k)) localStorage.setItem(k, v);" % json.dumps(LS)
POLL = """() => new Promise(done => { const out = []; const t0 = performance.now(); let ready = null;
  const tick = () => { const img = document.querySelector('[data-testid=pose-place-photo]');
    const ok = !!img && img.complete && img.naturalWidth > 0; const now = Math.round(performance.now() - t0);
    const texts = Array.from(document.querySelectorAll('[data-testid=place-pose-guide] *')).filter(e => e.children.length === 0).map(e => e.textContent);
    const loading = texts.includes('사진을 불러오는 중…');
    if (ok && ready === null) ready = now;
    out.push([now, ok, loading]);
    if (now > 4000) { const lastLoading = out.filter(o => o[1] && o[2]).map(o => o[0]); done({ heroReadyAtMs: ready, loadingSeenAfterReadyUntilMs: lastLoading.length ? Math.max(...lastLoading) : null, samples: out.length }); }
    else setTimeout(tick, 50); }; tick(); })"""
WIDTH = """c => { const h = c.querySelector('[data-testid=hours-summary]'); if (!h) return null; const cs = getComputedStyle(h);
  const cv = document.createElement('canvas').getContext('2d'); cv.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
  const w = t => Math.round(cv.measureText(t).width * 10) / 10;
  const date = (h.textContent.match(/\\d{4}-\\d{2}-\\d{2}/) || ['2026-11-12'])[0];
  return { name: c.querySelector('[data-testid=place-name]')?.textContent, text: h.textContent, columnWidth: Math.round(h.getBoundingClientRect().width), lines: Math.round(h.getBoundingClientRect().height / 19),
    textWidth: w(h.textContent), options: { ['운영시간 · 방문 전 확인 · ' + date + ' 기준']: w('운영시간 · 방문 전 확인 · ' + date + ' 기준'), ['운영시간 · 방문 전 확인하세요 · ' + date + ' 기준']: w('운영시간 · 방문 전 확인하세요 · ' + date + ' 기준'),
      ['운영시간 · 방문 전 확인해 주세요 · ' + date.slice(5) + ' 기준']: w('운영시간 · 방문 전 확인해 주세요 · ' + date.slice(5) + ' 기준'), ['운영시간 · 등록 운영시간 · 재확인 필요']: w('운영시간 · 등록 운영시간 · 재확인 필요') } }; }"""
R = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for width, height in [(390, 844), (320, 640)]:
        ctx = b.new_context(viewport={'width': width, 'height': height}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR'); ctx.add_init_script(SEED)
        for route in ['/home', '/browse?city=seoul&date=2026-12-27']:
            pg = ctx.new_page(); pg.goto(BASE + route, wait_until='domcontentloaded', timeout=120000)
            pg.locator('[data-testid=place-card]').first.wait_for(timeout=60000); pg.wait_for_timeout(3500)
            rows = [r for r in pg.locator('[data-testid=place-card]').evaluate_all(f'els => els.map({WIDTH})') if r]
            R[f'{route.split("?")[0]}@{width}'] = {'hScroll': pg.evaluate('document.documentElement.scrollWidth > document.documentElement.clientWidth'), 'cards': rows[:3]}
            if width == 320:
                card = pg.locator('[data-testid=place-card]').filter(has=pg.locator('[data-testid=hours-summary]')).first
                card.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(600)
                pg.screenshot(path=str(OUT / f'after-{route.split("?")[0].strip("/")}-hours-320.png'))
            pg.close()
        ctx.close()
    # 1배 배율: 목록 → 상세 첫 진입에서 사진이 준비된 뒤 문구가 얼마나 남는지
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1, is_mobile=True, has_touch=True, locale='ko-KR'); ctx.add_init_script(SEED)
    pg = ctx.new_page(); pg.goto(BASE + '/home', wait_until='domcontentloaded', timeout=120000)
    pg.locator('[data-testid=place-card]').first.wait_for(timeout=60000); pg.wait_for_timeout(3500)
    R['loadingAfterReady'] = {}
    for name in ['청계천공원', '국립고궁박물관', '아트선재센터']:
        card = pg.locator('[data-testid=place-card]').filter(has=pg.locator('[data-testid=place-name]', has_text=re.compile(f'^{re.escape(name)}$'))).first
        if not card.count(): continue
        card.scroll_into_view_if_needed(); pg.wait_for_timeout(1500); card.click()
        pg.wait_for_url('**/place/**', timeout=30000)
        R['loadingAfterReady'][name] = pg.evaluate(POLL)
        pg.go_back(); pg.locator('[data-testid=place-card]').first.wait_for(timeout=30000); pg.wait_for_timeout(1200)
    ctx.close(); b.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
(OUT / 'after-extra-measurements.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
