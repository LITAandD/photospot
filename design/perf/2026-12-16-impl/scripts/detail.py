"""Detail-screen image-order measurement for PR3 (B안: hero photo first, gallery thumbnails after) with Playwright + CDP.

Based on scripts/images.py (seed / throttle / new_context / OBSERVER / COLLECT copied, then extended). Differences:
  - every network request keeps CDP timestamps: requestWillBeSent (start), responseReceived (first byte), loadingFinished /
    loadingFailed (end), plus initialPriority and Network.resourceChangedPriority, so the request ORDER can be read.
  - a MutationObserver in the init script records when the hero <img>/<div> appears and fires load, and when the grey
    `gallery-thumbnail-pending` slots first appear / all disappear (DOM timeline next to the network timeline).
  - a DOM snapshot of the hero (fetchpriority / loading / alt / rect / currentSrc), the gallery thumbnails (count / rect /
    fetchpriority / src), pending slots, credit text and pose-guide frame rect.

  python -I -X utf8 detail.py seed <origin> <state.json>
  python -I -X utf8 detail.py detail <origin> <state.json> <outDir> <runs> <mobile|desktop>     # /place/<id> (logged-in detail)
  python -I -X utf8 detail.py public <origin> -          <outDir> <runs> <mobile|desktop>     # /browse/<id> (public detail, no state)
  python -I -X utf8 detail.py pending <origin> <state.json> <outDir>                           # mobile: screenshot while grey slots are visible

Outputs per run: <label>-<form>-run<n>.json; per form: summary-<label>-<form>.json, dom-<label>-<form>.json (run 1), <shot>.png (run 1).
"""
import json, os, re, statistics, sys, time
from collections import Counter
from playwright.sync_api import sync_playwright

PLACE_ID = "3e425403-dffd-54ed-8d4c-eecb2223c763"
DATE = "2026-12-16"
# public detail needs city+date (bare /browse/<id> renders "이 장소를 찾을 수 없어요" on main and on the branch alike; preview API answers 422 without them)
PATHS = {"detail": f"/place/{PLACE_ID}?date={DATE}", "public": f"/browse/{PLACE_ID}?city=seoul&date={DATE}"}
READY = {"detail": "[data-testid=place-gallery]", "public": "img[data-testid=place-photo-image]"}
SHOT = {"detail": "detail", "public": "public-detail"}

