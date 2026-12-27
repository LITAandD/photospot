"""구현 전(운영 사이트, 읽기만)과 후(이 브랜치를 배포와 같은 방식으로 띄운 서버)를 같은 폭·같은 장면으로 찍어 나란히 붙인다.

사용: python capture.py <후 서버 주소> <낱장을 둘 폴더>
- GET 이 아닌 요청은 모두 막고, 동의·입력은 하지 않는다. 주소에 traffic=test 를 붙인다.
- 화면 값은 고치지 않는다(시안의 예시 값 없음). 결과: compare-<장면>.png, measurements.json
"""
import json
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
AFTER, BIG = sys.argv[1].rstrip('/'), pathlib.Path(sys.argv[2])
BIG.mkdir(parents=True, exist_ok=True)
BEFORE, DAY = 'https://photospot.litaandd.com', '2026-12-27'
SIZES = {320: 568, 360: 740, 390: 844, 1280: 900}
LIST = f'/browse?city=seoul&date={DAY}&traffic=test'
FULL, NONE = '3e425403-dffd-54ed-8d4c-eecb2223c763', 'b81ee458-0b02-53c1-a1a3-d40d7a3a3259'
SEONGYO = '65e887fa-446a-5312-abd8-f925e14a149c'
SCENES = {  # 이름: (제목, 전 주소, 후 주소, 후에서 할 일)
    'list': ('목록', LIST, LIST, None),
    'area': ('구역 고른 상태(홍대·연남)', None, LIST, 'area'),
    'more': ('더 보기 누른 뒤', LIST, LIST, 'more'),
    'detail-info': ('정보 있는 상세(경복궁)', f'/browse/{FULL}?city=seoul&date={DAY}&traffic=test', f'/browse/{FULL}?city=seoul&date={DAY}&traffic=test', None),
    'detail-none': ('정보 없는 상세', f'/browse/{NONE}?city=seoul&date={DAY}&traffic=test', f'/browse/{NONE}?city=seoul&date={DAY}&traffic=test', None),
    'detail-intro': ('소개만 있는 상세(강릉선교장)', f'/browse/{SEONGYO}?city=gangneung&date={DAY}&traffic=test', f'/browse/{SEONGYO}?city=gangneung&date={DAY}&traffic=test', None),
}
GROW = """() => { let best = null; for (const e of document.querySelectorAll('*')) { const s = getComputedStyle(e);
  if ((s.overflowY === 'auto' || s.overflowY === 'scroll') && e.scrollHeight > e.clientHeight + 4 && (!best || e.scrollHeight > best.scrollHeight)) best = e; }
  return best ? best.scrollHeight - best.clientHeight : 0; }"""
MEASURE = """() => { const main = [...document.querySelectorAll('[role=main]')].at(-1) ?? document.body, seen = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  const texts = [...main.querySelectorAll('*')].filter(e => seen(e) && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()));
  const targets = [...main.querySelectorAll('button,a,[role=button],[role=link]')].filter(seen).map(e => [(e.getAttribute('aria-label') || e.innerText).trim().slice(0, 30), Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().height)]);
  return { overflow: document.documentElement.scrollWidth - innerWidth, min_font: Math.min(...texts.map(e => parseFloat(getComputedStyle(e).fontSize))), small_targets: targets.filter(t => t[1] < 44 || t[2] < 44), cards: main.querySelectorAll('[data-testid=place-card]').length }; }"""


def settle(page):
    page.wait_for_function("() => [...document.fonts].some(f => f.family.includes('IBMPlexSansKR') && f.status === 'loaded')", timeout=30000)
    for _ in range(40):
        images = page.evaluate("() => [...document.querySelectorAll('img')].filter(i => i.getClientRects().length).map(i => i.complete && i.naturalWidth > 0)")
        if images and all(images):
            break
        page.wait_for_timeout(500)
    page.wait_for_timeout(900)


