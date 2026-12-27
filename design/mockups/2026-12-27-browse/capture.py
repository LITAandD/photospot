"""운영 사이트의 공개 화면(둘러보기·둘러보기 상세)을 읽기만 해서 '지금'을 찍고, 같은 화면에 mock-options.js 로 바꿀 부분을 얹어 '후'를 찍는다.

사용: python capture.py <2배 해상도 그림을 둘 폴더>      (Playwright 가 깔린 파이썬. 저장소 .venv 로 충분)
- 읽기만 한다: GET 이 아닌 요청은 모두 막고, 동의·입력은 하지 않는다. 주소에 traffic=test 를 붙인다.
- 다른 구역·'더 보기' 목록은 운영 서버가 아직 주지 않으므로, 저장소 코드로 미리 계산한 data/*.json 을 목록 응답 자리에 넣는다(census.py 참고).
- 상세의 주소·소개·이용시간 값은 화면에 얹는 시안 값이다. 어느 값이 예시이고 어느 값이 저장소에 있는 실제 값인지는 README 에 적었다.
결과: <폴더>/*.png (첫 화면 = -first, 끝까지 = -full), measurements.json
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
BIG = pathlib.Path(sys.argv[1]); BIG.mkdir(parents=True, exist_ok=True)
BASE, DAY = 'https://photospot.litaandd.com', '2026-12-27'
DATA = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in (HERE / 'data').glob('*.json')}
SEOUL_AREAS = ['종로·북촌', '성수·서울숲', '홍대·연남', '여의도·한강', '잠실·석촌호수', '남산·이태원', '강남·코엑스']   # app/src/recommendation-regions.ts 의 서울 구역 그대로
PHOTO = {'seoul-jongno': 112, 'seoul-hongdae': 66, 'busan-haeundae': 21}                                            # census.json: 구역 5km 안 사진 있는 곳


def listing(key, count, label=None):
    data = DATA[key]
    return {'items': data['items'][:count], 'browse_origin': data['browse_origin']}


KTO = '한국관광공사 · 2026-12-27 확인'
NOTE = '등록된 안내예요. 임시 휴관이나 요금 변경이 있을 수 있어요.'
FOLK_ROWS = [['이용시간', '09:00~18:00 (11~2월은 17:00까지)'], ['쉬는 날', '1월 1일, 설날·추석 당일'], ['요금', '무료']]          # 시안용 예시 값
FOLK_INTRO = '한국인의 생활문화를 조사·연구하고 전시하는 국립 박물관이다.'                                                  # 시안용 예시 값
EMPTY = ['이용시간·쉬는 날·요금은 아직 확인된 정보가 없어요.', '방문 전에 지도나 공식 안내를 확인해 주세요.']
FOLK, SEONGYO, TEA = 'e3d89b0b-eac1-5664-80f6-b753789fdb92', '65e887fa-446a-5312-abd8-f925e14a149c', 'b81ee458-0b02-53c1-a1a3-d40d7a3a3259'

# 이름: (종류, 도시, 목록 응답 또는 장소 id, 상세 응답에 덮어쓸 값, 얹을 것[(함수, 인자)], 찍을 폭)
SCENES = {
    'list-before': ('list', 'seoul', None, None, [], (390, 1280)),
    'list-ga': ('list', 'seoul', ('seoul-hongdae', 12), None, [('areas', 'auto')], (390, 1280)),
    'list-ga-wrap': ('list', 'seoul', ('seoul-hongdae', 12), None, [('areas', 'wrap')], (390,)),
    'list-na': ('list', 'seoul', ('seoul-jongno', 12), None, [('more', 'seoul-jongno', 12)], (390, 1280)),
    'list-na-24': ('list', 'seoul', ('seoul-jongno', 24), None, [('more', 'seoul-jongno', 24)], (390,)),
    'list-na-end': ('list', 'busan', ('busan-haeundae', 21), None, [('more', 'busan-haeundae', 21)], (390,)),
    'list-gana': ('list', 'seoul', ('seoul-hongdae', 12), None, [('areas', 'auto'), ('more', 'seoul-hongdae', 12)], (390, 1280)),
    'detail-before-folk': ('detail', 'seoul', FOLK, None, [], (390, 1280)),
    'detail-full-folk': ('detail', 'seoul', FOLK, {'address': '서울 종로구 삼청로 37'}, [('visitRows', FOLK_ROWS, KTO, NOTE), ('intro', FOLK_INTRO, KTO, 'card', '소개 더 보기 ＋')], (390, 1280)),
    'detail-alt-folk': ('detail', 'seoul', FOLK, {'address': '서울 종로구 삼청로 37'}, [('visitRows', FOLK_ROWS, KTO, NOTE), ('intro', FOLK_INTRO, KTO, 'top', None)], (390,)),
    'detail-before-seongyo': ('detail', 'gangneung', SEONGYO, None, [], (390,)),
    'detail-partial-seongyo': ('detail', 'gangneung', SEONGYO, None, [('visitEmpty', *EMPTY), ('intro', '한국 전통가옥을 대표하는 선교장은 99칸의 전형적인 사대부가 상류 주택이다.', '국가유산진흥원 · 2026-11-13 확인', 'card', None)], (390,)),
    'detail-before-tea': ('detail', 'seoul', TEA, None, [], (390,)),
    'detail-empty-tea': ('detail', 'seoul', TEA, None, [('visitEmpty', *EMPTY)], (390, 1280)),
}
GROW = """() => { let best = null; for (const e of document.querySelectorAll('*')) { const s = getComputedStyle(e);
  if ((s.overflowY === 'auto' || s.overflowY === 'scroll') && e.scrollHeight > e.clientHeight + 4 && (!best || e.scrollHeight > best.scrollHeight)) best = e; }
  return best ? best.scrollHeight - best.clientHeight : 0; }"""
IMAGES = "() => [...document.querySelectorAll('[role=main] img')].map(i => [i.currentSrc || i.src, i.complete && i.naturalWidth > 0])"
state = {'list': None, 'patch': None, 'detail': {}}
MOCK = (HERE / 'mock-options.js').read_text(encoding='utf-8')


def answer(route):
    request = route.request
    if request.method != 'GET':
        return route.abort()                                  # 읽기만: 통계·좋아요 등 쓰는 요청은 보내지 않는다
    url = request.url
    if '/preview/browse?' in url and state['list']:
        return route.fulfill(json=state['list'], headers={'cache-control': 'no-store'})
    if '/preview/browse/' in url:
        response = route.fetch(); data = response.json()
        state['detail'] = {k: data.get(k) for k in ('name', 'address', 'hours', 'facts')} | {'photo': {k: (data.get('cover_photo') or {}).get(k) for k in ('attribution', 'license', 'width', 'height')}}
        return route.fulfill(response=response, json={**data, **(state['patch'] or {})})
    return route.fallback()


def settle(page, kind):
    page.wait_for_selector('[data-testid=place-card]' if kind == 'list' else '[data-testid=visit-check-toggle]', timeout=60000)
    page.wait_for_function("() => [...document.fonts].filter(f => f.family.includes('IBMPlexSansKR') && f.status === 'loaded').length >= 3", timeout=30000)
    for _ in range(40):                                       # 사진이 다 뜰 때까지 (느린 사진 서버 대비 최대 20초)
        images = page.evaluate(IMAGES)
        if images and all(ok for _, ok in images):
            break
        page.wait_for_timeout(500)
    return [src for src, ok in page.evaluate(IMAGES) if not ok]


def apply(page, kind, steps, width):
    for step in steps:
        if step[0] == 'areas':
            mode = ('scroll' if width < 600 else 'wrap') if step[1] == 'auto' else step[1]
            page.evaluate('([n, s, m]) => browseMock.areas(n, s, m)', [SEOUL_AREAS, 2, mode])
        elif step[0] == 'more':
            total, shown = PHOTO[step[1]], step[2]
            page.evaluate('t => browseMock.count(t)', f' · {total}곳 중 {shown}곳' if shown < total else f' · {total}곳')
            left = min(12, total - shown)
            page.evaluate('([n, b]) => browseMock.more(n, b)', [f'사진이 준비된 {total}곳 중 {shown}곳을 보고 있어요.', f'{left}곳 더 보기'] if left > 0 else [f'사진이 준비된 {total}곳을 모두 봤어요.', None])
        else:
            page.evaluate(f'a => detailMock.{step[0]}(...a)', list(step[1:]))


result = {'date': DAY, 'base': BASE, 'screens': {}}
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    context = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, locale='ko-KR', service_workers='block')
    page = context.new_page(); page.route('**/*', answer)
    for name, (kind, city, source, patch, steps, widths) in SCENES.items():
        for width in widths:
            height = 844 if width == 390 else 900
            state['list'], state['patch'] = (listing(*source) if kind == 'list' and source else None), patch
            page.set_viewport_size({'width': width, 'height': height})
            page.goto(f'{BASE}/browse?city={city}&date={DAY}&traffic=test' if kind == 'list' else f'{BASE}/browse/{source}?city={city}&date={DAY}&traffic=test', wait_until='networkidle', timeout=90000)
            settle(page, kind)
            page.evaluate(MOCK)                               # 사이트가 바깥 스크립트 태그를 막으므로(CSP) 브라우저 도구로 직접 실행한다
            apply(page, kind, steps, width)
            page.wait_for_timeout(300)
            measured = page.evaluate('browseMock.measure()' if kind == 'list' else 'detailMock.measure()')
            page.screenshot(path=str(BIG / f'{name}-{width}-first.png'))
            page.set_viewport_size({'width': width, 'height': height + page.evaluate(GROW)})
            missing = settle(page, kind)
            page.wait_for_timeout(600)
            full = page.evaluate('browseMock.measure()' if kind == 'list' else 'detailMock.measure()')
            page.screenshot(path=str(BIG / f'{name}-{width}-full.png'))
            result['screens'][f'{name}-{width}'] = {'first': measured, 'full': full, 'missingPhotos': missing, **({'place': state['detail']} if kind == 'detail' else {'origin': (state['list'] or {}).get('browse_origin', {}).get('label', '서울 종로·북촌')})}
            print(name, width, 'missing photos', len(missing), json.dumps({k: v for k, v in measured.items() if k in ('firstName', 'firstNameInFirstScreen', 'areas', 'visitCheck', 'visitCheckInFirstScreen', 'rows', 'rowsInFirstScreen', 'intro', 'limit', 'cards')}, ensure_ascii=False))
    browser.close()
(HERE / 'measurements.json').write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
