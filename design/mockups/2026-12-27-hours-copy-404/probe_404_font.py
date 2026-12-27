"""QA probe: 404 page first paint while the Google Fonts stylesheet is pending (request held open), plus normal-case first paint x5 before/after."""
import json, sys, subprocess, statistics
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE = 'http://127.0.0.1:8084'; OUT = Path(sys.argv[1]); REPO = sys.argv[2]
BEFORE_HTML = subprocess.run(['git', '-C', REPO, 'show', '8c0615e:deploy/vercel/404.html'], capture_output=True).stdout.decode('utf-8')
FCP = "() => { const e = performance.getEntriesByType('paint').find(x => x.name === 'first-contentful-paint'); return e ? Math.round(e.startTime) : null; }"
R = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    # held-open stylesheet request
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2); pg = ctx.new_page(); held = []
    pg.route('https://fonts.googleapis.com/**', lambda route: held.append(route))      # never answered
    pg.goto(BASE + '/no-such-page', wait_until='commit', timeout=60000)
    R['pending'] = []
    for sec in (1, 3, 6, 10):
        pg.wait_for_timeout({1: 1000, 3: 2000, 6: 3000, 10: 4000}[sec])
        R['pending'].append({'atSec': sec, 'fcpMs': pg.evaluate(FCP), 'h1InDom': pg.evaluate("() => !!document.querySelector('h1')"), 'heldRequests': len(held)})
        pass
    held[0].abort(); pg.wait_for_timeout(800)
    R['afterRelease'] = {'fcpMs': pg.evaluate(FCP)}
    pg.screenshot(path=str(OUT / 'qa-404-fontcss-released.png'))
    ctx.close()
    # normal network, cold context each time
    for label in ('after', 'before'):
        vals = []
        for i in range(5):
            ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2); pg = ctx.new_page()
            if label == 'before': pg.route('**/no-such-page', lambda route: route.fulfill(status=404, content_type='text/html; charset=utf-8', body=BEFORE_HTML))
            pg.goto(BASE + '/no-such-page', wait_until='load', timeout=60000); pg.wait_for_timeout(1500)
            vals.append(pg.evaluate(FCP)); ctx.close()
        R[f'normalFcpMs-{label}'] = {'runs': vals, 'median': statistics.median(vals)}
    b.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
