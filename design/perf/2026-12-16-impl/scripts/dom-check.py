"""DOM check for PR1 (card photo width 500 + srcset): which srcset/sizes each card <img> carries, which candidate the
browser picked (currentSrc), and that protected (no-modification) photos keep contain / no srcset.

  python -I -X utf8 dom-check.py <origin> <state.json> <out.json> [--dpr N]

Visits browse / home / saved / detail in a mobile (390x844 DPR2) and a desktop (1280x800) context, no throttling.
"""
import json, re, sys
from playwright.sync_api import sync_playwright

MOBILE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
DESKTOP = dict(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
SCREENS = [("browse", "/browse?city=seoul&date=2026-12-16", "[data-testid=place-card]"), ("home", "/home", "[data-testid=place-card]"),
           ("saved", "/saved", "[data-testid=saved-tile]"), ("detail", "/place/3e425403-dffd-54ed-8d4c-eecb2223c763?date=2026-12-16", "[data-testid=place-actions]")]
IMGS = """
() => Array.from(document.querySelectorAll('img[data-testid=place-photo-image]')).map(i => {
  const cs = getComputedStyle(i); const r = i.getBoundingClientRect();
  return { src: i.getAttribute('src'), srcset: i.getAttribute('srcset'), sizes: i.getAttribute('sizes'), currentSrc: i.currentSrc,
    objectFit: cs.objectFit, borderRadius: cs.borderRadius, parentRadius: getComputedStyle(i.parentElement).borderRadius, overflow: getComputedStyle(i.parentElement).overflow,
    cssW: Math.round(r.width), cssH: Math.round(r.height), naturalW: i.naturalWidth, naturalH: i.naturalHeight, complete: i.complete, alt: i.alt,
    card: (i.closest('[data-testid=place-card],[data-testid=saved-tile]') || {}).textContent ? (i.closest('[data-testid=place-card],[data-testid=saved-tile]').textContent || '').slice(0, 24) : null };
})
"""
def width_of(u):
    m = re.search(r"/(\d+)px-", u or ""); return int(m.group(1)) if m else ("orig" if u else None)

def main(origin, state_path, out_path, dpr=None):
    state = json.load(open(state_path, encoding="utf8")); report = {}
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for form, opts in (("mobile", MOBILE), ("desktop", DESKTOP)):
            o = dict(opts)
            if dpr: o["device_scale_factor"] = dpr
            ctx = b.new_context(**o, locale="ko-KR", storage_state=state, geolocation={"latitude": 37.5796, "longitude": 126.977}, permissions=["geolocation"])
            for label, path, ready in SCREENS:
                pg = ctx.new_page(); resp = []
                pg.on("response", lambda r: resp.append({"url": r.url, "status": r.status}) if r.request.resource_type == "image" or "wikimedia" in r.url or "visitkorea" in r.url else None)
                pg.on("requestfailed", lambda r: resp.append({"url": r.url, "status": None, "failed": r.failure}) if r.resource_type == "image" else None)
                pg.goto(origin + path, wait_until="commit", timeout=120000); pg.locator(ready).first.wait_for(timeout=90000)
                if label == "detail":
                    pg.wait_for_timeout(1500)
                    tog = pg.locator("[data-testid=gallery-toggle]")
                    if tog.count() and pg.locator("img[data-testid=place-photo-image]").count() < 2: tog.first.click(); pg.wait_for_timeout(1500)
                pg.wait_for_timeout(2500)
                # make the lazy images near the viewport resolve currentSrc; no scrolling, so layout = first screen
                imgs = pg.evaluate(IMGS)
                for i in imgs:
                    i["srcWidth"] = width_of(i["src"]); i["chosenWidth"] = width_of(i["currentSrc"]) if i["currentSrc"] else None
                    i["srcsetWidths"] = re.findall(r"(\d+)w", i["srcset"] or "")
                failed = [r for r in resp if r["status"] is None or (r["status"] or 0) >= 400]
                report[f"{label}-{form}"] = {"path": path, "dpr": o["device_scale_factor"], "img_count": len(imgs), "images": imgs,
                                             "image_responses": len(resp), "failed_responses": failed,
                                             "requested_widths": sorted({str(width_of(r["url"])) for r in resp if r["status"] and r["status"] < 400})}
                print(f"{label}-{form}: imgs={len(imgs)} responses={len(resp)} failed={len(failed)} chosen={[i['chosenWidth'] for i in imgs if i['currentSrc']]} srcset={[bool(i['srcset']) for i in imgs]} fit={[i['objectFit'] for i in imgs]}", flush=True)
                pg.close()
            ctx.close()
        b.close()
    json.dump(report, open(out_path, "w", encoding="utf8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    a = sys.argv[1:]; dpr = None
    if "--dpr" in a: k = a.index("--dpr"); dpr = float(a[k + 1]); del a[k:k + 2]
    main(a[0], a[1], a[2], dpr)
