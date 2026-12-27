"""출처 묶음의 전·후를 화면별로 나란히 붙인 비교 그림. 사용: python compose.py <캡처 폴더> <저장 폴더>"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SHOTS, OUT = map(Path, sys.argv[1:3])
PAPER, INK, GAP, HEAD = '#FCF5EF', '#1F1B18', 48, 64
FONT = ImageFont.truetype('malgunbd.ttf', 28)
rows = []
for name, title in [('place', '장소 상세'), ('gallery', '장소 상세 · 사진 모아보기'), ('browse', '둘러보기 상세 (안내 펼침)')]:
    for kind, note in [('credit', ''), ('focus', ' · Tab으로 첫 링크에 초점')]:
        rows.append((title + note, [Image.open(SHOTS / f'{label}-{name}-390{"-" + kind}.png').convert('RGB') for label in ('before', 'after')]))
width = max(sum(i.width for i in pair) for _, pair in rows) + GAP * 3
sheet = Image.new('RGB', (width, sum(max(i.height for i in pair) + HEAD + 16 for _, pair in rows) + GAP), PAPER)
draw, y = ImageDraw.Draw(sheet), 0
for title, pair in rows:
    x = GAP
    for label, image in zip(['고치기 전', '고친 뒤'], pair):
        draw.text((x, y + 18), f'{label} — {title}', font=FONT, fill=INK)
        sheet.paste(image, (x, y + HEAD)); draw.rectangle([x - 1, y + HEAD - 1, x + image.width, y + HEAD + image.height], outline='#E3DAD2')
        x += width // 2 - GAP // 2
    y += max(i.height for i in pair) + HEAD + 16
sheet.save(OUT / 'compare-credit.png', optimize=True)
