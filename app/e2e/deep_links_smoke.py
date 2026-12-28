"""Route consent, diagnosis escape, fonts and permanent errors in the real web UI."""
from playwright.sync_api import sync_playwright, expect
import json
from pathlib import Path

from link_keys import every_link_has_address, opens_one_tab, tab_to

BASE = 'http://localhost:8081'
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(locale='ko-KR')
    context.add_init_script('''window.gpsCalls = 0;
      navigator.geolocation.getCurrentPosition = () => window.gpsCalls++;
      navigator.geolocation.watchPosition = () => { window.gpsCalls++; return 1; };''')
    page = context.new_page()
    page.set_default_timeout(20000)
    requests = []
    page.on('request', lambda r: requests.append(r.url) if '/preview/' in r.url else None)
    for path in ['/home', '/settings', '/saju']:
        page.goto(BASE + path)
        # Protected screens redirect to a public entry before any GPS/API effects.
        expect(page.get_by_text('추천 시작하기', exact=True)).to_be_visible()
        # 로그인 동의 체크박스(첫 번째 = 모두 동의)는 aria-checked 로 상태를 알린다 (S-3)
        expect(page.get_by_role('checkbox').first).to_have_attribute('aria-checked', 'false')
        assert page.evaluate('window.gpsCalls') == 0
        assert not requests, requests
    # 약관·안내 링크는 키보드로도 열리고, 다녀와도 동의 체크와 버튼이 그대로다 (2026-12-28). 체험 서버에는 약관 문서 주소가 없어 셋 다 앱 안의 안내 화면으로 간다.
    every_link_has_address(page)
    opens_one_tab(page, page.get_by_role('link', name='이용 조건 ↗', exact=True))
    page.get_by_role('checkbox', name='[필수] 만 14세 이상입니다', exact=True).click()
    checks = lambda: [box.get_attribute('aria-checked') for box in page.get_by_role('checkbox').locator('visible=true').all()]
    assert checks() == ['false', 'false', 'false', 'true']
    page.evaluate('window.sameDocument = true')
    for name in ['개인정보 및 서비스 안내 읽기', '[필수] 서비스 이용약관 동의 전문 보기', '[필수] 개인정보 수집·이용 동의 전문 보기']:
        link = page.get_by_role('link', name=name, exact=True)
        for action in (lambda: (tab_to(page, link), page.keyboard.press('Enter')), link.click):
            action()
            expect(page).to_have_url(BASE + '/privacy')
            page.get_by_role('button', name='돌아가기', exact=True).locator('visible=true').click()
            expect(link).to_be_visible()
            assert checks() == ['false', 'false', 'false', 'true'], name
            expect(page.get_by_role('button', name='추천 시작하기', exact=True)).to_be_disabled()
    assert page.evaluate('window.sameDocument') is True, 'Policy links must not reload the app'
    assert len(context.pages) == 1
    page.get_by_role('checkbox').first.click()
    expect(page.get_by_role('checkbox').first).to_have_attribute('aria-checked', 'true')
    page.get_by_text('추천 시작하기', exact=True).click()
    expect(page.get_by_text('기본 정보를 알려주세요', exact=True)).to_be_visible()
    page.wait_for_function('''['IBMPlexSansKR_400Regular', 'IBMPlexSansKR_600SemiBold'].every(name =>
      Array.from(document.fonts).some(font => font.family.includes(name) && font.status === 'loaded'))''')
    # A new tab has no navigation history. Both close and applying a result must exit.
    direct = context.new_page()
    direct.set_default_timeout(20000)
    direct.goto(BASE + '/diagnosis/body-type')
    direct.get_by_role('button', name='닫기', exact=True).click()
    expect(direct).to_have_url(BASE + '/onboarding/style')
    direct.close()
    direct = context.new_page()
    direct.set_default_timeout(20000)
    direct.goto(BASE + '/diagnosis/body-type')
    questions = json.loads((Path(__file__).resolve().parents[1] / 'src/demo/diagnosis-questions.json').read_text(encoding='utf-8'))['body-type']
    for question in questions:
        expect(direct.get_by_text(question['text'], exact=True)).to_be_visible()
        direct.get_by_role('button', name=question['options'][0], exact=True).click()
    direct.get_by_text('이 결과로 입력하기', exact=True).click()
    expect(direct).to_have_url(BASE + '/onboarding/style')
    direct.goto(BASE + '/place/missing-place-id')
    expect(direct.get_by_text('장소를 찾을 수 없어요', exact=True)).to_be_visible()
    expect(direct.get_by_role('button', name='다시 시도', exact=True)).to_have_count(0)
    direct.get_by_role('button', name='추천 목록으로 돌아가기', exact=True).click()
    expect(direct.get_by_text('오늘 어디서 찍을까요', exact=True)).to_be_visible()
    direct.goto(BASE + '/does-not-exist')
    expect(direct.get_by_text('페이지를 찾을 수 없어요', exact=True)).to_be_visible()
    expect(direct.get_by_text('Sitemap', exact=False)).to_have_count(0)
    direct.goto(BASE + '/_sitemap')
    expect(direct.get_by_text('페이지를 찾을 수 없어요', exact=True)).to_be_visible()
    browser.close()
    print('PASS consent deep links, keyboard policy links, diagnosis exits, registered web fonts and permanent error pages')
