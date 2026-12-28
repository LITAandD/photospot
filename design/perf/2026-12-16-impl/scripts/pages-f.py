"""PR6(F안: 계산 서버 응답 다이어트·공개 캐시) 전·후 화면 측정 — Playwright + CDP.

네 화면(홈·둘러보기·상세·공개 상세)을 느린 4G·CPU×4·390px(모바일)로 3회 열어 LCP·FCP와 /preview/* 요청의
전송·원본 크기·응답 시간을 기록하고, 1회차에 390·1280 캡처(뷰포트·전체)를 남긴다. 캡처는 모든 <img>가 끝난 뒤 찍어
전·후 픽셀 비교(pixel-diff.py)에 쓴다. detail.py의 seed/throttle/new_context를 그대로 가져왔다.

  python -I -X utf8 pages-f.py seed <origin> <state.json>
  python -I -X utf8 pages-f.py run  <origin> <state.json> <outDir> <runs>

산출물: <outDir>/<screen>-mobile-run<n>.json, summary.json, <screen>-{390,1280}-{vp,full}.png
"""
import json, os, statistics, sys, time
from playwright.sync_api import sync_playwright

PLACE_ID = "3e425403-dffd-54ed-8d4c-eecb2223c763"
DATE = time.strftime("%Y-%m-%d")
SCREENS = {
    "home": (f"/home?date={DATE}", "[data-testid=place-card]", True),
    "browse": (f"/browse?city=seoul&date={DATE}", "[data-testid=place-card]", False),
    "detail": (f"/place/{PLACE_ID}?date={DATE}", "[data-testid=place-gallery]", True),
    "public": (f"/browse/{PLACE_ID}?city=seoul&date={DATE}", "img[data-testid=place-photo-image]", False),
}
MOBILE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
DESKTOP = dict(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
# Lighthouse "slow 4G": 150ms RTT, 1.6Mbps down, 750kbps up, CPU x4.
THROTTLE = dict(cpu=4, latency=150, download=1.6 * 1024 * 1024 / 8, upload=750 * 1024 / 8)
OBSERVER = """
window.__perf = { lcp: null, fcp: null };
try {
  new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.lcp = { t: e.startTime, size: e.size, url: e.url || null, tag: e.element ? e.element.tagName : null,
    testid: e.element && e.element.closest && e.element.closest('[data-testid]') ? e.element.closest('[data-testid]').getAttribute('data-testid') : null }; }).observe({ type: 'largest-contentful-paint', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (e.name === 'first-contentful-paint') window.__perf.fcp = e.startTime; }).observe({ type: 'paint', buffered: true });
} catch (e) {}
"""
IMAGES_DONE = "Array.from(document.images).every(i => i.complete)"


def new_context(browser, form, state=None):
    opts = dict(MOBILE if form == "mobile" else DESKTOP)
    return browser.new_context(**opts, locale="ko-KR", storage_state=state,
                               geolocation={"latitude": 37.5796, "longitude": 126.977}, permissions=["geolocation"])


def throttle(page, cdp):
    cdp.send("Network.enable")
    cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": THROTTLE["latency"],
                                                  "downloadThroughput": THROTTLE["download"], "uploadThroughput": THROTTLE["upload"]})
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": THROTTLE["cpu"]})


def vis(loc): return loc.locator("visible=true").last


def seed(origin, state_path):
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        ctx = new_context(b, "mobile"); pg = ctx.new_page()
        pg.goto(origin + "/", wait_until="domcontentloaded", timeout=120000)
        pg.get_by_text("시작하기", exact=True).last.wait_for(timeout=120000); pg.get_by_text("시작하기", exact=True).last.click()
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
        pg.locator("[data-testid=place-card]").first.wait_for(timeout=120000)
        ctx.storage_state(path=state_path)
        print("seeded", state_path)
        b.close()


