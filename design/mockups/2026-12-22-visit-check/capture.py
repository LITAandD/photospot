"""실제 둘러보기 상세 화면을 띄운 채 '지금'과 안 A·B·C를 캡처하고 위치를 잰다.

먼저: npm --prefix app run demo -- --port 8081   (혼잡도 켠 경우는 EXPO_PUBLIC_CROWD_PILOT=1 을 붙여 다시 띄운다)
사용: python capture.py <off|on> <사진 폴더> <글꼴 폴더> <2배 해상도 그림을 둘 폴더> [survey.json]
- 사진: 사진 서버가 자동 브라우저에 429(요청 많음)를 주어, 실제 사진을 한 번씩만 내려받아 화면이 요청할 때 그 파일로 답한다.
- 글꼴: 이 환경은 Google Fonts 가 막혀, 같은 IBM Plex Sans KR 을 app/node_modules/@expo-google-fonts 에서 읽어 답한다.
- survey.json: 네 도시 둘러보기 목록의 장소 상세 응답. 주면 사진과 같은 가로세로 비율의 빈 그림으로 모든 장소의 위치를 잰다.
결과: *-390.png 등, measurements.json
"""
import io
import json
import pathlib
import sys
from datetime import datetime, timedelta, timezone

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
MODE, PHOTOS, FONTS, BIG = sys.argv[1], *map(pathlib.Path, sys.argv[2:5])
SURVEY = json.loads(pathlib.Path(sys.argv[5]).read_text()) if len(sys.argv) > 5 else []
BIG.mkdir(parents=True, exist_ok=True)
URL = 'http://localhost:8081'
KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
DAY = NOW.date().isoformat()
PLACES = {  # 이름: (도시, id, 사진 모양)
    'deoksugung': ('seoul', '7f590a31-602f-5277-8534-ea1f7d86bc7c', '가로 4:3'),
    'gyeongbok': ('seoul', '3e425403-dffd-54ed-8d4c-eecb2223c763', '가로 3:2 + 어디에서 찍을까요 카드'),
    'kumho': ('seoul', '073f4987-94b1-50f4-8481-a39178d8cccf', '세로 3:4'),
    'coffee346': ('gangneung', 'a528fbd9-24c7-571e-8c9a-3da60a6120a0', '공공누리 3유형 가로 3:2'),
    'byeoldo': ('jeju', '04ef1ba5-69cd-5e8f-9500-21749c008899', '공공누리 3유형 가로 3:2'),
}
FIXTURE = '경복궁(운영시간·관람료 있음, 검사용 응답)'
OPTIONS = ['before', 'A', 'B', 'C']
FONT_CSS = '\n'.join(f"@font-face {{ font-family: 'IBM Plex Sans KR'; font-style: normal; font-weight: {w}; font-display: swap; src: url(https://fonts.gstatic.com/local/{f}.ttf) format('truetype'); }}"
                     for w, f in [(400, '400Regular'), (500, '500Medium'), (600, '600SemiBold')])
CORS = {'Access-Control-Allow-Origin': '*'}
current = {'photo': None}


def answer(route):
    url = route.request.url
    if url.startswith('http://localhost'):
        return route.fallback()
    if 'fonts.googleapis.com' in url:
        return route.fulfill(content_type='text/css', body=FONT_CSS, headers=CORS)
    if 'fonts.gstatic.com/local/' in url:
        return route.fulfill(content_type='font/ttf', body=(FONTS / url.rsplit('/', 1)[1]).read_bytes(), headers=CORS)
    if route.request.resource_type == 'image' and current['photo']:
        return route.fulfill(content_type='image/jpeg', body=current['photo'], headers=CORS)
    return route.abort()


def blank(width, height):
    out = io.BytesIO()
    Image.new('RGB', (width, height), (200, 200, 200)).save(out, 'JPEG', quality=30)
    return out.getvalue()


def crowd(page, place_id):
    page.unroute('**/crowding/**')
    obs = {'area_name': '광화문·덕수궁', 'level': '약간 붐빔', 'observed_at': f'{DAY}T13:31:00+09:00', 'expires_at': (NOW + timedelta(hours=6)).isoformat()}
    page.route(f'**/crowding/places/{place_id}', lambda r: r.fulfill(json={'area': 'POI009', 'forecast': False}, headers=CORS))
    page.route('**/crowding/areas/POI009', lambda r: r.fulfill(json=obs, headers=CORS))


