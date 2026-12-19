"""Render an Evenform Reel (1080x1920 MP4): faceless white figures on black,
calm narrator (free Microsoft Edge voices via edge-tts), word-by-word subtitles.

Usage: python engine/render_reel.py content/queue/r001.json media/r001
Local test without network: REEL_FAKE_TTS=1 (silent audio, estimated timings).
"""
import asyncio
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import wave

import cairocffi as cairo
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CFG  # noqa: E402
from render_carousel import BRAND, C, font, wrap  # noqa: E402

W, H, FPS = 1080, 1920, 30
BASE_Y = 1300          # ground line of the figures
SUB_Y, SUB_H = 1400, 280
TEXT_Y, TEXT_H = 200, 360   # band for the title / on-screen text (animated separately)
SR = 48000


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


# ------------------------------------------------------------------ voice
async def _tts(text, path):
    import edge_tts
    com = edge_tts.Communicate(text, CFG.get("voice", "en-US-ChristopherNeural"),
                               rate=CFG.get("voice_rate", "-6%"), pitch=CFG.get("voice_pitch", "-3Hz"),
                               boundary="WordBoundary")
    words = []
    with open(path, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append((ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7, ch["text"]))
    return words


def speak(text, tmp, idx):
    """Voice each sentence on its own (the TTS leaves ~1s between sentences) and join with a short gap."""
    parts = [x for x in re.split(r"(?<=[.!?])\s+", text.strip()) if x]
    gap = b"\x00\x00" * int(0.22 * SR)
    pcm, words = b"", []
    for j, sentence in enumerate(parts):
        p, w = _speak_one(sentence, tmp, f"{idx}_{j}")
        off = len(pcm) / 2 / SR
        words += [(a + off, b + off, x) for a, b, x in w]
        pcm += p + (gap if j < len(parts) - 1 else b"")
    return pcm, words


def _speak_one(text, tmp, idx):
    """Return (mono 48k PCM bytes, [(start, end, word)])."""
    wav = os.path.join(tmp, f"s{idx}.wav")
    if os.environ.get("REEL_FAKE_TTS"):
        ws = text.split()
        words = [(i * 0.36, i * 0.36 + 0.3, w) for i, w in enumerate(ws)]
        return b"\x00\x00" * int(SR * (len(ws) * 0.36 + 0.2)), words
    mp3 = os.path.join(tmp, f"s{idx}.mp3")
    words = asyncio.run(_tts(text, mp3))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp3, "-ac", "1", "-ar", str(SR), wav], check=True)
    with wave.open(wav) as w:
        pcm = w.readframes(w.getnframes())
    if not words:  # no timings returned: spread words evenly
        ws, dur = text.split(), len(pcm) / 2 / SR
        words = [(dur * i / len(ws), dur * (i + 1) / len(ws), w) for i, w in enumerate(ws)]
    # cut the voice's leading/trailing silence: dead air kills retention
    a = max(0.0, words[0][0] - 0.04)
    b = min(len(pcm) / 2 / SR, words[-1][1] + 0.14)
    pcm = pcm[int(a * SR) * 2:int(b * SR) * 2]
    words = [(s - a, e - a, w) for s, e, w in words]
    return pcm, words


# ------------------------------------------------------------------ figures
def ground(pts):
    """Shift so the lowest point (feet) sits on y=0."""
    low = max(y for _, y in pts.values())
    return {k: (x, y - low) for k, (x, y) in pts.items()}


def leg(hip, a, bend=0.55, seg=0.21):
    knee = (hip[0] + seg * math.sin(a), hip[1] + seg * math.cos(a))
    b = a - abs(a) * bend if a > 0 else a * (1 - bend) - 0.15 * abs(a)
    foot = (knee[0] + seg * math.sin(b), knee[1] + seg * math.cos(b))
    return knee, foot


def arm(sh, a, bend=0.4, seg=0.15):
    el = (sh[0] + seg * math.sin(a), sh[1] + seg * math.cos(a))
    hand = (el[0] + seg * math.sin(a + bend), el[1] + seg * math.cos(a + bend))
    return el, hand


