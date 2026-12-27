"""capture.py 가 만든 2배 해상도 그림으로 낱장(before-*.png, after-*.png)과 비교 그림(compare-*.png)을 만든다.
사용: python compose.py <2배 그림 폴더> <IBM Plex Sans KR 글꼴이 있는 폴더(app/node_modules/@expo-google-fonts/ibm-plex-sans-kr)>
주황 테두리 = 달라지는 곳. 숫자는 화면 맨 위에서부터의 거리(px)."""
import json
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
BIG, FONTS = map(pathlib.Path, sys.argv[1:3])
DATA = json.loads((HERE / 'measurements.json').read_text(encoding='utf-8'))['screens']
K = 1.5                                         # 비교 그림 배율 (휴대폰 화면 기준)
px = lambda v: round(v * K)
font = lambda name, size: ImageFont.truetype(str(next(FONTS.rglob(f'*{name}.ttf'))), px(size))
H1, H2, BOLD, REG = font('600SemiBold', 26), font('600SemiBold', 20), font('600SemiBold', 17), font('400Regular', 15)
INK, MUTED, BG, LINE, MARK, MARK_INK = (36, 33, 31), (102, 93, 86), (241, 233, 226), (141, 129, 120), (254, 114, 53), (159, 55, 18)
GAP, PAD, HEAD = 34, 30, 36


def wrap(draw, text, width):
    lines = []
    for part in text.split('\n'):
        line = ''
        for word in part.split(' '):
            trial = f'{line} {word}'.strip()
            if draw.textlength(trial, font=REG) > width and line:
                lines.append(line); line = word
            else:
                line = trial
        lines.append(line)
    return lines


def shot(name, width, part, crop=None):
    """2배 그림에서 (top, height) 만큼(없으면 전체)을 잘라 CSS px 크기로 알려준다."""
    image = Image.open(BIG / f'{name}-{width}-{part}.png').convert('RGB')
    top, height = crop or (0, image.height / 2)
    top = max(0, min(top, image.height / 2 - height)) if crop else 0
    height = min(height, image.height / 2 - top)                 # 화면이 더 짧으면 있는 만큼만 (빈 곳을 검게 채우지 않음)
    return image.crop((0, round(top * 2), image.width, round((top + height) * 2))), top, height


def single(name, width, part, out, crop=None):
    image, _, height = shot(name, width, part, crop)
    image.resize((width, round(height)), Image.LANCZOS).save(HERE / out, optimize=True)


