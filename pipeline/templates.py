#!/usr/bin/env python3
"""AI SECOND SIGNAL - Production templates A-D (from the owner's approved reference
design_A-D_reference.png + sample_hologram_B.mp4).

Rule (owner, 14 Dec 2026): each template keeps its own character; the character is moved
to the centre of the frame. Everything else follows the reference look.
  A  Neon cyberpunk   - dark helmet with cyan visor
  B  Hologram HUD     - wireframe hologram face on projector rings
  C  Terminal hacker  - red machine eye
  D  Retro synthwave  - grey retro robot
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
import os as _os
FONT_DIR = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "assets", "fonts")
F_HEAD = _os.path.join(FONT_DIR, "Inter-ExtraBold.otf")
F_BOLD = _os.path.join(FONT_DIR, "Inter-Bold.otf")
F_SEMI = _os.path.join(FONT_DIR, "Inter-SemiBold.otf")
F_MONO = _os.path.join(FONT_DIR, "JetBrainsMono-Bold.ttf")
F_SYM = _os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")

STATIC = False  # True: skip elements that motion.py animates per frame
PCX, PCY = 540, 1010          # presenter centre (frame centre zone)
CAP_BOX = (90, 1400, 990, 1600)  # caption box, above bottom platform UI

PAL = {
    "A": dict(bg=(16, 8, 34), line1=(245, 245, 255), line2=(190, 170, 255), glow1=(255, 60, 200), glow2=(120, 90, 255),
              kicker=(80, 220, 255), border=(70, 225, 255), tab=(255, 60, 200), kick="AI THREAT // DAILY"),
    "B": dict(bg=(7, 21, 27), line1=(235, 255, 255), line2=(255, 105, 120), glow1=(60, 230, 255), glow2=(255, 80, 100),
              kicker=(70, 230, 255), border=(70, 230, 255), tab=(255, 95, 110), kick="AI SECURITY BRIEFING"),
    "C": dict(bg=(3, 6, 4), line1=(95, 255, 110), line2=(245, 255, 245), glow1=(60, 255, 90), glow2=(160, 255, 170),
              kicker=(255, 235, 235), border=(70, 240, 100), tab=(255, 70, 70), kick="BREACH DETECTED"),
    "D": dict(bg=(30, 10, 50), line1=(225, 195, 255), line2=(255, 120, 220), glow1=(255, 80, 220), glow2=(255, 80, 200),
              kicker=(140, 230, 255), border=(255, 80, 220), tab=(200, 240, 255), kick="AI THREAT REPORT  ·  2026"),
}


def font(path, size):
    return ImageFont.truetype(path, size)


def to_np(img):
    return np.asarray(img, dtype=np.float32)


def glow_add(base, layer, radius, gain, half=True):
    """Additive neon glow: base(np RGB) + layer + blur(layer)*gain. layer is RGBA PIL."""
    rgb = layer.convert("RGB")
    if half:
        small = rgb.resize((rgb.width // 2, rgb.height // 2), Image.BILINEAR)
        bl = small.filter(ImageFilter.GaussianBlur(radius / 2)).resize(rgb.size, Image.BILINEAR)
    else:
        bl = rgb.filter(ImageFilter.GaussianBlur(radius))
    a = to_np(layer.split()[3])[..., None] / 255.0
    out = base * (1 - a) + to_np(rgb) * a + to_np(bl) * gain
    return np.clip(out, 0, 255)


def fit_font(d, text, path, size, maxw, minsize=40):
    while size > minsize and d.textlength(text, font=font(path, size)) > maxw:
        size -= 2
    return font(path, size)


def chamfer_box(d, box, color, width=4, fill=(2, 6, 10, 230), cut=26):
    x0, y0, x1, y1 = box
    pts = [(x0 + cut, y0), (x1, y0), (x1, y1 - cut), (x1 - cut, y1), (x0, y1), (x0, y0 + cut)]
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=color, width=width, joint="curve")


# ------------------------------------------------------------------ backgrounds
def bg_A(t=0.0):
    img = Image.new("RGB", (W, H))
    arr = np.zeros((H, W, 3), np.float32)
    top, bot = np.array([10, 6, 26]), np.array([40, 10, 60])
    for y in range(H):
        arr[y] = top + (bot - top) * (y / H)
    img = Image.fromarray(arr.astype(np.uint8))
    neon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(neon)
    hy = 1330  # horizon of perspective grid
    for i in range(-14, 15):
        d.line([(W / 2 + i * 34, hy), (W / 2 + i * 260, H)], fill=(255, 40, 200, 200), width=3)
    if not STATIC:
        off = (t * 40) % 1
        for k in range(14):
            z = (k + off) / 14
            y = hy + (H - hy) * (z ** 2.2)
            d.line([(0, y), (W, y)], fill=(255, 40, 200, 200), width=3)
        rng = np.random.default_rng(3)
        for _ in range(170):  # pixel particles
            x, y = rng.integers(0, W), rng.integers(560, 1330)
            c = (90, 220, 255, 220) if rng.random() < .5 else (255, 70, 210, 220)
            s = int(rng.integers(6, 12))
            d.rectangle((x, y, x + s, y + s), fill=c)
    # constellation network (behind presenter)
    nodes = [(120, 660), (300, 640), (160, 860), (480, 610), (720, 560), (590, 760), (860, 700), (930, 880),
             (390, 900), (260, 1050), (810, 1040), (650, 1120), (140, 1140), (950, 1180)]
    edges = [(0, 1), (0, 2), (1, 3), (3, 5), (4, 5), (4, 6), (6, 7), (5, 8), (2, 8), (8, 9), (7, 10), (10, 11),
             (9, 12), (10, 13), (5, 11)]
    for a, b in edges:
        d.line([nodes[a], nodes[b]], fill=(90, 220, 255, 230), width=3)
    for i, (x, y) in enumerate(nodes):
        c = (255, 70, 150, 255) if i % 3 == 1 else (90, 225, 255, 255)
        d.ellipse((x - 13, y - 13, x + 13, y + 13), outline=c, width=4)
    return glow_add(to_np(img), neon, 12, 1.1)


def hexgrid(d, color, r=40):
    for row in range(H // int(r * 1.5) + 2):
        for col in range(W // int(r * 1.732) + 2):
            cx = col * r * 1.732 + (row % 2) * r * .866
            cy = row * r * 1.5
            d.polygon([(cx + r * math.cos(math.radians(60 * k + 30)), cy + r * math.sin(math.radians(60 * k + 30)))
                       for k in range(6)], outline=color)


def bg_B(t=0.0):
    img = Image.new("RGB", (W, H), PAL["B"]["bg"])
    hexgrid(ImageDraw.Draw(img), (14, 40, 48))
    neon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(neon)
    cx, cy, R = PCX, PCY - 20, 330   # globe HUD rings become the halo behind the face
    c = (70, 230, 255, 255)
    if STATIC:
        return glow_add(to_np(img), neon, 10, 0.9)
    for i in range(120):
        a = math.radians(i * 3 + t * 6)
        r1, r2 = R + 34, R + (50 if i % 5 == 0 else 42)
        d.line([(cx + r1 * math.cos(a), cy + r1 * math.sin(a)), (cx + r2 * math.cos(a), cy + r2 * math.sin(a))],
               fill=(70, 230, 255, 160), width=2)
    d.arc((cx - R, cy - R, cx + R, cy + R), 0, 360, fill=c, width=5)
    for s, e in [(200 + t * 20, 330 + t * 20), (20 + t * 20, 120 + t * 20)]:
        d.arc((cx - R + 40, cy - R + 40, cx + R - 40, cy + R - 40), s, e, fill=c, width=7)
    return glow_add(to_np(img), neon, 10, 0.9)


def bg_C(t=0.0):
    img = Image.new("RGB", (W, H), PAL["C"]["bg"])
    d = ImageDraw.Draw(img)
    f = font(F_MONO, 26)
    rng = np.random.default_rng(11)
    for col in ([] if STATIC else range(0, W, 46)):  # digit rain
        speed = rng.uniform(60, 160)
        y0 = (rng.uniform(0, H) + t * speed) % (H + 400) - 400
        for k in range(int(rng.integers(6, 16))):
            ch = str(int(rng.integers(0, 2))) if rng.random() < .7 else "|"
            a = max(20, 120 - k * 9)
            d.text((col + 8, y0 - k * 34), ch, font=f, fill=(0, a, 20))
    neon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    nd = ImageDraw.Draw(neon)
    # red hazard banner (header)
    band = Image.new("RGBA", (W, 84), (150, 20, 25, 255))
    bd = ImageDraw.Draw(band)
    for x in range(-100, W + 100, 46):
        bd.polygon([(x, 84), (x + 24, 84), (x + 64, 0), (x + 40, 0)], fill=(195, 35, 40, 255))
    img.paste(band.convert("RGB"), (0, 150))
    # terminal window (between headline and eye)
    x0, y0, x1, y1 = 90, 620, 990, 770
    nd.rectangle((x0, y0, x1, y1), fill=(2, 14, 6, 235), outline=(70, 240, 100, 255), width=4)
    for i, c in enumerate([(255, 95, 86), (255, 190, 46), (40, 200, 64)]):
        nd.ellipse((x0 + 22 + i * 32, y0 + 14, x0 + 42 + i * 32, y0 + 34), fill=c + (255,))
    nd.text((x0 + 140, y0 + 12), "root@ai-agent: ~", font=font(F_MONO, 22), fill=(160, 220, 170, 255))
    return glow_add(to_np(img), neon, 8, 0.7)


def bg_D(t=0.0):
    arr = np.zeros((H, W, 3), np.float32)
    top, mid = np.array([24, 8, 48]), np.array([120, 30, 120])
    hy = 1180
    for y in range(hy):
        arr[y] = top + (mid - top) * (y / hy) ** 1.6
    arr[hy:] = (22, 6, 40)
    img = Image.fromarray(arr.astype(np.uint8))
    d = ImageDraw.Draw(img)
    # sun (behind robot head) with stripe cut-outs
    sun = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(sun)
    sr, scx, scy = 330, PCX, 900
    sd.ellipse((scx - sr, scy - sr, scx + sr, scy + sr), fill=255)
    for k in range(7):
        yy = scy + 40 + k * 38
        sd.rectangle((0, yy, W, yy + 4 + k * 3), fill=0)
    grad = np.zeros((H, W, 3), np.float32)
    for y in range(scy - sr, scy + sr):
        u = (y - (scy - sr)) / (2 * sr)
        grad[y] = np.array([255, 240, 90]) * (1 - u) + np.array([255, 70, 170]) * u
    img = Image.composite(Image.fromarray(grad.astype(np.uint8)), img, sun)
    neon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    nd = ImageDraw.Draw(neon)
    mts = [(0, 1060), (120, 930), (230, 1050), (370, 880), (470, 1000), (560, 900), (700, 1020), (830, 860),
           (960, 990), (1080, 900), (1080, hy), (0, hy)]
    d = ImageDraw.Draw(img)
    d.polygon(mts, fill=(45, 12, 70))
    nd.line(mts[:-2], fill=(255, 80, 220, 255), width=4)
    for i in range(-14, 15):
        nd.line([(W / 2 + i * 30, hy), (W / 2 + i * 240, H)], fill=(255, 60, 210, 200), width=3)
    for k in ([] if STATIC else range(14)):
        z = (k + (t * 0.5) % 1) / 14
        y = hy + (H - hy) * (z ** 2.2)
        nd.line([(0, y), (W, y)], fill=(255, 60, 210, 200), width=3)
    nd.line([(0, hy), (W, hy)], fill=(255, 120, 230, 255), width=4)
    return glow_add(to_np(img), neon, 12, 1.0)


BG = {"A": bg_A, "B": bg_B, "C": bg_C, "D": bg_D}


# ------------------------------------------------------------------ presenters (centred)
def pres_A(d, m, blink, t):
    """Dark helmet, magenta rim, cyan visor whose slots pulse with the voice."""
    cx, cy = PCX, PCY + 4 * math.sin(t * 1.1)
    d.rounded_rectangle((cx - 230, cy + 250, cx + 230, cy + 560), 110, fill=(24, 24, 32, 255))      # shoulders
    d.rectangle((cx - 70, cy + 170, cx + 70, cy + 270), fill=(34, 34, 44, 255))                       # neck
    d.ellipse((cx - 200, cy - 210, cx + 200, cy + 200), fill=(40, 40, 50, 255))                       # helmet
    d.polygon([(cx - 165, cy + 60), (cx + 165, cy + 60), (cx + 120, cy + 215), (cx - 120, cy + 215)],
              fill=(30, 30, 40, 255))                                                                  # jaw guard
    d.arc((cx - 212, cy - 222, cx + 212, cy + 212), 200, 340, fill=(255, 60, 200, 255), width=7)       # magenta rim
    vh = 36 + 10 * m
    d.rounded_rectangle((cx - 165, cy - 40 - vh / 2, cx + 165, cy - 40 + vh / 2), int(vh / 2),
                        fill=(60, 220, 255, 255))                                                      # visor
    sh = max(3, (14 + 10 * m) * (1 - blink))
    for sx in (-70, 70):
        d.rounded_rectangle((cx + sx - 36, cy - 40 - sh / 2, cx + sx + 36, cy - 40 + sh / 2), 6,
                            fill=(235, 255, 255, 255))


def pres_B(d, m, blink, t):
    """Wireframe hologram face (as in sample_hologram_B.mp4) scaled up, on projector rings."""
    cx, cy = PCX, PCY - 20 + 5 * math.sin(t * .9)
    s = 2.1
    def P(x, y): return (cx + x * s, cy + y * s)
    c = (80, 235, 255, 255)
    face = [P(0, -125), P(-75, -88), P(-105, -5), P(-85, 95), P(0, 160), P(85, 95), P(105, -5), P(75, -88)]
    d.polygon(face, fill=(10, 60, 70, 150))
    fc = (70, 220, 240, 150)
    for a, b in [((0, -125), (0, -70)), ((-75, -88), (0, -70)), ((75, -88), (0, -70)), ((-105, -5), (0, 10)),
                 ((105, -5), (0, 10)), ((0, -70), (-40, 10)), ((0, -70), (40, 10)), ((-40, 10), (0, 10)),
                 ((40, 10), (0, 10)), ((0, 10), (-85, 95)), ((0, 10), (85, 95)), ((-85, 95), (0, 120)),
                 ((85, 95), (0, 120)), ((0, 120), (0, 160)), ((-105, -5), (-40, 10)), ((105, -5), (40, 10))]:
        d.line([P(*a), P(*b)], fill=fc, width=2)
    d.line(face + [face[0]], fill=c, width=5, joint="curve")
    eh = max(2, 11 * (1 - blink))
    for ex in (-48, 48):
        x, y = P(ex, -18)
        d.ellipse((x - 46, y - eh * 2, x + 46, y + eh * 2), outline=(235, 255, 255, 255), width=5)
        d.ellipse((x - 11, y - min(11, eh * 2), x + 11, y + min(11, eh * 2)), fill=(255, 255, 255, 255))
    mx, my = P(0, 92)
    mh = 5 + 34 * m
    mw = 72 - 14 * m
    d.ellipse((mx - mw, my - mh / 2, mx + mw, my + mh / 2), outline=(235, 255, 255, 255), width=5)
    for i, (rw, oy) in enumerate([(230, 380), (270, 410), (250, 440)]):  # projector rings
        y = cy + oy + 2 * math.sin(t * 2 + i)
        d.ellipse((cx - rw, y - 20, cx + rw, y + 20), outline=(70, 230, 255, 220), width=3)


def pres_C(d, m, blink, t):
    """Red machine eye; the core swells and brightens with the voice."""
    cx, cy = PCX, PCY + 80
    d.ellipse((cx - 250, cy - 250, cx + 250, cy + 250), fill=(42, 42, 46, 255), outline=(70, 70, 76, 255), width=6)
    for i in range(12):
        a = math.radians(i * 30 + t * 8)
        d.line([(cx + 205 * math.cos(a), cy + 205 * math.sin(a)), (cx + 228 * math.cos(a), cy + 228 * math.sin(a))],
               fill=(95, 95, 100, 255), width=5)
    d.ellipse((cx - 175, cy - 175, cx + 175, cy + 175), fill=(24, 24, 26, 255))
    r = 92 + 26 * m + 5 * math.sin(t * 2.2)
    for k, (rr, col) in enumerate([(r, (200, 10, 20)), (r * .78, (240, 30, 40)), (r * .5, (255, 90, 95))]):
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=col + (255,))
    d.ellipse((cx - 16, cy - 16, cx + 16, cy + 16), fill=(255, 245, 245, 255))


def pres_D(d, m, blink, t):
    """Grey retro robot with antenna; mouth slot opens with the voice."""
    cx, cy = PCX, PCY - 10 + 4 * math.sin(t * 1.2)
    d.rounded_rectangle((cx - 240, cy + 300, cx + 240, cy + 620), 90, fill=(150, 145, 175, 255))     # body
    d.rectangle((cx - 70, cy + 220, cx + 70, cy + 320), fill=(110, 105, 135, 255))                    # neck
    d.line([(cx, cy - 230), (cx, cy - 300)], fill=(170, 165, 190, 255), width=8)                      # antenna
    d.ellipse((cx - 22, cy - 330, cx + 22, cy - 286), fill=(255, 90, 200, 255))
    d.rounded_rectangle((cx - 210, cy - 235, cx + 210, cy + 235), 70, fill=(186, 184, 198, 255))     # head
    d.rounded_rectangle((cx - 210, cy - 235, cx + 210, cy - 110), 70, fill=(206, 204, 216, 255))
    d.rectangle((cx - 210, cy - 150, cx + 210, cy - 110), fill=(186, 184, 198, 255))
    d.rounded_rectangle((cx - 165, cy - 80, cx + 165, cy + 60), 50, fill=(30, 28, 48, 255))          # visor
    eh = max(4, 34 * (1 - blink))
    for ex in (-78, 78):
        d.rounded_rectangle((cx + ex - 50, cy - 10 - eh / 2, cx + ex + 50, cy - 10 + eh / 2), int(min(eh, 34) / 2),
                            fill=(220, 250, 255, 255))
    mh = 10 + 30 * m
    d.rounded_rectangle((cx - 80, cy + 135 - mh / 2, cx + 80, cy + 135 + mh / 2), 5, fill=(110, 105, 135, 255))


PRES_GLOW = {"A": 0.35, "B": 0.9, "C": 0.9, "D": 0.12}
PRES = {"A": pres_A, "B": pres_B, "C": pres_C, "D": pres_D}


# ------------------------------------------------------------------ header / overlays
def header(design, line1, line2, terminal_lines=None):
    """Static text layer (RGBA) for the design: kicker, 2-line headline, logo slot, design extras."""
    p = PAL[design]
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    fk = font(F_MONO, 34)
    if design == "C":
        d.text((W // 2, 192), "⚠  " + p["kick"] + "  ⚠", font=font(F_SYM, 40), fill=p["kicker"] + (255,), anchor="mm")
        ky = 192
    elif design == "B":
        d.text((W // 2, 250), "◢ " + p["kick"] + " ◣", font=font(F_SYM, 34), fill=p["kicker"] + (255,), anchor="mm")
        ky = 250
    else:
        d.text((W // 2, 250), p["kick"], font=fk, fill=p["kicker"] + (255,), anchor="mm")
        ky = 250
    f1 = fit_font(d, line1, F_HEAD, 92, 990, 54)
    f2 = fit_font(d, line2, F_HEAD, 84, 990, 50)
    y1, y2 = ky + 130, ky + 245
    d.text((W // 2, y1), line1, font=f1, fill=p["line1"] + (255,), anchor="mm")
    d.text((W // 2, y2), line2, font=f2, fill=p["line2"] + (255,), anchor="mm")
    if design == "C" and terminal_lines:
        ft = font(F_MONO, 26)
        for i, ln in enumerate(terminal_lines[:2]):
            col = (90, 255, 110, 255) if ln.startswith(">") else (255, 90, 90, 255)
            d.text((120, 672 + i * 40), ln, font=ft, fill=col)
    return lay


def hud_B(stats):
    """THREAT LEVEL / second stat brackets at the sides of the face (design B)."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    c = (70, 230, 255, 255)
    for (x0, label, val, vc) in [(40, stats[0][0], stats[0][1], (240, 250, 255, 255)),
                                 (770, stats[1][0], stats[1][1], (255, 95, 110, 255))]:
        y0, w, h, k = 1250, 270, 120, 22
        for (ax, ay, bx, by) in [(x0, y0, x0 + k, y0), (x0, y0, x0, y0 + k), (x0 + w, y0, x0 + w - k, y0),
                                 (x0 + w, y0, x0 + w, y0 + k), (x0, y0 + h, x0 + k, y0 + h), (x0, y0 + h, x0, y0 + h - k),
                                 (x0 + w, y0 + h, x0 + w - k, y0 + h), (x0 + w, y0 + h, x0 + w, y0 + h - k)]:
            d.line([(ax, ay), (bx, by)], fill=c, width=4)
        d.text((x0 + 24, y0 + 22), label, font=font(F_MONO, 24), fill=c)
        d.text((x0 + 24, y0 + 56), val, font=font(F_MONO, 44), fill=vc)
    return lay


