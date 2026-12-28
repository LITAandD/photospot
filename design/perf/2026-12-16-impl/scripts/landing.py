"""Landing (/) image + LCP measurement with Playwright + CDP, for PR4 (p-ark-interior 780px mobile variant).

Derived from design/perf/2026-12-16-impl/scripts/images.py (photospot-perf-impl): throttle / new_context / OBSERVER /
ImageLog / wait_quiet are the same idea; the landing page needs no seed/state (pre-login screen).

  python -I -X utf8 landing.py <origin> <outDir> <runs> <mobile|desktop> [--dpr N]
      per run: fresh context, empty cache, mobile 390x844 DPR2 CPUx4 slow-4G / desktop 1280x800 DPR1.
      records every image response (URL / status / bytes on the wire), image transfer total, FCP, LCP (+element/URL),
      time until the "시작하기" button is visible, and the p-ark / momos DOM nodes (img src or background-image, CSS size).
      writes landing-<form>[-dprN]-run<n>.json, summary-landing-<form>[-dprN].json, landing-<390|1280>[-dprN].png (run 1).
  python -I -X utf8 landing.py widths <origin> <outDir> [--dpr N] [--widths 390,599,600,1280]
      opens / at each CSS width (no throttle), records which p-ark file the DOM uses, its rendered CSS size, DPR,
      needed device pixels vs. the delivered file's natural width. writes dom-widths[-dprN].json.
"""
import json, os, re, statistics, sys, time
from urllib.parse import unquote
from collections import Counter
from playwright.sync_api import sync_playwright