def pose(name, t):
    br = 0.006 * math.sin(2 * math.pi * t / 3.2)
    P = {"head": (0, -0.9 + br), "neck": (0, -0.76 + br), "hip": (0, -0.42),
         "eL": (-0.1, -0.6), "hL": (-0.12, -0.45), "eR": (0.1, -0.6), "hR": (0.12, -0.45),
         "kL": (-0.06, -0.21), "fL": (-0.08, 0), "kR": (0.06, -0.21), "fR": (0.08, 0)}
    props = []
    if name in ("walk", "run"):
        fast = name == "run"
        p = math.sin(2 * math.pi * t * (1.6 if fast else 1.1))
        a = (0.6 if fast else 0.35) * p
        lean = 0.18 if fast else 0.03
        hip = (0, -0.42)
        P["kL"], P["fL"] = leg(hip, a)
        P["kR"], P["fR"] = leg(hip, -a)
        sh = (math.sin(lean) * 0.34, -0.42 - 0.34 * math.cos(lean))
        P["neck"] = sh
        P["head"] = (sh[0] + 0.14 * math.sin(lean), sh[1] - 0.14 * math.cos(lean))
        P["eL"], P["hL"] = arm(sh, -a * 0.9, bend=-(1.3 if fast else 0.4))
        P["eR"], P["hR"] = arm(sh, a * 0.9, bend=-(1.3 if fast else 0.4))
        P = ground(P)
        bob = 0.012 * abs(p)
        P = {k: (x, y - bob) for k, (x, y) in P.items()}
    elif name == "phone":
        P["head"] = (0.03, -0.875)
        P["eR"], P["hR"] = (0.13, -0.6), (0.07, -0.71 + 0.004 * math.sin(t * 9))
        P["eL"], P["hL"] = (-0.04, -0.6), (0.04, -0.66)
        props.append(("phone", P["hR"]))
    elif name == "tired":
        s = 0.01 * math.sin(2 * math.pi * t / 4)
        P["head"], P["neck"] = (0.06 + s, -0.81), (0.035 + s, -0.7)
        P["eL"], P["hL"] = (-0.05, -0.55), (-0.04, -0.4)
        P["eR"], P["hR"] = (0.11, -0.55), (0.12, -0.4)
    elif name == "lift":
        u = (math.sin(2 * math.pi * t * 0.7) + 1) / 2
        P["eL"], P["hL"] = (-0.2, -0.72 - 0.06 * u), (-0.2, -0.62 - 0.4 * u)
        P["eR"], P["hR"] = (0.2, -0.72 - 0.06 * u), (0.2, -0.62 - 0.4 * u)
        P["kL"], P["fL"], P["kR"], P["fR"] = (-0.1, -0.21), (-0.13, 0), (0.1, -0.21), (0.13, 0)
        props += [("dumbbell", P["hL"]), ("dumbbell", P["hR"])]
    elif name == "cook":
        c = 0.025 * math.sin(2 * math.pi * t * 0.9)
        P["eR"], P["hR"] = (0.1, -0.56), (0.24, -0.55)
        P["eL"], P["hL"] = (0.02, -0.57), (0.2 + c, -0.6 + abs(c))
        props.append(("pan", P["hR"]))
    elif name == "read":
        P["head"] = (0.025, -0.885)
        P["eL"], P["hL"] = (-0.02, -0.56), (0.12, -0.63)
        P["eR"], P["hR"] = (0.12, -0.55), (0.2, -0.64)
        props.append(("book", ((P["hL"][0] + P["hR"][0]) / 2, -0.66)))
    elif name == "cheer":
        b = 0.03 * abs(math.sin(2 * math.pi * t * 1.2))
        P = {k: (x, y - b) for k, (x, y) in P.items()}
        P["eL"], P["hL"] = (-0.16, -0.88 - b), (-0.25, -1.03 - b)
        P["eR"], P["hR"] = (0.16, -0.88 - b), (0.25, -1.03 - b)
    elif name == "water":
        sip = (math.sin(2 * math.pi * t * 0.4) + 1) / 2
        P["eR"], P["hR"] = (0.16, -0.64), (0.07 + 0.04 * (1 - sip), -0.8 + 0.12 * (1 - sip))
        props.append(("glass", P["hR"]))
    elif name == "write":
        w = 0.02 * math.sin(2 * math.pi * t * 2)
        P.update({"hip": (0, -0.3), "neck": (0.02, -0.64), "head": (0.05, -0.78),
                  "kL": (0.2, -0.31), "fL": (0.22, 0), "kR": (0.21, -0.29), "fR": (0.24, 0),
                  "eL": (0.12, -0.44), "hL": (0.27, -0.43), "eR": (0.14, -0.46), "hR": (0.3 + w, -0.43)})
        props += [("desk", None), ("chair", None)]
    elif name == "sleep":
        z = 0.004 * math.sin(2 * math.pi * t / 3)
        st = pose("stand", 0)[0]
        P = {k: (-(y + 0.45) * 0.8, -0.18 - x * 0.55 - z) for k, (x, y) in st.items()}
        P["head"] = (P["head"][0], -0.2)
        props.append(("bed", None))
    return P, props


