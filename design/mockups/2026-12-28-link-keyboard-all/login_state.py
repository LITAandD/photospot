"""로그인 화면: 동의 두 개만 체크한 뒤 약관·안내 링크를 열고 돌아와도 체크와 버튼 상태가 같은지, 새로고침이 없는지 본다.
사용: python login_state.py <주소> [mouse]   (mouse: 고치기 전 빌드처럼 Enter로 열리지 않을 때 마우스로 비교)"""
import sys
from playwright.sync_api import sync_playwright

BASE, MOUSE = sys.argv[1], len(sys.argv) > 2
STATE = """() => { const seen = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden'; return JSON.stringify({
  checks: [...document.querySelectorAll('[role=checkbox]')].filter(seen).map(e => e.getAttribute('aria-label') + '=' + e.getAttribute('aria-checked')),
  buttons: [...document.querySelectorAll('[role=button]')].filter(seen).map(e => e.textContent + (e.getAttribute('aria-disabled') === 'true' ? ' (꺼짐)' : '')) }); }"""
with sync_playwright() as p:
    b = p.chromium.launch()
    for width in (320, 390, 1280):
        c = b.new_context(viewport={'width': width, 'height': 844}, locale='ko-KR'); pg = c.new_page(); errors = []; pg.on('pageerror', lambda e: errors.append(str(e)))
        c.route(lambda u: not u.startswith(BASE), lambda r: r.abort())
        pg.goto(BASE + '/login', wait_until='domcontentloaded'); pg.get_by_role('checkbox').first.wait_for(); pg.wait_for_timeout(1500)
        for name in ('[필수] 개인정보 수집·이용 동의', '[필수] 만 14세 이상입니다'): pg.get_by_role('checkbox', name=name, exact=True).click()
        start = pg.evaluate(STATE); pg.evaluate('window.__alive = 1'); print(width, start)
        def use(name):
            link = pg.get_by_role('link', name=name, exact=True)
            if MOUSE: link.click()
            else: link.focus(); pg.keyboard.press('Enter')
        for name in ('[필수] 서비스 이용약관 동의 전문 보기', '[필수] 개인정보 수집·이용 동의 전문 보기'):
            with c.expect_page() as pop: use(name)
            pop.value.wait_for_load_state(); title = pop.value.title(); pop.value.close(); pg.wait_for_timeout(400)
            focus = pg.evaluate("document.activeElement.getAttribute('aria-label')")
            print('  ', name, '→ 새 탭', title, '| 상태 같음', pg.evaluate(STATE) == start, '| 새로고침 없음', pg.evaluate('window.__alive === 1'), '| 초점', focus)
        use('개인정보 및 서비스 안내 읽기'); pg.wait_for_url('**/privacy'); pg.wait_for_timeout(800)
        same = pg.evaluate('window.__alive === 1'); heading = pg.get_by_role('heading', level=1).locator('visible=true').last.inner_text()
        pg.get_by_role('button', name='돌아가기').locator('visible=true').click(); pg.wait_for_url('**/login'); pg.wait_for_timeout(800)
        print('   개인정보 안내 →', heading, '| 새로고침 없음', same and pg.evaluate('window.__alive === 1'), '| 돌아온 뒤 상태 같음', pg.evaluate(STATE) == start, '| 초점', pg.evaluate("document.activeElement.getAttribute('aria-label') || document.activeElement.tagName"))
        use('개인정보 및 서비스 안내 읽기'); pg.wait_for_url('**/privacy'); pg.go_back(); pg.wait_for_url('**/login'); pg.wait_for_timeout(800)
        print('   브라우저 뒤로 가기 | 상태 같음', pg.evaluate(STATE) == start)
        pg.get_by_role('checkbox', name='[필수] 서비스 이용약관 동의', exact=True).click(); go = pg.get_by_role('button', name='추천 시작하기')
        print('   세 개 모두 체크 → 추천 시작하기 켜짐', go.is_enabled(), '| 모두 동의', pg.get_by_role('checkbox', name='모두 동의').get_attribute('aria-checked'), '| 오류', errors)
        c.close()
    b.close()
