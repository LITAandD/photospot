"""현재 화면('전') 캡처 + 측정. 390x844, DPR 2. 결과: shots/before-*.png, measurements.json"""
import glob, json, os, re, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE = "http://localhost:8081"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("shots")
OUT.mkdir(parents=True, exist_ok=True)
TODAY = time.strftime("%Y-%m-%d")
measurements = {}

MEASURE_JS = """
() => {
  const vh = window.innerHeight, vw = window.innerWidth;
  const els = [...document.body.querySelectorAll('*')];
  const inView = (r) => r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < vh;
  const textBlocks = []; const colors = new Set(); const bgs = new Set(); const sizes = {}; const radii = new Set();
  const buttons = [];
  for (const el of els) {
    const r = el.getBoundingClientRect();
    if (!inView(r)) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || cs.opacity === '0') continue;
    const ownText = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join('');
    if (ownText) {
      textBlocks.push({ text: ownText.slice(0, 40), size: parseFloat(cs.fontSize), color: cs.color, top: Math.round(r.top) });
      colors.add(cs.color);
      const fs = Math.round(parseFloat(cs.fontSize)); sizes[fs] = (sizes[fs] || 0) + 1;
    }
    if (cs.backgroundColor && cs.backgroundColor !== 'rgba(0, 0, 0, 0)') bgs.add(cs.backgroundColor);
    if (cs.borderTopLeftRadius && cs.borderTopLeftRadius !== '0px' && cs.borderTopWidth !== '0px') radii.add(cs.borderTopLeftRadius);
    const role = el.getAttribute('role');
    if (role === 'button' || role === 'link' || el.tagName === 'BUTTON' || el.tagName === 'A') {
      buttons.push({ label: (el.getAttribute('aria-label') || el.innerText || '').trim().slice(0, 30), w: Math.round(r.width), h: Math.round(r.height), top: Math.round(r.top) });
    }
  }
  return { viewport: {w: vw, h: vh}, pageHeight: document.documentElement.scrollHeight, textBlocks: textBlocks.length,
    textColors: [...colors], bgColors: [...bgs], fontSizes: sizes, radii: [...radii], buttons, sampleText: textBlocks.slice(0, 60) };
}
"""

def measure(page, name, extra=None):
    data = page.evaluate(MEASURE_JS)
    if extra: data.update(extra)
    measurements.setdefault(name, {}).update(data)
    print(f"  {name}: textBlocks={data['textBlocks']} colors={len(data['textColors'])}+{len(data['bgColors'])}bg sizes={data['fontSizes']} pageH={data['pageHeight']} buttons={len(data['buttons'])}")

SCROLL_H = "() => Math.max(...[...document.querySelectorAll('div')].map(d => d.scrollHeight > d.clientHeight + 4 ? d.scrollHeight : 0), document.documentElement.scrollHeight)"
def shot(page, name, full=False):
    page.wait_for_timeout(800)
    page.screenshot(path=str(OUT / f"before-{name}.png"), full_page=False)
    if full:
        h = page.evaluate(SCROLL_H)
        measurements.setdefault(name, {})["fullHeight"] = h
        page.set_viewport_size({"width": 390, "height": min(int(h) + 4, 9000)})
        page.wait_for_timeout(1200)
        page.screenshot(path=str(OUT / f"before-{name}-full.png"), full_page=False)
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(800)
    print("shot", name)

def top_of(page, locator):
    try:
        box = locator.locator('visible=true').first.bounding_box(timeout=3000)
        return round(box['y']) if box else None
    except Exception:
        return None

