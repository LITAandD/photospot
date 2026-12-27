"""전·후 캡처를 나란히 붙여 compare-*.png 를 만듭니다. usage: python compose.py (이 폴더에서 실행)"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
FONT = ImageFont.truetype('C:/Windows/Fonts/malgunbd.ttf', 28)
PAD, HEAD, BG, INK = 24, 64, (252, 245, 239), (36, 33, 31)


def pair(name, before, after, labels=('고치기 전', '고친 뒤'), crop=None):
    shots = [Image.open(HERE / f).convert('RGB') for f in (before, after)]
    if crop: shots = [s.crop((0, crop[0], s.width, min(crop[1], s.height))) for s in shots]
    height = max(s.height for s in shots)
    sheet = Image.new('RGB', (sum(s.width for s in shots) + PAD * 3, height + HEAD + PAD), BG)
    draw, x = ImageDraw.Draw(sheet), PAD
    for label, s in zip(labels, shots):
        draw.text((x, 16), label, font=FONT, fill=INK)
        sheet.paste(s, (x, HEAD)); draw.rectangle((x - 1, HEAD - 1, x + s.width, HEAD + s.height), outline=(226, 217, 208))
        x += s.width + PAD
    sheet.save(HERE / name, optimize=True)
    print(name, sheet.size)


pair('compare-404.png', 'before-404-390.png', 'after-404-390.png', crop=(0, 900))
pair('compare-browse.png', 'before-browse-390.png', 'after-browse-390.png', crop=(380, 1260))
pair('compare-home-card.png', 'before-home-card-390.png', 'after-home-card-390.png')
pair('compare-place.png', 'before-place-390.png', 'after-place-390.png', crop=(740, 1688))
pair('compare-place-hours.png', 'before-place-hours-open-390.png', 'after-place-hours-open-390.png', crop=(160, 1440))
pair('compare-browse-detail.png', 'before-browse-detail-visit-open-390.png', 'after-browse-detail-visit-open-390.png', crop=(40, 1040))
