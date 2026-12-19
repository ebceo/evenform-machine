"""Faceless B-roll Reel: real colour stock clips (Pixabay) that show what is being said,
a calm narrator, premium animated captions, punch-in zooms and whooshes on the cuts.

Usage: python engine/render_broll.py content/queue/r002.json media/r002
Needs PIXABAY_API_KEY. Local test without network: REEL_FAKE_TTS=1 REEL_FAKE_BROLL=1
"""
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import wave

import cv2
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT  # noqa: E402
from render_carousel import BRAND, C, font  # noqa: E402
from render_reel import SR, _pop, _whoosh, ease, mix, speak  # noqa: E402

W, H, FPS = 1080, 1920, 30
CACHE = os.path.join(ROOT, ".cache", "broll")
SAGE = "#B5D3A8"          # a brighter sage so it reads on top of video
CAP_Y = 1250              # centre line of the captions
HEAD_BOTTOM = 470


# ------------------------------------------------------------------ stock footage
BLOCK_TAGS = {"woman", "women", "girl", "girls", "female", "lady", "model", "sexy", "bikini", "lingerie", "beauty",
              "fashion", "dance", "dancing", "party", "wine", "beer", "alcohol", "cocktail", "bar", "kiss", "couple",
              "romance", "love", "fitness girl", "yoga", "swimsuit", "body", "skin", "makeup", "hair",
              "prayer", "praying", "church", "altar", "cross", "jesus", "christian", "christmas", "buddha", "temple",
              "worship", "religion", "spirituality", "idol", "statue", "pointing", "reaction", "surprise"}
STOP = {"a", "an", "the", "in", "on", "at", "of", "with", "and", "to", "for", "your", "night", "morning"}


def _fits(hit, query):
    tags = {t.strip().lower() for t in hit.get("tags", "").split(",")}
    words = set(" ".join(tags).split())
    if tags & BLOCK_TAGS or words & BLOCK_TAGS:
        return -1
    want = [w for w in query.lower().split() if w not in STOP]
    return sum(1 for w in want if w in words or w.rstrip("s") in words)


def pixabay(query, used):
    """Best unused clip that matches the query's tags (no people-centred or off-brand clips): vertical first."""
    if os.environ.get("REEL_FAKE_BROLL"):
        return None
    key = os.environ.get("PIXABAY_API_KEY", "")
    r = requests.get("https://pixabay.com/api/videos/", timeout=30, params={
        "key": key, "q": query[:100], "per_page": 50, "safesearch": "true", "video_type": "film"})
    r.raise_for_status()
    hits = [h for h in r.json().get("hits", []) if str(h["id"]) not in used and h.get("duration", 0) >= 3]
    scored = [(_fits(h, query), h) for h in hits]
    words = [w for w in query.split() if w.lower() not in STOP]
    need = min(2, len(words))
    good = [(sc, h) for sc, h in scored if sc >= need]
    if not good:
        if len(words) > 1:  # loosen: drop the first word (keep the noun, usually last)
            return pixabay(" ".join(words[1:]), used)
        return None

    def rank(item):
        sc, h = item
        v = h["videos"]
        best = v["large"] if v.get("large", {}).get("url") else v["medium"]
        return (sc, best["height"] > best["width"], min(best["height"], 1920), -hits.index(h))

    sc, h = max(good[:15], key=rank)
    v = h["videos"]
    best = v["large"] if v.get("large", {}).get("url") else v["medium"]
    used.add(str(h["id"]))
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"px_{h['id']}.mp4")
    if not os.path.exists(path):
        with requests.get(best["url"], stream=True, timeout=120) as d:
            d.raise_for_status()
            with open(path, "wb") as f:
                for chunk in d.iter_content(1 << 20):
                    f.write(chunk)
    return {"path": path, "duration": h.get("duration", 0), "id": h["id"], "user": h.get("user", ""),
            "tags": h.get("tags", "")}


