"""CLS(레이아웃 밀림) 측정 — 둘러보기 / 홈 / 설정, Playwright + CDP.

design/perf/2026-12-12-audit/scripts/measure.py 와 2026-12-16-impl/scripts/images.py 의 seed / new_context / throttle /
OBSERVER 골격을 복사해 쓰고, 레이아웃 밀림 항목만 넓혔다 (shift 하나하나의 시각·값·원인 노드, 핵심 요소 표시 시각).

  python -I -X utf8 cls.py seed <origin> <state.json>                                  # 온보딩 한 번, 저장 상태 기록
  python -I -X utf8 cls.py <origin> <state.json> <outDir> <runs> <mobile|desktop>      # 측정 (run 마다 새 컨텍스트·빈 캐시·CPU/망 제한)
  python -I -X utf8 cls.py loading <origin> <state.json> <outDir> <mobile|desktop> [delay_ms]   # /preview/* 응답을 늦춰 "불러오는 중" 캡처
  python -I -X utf8 cls.py summarize <outDir> <mobile|desktop>                       # run json 으로 summary 만 다시 만들기
  python -I -X utf8 cls.py dom <origin> <state.json> <out.json> <mobile|desktop> [delay_ms]     # 자리표시 DOM 검사(aria-hidden·글자·높이·Tab 순서) + 로드 완료 DOM 순서

run 마다 기록: CLS 누적값(sum), 세션 창 CLS(Lighthouse 방식: 1초 간격·5초 창 중 최대), shift 목록(시각·값·원인 노드 testid/텍스트·전후 위치),
FCP / LCP, 핵심 요소(place-card, settings-profile, 자리표시) 첫 표시·사라진 시각(MutationObserver, performance.now()).
수집 시점: 핵심 요소 표시 → 네트워크가 조용해진 뒤(진행 중 요청 0·1초 무소식) → 2.5초 더 기다린 뒤.
출력: <label>-<form>-run<n>.json, summary-cls-<form>.json, <label>-390.png (mobile) / <label>-1280.png (desktop).
"""
import json, os, re, statistics, sys, time
from collections import OrderedDict
from playwright.sync_api import sync_playwright

