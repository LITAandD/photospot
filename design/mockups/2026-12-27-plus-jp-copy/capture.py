"""홈 '촬영일 · 반경' 칸과 '정합도 판단 기준'의 전·후 캡처와 측정 (휴대폰 폭 390px, 배율 2).
사용: python capture.py <before|after|demo> <저장 폴더> [주소]   # demo = PC 체험 빌드
시험용 프로필과 도구는 ../2026-12-27-unrated-label/capture.py 를 그대로 쓴다."""
import importlib.util, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

spec = importlib.util.spec_from_file_location('base', Path(__file__).resolve().parent.parent / '2026-12-27-unrated-label' / 'capture.py')
base = importlib.util.module_from_spec(spec); spec.loader.exec_module(base)
LABEL, OUT, BASE = base.LABEL, base.OUT, base.BASE
SHEET = """() => { const vis = e => e.getClientRects().length, panel = [...document.querySelectorAll('[data-testid=condition-panel-when]')].filter(vis).pop();
  const texts = [...panel.querySelectorAll('*')].filter(e => vis(e) && e.children.length === 0 && e.textContent.trim()), last = texts[texts.length - 1], r = panel.getBoundingClientRect();
  return { lastText: last.textContent, gapBelowLast: Math.round(r.bottom - last.getBoundingClientRect().bottom), height: Math.round(r.height), plus: /Plus/.test(panel.textContent) }; }"""
OVERFLOW = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"

def shot(pg, name): pg.screenshot(path=str(OUT / f'{LABEL}-{name}.png'))
def visible(pg, test_id): return pg.get_by_test_id(test_id).locator('visible=true').last

result = {'label': LABEL, 'errors': []}
with sync_playwright() as p:
    b = p.chromium.launch()
    for width in (390, 320, 1280):
        pg = base.ctx(b, width, 844).new_page(); pg.on('pageerror', lambda e: result['errors'].append(str(e)))
        pg.goto(BASE + '/home', wait_until='domcontentloaded', timeout=60000); base.ready(pg)
        visible(pg, 'condition-when').click(); pg.get_by_text('골든아워', exact=True).locator('visible=true').last.wait_for(); pg.wait_for_timeout(500)
        row = {'sheet': pg.evaluate(SHEET), 'overflow': pg.evaluate(OVERFLOW)}
        if width == 390:
            pg.get_by_text('검색 반경', exact=True).locator('visible=true').last.evaluate("e => e.scrollIntoView({ block: 'start' })"); pg.mouse.wheel(0, -90); pg.wait_for_timeout(500); shot(pg, 'home-when-390')
        visible(pg, 'condition-when').click()
        pg.get_by_role('button', name='추천 기준 보기', exact=True).locator('visible=true').last.click()
        pg.get_by_role('button', name='정합도 판단 기준 상세', exact=True).locator('visible=true').last.click()
        line = pg.get_by_text('J/P', exact=False).locator('visible=true').last; line.wait_for()
        row |= {'jpHome': line.inner_text(), 'overflowGuide': pg.evaluate(OVERFLOW)}
        if width == 390:
            line.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(400); shot(pg, 'home-guide-390')
            pg.locator('[data-testid=place-card]').locator('visible=true').first.click(); pg.wait_for_url('**/place/**')
            visible(pg, 'scoring-guide-toggle').click(); line = visible(pg, 'scoring-guide').get_by_text('J/P', exact=False).last; line.wait_for()
            line.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(600); shot(pg, 'detail-guide-390'); row['jpDetail'] = line.inner_text()
        result[str(width)] = row; pg.context.close()
    b.close()
(OUT / f'{LABEL}-measurements.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=1))