def clip_frames(clip, n, seed):
    """Decode n frames of the clip, covered and cropped to 1080x1920, colour graded."""
    if clip is None:  # offline test: a moving gradient
        base = np.zeros((H, W, 3), np.uint8)
        hue = seed * 37 % 180
        for i in range(n):
            f = base.copy()
            f[:] = cv2.cvtColor(np.uint8([[[hue, 90, 90 + (i % 60)]]]), cv2.COLOR_HSV2BGR)[0, 0]
            yield f
        return
    start = 0.0
    if clip["duration"] > n / FPS + 1.5:
        start = (int(hashlib.md5(str(seed).encode()).hexdigest(), 16) % 100) / 100 * (clip["duration"] - n / FPS - 1)
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},"
          "eq=contrast=1.06:saturation=1.12:brightness=0.005,vignette=angle=PI/5")
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-stream_loop", "-1", "-ss", f"{start:.2f}",
                          "-i", clip["path"], "-an", "-vf", vf, "-frames:v", str(n),
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    size, last = W * H * 3, None
    for _ in range(n):
        buf = p.stdout.read(size)
        if len(buf) == size:
            last = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        yield last if last is not None else np.zeros((H, W, 3), np.uint8)
    p.stdout.close()
    p.wait()


def zoom(frame, z):
    if abs(z - 1) < 1e-3:
        return frame
    m = np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]])
    return cv2.warpAffine(frame, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


# ------------------------------------------------------------------ text layers (RGBA, premultiplied for fast blending)
def rgba_to_layer(img):
    a = np.asarray(img, np.float32)
    alpha = a[..., 3:4] / 255.0
    rgb = a[..., [2, 1, 0]] * alpha  # BGR, premultiplied
    return rgb, alpha


def blend(frame, layer, x, y, opacity=1.0):
    rgb, alpha = layer
    h, w = alpha.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    sx, sy = x0 - x, y0 - y
    roi = frame[y0:y1, x0:x1].astype(np.float32)
    a = alpha[sy:sy + y1 - y0, sx:sx + x1 - x0] * opacity
    c = rgb[sy:sy + y1 - y0, sx:sx + x1 - x0] * opacity
    frame[y0:y1, x0:x1] = (c + roi * (1 - a)).clip(0, 255).astype(np.uint8)


def text_img(tokens, size_n, size_e):
    """tokens: [(word, emphasis)]. White bold words, emphasis bigger in sage, dark stroke + soft shadow."""
    fn, fe = font("black", size_n), font("black", size_e)
    meas = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    space = meas.textlength(" ", font=fn) * 0.9
    widths = [meas.textlength(w, font=fe if e else fn) for w, e in tokens]
    tw = int(sum(widths) + space * (len(tokens) - 1)) + 60
    th = int(size_e * 1.5) + 40
    img = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(img), ImageDraw.Draw(shadow)
    x, base = 30, 20 + size_e  # common baseline
    for (w, e), wd in zip(tokens, widths):
        f = fe if e else fn
        asc = f.getmetrics()[0]
        ds.text((x + 4, base - asc + 8), w, font=f, fill=(0, 0, 0, 170))
        d.text((x, base - asc), w, font=f, fill=SAGE if e else "#FFFFFF",
               stroke_width=5, stroke_fill=(10, 10, 10, 235))
        x += wd + space
    shadow = shadow.filter(ImageFilter.GaussianBlur(9))
    return Image.alpha_composite(shadow, img)


def chunks(words, emphasis, max_words=3, max_chars=16):
    """Group words into 1-3 word caption lines; break after sentence ends; emphasis words get their own weight."""
    emph = {re.sub(r"[^a-z0-9']", "", w.lower()) for e in emphasis for w in e.split()}
    out, cur = [], []
    for i, (s, e, w) in enumerate(words):
        clean = re.sub(r"[^A-Za-z0-9'%$-]", "", w)
        if not clean:
            continue
        tok = (clean, re.sub(r"[^a-z0-9']", "", clean.lower()) in emph, s, e)
        chars = sum(len(t[0]) + 1 for t in cur) + len(clean)
        if cur and (len(cur) >= max_words or chars > max_chars):
            out.append(cur)
            cur = []
        cur.append(tok)
        if re.search(r"[.!?]$", w) or (i + 1 < len(words) and words[i + 1][0] - e > 0.35):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [{"start": c[0][2], "end": c[-1][3], "img": text_img([(t[0], t[1]) for t in c], 84, 104)} for c in out]


def headline_img(text):
    img = Image.new("RGBA", (W, HEAD_BOTTOM + 120), (0, 0, 0, 0))
    grad = np.zeros((HEAD_BOTTOM + 120, W, 4), np.uint8)
    for y in range(HEAD_BOTTOM + 120):
        grad[y, :, 3] = int(185 * max(0.0, 1 - y / (HEAD_BOTTOM + 120)) ** 1.3)
    img = Image.alpha_composite(img, Image.fromarray(grad, "RGBA"))
    d = ImageDraw.Draw(img)
    lf = font("black", 30)
    lw = d.textlength("EVENFORM", font=lf) + d.textlength(".", font=lf)
    d.text(((W - lw) / 2, 120), "EVENFORM", font=lf, fill="#FFFFFF")
    d.text(((W - lw) / 2 + d.textlength("EVENFORM", font=lf), 120), ".", font=lf, fill=SAGE)
    f = font("black", 66)
    toks = [(w.strip("*"), w.startswith("*") or w.endswith("*")) for w in re.findall(r"\*[^*]+\*|\S+", text)]
    flat = []
    for w, e in toks:
        flat += [(x, e) for x in w.split()]
    lines, cur = [], []
    for t in flat:
        trial = " ".join(x for x, _ in cur + [t])
        if cur and d.textlength(trial, font=f) > W - 160:
            lines.append(cur)
            cur = []
        cur.append(t)
    lines.append(cur)
    y = HEAD_BOTTOM - len(lines) * 76
    sp = d.textlength(" ", font=f)
    for line in lines:
        lw = sum(d.textlength(x, font=f) for x, _ in line) + sp * (len(line) - 1)
        x = (W - lw) / 2
        for w, e in line:
            d.text((x, y), w, font=f, fill=SAGE if e else "#FFFFFF", stroke_width=3, stroke_fill=(0, 0, 0, 200))
            x += d.textlength(w, font=f) + sp
        y += 76
    return img


def cta_img():
    kw = f"Comment {BRAND['cta_keyword']}"
    f = font("black", 70)
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    tw = d.textlength(kw, font=f)
    img = Image.new("RGBA", (int(tw) + 140, 170), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([10, 10, tw + 130, 160], radius=36, fill=SAGE)
    d.text((70, 38), kw, font=f, fill="#0B0B0B")
    return img


FALLBACKS = ["sunrise window light", "coffee cup steam", "morning light curtain", "city sunrise"]


# ------------------------------------------------------------------ main
def render(post, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    tmp = tempfile.mkdtemp()
    lines = list(post["lines"]) + [{"say": post["cta_say"], "broll": post.get("cta_broll") or [post["lines"][-1]["broll"][-1]],
                                     "emphasis": [BRAND["cta_keyword"], "free"], "cta": True}]
    # 1. voice, line by line
    gap = int(0.1 * SR)
    pcm_all, t0, plan = bytearray(), 0.0, []
    for i, ln in enumerate(lines):
        pcm, words = speak(ln["say"], tmp, i)
        dur = len(pcm) / 2 / SR + gap / SR
        pcm_all += pcm + b"\x00\x00" * gap
        plan.append({"line": ln, "start": t0, "end": t0 + dur, "words": [(t0 + a, t0 + b, w) for a, b, w in words]})
        t0 += dur
    total = t0 + 0.4
    pcm_all += b"\x00\x00" * int(0.4 * SR)

    # 2. shots: one per line, two when the line is long (cut on a word boundary near the middle)
    shots = []
    for k, p in enumerate(plan):
        qs = p["line"]["broll"] if isinstance(p["line"]["broll"], list) else [p["line"]["broll"]]
        span = p["end"] - p["start"]
        if span > 3.4 and len(p["words"]) > 3:
            mid = min(p["words"][1:], key=lambda w: abs(w[0] - (p["start"] + span / 2)))[0]
            shots += [(p["start"], mid, qs[0], k), (mid, p["end"], qs[-1] if len(qs) > 1 else qs[0], k)]
        else:
            shots.append((p["start"], p["end"], qs[0], k))
    used, credits = set(), []
    clips = []
    for s, e, q, k in shots:
        c = pixabay(q, used)
        for fb in ([] if c else FALLBACKS):  # never a blank shot
            c = pixabay(fb, used)
            if c:
                break
        if c is None and clips and not os.environ.get("REEL_FAKE_BROLL"):
            c = next((x for x in reversed(clips) if x), None)
        clips.append(c)
        if c:
            credits.append(f"{c['user']} (Pixabay #{c['id']}) [{q}] tags: {c['tags']}")
    # snap zoom on the first emphasis word of each line
    emph_times = []
    for p in plan:
        ews = {re.sub(r"[^a-z0-9']", "", w.lower()) for e in p["line"].get("emphasis", []) for w in e.split()}
        hit = next((s for s, e, w in p["words"] if re.sub(r"[^a-z0-9']", "", w.lower()) in ews), None)
        if hit is not None:
            emph_times.append(hit)

    # 3. sound: whoosh on every cut, pop when the CTA lands
    for i, (s, e, q, k) in enumerate(shots):
        if i:
            pcm_all = mix(pcm_all, max(0, s - 0.14), _whoosh(vol=0.085))
    pcm_all = mix(pcm_all, plan[-1]["start"] + 0.05, _pop(vol=0.14))
    raw, audio = os.path.join(tmp, "a.wav"), os.path.join(tmp, "voice.wav")
    with wave.open(raw, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(pcm_all))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-ar", str(SR), audio], check=True)

    # 4. text layers
    caps = []
    for p in plan:
        caps += chunks(p["words"], p["line"].get("emphasis", []))
    cap_layers = [(c["start"], c["end"], c["img"]) for c in caps]
    head = rgba_to_layer(headline_img(post["title"]))
    cta = cta_img()
    cta_layer = rgba_to_layer(cta)

    out = os.path.join(out_dir, "reel.mp4")
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", audio,
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-shortest",
                            "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    n_total = int(total * FPS)
    frame_i = 0
    cover_done = False
    pop_cache = {}
    for si, ((s, e, q, k), clip) in enumerate(zip(shots, clips)):
        n = max(1, round(e * FPS) - round(s * FPS)) if si < len(shots) - 1 else n_total - frame_i
        for j, fr in enumerate(clip_frames(clip, n, si)):
            t = frame_i / FPS
            local = j / FPS
            z = 1.0 + 0.055 * (j / max(n, 1))                     # slow push through the shot
            if si == 0:
                z += 0.22 * (1 - ease(local / 0.55))               # opening punch-out
            for et in emph_times:                                   # snap on the key word
                if s <= et < e and t >= et - 0.03:
                    z += 0.07 * ease((t - et + 0.03) / 0.14)
            f = zoom(fr, z).copy()
            blend(f, head, 0, 0)
            cur = next((c for c in cap_layers if c[0] - 0.07 <= t < c[1] + 0.12), None)
            if cur is None:  # hold the last line through tiny gaps
                prev = [c for c in cap_layers if c[1] <= t and t - c[1] < 0.35]
                cur = prev[-1] if prev else None
            if cur:
                age = t - (cur[0] - 0.07)
                p = ease(age / 0.16)
                sc = round(0.82 + 0.18 * p, 2)
                key = (id(cur[2]), sc)
                if key not in pop_cache:
                    im = cur[2]
                    if sc < 1:
                        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BILINEAR)
                    pop_cache[key] = rgba_to_layer(im)
                lay = pop_cache[key]
                hh, ww = lay[1].shape[:2]
                blend(f, lay, (W - ww) // 2, CAP_Y - hh // 2 - int(18 * (1 - p)), opacity=min(1.0, p * 1.4))
            if lines[k].get("cta"):
                cp = ease((t - plan[-1]["start"] - 0.05) / 0.2)
                if cp > 0:
                    blend(f, cta_layer, (W - cta.width) // 2, 900 + int(30 * (1 - cp)), opacity=cp)
            enc.stdin.write(f.tobytes())
            if not cover_done and t >= 0.8:
                cv2.imwrite(os.path.join(out_dir, "cover.jpg"), f, [cv2.IMWRITE_JPEG_QUALITY, 92])
                cover_done = True
            frame_i += 1
    enc.stdin.close()
    if enc.wait() != 0:
        raise RuntimeError("ffmpeg encode failed")
    with open(os.path.join(out_dir, "credits.txt"), "w") as fcred:
        fcred.write("\n".join(credits))
    return [out, os.path.join(out_dir, "cover.jpg")]


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fp:
        print(render(json.load(fp), sys.argv[2]))