class ApiLog:
    """/preview/* 요청의 시작·끝 시각, 전송 바이트(encodedDataLength), 원본 바이트(응답 본문 길이), Cache-Control."""

    def __init__(self, cdp):
        self.cdp, self.reqs = cdp, {}
        cdp.on("Network.requestWillBeSent", self.start)
        cdp.on("Network.responseReceived", self.response)
        cdp.on("Network.loadingFinished", self.finish)

    def start(self, e):
        url = e["request"]["url"]
        if "/preview/" in url:
            self.reqs[e["requestId"]] = {"url": url.split("//", 1)[-1].split("/", 1)[-1], "method": e["request"]["method"], "t0": e["timestamp"]}

    def response(self, e):
        r = self.reqs.get(e["requestId"])
        if r:
            r["status"] = e["response"]["status"]; r["cache_control"] = e["response"]["headers"].get("cache-control") or e["response"]["headers"].get("Cache-Control")
            r["ttfb_ms"] = round((e["timestamp"] - r["t0"]) * 1000)

    def finish(self, e):
        r = self.reqs.get(e["requestId"])
        if r:
            r["transfer"] = e["encodedDataLength"]; r["ms"] = round((e["timestamp"] - r["t0"]) * 1000)
            try:
                r["raw"] = len(self.cdp.send("Network.getResponseBody", {"requestId": e["requestId"]})["body"].encode("utf8"))
            except Exception:
                r["raw"] = None

    def rows(self):
        return [{k: v for k, v in r.items() if k != "t0"} for r in self.reqs.values()]


def settle(pg, ready, timeout=120000):
    pg.locator(ready).first.wait_for(timeout=timeout)
    deadline = time.time() + 60
    while time.time() < deadline and not pg.evaluate(IMAGES_DONE):
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(1500)


def run(origin, state_path, out, runs):
    os.makedirs(out, exist_ok=True)
    state = json.load(open(state_path, encoding="utf8"))
    summary = {}
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        for screen, (path, ready, needs_state) in SCREENS.items():
            results = []
            for i in range(1, runs + 1):
                ctx = new_context(b, "mobile", state if needs_state else None); pg = ctx.new_page()
                pg.add_init_script(OBSERVER)
                cdp = pg.context.new_cdp_session(pg); log = ApiLog(cdp); throttle(pg, cdp)
                t0 = time.time()
                pg.goto(origin + path, wait_until="domcontentloaded", timeout=120000)
                settle(pg, ready)
                perf = pg.evaluate("window.__perf")
                result = {"screen": screen, "run": i, "lcp_ms": round(perf["lcp"]["t"]) if perf["lcp"] else None, "lcp": perf["lcp"],
                          "fcp_ms": round(perf["fcp"]) if perf["fcp"] else None, "wall_ms": round((time.time() - t0) * 1000), "api": log.rows()}
                results.append(result)
                json.dump(result, open(os.path.join(out, f"{screen}-mobile-run{i}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
                if i == 1:
                    pg.screenshot(path=os.path.join(out, f"{screen}-390-vp.png"))
                    pg.screenshot(path=os.path.join(out, f"{screen}-390-full.png"), full_page=True)
                print(f"{screen} run{i}: LCP {result['lcp_ms']}ms FCP {result['fcp_ms']}ms api=" +
                      ", ".join(f"{r['url'].split('?')[0]} {r.get('raw')}/{r.get('transfer')}B {r.get('ms')}ms" for r in result["api"]))
                ctx.close()
            # 1280 캡처(스로틀 없음)
            ctx = new_context(b, "desktop", state if needs_state else None); pg = ctx.new_page()
            pg.goto(origin + path, wait_until="domcontentloaded", timeout=120000); settle(pg, ready)
            pg.screenshot(path=os.path.join(out, f"{screen}-1280-vp.png"))
            pg.screenshot(path=os.path.join(out, f"{screen}-1280-full.png"), full_page=True)
            ctx.close()
            lcps = [r["lcp_ms"] for r in results if r["lcp_ms"]]
            api = {}
            for r in results:
                for a in r["api"]:
                    key = a["method"] + " " + a["url"].split("?")[0]
                    api.setdefault(key, {"raw": a.get("raw"), "transfer": [], "ms": [], "cache_control": a.get("cache_control")})
                    api[key]["transfer"].append(a.get("transfer")); api[key]["ms"].append(a.get("ms"))
            summary[screen] = {"lcp_median_ms": statistics.median(lcps) if lcps else None, "lcp_runs": [r["lcp_ms"] for r in results],
                               "fcp_runs": [r["fcp_ms"] for r in results],
                               "api": {k: {"raw": v["raw"], "transfer": v["transfer"][0] if v["transfer"] else None,
                                           "ms_median": statistics.median([m for m in v["ms"] if m is not None]) if any(m is not None for m in v["ms"]) else None,
                                           "ms_runs": v["ms"], "cache_control": v["cache_control"]} for k, v in api.items()}}
        b.close()
    json.dump({"date": DATE, "origin": origin, "runs": runs, "throttle": "slow 4G, CPU x4, 390px DPR2", "screens": summary},
              open(os.path.join(out, "summary.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "seed": seed(a[1], a[2])
    else: run(a[1], a[2], a[3], int(a[4]))
