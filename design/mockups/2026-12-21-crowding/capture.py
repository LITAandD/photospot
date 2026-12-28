"""mock.html 의 휴대폰 그림을 한 장씩 캡처하고 혼잡도 줄·카드의 위치·글자·대비·터치 크기를 잰다.

사용: python capture.py   (이 폴더에서. 글꼴은 ../../../app/node_modules 의 IBM Plex Sans KR 을 쓴다)
결과: after-*.png, check-*.png, measurements.json
"""
import json
import pathlib

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
SHOTS = {
    "place-2-top": "after-place-390.png",
    "place-2-nudge": "after-place-nudge-390.png",
    "place-2-open": "after-place-open-390.png",
    "place-2alt-top": "after-place-alt-390.png",
    "place-1-replica": "check-plan1-place-replica.png",
    "browse-2-top": "after-browse-390.png",
    "browse-2-open": "after-browse-open-390.png",
    "browse-1-replica": "check-plan1-browse-replica.png",
    "widths": "after-widths.png",
}

MEASURE = r"""() => {
  const rgb = s => s.match(/[\d.]+/g).slice(0, 3).map(Number);
  const lum = c => { const a = c.map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2]; };
  const bgOf = el => { for (let e = el; e; e = e.parentElement) { const m = getComputedStyle(e).backgroundColor.match(/[\d.]+/g); if (m && (m.length < 4 || Number(m[3]) > 0)) return m.slice(0, 3).map(Number); } return [255, 255, 255]; };
  const ratio = el => { const L1 = lum(rgb(getComputedStyle(el).color)), L2 = lum(bgOf(el)); return Math.round((Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05) * 100) / 100; };
  const texts = root => [...root.querySelectorAll('*')].filter(el => el.offsetParent !== null && [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()))
    .map(el => { const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
      return { text: el.textContent.trim().slice(0, 40), fs: parseFloat(cs.fontSize), weight: cs.fontWeight, ratio: ratio(el), ariaHidden: !!el.closest('[aria-hidden=true]'),
               truncated: el.scrollWidth > el.clientWidth + 1, w: Math.round(r.width) }; });
  const out = {};
  for (const phone of document.querySelectorAll('.phone')) {
    const p = phone.getBoundingClientRect(), y = Number(phone.dataset.appliedScroll || 0);
    const rel = el => { const r = el.getBoundingClientRect(); return { screenTop: Math.round(r.top - p.top), docTop: Math.round(r.top - p.top + y), h: Math.round(r.height), w: Math.round(r.width) }; };
    const o = { scroll: y };
    const crowd = phone.querySelector('.sectionCard');
    if (crowd) { o.crowdCard = rel(crowd); const b = crowd.querySelector('.sectionRow'); o.rowButton = rel(b); o.expanded = b.getAttribute('aria-expanded'); o.texts = texts(crowd); }
    const cards = [...phone.querySelectorAll('.card')];
    if (cards.length) { o.plan1Cards = cards.map(rel); o.texts = texts(phone.querySelector('[data-plan1]')); }
    out[phone.id] = o;
  }
  out.widths = {};
  for (const strip of document.querySelectorAll('.strip')) {
    const b = strip.querySelector('.sectionRow'), d = strip.querySelector('.srDetail'), card = strip.querySelector('.sectionCard');
    out.widths[strip.id] = { stripW: strip.offsetWidth, cardH: Math.round(card.getBoundingClientRect().height), rowW: Math.round(b.getBoundingClientRect().width), rowH: Math.round(b.getBoundingClientRect().height),
      detail: d.textContent, detailTruncated: d.scrollWidth > d.clientWidth + 1, detailW: d.clientWidth, detailNeeded: d.scrollWidth, texts: texts(card) };
  }
  out.fontsLoaded = [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family + ' ' + f.weight);
  return out;
}"""

with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1800, "height": 1000}, device_scale_factor=1)
    page.goto((HERE / "mock.html").as_uri())
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(500)
    data = page.evaluate(MEASURE)
    for elem_id, name in SHOTS.items():
        page.locator(f"#{elem_id}").screenshot(path=str(HERE / name))
    # 키보드: Tab 으로 첫 혼잡도 줄에 닿고 Enter 로 펼쳐지는지
    page.reload(); page.evaluate("document.fonts.ready"); page.wait_for_timeout(300)
    page.keyboard.press("Tab")
    focus = page.evaluate("() => { const a = document.activeElement; return { cls: a.className, expanded: a.getAttribute('aria-expanded'), controls: a.getAttribute('aria-controls'), name: a.innerText.replace(/\\s+/g, ' ').trim() }; }")
    page.keyboard.press("Enter")
    focus["afterEnter"] = page.evaluate("() => document.activeElement.getAttribute('aria-expanded')")
    page.keyboard.press("Enter")
    focus["afterSecondEnter"] = page.evaluate("() => document.activeElement.getAttribute('aria-expanded')")
    data["keyboard"] = focus
    browser.close()

(HERE / "measurements.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
for k, v in data.items():
    if k in ("widths", "fontsLoaded", "keyboard"):
        print(k, json.dumps(v, ensure_ascii=False)[:900])
    else:
        print(k, {kk: vv for kk, vv in v.items() if kk != "texts"})
