"""전·후 캡처 픽셀 비교: 같은 이름의 PNG를 짝지어 다른 픽셀 수·비율을 센다(Pillow).

  python -I -X utf8 pixel-diff.py <beforeDir> <afterDir> [출력 json]
크기가 다르면 'size' 로 적고(비교 불가), 같으면 differing pixels / total.
"""
import json, os, sys
from PIL import Image, ImageChops

before, after = sys.argv[1], sys.argv[2]
rows = []
for name in sorted(n for n in os.listdir(before) if n.endswith(".png")):
    a, b = os.path.join(before, name), os.path.join(after, name)
    if not os.path.exists(b):
        rows.append({"file": name, "result": "missing-after"}); continue
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if ia.size != ib.size:
        rows.append({"file": name, "result": "size", "before": ia.size, "after": ib.size}); continue
    diff = ImageChops.difference(ia, ib).convert("L").point(lambda v: 255 if v else 0)
    changed = sum(1 for v in diff.getdata() if v)
    total = ia.size[0] * ia.size[1]
    rows.append({"file": name, "result": "same" if changed == 0 else "diff", "changed_pixels": changed, "total_pixels": total,
                 "changed_pct": round(changed * 100 / total, 3), "size": ia.size})
for r in rows:
    print(r)
if len(sys.argv) > 3:
    json.dump(rows, open(sys.argv[3], "w", encoding="utf8"), ensure_ascii=False, indent=1)