def draw_figure(cr, name, t, cx, scale, color):
    P, props = pose(name, t)

    def pt(p):
        return cx + p[0] * scale, BASE_Y + p[1] * scale

    cr.set_source_rgb(*color)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    for kind, at in props:  # furniture behind the figure
        cr.set_line_width(0.035 * scale)
        if kind == "bed":
            cr.rectangle(cx - 0.44 * scale, BASE_Y - 0.13 * scale, 0.88 * scale, 0.07 * scale)
            cr.fill()
            cr.move_to(cx - 0.42 * scale, BASE_Y - 0.06 * scale); cr.line_to(cx - 0.42 * scale, BASE_Y)
            cr.move_to(cx + 0.42 * scale, BASE_Y - 0.06 * scale); cr.line_to(cx + 0.42 * scale, BASE_Y)
            cr.stroke()
        elif kind == "desk":
            cr.move_to(*pt((0.2, -0.4))); cr.line_to(*pt((0.55, -0.4)))
            cr.move_to(*pt((0.5, -0.4))); cr.line_to(*pt((0.5, 0)))
            cr.stroke()
        elif kind == "chair":
            cr.move_to(*pt((-0.1, -0.3))); cr.line_to(*pt((0.06, -0.3)))
            cr.move_to(*pt((-0.1, -0.3))); cr.line_to(*pt((-0.1, -0.62)))
            cr.move_to(*pt((-0.08, -0.3))); cr.line_to(*pt((-0.08, 0)))
            cr.stroke()
    limb = 0.088 * scale
    cr.set_line_width(limb)
    for a, b, c in (("hip", "kL", "fL"), ("hip", "kR", "fR"), ("neck", "eL", "hL"), ("neck", "eR", "hR")):
        cr.move_to(*pt(P[a])); cr.line_to(*pt(P[b])); cr.line_to(*pt(P[c]))
        cr.stroke()
    cr.set_line_width(0.15 * scale)
    cr.move_to(*pt(P["neck"])); cr.line_to(*pt(P["hip"]))
    cr.stroke()
    hx, hy = pt(P["head"])
    cr.arc(hx, hy, 0.1 * scale, 0, 2 * math.pi)
    cr.fill()
    for kind, at in props:  # hand-held props in front
        if at is None:
            continue
        x, y = pt(at)
        if kind == "phone":
            cr.set_source_rgb(*hexrgb(C["sage"]))
            cr.rectangle(x - 0.028 * scale, y - 0.1 * scale, 0.056 * scale, 0.1 * scale)
            cr.fill()
            cr.set_source_rgb(*color)
        elif kind == "dumbbell":
            cr.set_line_width(0.03 * scale)
            cr.move_to(x - 0.07 * scale, y); cr.line_to(x + 0.07 * scale, y); cr.stroke()
            for dx in (-0.07, 0.07):
                cr.rectangle(x + dx * scale - 0.02 * scale, y - 0.045 * scale, 0.04 * scale, 0.09 * scale)
            cr.fill()
        elif kind == "pan":
            cr.set_line_width(0.025 * scale)
            cr.move_to(x, y); cr.line_to(x + 0.12 * scale, y); cr.stroke()
            cr.save(); cr.translate(x + 0.22 * scale, y); cr.scale(1, 0.35)
            cr.arc(0, 0, 0.1 * scale, 0, 2 * math.pi); cr.restore(); cr.fill()
        elif kind == "book":
            cr.set_source_rgb(*hexrgb(C["sage"]))
            cr.rectangle(x - 0.08 * scale, y - 0.06 * scale, 0.16 * scale, 0.11 * scale)
            cr.fill()
            cr.set_source_rgb(*color)
        elif kind == "glass":
            cr.rectangle(x - 0.025 * scale, y - 0.07 * scale, 0.05 * scale, 0.08 * scale)
            cr.fill()


