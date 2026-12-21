"""mock.html의 [data-shot] 요소를 390px 폭, DPR 2로 캡처한다. after-<id>.png"""
import glob, os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

html = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
exe = next(iter(sorted(glob.glob(os.path.expandvars(r"%LOCALAPPDATA%/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell.exe")))), None)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"], executable_path=exe)
    pg = b.new_page(viewport={"width": 1400, "height": 1000}, device_scale_factor=2)
    pg.goto(html.as_uri(), wait_until="load")
    pg.wait_for_timeout(1500)
    # 모든 이미지가 뜰 때까지 기다린다 (최대 25초)
    pg.wait_for_function("() => [...document.images].every(i => i.complete)", timeout=25000)
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(800)
    broken = pg.evaluate("() => [...document.images].filter(i => i.complete && i.naturalWidth === 0).map(i => i.src)")
    if broken: print("broken images:", broken)
    for el in pg.query_selector_all("[data-shot]"):
        name = el.get_attribute("data-shot")
        el.screenshot(path=str(OUT / f"after-{name}.png"))
        print("shot", name, el.bounding_box()["height"])
    b.close()
