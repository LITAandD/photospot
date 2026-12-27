"""Local-only public browse regression. Fresh profiles; analytics remain off."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import sync_playwright, expect

parser = argparse.ArgumentParser()
parser.add_argument('--url', default='http://localhost:8081')
args = parser.parse_args()
assert urlparse(args.url).hostname in {'localhost', '127.0.0.1'}, 'Never run onboarding tests against production'
base = args.url.rstrip('/')

def area_page(route):
    """Made-up answers for one area (14 photographed places), so paging does not depend on the catalog snapshot in use."""
    offset = int(parse_qs(urlparse(route.request.url).query).get('offset', ['0'])[0])
    route.fulfill(headers={'Access-Control-Allow-Origin': '*'}, json={
        'browse_origin': {'city': 'seoul', 'label': '서울 홍대·연남', 'lat': 37.5587, 'lng': 126.9245}, 'photo_total': 14,
        'items': [{'place_id': f'00000000-0000-0000-0000-{n:012d}', 'place_name': f'검사용 장소 {n}', 'distance_m': n * 100, 'hours': None, 'public_facts': [],
                   'cover_photo': {'url': base + '/icon-192.png', 'attribution': 'test', 'license': 'CC0', 'license_url': None, 'source_url': None,
                                   'original_url': None, 'keep_aspect_ratio': False, 'width': 192}} for n in range(offset + 1, min(offset + 12, 14) + 1)]})


shots = Path('artifacts/public-browse')
shots.mkdir(parents=True, exist_ok=True)
future = (datetime.now(timezone(timedelta(hours=9))) + timedelta(days=7)).date().isoformat()

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for name, viewport in [('mobile', {'width': 390, 'height': 844}), ('desktop', {'width': 1280, 'height': 900})]:
        context = browser.new_context(viewport=viewport, is_mobile=name == 'mobile', has_touch=name == 'mobile')
        page = context.new_page()
        events, errors = [], []
        page.on('request', lambda r: events.append(r.url) if r.url.endswith('/preview/events') else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        context.grant_permissions(['clipboard-read', 'clipboard-write'])
        context.add_init_script("Object.defineProperty(navigator, 'share', {value: undefined, configurable:true})")
        visible = lambda locator: locator.locator('visible=true').last
        button = lambda label: visible(page.get_by_role('button', name=label, exact=True))
        def cards():
            return page.get_by_test_id('place-card').locator('visible=true')
        def choose_city(label):
            # RN Web exposes a button with aria-pressed (AX may announce it as checkbox).
            visible(page.get_by_text(label, exact=True)).click()
        def wait_cards():
            cards().first.wait_for(timeout=60000)
        page.goto(base + '/?traffic=test', wait_until='domcontentloaded')
        browse_button = button('도시별 장소 먼저 둘러보기')
        browse_button.wait_for(timeout=60000)
        bounds = browse_button.bounding_box()
        assert bounds and 0 <= bounds['y'] and bounds['y'] + bounds['height'] <= viewport['height']
        start_bounds = button('시작하기').bounding_box()
        assert start_bounds and start_bounds['y'] + start_bounds['height'] <= viewport['height']
        expect(visible(page.get_by_role('heading', level=1))).to_be_visible()
        browse_button.click()
        expect(visible(page.get_by_text('먼저 둘러볼 도시를 선택해 주세요.', exact=True))).to_be_visible(timeout=60000)
        expect(cards()).to_have_count(0)
        choose_city('서울')
        expect(page).to_have_title('서울 종로·북촌 둘러보기 · 포토스팟')
        wait_cards()
        for forbidden in ['recommendation-reason', 'recommendation-evidence']:
            expect(cards().get_by_test_id(forbidden)).to_have_count(0)
        assert not any(word in cards().first.inner_text() for word in ['산정 전', '평가 전'])
        assert '서울 종로·북촌 기준' in cards().first.inner_text()
        # A date chosen from the actual calendar persists in route and public detail.
        button('촬영일 달력 열기').click()
        year, month = map(int, future[:7].split('-'))
        y, m = map(int, re.findall(r'\d+', visible(page.get_by_test_id('calendar-month')).inner_text()))
        for _ in range((year - y) * 12 + month - m):
            button('다음 달').click()
        visible(page.get_by_test_id('calendar-day-' + future)).click()
        wait_cards()
        assert parse_qs(urlparse(page.url).query)['date'] == [future]
        first_name = cards().first.get_by_test_id('place-name').inner_text()
        cards().first.click()
        button('둘러보기 목록으로 돌아가기').wait_for()
        button('이 조건으로 맞춤 추천 설정').wait_for(timeout=60000)
        detail_url = page.url
        assert '/browse/' in detail_url and 'city=seoul' in detail_url and future in detail_url
        expect(visible(page.get_by_text(first_name, exact=True))).to_be_visible()
        button('이 장소 공유하기').click()
        expect(visible(page.get_by_text(re.compile('링크와 내용을 복사했어요')))).to_be_visible()
        shared = urlparse(page.evaluate('navigator.clipboard.readText()').strip().splitlines()[-1])
        assert shared.path == urlparse(detail_url).path
        assert parse_qs(shared.query) == {'city': ['seoul'], 'date': [future], 'utm_source': ['share']}
        fresh = browser.new_context(viewport=viewport)
        shared_page = fresh.new_page()
        shared_page.goto(f'{base}{shared.path}?{shared.query}')
        expect(shared_page.get_by_role('heading', level=1, name=first_name)).to_be_visible(timeout=60000)
        expect(shared_page).to_have_title(re.compile('^' + re.escape(first_name) + ' · 서울 종로·북촌 · 포토스팟$'))
        expect(shared_page.get_by_text(re.compile(re.escape(future.replace('-', '.')) + r' \(.\) · 서울 종로·북촌'))).to_be_visible()
        expect(shared_page.get_by_role('heading', level=2, name='촬영일 기준 방문 정보')).to_be_visible()
        fresh.close()
        if visible(page.get_by_test_id('photo-credit')).count():
            expect(visible(page.get_by_test_id('photo-credit'))).to_be_visible()
        page.reload()
        button('이 조건으로 맞춤 추천 설정').wait_for(timeout=60000)
        page.screenshot(path=str(shots / f'{name}-detail.png'), full_page=True)
        button('둘러보기 목록으로 돌아가기').click()
        wait_cards()
        assert future in page.url and 'city=seoul' in page.url
        cards().first.click()
        button('이 조건으로 맞춤 추천 설정').click()
        button('추천 시작하기').wait_for()
        expect(button('추천 시작하기')).to_be_disabled()
        button('설정 중단하고 보던 장소로 돌아가기').click()
        button('이 조건으로 맞춤 추천 설정').wait_for(timeout=60000)
        assert future in page.url and '/browse/' in page.url
        # Local mock consent flow only: no external terms/account creation.
        button('이 조건으로 맞춤 추천 설정').click()
        visible(page.get_by_role('checkbox', name='모두 동의', exact=True)).click()
        button('추천 시작하기').click()
        button('다음').click()
        button('다음').click()
        button('추천 받기').click()
        button('보던 장소 다시 보기').wait_for(timeout=60000)
        assert '/home?' in page.url and f'date={future}' in page.url and 'city=seoul' in page.url
        expect(visible(page.get_by_text('서울 종로·북촌', exact=True))).to_be_visible()
        button('보던 장소 다시 보기').click()
        button('둘러보기 목록으로 돌아가기').wait_for()
        button('둘러보기 목록으로 돌아가기').click()
        wait_cards()
        # City change must reset the list; CI fixture may have no Busan records.
        choose_city('부산')
        page.wait_for_url(re.compile(r'city=busan'))
        expect(visible(page.get_by_role('progressbar'))).to_have_count(0, timeout=60000)
        if cards().count():
            assert '부산 해운대·미포 기준' in cards().first.inner_text()
        else:
            expect(visible(page.get_by_text('선택한 기준점 주변 5km에 공개할 장소 정보가 아직 없어요.', exact=True))).to_be_visible()
        choose_city('서울')
        expect(page).to_have_title('서울 종로·북촌 둘러보기 · 포토스팟')
        wait_cards()
        page.screenshot(path=str(shots / f'{name}-cards.png'), full_page=True)
        # 2026-12-27 areas and paging, by keyboard. Chips keep focus while the list changes; new cards receive it after '더 보기'.
        page.route(re.compile(r'/preview/browse\?.*area=seoul-hongdae'), area_page)
        areas = visible(page.get_by_test_id('browse-areas'))
        expect(areas.get_by_role('button')).to_have_count(7)
        first_area = areas.get_by_role('button', name='종로·북촌', exact=True)
        expect(first_area).to_have_attribute('aria-pressed', 'true')
        first_area.focus()
        page.keyboard.press('Tab')
        page.keyboard.press('Tab')
        chosen = areas.get_by_role('button', name='홍대·연남', exact=True)
        expect(chosen).to_be_focused()
        page.keyboard.press('Enter')
        page.wait_for_url(re.compile('area=seoul-hongdae'))
        expect(cards()).to_have_count(12)
        expect(chosen).to_be_focused()
        expect(chosen).to_have_attribute('aria-pressed', 'true')
        expect(page).to_have_title('서울 홍대·연남 둘러보기 · 포토스팟')
        more = visible(page.get_by_test_id('browse-more'))
        expect(more.get_by_role('status')).to_have_text('사진이 준비된 14곳 중 12곳을 보고 있어요.')
        more.get_by_role('button', name='2곳 더 보기', exact=True).focus()
        # A failed page keeps the list and focus, and holding Enter asks only once.
        asked = []
        page.route(re.compile(r'/preview/browse\?.*offset=12'), lambda route: (asked.append(1), route.fulfill(status=503, headers={'Access-Control-Allow-Origin': '*'}, json={})))
        for _ in range(8):
            page.keyboard.down('Enter')
            page.wait_for_timeout(33)
        page.keyboard.up('Enter')
        expect(more.get_by_text('장소를 불러오지 못했어요', exact=False)).to_be_visible()
        expect(more.get_by_role('button', name='2곳 더 보기', exact=True)).to_be_focused()
        assert len(asked) == 1, asked
        page.unroute(re.compile(r'/preview/browse\?.*offset=12'))
        # Holding Enter loads once and must not go on to open the card that receives focus.
        page.keyboard.down('Enter')
        expect(cards()).to_have_count(14)
        expect(cards().nth(12)).to_be_focused()
        for _ in range(8):
            page.keyboard.down('Enter')
            page.wait_for_timeout(33)
        page.keyboard.up('Enter')
        page.wait_for_timeout(300)
        assert '/browse?' in page.url, page.url
        expect(cards().nth(12)).to_be_focused()
        expect(more.get_by_role('status')).to_have_text('사진이 준비된 14곳을 모두 봤어요.')
        expect(more.get_by_role('button')).to_have_count(0)
        # The last area chip starts outside the row on a phone; an address that carries it brings the chip into view.
        page.goto(f'{base}/browse?city=seoul&date={future}&area=seoul-gangnam')
        last = visible(page.get_by_test_id('browse-areas')).get_by_role('button', name='강남·코엑스', exact=True)
        expect(last).to_have_attribute('aria-pressed', 'true', timeout=60000)
        expect(last).to_be_in_viewport(ratio=.98)  # sub-pixel edges
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'Horizontal overflow'
        choose_city('제주')
        page.wait_for_url(re.compile('city=jeju'))
        assert 'area=' not in page.url
        expect(page.get_by_test_id('browse-areas').locator('visible=true')).to_have_count(0)
        # Missing detail is recoverable via the list, not an endless retry.
        page.goto(base + '/browse/00000000-0000-0000-0000-000000000000?city=seoul&date=' + future)
        expect(visible(page.get_by_text('이 장소를 찾을 수 없어요.', exact=True))).to_be_visible(timeout=60000)
        expect(button('다시 시도')).to_have_count(0)
        assert not events, 'Default-off analytics must not send any event'
        assert not errors, errors
        print(f'PASS {name}: public cards/detail, calendar, city, reload/back, cancel/finish customization, area chips and paging by keyboard, missing place, analytics off', flush=True)
        context.close()
    browser.close()
