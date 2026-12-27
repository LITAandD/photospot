"""UI smoke against the local app and its imported place catalog.

npm --prefix app run demo -- --port 8081
python app/e2e/release_smoke.py --channel chrome
"""
import argparse
import re
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import datetime

# 촬영일 달력은 지난 날짜를 막으므로 고정 날짜 대신 가장 가까운 '일진 화(丙·丁)' 날을 고른다.
# 사주 구간의 기대값(보완 오행 토 우선 → 기차바위 1건, '토 추천')은 일진이 화인 날에 성립한다.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from saju.pillars import day_pillar  # noqa: E402

def kst_today():
    """앱의 today()(app/src/api.ts)와 같은 KST 날짜. CI 러너(UTC)가 KST 자정을 넘긴 뒤 돌면 date.today()와 하루 어긋난다."""
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()

def fire_day():
    today = kst_today()
    for offset in range(1, 15):
        day = today + datetime.timedelta(days=offset)
        if day_pillar(day).stem in (2, 3):
            return day.isoformat()
    raise AssertionError('14일 안에 일진 화인 날이 없음')
sys.stdout.reconfigure(encoding='utf-8')

parser = argparse.ArgumentParser()
parser.add_argument('--url', default='http://localhost:8081')
parser.add_argument('--channel', default=None)
args = parser.parse_args()
shots = Path(__file__).resolve().parents[2] / 'artifacts' / 'screenshots'
shots.mkdir(parents=True, exist_ok=True)

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel=args.channel, headless=True)
    context = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='ko-KR',
                                  geolocation={'latitude': 37.5796, 'longitude': 126.977}, permissions=['geolocation'])
    page = context.new_page()
    page.set_default_timeout(15000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    # React key collisions are console errors, not uncaught page exceptions.
    page.on('console', lambda message: errors.append(message.text)
            if message.type == 'error' and 'Encountered two children with the same key' in message.text else None)
    evaluations = []
    page.on('request', lambda request: evaluations.append(request.post_data_json) if request.url.endswith('/preview/evaluate') else None)
    visible = lambda locator: locator.locator('visible=true').last
    text = lambda label: visible(page.get_by_text(label, exact=True))
    click = lambda label: text(label).click()
    fill = lambda label, value: visible(page.get_by_label(label, exact=True)).fill(value)
    def shoot_date(value):
        visible(page.get_by_role('button', name='촬영일 달력 열기', exact=True)).click()
        year, month, _ = map(int, value.split('-'))
        current_year, current_month = map(int, re.findall(r'\d+', visible(page.get_by_test_id('calendar-month')).inner_text()))
        delta = (year - current_year) * 12 + month - current_month
        for _ in range(abs(delta)):
            visible(page.get_by_role('button', name='다음 달' if delta > 0 else '이전 달', exact=True)).click()
        visible(page.get_by_test_id('calendar-day-' + value)).click()
    def shot(name):
        page.screenshot(path=str(shots / f'{name}.png'), full_page=True)
        print(f'PASS {name}', flush=True)
    try:
        page.goto(args.url, wait_until='domcontentloaded', timeout=60000)
        text('시작하기').wait_for(timeout=60000)
        shot('01_welcome')
        click('시작하기')
        page.get_by_role('checkbox').locator('visible=true').first.click()  # '모두 동의' (약관·개인정보·14세 일괄)
        click('추천 시작하기')
        text('기본 정보를 알려주세요').wait_for()
        fill('출생연도', '2099')
        click('다음')
        # 만 14세 기준: 허용 상한 연도가 해마다 바뀌므로 고정 문구 대신 안내 핵심만 확인한다
        expect(visible(page.get_by_role('alert'))).to_contain_text('만 14세 이상만 이용할 수 있어요')
        expect(visible(page.get_by_role('alert'))).to_contain_text('출생연도를 확인해 주세요')
        fill('출생연도', '1993')
        fill('키', '168.5')
        click('여성')
        click('다음')
        click('여름 쿨')
        click('라이트')
        click('웨이브')
        shot('02_style')
        click('다음')
        for letter in ['I', 'N', 'F', 'P']: click(letter)
        expect(page.get_by_role('switch')).to_have_count(0)
        expect(page.get_by_label('생년월일', exact=True)).to_have_count(0)
        click('추천 받기')
        text('여름 쿨 웨이브').wait_for()
        expect(text('여름 쿨 라이트 · 웨이브 · 168.5cm · INFP')).to_be_visible()
        shot('03_result')
        click('추천 장소 보기')
        page.get_by_test_id('place-card').first.wait_for()
        # 2026-12-11 A안: 상단은 로고 + 하트(저장한 장소)·사람(내 정보 · 설정) 아이콘 버튼, '처음으로'는 목록 끝 버튼
        for label in ['처음으로', '저장한 장소', '내 정보 · 설정']:
            control = visible(page.get_by_role('button', name=label, exact=True))
            box = control.bounding_box()
            assert box['height'] >= 44 and box['width'] >= 44, (label, box)
        condition = visible(page.get_by_test_id('condition-when'))          # 조건 줄 '촬영일 · 반경' 칸
        expect(condition).to_have_attribute('aria-expanded', 'false')
        # 첫 추천 카드가 첫 화면 안(시안 README 5절 ≤400px). 광고 자리가 먼저 오면 광고 카드가 그 자리를 차지한다
        first_slot = page.get_by_test_id('place-card').or_(page.get_by_text('광고 · 제휴 장소 추천', exact=True)).locator('visible=true').first
        first_top = first_slot.bounding_box()['y']
        assert first_top <= 400, first_top
        expect(page.get_by_text('실제 장소 DB', exact=False)).to_have_count(0)
        expect(page.get_by_text('전체 수집:', exact=False)).to_have_count(0)
        expect(page.get_by_text('수집일', exact=False)).to_have_count(0)
        click('추천 기준 보기')                                            # 판단 기준·정렬 안내는 링크 뒤에 접혀 있다
        # 앱이 표시하는 날짜는 KST(today()). UTC 러너에서 KST 다음날 새벽에 돌면 date.today()는 전날이라 실패했다 (run 49659887322, PR1 변경과 무관한 기존 문제)
        text('현재 적용: 기본 프로필 · 사주·일진 미반영 · 5km · ' + kst_today().isoformat()).wait_for()
        guide = visible(page.get_by_role('button', name='정합도 판단 기준 상세', exact=True))
        expect(guide).to_have_attribute('aria-expanded', 'false')
        guide.click()
        expect(visible(page.get_by_test_id('scoring-guide'))).to_contain_text('퍼스널컬러 40 · 체형 30 · MBTI 30')
        expect(text('색온도 28 · 명도 6 · 채도 6')).to_be_visible()
        guide.click()
        expect(guide).to_have_attribute('aria-expanded', 'false')
        click('추천 기준 닫기')
        base_badge = page.get_by_test_id('place-card').first.get_by_test_id('recommendation-badge')
        # The fixture earns 34 of all 100 points; missing metrics must not inflate it to 100.
        expect(base_badge).to_have_text('정합도 42.5점')  # 희소 지표(E/I·S/N) 제외 80점 기준: 34/80
        for card in page.get_by_test_id('place-card').all():
            hours = card.get_by_test_id('hours-summary')   # 시간 정보가 없는 장소는 '미확인' 대신 줄 자체를 생략한다 (F018)
            if hours.count(): expect(hours).to_contain_text('운영시간')
            expect(card.get_by_test_id('place-distance')).to_contain_text('km')
            expect(card.get_by_test_id('score-summary')).to_have_count(0)
            expect(card.get_by_test_id('place-kind')).to_have_count(0)
        shot('04_home')
        def choose_group(label, group):
            with page.expect_response(lambda response: response.url.endswith('/preview/evaluate') and response.request.post_data_json.get('place_group') == group) as response:
                click(label)
            assert response.value.status == 200
            page.get_by_test_id('place-card').locator('visible=true').first.wait_for()
            assert evaluations[-1]['place_group'] == group
            items = response.value.json()['recommendations']['items']
            assert items and all(item['place_group'] == group for item in items)
            # Displayed total fit is primary for every basis; unknown goes last.
            scores = [item['fit_score'] if item['fit_score'] is not None else -1 for item in items]
            assert scores == sorted(scores, reverse=True)
            expect(page.get_by_test_id('place-card').locator('visible=true').get_by_test_id('place-name')).to_have_text([item['place_name'] for item in items])
        choose_group('카페 및 식당', 'cafe')
        cafe = page.get_by_test_id('place-card').locator('visible=true').first
        expect(cafe.get_by_test_id('recommendation-badge')).to_have_text('평가 전')   # 공간 분류(건축·자연)만 비교해 0점인 곳 (2026-12-27)
        cafe.click()
        # 2026-12-11 A안 상세: 장소 이름이 첫 화면 안(≤500px), 네이버 지도·저장은 화면 아래 고정 바, 사진 위 겹침 없음
        expect(visible(page.get_by_role('heading', level=1))).to_be_visible()
        assert visible(page.get_by_role('heading', level=1)).bounding_box()['y'] <= 500
        actions = visible(page.get_by_test_id('place-actions'))
        box = actions.bounding_box()
        assert box['y'] + box['height'] <= page.viewport_size['height'] + 1, box
        for label in ['네이버 지도', '저장 ♡']:
            control = actions.get_by_role('button', name=label, exact=True)
            expect(control).to_be_visible()
            assert control.bounding_box()['height'] >= 44
        expect(page.get_by_test_id('chalk-pose')).to_have_count(0)        # 스케치는 '촬영 팁' 행을 펼쳐야 올라간다
        tips = page.get_by_test_id('pose-tips').locator('visible=true')
        if tips.count():                                                   # 사진이 있는 장소에만 촬영 팁 행이 있다
            expect(tips.first).to_have_attribute('aria-expanded', 'false')
            tips.first.focus(); page.keyboard.press('Enter')
            expect(tips.first).to_have_attribute('aria-expanded', 'true')
            expect(visible(page.get_by_test_id('chalk-pose'))).to_be_visible()
            tips.first.focus(); page.keyboard.press('Enter')
            expect(page.get_by_test_id('chalk-pose')).to_have_count(0)
        for label in ['hours-toggle', 'elements-toggle']:
            row = page.get_by_test_id(label).locator('visible=true')
            if row.count(): expect(row.first).to_have_attribute('aria-expanded', 'false')
        expect(visible(page.get_by_test_id('score-toggle'))).to_have_attribute('aria-expanded', 'true')
        expect(visible(page.get_by_test_id('recommendation-badge'))).to_have_text('평가 전')
        expect(visible(page.get_by_test_id('score-total'))).to_have_text('평가 전')
        expect(visible(page.get_by_test_id('score-pie'))).to_have_attribute('aria-label', re.compile('정합도 평가 전'))
        metric = visible(page.get_by_test_id('score-metric-mbti_tf.space_nature'))
        expect(metric).to_contain_text('0 / 10점')
        expect(metric.get_by_role('button')).to_have_attribute('aria-expanded', 'false')
        metric.get_by_role('button').click()
        expect(metric).to_contain_text('건축물 중심')
        expect(visible(page.get_by_test_id('score-metric-pc_season.color_temp'))).to_contain_text('미평가')
        visible(page.get_by_test_id('score-details')).scroll_into_view_if_needed()
        shot('04e_score_details')
        visible(page.get_by_role('button', name='추천 목록으로', exact=True)).click()
        choose_group('축제·행사 공간', 'festival')
        shot('04c_event_spaces')
        page.get_by_test_id('place-card').locator('visible=true').first.click()
        visible(page.get_by_text('촬영일의 실제 행사 개최 여부', exact=False)).wait_for()
        text('원본 지도에서 장소 확인').wait_for()
        visible(page.get_by_role('button', name='추천 목록으로', exact=True)).click()
        choose_group('여행 명소', 'travel')
        shot('04d_travel_places')
        expect(page.get_by_label('생년월일', exact=True).locator('visible=true')).to_have_count(0)
        assert evaluations and all(not request['use_saju'] for request in evaluations)
        first_base = page.get_by_test_id('place-card').locator('visible=true').first.get_by_test_id('place-name').inner_text()
        condition.click()                        # '촬영일 · 반경' 칸을 펼치면 달력·반경·시간대가 나온다
        expect(condition).to_have_attribute('aria-expanded', 'true')
        shoot = fire_day()                       # 사주 구간 촬영일 (일진 화)
        shoot_date(shoot)
        expect(condition).to_contain_text(shoot[5:].replace('-', '.') + ' · 5km')
        condition.click()
        expect(condition).to_have_attribute('aria-expanded', 'false')
        click('사주·일진까지 반영해 다시 추천받기')
        expect(page).to_have_url(re.compile(r'/saju\?'))
        text('나의 오행과 촬영일에 맞는 장소').wait_for()
        assert all(not request['use_saju'] for request in evaluations)
        fill('생년월일', '19930821')
        expect(visible(page.get_by_label('생년월일', exact=True))).to_have_value('1993-08-21')
        hour = visible(page.get_by_role('combobox', name='태어난 시', exact=True))
        expect(hour.locator('option')).to_have_count(13)
        hour.select_option('zi')
        expect(hour).to_have_value('zi')
        click('오행·일진 장소 추천 보기')
        expect(text('오행을 계산하려면 생년월일시 사용에 동의해 주세요')).to_be_visible()
        visible(page.get_by_label('오행 계산 동의', exact=True)).click()
        visible(page.get_by_label('생년월일', exact=True)).scroll_into_view_if_needed()
        shot('04a_shoot_conditions')
        click('오행·일진 장소 추천 보기')
        text('보완할 오행 · 화·토 (각 0%)').wait_for()
        assert evaluations[-1]['use_saju'] and evaluations[-1]['percents']['fire'] == 0
        assert evaluations[-1]['place_group'] == 'travel'
        expect(page.get_by_label('생년월일', exact=True).locator('visible=true')).to_have_count(0)
        text('보완할 오행 · 화·토 (각 0%)').scroll_into_view_if_needed()
        shot('04b_daily_personal')
        extra_cards = page.get_by_test_id('place-card').locator('visible=true')
        expect(extra_cards).to_have_count(1)
        expect(extra_cards.first.get_by_test_id('place-name')).to_have_text('기차바위')
        expect(extra_cards.first.get_by_test_id('recommendation-badge')).to_have_text('정합도 12.5점')  # 분류 추정 T/F 10/80
        extra_label = extra_cards.first.get_by_test_id('recommendation-badge').inner_text()
        extra_cards.first.click()
        # Detail uses an element badge; its numeric pie must match the feed's fit.
        expect(visible(page.get_by_test_id('recommendation-badge'))).to_have_text('토 추천')
        expect(visible(page.get_by_test_id('score-total'))).to_have_text(extra_label.removeprefix('정합도 ').removesuffix('점'))
        expect(visible(page.get_by_text('오행 종합', exact=False))).to_be_visible()
        visible(page.get_by_role('button', name='추천 목록으로', exact=True)).click()
        text('보완할 오행 · 화·토 (각 0%)').wait_for()
        saved = page.evaluate('localStorage.getItem("photospot.personal-preview.v1")')
        assert '1993-08-21' not in saved and 'birth_hour_branch' not in saved and 'pillars' not in saved
        click('촬영 날짜·사주 정보 변경')
        expect(visible(page.get_by_text('나의 대표 오행', exact=False))).to_be_visible()
        shoot2 = (datetime.date.fromisoformat(shoot) + datetime.timedelta(days=3)).isoformat()
        shoot_date(shoot2)
        click('오행·일진 장소 추천 보기')
        visible(page.get_by_text(shoot2 + ' ·', exact=False)).wait_for()
        click('기본 추천으로 돌아가기')
        text('오늘 어디서 찍을까요').wait_for()
        page.get_by_test_id('place-card').locator('visible=true').first.wait_for()
        assert evaluations[-1]['use_saju'] is False
        assert evaluations[-1]['visit_date'] == shoot
        assert evaluations[-1]['place_group'] == 'travel'
        assert page.get_by_test_id('place-card').locator('visible=true').first.get_by_test_id('place-name').inner_text() == first_base
        visible(page.get_by_test_id('condition-when')).click()
        click('아침')
        visible(page.get_by_text('시간대는 촬영 일정 참고용이에요.', exact=False)).wait_for()
        click('전체 시간')
        card = page.get_by_test_id('place-card').locator('visible=true').first
        name = card.get_by_test_id('place-name').inner_text()
        base_label = card.get_by_test_id('recommendation-badge').inner_text()
        assert re.fullmatch(r'정합도 \d+(?:\.\d+)?점', base_label)
        card.click()
        text('원본 지도에서 장소 확인').wait_for()
        expect(visible(page.get_by_test_id('recommendation-badge'))).to_have_text(base_label)
        expect(visible(page.get_by_test_id('score-total'))).to_have_text(base_label.removeprefix('정합도 ').removesuffix('점'))
        expect(visible(page.get_by_test_id('score-metric-body_type.form'))).to_contain_text('미평가')
        expect(page.get_by_text('수집일', exact=False)).to_have_count(0)
        expect(text('추천 이유')).to_be_visible()
        click('저장 ♡')
        text('저장됨 ♥').wait_for()
        shot('05_place_saved')
        visible(page.get_by_role('button', name='추천 목록으로', exact=True)).click()
        text('오늘 어디서 찍을까요').wait_for()
        visible(page.get_by_role('button', name='저장한 장소', exact=True)).click()
        text(name).wait_for()
        tile = visible(page.get_by_test_id('saved-tile'))
        assert tile.bounding_box()['width'] < page.viewport_size['width'] * 0.6, '저장 타일은 2열'
        expect(visible(page.get_by_role('button', name='저장 목록 비우기', exact=True))).to_be_visible()   # 제목 오른쪽 '목록 비우기' 링크
        shot('06_saved')
        visible(page.get_by_role('button', name='추천 목록으로', exact=True)).click()
        text('오늘 어디서 찍을까요').wait_for()
        visible(page.get_by_role('button', name='내 정보 · 설정', exact=True)).click()
        visible(page.get_by_role('button', name='수정, 프로필 수정하기', exact=True)).wait_for()
        shot('07_settings')
        # 2026-12-11 A안: 설정은 목록 행(ListRow href) 4묶음. 행은 DOM 에서 52px 이상, 링크 행도 같은 높이여야 한다 (PR #68 href 수정 실측)
        for label in ['나의 포토 타입 보기', 'SNS 계정 연결', '개인정보 및 서비스 안내']:
            row = visible(page.get_by_role('link', name=label, exact=True))
            box = row.bounding_box(); assert box and box['height'] >= 52 and box['width'] >= 44, (label, box)
        for label in ['이 브라우저의 데이터 삭제', '맞춤 추천 종료']:
            box = visible(page.get_by_role('button', name=label, exact=True)).bounding_box(); assert box and box['height'] >= 52, (label, box)
        stats = visible(page.get_by_test_id('stats-toggle'))
        expect(stats).to_have_attribute('aria-expanded', 'false')
        expect(stats).to_contain_text('허용 안 함')
        expect(page.get_by_text('통계 공유 안 함 · 허용하기', exact=True)).to_have_count(0)
        stats.click()
        expect(stats).to_have_attribute('aria-expanded', 'true')
        expect(text('통계 공유 안 함 · 허용하기')).to_be_visible()      # 기존 AnalyticsChoice 문구·버튼이 그대로 열린다
        stats.click()
        page.reload(wait_until='domcontentloaded')
        expect(visible(page.get_by_text('여성 · 1993년 · 168.5cm', exact=True))).to_be_visible()
        visible(page.get_by_role('button', name='수정, 프로필 수정하기', exact=True)).click()
        expect(visible(page.get_by_label('키', exact=True))).to_have_value('168.5')
        fill('키', '181')
        click('남성')
        click('다음')
        click('겨울 쿨')
        click('딥')
        click('스트레이트')
        click('다음')
        for letter in ['E', 'N', 'T', 'J']: click(letter)
        click('추천 받기')
        text('겨울 쿨 스트레이트').wait_for()
        expect(text('겨울 쿨 딥 · 스트레이트 · 181cm · ENTJ')).to_be_visible()
        click('추천 장소 보기')
        visible(page.get_by_role('button', name='내 정보 · 설정', exact=True)).click()
        text('사주 정보 삭제 및 동의 철회').wait_for()
        click('사주 정보 삭제 및 동의 철회')
        expect(page.get_by_text('사주 정보 삭제 및 동의 철회', exact=True).locator('visible=true')).to_have_count(0)
        click('이 브라우저의 데이터 삭제')
        text('브라우저 데이터 삭제 확인').wait_for()
        shot('08_delete_confirmation')
        click('브라우저 데이터 삭제 확인')
        text('시작하기').wait_for()
        assert page.evaluate('localStorage.getItem("photospot.personal-preview.v1")') is None

        # Start over is separate from account deletion and must clear every personal input.
        click('시작하기')
        page.get_by_role('checkbox').locator('visible=true').first.click()  # '모두 동의' (약관·개인정보·14세 일괄)
        click('추천 시작하기')
        fill('출생연도', '1993')
        fill('키', '168.5')
        click('여성')
        click('다음')
        click('여름 쿨')
        click('라이트')
        click('웨이브')
        click('다음')
        for letter in ['I', 'N', 'F', 'P']: click(letter)
        click('추천 받기')
        click('추천 장소 보기')
        click('사주·일진까지 반영해 다시 추천받기')
        fill('생년월일', '19930821')
        visible(page.get_by_role('combobox', name='태어난 시', exact=True)).select_option('zi')
        visible(page.get_by_label('오행 계산 동의', exact=True)).click()
        click('오행·일진 장소 추천 보기')
        text('보완할 오행 · 화·토 (각 0%)').wait_for()
        click('처음으로')
        click('초기화하고 처음으로')                     # 확인 카드(F021)를 거쳐야 초기화된다
        expect(page).to_have_url(args.url.rstrip('/') + '/')
        text('시작하기').wait_for()
        state = page.evaluate('JSON.parse(localStorage.getItem("photospot.personal-preview.v1"))')
        assert state['profile'] is None and state['saju'] is None
        assert page.evaluate('localStorage.getItem("photospot.demo.tokens")') is None
        page.reload(wait_until='domcontentloaded')
        click('시작하기')
        page.get_by_role('checkbox').locator('visible=true').first.click()  # '모두 동의' (약관·개인정보·14세 일괄)
        click('추천 시작하기')
        expect(visible(page.get_by_label('출생연도', exact=True))).to_have_value('')
        expect(visible(page.get_by_label('키', exact=True))).to_have_value('')
        click('다음')
        click('다음')
        click('추천 받기')
        click('추천 장소 보기')
        text('오늘 어디서 찍을까요').wait_for()
        # Empty wizard values must not reload the old draft, even after a page reload.
        profile = page.evaluate('JSON.parse(localStorage.getItem("photospot.personal-preview.v1")).profile')
        assert profile['gender'] == 'undisclosed'
        assert all(profile[key] is None for key in ['birth_year', 'height_cm', 'pc_season', 'pc_subtone', 'body_type', 'mbti'])
        click('처음으로')
        click('초기화하고 처음으로')
        text('시작하기').wait_for()
        expect(page).to_have_url(args.url.rstrip('/') + '/')
        shot('09_start_over')
        assert not errors, errors
        print('PASS all demo UI flows; zero page errors', flush=True)
    except Exception:
        shot('failure')
        print(page.locator('body').inner_text()[-4000:], flush=True)
        print('Page errors:', errors, flush=True)
        raise
    finally:
        browser.close()