def caption_layer(design, text, source):
    p = PAL[design]
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if text:
        chamfer_box(d, CAP_BOX, p["border"] + (255,))
        d.rectangle((CAP_BOX[0] + 40, CAP_BOX[1] - 7, CAP_BOX[0] + 170, CAP_BOX[1] + 1), fill=p["tab"] + (255,))
        words, lines, cur = text.split(), [], ""
        f = font(F_BOLD, 50)
        for w_ in words:
            test = (cur + " " + w_).strip()
            if d.textlength(test, font=f) <= 800:
                cur = test
            else:
                lines.append(cur); cur = w_
        lines.append(cur)
        lines = lines[:2]
        cy = (CAP_BOX[1] + CAP_BOX[3]) / 2 - (len(lines) - 1) * 33
        for i, ln in enumerate(lines):
            d.text((W // 2, cy + i * 66), ln, font=f, fill=(245, 248, 255, 255), anchor="mm")
    d.text((W // 2, CAP_BOX[3] + 34), source, font=font(F_MONO, 22), fill=(170, 190, 205, 255), anchor="mm")
    return lay


def compose(base_np, layers):
    img = Image.fromarray(base_np.astype(np.uint8)).convert("RGBA")
    for l in layers:
        img.alpha_composite(l)
    return img.convert("RGB")
