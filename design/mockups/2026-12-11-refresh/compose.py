"""전·후 비교 이미지 합성. compare-<screen>.png (첫 화면 나란히) · compare-<screen>-full.png (전체 길이 나란히, 축소)"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SHOTS = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
FONT = None
for cand in [r"C:\Windows\Fonts\malgunbd.ttf", r"C:\Windows\Fonts\malgun.ttf"]:
    if Path(cand).exists(): FONT = cand; break
def font(size): return ImageFont.truetype(FONT, size) if FONT else ImageFont.load_default()

def panel(img, label, sub, width, scale=1.0):
    im = Image.open(img).convert("RGB")
    if scale != 1.0: im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    cap_h = 110
    out = Image.new("RGB", (width, cap_h + im.height), "#F3EFEA")
    d = ImageDraw.Draw(out)
    d.text((16, 18), label, fill="#24211F", font=font(40))
    d.text((16, 70), sub, fill="#665D56", font=font(24))
    out.paste(im, ((width - im.width) // 2, cap_h))
    return out

def compose(name, items, scale=1.0, suffix=""):
    panels = [panel(SHOTS / f, lab, sub, int(780 * scale) + 32, scale) for f, lab, sub in items]
    h = max(p.height for p in panels); gap = 24
    sheet = Image.new("RGB", (sum(p.width for p in panels) + gap * (len(panels) - 1), h), "#D9D2CB")
    x = 0
    for p in panels: sheet.paste(p, (x, 0)); x += p.width + gap
    sheet.save(OUT / f"compare-{name}{suffix}.png", optimize=True)
    print("compare", name + suffix, sheet.size)

compose("home", [("before-home.png", "전 · 지금 홈", "첫 추천 카드가 789px 아래 (첫 화면 밖)"),
                 ("after-home-A-fold.png", "후 · A안", "사진 중심 세로 카드 · 첫 카드 ~340px"),
                 ("after-home-B-fold.png", "후 · B안", "가로 카드 유지 · 첫 카드 ~360px")])
compose("browse", [("before-browse.png", "전 · 지금 둘러보기", "안내문 3줄 뒤 첫 카드 456px"),
                   ("after-browse-A-fold.png", "후 · A안", "사진 카드 · 안내문은 링크로"),
                   ("after-browse-B-fold.png", "후 · B안", "가로 카드 · 안내문은 링크로")])
compose("place", [("before-place.png", "전 · 지금 장소 상세", "장소 이름 802px · 저장·지도 4064px"),
                  ("after-place-A-fold.png", "후 · A안", "이름 ~450px · 지도·저장 고정 바"),
                  ("after-place-B-fold.png", "후 · B안", "이름 ~450px · 지도·저장·공유 바로 아래")])
compose("saved", [("before-saved.png", "전 · 지금 저장", "가로 카드 1열 · 큰 버튼 2개"),
                  ("after-saved-fold.png", "후 · 공통", "2열 사진 타일 · 비우기는 글자 링크")])
compose("settings", [("before-settings.png", "전 · 지금 설정", "같은 폭 버튼 9개가 세로로"),
                     ("after-settings-fold.png", "후 · 공통", "목록 행으로 묶음")])
# 전체 길이 비교 (축소)
compose("home", [("before-home-full.png", "전 · 홈 전체", "6377px"), ("after-home-A-full.png", "후 · A안 전체", "카드 6개 기준 ~1900px"), ("after-home-B-full.png", "후 · B안 전체", "카드 6개 기준 ~1310px")], scale=0.35, suffix="-full")
compose("place", [("before-place-full.png", "전 · 상세 전체", "4238px"), ("after-place-A-full.png", "후 · A안 전체", "~1500px"), ("after-place-B-full.png", "후 · B안 전체", "~1750px")], scale=0.35, suffix="-full")
compose("settings", [("before-settings-full.png", "전 · 설정 전체", "1623px"), ("after-settings-full.png", "후 · 공통 전체", "~950px")], scale=0.5, suffix="-full")
