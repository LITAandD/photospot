"""capture.py 가 만든 2배 해상도 그림으로 낱장(*-390.png 등)과 비교 그림(compare*.png)을 만든다.
사용: python compose.py <2배 그림 폴더> <글꼴 폴더>"""
import json
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
BIG, FONTS = map(pathlib.Path, sys.argv[1:3])
DATA = json.loads((HERE / 'measurements.json').read_text())
K = 1.5                                         # 비교 그림 배율
px = lambda v: round(v * K)
font = lambda name, size: ImageFont.truetype(str(FONTS / f'{name}.ttf'), px(size))
H1, H2, BOLD, REG = font('600SemiBold', 26), font('600SemiBold', 20), font('600SemiBold', 17), font('400Regular', 15)
INK, MUTED, BG, LINE, MARK, MARK_INK = (36, 33, 31), (102, 93, 86), (241, 233, 226), (141, 129, 120), (254, 114, 53), (159, 55, 18)
GAP, PAD, HEAD, FOOT = 34, 30, 36, 84


def info(mode, place, option, width):
    return DATA[mode]['screens'][f'{place}-{option}-{width}']


def wrap(draw, text, width):
    lines, line = [], ''
    for word in text.split(' '):
        trial = f'{line} {word}'.strip()
        if draw.textlength(trial, font=REG) > width and line:
            lines.append(line); line = word
        else:
            line = trial
    return lines + [line]


def single(mode, place, option, width, name):
    shot = Image.open(BIG / f'{mode}-{place}-{option}-{width}.png').convert('RGB')
    shot.resize((width, round(shot.height * width / shot.width)), Image.LANCZOS).save(HERE / name, optimize=True)


