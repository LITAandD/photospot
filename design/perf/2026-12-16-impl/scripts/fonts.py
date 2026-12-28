"""PR5 (E안) measurement: render-blocking Google Fonts CSS → non-blocking, and public-detail hero photo width.

Playwright + CDP, same throttling/forms as detail.py (mobile 390×844 DPR2, CPU×4, slow 4G; desktop 1280×800).
Runs against a static copy of the exported web bundle (scripts/serve-dist.cjs from the 2026-12-12 audit, API proxied to 8001),
because the dev server (expo start) has no <link id=app-fonts> in index.html and so never reproduces the blocking CSS.

  python -I -X utf8 fonts.py run  <origin> <outDir> <runs> <mobile|mobile-dpr1|desktop> [landing,browse,public]
  python -I -X utf8 fonts.py swap <origin> <outDir> <mobile|mobile-dpr1|desktop> [screens]     # pre-swap / post-swap screenshots (fonts timeline)
  python -I -X utf8 fonts.py diff <beforeDir> <afterDir>                           # pixel diff of the final screenshots
  python -I -X utf8 fonts.py run ... with CSS_DELAY_MS=<n> in the environment       # Google Fonts CSS answered <n> ms late (slow third party)

Per run: <screen>-<form>-run<n>.json; per form: summary-<screen>-<form>.json, <screen>-<w>.png (run 1, after network quiet).
"""
import json, os, statistics, sys, time
from collections import Counter
from playwright.sync_api import sync_playwright

PLACE_ID = "3e425403-dffd-54ed-8d4c-eecb2223c763"      # 경복궁
DATE = "2026-12-17"
SCREENS = {"landing": "/", "browse": f"/browse?city=seoul&date={DATE}", "public": f"/browse/{PLACE_ID}?city=seoul&date={DATE}"}
READY = {"landing": "text=시작하기", "browse": "[data-testid=place-card]", "public": "img[data-testid=place-photo-image]"}