with sync_playwright() as p:
    exe = next(iter(sorted(glob.glob(os.path.expandvars(r"%LOCALAPPDATA%/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell.exe")))), None)
    b = p.chromium.launch(args=["--no-sandbox"], executable_path=exe)
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="ko-KR")
    pg = ctx.new_page()
    vis = lambda loc: loc.locator("visible=true").last
    tap = lambda text: vis(pg.get_by_text(text, exact=True)).click()
    fill = lambda label, value: vis(pg.get_by_label(label)).fill(value)
    def go(text, url_part, tries=3):
        for _ in range(tries):
            if url_part in pg.url: return
            tap(text)
            for _ in range(50):
                pg.wait_for_timeout(200)
                if url_part in pg.url: pg.wait_for_timeout(500); return
        raise RuntimeError(f"{text} → {url_part} 이동 실패 (현재 {pg.url})")

    # 0. 대문
    pg.goto(BASE, wait_until="domcontentloaded", timeout=180000)
    pg.locator("text=시작하기").last.wait_for(timeout=180000)
    shot(pg, "welcome"); measure(pg, "welcome")

    # 1. 둘러보기(서울) — 로그인 없이
    pg.goto(f"{BASE}/browse?city=seoul&date={TODAY}", wait_until="domcontentloaded")
    pg.get_by_test_id("place-card").locator("visible=true").first.wait_for(timeout=120000)
    pg.wait_for_timeout(2500)
    cards = pg.get_by_test_id("place-card").locator("visible=true")
    first_card_top = top_of(pg, pg.get_by_test_id("place-card"))
    n_cards = cards.count()
    with_photo = pg.locator('[data-testid="place-card"] img').count()
    shot(pg, "browse", full=True)
    measure(pg, "browse", {"firstCardTop": first_card_top, "cards": n_cards, "cardsWithPhoto": with_photo,
                           "firstCardText": cards.first.inner_text()[:200]})

    # 2. 로그인 → 온보딩 → 홈
    pg.goto(BASE, wait_until="domcontentloaded")
    pg.locator("text=시작하기").last.wait_for(timeout=60000)
    tap("시작하기")
    pg.locator("text=추천 시작하기").last.wait_for(timeout=60000)
    # 동의 체크
    boxes = pg.get_by_role("checkbox").locator("visible=true")
    if boxes.count():
        boxes.first.click()
    shot(pg, "login")
    go("추천 시작하기", "onboarding/basic")
    pg.locator("text=기본 정보를 알려주세요").last.wait_for(timeout=60000)
    tap("여성"); fill("출생연도", "1998"); fill("키", "162")
    shot(pg, "onboarding-basic"); measure(pg, "onboarding-basic")
    go("다음", "onboarding/style")
    pg.locator("text=퍼스널컬러와 체형").last.wait_for(timeout=60000)
    tap("여름 쿨"); tap("라이트"); tap("웨이브")
    go("다음", "onboarding/traits")
    pg.locator("text=성향을 더해볼까요").last.wait_for(timeout=60000)
    for letter in ["I", "N", "F", "P"]:
        pg.get_by_text(letter, exact=True).click()
    go("추천 받기", "result")
    pg.locator("text=추천 장소 보기").last.wait_for(timeout=60000)
    shot(pg, "result"); measure(pg, "result")
    go("추천 장소 보기", "home")
    pg.get_by_test_id("place-card").locator("visible=true").first.wait_for(timeout=120000)
    pg.wait_for_timeout(2500)
    first_card_top = top_of(pg, pg.get_by_test_id("place-card"))
    cards = pg.get_by_test_id("place-card").locator("visible=true")
    shot(pg, "home", full=True)
    measure(pg, "home", {"firstCardTop": first_card_top, "cards": cards.count(),
                         "firstCardText": cards.first.inner_text()[:200],
                         "h1Top": top_of(pg, pg.get_by_role("heading", level=1))})

    # 3. 장소 상세 — 사진 있는 첫 카드
    photo_cards = pg.locator('[data-testid="place-card"]:has(img)')
    target = photo_cards.first if photo_cards.count() else cards.first
    place_name = target.get_by_test_id("place-name").inner_text()
    target.click()
    pg.wait_for_url(re.compile("/place/"), timeout=60000)
    pg.get_by_role("heading", level=1).locator("visible=true").first.wait_for(timeout=60000)
    pg.wait_for_timeout(3000)
    shot(pg, "place", full=True)
    measure(pg, "place", {"placeName": place_name,
        "nameTop": top_of(pg, pg.get_by_role("heading", level=1)),
        "saveTop": top_of(pg, pg.get_by_role("button", name=re.compile("^저장"))),
        "mapTop": top_of(pg, pg.get_by_role("button", name="네이버 지도", exact=True)),
        "shareTop": top_of(pg, pg.get_by_role("button", name="이 장소 공유하기", exact=True)),
        "creditTop": top_of(pg, pg.get_by_test_id("photo-credit"))})
    # 저장해 두기 (저장 화면용)
    save = pg.get_by_role("button", name=re.compile("^저장 ♡")).locator("visible=true")
    if save.count():
        save.first.scroll_into_view_if_needed(); save.first.click(); pg.wait_for_timeout(1500)

    # 4. 저장 / 설정
    pg.goto(f"{BASE}/saved", wait_until="domcontentloaded")
    pg.get_by_role("heading", level=1).locator("visible=true").first.wait_for(timeout=60000)
    pg.wait_for_timeout(2500)
    shot(pg, "saved"); measure(pg, "saved")
    pg.goto(f"{BASE}/settings", wait_until="domcontentloaded")
    pg.get_by_role("heading", level=1).locator("visible=true").first.wait_for(timeout=60000)
    pg.wait_for_timeout(2500)
    shot(pg, "settings", full=True); measure(pg, "settings")

    (OUT / "measurements.json").write_text(json.dumps(measurements, ensure_ascii=False, indent=1), encoding="utf-8")
    print("done")
    b.close()
