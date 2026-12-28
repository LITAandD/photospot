"""전·후를 나란히 붙인 비교 그림. 사용: python compose.py <캡처 폴더> <저장 폴더>"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SHOTS, OUT = map(Path, sys.argv[1:3])
PAPER, INK, GAP, HEAD = '#FCF5EF', '#1F1B18', 48, 72
FONT = ImageFont.truetype('malgunbd.ttf', 30)
for name in ['home-when', 'home-guide', 'detail-guide']:
    pair = [Image.open(SHOTS / f'{label}-{name}-390.png').convert('RGB') for label in ('before', 'after')]
    sheet = Image.new('RGB', (sum(i.width for i in pair) + GAP * 3, max(i.height for i in pair) + HEAD + GAP), PAPER)
    draw, x = ImageDraw.Draw(sheet), GAP
    for title, image in zip(['고치기 전', '고친 뒤'], pair):
        draw.text((x, 20), title, font=FONT, fill=INK)
        sheet.paste(image, (x, HEAD)); draw.rectangle([x - 1, HEAD - 1, x + image.width, HEAD + image.height], outline='#E3DAD2')
        x += image.width + GAP
    sheet.save(OUT / f'compare-{name}.png', optimize=True)