# ------------------------------------------------------------------ text layers (Pillow → cairo)
def to_surface(img):
    img = img.convert("RGB")
    data = bytearray(img.tobytes("raw", "BGRX"))
    return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_RGB24, img.width, img.height, img.width * 4), data


def centered(d, text, fnt, y, max_w, color, gap=1.12):
    lines = wrap(d, text, fnt, max_w)
    asc, desc = fnt.getmetrics()
    lh = int((asc + desc) * gap)
    space = d.textlength(" ", font=fnt)
    for line in lines:
        lw = sum(d.textlength(w, font=fnt) for w, _ in line) + space * (len(line) - 1)
        x = (W - lw) / 2
        for w, hl in line:
            d.text((x, y), w, font=fnt, fill=C["sage"] if hl else color)
            x += d.textlength(w, font=fnt) + space
        y += lh
    return y


def scene_bg(scene, labels, cta=False):
    img = Image.new("RGB", (W, H), C["bg"])
    d = ImageDraw.Draw(img)
    if not cta and scene.get("right") and labels:
        mf = font("semibold", 42)
        for cx, lab in ((290, labels[0]), (790, labels[1])):
            d.text((cx - d.textlength(lab, font=mf) / 2, 600), lab, font=mf, fill=C["muted"])
        d.line([(540, 660), (540, BASE_Y)], fill=C["line"], width=3)
    return img


def logo_layer():
    img = Image.new("RGB", (W, 80), C["bg"])
    d = ImageDraw.Draw(img)
    lf = font("black", 34)
    tw = d.textlength("EVENFORM", font=lf) + d.textlength(".", font=lf)
    d.text(((W - tw) / 2, 20), "EVENFORM", font=lf, fill=C["text"])
    d.text(((W - tw) / 2 + d.textlength("EVENFORM", font=lf), 20), ".", font=lf, fill=C["sage"])
    return img


