"""Image-request measurement for the card screens (home / browse / saved) with Playwright + CDP.

Based on design/perf/2026-12-12-audit/scripts/measure.py (seed / throttle / new_context / OBSERVER / COLLECT
are copied unchanged). Adds per-image accounting so PR1 (card thumbnail width 800 -> 500 + srcset) can be
compared before / after with the same script.

  python -I -X utf8 images.py seed <origin> <state.json>                         # onboard once, save storage state
  python -I -X utf8 images.py <origin> <state.json> <outDir> <runs> <mobile|desktop> [--dpr N]   # measure (run keyword optional; --dpr overrides device_scale_factor)

Per run (fresh context, empty cache, CPU/network throttled like measure.py):
  - every image response: URL, status, mime, CDP encodedDataLength (bytes on the wire), width parsed from "<N>px-"
  - FCP / LCP / CLS from the same PerformanceObserver as measure.py
  - resource-timing transferSize for images as a cross-check
Outputs: <label>-<form>-run<n>.json, summary-images-<form>.json, <label>-390.png (mobile) / <label>-1280.png (desktop).
"""
import json, os, re, statistics, sys, time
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
window.__perf = { lcp: null, cls: 0, longTasks: [], events: [], fcp: null };
try {
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.lcp = { t: e.startTime, size: e.size, url: e.url || null, tag: e.element ? e.element.tagName + (e.element.className ? '.' + String(e.element.className).slice(0, 40) : '') : null, text: e.element ? (e.element.textContent || '').slice(0, 40) : null }; }).observe({ type: 'largest-contentful-paint', buffered: true });
  window.__perf.shifts = [];
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) { window.__perf.cls += e.value; if (e.value > 0.005) window.__perf.shifts.push({ t: e.startTime, v: e.value, nodes: (e.sources || []).slice(0, 3).map(s => s.node ? (s.node.tagName + '#' + (s.node.getAttribute && (s.node.getAttribute('data-testid') || s.node.getAttribute('aria-label') || '')) + ':' + (s.node.textContent || '').slice(0, 30)) : '?') }); } }).observe({ type: 'layout-shift', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.longTasks.push({ t: e.startTime, d: e.duration }); }).observe({ type: 'longtask', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.events.push({ t: e.startTime, d: e.duration, name: e.name, target: e.target ? (e.target.getAttribute && (e.target.getAttribute('data-testid') || e.target.getAttribute('aria-label'))) || e.target.tagName : null, delay: e.processingStart - e.startTime }); }).observe({ type: 'event', buffered: true, durationThreshold: 16 });
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (e.name === 'first-contentful-paint') window.__perf.fcp = e.startTime; }).observe({ type: 'paint', buffered: true });
} catch (e) { window.__perfError = String(e); }
"""
COLLECT = """
() => {
  const p = window.__perf; const nav = performance.getEntriesByType('navigation')[0];
  const res = performance.getEntriesByType('resource').map(r => ({ url: r.name, type: r.initiatorType, start: r.startTime, dur: r.duration, transfer: r.transferSize, encoded: r.encodedBodySize, decoded: r.decodedBodySize }));
  const fcp = p.fcp ?? (performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime ?? null;
  const tbt = p.longTasks.filter(t => fcp == null || t.t >= fcp).reduce((s, t) => s + Math.max(0, t.d - 50), 0);
  const imgs = Array.from(document.images).map(i => ({ src: i.currentSrc || i.src, srcset: i.getAttribute('srcset'), sizes: i.getAttribute('sizes'), w: i.clientWidth, h: i.clientHeight, nw: i.naturalWidth, nh: i.naturalHeight, complete: i.complete }));
  return { fcp, lcp: p.lcp, cls: p.cls, shifts: p.shifts, longTasks: p.longTasks, tbt, resources: res, imgElements: imgs,
    nav: nav ? { ttfb: nav.responseStart, domContentLoaded: nav.domContentLoadedEventEnd, load: nav.loadEventEnd, transfer: nav.transferSize, decoded: nav.decodedBodySize } : null,
    domNodes: document.getElementsByTagName('*').length, perfError: window.__perfError || null };
}
"""
SCREENS = [("browse", "/browse?city=seoul&date=2026-12-16"), ("home", "/home"), ("saved", "/saved")]
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif", ".ico")
WIDTH_RE = re.compile(r"/(\d+)px-")

DPR_OVERRIDE = None  # set by --dpr N (optional); default keeps MOBILE DPR2 / DESKTOP DPR1

def new_context(browser, form, state=None):
    opts = dict(MOBILE if form == "mobile" else DESKTOP)
    if DPR_OVERRIDE: opts["device_scale_factor"] = DPR_OVERRIDE
    ctx = browser.new_context(**opts, locale="ko-KR", storage_state=state,
                              geolocation={"latitude": 37.5796, "longitude": 126.977}, permissions=["geolocation"])
    return ctx

def throttle(page, form, cdp=None):
    cdp = cdp or page.context.new_cdp_session(page)
    t = THROTTLE[form]
    cdp.send("Network.enable")
    cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": t["latency"], "downloadThroughput": t["download"], "uploadThroughput": t["upload"]})
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": t["cpu"]})
    return cdp

def vis(loc): return loc.locator("visible=true").last

def seed(origin, state_path):
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        ctx = new_context(b, "mobile"); pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(origin + "/", wait_until="domcontentloaded", timeout=120000)
        pg.get_by_text("시작하기", exact=True).last.wait_for(timeout=60000); pg.get_by_text("시작하기", exact=True).last.click()
        pg.get_by_text("모두 동의", exact=True).last.wait_for(timeout=60000); pg.get_by_text("모두 동의", exact=True).last.click()
        pg.wait_for_timeout(300)
        btn = pg.get_by_role("button", name="추천 시작하기")
        if btn.count() == 0: btn = pg.get_by_role("button", name="체험 시작")
        vis(btn).click()
        pg.wait_for_url("**/onboarding/basic**", timeout=60000)
        pg.get_by_text("여성", exact=True).last.click(); vis(pg.get_by_label("출생연도")).fill("1998"); vis(pg.get_by_label("키")).fill("162")
        vis(pg.get_by_text("다음", exact=True)).click(); pg.wait_for_url("**/onboarding/style**", timeout=60000)
        pg.get_by_text("여름 쿨", exact=True).last.click(); pg.get_by_text("라이트", exact=True).last.click(); pg.get_by_text("웨이브", exact=True).last.click()
        vis(pg.get_by_text("다음", exact=True)).click(); pg.wait_for_url("**/onboarding/traits**", timeout=60000)
        for letter in ["I", "N", "F", "P"]: pg.get_by_text(letter, exact=True).click()
        vis(pg.get_by_text("추천 받기", exact=True)).click(); pg.wait_for_url("**/result**", timeout=60000)
        vis(pg.get_by_text("추천 장소 보기", exact=True)).click(); pg.wait_for_url("**/home**", timeout=60000)
        pg.locator("[data-testid=place-card]").first.wait_for(timeout=60000)
        for pid in ["3e425403-dffd-54ed-8d4c-eecb2223c763", "e3d89b0b-eac1-5664-80f6-b753789fdb92"]:
            pg.goto(f"{origin}/place/{pid}?date=2026-12-16", wait_until="domcontentloaded", timeout=60000)
            save = pg.get_by_role("button", name="저장 ♡"); save.wait_for(timeout=60000); save.click(); pg.get_by_role("button", name="저장됨 ♥").wait_for(timeout=30000)
        ctx.storage_state(path=state_path)
        print("seeded", state_path, "errors:", errors[:3] or "none")
        b.close()

def wait_ready(pg, path, timeout=90000):
    sel = {"/home": "[data-testid=place-card]", "/saved": "[data-testid=saved-tile]", "/browse": "[data-testid=place-card]"}
    key = next((k for k in sel if path.startswith(k)), "/home")
    t0 = time.time(); pg.locator(sel[key]).first.wait_for(timeout=timeout)
    return (time.time() - t0) * 1000

def is_image(url, mime, rtype):
    u = url.split("?")[0].lower()
    return (rtype or "").lower() == "image" or (mime or "").startswith("image/") or u.endswith(IMG_EXT) or "upload.wikimedia.org" in u

def width_of(url):
    m = WIDTH_RE.search(url)
    return int(m.group(1)) if m else "orig"

class ImageLog:
    """Joins CDP Network.responseReceived / loadingFinished / loadingFailed by requestId; keeps Playwright responses as a cross-check."""
    def __init__(self):
        self.req = {}       # requestId -> dict(url, status, mime, type, bytes, failed)
        self.pw = []        # playwright response events (url, status) for images
        self.pending = set(); self.last_event = time.time()
    def attach(self, cdp, page):
        def on_req(e):
            self.req.setdefault(e["requestId"], {})["url"] = e["request"]["url"]
            self.req[e["requestId"]]["type"] = e.get("type"); self.pending.add(e["requestId"]); self.last_event = time.time()
        def on_resp(e):
            r = self.req.setdefault(e["requestId"], {})
            r.update(url=e["response"]["url"], status=e["response"]["status"], mime=e["response"].get("mimeType"), type=e.get("type"), fromCache=e["response"].get("fromDiskCache") or e["response"].get("fromMemoryCache") or False)
        def on_fin(e):
            self.req.setdefault(e["requestId"], {})["bytes"] = e.get("encodedDataLength", 0); self.pending.discard(e["requestId"]); self.last_event = time.time()
        def on_fail(e):
            r = self.req.setdefault(e["requestId"], {}); r["failed"] = e.get("errorText"); r["type"] = e.get("type"); self.pending.discard(e["requestId"]); self.last_event = time.time()
        cdp.on("Network.requestWillBeSent", on_req); cdp.on("Network.responseReceived", on_resp)
        cdp.on("Network.loadingFinished", on_fin); cdp.on("Network.loadingFailed", on_fail)
        def pw_resp(resp):
            try:
                rt = resp.request.resource_type; ct = resp.headers.get("content-type", "")
                if is_image(resp.url, ct, rt): self.pw.append({"url": resp.url, "status": resp.status})
            except Exception: pass
        page.on("response", pw_resp)
    def images(self):
        out = []
        for rid, r in self.req.items():
            if "url" not in r: continue
            if not is_image(r["url"], r.get("mime"), r.get("type")): continue
            out.append({"url": r["url"], "status": r.get("status"), "bytes": r.get("bytes", 0), "mime": r.get("mime"), "failed": r.get("failed"), "width": width_of(r["url"])})
        return out

def wait_quiet(pg, log, timeout=20.0, quiet=1.0):
    """Wait until no CDP request is in flight and nothing started/finished for `quiet` s (covers the onError -> 960px refetch,
    which is issued synchronously in the error handler). Playwright's networkidle resolves immediately if it was reached earlier
    in the page's life, so it is not enough here. <img>.complete is not usable: off-screen loading="lazy" images stay incomplete."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not log.pending and time.time() - log.last_event >= quiet: return True
        pg.wait_for_timeout(250)
    return False

def summarize_images(imgs, resources):
    ok = [i for i in imgs if i["status"] and 200 <= i["status"] < 300]
    e4 = [i for i in imgs if i["status"] and 400 <= i["status"] < 500]
    e5 = [i for i in imgs if i["status"] and i["status"] >= 500]
    neterr = [i for i in imgs if i["status"] is None]
    rt_imgs = [r for r in resources if is_image(r["url"], None, r["type"])]
    return {
        "image_requests": len(imgs), "image_ok": len(ok), "image_4xx": len(e4), "image_5xx": len(e5), "image_neterr": len(neterr),
        "image_failed": len(e4) + len(e5) + len(neterr), "neterr_reasons": dict(Counter(i["failed"] or "?" for i in neterr)),
        "widths_failed": dict(Counter(str(i["width"]) for i in e4 + e5 + neterr)),
        "image_transferKB": round(sum(i["bytes"] for i in ok) / 1024, 1),
        "image_transferKB_all": round(sum(i["bytes"] for i in imgs) / 1024, 1),
        "image_rt_transferKB": round(sum(r["transfer"] or 0 for r in rt_imgs) / 1024, 1),
        "image_rt_count": len(rt_imgs),
        "widths_ok": dict(Counter(str(i["width"]) for i in ok)),
        "widths_4xx": dict(Counter(str(i["width"]) for i in e4)),
        "failed_urls": [i["url"] for i in e4 + e5 + neterr],
        "ok_urls": [{"url": i["url"], "kb": round(i["bytes"] / 1024, 1)} for i in ok],
    }

def run(origin, state_path, out, runs, form):
    os.makedirs(out, exist_ok=True)
    state = json.load(open(state_path, encoding="utf8"))
    results = {}
    shot_w = 390 if form == "mobile" else 1280
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for label, path in SCREENS:
            for i in range(1, runs + 1):
                ctx = new_context(b, form, state); pg = ctx.new_page(); errors = []
                pg.on("pageerror", lambda e: errors.append(str(e))); pg.add_init_script(OBSERVER)
                cdp = pg.context.new_cdp_session(pg); log = ImageLog(); log.attach(cdp, pg); throttle(pg, form, cdp)
                t_nav = time.time()
                pg.goto(origin + path, wait_until="commit", timeout=120000)
                try: wait_ready(pg, path)
                except Exception as e: errors.append(f"ready timeout: {e}")
                content_ms = (time.time() - t_nav) * 1000
                pg.wait_for_timeout(2500)  # let LCP / late images / onError fallbacks start
                idle_ok = wait_quiet(pg, log, timeout=20.0)
                data = pg.evaluate(COLLECT)
                imgs = log.images()
                if i == 1:  # real HTTP status of failed URLs (ORB hides it from the page); plain fetch, no throttle, after metrics
                    seen = {}
                    for im in imgs:
                        u = im["url"]
                        if (im["status"] is None or (im["status"] or 0) >= 400) and u not in seen and len(seen) < 5:
                            try: r = ctx.request.get(u, timeout=15000); seen[u] = {"status": r.status, "status_text": r.status_text, "content_type": r.headers.get("content-type")}
                            except Exception as e: seen[u] = {"error": str(e)[:80]}
                    data["failed_url_http_check"] = seen
                data.update({"label": label, "form": form, "dpr": DPR_OVERRIDE or (2 if form == "mobile" else 1), "path": path, "run": i, "content_ready_ms": round(content_ms), "errors": errors[:5],
                             "images": imgs, "images_playwright": log.pw, "img_summary": summarize_images(imgs, data["resources"])})
                data["network_quiet_reached"] = idle_ok
                if i == 1:
                    pg.screenshot(path=os.path.join(out, f"{label}-{shot_w}.png"), full_page=False)
                json.dump(data, open(os.path.join(out, f"{label}-{form}-run{i}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
                s = data["img_summary"]; lcp = data["lcp"]["t"] if data["lcp"] else None
                print(f"{label}-{form}-run{i}: fcp={data['fcp'] and round(data['fcp'])} lcp={lcp and round(lcp)} cls={data['cls']:.3f} img_req={s['image_requests']} failed={s['image_failed']} (4xx={s['image_4xx']} neterr={s['neterr_reasons']}) ok={s['image_ok']} okKB={s['image_transferKB']} rtKB={s['image_rt_transferKB']} widths_ok={s['widths_ok']} widths_failed={s['widths_failed']} quiet={idle_ok} err={errors[:1]}", flush=True)
                results.setdefault(label, []).append(data)
                ctx.close()
        b.close()
    summary = {}
    for label, vs in results.items():
        med = lambda f: statistics.median([f(v) for v in vs if f(v) is not None]) if any(f(v) is not None for v in vs) else None
        S = lambda k: med(lambda v: v["img_summary"][k])
        widths_ok = Counter()
        for v in vs: widths_ok.update(v["img_summary"]["widths_ok"])
        failed = []
        for v in vs:
            for u in v["img_summary"]["failed_urls"]:
                if u not in failed: failed.append(u)
        summary[label] = {"n": len(vs), "form": form, "path": vs[0]["path"],
                          "image_requests": S("image_requests"), "image_failed": S("image_failed"), "image_4xx": S("image_4xx"), "image_neterr": S("image_neterr"), "image_ok": S("image_ok"),
                          "neterr_reasons": dict(sum((Counter(v["img_summary"]["neterr_reasons"]) for v in vs), Counter())),
                          "widths_failed_total": dict(sum((Counter(v["img_summary"]["widths_failed"]) for v in vs), Counter())),
                          "failed_url_http_check": next((v.get("failed_url_http_check") for v in vs if v.get("failed_url_http_check")), {}),
                          "image_transferKB": S("image_transferKB"), "image_rt_transferKB": S("image_rt_transferKB"),
                          "fcp": med(lambda v: v["fcp"]), "lcp": med(lambda v: v["lcp"]["t"] if v["lcp"] else None), "cls": med(lambda v: v["cls"]),
                          "content_ready_ms": med(lambda v: v["content_ready_ms"]),
                          "widths_ok_total": dict(widths_ok),
                          "lcp_element": next((v["lcp"] for v in vs if v["lcp"]), None),
                          "failed_url_examples": failed[:5], "network_quiet_reached": [v["network_quiet_reached"] for v in vs]}
    json.dump(summary, open(os.path.join(out, f"summary-images-{form}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    a = sys.argv[1:]
    if "--dpr" in a:  # optional: --dpr 1 (mobile DPR1 variant); everything else unchanged
        k = a.index("--dpr"); DPR_OVERRIDE = float(a[k + 1]); del a[k:k + 2]
    if a and a[0] == "seed": seed(a[1], a[2])
    else:
        if a and a[0] == "run": a = a[1:]
        origin, state_path, out, runs, form = a[0], a[1], a[2], int(a[3]), a[4]
        assert form in ("mobile", "desktop"), "form must be mobile|desktop"
        run(origin, state_path, out, runs, form)
