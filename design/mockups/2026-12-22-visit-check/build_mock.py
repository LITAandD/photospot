"""실제 화면(덕수궁, CC0 사진)의 DOM 을 그대로 떠서 '지금'·안 A·B·C 를 한 파일(mock.html)에 담는다. 멈춘 그림이라 눌러도 동작하지 않는다.
사용: 웹 체험을 EXPO_PUBLIC_CROWD_PILOT=1 로 띄운 뒤  python build_mock.py <사진 폴더> <글꼴 폴더>
"""
import html
import pathlib
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
PHOTOS, FONTS = map(pathlib.Path, sys.argv[1:3])
sys.argv = ['capture.py', 'mock', str(PHOTOS), str(FONTS), str(PHOTOS)]
source = (HERE / 'capture.py').read_text().split("result_file = HERE")[0].replace("__file__", repr(str(HERE / 'capture.py')))
exec(compile(source, 'capture.py', 'exec'))          # answer·crowd·open_place·show 를 그대로 쓴다

Image.open(PHOTOS / 'deoksugung.jpg').resize((720, 540)).save(HERE / 'photo-deoksugung.jpg', quality=82, optimize=True)
GRAB = r"""() => {
  const css = [...document.styleSheets].flatMap(s => { try { return [...s.cssRules].map(r => r.cssText); } catch { return []; } }).filter(t => !t.startsWith('@font-face')).join('\n');
  const root = document.body.cloneNode(true);
  root.querySelectorAll('script,link,style,iframe,noscript').forEach(e => e.remove());
  root.querySelectorAll('img').forEach(i => { i.removeAttribute('srcset'); i.removeAttribute('sizes'); i.src = 'photo-deoksugung.jpg'; });
  root.querySelectorAll('a[href]').forEach(a => a.removeAttribute('href'));
  return { css, body: root.innerHTML };
}"""
FACES = '\n'.join(f"@font-face{{font-family:'IBMPlexSansKR_{f}';src:url('../../../app/node_modules/@expo-google-fonts/ibm-plex-sans-kr/{f}/IBMPlexSansKR_{f}.ttf')}}" for f in ('400Regular', '500Medium', '600SemiBold'))
FRAMES = [('before', False, '지금', "'방문 전 확인'은 782px. 아래 고정 버튼(779px) 뒤에 숨음"), ('A', False, '안 A (추천)', '이름·주소 바로 아래 접힌 한 줄. 172px'),
          ('B', False, '안 B', '방문 정보 카드와 한 줄을 사진 위로. 410px'), ('C', False, '안 C', '순서는 그대로, 사진 높이만 232px까지. 722px'),
          ('A', True, '안 A + 혼잡도 켬', "'방문 전 확인'은 172px 그대로. 혼잡도 줄은 화면을 내리면 848px")]
frames = []
with sync_playwright() as pw:
    page = pw.chromium.launch().new_context(viewport={'width': 390, 'height': 844}, service_workers='block').new_page()
    page.route('**/*', answer)
    city, place_id, _ = PLACES['deoksugung']
    current['photo'] = (PHOTOS / 'deoksugung.jpg').read_bytes()
    for option, on, title, note in FRAMES:
        page.unroute('**/crowding/**')
        MODE = 'on' if on else 'mock'
        if not on:
            page.route('**/crowding/**', lambda r: r.fulfill(json={'area': None, 'forecast': False}, headers=CORS))
        open_place(page, city, place_id)
        if on:
            page.evaluate('visitMock.sourceLine()')
        show(page, option)
        got = page.evaluate(GRAB)
        doc = f"<!doctype html><html lang='ko'><head><meta charset='utf-8'><style>html,body{{height:100%;margin:0}}\n{FACES}\n{got['css']}</style></head><body>{got['body']}</body></html>"
        frames.append(f"<figure><figcaption><b>{html.escape(title)}</b><br>{html.escape(note)}</figcaption><iframe title=\"{html.escape(title)}\" width=390 height=844 srcdoc=\"{html.escape(doc)}\"></iframe></figure>")
(HERE / 'mock.html').write_text(f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>방문 전 확인 시안 · 2026-12-22 · 포토스팟</title>
<style>{FACES}
body{{margin:0;padding:24px;background:#F1E9E2;color:#24211F;font-family:IBMPlexSansKR_400Regular,system-ui,sans-serif;font-size:14px;line-height:1.6}}
h1{{font-size:22px;margin:0 0 4px}}main{{display:flex;gap:28px;flex-wrap:wrap;margin-top:20px}}figure{{margin:0}}figcaption{{min-height:52px;max-width:390px}}b{{font-family:IBMPlexSansKR_600SemiBold,system-ui,sans-serif;font-size:17px}}iframe{{border:1px solid #8D8178;background:#FCF5EF}}</style></head>
<body><h1>둘러보기 상세 · '방문 전 확인' 시안</h1><div>실제 화면을 그대로 떠서 배치만 바꾼 그림입니다. 각 화면은 위아래로 내려 볼 수 있지만 버튼은 동작하지 않습니다. 사진: Striker9498 · CC0</div>
<main>{''.join(frames)}</main></body></html>
""")
print((HERE / 'mock.html').stat().st_size)
