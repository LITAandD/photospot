"""접힌 '운영시간' 줄(상세)과 카드 줄에 문구 후보가 들어가는지 실제 요소에 글을 넣어 잰다."""
import json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent))
src = (Path(__file__).parent / 'capture.py').read_text(encoding='utf-8')
ns = {'json': json}
exec(src[src.index('LS = {'):src.index("M = {'label'")], ns)
BASE, D = 'http://127.0.0.1:8084', '2026-10-06'
C = {
 'stale': [f'방문 전 확인 · {D} 기준', f'방문 전 확인 필요 · {D} 기준', f'방문 전 확인해 주세요 · {D} 기준'],
 'official': ['촬영일 시간은 공식 안내 확인', '촬영일은 공식 안내에서 확인', '촬영일 시간은 공식 안내에서 확인해 주세요'],
 'conditional': ['조건에 따라 달라요 · 시간표 확인', '조건마다 달라요 · 시간표 확인', '요일·조건에 따라 달라요 · 시간표를 확인해 주세요'],
 'missing': ['촬영일 시간 미등록 · 시간표 확인', '촬영일 시간은 등록되지 않았어요 · 시간표를 확인해 주세요'],
 'old': ['등록 운영시간 · 재확인 필요', '영업시간 확인 필요 (2026-11-12 확인)', '촬영일 운영시간 · 공식 안내 확인', '등록 운영시간 · 상세 안내 확인', '촬영일 시간 미등록 · 상세 안내 확인'],
}
ROW = """(row, [title, texts]) => { const t = row.querySelectorAll('div[dir=auto]'); const a = t[0], d = t[1]; const keep = [a.textContent, d.textContent]; a.textContent = title; const out = {};
 for (const x of texts) { d.textContent = x; const r = document.createRange(); r.selectNodeContents(d); out[x] = [Math.round(d.scrollWidth), d.scrollWidth > d.clientWidth]; }
 d.textContent = '가'.repeat(60); const avail = d.clientWidth; a.textContent = keep[0]; d.textContent = keep[1]; return { avail, out }; }"""
CARD = """(h, texts) => { const keep = h.textContent, out = {}; for (const x of texts) { h.textContent = '운영시간 · ' + x; out[x] = Math.round(h.getBoundingClientRect().height / 19); } h.textContent = keep; return { column: Math.round(h.getBoundingClientRect().width), out }; }"""
allt = [x for v in C.values() for x in v]
R = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in [(390, 844), (360, 740), (320, 640), (1280, 800)]:
        ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2 if w < 700 else 1, is_mobile=w < 700, has_touch=w < 700, locale='ko-KR'); ctx.add_init_script(ns['SEED'])
        pg = ctx.new_page(); pg.goto(BASE + '/browse?city=seoul&date=2026-12-27', wait_until='domcontentloaded', timeout=120000)
        pg.locator('[data-testid=hours-summary]').first.wait_for(timeout=60000); pg.wait_for_timeout(1500)
        R[f'browse@{w}'] = pg.locator('[data-testid=hours-summary]').first.evaluate(CARD, allt)
        pg.goto(BASE + '/home', wait_until='domcontentloaded', timeout=120000)
        pg.locator('[data-testid=hours-summary]').first.wait_for(timeout=60000); pg.wait_for_timeout(1500)
        R[f'home@{w}'] = pg.locator('[data-testid=hours-summary]').first.evaluate(CARD, allt)
        pg.locator('[data-testid=place-card]').filter(has=pg.locator('[data-testid=hours-summary]')).first.click()
        row = pg.locator('[data-testid=hours-toggle]').first; row.wait_for(timeout=60000); pg.wait_for_timeout(2000)
        for title in ['운영시간', '관람·운영시간']: R[f'row {title}@{w}'] = row.evaluate(ROW, [title, allt])
        ctx.close()
    b.close()
cols = list(R)
print('avail/column', {k: v.get('avail', v.get('column')) for k, v in R.items()})
for g, xs in C.items():
    for x in xs:
        print(g.ljust(12), x, '|', ' '.join(f"{k}:{(str(v['out'][x])+'줄') if 'column' in v else ('잘림' if v['out'][x][1] else 'ok')}" for k, v in R.items()), '| px', R['row 관람·운영시간@320']['out'][x][0])
(Path(__file__).parent / 'copy-fit.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