def open_place(page, city, place_id):
    if MODE == 'on':
        crowd(page, place_id)
    page.goto(f'{URL}/browse/{place_id}?city={city}&date={DAY}&traffic=test')
    page.get_by_role('button', name='상세 방문 안내').wait_for(timeout=60000)
    page.wait_for_function("() => { const i = document.querySelector('[data-testid=place-photo-image]'); return i && i.complete && i.naturalWidth > 0; }", timeout=20000)
    if MODE == 'on':
        page.get_by_test_id('crowding-toggle').wait_for(timeout=20000)
    page.wait_for_function("() => [...document.fonts].filter(f => f.family.includes('IBMPlexSansKR') && f.status === 'loaded').length >= 2", timeout=20000)
    page.wait_for_timeout(400)
    page.add_script_tag(path=str(HERE / 'mock-options.js'))


def show(page, option):
    page.evaluate("o => o === 'before' ? visitMock.undo() : visitMock.apply(o)", option)
    page.wait_for_timeout(120)
    return page.evaluate('visitMock.measure()')


result_file = HERE / 'measurements.json'
data = json.loads(result_file.read_text()) if result_file.exists() else {}
data[MODE] = {'date': DAY, 'screens': {}}
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width, height, scale in [(390, 844, 2), (320, 640, 2), (1280, 900, 1)]:
        page = browser.new_context(viewport={'width': width, 'height': height}, device_scale_factor=scale, service_workers='block').new_page()
        page.route('**/*', answer)
        for key, (city, place_id, shape) in PLACES.items():
            current['photo'] = (PHOTOS / f'{key}.jpg').read_bytes()
            open_place(page, city, place_id)
            if MODE == 'on':
                page.evaluate('visitMock.sourceLine()')
            for option in OPTIONS:
                m = show(page, option)
                data[MODE]['screens'][f'{key}-{option}-{width}'] = {'shape': shape, **m}
                page.screenshot(path=str(BIG / f'{MODE}-{key}-{option}-{width}.png'))
                print(MODE, key, option, width, 'visit', m['visit']['top'], m['visit']['bottom'], 'limit', m['limit'], m['visitInFirstScreen'], 'photo', m['photo']['top'], m['photo']['bottom'], m['photo']['w'], 'hours', m['hoursInFirstScreen'], 'fee', m['feeInFirstScreen'], 'crowd', m['crowd'] and m['crowd']['top'])
        page.context.close()
    if SURVEY:
        data[MODE]['survey'] = {}
        for width, height in [(390, 844), (360, 740), (320, 640)]:
            page = browser.new_context(viewport={'width': width, 'height': height}, service_workers='block').new_page()
            page.route('**/*', answer)
            fixture = json.loads((HERE / '../../../app/e2e/fixtures/public-detail.json').read_text())
            for place in [*SURVEY, {**fixture, 'name': FIXTURE, 'city': 'seoul', 'fixture': fixture}]:
                page.unroute('**/preview/browse/**')
                if place.get('fixture'):          # 운영시간·관람료가 채워진 경우 (앱 검사가 쓰는 고정 응답)
                    page.route('**/preview/browse/**', lambda r: r.fulfill(json=fixture, headers=CORS))
                p = place['cover_photo']
                if not p or not p.get('width'):
                    continue
                current['photo'] = blank(*[max(1, round(v * 500 / p['width'])) for v in (p['width'], p['height'])])
                try:
                    open_place(page, place['city'], place['place_id'])
                except Exception as error:
                    print('건너뜀', place['name'], str(error)[:80]); continue
                data[MODE]['survey'][f"{place['name']}|{width}"] = {'ratio': round(p['height'] / p['width'], 3), 'license': p.get('license'), **{
                    o: {k: v for k, v in show(page, o).items() if k in ('visit', 'limit', 'visitInFirstScreen', 'hoursInFirstScreen', 'feeInFirstScreen', 'photoShare', 'photo', 'name', 'background')} for o in OPTIONS}}
            page.context.close()
    browser.close()
result_file.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
