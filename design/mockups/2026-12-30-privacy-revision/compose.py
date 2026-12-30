"""capture.py의 390px 캡처를 전·후로 나란히 붙인다. 사용: python compose.py <캡처 폴더> <저장 폴더>"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SHOTS, OUT = map(Path, sys.argv[1:3])
FONT = ImageFont.truetype('malgunbd.ttf', 26); PAPER, INK, GAP, HEAD = '#FFFFFF', '#1F1B18', 40, 56


def sheet(name, columns):  # (제목, 캡처, 자르기: 0 전체, 양수 아래쪽만, 음수 위쪽만)
    images = [(title, Image.open(SHOTS / f'{file}.png').convert('RGB')) for title, file, _ in columns]
    images = [(title, im if not tail else im.crop((0, 0, im.width, min(im.height, -tail))) if tail < 0 else im.crop((0, max(0, im.height - tail), im.width, im.height))) for (title, im), (_, _, tail) in zip(images, columns)]
    out = Image.new('RGB', (sum(im.width for _, im in images) + GAP * (len(images) + 1), max(im.height for _, im in images) + HEAD + GAP), PAPER)
    draw, x = ImageDraw.Draw(out), GAP
    for title, im in images:
        draw.text((x, 14), title, font=FONT, fill=INK); out.paste(im, (x, HEAD)); draw.rectangle([x - 1, HEAD - 1, x + im.width, HEAD + im.height], outline='#C9C1B8'); x += im.width + GAP
    out.save(OUT / f'compare-{name}.png', optimize=True); print(name, out.size)


sheet('policy-top', [('고치기 전 · 처리방침 맨 위', 'before-policy-390-top', 0), ('고친 뒤', 'after-policy-390-top', 0)])
sheet('screen', [('고치기 전 · /privacy', 'before-screen-390-0110', 0), ('고친 뒤 · 1월 10일까지', 'after-screen-390-0110', 0), ('고친 뒤 · 1월 11일부터', 'after-screen-390-0111', 0)])
sheet('policy-1-3', [('1항 끝부분 · 고치기 전', 'before-policy-390-s1', 900), ('1항 끝부분 · 고친 뒤', 'after-policy-390-s1', 1500), ('3항 끝부분 · 고친 뒤', 'after-policy-390-s3', 1850)])
sheet('policy-5', [('5항 머리글 · 고친 뒤 (390px)', 'after-policy-390-s5', -900), ('Neon 행 · 고치기 전 (옆으로 민 자리)', 'before-policy-390-s5-neon', 0), ('Neon 행 · 고친 뒤', 'after-policy-390-s5-neon', 0), ('접수 메일 행 · 고친 뒤 (밀기 전)', 'after-policy-390-s5-mail-left', 0), ('접수 메일 행 · 고친 뒤 (민 자리)', 'after-policy-390-s5-mail', 0)])
sheet('policy-5-wide', [('5항 · 고친 뒤 (1280px)', 'after-policy-1280-s5', 0)])
sheet('policy-7', [('7항 · 고치기 전', 'before-policy-390-s7', 0), ('7항 · 고친 뒤', 'after-policy-390-s7', 0)])
sheet('policy-2-6-13', [('2항 · 고친 뒤', 'after-policy-390-s2', 0), ('6항 · 고친 뒤', 'after-policy-390-s6', 0), ('13항 · 고친 뒤', 'after-policy-390-s13', 0)])