MOBILE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
MOBILE_DPR1 = dict(MOBILE, device_scale_factor=1)     # 'mobile-dpr1': same phone/throttle, DPR 1 → srcset picks the 500px hero
DESKTOP = dict(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
FORMS = {"mobile": MOBILE, "mobile-dpr1": MOBILE_DPR1, "desktop": DESKTOP}
THROTTLE = {
    "mobile": dict(cpu=4, latency=150, download=1.6 * 1024 * 1024 / 8, upload=750 * 1024 / 8),
    "mobile-dpr1": dict(cpu=4, latency=150, download=1.6 * 1024 * 1024 / 8, upload=750 * 1024 / 8),
    "desktop": dict(cpu=1, latency=40, download=10 * 1024 * 1024 / 8, upload=10 * 1024 * 1024 / 8),
}
ALIAS_FAMILIES = ("IBMPlexSansKR_400Regular", "IBMPlexSansKR_500Medium", "IBMPlexSansKR_600SemiBold", "GowunBatang_700Bold")

OBSERVER = """
window.__perf = { fcp: null, lcp: null, cls: 0, shifts: [], fonts: { aliasStyleAt: null, linkRelAt: null, linkRelInitial: null, firstFaceLoadedAt: null, hangulLoadedAt: null, loadingdone: [], postFcpShift: 0 } };
try {
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (e.name === 'first-contentful-paint') window.__perf.fcp = e.startTime; }).observe({ type: 'paint', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.lcp = { t: e.startTime, size: e.size, url: e.url || null, tag: e.element ? e.element.tagName : null, testid: e.element && e.element.getAttribute ? (e.element.getAttribute('data-testid') || null) : null, text: e.element ? (e.element.textContent || '').slice(0, 40) : null }; }).observe({ type: 'largest-contentful-paint', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) { window.__perf.cls += e.value; if (e.value > 0.002) window.__perf.shifts.push({ t: e.startTime, v: e.value, nodes: (e.sources || []).slice(0, 3).map(s => s.node ? (s.node.tagName + ':' + (s.node.textContent || '').slice(0, 30)) : '?') }); } }).observe({ type: 'layout-shift', buffered: true });
  const f = window.__perf.fonts;
  const scan = () => {
    const now = performance.now();
    if (f.aliasStyleAt == null && document.getElementById('app-font-aliases')) f.aliasStyleAt = now;
    const link = document.getElementById('app-fonts');
    if (link) { if (f.linkRelInitial == null) f.linkRelInitial = link.rel; if (f.linkRelAt == null && link.rel === 'stylesheet' && f.linkRelInitial !== 'stylesheet') f.linkRelAt = now; }
  };
  new MutationObserver(scan).observe(document, { childList: true, subtree: true, attributes: true, attributeFilter: ['rel'] });
  const onDone = () => { const now = performance.now(); const loaded = []; let hangul = false;
    document.fonts.forEach(face => { if (face.status === 'loaded' && /^(IBMPlexSansKR|GowunBatang)_/.test(face.family.replace(/["']/g, ''))) { loaded.push(face.family.replace(/["']/g, '') + ' ' + face.unicodeRange.slice(0, 20)); if (/U\\+AC00/.test(face.unicodeRange) || /U\\+D7|U\\+AC/i.test(face.unicodeRange)) hangul = true; } });
    if (loaded.length && f.firstFaceLoadedAt == null) f.firstFaceLoadedAt = now;
    if (hangul && f.hangulLoadedAt == null) f.hangulLoadedAt = now;
    f.loadingdone.push({ t: now, loaded: loaded.length }); };
  const hook = () => { if (document.fonts) { document.fonts.addEventListener('loadingdone', onDone); } };
  if (document.fonts) hook(); else document.addEventListener('DOMContentLoaded', hook);
  scan();
} catch (e) { window.__perfError = String(e); }
"""
COLLECT = """
() => {
  const p = window.__perf; const nav = performance.getEntriesByType('navigation')[0];
  const res = performance.getEntriesByType('resource').map(r => ({ url: r.name, type: r.initiatorType, start: Math.round(r.startTime), end: Math.round(r.responseEnd), transfer: r.transferSize, encoded: r.encodedBodySize, blocking: r.renderBlockingStatus || null }));
  const fcp = p.fcp ?? (performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime ?? null;
  const faces = []; document.fonts.forEach(face => faces.push({ family: face.family.replace(/["']/g, ''), weight: face.weight, status: face.status, range: face.unicodeRange.slice(0, 40) }));
  const link = document.getElementById('app-fonts');
  const hero = document.querySelector('img[data-testid=place-photo-image]');
  const rect = el => { if (!el) return null; const r = el.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) }; };
  const h1 = document.querySelector('h1,[role=heading][aria-level="1"]');
  return { fcp, lcp: p.lcp, cls: p.cls, shifts: p.shifts, fonts: p.fonts, resources: res, perfError: window.__perfError || null, title: document.title,
    link: link ? { rel: link.rel, as: link.getAttribute('as'), media: link.getAttribute('media'), crossorigin: link.getAttribute('crossorigin'), hasSheet: !!link.sheet, href: link.href } : null,
    aliasStyle: !!document.getElementById('app-font-aliases'), aliasRules: (document.getElementById('app-font-aliases') || { textContent: '' }).textContent.split('@font-face').length - 1,
    faces: { total: faces.length, loaded: faces.filter(f => f.status === 'loaded').length, byFamily: faces.reduce((m, f) => { m[f.family] = (m[f.family] || 0) + (f.status === 'loaded' ? 1 : 0); return m; }, {}) },
    h1Font: h1 ? getComputedStyle(h1).fontFamily : null, bodyFontSample: document.body ? getComputedStyle(document.body.querySelector('div[dir] *:not(:empty)') || document.body).fontFamily : null,
    hero: hero ? { src: hero.getAttribute('src'), srcset: hero.getAttribute('srcset'), sizes: hero.getAttribute('sizes'), currentSrc: hero.currentSrc, naturalW: hero.naturalWidth, naturalH: hero.naturalHeight, complete: hero.complete, fetchpriority: hero.getAttribute('fetchpriority'), loading: hero.getAttribute('loading'), rect: rect(hero) } : null,
    nav: nav ? { ttfb: Math.round(nav.responseStart), dcl: Math.round(nav.domContentLoadedEventEnd), load: Math.round(nav.loadEventEnd) } : null, domNodes: document.getElementsByTagName('*').length };
}
"""

def new_context(browser, form):
    return browser.new_context(**FORMS[form], locale="ko-KR",
                               geolocation={"latitude": 37.5796, "longitude": 126.977}, permissions=["geolocation"])

def throttle(page, form, cdp):
    t = THROTTLE[form]
    cdp.send("Network.enable"); cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": t["latency"], "downloadThroughput": t["download"], "uploadThroughput": t["upload"]})
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": t["cpu"]})

class NetLog:
    def __init__(self): self.req = {}; self.pending = set(); self.last_event = time.time(); self.t0 = None; self.order = 0
    def attach(self, cdp):
        def on_req(e):
            r = self.req.setdefault(e["requestId"], {})
            if self.t0 is None and e.get("type") == "Document": self.t0 = e["timestamp"]
            if "start" not in r:
                self.order += 1; r.update(url=e["request"]["url"], type=e.get("type"), start=e["timestamp"], priority=e["request"].get("initialPriority"), seq=self.order)
            else: r["url"] = e["request"]["url"]
            self.pending.add(e["requestId"]); self.last_event = time.time()
        def on_resp(e):
            r = self.req.setdefault(e["requestId"], {}); r.update(url=e["response"]["url"], status=e["response"]["status"], mime=e["response"].get("mimeType"), type=e.get("type"), firstByte=e["timestamp"])
        def on_fin(e):
            r = self.req.setdefault(e["requestId"], {}); r["bytes"] = e.get("encodedDataLength", 0); r["end"] = e["timestamp"]; self.pending.discard(e["requestId"]); self.last_event = time.time()
        def on_fail(e):
            r = self.req.setdefault(e["requestId"], {}); r["failed"] = e.get("errorText"); r["end"] = e["timestamp"]; self.pending.discard(e["requestId"]); self.last_event = time.time()
        cdp.on("Network.requestWillBeSent", on_req); cdp.on("Network.responseReceived", on_resp); cdp.on("Network.loadingFinished", on_fin); cdp.on("Network.loadingFailed", on_fail)
    def ms(self, t): return None if t is None or self.t0 is None else round((t - self.t0) * 1000)
    def rows(self):
        out = [{"url": r["url"], "type": r.get("type"), "status": r.get("status"), "mime": r.get("mime"), "bytes": r.get("bytes", 0), "failed": r.get("failed"), "priority": r.get("priority"),
                "start_ms": self.ms(r["start"]), "first_byte_ms": self.ms(r.get("firstByte")), "end_ms": self.ms(r.get("end")), "seq": r["seq"]} for r in self.req.values() if "url" in r and "start" in r]
        return sorted(out, key=lambda r: r["start_ms"] if r["start_ms"] is not None else 1e12)

def wait_quiet(pg, log, timeout=30.0, quiet=2.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not log.pending and time.time() - log.last_event >= quiet: return True
        pg.wait_for_timeout(250)
    return False

def kb(n): return round(n / 1024, 1)

def summarize(rows, data):
    css = [r for r in rows if "fonts.googleapis.com" in r["url"]]
    woff = [r for r in rows if "fonts.gstatic.com" in r["url"]]
    imgs = [r for r in rows if (r.get("type") or "").lower() == "image" or (r.get("mime") or "").startswith("image/")]
    ok = lambda r: r["status"] and 200 <= r["status"] < 300
    hero = data.get("hero") or {}
    hero_req = next((r for r in rows if hero.get("currentSrc") and r["url"] == hero["currentSrc"]), None)
    blocking = [r for r in data["resources"] if r.get("blocking") == "blocking"]
    f = data["fonts"]
    return {
        "fcp_ms": data["fcp"] and round(data["fcp"]), "lcp_ms": data["lcp"] and round(data["lcp"]["t"]), "lcp_tag": data["lcp"] and data["lcp"]["tag"], "lcp_url": data["lcp"] and data["lcp"]["url"],
        "cls": round(data["cls"], 4), "shifts_after_fcp": round(sum(s["v"] for s in data["shifts"] if data["fcp"] and s["t"] > data["fcp"]), 4),
        "transferKB_all": kb(sum(r["bytes"] for r in rows)), "requests_all": len(rows),
        "font_css_requests": len(css), "font_css_KB": kb(sum(r["bytes"] for r in css)), "font_css_start_ms": css and css[0]["start_ms"], "font_css_end_ms": css and css[0]["end_ms"], "font_css_status": [r["status"] for r in css],
        "font_chunks": len(woff), "font_chunks_ok": len([r for r in woff if ok(r)]), "font_chunks_KB": kb(sum(r["bytes"] for r in woff)), "font_first_chunk_start_ms": min((r["start_ms"] for r in woff if r["start_ms"] is not None), default=None), "font_last_chunk_end_ms": max((r["end_ms"] for r in woff if r["end_ms"] is not None), default=None),
        "render_blocking": [{"url": r["url"][-90:], "type": r["type"]} for r in blocking], "render_blocking_font_css": any("fonts.googleapis.com" in r["url"] for r in blocking),
        "link": data.get("link"), "alias_style": data.get("aliasStyle"), "alias_rules": data.get("aliasRules"), "faces_loaded": data["faces"]["loaded"], "faces_by_family": data["faces"]["byFamily"], "h1_font": data.get("h1Font"),
        "alias_style_at_ms": f.get("aliasStyleAt") and round(f["aliasStyleAt"]), "link_rel_switched_at_ms": f.get("linkRelAt") and round(f["linkRelAt"]), "link_rel_initial": f.get("linkRelInitial"),
        "first_face_loaded_ms": f.get("firstFaceLoadedAt") and round(f["firstFaceLoadedAt"]), "hangul_face_loaded_ms": f.get("hangulLoadedAt") and round(f["hangulLoadedAt"]),
        "image_requests": len(imgs), "image_failed": len([r for r in imgs if not ok(r)]), "image_KB": kb(sum(r["bytes"] for r in imgs if ok(r))), "failed_urls": [r["url"][-80:] for r in imgs if not ok(r)][:5],
        "hero": hero and {"currentSrc": hero.get("currentSrc"), "src": hero.get("src"), "srcset": hero.get("srcset"), "sizes": hero.get("sizes"), "naturalW": hero.get("naturalW"), "rect": hero.get("rect"), "complete": hero.get("complete"), "fetchpriority": hero.get("fetchpriority")},
        "hero_KB": hero_req and kb(hero_req["bytes"]), "hero_status": hero_req and hero_req["status"], "hero_start_ms": hero_req and hero_req["start_ms"], "hero_end_ms": hero_req and hero_req["end_ms"], "hero_priority": hero_req and hero_req["priority"],
        "nav": data.get("nav"), "perf_error": data.get("perfError"),
    }

CSS_DELAY_MS = int(os.environ.get("CSS_DELAY_MS", "0"))

def delay_css(ctx):
    """Simulate a slow fonts.googleapis.com: hold the CSS response for CSS_DELAY_MS, then pass it through unchanged."""
    if not CSS_DELAY_MS: return
    def handle(route):
        time.sleep(CSS_DELAY_MS / 1000); route.continue_()
    ctx.route("https://fonts.googleapis.com/**", handle)

def run(origin, out, runs, form, screens):
    os.makedirs(out, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for screen in screens:
            results = []
            for i in range(1, runs + 1):
                ctx = new_context(b, form); delay_css(ctx); pg = ctx.new_page(); errors = []; console = []
                pg.on("pageerror", lambda e: errors.append(str(e)))
                pg.on("console", lambda m: console.append(m.text[:200]) if m.type in ("error", "warning") and "favicon" not in m.text else None)
                pg.add_init_script(OBSERVER)
                cdp = pg.context.new_cdp_session(pg); log = NetLog(); log.attach(cdp); throttle(pg, form, cdp)
                pg.goto(origin + SCREENS[screen], wait_until="commit", timeout=120000)
                try: pg.locator(READY[screen]).first.wait_for(timeout=90000)
                except Exception as e: errors.append(f"ready timeout: {str(e)[:80]}")
                if screen == "public":
                    try: pg.wait_for_function("() => { const i = document.querySelector('img[data-testid=place-photo-image]'); return i && i.complete && i.naturalWidth > 0; }", timeout=40000)
                    except Exception as e: errors.append(f"hero load timeout: {str(e)[:80]}")
                try: pg.wait_for_function("() => document.fonts.status === 'loaded' && !!document.getElementById('app-font-aliases')", timeout=40000)
                except Exception as e: errors.append(f"fonts timeout: {str(e)[:80]}")
                pg.wait_for_timeout(2000)
                quiet = wait_quiet(pg, log)
                data = pg.evaluate(COLLECT); rows = log.rows()
                summary = summarize(rows, data)
                data.update({"screen": screen, "form": form, "path": SCREENS[screen], "run": i, "css_delay_ms": CSS_DELAY_MS, "errors": errors[:5], "console": console[:10], "network_quiet": quiet, "requests": rows, "summary": summary})
                if i == 1:
                    w = 1280 if form == "desktop" else 390
                    pg.screenshot(path=os.path.join(out, f"{screen}-{w}.png"), full_page=False)
                json.dump(data, open(os.path.join(out, f"{screen}-{form}-run{i}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
                s = summary
                print(f"{screen}-{form}-run{i}: fcp={s['fcp_ms']} lcp={s['lcp_ms']}({s['lcp_tag']}) cls={s['cls']} KB={s['transferKB_all']} css={s['font_css_requests']}/{s['font_css_KB']}KB chunks={s['font_chunks_ok']}/{s['font_chunks']} {s['font_chunks_KB']}KB "
                      f"blockingCSS={s['render_blocking_font_css']} aliasAt={s['alias_style_at_ms']} hangulAt={s['hangul_face_loaded_ms']} hero={s['hero'] and s['hero']['naturalW']}px/{s['hero_KB']}KB imgFail={s['image_failed']} quiet={quiet} err={errors[:1]}", flush=True)
                results.append(data); ctx.close()
            med = lambda f: statistics.median([f(v) for v in results if f(v) is not None]) if any(f(v) is not None for v in results) else None
            S = lambda k: med(lambda v: v["summary"][k])
            keys = ["fcp_ms", "lcp_ms", "cls", "shifts_after_fcp", "transferKB_all", "requests_all", "font_css_requests", "font_css_KB", "font_css_end_ms", "font_chunks", "font_chunks_ok", "font_chunks_KB", "font_first_chunk_start_ms", "font_last_chunk_end_ms",
                    "alias_style_at_ms", "link_rel_switched_at_ms", "first_face_loaded_ms", "hangul_face_loaded_ms", "image_requests", "image_failed", "image_KB", "hero_KB", "hero_start_ms", "hero_end_ms"]
            summary = {"n": len(results), "screen": screen, "form": form, "path": SCREENS[screen], "css_delay_ms": CSS_DELAY_MS, **{k: S(k) for k in keys},
                       "render_blocking_font_css": [v["summary"]["render_blocking_font_css"] for v in results], "render_blocking": results[0]["summary"]["render_blocking"],
                       "link": results[0]["summary"]["link"], "link_rel_initial": results[0]["summary"]["link_rel_initial"], "alias_rules": results[0]["summary"]["alias_rules"], "faces_by_family": results[0]["summary"]["faces_by_family"], "h1_font": results[0]["summary"]["h1_font"],
                       "lcp_tags": [v["summary"]["lcp_tag"] for v in results], "hero": results[0]["summary"]["hero"], "hero_status": [v["summary"]["hero_status"] for v in results], "hero_priority": [v["summary"]["hero_priority"] for v in results],
                       "failed_urls": sorted({u for v in results for u in v["summary"]["failed_urls"]}),
                       "per_run": [{k: v["summary"][k] for k in ("fcp_ms", "lcp_ms", "cls", "transferKB_all", "font_css_KB", "font_chunks_ok", "font_chunks_KB", "alias_style_at_ms", "hangul_face_loaded_ms", "hero_KB", "image_failed")} | {"quiet": v["network_quiet"], "errors": v["errors"]} for v in results]}
            json.dump(summary, open(os.path.join(out, f"summary-{screen}-{form}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
            print("SUMMARY", json.dumps({k: summary[k] for k in summary if k not in ("per_run", "render_blocking", "link", "hero")}, ensure_ascii=False))
        b.close()

def swap(origin, out, form, screens):
    """Throttled: screenshot right after text is visible with system fonts (pre-swap) and right after the hangul brand face loads (post-swap)."""
    os.makedirs(out, exist_ok=True)
    w = 1280 if form == "desktop" else 390
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for screen in screens:
            ctx = new_context(b, form); delay_css(ctx); pg = ctx.new_page(); pg.add_init_script(OBSERVER)
            cdp = pg.context.new_cdp_session(pg); throttle(pg, form, cdp)
            pg.goto(origin + SCREENS[screen], wait_until="commit", timeout=120000)
            info = {"screen": screen, "form": form, "css_delay_ms": CSS_DELAY_MS, "pre": None, "post": None, "states": []}
            t0 = time.time(); got_pre = False
            while time.time() - t0 < 90:
                st = pg.evaluate("""() => { const f = window.__perf.fonts; const text = document.body && document.body.innerText.trim().length > 20; let loaded = 0; document.fonts.forEach(x => { if (x.status === 'loaded' && /^(IBMPlexSansKR|GowunBatang)_/.test(x.family.replace(/["']/g, ''))) loaded++; });
                    return { t: Math.round(performance.now()), text, alias: !!document.getElementById('app-font-aliases'), loaded, hangul: f.hangulLoadedAt != null, fcp: f.fcp && Math.round(f.fcp) }; }""")
                info["states"].append(st)
                if not got_pre and st["text"] and st["loaded"] == 0:
                    # CDP capture: Playwright's page.screenshot() waits for document.fonts.ready and would miss the system-font moment
                    import base64; png = cdp.send("Page.captureScreenshot", {"format": "png"})["data"]
                    open(os.path.join(out, f"{screen}-{w}-pre-swap.png"), "wb").write(base64.b64decode(png)); got_pre = True
                    info["pre"] = {**st, "shot_done": pg.evaluate("() => { let n = 0; document.fonts.forEach(x => { if (x.status === 'loaded' && /^(IBMPlexSansKR|GowunBatang)_/.test(x.family.replace(/[\"']/g, ''))) n++; }); return { t: Math.round(performance.now()), loaded: n }; }")}
                if st["hangul"] and st["loaded"] > 0 and got_pre:
                    pg.wait_for_timeout(150)
                    pg.screenshot(path=os.path.join(out, f"{screen}-{w}-post-swap.png")); info["post"] = pg.evaluate("() => ({ t: Math.round(performance.now()), fonts: window.__perf.fonts })")
                    break
                if st["hangul"] and not got_pre:   # swap happened before any text was painted (blocking CSS): nothing to catch
                    info["pre"] = {"note": "fonts loaded before first text paint", **st}; break
                pg.wait_for_timeout(60)
            info["final_fonts"] = pg.evaluate("() => window.__perf.fonts")
            json.dump(info, open(os.path.join(out, f"swap-{screen}-{form}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
            print("swap", screen, form, "pre:", info["pre"], "post:", info["post"] and info["post"]["t"])
            ctx.close()
        b.close()

def diff(before, after):
    from PIL import Image, ImageChops
    out = {}
    for name in sorted(os.listdir(before)):
        if not name.endswith(".png") or "swap" in name or not os.path.exists(os.path.join(after, name)): continue
        a = Image.open(os.path.join(before, name)).convert("RGB"); b_ = Image.open(os.path.join(after, name)).convert("RGB")
        if a.size != b_.size: out[name] = {"size_before": a.size, "size_after": b_.size, "diff_pixels": None}; continue
        d = ImageChops.difference(a, b_).convert("L").point(lambda v: 255 if v > 8 else 0)
        bbox = d.getbbox(); n = sum(1 for v in d.getdata() if v)
        out[name] = {"size": a.size, "diff_pixels": n, "diff_ratio": round(n / (a.size[0] * a.size[1]), 6), "bbox": bbox}
        if n: d.save(os.path.join(after, name.replace(".png", "-diff.png")))
    json.dump(out, open(os.path.join(after, "pixel-diff.json"), "w", encoding="utf8"), indent=1)
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "run":
        screens = a[5].split(",") if len(a) > 5 else list(SCREENS)
        run(a[1], a[2], int(a[3]), a[4], screens)
    elif a[0] == "swap":
        screens = a[4].split(",") if len(a) > 4 else list(SCREENS)
        swap(a[1], a[2], a[3], screens)
    elif a[0] == "diff": diff(a[1], a[2])