def shoot(browser, side, name, width):
    title, before, after, action = SCENES[name]
    url = (BEFORE + before) if side == 'before' else (AFTER + after)
    context = browser.new_context(viewport={'width': width, 'height': SIZES[width]}, locale='ko-KR', is_mobile=width < 600, has_touch=width < 600)
    page = context.new_page(); errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/*', lambda route: route.fallback() if route.request.method == 'GET' else route.abort())
    page.goto(url)
    page.get_by_test_id('place-card' if '/browse?' in url else 'public-visit-info').first.wait_for(timeout=60000)
    if side == 'after' and action == 'area':
        page.get_by_test_id('browse-areas').get_by_role('button', name='홍대·연남').click()
        page.wait_for_url('**area=seoul-hongdae**'); page.get_by_role('heading', name='서울 홍대·연남').wait_for(); page.get_by_test_id('place-card').first.wait_for()
    if side == 'after' and action == 'more':
        page.get_by_test_id('browse-more').get_by_role('button').click()
        page.wait_for_function("document.querySelectorAll('[data-testid=place-card]').length === 24")
    settle(page)
    page.screenshot(path=str(BIG / f'{side}-{name}-{width}-first.png'))
    measured = page.evaluate(MEASURE) | {'page_errors': errors}
    page.set_viewport_size({'width': width, 'height': SIZES[width] + page.evaluate(GROW)})   # 안쪽 스크롤 영역까지 펼친다
    settle(page)
    page.screenshot(path=str(BIG / f'{side}-{name}-{width}-full.png'))
    context.close()
    return measured


def sheet(name, widths, part, out, scale=1.0, crop=None):
    font = ImageFont.truetype('C:/Windows/Fonts/malgunbd.ttf', 22)
    cells = []
    for width in widths:
        for side, label in (('before', '전'), ('after', '후')):
            file = BIG / f'{side}-{name}-{width}-{part}.png'
            if file.exists():
                image = Image.open(file).convert('RGB')
                if crop:
                    image = image.crop((0, max(0, image.height - crop), image.width, image.height)) if crop > 0 else image.crop((0, 0, image.width, min(image.height, -crop)))
                cells.append((f'{label} · {width}px', image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)))
    board = Image.new('RGB', (sum(i.width for _, i in cells) + 24 * (len(cells) + 1), max(i.height for _, i in cells) + 72), '#D9D3CE')
    draw, x = ImageDraw.Draw(board), 24
    for label, image in cells:
        draw.text((x, 14), label, font=font, fill='#222222'); board.paste(image, (x, 48)); x += image.width + 24
    board.quantize(160, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(HERE / out, optimize=True)


if __name__ == '__main__':
    results = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for name, (_, before, _, _) in SCENES.items():
            for width in SIZES:
                for side in ('before', 'after'):
                    if side == 'after' or before:
                        results[f'{side}-{name}-{width}'] = shoot(browser, side, name, width)
        browser.close()
    phones = (320, 360, 390)
    sheet('list', phones, 'first', 'compare-list-phones.png')
    sheet('area', phones, 'first', 'after-area-phones.png')
    sheet('more', phones, 'full', 'compare-more-phones.png', .5, 3400)
    for name in ('detail-info', 'detail-none', 'detail-intro'):
        sheet(name, phones, 'full', f'compare-{name}-phones.png', .75)
        sheet(name, (1280,), 'full', f'compare-{name}-1280.png', .6)
    sheet('list', (1280,), 'first', 'compare-list-1280.png', .75)
    sheet('area', (1280,), 'first', 'after-area-1280.png', .75)
    sheet('more', (1280,), 'full', 'compare-more-1280.png', .5, 2600)
    (HERE / 'measurements.json').write_text(json.dumps(results, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    for key, value in results.items():
        print(key, {**value, 'small_targets': value['small_targets'] if key.startswith('after') else len(value['small_targets'])})