def sheet(name, title, sub, rows):
    """rows: [(줄 제목, [(mode, place, option, width, 제목, 설명)])]. 주황 테두리 = '방문 전 확인' 자리."""
    height_of = lambda width: {390: 844, 320: 640, 1280: 900}[width]
    zoom = lambda width: 0.5 if width == 1280 else 1
    w = max(sum(c[3] * zoom(c[3]) for c in cols) + GAP * (len(cols) - 1) for _, cols in rows) + PAD * 2
    h = PAD * 2 + 76 + sum(44 + HEAD + max(height_of(c[3]) * zoom(c[3]) for c in cols) + FOOT for _, cols in rows)
    out = Image.new('RGB', (px(w), px(h)), BG); draw = ImageDraw.Draw(out)
    draw.text((px(PAD), px(PAD - 8)), title, font=H1, fill=INK); draw.text((px(PAD), px(PAD + 32)), sub, font=REG, fill=MUTED)
    y = PAD + 76
    for heading, cols in rows:
        draw.text((px(PAD), px(y)), heading, font=H2, fill=MARK_INK); y += 44
        x, tall = PAD, max(height_of(c[3]) * zoom(c[3]) for c in cols)
        for mode, place, option, width, label, caption in cols:
            z = zoom(width); sw, sh = width * z, height_of(width) * z; m = info(mode, place, option, width); top = y + HEAD
            draw.text((px(x), px(y)), label, font=BOLD, fill=INK)
            shot = Image.open(BIG / f'{mode}-{place}-{option}-{width}.png').convert('RGB').resize((px(sw), px(sh)), Image.LANCZOS)
            out.paste(shot, (px(x), px(top)))
            draw.rectangle((px(x) - 1, px(top) - 1, px(x + sw), px(top + sh)), outline=LINE, width=2)
            v = m['visit']
            if m['visitInFirstScreen']:
                left = x + ((width - v['w']) / 2) * z
                draw.rounded_rectangle((px(left - 3), px(top + v['top'] * z - 3), px(left + v['w'] * z + 3), px(top + v['bottom'] * z + 3)), radius=px(18 * z), outline=MARK, width=px(3))
            for j, line in enumerate(wrap(draw, caption, px(max(sw, 300)))):
                draw.text((px(x), px(top + sh + 10 + j * 22)), line, font=REG, fill=INK)
            x += sw + GAP
        y += HEAD + tall + FOOT
    out.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).save(HERE / name, optimize=True)
    print(name, out.size, (HERE / name).stat().st_size // 1024, 'KB')


for option, name in [('before', 'before-390.png'), ('A', 'after-A-390.png'), ('B', 'after-B-390.png'), ('C', 'after-C-390.png')]:
    single('off', 'deoksugung', option, 390, name)
    single('off', 'kumho', option, 390, name.replace('-390', '-portrait-390'))
    single('off', 'byeoldo', option, 390, name.replace('-390', '-type3-390'))
single('on', 'deoksugung', 'before', 390, 'before-crowding-on-390.png'); single('on', 'deoksugung', 'A', 390, 'after-A-crowding-on-390.png')
for width in (320, 1280):
    single('off', 'deoksugung', 'before', width, f'before-{width}.png'); single('off', 'deoksugung', 'A', width, f'after-A-{width}.png')

HIDDEN = "'방문 전 확인'이 첫 화면에 안 보임."
sheet('compare.png', "둘러보기 상세 · '방문 전 확인'을 첫 화면에 보이게", "휴대폰 390px 폭, 처음 열었을 때 화면. 주황 테두리가 '방문 전 확인' 자리입니다. 숫자는 화면 맨 위에서부터의 거리(px)이고, 779px부터는 아래 고정 버튼에 가려집니다.", [
    ('가로 사진일 때 (덕수궁)', [
        ('off', 'deoksugung', 'before', 390, '지금', f'{HIDDEN} 782px에서 시작해 공유·지도 버튼 뒤에 숨음.'),
        ('off', 'deoksugung', 'A', 390, '안 A (추천) · 이름 아래 한 줄', '172px. 늘 이름 바로 아래. 사진은 크기 그대로 66px만 내려감.'),
        ('off', 'deoksugung', 'B', 390, '안 B · 방문 정보를 사진 위로', '410px. 방문 정보가 모두 위에 모임. 사진은 304px 내려가 화면 아래쪽에.'),
        ('off', 'deoksugung', 'C', 390, '안 C · 사진 높이 줄이기', '722px. 순서는 그대로지만 버튼과 3px 차이로 겨우 들어감. 사진 양옆에 빈칸.')]),
    ('세로 사진일 때 (금호미술관)', [
        ('off', 'kumho', 'before', 390, '지금', f'{HIDDEN} 1,167px. 한참 내려야 나옴.'),
        ('off', 'kumho', 'A', 390, '안 A (추천) · 이름 아래 한 줄', '172px. 가로 사진과 같은 자리. 운영시간은 지금처럼 내려야 보임.'),
        ('off', 'kumho', 'B', 390, '안 B · 방문 정보를 사진 위로', '410px. 대신 사진은 위쪽 65%만 보임.'),
        ('off', 'kumho', 'C', 390, '안 C · 사진 높이 줄이기', '722px. 사진이 절반 크기(폭 348 → 174px)로 작아짐.')]),
])
sheet('compare-type3.png', '공공누리 3유형 사진 (별도봉) · 자르지 않고 원래 비율 그대로', '세 안 모두 사진을 자르거나 위에 겹치지 않습니다. 주황 테두리는 비교용 표시이며 화면에는 없습니다.', [
    ('가로 사진 (카탈로그의 3유형 사진 6장은 모두 가로)', [
        ('off', 'byeoldo', 'before', 390, '지금', "704px. 제목만 보이고 카드 아래쪽 19px이 버튼 뒤에 가림."),
        ('off', 'byeoldo', 'A', 390, '안 A (추천)', '147px (주소가 없는 장소라 25px 위).'),
        ('off', 'byeoldo', 'B', 390, '안 B', '361px.'), ('off', 'byeoldo', 'C', 390, '안 C', '673px. 가로 3:2 사진은 높이 제한에 걸리지 않아 크기 그대로.')])])
sheet('compare-crowding.png', '혼잡도 스위치를 켰을 때 (덕수궁)', '혼잡도 값은 가짜 자료입니다. 켤 때 함께 넣을 "서울시 실시간 인구 기준" 한 줄(+19px)도 넣어 쟀습니다.', [
    ('첫 화면', [('on', 'deoksugung', 'before', 390, '지금 배치 + 혼잡도 켬', f'{HIDDEN} 867px로 더 밀림. 혼잡도 줄도 782px로 버튼 뒤.'),
              ('on', 'deoksugung', 'A', 390, '안 A + 혼잡도 켬', "172px 그대로. 혼잡도 줄은 848px라 조금 내려야 보임.")])])
sheet('compare-widths.png', '작은 휴대폰(320px)과 컴퓨터(1280px) · 덕수궁', '320px은 높이 640px, 1280px은 높이 900px 화면. 1280px 그림은 절반 크기로 줄였습니다.', [
    ('320px', [('off', 'deoksugung', 'before', 320, '지금', f'{HIDDEN} 749px (버튼 575px부터). 운영시간 글자는 보임.'),
               ('off', 'deoksugung', 'A', 320, '안 A', "172px. 대신 '운영시간' 글자가 버튼 뒤로 밀려 내려야 보임.")]),
    ('1280px', [('off', 'deoksugung', 'before', 1280, '지금', f'{HIDDEN} 1,058px (화면 높이 900px).'), ('off', 'deoksugung', 'A', 1280, '안 A', '172px. 관람료 줄은 화면 아래로 내려감.')])])
