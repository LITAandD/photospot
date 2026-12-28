"""낱장 캡처를 나란히 붙여 compare-*.png 를 만든다. 사용: python compose.py (capture.py 다음에)"""
import pathlib

from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
FONT_DIR = HERE / "../../../app/node_modules/@expo-google-fonts/ibm-plex-sans-kr"
BOLD = ImageFont.truetype(str(FONT_DIR / "600SemiBold/IBMPlexSansKR_600SemiBold.ttf"), 17)
REG = ImageFont.truetype(str(FONT_DIR / "400Regular/IBMPlexSansKR_400Regular.ttf"), 14)
INK, MUTED, BG = (36, 33, 31), (102, 93, 86), (237, 230, 224)
W, H, GAP, PAD, HEAD, FOOT = 390, 844, 28, 24, 40, 110


def wrap(draw, text, font, width):
    lines, line = [], ""
    for ch in text:
        if draw.textlength(line + ch, font=font) > width:
            lines.append(line); line = ch.lstrip()
        else:
            line += ch
    return lines + [line] if line else lines


def compose(name, columns):
    out = Image.new("RGB", (PAD * 2 + len(columns) * W + (len(columns) - 1) * GAP, PAD * 2 + HEAD + H + FOOT), BG)
    draw = ImageDraw.Draw(out)
    for i, (file, title, caption) in enumerate(columns):
        x = PAD + i * (W + GAP)
        draw.text((x, PAD), title, font=BOLD, fill=INK)
        shot = Image.open(HERE / file).convert("RGB")
        out.paste(shot, (x, PAD + HEAD))
        draw.rectangle((x - 1, PAD + HEAD - 1, x + W, PAD + HEAD + H), outline=(207, 196, 187))
        for j, line in enumerate(wrap(draw, caption, REG, W)):
            draw.text((x, PAD + HEAD + H + 10 + j * 21), line, font=REG, fill=MUTED)
    out.save(HERE / name)
    print(name, out.size)


compose("compare-place.png", [
    ("before-place-390.png", "지금 (스위치 꺼짐)", "장소 이름 451px · 운영시간 줄 705px(첫 화면 안) · 지도·저장 고정 바 782px."),
    ("plan1-place-390.png", "안 1 · PR 그대로 (실제 캡처)", "혼잡도 카드 2장(350px)이 705px부터. 첫 화면에는 관측 카드 위쪽 66px만 보이고, 운영시간 줄은 1,067px로 362px 밀려 첫 화면 밖."),
    ("after-place-nudge-390.png", "안 2 · 접힌 한 줄 (67px 내린 화면)", "첫 화면은 '지금'과 똑같고, 혼잡도 줄은 운영시간 바로 아래 771px(고정 바 뒤). 67px만 밀면 보임. 운영시간 밀림 0px."),
    ("after-place-alt-390.png", "안 2′ · 한 줄을 PR 위치에", "혼잡도 줄이 첫 화면(705px)에 보이는 대신 운영시간 줄이 66px 밀려 고정 바 뒤(771px)로 숨음."),
])
compose("compare-place-scroll.png", [
    ("plan1-place-scrolled-390.png", "안 1 · 385px 내린 화면 (실제 캡처)", "카드 2장이 늘 펼쳐져 있음. 운영시간 줄은 그 아래 1,067px."),
    ("after-place-open-390.png", "안 2 · 줄을 눌러 펼친 화면", "PR 카드 2장의 글·출처·한계 안내를 한 카드 안에 그대로. 붐빔 정도는 글('약간 붐빔', '4단계 중 3단계')로. 펼친 높이 395px."),
])
compose("compare-browse.png", [
    ("before-browse-390.png", "지금 (스위치 꺼짐)", "날짜·거리 줄 다음 '방문 전 확인' 580px(첫 화면 안). 공유·지도 열기 고정 바 788px."),
    ("plan1-browse-390.png", "안 1 · PR 그대로 (실제 캡처)", "관측 카드 580~736px, 전망 카드 748px부터 일부. '방문 전 확인'은 942px로 362px 밀려 첫 화면 밖."),
    ("after-browse-390.png", "안 2 · 접힌 한 줄", "혼잡도 줄 580~634px. '방문 전 확인'은 646px로 66px만 밀려 첫 화면 안에 남음."),
])
compose("compare-browse-scroll.png", [
    ("plan1-browse-scrolled-390.png", "안 1 · 256px 내린 화면 (실제 캡처)", "카드 2장(350px)이 늘 펼쳐져 있음."),
    ("after-browse-open-390.png", "안 2 · 줄을 눌러 펼친 화면", "장소 상세와 같은 내용·모양. 펼친 높이 395px."),
])
