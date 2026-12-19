"""Render an Evenform carousel (1080x1350 PNG slides) from a JSON post file.

Usage: python engine/render_carousel.py content/queue/c001.json out/c001
Words wrapped in *asterisks* are drawn in sage.
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1350
MARGIN = 96

with open(os.path.join(ROOT, "brand", "brand.json"), encoding="utf-8") as f:
    BRAND = json.load(f)
C = BRAND["colors"]


def font(weight, size):
    return ImageFont.truetype(os.path.join(ROOT, BRAND["fonts"][weight]), size)


def tokens(text):
    """Split text into (word, highlighted) tokens; *word word* = sage."""
    out = []
    for part in re.split(r"(\*[^*]+\*)", text):
        if not part:
            continue
        hl = part.startswith("*") and part.endswith("*")
        for w in [x for x in part.strip("*").split(" ") if x]:
            out.append((w, hl))
    return out


def wrap(draw, text, fnt, max_w):
    lines, line = [], []
    for tok in tokens(text):
        trial = " ".join(w for w, _ in line + [tok])
        if line and draw.textlength(trial, font=fnt) > max_w:
            lines.append(line)
            line = [tok]
        else:
            line.append(tok)
    if line:
        lines.append(line)
    return lines


def draw_rich(draw, xy, text, fnt, max_w, color, hl_color, line_gap=1.18, dry=False):
    x0, y = xy
    asc, desc = fnt.getmetrics()
    lh = int((asc + desc) * line_gap)
    space = draw.textlength(" ", font=fnt)
    for line in wrap(draw, text, fnt, max_w):
        x = x0
        for w, hl in line:
            if not dry:
                draw.text((x, y), w, font=fnt, fill=hl_color if hl else color)
            x += draw.textlength(w, font=fnt) + space
        y += lh
    return y


def fit_font(draw, text, weight, max_w, max_h, start, minimum, gap=1.18):
    size = start
    while size > minimum:
        fnt = font(weight, size)
        asc, desc = fnt.getmetrics()
        h = len(wrap(draw, text, fnt, max_w)) * int((asc + desc) * gap)
        if h <= max_h:
            return fnt
        size -= 4
    return font(weight, minimum)


def frame(draw, idx, total):
    # logo: EVENFORM + sage dot
    lf = font("black", 34)
    draw.text((MARGIN, 80), "EVENFORM", font=lf, fill=C["text"])
    dot_x = MARGIN + draw.textlength("EVENFORM", font=lf)
    draw.text((dot_x, 80), ".", font=lf, fill=C["sage"])
    # counter
    cf = font("medium", 28)
    label = f"{idx}/{total}"
    draw.text((W - MARGIN - draw.textlength(label, font=cf), 84), label, font=cf, fill=C["muted"])
    # footer line + handle
    draw.line([(MARGIN, H - 130), (W - MARGIN, H - 130)], fill=C["line"], width=2)
    hf = font("medium", 26)
    draw.text((MARGIN, H - 102), BRAND["handle"], font=hf, fill=C["muted"])


def swipe(draw, text="Swipe"):
    f = font("semibold", 28)
    label = f"{text}  \u2192"
    draw.text((W - MARGIN - draw.textlength(label, font=f), H - 104), label, font=f, fill=C["sage"])


def new_slide():
    img = Image.new("RGB", (W, H), C["bg"])
    return img, ImageDraw.Draw(img)


def render(post, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    slides = post["slides"]
    total = len(slides) + 2
    paths = []
    max_w = W - 2 * MARGIN

    # 1. hook
    img, d = new_slide()
    frame(d, 1, total)
    hook_f = fit_font(d, post["hook"], "black", max_w, 640, 112, 64, gap=1.08)
    hh = draw_rich(d, (0, 0), post["hook"], hook_f, max_w, "", "", 1.08, dry=True)
    sh = draw_rich(d, (0, 0), post.get("subhook", ""), font("medium", 40), max_w, "", "", 1.3, dry=True) + 80 if post.get("subhook") else 0
    top = max(220, (200 + (H - 160)) // 2 - (hh + sh) // 2 - 40)
    y = draw_rich(d, (MARGIN, top), post["hook"], hook_f, max_w, C["text"], C["sage"], 1.08)
    if post.get("subhook"):
        d.line([(MARGIN, y + 40), (MARGIN + 80, y + 40)], fill=C["sage"], width=6)
        draw_rich(d, (MARGIN, y + 80), post["subhook"], font("medium", 40), max_w, C["muted"], C["sage"], 1.3)
    swipe(d)
    paths.append(img)

    # 2..n content
    for i, s in enumerate(slides, start=1):
        img, d = new_slide()
        frame(d, i + 1, total)
        num = f"{i:02d}"
        t_f = fit_font(d, s["title"], "bold", max_w, 260, 72, 48, gap=1.12)
        b_f = fit_font(d, s["body"], "regular", max_w, 520, 46, 32, gap=1.4)
        th = draw_rich(d, (0, 0), s["title"], t_f, max_w, "", "", 1.12, dry=True)
        bh = draw_rich(d, (0, 0), s["body"], b_f, max_w, "", "", 1.4, dry=True)
        block = 150 + th + 50 + bh
        top = max(200, (200 + (H - 160)) // 2 - block // 2)
        d.text((MARGIN, top), num, font=font("black", 120), fill=C["sage"])
        y = draw_rich(d, (MARGIN, top + 170), s["title"], t_f, max_w, C["text"], C["sage"], 1.12)
        draw_rich(d, (MARGIN, y + 50), s["body"], b_f, max_w, "#C9C9C4", C["sage"], 1.4)
        swipe(d, "Next")
        paths.append(img)

    # last: CTA
    cta = post["cta"]
    img, d = new_slide()
    frame(d, total, total)
    t_f = fit_font(d, cta["title"], "black", max_w, 360, 84, 56, gap=1.1)
    y = draw_rich(d, (MARGIN, 300), cta["title"], t_f, max_w, C["text"], C["sage"], 1.1)
    y = draw_rich(d, (MARGIN, y + 50), cta["body"], font("regular", 42), max_w, "#C9C9C4", C["sage"], 1.4)
    # keyword box
    kw = f"Comment  {BRAND['cta_keyword']}"
    kf = font("black", 56)
    tw = d.textlength(kw, font=kf)
    box_y = y + 80
    d.rounded_rectangle([MARGIN, box_y, MARGIN + tw + 96, box_y + 130], radius=22, fill=C["sage"])
    d.text((MARGIN + 48, box_y + 32), kw, font=kf, fill=C["bg"])
    if cta.get("note"):
        draw_rich(d, (MARGIN, box_y + 180), cta["note"], font("medium", 32), max_w, C["muted"], C["sage"], 1.35)
    paths.append(img)

    files = []
    for n, im in enumerate(paths, start=1):
        # Instagram's publishing API accepts JPEG only
        p = os.path.join(out_dir, f"{n:02d}.jpg")
        im.save(p, "JPEG", quality=95, subsampling=0)
        files.append(p)
    return files


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        post = json.load(f)
    for p in render(post, sys.argv[2]):
        print(p)