MOBILE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
DESKTOP = dict(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
# Lighthouse "slow 4G" simulated: 150ms RTT, 1.6Mbps down, 750kbps up, CPU x4. Desktop preset: 40ms, 10Mbps, CPU x1.
THROTTLE = {
    "mobile": dict(cpu=4, latency=150, download=1.6 * 1024 * 1024 / 8, upload=750 * 1024 / 8),
    "desktop": dict(cpu=1, latency=40, download=10 * 1024 * 1024 / 8, upload=10 * 1024 * 1024 / 8),
}
OBSERVER = """
window.__perf = { lcp: null, cls: 0, longTasks: [], fcp: null };
try {
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.lcp = { t: e.startTime, size: e.size, url: e.url || null, tag: e.element ? e.element.tagName + (e.element.className ? '.' + String(e.element.className).slice(0, 40) : '') : null, text: e.element ? (e.element.textContent || '').slice(0, 40) : null }; }).observe({ type: 'largest-contentful-paint', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__perf.cls += e.value; }).observe({ type: 'layout-shift', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.longTasks.push({ t: e.startTime, d: e.duration }); }).observe({ type: 'longtask', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (e.name === 'first-contentful-paint') window.__perf.fcp = e.startTime; }).observe({ type: 'paint', buffered: true });
} catch (e) { window.__perfError = String(e); }
"""
# p-ark / momos nodes: react-native-web <Image> renders a wrapper div holding a background-image div and/or an <img>.
PHOTO_DOM = """
() => {
  const out = [];
  const bgUrl = (el) => { const b = getComputedStyle(el).backgroundImage || ''; const m = b.match(/url\\(["']?([^"')]+)["']?\\)/); return m ? m[1] : null; };
  for (const el of document.querySelectorAll('img, div')) {
    let url = null, kind = null;
    if (el.tagName === 'IMG') { url = el.currentSrc || el.src; kind = 'img'; }
    else { url = bgUrl(el); kind = 'background'; }
    if (!url || !/p-ark|momos|photography/i.test(url)) continue;
    const r = el.getBoundingClientRect();
    out.push({ kind, url, file: ((decodeURIComponent(url).match(/([\\w.-]+\\.(?:webp|png|jpe?g|gif|svg))/i) || [null, url])[1]), cssW: Math.round(r.width), cssH: Math.round(r.height), top: Math.round(r.top), left: Math.round(r.left),
      naturalW: el.naturalWidth || null, naturalH: el.naturalHeight || null, alt: el.getAttribute('alt') || el.getAttribute('aria-label') || null, visible: r.width > 0 && r.height > 0 });
  }
  return { dpr: window.devicePixelRatio, innerWidth: window.innerWidth, nodes: out };
}
"""
COLLECT = """
() => {
  const p = window.__perf; const nav = performance.getEntriesByType('navigation')[0];
  const res = performance.getEntriesByType('resource').map(r => ({ url: r.name, type: r.initiatorType, start: r.startTime, dur: r.duration, transfer: r.transferSize, encoded: r.encodedBodySize, decoded: r.decodedBodySize }));
  const fcp = p.fcp ?? (performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime ?? null;
  const tbt = p.longTasks.filter(t => fcp == null || t.t >= fcp).reduce((s, t) => s + Math.max(0, t.d - 50), 0);
  return { fcp, lcp: p.lcp, cls: p.cls, tbt, longTasks: p.longTasks.length, resources: res,
    nav: nav ? { ttfb: nav.responseStart, domContentLoaded: nav.domContentLoadedEventEnd, load: nav.loadEventEnd, transfer: nav.transferSize } : null,
    domNodes: document.getElementsByTagName('*').length, perfError: window.__perfError || null };
}
"""
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif", ".ico")
DPR_OVERRIDE = None

def new_context(browser, form, width=None):
    opts = dict(MOBILE if form == "mobile" else DESKTOP)
    if width: opts["viewport"] = {"width": width, "height": 844 if width < 840 else 800}
    if DPR_OVERRIDE: opts["device_scale_factor"] = DPR_OVERRIDE
    return browser.new_context(**opts, locale="ko-KR")

def throttle(page, form, cdp=None):
    cdp = cdp or page.context.new_cdp_session(page)
    t = THROTTLE[form]
    cdp.send("Network.enable")
    cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": t["latency"], "downloadThroughput": t["download"], "uploadThroughput": t["upload"]})
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": t["cpu"]})
    return cdp

def is_image(url, mime, rtype):
    u = unquote(url).split("#")[0].lower()
    return (rtype or "").lower() == "image" or (mime or "").startswith("image/") or u.endswith(IMG_EXT)

def short(url):
    """File name of an asset URL. Metro dev server serves /assets/?unstable_path=.%2Fassets%2Fphotography/x.webp, so decode first."""
    m = re.search(r"([\w.-]+\.(?:webp|png|jpe?g|gif|svg|avif|ico))", unquote(url), re.I)
    return m.group(1) if m else url.split("?")[0].split("/")[-1]

class ImageLog:
    """Joins CDP Network.responseReceived / loadingFinished / loadingFailed by requestId."""
    def __init__(self):
        self.req = {}; self.pending = set(); self.last_event = time.time()
    def attach(self, cdp):
        def on_req(e):
            self.req.setdefault(e["requestId"], {})["url"] = e["request"]["url"]
            self.req[e["requestId"]]["type"] = e.get("type"); self.pending.add(e["requestId"]); self.last_event = time.time()
        def on_resp(e):
            r = self.req.setdefault(e["requestId"], {})
            r.update(url=e["response"]["url"], status=e["response"]["status"], mime=e["response"].get("mimeType"), type=e.get("type"))
        def on_fin(e):
            self.req.setdefault(e["requestId"], {})["bytes"] = e.get("encodedDataLength", 0); self.pending.discard(e["requestId"]); self.last_event = time.time()
        def on_fail(e):
            r = self.req.setdefault(e["requestId"], {}); r["failed"] = e.get("errorText"); self.pending.discard(e["requestId"]); self.last_event = time.time()
        cdp.on("Network.requestWillBeSent", on_req); cdp.on("Network.responseReceived", on_resp)
        cdp.on("Network.loadingFinished", on_fin); cdp.on("Network.loadingFailed", on_fail)
    def images(self):
        out = []
        for r in self.req.values():
            if "url" not in r or not is_image(r["url"], r.get("mime"), r.get("type")): continue
            out.append({"url": r["url"], "file": short(r["url"]), "status": r.get("status"), "bytes": r.get("bytes", 0), "mime": r.get("mime"), "failed": r.get("failed")})
        return out

def wait_quiet(pg, log, timeout=20.0, quiet=1.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not log.pending and time.time() - log.last_event >= quiet: return True
        pg.wait_for_timeout(250)
    return False

def summarize_images(imgs):
    ok = [i for i in imgs if i["status"] and 200 <= i["status"] < 300]
    bad = [i for i in imgs if not i["status"] or i["status"] >= 400]
    photos = [i for i in ok if re.search(r"p-ark|momos|photography", i["url"], re.I)]
    return {"image_requests": len(imgs), "image_ok": len(ok), "image_failed": len(bad),
            "image_transferKB": round(sum(i["bytes"] for i in ok) / 1024, 1),
            "photo_transferKB": round(sum(i["bytes"] for i in photos) / 1024, 1),
            "photos": [{"file": i["file"], "status": i["status"], "bytes": i["bytes"]} for i in photos],
            "p_ark_files": sorted({i["file"] for i in photos if "p-ark" in i["file"]}),
            "all": [{"file": i["file"], "status": i["status"], "bytes": i["bytes"]} for i in imgs]}

def tag(form):
    return form + (f"-dpr{int(DPR_OVERRIDE) if float(DPR_OVERRIDE).is_integer() else DPR_OVERRIDE}" if DPR_OVERRIDE else "")

def run(origin, out, runs, form):
    os.makedirs(out, exist_ok=True)
    shot_w = 390 if form == "mobile" else 1280
    results = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for i in range(1, runs + 1):
            ctx = new_context(b, form); pg = ctx.new_page(); errors = []
            pg.on("pageerror", lambda e: errors.append(str(e))); pg.add_init_script(OBSERVER)
            cdp = pg.context.new_cdp_session(pg); log = ImageLog(); log.attach(cdp); throttle(pg, form, cdp)
            t_nav = time.time()
            pg.goto(origin + "/", wait_until="commit", timeout=120000)
            try: pg.get_by_text("시작하기", exact=True).last.wait_for(timeout=90000); cta_ms = round((time.time() - t_nav) * 1000)
            except Exception as e: errors.append(f"cta timeout: {e}"); cta_ms = None
            pg.wait_for_timeout(2500)
            quiet = wait_quiet(pg, log, timeout=20.0)
            data = pg.evaluate(COLLECT)
            data["photo_dom"] = pg.evaluate(PHOTO_DOM)
            imgs = log.images()
            data.update({"form": form, "dpr": DPR_OVERRIDE or (2 if form == "mobile" else 1), "run": i, "cta_visible_ms": cta_ms, "errors": errors[:5],
                         "images": imgs, "img_summary": summarize_images(imgs), "network_quiet_reached": quiet})
            if i == 1:
                pg.screenshot(path=os.path.join(out, f"landing-{shot_w}{'-dpr' + str(int(DPR_OVERRIDE)) if DPR_OVERRIDE else ''}.png"), full_page=False)
            json.dump(data, open(os.path.join(out, f"landing-{tag(form)}-run{i}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
            s = data["img_summary"]; lcp = data["lcp"]
            print(f"landing-{tag(form)}-run{i}: fcp={data['fcp'] and round(data['fcp'])} lcp={lcp and round(lcp['t'])} lcp_url={lcp and lcp['url'] and short(lcp['url'])} cta={cta_ms} imgKB={s['image_transferKB']} photoKB={s['photo_transferKB']} p_ark={s['p_ark_files']} photos={[(x['file'], x['status'], x['bytes']) for x in s['photos']]} quiet={quiet} err={errors[:1]}", flush=True)
            results.append(data); ctx.close()
        b.close()
    med = lambda f: statistics.median([f(v) for v in results if f(v) is not None]) if any(f(v) is not None for v in results) else None
    S = lambda k: med(lambda v: v["img_summary"][k])
    photo_files = Counter()
    for v in results:
        for x in v["img_summary"]["photos"]: photo_files[f"{x['file']} ({x['status']}, {x['bytes']} B)"] += 1
    summary = {"n": len(results), "form": form, "dpr": results[0]["dpr"], "path": "/",
               "image_requests": S("image_requests"), "image_failed": S("image_failed"), "image_transferKB": S("image_transferKB"), "photo_transferKB": S("photo_transferKB"),
               "fcp": med(lambda v: v["fcp"]), "lcp": med(lambda v: v["lcp"]["t"] if v["lcp"] else None), "cls": med(lambda v: v["cls"]), "cta_visible_ms": med(lambda v: v["cta_visible_ms"]),
               "lcp_element": next((v["lcp"] for v in results if v["lcp"]), None),
               "lcp_elements_all": [v["lcp"] and {"t": round(v["lcp"]["t"]), "url": v["lcp"]["url"] and short(v["lcp"]["url"]), "tag": v["lcp"]["tag"], "text": v["lcp"]["text"]} for v in results],
               "photo_files_total": dict(photo_files), "photo_dom": results[0]["photo_dom"],
               "network_quiet_reached": [v["network_quiet_reached"] for v in results], "errors": [v["errors"] for v in results]}
    json.dump(summary, open(os.path.join(out, f"summary-landing-{tag(form)}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))

def widths(origin, out, ws):
    os.makedirs(out, exist_ok=True); rows = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for w in ws:
            form = "mobile" if w < 840 else "desktop"
            ctx = new_context(b, form, width=w); pg = ctx.new_page()
            cdp = pg.context.new_cdp_session(pg); log = ImageLog(); log.attach(cdp); cdp.send("Network.enable"); cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
            pg.goto(origin + "/", wait_until="commit", timeout=120000)
            pg.get_by_text("시작하기", exact=True).last.wait_for(timeout=90000)
            pg.wait_for_timeout(1500); wait_quiet(pg, log, timeout=15.0)
            dom = pg.evaluate(PHOTO_DOM)
            # natural size of the delivered file (background-image nodes have no naturalWidth): load it via Image()
            for n in dom["nodes"]:
                if not n["naturalW"]:
                    nat = pg.evaluate("u => new Promise(r => { const i = new Image(); i.onload = () => r([i.naturalWidth, i.naturalHeight]); i.onerror = () => r([null, null]); i.src = u; })", n["url"])
                    n["naturalW"], n["naturalH"] = nat
                n["neededW_px"] = round(n["cssW"] * dom["dpr"]); n["neededH_px"] = round(n["cssH"] * dom["dpr"])
                n["covers"] = bool(n["naturalW"] and n["naturalW"] >= n["neededW_px"] and n["naturalH"] >= n["neededH_px"])
            imgs = log.images()
            row = {"width": w, "dpr": dom["dpr"], "innerWidth": dom["innerWidth"], "p_ark_requested": sorted({i["file"] for i in imgs if "p-ark" in i["file"]}),
                   "photos_requested": [{"file": i["file"], "status": i["status"], "bytes": i["bytes"]} for i in imgs if re.search(r"p-ark|momos|photography", i["url"], re.I)],
                   "nodes": [n for n in dom["nodes"] if n["visible"]]}
            rows.append(row)
            pa = [n for n in row["nodes"] if "p-ark" in n["file"]]
            print(f"width={w} dpr={dom['dpr']} p-ark requested={row['p_ark_requested']} dom={[(n['kind'], n['file'], f'{n['cssW']}x{n['cssH']}css', f'need {n['neededW_px']}x{n['neededH_px']}', f'file {n['naturalW']}x{n['naturalH']}', 'covers' if n['covers'] else 'UNDERSIZED') for n in pa]}", flush=True)
            ctx.close()
        b.close()
    json.dump(rows, open(os.path.join(out, f"dom-widths{'-dpr' + str(int(DPR_OVERRIDE)) if DPR_OVERRIDE else ''}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    a = sys.argv[1:]
    if "--dpr" in a:
        k = a.index("--dpr"); DPR_OVERRIDE = float(a[k + 1]); del a[k:k + 2]
    ws = [390, 599, 600, 1280]
    if "--widths" in a:
        k = a.index("--widths"); ws = [int(x) for x in a[k + 1].split(",")]; del a[k:k + 2]
    if a and a[0] == "widths": widths(a[1], a[2], ws)
    else:
        origin, out, runs, form = a[0], a[1], int(a[2]), a[3]
        assert form in ("mobile", "desktop"), "form must be mobile|desktop"
        run(origin, out, runs, form)
