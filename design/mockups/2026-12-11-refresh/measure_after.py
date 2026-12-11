"""시안(mock.html) 첫 화면 측정: 글자 덩어리·글자 크기 종류·색 수·첫 카드 위치·동작 버튼 위치"""
import glob, json, os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

html = Path(sys.argv[1]).resolve(); OUT = Path(sys.argv[2])
JS = """
(el) => {
  const base = el.getBoundingClientRect(); const vh = 844;
  const rel = (r) => ({ top: Math.round(r.top - base.top), bottom: Math.round(r.bottom - base.top), w: Math.round(r.width), h: Math.round(r.height) });
  const inView = (r) => r.h > 0 && r.bottom > 0 && r.top < vh;
  let textBlocks = 0; const colors = new Set(), bgs = new Set(), sizes = {}, radii = new Set(); const small = []; let buttons = 0;
  for (const n of el.querySelectorAll('*')) {
    const r = rel(n.getBoundingClientRect()); if (!inView(r)) continue;
    const cs = getComputedStyle(n);
    const own = [...n.childNodes].filter(x => x.nodeType === 3).map(x => x.textContent.trim()).join('');
    if (own) { textBlocks++; colors.add(cs.color); const fs = Math.round(parseFloat(cs.fontSize)); sizes[fs] = (sizes[fs] || 0) + 1; }
    if (cs.backgroundColor !== 'rgba(0, 0, 0, 0)') bgs.add(cs.backgroundColor);
    if (cs.borderTopLeftRadius !== '0px' && cs.borderTopWidth !== '0px') radii.add(cs.borderTopLeftRadius);
    if (n.matches('.ib,.btn,.chip,.link,.textlink,.rowi,.sec .h,.cardA,.cardB,.tile,.cond>div')) { buttons++; if (r.h < 44 && !n.matches('.link')) small.push([n.className, r.w, r.h]); }
  }
  const first = el.querySelector('.cardA,.cardB,.tile'); const h1 = el.querySelector('h1');
  const bar = el.querySelector('.actionbar'); const btnrow = el.querySelector('.btnrow');
  return { textBlocks, textColors: [...colors], bgColors: [...bgs], fontSizes: sizes, radii: [...radii], buttons, small,
    firstCardTop: first ? rel(first.getBoundingClientRect()).top : null, h1Top: h1 ? rel(h1.getBoundingClientRect()).top : null,
    actionTop: bar ? rel(bar.getBoundingClientRect()).top : btnrow ? rel(btnrow.getBoundingClientRect()).top : null,
    fullHeight: Math.round(el.scrollHeight) };
}
"""
exe = next(iter(sorted(glob.glob(os.path.expandvars(r"%LOCALAPPDATA%/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell.exe")))), None)
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"], executable_path=exe)
    pg = b.new_page(viewport={"width": 1400, "height": 1000})
    pg.goto(html.as_uri(), wait_until="load"); pg.wait_for_timeout(1500)
    for el in pg.query_selector_all('[data-shot$="-full"]'):
        name = el.get_attribute("data-shot").replace("-full", "")
        res[name] = el.evaluate(JS)
        d = res[name]
        print(name, "text", d["textBlocks"], "sizes", d["fontSizes"], "colors", len(d["textColors"]), "+", len(d["bgColors"]), "bg radii", d["radii"],
              "firstCard", d["firstCardTop"], "action", d["actionTop"], "full", d["fullHeight"], "small", d["small"])
    b.close()
(OUT / "measurements-after.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