MOBILE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
DESKTOP = dict(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
# Lighthouse "slow 4G" simulated: 150ms RTT, 1.6Mbps down, 750kbps up, CPU x4. Desktop preset: 40ms, 10Mbps, CPU x1.
THROTTLE = {
    "mobile": dict(cpu=4, latency=150, download=1.6 * 1024 * 1024 / 8, upload=750 * 1024 / 8),
    "desktop": dict(cpu=1, latency=40, download=10 * 1024 * 1024 / 8, upload=10 * 1024 * 1024 / 8),
}
SCREENS = [("browse", "/browse?city=seoul&date=2026-12-16"), ("home", "/home"), ("settings", "/settings")]
READY = {"browse": "[data-testid=place-card]", "home": "[data-testid=place-card]", "settings": "[data-testid=settings-profile]"}
PLACEHOLDER = {"browse": "[data-testid=place-card-placeholder]", "home": "[data-testid=place-card-placeholder]", "settings": "[data-testid=settings-profile-placeholder]"}
PREVIEW_RE = re.compile(r"/preview/")                     # 계산 서버 응답 (둘러보기·홈 목록)
DEMO_RE = re.compile(r"demo[/\\]fetch|/preview/")        # + 체험판 데이터 청크 (설정 프로필은 이 청크로 읽혀 /preview 지연이 안 통한다). 홈에 쓰면 청크 요청이 끊겨 목록이 안 온다

OBSERVER = """
window.__perf = { lcp: null, cls: 0, shifts: [], fcp: null, marks: {}, longTasks: [] };
try {
  const rect = (r) => r ? { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) } : null;
  const desc = (n) => {
    if (!n) return null; if (n.nodeType === 3) n = n.parentElement; if (!n || !n.getAttribute) return { tag: n && n.nodeName };
    const tid = n.getAttribute('data-testid'); const anc = n.closest ? n.closest('[data-testid]') : null;
    return { tag: n.tagName, testid: tid || null, within: anc ? anc.getAttribute('data-testid') : null,
             label: n.getAttribute('aria-label') || null, role: n.getAttribute('role') || null, text: (n.textContent || '').trim().slice(0, 40) };
  };
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.lcp = { t: e.startTime, size: e.size, url: e.url || null, node: desc(e.element) }; }).observe({ type: 'largest-contentful-paint', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) { window.__perf.cls += e.value;
    window.__perf.shifts.push({ t: Math.round(e.startTime), v: e.value, sources: (e.sources || []).slice(0, 6).map(s => ({ node: desc(s.node), from: rect(s.previousRect), to: rect(s.currentRect) })) }); } }).observe({ type: 'layout-shift', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.longTasks.push({ t: e.startTime, d: e.duration }); }).observe({ type: 'longtask', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (e.name === 'first-contentful-paint') window.__perf.fcp = e.startTime; }).observe({ type: 'paint', buffered: true });
  const WATCH = ['place-card', 'settings-profile', 'place-card-placeholder', 'settings-profile-placeholder', 'start-over', 'browse-customize'];
  const check = () => { for (const id of WATCH) { const el = document.querySelector('[data-testid="' + id + '"]'); const m = window.__perf.marks[id] || (window.__perf.marks[id] = { first: null, gone: null });
    if (el && m.first == null) m.first = Math.round(performance.now()); if (!el && m.first != null && m.gone == null) m.gone = Math.round(performance.now()); }
    const pb = document.querySelector('[role=progressbar]'); const pm = window.__perf.marks.progressbar || (window.__perf.marks.progressbar = { first: null, gone: null });
    if (pb && pm.first == null) pm.first = Math.round(performance.now()); if (!pb && pm.first != null && pm.gone == null) pm.gone = Math.round(performance.now()); };
  new MutationObserver(check).observe(document, { childList: true, subtree: true, attributes: false }); document.addEventListener('DOMContentLoaded', check);
} catch (e) { window.__perfError = String(e); }
"""
COLLECT = """
() => {
  const p = window.__perf; const nav = performance.getEntriesByType('navigation')[0];
  const fcp = p.fcp ?? (performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime ?? null;
  const api = performance.getEntriesByType('resource').filter(r => r.name.includes('/preview/')).map(r => ({ url: r.name.replace(/^https?:\\/\\/[^/]+/, '').slice(0, 80), start: Math.round(r.startTime), end: Math.round(r.responseEnd) }));
  return { fcp, lcp: p.lcp, cls: p.cls, shifts: p.shifts, marks: p.marks, longTasks: p.longTasks.length, api,
    nav: nav ? { ttfb: nav.responseStart, domContentLoaded: nav.domContentLoadedEventEnd, load: nav.loadEventEnd } : null,
    domNodes: document.getElementsByTagName('*').length, scrollY: window.scrollY, perfError: window.__perfError || null };
}
"""

def new_context(browser, form, state=None):
    opts = dict(MOBILE if form == "mobile" else DESKTOP)
    return browser.new_context(**opts, locale="ko-KR", storage_state=state,
                               geolocation={"latitude": 37.5796, "longitude": 126.977}, permissions=["geolocation"])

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

class NetLog:
    """CDP 요청 진행 상태만 추적한다 (조용해질 때까지 기다리는 용도). Playwright networkidle 은 한 번 도달하면 바로 풀려 쓰기 어렵다."""
    def __init__(self): self.pending = set(); self.last_event = time.time(); self.count = 0
    def attach(self, cdp):
        def on_req(e): self.pending.add(e["requestId"]); self.last_event = time.time(); self.count += 1
        def on_done(e): self.pending.discard(e["requestId"]); self.last_event = time.time()
        cdp.on("Network.requestWillBeSent", on_req); cdp.on("Network.loadingFinished", on_done); cdp.on("Network.loadingFailed", on_done)

def wait_quiet(pg, net, timeout=30.0, quiet=1.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not net.pending and time.time() - net.last_event >= quiet: return True
        pg.wait_for_timeout(250)
    return False

def windowed_cls(shifts, gap=1000, span=5000):
    """Lighthouse/CrUX 세션 창: 1초 넘게 끊기면 새 창, 창은 최대 5초. 창 합 중 최대."""
    best = cur = 0.0; start = prev = None
    for s in sorted(shifts, key=lambda s: s["t"]):
        if start is None or s["t"] - prev > gap or s["t"] - start > span: cur = 0.0; start = s["t"]
        cur += s["v"]; prev = s["t"]; best = max(best, cur)
    return best

def node_key(n):
    if not n: return "?"
    return f"{n.get('tag')}#{n.get('testid') or ''}@{n.get('within') or ''}:{(n.get('label') or n.get('text') or '')[:30]}"

def summarize(out, form, results=None):
    if results is None:
        results = {}
        for label, _ in SCREENS:
            i = 1
            while os.path.exists(os.path.join(out, f"{label}-{form}-run{i}.json")):
                results.setdefault(label, []).append(json.load(open(os.path.join(out, f"{label}-{form}-run{i}.json"), encoding="utf8"))); i += 1
    summary = {}
    for label, vs in results.items():
        med = lambda f: statistics.median([f(v) for v in vs if f(v) is not None]) if any(f(v) is not None for v in vs) else None
        nodes = OrderedDict()
        for v in vs:
            for s in v["shifts"]:
                for src in s["sources"]:
                    k = node_key(src["node"]); e = nodes.setdefault(k, {"runs": set(), "value_sum": 0.0, "count": 0, "first_t": s["t"]})
                    e["runs"].add(v["run"]); e["value_sum"] += s["v"] / max(1, len(s["sources"])); e["count"] += 1; e["first_t"] = min(e["first_t"], s["t"])
        node_list = sorted(({"node": k, **{kk: (sorted(vv) if isinstance(vv, set) else round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in e.items()}} for k, e in nodes.items()), key=lambda e: -e["value_sum"])
        mk = lambda key, which: med(lambda v: (v["marks"].get(key) or {}).get(which))
        summary[label] = {"n": len(vs), "form": form, "path": vs[0]["path"],
                          "cls": med(lambda v: v["cls"]), "cls_runs": [round(v["cls"], 4) for v in vs],
                          "cls_windowed": med(lambda v: v["cls_windowed"]), "cls_windowed_runs": [round(v["cls_windowed"], 4) for v in vs],
                          "shift_count": med(lambda v: len(v["shifts"])), "fcp": med(lambda v: v["fcp"]), "lcp": med(lambda v: v["lcp"]["t"] if v["lcp"] else None),
                          "ready_wall_ms": med(lambda v: v["ready_wall_ms"]),
                          "key_first_ms": mk(READY[label][13:-1], "first"), "placeholder_first_ms": mk(PLACEHOLDER[label][13:-1], "first"), "placeholder_gone_ms": mk(PLACEHOLDER[label][13:-1], "gone"),
                          "progressbar_first_ms": mk("progressbar", "first"), "progressbar_gone_ms": mk("progressbar", "gone"),
                          "shift_nodes": node_list[:12], "network_quiet_reached": [v["network_quiet_reached"] for v in vs], "errors": [v["errors"] for v in vs if v["errors"]]}
    json.dump(summary, open(os.path.join(out, f"summary-cls-{form}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "shift_nodes"} for k, v in summary.items()}, ensure_ascii=False, indent=1))

def run(origin, state_path, out, runs, form):
    os.makedirs(out, exist_ok=True)
    state = json.load(open(state_path, encoding="utf8"))
    results = {}; shot_w = 390 if form == "mobile" else 1280
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for label, path in SCREENS:
            for i in range(1, runs + 1):
                ctx = new_context(b, form, state); pg = ctx.new_page(); errors = []
                pg.on("pageerror", lambda e: errors.append(str(e))); pg.add_init_script(OBSERVER)
                cdp = pg.context.new_cdp_session(pg); net = NetLog(); net.attach(cdp); throttle(pg, form, cdp)
                t_nav = time.time()
                pg.goto(origin + path, wait_until="commit", timeout=120000)
                try: pg.locator(READY[label]).first.wait_for(timeout=90000)
                except Exception as e: errors.append(f"ready timeout: {e}")
                ready_ms = round((time.time() - t_nav) * 1000)
                quiet = wait_quiet(pg, net, timeout=30.0)
                pg.wait_for_timeout(2500)
                data = pg.evaluate(COLLECT)
                data.update({"label": label, "form": form, "path": path, "run": i, "ready_wall_ms": ready_ms, "network_quiet_reached": quiet, "requests": net.count, "errors": errors[:5]})
                data["cls_windowed"] = windowed_cls(data["shifts"])
                if i == 1: pg.screenshot(path=os.path.join(out, f"{label}-{shot_w}.png"), full_page=False)
                json.dump(data, open(os.path.join(out, f"{label}-{form}-run{i}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
                lcp = data["lcp"]["t"] if data["lcp"] else None; m = data["marks"]
                top = sorted(data["shifts"], key=lambda s: -s["v"])[:2]
                print(f"{label}-{form}-run{i}: cls={data['cls']:.4f} win={data['cls_windowed']:.4f} shifts={len(data['shifts'])} fcp={data['fcp'] and round(data['fcp'])} lcp={lcp and round(lcp)} "
                      f"ready={m.get(READY[label][13:-1], {}).get('first')} ph={m.get(PLACEHOLDER[label][13:-1], {}).get('first')}->{m.get(PLACEHOLDER[label][13:-1], {}).get('gone')} quiet={quiet} "
                      f"top={[(s['t'], round(s['v'], 4), [node_key(x['node']) for x in s['sources'][:2]]) for s in top]} err={errors[:1]}", flush=True)
                results.setdefault(label, []).append(data)
                ctx.close()
        b.close()
    summarize(out, form, results)

def delay_preview(pg, delay_ms, pattern=PREVIEW_RE):
    """/preview/* 응답을 delay_ms 늦춘다 (불러오는 중 상태를 오래 보기 위해). 화면 번들·글꼴은 그대로."""
    def handler(route):
        try: pg.wait_for_timeout(delay_ms)
        except Exception: time.sleep(delay_ms / 1000)
        try: route.continue_()
        except Exception: pass
    pg.route(pattern, handler)

LOADING_SEL = "[data-testid=place-card-placeholder], [data-testid=settings-profile-placeholder], [role=progressbar]"

def loading(origin, state_path, out, form, delay_ms=3000):
    os.makedirs(out, exist_ok=True)
    state = json.load(open(state_path, encoding="utf8")); shot_w = 390 if form == "mobile" else 1280
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for label, path in SCREENS:
            ctx = new_context(b, form, state); pg = ctx.new_page(); delay_preview(pg, min(delay_ms, 3000) if label == "settings" else delay_ms, DEMO_RE if label == "settings" else PREVIEW_RE)
            pg.goto(origin + path, wait_until="commit", timeout=120000)
            pg.locator(LOADING_SEL).locator("visible=true").first.wait_for(timeout=90000)
            pg.wait_for_timeout(400)   # 글꼴·자리표시가 그려질 시간
            has_ph = pg.locator(PLACEHOLDER[label]).count()
            cards = pg.locator(READY[label]).count()
            pg.screenshot(path=os.path.join(out, f"{label}-loading-{shot_w}.png"), full_page=False)
            print(f"{label}-loading-{shot_w}.png placeholder={has_ph} real={cards}", flush=True)
            ctx.close()
        b.close()

PLACEHOLDER_JS = """
(sel) => {
  const w = document.querySelector(sel); if (!w) return null;
  const r = w.getBoundingClientRect();
  const cells = Array.from(w.querySelectorAll('[data-testid=place-card-placeholder-cell]'));
  const focusable = w.querySelectorAll('a, button, input, select, textarea, [tabindex], [role=button], [role=link]');
  const cs = (el) => getComputedStyle(el);
  return { ariaHidden: w.getAttribute('aria-hidden'), role: w.getAttribute('role'), text: (w.innerText || '').trim(), textContent: (w.textContent || '').trim(),
    rect: { x: r.x, y: r.y, w: r.width, h: r.height }, tabIndexAttr: w.getAttribute('tabindex'), focusableInside: focusable.length,
    cells: cells.map(c => { const cr = c.getBoundingClientRect(); const card = c.firstElementChild; const kr = card ? card.getBoundingClientRect() : cr; return { x: Math.round(cr.x), y: Math.round(cr.y), w: cr.width, h: kr.height, bg: card ? cs(card).backgroundColor : null, border: card ? cs(card).borderTopColor : null }; }),
    inner: (() => { const inner = w.firstElementChild; return inner ? inner.getBoundingClientRect().height : null; })() };
}
"""
REAL_JS = """
(sel) => Array.from(document.querySelectorAll(sel)).slice(0, 6).map(c => { const r = c.getBoundingClientRect(); return { h: r.height, w: r.width, y: Math.round(r.y),
  name: (c.querySelector('[data-testid=place-name]') || {}).textContent || null, noPhoto: !!c.querySelector('[data-testid=compact-photo-placeholder]'),
  bodyLines: c.querySelectorAll('[data-testid=public-feature], [data-testid=recommendation-reason], [data-testid=recommendation-evidence], [data-testid=hours-summary], [data-testid=place-distance], [data-testid=hours-closed]').length }; })
"""
ORDER_JS = """
() => ({ text: (document.body.innerText || '').replace(/\\s+/g, ' ').trim(), testids: Array.from(document.querySelectorAll('[data-testid]')).map(e => e.getAttribute('data-testid')),
  headings: Array.from(document.querySelectorAll('[role=heading], h1, h2, h3')).map(h => (h.textContent || '').trim()), docHeight: document.documentElement.scrollHeight,
  focusables: Array.from(document.querySelectorAll('a[href], button, input, [tabindex]:not([tabindex="-1"]), [role=button], [role=link]')).filter(e => e.getClientRects().length).map(e => (e.getAttribute('aria-label') || e.textContent || '').trim().slice(0, 30)) })
"""
ACTIVE_JS = """
() => { const a = document.activeElement; if (!a || a === document.body) return { body: true };
  return { tag: a.tagName, testid: a.getAttribute('data-testid'), label: a.getAttribute('aria-label'), text: (a.textContent || '').trim().slice(0, 30),
    inPlaceholder: !!a.closest('[data-testid=place-card-placeholder], [data-testid=settings-profile-placeholder]') }; }
"""

def dom(origin, state_path, out_json, form, delay_ms=8000):
    os.makedirs(os.path.dirname(out_json) or ".", exist_ok=True)
    state = json.load(open(state_path, encoding="utf8")); report = {"form": form, "delay_ms": delay_ms}
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for label, path in SCREENS:
            ctx = new_context(b, form, state); pg = ctx.new_page(); r = {}
            delay_preview(pg, min(delay_ms, 4000) if label == "settings" else delay_ms, DEMO_RE if label == "settings" else PREVIEW_RE)
            pg.goto(origin + path, wait_until="commit", timeout=120000)
            try: pg.locator(LOADING_SEL).locator("visible=true").first.wait_for(timeout=30000)
            except Exception as e: r["loading_state_missed"] = str(e).splitlines()[0]
            pg.wait_for_timeout(300)
            r["placeholder"] = pg.evaluate(PLACEHOLDER_JS, PLACEHOLDER[label])
            r["loading_order"] = pg.evaluate(ORDER_JS)
            tabs = []
            for _ in range(30):
                pg.keyboard.press("Tab"); tabs.append(pg.evaluate(ACTIVE_JS))
                if pg.locator(READY[label]).count(): break
            r["tab_order_while_loading"] = tabs; r["tab_hit_placeholder"] = any(t.get("inPlaceholder") for t in tabs)
            try: pg.locator(READY[label]).first.wait_for(timeout=60000)
            except Exception as e: r["ready_error"] = str(e).splitlines()[0]
            pg.wait_for_timeout(2500)
            r["real"] = pg.evaluate(REAL_JS, READY[label]); r["loaded_order"] = pg.evaluate(ORDER_JS)
            r["placeholder_after_load"] = pg.locator(PLACEHOLDER[label]).count()
            if r["placeholder"] and r["placeholder"]["cells"]:
                ph = [c["h"] for c in r["placeholder"]["cells"]]; real = [c["h"] for c in r["real"]]
                r["height_diff_px"] = [round(a - b_, 1) for a, b_ in zip(ph, real)]
            elif r["placeholder"]:
                r["height_diff_px"] = [round(r["placeholder"]["rect"]["h"] - r["real"][0]["h"], 1)] if r["real"] else None
            report[label] = r
            print(f"{label}: placeholder={'yes' if r['placeholder'] else 'no'} ariaHidden={(r['placeholder'] or {}).get('ariaHidden')} text={(r['placeholder'] or {}).get('textContent')!r} focusable={(r['placeholder'] or {}).get('focusableInside')} "
                  f"ph_h={[c['h'] for c in (r['placeholder'] or {}).get('cells', [])] or (r['placeholder'] or {}).get('rect', {}).get('h')} real_h={[c['h'] for c in r['real']]} diff={r.get('height_diff_px')} tabHit={r['tab_hit_placeholder']} after={r['placeholder_after_load']}", flush=True)
            ctx.close()
        b.close()
    json.dump(report, open(out_json, "w", encoding="utf8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "seed": seed(a[1], a[2])
    elif a and a[0] == "summarize": summarize(a[1], a[2])
    elif a and a[0] == "loading": loading(a[1], a[2], a[3], a[4], int(a[5]) if len(a) > 5 else 3000)
    elif a and a[0] == "dom": dom(a[1], a[2], a[3], a[4], int(a[5]) if len(a) > 5 else 8000)
    else:
        if a and a[0] == "run": a = a[1:]
        origin, state_path, out, runs, form = a[0], a[1], a[2], int(a[3]), a[4]
        assert form in ("mobile", "desktop"), "form must be mobile|desktop"
        run(origin, state_path, out, runs, form)