MOBILE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
DESKTOP = dict(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
# Lighthouse "slow 4G" simulated: 150ms RTT, 1.6Mbps down, 750kbps up, CPU x4. Desktop preset: 40ms, 10Mbps, CPU x1.
THROTTLE = {
    "mobile": dict(cpu=4, latency=150, download=1.6 * 1024 * 1024 / 8, upload=750 * 1024 / 8),
    "desktop": dict(cpu=1, latency=40, download=10 * 1024 * 1024 / 8, upload=10 * 1024 * 1024 / 8),
}
OBSERVER = """
window.__perf = { lcp: null, cls: 0, longTasks: [], events: [], fcp: null, dom: { heroSeen: null, heroTag: null, heroLoad: null, heroError: null, pendingFirst: null, pendingGone: null, pendingMax: 0, thumbImgFirst: null, thumbImgLoads: [] } };
try {
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.lcp = { t: e.startTime, size: e.size, url: e.url || null, tag: e.element ? e.element.tagName + (e.element.className ? '.' + String(e.element.className).slice(0, 40) : '') : null, testid: e.element && e.element.getAttribute ? (e.element.getAttribute('data-testid') || (e.element.closest && e.element.closest('[data-testid]') ? e.element.closest('[data-testid]').getAttribute('data-testid') : null)) : null, text: e.element ? (e.element.textContent || '').slice(0, 40) : null }; }).observe({ type: 'largest-contentful-paint', buffered: true });
  window.__perf.shifts = [];
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) { window.__perf.cls += e.value; if (e.value > 0.005) window.__perf.shifts.push({ t: e.startTime, v: e.value, nodes: (e.sources || []).slice(0, 3).map(s => s.node ? (s.node.tagName + '#' + (s.node.getAttribute && (s.node.getAttribute('data-testid') || s.node.getAttribute('aria-label') || '')) + ':' + (s.node.textContent || '').slice(0, 30)) : '?') }); } }).observe({ type: 'layout-shift', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.longTasks.push({ t: e.startTime, d: e.duration }); }).observe({ type: 'longtask', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.events.push({ t: e.startTime, d: e.duration, name: e.name, target: e.target ? (e.target.getAttribute && (e.target.getAttribute('data-testid') || e.target.getAttribute('aria-label'))) || e.target.tagName : null, delay: e.processingStart - e.startTime }); }).observe({ type: 'event', buffered: true, durationThreshold: 16 });
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (e.name === 'first-contentful-paint') window.__perf.fcp = e.startTime; }).observe({ type: 'paint', buffered: true });
  // DOM timeline: hero appearance/load, grey pending slots, thumbnail <img> appearance/loads
  const d = window.__perf.dom; const seenThumbs = new WeakSet();
  const scan = () => {
    const now = performance.now();
    const hero = document.querySelector('[data-testid=pose-place-photo]');
    if (hero && d.heroSeen == null) {
      d.heroSeen = now; d.heroTag = hero.tagName;
      const img = hero.tagName === 'IMG' ? hero : hero.querySelector('img');
      if (img) {
        if (img.complete && img.naturalWidth > 0) d.heroLoad = now;
        img.addEventListener('load', () => { if (d.heroLoad == null) d.heroLoad = performance.now(); });
        img.addEventListener('error', () => { if (d.heroError == null) d.heroError = performance.now(); });
      }
    }
    const pend = document.querySelectorAll('[data-testid=gallery-thumbnail-pending]').length;
    if (pend > 0 && d.pendingFirst == null) d.pendingFirst = now;
    if (pend > d.pendingMax) d.pendingMax = pend;
    if (pend === 0 && d.pendingFirst != null && d.pendingGone == null) d.pendingGone = now;
    const gal = document.querySelector('[data-testid=place-gallery]');
    if (gal) for (const img of gal.querySelectorAll('img[data-testid=place-photo-image]')) {
      if (seenThumbs.has(img)) continue; seenThumbs.add(img);
      if (d.thumbImgFirst == null) d.thumbImgFirst = now;
      const rec = { src: img.getAttribute('src'), seen: now, load: null };
      if (img.complete && img.naturalWidth > 0) rec.load = now; else img.addEventListener('load', () => { rec.load = performance.now(); });
      d.thumbImgLoads.push(rec);
    }
  };
  // init scripts run before <html> exists: observe the document node itself
  new MutationObserver(scan).observe(document, { childList: true, subtree: true, attributes: true, attributeFilter: ['src'] });
  scan();
} catch (e) { window.__perfError = String(e); }
"""
COLLECT = """
() => {
  const p = window.__perf; const nav = performance.getEntriesByType('navigation')[0];
  const res = performance.getEntriesByType('resource').map(r => ({ url: r.name, type: r.initiatorType, start: r.startTime, end: r.responseEnd, dur: r.duration, transfer: r.transferSize, encoded: r.encodedBodySize, decoded: r.decodedBodySize }));
  const fcp = p.fcp ?? (performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime ?? null;
  const tbt = p.longTasks.filter(t => fcp == null || t.t >= fcp).reduce((s, t) => s + Math.max(0, t.d - 50), 0);
  const imgs = Array.from(document.images).map(i => ({ src: i.currentSrc || i.src, w: i.clientWidth, h: i.clientHeight, nw: i.naturalWidth, nh: i.naturalHeight, complete: i.complete, fetchpriority: i.getAttribute('fetchpriority'), loading: i.getAttribute('loading'), testid: i.getAttribute('data-testid') }));
  return { fcp, lcp: p.lcp, cls: p.cls, shifts: p.shifts, longTasks: p.longTasks, tbt, resources: res, imgElements: imgs, domTimeline: p.dom,
    nav: nav ? { ttfb: nav.responseStart, domContentLoaded: nav.domContentLoadedEventEnd, load: nav.loadEventEnd, transfer: nav.transferSize, decoded: nav.decodedBodySize } : null,
    domNodes: document.getElementsByTagName('*').length, perfError: window.__perfError || null, title: document.title, scrollY: window.scrollY };
}
"""
DOM_CHECK = """
(kind) => {
  const rect = el => { if (!el) return null; const r = el.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) }; };
  const attrs = el => el ? Object.fromEntries(Array.from(el.attributes).filter(a => ['src','srcset','sizes','alt','loading','decoding','fetchpriority','data-testid','role','aria-label','width','height'].includes(a.name)).map(a => [a.name, a.value.length > 300 ? a.value.slice(0, 300) + '…' : a.value])) : null;
  const imgInfo = img => img ? { ...attrs(img), tag: img.tagName, rect: rect(img), currentSrc: img.currentSrc, naturalW: img.naturalWidth, naturalH: img.naturalHeight, complete: img.complete, objectFit: getComputedStyle(img).objectFit } : null;
  const out = { kind, title: document.title, viewport: { w: innerWidth, h: innerHeight }, h1: Array.from(document.querySelectorAll('h1,[role=heading][aria-level="1"]')).map(h => h.textContent.trim()) };
  if (kind === 'detail') {
    const frame = document.querySelector('[data-testid=pose-photo-frame]');
    const heroEl = document.querySelector('[data-testid=pose-place-photo]');
    const heroImg = heroEl ? (heroEl.tagName === 'IMG' ? heroEl : heroEl.querySelector('img')) : null;
    out.frame = { rect: rect(frame), bg: frame ? getComputedStyle(frame).backgroundColor : null, children: frame ? frame.children.length : null, overlayTexts: frame ? Array.from(frame.querySelectorAll('*')).filter(e => e.children.length === 0 && e.textContent.trim()).map(e => e.textContent.trim()).slice(0, 5) : null };
    out.hero = heroEl ? { tag: heroEl.tagName, ...attrs(heroEl), rect: rect(heroEl), backgroundImage: getComputedStyle(heroEl).backgroundImage.slice(0, 200), innerBg: Array.from(heroEl.querySelectorAll('div')).map(dv => getComputedStyle(dv).backgroundImage).filter(b => b && b !== 'none').map(b => b.slice(0, 200)).slice(0, 2), innerImgCount: heroEl.querySelectorAll('img').length, img: imgInfo(heroImg) } : null;
    const guide = document.querySelector('[data-testid=place-pose-guide]');
    out.guide = { rect: rect(guide), texts: guide ? Array.from(guide.querySelectorAll('*')).filter(e => e.children.length === 0 && e.textContent.trim()).map(e => e.textContent.trim()) : null, tipsRow: !!document.querySelector('[data-testid=pose-tips]'), tipsRect: rect(document.querySelector('[data-testid=pose-tips]')), chalk: document.querySelectorAll('[data-testid=chalk-pose]').length };
    const credit = document.querySelector('[data-testid=photo-credit]');
    out.credit = credit ? { rect: rect(credit), text: credit.innerText, links: Array.from(credit.querySelectorAll('[role=link],[role=button]')).map(l => ({ text: l.textContent.trim(), rect: rect(l) })) } : null;
    const gal = document.querySelector('[data-testid=place-gallery]');
    out.gallery = gal ? { rect: rect(gal), header: (document.querySelector('[data-testid=gallery-toggle]') || {}).textContent || null,
      pending: Array.from(gal.querySelectorAll('[data-testid=gallery-thumbnail-pending]')).map(e => ({ rect: rect(e), bg: getComputedStyle(e).backgroundColor })),
      thumbs: Array.from(gal.querySelectorAll('img[data-testid=place-photo-image]')).map(imgInfo),
      buttons: Array.from(gal.querySelectorAll('[role=button]')).map(b => ({ label: b.getAttribute('aria-label') || b.textContent.trim(), rect: rect(b), pressed: b.getAttribute('aria-pressed'), selected: b.getAttribute('aria-selected') })) } : null;
  } else {
    const img = document.querySelector('img[data-testid=place-photo-image]');
    out.hero = imgInfo(img);
    out.heroParentRect = img ? rect(img.parentElement) : null;
    const credit = document.querySelector('[data-testid=photo-credit]');
    out.credit = credit ? { rect: rect(credit), text: credit.innerText } : null;
    out.allImgs = Array.from(document.querySelectorAll('img')).map(imgInfo);
  }
  return out;
}
"""
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif", ".ico")
WIDTH_RE = re.compile(r"/(\d+)px-")

def new_context(browser, form, state=None):
    opts = dict(MOBILE if form == "mobile" else DESKTOP)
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
        ctx.storage_state(path=state_path)
        print("seeded", state_path, "errors:", errors[:3] or "none")
        b.close()

def is_image(url, mime, rtype):
    u = url.split("?")[0].lower()
    return (rtype or "").lower() == "image" or (mime or "").startswith("image/") or u.endswith(IMG_EXT) or "upload.wikimedia.org" in u

def width_of(url):
    m = WIDTH_RE.search(url)
    return int(m.group(1)) if m else "orig"

class NetLog:
    """Joins CDP Network.* events by requestId and keeps every timestamp (CDP monotonic seconds) so request order is visible."""
    def __init__(self):
        self.req = {}; self.pending = set(); self.last_event = time.time(); self.t0 = None; self.order = 0
    def attach(self, cdp):
        def on_req(e):
            r = self.req.setdefault(e["requestId"], {})
            if self.t0 is None and e.get("type") == "Document": self.t0 = e["timestamp"]
            if "start" not in r:
                self.order += 1
                r.update(url=e["request"]["url"], type=e.get("type"), start=e["timestamp"], wall=e.get("wallTime"), priority=e["request"].get("initialPriority"), seq=self.order, initiator=(e.get("initiator") or {}).get("type"))
            else:  # redirect: keep first start, note it
                r["redirects"] = r.get("redirects", 0) + 1; r["url"] = e["request"]["url"]
            self.pending.add(e["requestId"]); self.last_event = time.time()
        def on_prio(e):
            r = self.req.setdefault(e["requestId"], {}); r.setdefault("priorityChanges", []).append({"t": e["timestamp"], "to": e["newPriority"]})
        def on_resp(e):
            r = self.req.setdefault(e["requestId"], {})
            r.update(url=e["response"]["url"], status=e["response"]["status"], mime=e["response"].get("mimeType"), type=e.get("type"), firstByte=e["timestamp"], fromCache=e["response"].get("fromDiskCache") or e["response"].get("fromMemoryCache") or False)
        def on_fin(e):
            r = self.req.setdefault(e["requestId"], {}); r["bytes"] = e.get("encodedDataLength", 0); r["end"] = e["timestamp"]; self.pending.discard(e["requestId"]); self.last_event = time.time()
        def on_fail(e):
            r = self.req.setdefault(e["requestId"], {}); r["failed"] = e.get("errorText"); r["type"] = e.get("type"); r["end"] = e["timestamp"]; self.pending.discard(e["requestId"]); self.last_event = time.time()
        cdp.on("Network.requestWillBeSent", on_req); cdp.on("Network.responseReceived", on_resp); cdp.on("Network.resourceChangedPriority", on_prio)
        cdp.on("Network.loadingFinished", on_fin); cdp.on("Network.loadingFailed", on_fail)
    def ms(self, t): return None if t is None or self.t0 is None else round((t - self.t0) * 1000)
    def images(self):
        out = []
        for rid, r in self.req.items():
            if "url" not in r or "start" not in r: continue
            if not is_image(r["url"], r.get("mime"), r.get("type")): continue
            out.append({"url": r["url"], "status": r.get("status"), "bytes": r.get("bytes", 0), "mime": r.get("mime"), "failed": r.get("failed"), "width": width_of(r["url"]),
                        "start_ms": self.ms(r["start"]), "first_byte_ms": self.ms(r.get("firstByte")), "end_ms": self.ms(r.get("end")), "priority": r.get("priority"),
                        "priority_changes": [{"t_ms": self.ms(c["t"]), "to": c["to"]} for c in r.get("priorityChanges", [])], "seq_all": r["seq"], "initiator": r.get("initiator")})
        out.sort(key=lambda i: i["start_ms"] if i["start_ms"] is not None else 1e12)
        return out
    def all_requests(self):
        return sorted([{"url": r["url"][:160], "type": r.get("type"), "start_ms": self.ms(r["start"]), "end_ms": self.ms(r.get("end")), "status": r.get("status"), "bytes": r.get("bytes", 0), "priority": r.get("priority")}
                       for r in self.req.values() if "url" in r and "start" in r], key=lambda r: r["start_ms"] if r["start_ms"] is not None else 1e12)

def wait_quiet(pg, log, timeout=25.0, quiet=1.5):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not log.pending and time.time() - log.last_event >= quiet: return True
        pg.wait_for_timeout(250)
    return False

def classify(imgs, hero_url):
    """hero: request whose URL equals the hero element's URL; thumb: 330px wikimedia thumbnail (gallery row); other: rest."""
    for i in imgs:
        if hero_url and i["url"] == hero_url: i["kind"] = "hero"
        elif i["width"] == 330: i["kind"] = "thumb"
        else: i["kind"] = "other"
    return imgs

def summarize(imgs, dom, lcp):
    ok = [i for i in imgs if i["status"] and 200 <= i["status"] < 300]
    failed = [i for i in imgs if not (i["status"] and 200 <= i["status"] < 300)]
    hero = [i for i in imgs if i["kind"] == "hero"]; thumbs = [i for i in imgs if i["kind"] == "thumb"]
    h0 = hero[0] if hero else None
    t_first = min((t["start_ms"] for t in thumbs if t["start_ms"] is not None), default=None)
    return {
        "image_requests": len(imgs), "image_ok": len(ok), "image_failed": len(failed), "failed_urls": [i["url"] for i in failed][:10],
        "image_transferKB": round(sum(i["bytes"] for i in ok) / 1024, 1), "image_transferKB_all": round(sum(i["bytes"] for i in imgs) / 1024, 1),
        "widths_ok": dict(Counter(str(i["width"]) for i in ok)),
        "hero_requests": len(hero), "hero_rank": (imgs.index(h0) + 1) if h0 else None, "hero_start_ms": h0 and h0["start_ms"], "hero_end_ms": h0 and h0["end_ms"],
        "hero_kb": h0 and round(h0["bytes"] / 1024, 1), "hero_priority": h0 and h0["priority"], "hero_priority_changes": h0 and h0["priority_changes"],
        "thumb_requests": len(thumbs), "thumb_ok": len([t for t in thumbs if t["status"] and 200 <= t["status"] < 300]), "thumb_kb": round(sum(t["bytes"] for t in thumbs) / 1024, 1),
        "thumb_first_start_ms": t_first, "thumb_last_end_ms": max((t["end_ms"] for t in thumbs if t["end_ms"] is not None), default=None),
        "thumb_priorities": dict(Counter(str(t["priority"]) for t in thumbs)),
        "thumb_first_minus_hero_start_ms": (t_first - h0["start_ms"]) if (h0 and t_first is not None and h0["start_ms"] is not None) else None,
        "thumbs_started_before_hero_end": len([t for t in thumbs if h0 and t["start_ms"] is not None and h0["end_ms"] is not None and t["start_ms"] < h0["end_ms"]]),
        "images_started_before_hero": [{"url": i["url"][-70:], "width": i["width"], "kind": i["kind"], "start_ms": i["start_ms"]} for i in imgs if h0 and i is not h0 and i["start_ms"] is not None and h0["start_ms"] is not None and i["start_ms"] < h0["start_ms"]],
        "dom_hero_seen_ms": dom and dom.get("heroSeen") and round(dom["heroSeen"]), "dom_hero_load_ms": dom and dom.get("heroLoad") and round(dom["heroLoad"]), "dom_hero_tag": dom and dom.get("heroTag"),
        "dom_pending_first_ms": dom and dom.get("pendingFirst") and round(dom["pendingFirst"]), "dom_pending_gone_ms": dom and dom.get("pendingGone") and round(dom["pendingGone"]), "dom_pending_max": dom and dom.get("pendingMax"),
        "dom_thumb_img_first_ms": dom and dom.get("thumbImgFirst") and round(dom["thumbImgFirst"]),
        "dom_thumb_imgs": dom and len(dom.get("thumbImgLoads") or []), "dom_thumb_loaded": dom and len([t for t in (dom.get("thumbImgLoads") or []) if t.get("load") is not None]),
        "lcp_ms": lcp and round(lcp["t"]), "lcp_url": lcp and lcp.get("url"), "lcp_tag": lcp and lcp.get("tag"), "lcp_testid": lcp and lcp.get("testid"),
    }

def timeline(imgs):
    return [f"{i['start_ms']:>6}ms → {str(i['end_ms']).rjust(6)}ms  {i['kind']:<5} w={str(i['width']):<4} {i['priority'] or '-':<8} {str(i['status']):<4} {round(i['bytes']/1024):>4}KB  …{i['url'][-60:]}" for i in imgs]

def run(kind, origin, state_path, out, runs, form):
    os.makedirs(out, exist_ok=True)
    state = json.load(open(state_path, encoding="utf8")) if state_path and state_path != "-" else None
    path = PATHS[kind]; label = kind; shot_w = 390 if form == "mobile" else 1280
    results = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for i in range(1, runs + 1):
            ctx = new_context(b, form, state); pg = ctx.new_page(); errors = []; console = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("console", lambda m: console.append(m.text[:200]) if m.type in ("error", "warning") and "favicon" not in m.text else None)
            pg.add_init_script(OBSERVER)
            cdp = pg.context.new_cdp_session(pg); log = NetLog(); log.attach(cdp); throttle(pg, form, cdp)
            t_nav = time.time()
            pg.goto(origin + path, wait_until="commit", timeout=120000)
            try: pg.locator(READY[kind]).first.wait_for(timeout=90000)
            except Exception as e: errors.append(f"ready timeout: {e}")
            content_ms = (time.time() - t_nav) * 1000
            # hero element loaded (img or RN Web div with inner img)? wait up to 30 s, then let late images / fallbacks start
            try:
                pg.wait_for_function("""() => { const h = document.querySelector('[data-testid=pose-place-photo]') || document.querySelector('img[data-testid=place-photo-image]'); if (!h) return false;
                    const img = h.tagName === 'IMG' ? h : h.querySelector('img'); if (img) return img.complete && img.naturalWidth > 0; return getComputedStyle(h).backgroundImage !== 'none'; }""", timeout=30000)
            except Exception as e: errors.append(f"hero load timeout: {str(e)[:80]}")
            pg.wait_for_timeout(2500)
            quiet = wait_quiet(pg, log, timeout=25.0)
            data = pg.evaluate(COLLECT)
            dom = pg.evaluate(DOM_CHECK, kind)
            hero_url = None
            if kind == "detail" and dom.get("hero"):
                h = dom["hero"]; hero_url = (h.get("img") or {}).get("currentSrc") or (h.get("img") or {}).get("src") or h.get("src")
                if not hero_url:
                    bgs = ([h.get("backgroundImage")] if h.get("backgroundImage") and h["backgroundImage"] != "none" else []) + (h.get("innerBg") or [])
                    m = re.search(r'url\("?([^")]+)"?\)', " ".join(bgs)); hero_url = m.group(1) if m else None
            elif kind == "public" and dom.get("hero"): hero_url = dom["hero"].get("currentSrc") or dom["hero"].get("src")
            imgs = classify(log.images(), hero_url)
            data.update({"label": label, "form": form, "path": path, "run": i, "content_ready_ms": round(content_ms), "errors": errors[:5], "console": console[:10],
                         "hero_url": hero_url, "images": imgs, "requests_all": log.all_requests(), "network_quiet_reached": quiet,
                         "summary": summarize(imgs, data.get("domTimeline"), data.get("lcp")), "timeline": timeline(imgs), "dom": dom})
            if i == 1:
                pg.screenshot(path=os.path.join(out, f"{SHOT[kind]}-{shot_w}.png"), full_page=False)
                json.dump(dom, open(os.path.join(out, f"dom-{label}-{form}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
            json.dump(data, open(os.path.join(out, f"{label}-{form}-run{i}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
            s = data["summary"]
            print(f"{label}-{form}-run{i}: fcp={data['fcp'] and round(data['fcp'])} lcp={s['lcp_ms']} ({s['lcp_tag']}) cls={data['cls']:.3f} img_req={s['image_requests']} failed={s['image_failed']} KB={s['image_transferKB']} "
                  f"hero_rank={s['hero_rank']} hero_start={s['hero_start_ms']} hero_end={s['hero_end_ms']} hero_prio={s['hero_priority']} thumb_first={s['thumb_first_start_ms']} delta={s['thumb_first_minus_hero_start_ms']} thumbs={s['thumb_ok']}/{s['thumb_requests']} "
                  f"pending_first={s['dom_pending_first_ms']} gone={s['dom_pending_gone_ms']} quiet={quiet} err={errors[:1]}", flush=True)
            results.append(data)
            ctx.close()
        b.close()
    med = lambda f: statistics.median([f(v) for v in results if f(v) is not None]) if any(f(v) is not None for v in results) else None
    S = lambda k: med(lambda v: v["summary"][k])
    summary = {"n": len(results), "form": form, "path": path, "kind": kind,
               "fcp": med(lambda v: v["fcp"]), "lcp": S("lcp_ms"), "cls": med(lambda v: v["cls"]), "content_ready_ms": med(lambda v: v["content_ready_ms"]),
               "lcp_elements": [{"run": v["run"], **(v["lcp"] or {})} for v in results],
               "image_requests": S("image_requests"), "image_failed": S("image_failed"), "image_transferKB": S("image_transferKB"),
               "hero_rank": S("hero_rank"), "hero_start_ms": S("hero_start_ms"), "hero_end_ms": S("hero_end_ms"), "hero_kb": S("hero_kb"),
               "hero_priority": [v["summary"]["hero_priority"] for v in results], "hero_priority_changes": [v["summary"]["hero_priority_changes"] for v in results],
               "thumb_requests": S("thumb_requests"), "thumb_ok": S("thumb_ok"), "thumb_kb": S("thumb_kb"), "thumb_first_start_ms": S("thumb_first_start_ms"), "thumb_last_end_ms": S("thumb_last_end_ms"),
               "thumb_first_minus_hero_start_ms": S("thumb_first_minus_hero_start_ms"), "thumbs_started_before_hero_end": S("thumbs_started_before_hero_end"),
               "thumb_priorities": [v["summary"]["thumb_priorities"] for v in results],
               "dom_hero_tag": [v["summary"]["dom_hero_tag"] for v in results], "dom_hero_load_ms": S("dom_hero_load_ms"), "dom_pending_first_ms": S("dom_pending_first_ms"), "dom_pending_gone_ms": S("dom_pending_gone_ms"), "dom_pending_max": S("dom_pending_max"),
               "dom_thumb_imgs": S("dom_thumb_imgs"), "dom_thumb_loaded": S("dom_thumb_loaded"),
               "per_run": [{k: v["summary"][k] for k in ("hero_rank", "hero_start_ms", "hero_end_ms", "thumb_first_start_ms", "thumb_first_minus_hero_start_ms", "thumb_requests", "thumb_ok", "image_requests", "image_failed", "image_transferKB", "lcp_ms", "dom_pending_first_ms", "dom_pending_gone_ms")} | {"fcp": v["fcp"] and round(v["fcp"]), "cls": round(v["cls"], 4), "quiet": v["network_quiet_reached"], "errors": v["errors"]} for v in results],
               "widths_ok_total": dict(sum((Counter(v["summary"]["widths_ok"]) for v in results), Counter())),
               "failed_urls": sorted({u for v in results for u in v["summary"]["failed_urls"]})[:10]}
    json.dump(summary, open(os.path.join(out, f"summary-{label}-{form}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: summary[k] for k in summary if k not in ("per_run", "lcp_elements")}, ensure_ascii=False, indent=1))

def pending_shot(origin, state_path, out):
    """Mobile, throttled: screenshot while the grey thumbnail slots are visible (hero still loading), and again right after the hero loads."""
    os.makedirs(out, exist_ok=True)
    state = json.load(open(state_path, encoding="utf8"))
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"]); ctx = new_context(b, "mobile", state); pg = ctx.new_page()
        pg.add_init_script(OBSERVER); cdp = pg.context.new_cdp_session(pg); throttle(pg, "mobile", cdp)
        pg.goto(origin + PATHS["detail"], wait_until="commit", timeout=120000)
        info = {"pending_shot": None, "hero_loaded_shot": None, "states": []}
        t0 = time.time(); got_pending = False
        while time.time() - t0 < 60:
            st = pg.evaluate("""() => { const h = document.querySelector('[data-testid=pose-place-photo]'); const img = h && (h.tagName === 'IMG' ? h : h.querySelector('img'));
                return { pending: document.querySelectorAll('[data-testid=gallery-thumbnail-pending]').length, hero: !!h, heroLoaded: !!(img && img.complete && img.naturalWidth > 0),
                         thumbs: document.querySelectorAll('[data-testid=place-gallery] img[data-testid=place-photo-image]').length,
                         thumbsLoaded: Array.from(document.querySelectorAll('[data-testid=place-gallery] img[data-testid=place-photo-image]')).filter(i => i.complete && i.naturalWidth > 0).length, t: Math.round(performance.now()) }; }""")
            info["states"].append(st)
            if not got_pending and st["pending"] > 0 and st["hero"]:
                pg.screenshot(path=os.path.join(out, "detail-390-pending.png")); got_pending = True; info["pending_shot"] = st
            if st["heroLoaded"]:
                pg.wait_for_timeout(150)
                pg.screenshot(path=os.path.join(out, "detail-390-hero-loaded.png")); info["hero_loaded_shot"] = pg.evaluate("""() => ({ pending: document.querySelectorAll('[data-testid=gallery-thumbnail-pending]').length, thumbs: document.querySelectorAll('[data-testid=place-gallery] img[data-testid=place-photo-image]').length, thumbsLoaded: Array.from(document.querySelectorAll('[data-testid=place-gallery] img[data-testid=place-photo-image]')).filter(i => i.complete && i.naturalWidth > 0).length, t: Math.round(performance.now()) })""")
                break
            pg.wait_for_timeout(80)
        info["dom_timeline"] = pg.evaluate("() => window.__perf.dom")
        json.dump(info, open(os.path.join(out, "pending-shot.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
        print("pending shot:", info["pending_shot"], "hero-loaded shot:", info["hero_loaded_shot"])
        b.close()

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "seed": seed(a[1], a[2])
    elif a[0] == "pending": pending_shot(a[1], a[2], a[3])
    else:
        kind, origin, state_path, out, runs, form = a[0], a[1], a[2], a[3], int(a[4]), a[5]
        assert kind in PATHS and form in ("mobile", "desktop")
        run(kind, origin, state_path, out, runs, form)
