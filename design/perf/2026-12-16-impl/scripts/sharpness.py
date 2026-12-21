"""Side-by-side crop of the p-ark photo region from before/after screenshots + pixel difference statistics.

  python -I -X utf8 sharpness.py <before.png> <after.png> <out.png> <left> <top> <width> <height> [--scale N]
    left/top/width/height are CSS px of the p-ark node (from dom-widths.json); --scale = DPR of the screenshots.
  Writes out.png: [before crop | after crop | |diff| x4] and prints mean / p95 / max absolute difference (0-255, grey)
  and a Laplacian-variance sharpness figure for each crop (higher = more edge detail).
"""
import sys, json
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

def lap_var(img):
    g = img.convert("L").filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=1, offset=128))
    st = ImageStat.Stat(g); return round(st.var[0], 1)

def main(a):
    scale = 1.0
    if "--scale" in a:
        k = a.index("--scale"); scale = float(a[k + 1]); del a[k:k + 2]
    bp, ap, outp = a[0], a[1], a[2]; left, top, w, h = [float(x) for x in a[3:7]]
    box = tuple(int(round(v * scale)) for v in (left, top, left + w, top + h))
    b = Image.open(bp).convert("RGB").crop(box); af = Image.open(ap).convert("RGB").crop(box)
    diff = ImageChops.difference(b, af).convert("L")
    st = ImageStat.Stat(diff); hist = diff.histogram(); total = sum(hist); acc = 0; p95 = 0
    for i, c in enumerate(hist):
        acc += c
        if acc >= total * 0.95: p95 = i; break
    mx = max(i for i, c in enumerate(hist) if c)
    W, H = b.size; pad = 8; label_h = 22
    out = Image.new("RGB", (W * 3 + pad * 4, H + pad * 2 + label_h), (252, 245, 239))
    d = ImageDraw.Draw(out)
    for i, (im, lab) in enumerate([(b, "before"), (af, "after"), (diff.point(lambda v: min(255, v * 4)).convert("RGB"), "|diff| x4")]):
        x = pad + i * (W + pad); out.paste(im, (x, pad + label_h)); d.text((x, 4), lab, fill=(36, 33, 31))
    out.save(outp)
    res = {"crop_box_px": box, "crop_size_px": [W, H], "mean_abs_diff": round(st.mean[0], 2), "p95_abs_diff": p95, "max_abs_diff": mx,
           "laplacian_var_before": lap_var(b), "laplacian_var_after": lap_var(af), "out": outp}
    print(json.dumps(res)); return res

if __name__ == "__main__":
    main(sys.argv[1:])
