"""measure.py의 전·후 결과를 화면별로 견준다: 여는 횟수·주소·모양(자리·크기·글자)·캡처 픽셀. 사용: python compare.py <저장 폴더> [그림 저장 폴더]"""
import json, sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont

SHOTS = Path(sys.argv[1])
data = {k: json.loads((SHOTS / f'{k}-links.json').read_text(encoding='utf-8')) for k in ('before', 'after')}
print('페이지 오류', {k: v.pop('errors') for k, v in data.items()})
total = {'before': 0, 'after': 0}; pressed = 0; odd = []
for key, new in data['after'].items():
    old = data['before'][key]; a, b = old['links'], new['links']; name, width = key.rsplit('-', 1)
    if [l['text'] for l in a] != [l['text'] for l in b]: odd.append((key, '링크 목록이 다름', [l['text'] for l in a], [l['text'] for l in b])); continue
    notes = []
    for x, y in zip(a, b):
        if x['look'] != y['look'] or x['style'] != y['style']: notes.append(f"{y['text'][:24]}: {x['look']} → {y['look']}" + ('' if x['style'] == y['style'] else f" / {x['style']} → {y['style']}"))
        if not y['href']: odd.append((key, '주소 없음', y['text']))
        if width == '320': continue
        pressed += 1; total['before'] += len(x['enter']) == 1; total['after'] += len(y['enter']) == 1
        if not (y['tab'] and len(y['enter']) == len(y['mouse']) == 1 and y['enter'] == y['mouse'] == x['mouse'] and '새로고침' not in ''.join(y['enter'])): odd.append((key, y['text'], x['mouse'], y['enter'], y['mouse']))
        if x['ring'] != y['ring']: odd.append((key, y['text'], '초점 표시', x['ring'], y['ring']))
    one, two = (Image.open(SHOTS / f'{k}-{key}.png').convert('RGB') for k in ('before', 'after'))
    if one.size != two.size: gap = f'화면 높이 {one.height} → {two.height}'
    else: h = ImageChops.difference(one, two).convert('L').histogram(); gap = f'{sum(h[1:])}개 (밝기 차 최대 {max(i for i, v in enumerate(h) if v)}/255)' if sum(h[1:]) else '없음'
    print(f"{key:20} 링크 {len(b):2} | Enter로 열림 전 {sum(len(l.get('enter', [])) == 1 for l in a)} 후 {sum(len(l.get('enter', [])) == 1 for l in b)} | 넘침 {old['overflow']}/{new['overflow']} | 픽셀 차이 {gap}" + (' | ' + '; '.join(notes) if notes else ''))
print('눌러 본 링크', pressed, '| Enter로 한 번 열림', total); print('살펴볼 것', odd or '없음')

if len(sys.argv) > 2:
    FONT = ImageFont.truetype('malgunbd.ttf', 22); PAPER, INK = '#FCF5EF', '#1F1B18'
    old, new = (Image.open(SHOTS / f'{k}-오행 추천-390.png').convert('RGB') for k in ('before', 'after'))
    link = lambda k: list(map(float, data[k]['오행 추천-390']['links'][0]['look'].split()))
    crops = []
    for k, image in (('before', old), ('after', new)):
        x, y, w, h = link(k); top = int(y) - 150; part = image.crop((0, top, 390, top + 300)); ImageDraw.Draw(part).rectangle([x - 2, y - top - 1, x + w + 2, y - top + h + 1], outline='#FE7235', width=2); crops.append((f'{"고치기 전" if k == "before" else "고친 뒤"} · {h:g}px', part))
    sheet = Image.new('RGB', (390 * 2 + 120, 300 + 100), PAPER); draw = ImageDraw.Draw(sheet)
    for i, (label, part) in enumerate(crops): draw.text((40 + i * 430, 24), f'오행 추천 {label}', font=FONT, fill=INK); sheet.paste(part, (40 + i * 430, 64))
    sheet.save(Path(sys.argv[2]) / 'compare-saju-link.png', optimize=True)