def text_layer(scene, title=None, cta=False):
    """Opaque black band with the scene's big text, so it can pop in on its own."""
    img = Image.new("RGB", (W, TEXT_H if not cta else 590), C["bg"])
    d = ImageDraw.Draw(img)
    if cta:
        y = centered(d, "Want the *full 7-day* version?", font("black", 80), 40, 900, C["text"])
        kw = f"Comment  {BRAND['cta_keyword']}"
        kf = font("black", 68)
        kw_w = d.textlength(kw, font=kf)
        bx = (W - kw_w - 110) / 2
        d.rounded_rectangle([bx, y + 50, bx + kw_w + 110, y + 200], radius=28, fill=C["sage"])
        d.text((bx + 55, y + 86), kw, font=kf, fill=C["bg"])
        d.text(((W - d.textlength("Free guide, straight to your DMs", font=font("medium", 38))) / 2, y + 240),
               "Free guide, straight to your DMs", font=font("medium", 38), fill=C["muted"])
        return img
    text = title or scene.get("show")
    if not text:
        return None
    f = font("black", 88) if title else font("black", 84)
    asc, desc = f.getmetrics()
    n = len(wrap(d, text, f, 940))
    top = max(10, (TEXT_H - n * int((asc + desc) * 1.08)) // 2)
    centered(d, text, f, top, 940, C["text"], 1.08)
    return img


def subtitle(words, i):
    """4-word chunk containing word i; current word in sage."""
    img = Image.new("RGB", (W, SUB_H), C["bg"])
    if i is None:
        return img
    d = ImageDraw.Draw(img)
    start = (i // 4) * 4
    chunk = words[start:start + 4]
    f = font("black", 66)
    space = d.textlength(" ", font=f)
    clean = [re.sub(r"\s+", " ", w[2]) for w in chunk]
    total = sum(d.textlength(w, font=f) for w in clean) + space * (len(clean) - 1)
    if total > W - 120:
        f = font("black", 54)
        space = d.textlength(" ", font=f)
        total = sum(d.textlength(w, font=f) for w in clean) + space * (len(clean) - 1)
    x = (W - total) / 2
    for k, w in enumerate(clean):
        d.text((x, 90), w, font=f, fill=C["sage"] if start + k == i else C["text"])
        x += d.textlength(w, font=f) + space
    return img



# ------------------------------------------------------------------ sound effects (no music)
def _whoosh(dur=0.28, vol=0.10):
    import random
    rnd = random.Random(7)
    n = int(SR * dur)
    out, lp = [], 0.0
    for i in range(n):
        x = i / n
        env = math.sin(math.pi * x) ** 2
        a = 0.04 + 0.5 * x  # filter opens up = rising swish
        lp += a * (rnd.uniform(-1, 1) - lp)
        out.append(int(32767 * vol * env * lp * 2.2))
    return out


def _pop(dur=0.07, vol=0.12):
    n = int(SR * dur)
    return [int(32767 * vol * math.exp(-i / (n / 5)) * math.sin(2 * math.pi * (520 - 260 * i / n) * i / SR))
            for i in range(n)]


def mix(pcm, at, clip):
    from array import array
    a = array("h", bytes(pcm))
    o = int(at * SR)
    for i, v in enumerate(clip):
        j = o + i
        if 0 <= j < len(a):
            a[j] = max(-32768, min(32767, a[j] + v))
    return bytearray(a.tobytes())


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3

# ------------------------------------------------------------------ main render
def render(post, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    tmp = tempfile.mkdtemp()
    scenes = list(post["scenes"]) + [{"say": post["cta_say"], "cta": True, "left": "cheer", "accent": "left"}]
    pad = int(0.12 * SR)
    pcm_all = bytearray()
    timeline = []  # (start, end, scene, words with absolute times)
    t0 = 0.0
    for i, sc in enumerate(scenes):
        pcm, words = speak(sc["say"], tmp, i)
        lead = 0.12  # tiny breath so the cut lands before the voice
        dur = lead + len(pcm) / 2 / SR + pad / SR
        pcm_all += b"\x00\x00" * int(lead * SR) + pcm + b"\x00\x00" * pad
        timeline.append((t0, t0 + dur, sc, [(t0 + lead + a, t0 + lead + b, w) for a, b, w in words]))
        t0 += dur
    total = t0 + 0.5
    pcm_all += b"\x00\x00" * int(0.5 * SR)
    if CFG.get("sfx", True):
        for k, (st, _, sc, _) in enumerate(timeline):
            if k > 0:
                pcm_all = mix(pcm_all, max(0, st - 0.12), _whoosh())
            if sc.get("show") or sc.get("cta") or k == 0:
                pcm_all = mix(pcm_all, st + 0.1, _pop())
    raw = os.path.join(tmp, "voice_raw.wav")
    with wave.open(raw, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(pcm_all))
    audio = os.path.join(tmp, "voice.wav")
    # Instagram-friendly loudness
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), audio], check=True)

    labels = post.get("labels") or ["A", "B"]
    white, sage = hexrgb(C["text"]), hexrgb(C["sage"])
    bgs, texts, subs = {}, {}, {}
    out = os.path.join(out_dir, "reel.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", audio,
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-shortest",
                           "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    cover_done = False
    logo = to_surface(logo_layer())
    for n in range(int(total * FPS)):
        t = n / FPS
        k = next((j for j, s in enumerate(timeline) if s[0] <= t < s[1]), len(timeline) - 1)
        start, end, sc, words = timeline[k]
        local, dur = t - start, end - start
        cta = sc.get("cta", False)
        if k not in bgs:
            bgs[k] = to_surface(scene_bg(sc, labels, cta=cta))
            tl = text_layer(sc, title=post.get("title") if k == 0 else None, cta=cta)
            texts[k] = to_surface(tl) if tl else None
        cr.set_source_rgb(*hexrgb(C["bg"]))
        cr.paint()
        # camera: whip-in from the right on each cut, then a slow push-in
        slide = 0 if k == 0 else (1 - ease(local / 0.22)) * W * 0.3
        zoom = 1 + 0.045 * min(1.0, local / max(dur, 0.1))
        cr.save()
        cr.translate(W / 2 + slide, H / 2 + 100)
        cr.scale(zoom, zoom)
        cr.translate(-W / 2, -H / 2 - 100)
        pat = cairo.SurfacePattern(bgs[k][0]); pat.set_filter(cairo.FILTER_BILINEAR)
        cr.set_source(pat)
        cr.paint()
        two = bool(sc.get("right"))
        enter = ease(local / 0.4) if k == 0 else 1.0
        for side, cx in (("left", 290 if two else 540), ("right", 790)):
            name = sc.get(side)
            if not name or (side == "right" and not two):
                continue
            col = sage if sc.get("accent") == side else white
            fade = min(1.0, local / 0.2) if k else enter
            col = tuple(c * fade for c in col)
            scale = 600 if two else 700
            if cta:
                scale = 340
            cr.save()
            cr.translate(0, (1 - enter) * 260)
            draw_figure(cr, name, local + (0.7 if side == "right" else 0), cx, scale, col)
            cr.restore()
        cr.restore()
        cr.set_source_surface(logo[0], 0, 90)  # logo stays still while the camera moves
        cr.paint()
        if texts.get(k):  # text pops in: small scale-up + fade
            p = ease((local - 0.08) / 0.25)
            if p > 0:
                ts, th = texts[k][0], texts[k][0].get_height()
                ty = TEXT_Y if not cta else 260
                sc_ = 0.86 + 0.14 * p
                cr.save()
                cr.translate(W / 2, ty + th / 2)
                cr.scale(sc_, sc_)
                cr.translate(-W / 2, -th / 2)
                cr.set_source_surface(ts, 0, 0)
                cr.paint_with_alpha(p)
                cr.restore()
        wi = next((j for j, w in enumerate(words) if w[0] <= t < w[1] + 0.15), None)
        if wi is None and words and t >= words[0][0]:
            wi = max(j for j, w in enumerate(words) if w[0] <= t)
        key = (k, wi)
        if key not in subs:
            subs = {kk: v for kk, v in subs.items() if kk[0] == k}  # keep cache small
            subs[key] = to_surface(subtitle(words, wi) if words else subtitle([], None))
        cr.set_source_surface(subs[key][0], 0, SUB_Y)
        cr.paint()
        surf.flush()
        frame = bytes(surf.get_data())
        ff.stdin.write(frame)
        if not cover_done and k == 0 and t >= 0.9:
            Image.frombuffer("RGBA", (W, H), frame, "raw", "BGRA", 0, 1).convert("RGB").save(
                os.path.join(out_dir, "cover.jpg"), "JPEG", quality=92)
            cover_done = True
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    return [out, os.path.join(out_dir, "cover.jpg")]


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        p = json.load(f)
    print(render(p, sys.argv[2]))