def sheet(out, title, sub, rows):
    """rows: [(줄 제목, [칸])]. 칸 = dict(name, width, part, crop, label, caption, marks=[측정 상자], limit=첫 화면 끝 px)"""
    zoom = lambda c: 0.5 if c['width'] == 1280 else 1
    cells = [[(c, *shot(c['name'], c['width'], c.get('part', 'first'), c.get('crop'))) for c in cols] for _, cols in rows]
    probe = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    foot = lambda c: 14 + 22 * len(wrap(probe, c['caption'], px(max(c['width'] * zoom(c), 300))))
    w = max(sum(c['width'] * zoom(c) for c, *_ in line) + GAP * (len(line) - 1) for line in cells) + PAD * 2
    heights = [44 + HEAD + max(h * zoom(c) for c, _, _, h in line) + max(foot(c) for c, *_ in line) + 18 for line in cells]
    canvas = Image.new('RGB', (px(w), px(PAD * 2 + 76 + sum(heights))), BG); draw = ImageDraw.Draw(canvas)
    draw.text((px(PAD), px(PAD - 8)), title, font=H1, fill=INK)
    for j, line in enumerate(wrap(draw, sub, px(w - PAD * 2))):
        draw.text((px(PAD), px(PAD + 30 + j * 22)), line, font=REG, fill=MUTED)
    y = PAD + 76
    for (heading, _), line, row_height in zip(rows, cells, heights):
        draw.text((px(PAD), px(y)), heading, font=H2, fill=MARK_INK)
        x, top = PAD, y + 44 + HEAD
        for c, image, offset, height in line:
            z = zoom(c); sw, sh = c['width'] * z, height * z
            draw.text((px(x), px(top - HEAD)), c['label'], font=BOLD, fill=INK)
            canvas.paste(image.resize((px(sw), px(sh)), Image.LANCZOS), (px(x), px(top)))
            draw.rectangle((px(x) - 1, px(top) - 1, px(x + sw), px(top + sh)), outline=LINE, width=2)
            for box in c.get('marks', []):
                if not box or box['bottom'] - offset < 0 or box['top'] - offset > height:
                    continue
                small = box['bottom'] - box['top'] < 30                    # 글자 한 줄을 두를 때는 모서리를 덜 둥글게 해 글자를 덮지 않게
                pad, side, radius = (2, 5, 5) if small else (4, 4, 12)
                draw.rounded_rectangle((px(x + (box['left'] - side) * z), px(top + (box['top'] - offset - pad) * z), px(x + (box['left'] + box['w'] + side) * z), px(top + (box['bottom'] - offset + pad) * z)),
                                       radius=px(radius * z), outline=MARK, width=max(3, px(2.5 * z)))
            if c.get('limit') and offset <= c['limit'] <= offset + height:
                ly = px(top + (c['limit'] - offset) * z)
                for dx in range(px(x) - 14, px(x + sw) + 14, 18):         # 화면 글자를 가리지 않게 글자 없이 점선만, 양옆으로 조금 나오게
                    draw.line((dx, ly, min(dx + 10, px(x + sw) + 14), ly), fill=MARK_INK, width=3)
            for j, text in enumerate(wrap(draw, c['caption'], px(max(sw, 300)))):
                draw.text((px(x), px(top + sh + 10 + j * 22)), text, font=REG, fill=INK)
            x += sw + GAP
        y += row_height
    canvas.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).save(HERE / out, optimize=True)
    print(out, canvas.size, (HERE / out).stat().st_size // 1024, 'KB')


first = lambda key: DATA[key]['first']
full = lambda key: DATA[key]['full']
cell = lambda name, width, label, caption, **more: dict(name=name, width=width, label=label, caption=caption, **more)
end = lambda key: (full(key)['list']['bottom'] - 560, 844)          # 목록 끝이 보이게 자를 자리

# ---------- 낱장 ----------
single('list-before', 390, 'first', 'before-list-390.png'); single('list-before', 1280, 'first', 'before-list-1280.png')
single('list-ga', 390, 'first', 'after-list-ga-390.png'); single('list-na', 390, 'full', 'after-list-na-end-390.png', end('list-na-390'))
single('list-gana', 390, 'first', 'after-list-gana-390.png'); single('list-gana', 1280, 'first', 'after-list-gana-1280.png')
single('detail-before-folk', 390, 'full', 'before-detail-390.png'); single('detail-full-folk', 390, 'full', 'after-detail-390.png')
single('detail-partial-seongyo', 390, 'full', 'after-detail-partial-390.png'); single('detail-empty-tea', 390, 'full', 'after-detail-empty-390.png')
single('detail-before-folk', 1280, 'full', 'before-detail-1280.png'); single('detail-full-folk', 1280, 'full', 'after-detail-1280.png')

# ---------- 1. 둘러보기 범위 ----------
b, ga, na, gana = first('list-before-390'), first('list-ga-390'), first('list-na-390'), first('list-gana-390')
sheet('compare-list.png', '둘러보기 · 더 많은 장소 보기 (처음 화면)', '휴대폰 390 × 844. 주황 테두리가 달라지는 곳입니다. 정렬(사진 있는 곳 → 휴무 아닌 곳 → 거리순)과 카드 모양은 그대로입니다.', [
    ('서울을 골랐을 때', [
        cell('list-before', 390, '지금', f"종로·북촌 기준점 주변 12곳만 보입니다. 이 5km 안에 사진 있는 곳은 112곳입니다. 첫 장소 이름 {b['firstName']['bottom']}px."),
        cell('list-ga', 390, '(가) 구역 고르기', f"도시 아래에 구역 칩 한 줄(옆으로 넘김). 홍대·연남을 고른 모습. 목록이 {ga['firstName']['bottom'] - b['firstName']['bottom']}px 내려가 첫 장소 이름 {ga['firstName']['bottom']}px.", marks=[ga['areas']]),
        cell('list-na', 390, '(나) 더 보기', '처음 화면은 개수 글자만 달라집니다(112곳 중 12곳). 버튼은 목록 끝에 있습니다.', marks=[na['count']]),
        cell('list-gana', 390, '(가+나) 권장', '구역 칩 + 개수 글자. 목록 끝에 더 보기 버튼.', marks=[gana['areas'], gana['count']]),
    ])])
sheet('compare-list-end.png', '둘러보기 · 목록 끝 ((나) 더 보기)', '휴대폰 390px, 목록을 끝까지 내린 모습. 버튼은 화면에 이미 있는 테두리 버튼과 같은 모양입니다(높이 48px).', [
    ('12곳 아래에 이어 보기', [
        cell('list-before', 390, '지금', '12번째 카드 다음에 바로 맞춤 추천 안내가 나옵니다.', part='full', crop=end('list-before-390')),
        cell('list-na', 390, '(나) 처음', "안내 한 줄과 '12곳 더 보기' 버튼.", part='full', crop=end('list-na-390'), marks=[full('list-na-390')['more']]),
        cell('list-na-24', 390, '(나) 한 번 누른 뒤', '같은 순서로 13~24번째가 이어 붙고, 숫자가 24곳으로 바뀝니다.', part='full', crop=end('list-na-24-390'), marks=[full('list-na-24-390')['more']]),
        cell('list-na-end', 390, '(나) 끝까지 본 뒤 · 부산 해운대', '사진 있는 21곳을 다 보면 버튼이 사라집니다. 사진 없는 곳으로는 넘어가지 않습니다.', part='full', crop=end('list-na-end-390'), marks=[full('list-na-end-390')['more']]),
    ])])
wrapped = first('list-ga-wrap-390')
sheet('compare-list-chips.png', '둘러보기 · (가) 구역 칩과 가공 금지 사진', '휴대폰 390px. 칩은 화면에 이미 있는 도시 칩과 같은 모양(높이 44px)입니다.', [
    ('구역 칩 줄의 두 가지 모양 / 목록 안의 공공누리 3유형 사진', [
        cell('list-ga', 390, '한 줄, 옆으로 넘김 (시안 기본)', f"홈의 '장소 종류' 칩과 같은 방식. 목록이 52px만 내려갑니다. 첫 장소 이름 {ga['firstName']['bottom']}px.", marks=[ga['areas']]),
        cell('list-ga-wrap', 390, '줄바꿈 (대안)', f"일곱 구역이 다 보이지만 세 줄(148px). 첫 장소 이름 {wrapped['firstName']['bottom']}px로 첫 화면 끝에 걸립니다.", marks=[wrapped['areas']]),
        cell('list-ga', 390, '홍대·연남 목록 1~3번째', '우물집 홍대(CC BY-ND), 더블유오앤·시도 플레이스(공공누리 제3유형). 지금 규칙대로 자르지 않고 좌우 여백을 두며, 사진 위에 아무것도 겹치지 않습니다.', part='full', crop=(full('list-ga-390')['heading']['top'] - 14, 1010)),
    ])])
b12, g12 = first('list-before-1280'), first('list-gana-1280')
sheet('compare-list-1280.png', '둘러보기 · 데스크톱 1280px', '1280 × 900을 절반 크기로 줄인 그림. 넓은 화면에서는 구역 칩을 줄바꿈으로 둡니다(본문 폭 636px에 두 줄).', [
    ('서울을 골랐을 때', [
        cell('list-before', 1280, '지금 (처음 화면)', f"첫 장소 이름 {b12['firstName']['bottom']}px."),
        cell('list-gana', 1280, '(가+나) 권장 (처음 화면)', f"구역 칩 두 줄(96px). 첫 장소 이름 {g12['firstName']['bottom']}px.", marks=[g12['areas'], g12['count']]),
        cell('list-gana', 1280, '(가+나) 목록 끝', '2열 목록 아래에 안내 한 줄과 더 보기 버튼.', part='full', crop=(full('list-gana-1280')['list']['bottom'] - 620, 900), marks=[full('list-gana-1280')['more']]),
    ])])

# ---------- 2. 상세 정보 배치 ----------
bf, ff, af = full('detail-before-folk-390'), full('detail-full-folk-390'), full('detail-alt-folk-390')
visit = lambda m: {**m['visitInfo']}
sheet('compare-detail.png', '둘러보기 상세 · 장소 정보 넣기', '휴대폰 390px, 화면을 내린 모습. 붉은 점선은 처음 열었을 때 보이는 끝(779px, 그 아래는 공유·지도 버튼에 가려짐)입니다. 국립민속박물관의 소개·주소·이용시간·쉬는 날·요금 값은 배치를 보이기 위한 예시 값입니다.', [
    ('국립민속박물관', [
        cell('detail-before-folk', 390, '지금', "장소 설명과 주소가 없고 '운영시간 확인 필요 · 관람료 확인 필요'만 보입니다.", part='full', crop=(0, 1250), limit=779),
        cell('detail-full-folk', 390, '후 (권장)', f"이름 아래 주소 → 사진 → 방문 전 확인({ff['visitCheck']['top']}px) → 방문 정보 카드에 이용시간·쉬는 날·요금 세 줄({ff['rows']['top']}~{ff['rows']['bottom']}px, 첫 화면 안)과 그 아래 출처·확인일 → '장소 소개' 카드.",
             part='full', crop=(0, 1250), limit=779, marks=[ff['address'], visit(ff), ff['intro']]),
        cell('detail-alt-folk', 390, '후 · 소개를 이름 아래에 (대안)', f"소개 두 줄이 처음부터 보이지만 방문 전 확인이 {af['visitCheck']['top']}px로 50px 더 내려가고, 요금 줄({af['rows']['bottom']}px)이 첫 화면 끝에 걸립니다.",
             part='full', crop=(0, 1250), limit=779, marks=[af['intro'], visit(af)]),
    ])])
ps, et = full('detail-partial-seongyo-390'), full('detail-empty-tea-390')
sheet('compare-detail-states.png', '둘러보기 상세 · 정보가 덜 있을 때', "휴대폰 390px, 붉은 점선은 첫 화면 끝(779px). 강릉선교장의 소개·주소는 저장소에 이미 있는 실제 값입니다. 티테라피 사진은 공공누리 제3유형이라 지금처럼 자르지 않고, 위에 아무것도 겹치지 않습니다.", [
    ('소개·주소만 있는 곳 (강릉선교장) / 아무 정보도 없는 곳 (티테라피)', [
        cell('detail-before-seongyo', 390, '강릉선교장 · 지금', '주소는 있지만 소개가 없습니다.', part='full', crop=(0, 960), limit=779),
        cell('detail-partial-seongyo', 390, '강릉선교장 · 후', "방문 정보는 큰 '확인 필요' 두 줄 대신 문장 하나로 줄고, '장소 소개' 카드에 출처·확인일이 붙습니다.", part='full', crop=(0, 960), limit=779, marks=[visit(ps), ps['intro']]),
        cell('detail-before-tea', 390, '티테라피 · 지금', '사진과 확인 필요 문구뿐입니다.', part='full', crop=(0, 960), limit=779),
        cell('detail-empty-tea', 390, '티테라피 · 후 (정보 없음)', "주소 줄과 '장소 소개' 카드는 없는 채로 두고, 방문 정보는 문장 하나로 보입니다. 빈칸이나 '-'는 두지 않습니다.", part='full', crop=(0, 960), limit=779, marks=[visit(et)]),
    ])])
f12, e12 = full('detail-full-folk-1280'), full('detail-empty-tea-1280')
sheet('compare-detail-1280.png', '둘러보기 상세 · 데스크톱 1280px', '절반 크기로 줄인 그림. 본문 폭(636px)과 한 줄 배치는 지금과 같습니다. 붉은 점선은 1280 × 900에서 처음 보이는 끝입니다.', [
    ('국립민속박물관(예시 값) / 정보가 없는 곳', [
        cell('detail-before-folk', 1280, '지금', "방문 전 확인 704px. '운영시간 확인 필요'는 첫 화면 끝에 걸립니다.", part='full', crop=(0, 1560), limit=900),
        cell('detail-full-folk', 1280, '후 (권장)', f"주소 한 줄만큼 25px 내려갑니다. 이용시간 줄은 {f12['rows']['top']}px에서 시작해 요금 줄({f12['rows']['bottom']}px)은 조금 내려야 보입니다.", part='full', crop=(0, 1560), limit=900, marks=[f12['address'], visit(f12), f12['intro']]),
        cell('detail-empty-tea', 1280, '후 · 정보 없음 (티테라피, 3유형 사진)', '사진은 원래 비율 그대로입니다.', part='full', crop=(0, 1560), limit=900, marks=[visit(e12)]),
    ])])
