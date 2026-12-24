#!/usr/bin/env python3
"""Per-frame motion for templates A-D: animated backgrounds, text entrances,
pop-in karaoke captions, HUD slide-ins, terminal typing and a slow camera push-in.
Everything is cheap vector drawing so a 35 s clip renders in ~2 min on 2-4 CPUs."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import templates as T

W, H = T.W, T.H


def ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def glow_line(d, pts, col, width):
    d.line(pts, fill=col[:3] + (60,), width=width * 4)
    d.line(pts, fill=col[:3] + (255,), width=width)


# ------------------------------------------------------------ animated backgrounds
def anim_A(d, t):
    hy = 1330
    for k in range(14):
        z = (k + (t * 0.6) % 1) / 14
        y = hy + (H - hy) * (z ** 2.2)
        glow_line(d, [(0, y), (W, y)], (255, 40, 200), 3)
    rng = np.random.default_rng(3)
    for _ in range(170):
        x, y = int(rng.integers(0, W)), int(rng.integers(560, 1330))
        cyan = rng.random() < .5
        s = int(rng.integers(6, 12)); ph = rng.uniform(0, 6.28); sp = rng.uniform(1.5, 4)
        a = int(110 + 145 * (0.5 + 0.5 * math.sin(t * sp + ph)))
        y = (y - t * 12 * sp) % 770 + 560
        c = (90, 220, 255, a) if cyan else (255, 70, 210, a)
        d.rectangle((x, y, x + s, y + s), fill=c)


def anim_B(d, t):
    cx, cy, R = T.PCX, T.PCY - 20, 330
    c = (70, 230, 255)
    rot = t * 10
    for i in range(120):
        a = math.radians(i * 3 + rot)
        r1, r2 = R + 34, R + (50 if i % 5 == 0 else 42)
        d.line([(cx + r1 * math.cos(a), cy + r1 * math.sin(a)), (cx + r2 * math.cos(a), cy + r2 * math.sin(a))],
               fill=c + (170,), width=2)
    for w_, a in [(14, 50), (5, 255)]:
        d.arc((cx - R, cy - R, cx + R, cy + R), 0, 360, fill=c + (a,), width=w_)
    for s, e in [(200, 330), (20, 120)]:
        for w_, a in [(20, 50), (7, 255)]:
            d.arc((cx - R + 40, cy - R + 40, cx + R - 40, cy + R - 40), s + t * 35, e + t * 35, fill=c + (a,), width=w_)
    for s, e in [(100, 160), (280, 350)]:
        d.arc((cx - R - 70, cy - R - 70, cx + R + 70, cy + R + 70), s - t * 22, e - t * 22, fill=c + (140,), width=3)
    sy = (t * 220) % (H + 200) - 100  # scan line
    d.rectangle((0, sy, W, sy + 3), fill=c + (45,))


_RAIN = None


def anim_C(d, t):
    global _RAIN
    f = T.font(T.F_MONO, 26)
    if _RAIN is None:
        rng = np.random.default_rng(11)
        _RAIN = [(col, rng.uniform(0, H + 400), rng.uniform(90, 220), int(rng.integers(6, 16)),
                  [("1" if rng.random() < .5 else "0") for _ in range(16)]) for col in range(0, W, 46)]
    for col, y0, sp, n, chars in _RAIN:
        y = (y0 + t * sp) % (H + 400) - 200
        for k in range(n):
            a = max(25, 170 - k * 12)
            d.text((col + 8, y - k * 34), chars[k], font=f, fill=(40, 255, 90, a))
    # hazard banner stripes scrolling
    band_y = 150
    off = (t * 60) % 46
    for x in range(-100, W + 100, 46):
        xx = x + off
        d.polygon([(xx, band_y + 84), (xx + 24, band_y + 84), (xx + 64, band_y), (xx + 40, band_y)], fill=(215, 45, 50, 120))


def anim_D(d, t):
    hy = 1180
    for k in range(14):
        z = (k + (t * 0.5) % 1) / 14
        y = hy + (H - hy) * (z ** 2.2)
        glow_line(d, [(0, y), (W, y)], (255, 60, 210), 3)
    for i in range(3):  # drifting light streaks across the sky
        x = (t * (60 + 30 * i) + i * 400) % (W + 400) - 200
        y = 520 + i * 90
        d.line([(x, y), (x + 160, y)], fill=(255, 200, 255, 70), width=3)


ANIM = {"A": anim_A, "B": anim_B, "C": anim_C, "D": anim_D}


# ------------------------------------------------------------ text pieces (pre-baked with glow)
def baked(text, fpath, size, color, glow, maxw=990, minsize=46):
    tmp = Image.new("RGBA", (10, 10))
    f = T.fit_font(ImageDraw.Draw(tmp), text, fpath, size, maxw, minsize)
    l, tp, r, b = f.getbbox(text)
    pad = 40
    lay = Image.new("RGBA", (r - l + pad * 2, b - tp + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(lay).text((pad - l, pad - tp), text, font=f, fill=color + (255,))
    g = Image.new("RGBA", lay.size, glow + (0,))
    g.putalpha(lay.split()[3].filter(ImageFilter.GaussianBlur(12)).point(lambda v: min(255, int(v * 1.6))))
    out = Image.alpha_composite(g, lay)
    return out


class Header:
    def __init__(self, design, line1, line2, kick=None):  # kick: optional header text (spec reel.kick)
        p = dict(T.PAL[design], **({"kick": kick.strip("◢◣⚠ ")} if kick else {}))
        self.k = design
        ky = 192 if design == "C" else 250
        if design == "C":
            kt, kf = "⚠  " + p["kick"] + "  ⚠", T.F_SYM
        elif design == "B":
            kt, kf = "◢ " + p["kick"] + " ◣", T.F_SYM
        else:
            kt, kf = p["kick"], T.F_MONO
        self.kick = baked(kt, kf, 36 if design == "C" else 34, p["kicker"], p["kicker"])
        self.l1 = baked(line1, T.F_HEAD, 92, p["line1"], p["glow1"])
        self.l2 = baked(line2, T.F_HEAD, 84, p["line2"], p["glow2"])
        self.ky, self.y1, self.y2 = ky, ky + 130, ky + 245

    def draw(self, img, t):
        def put(piece, cy, start, dx=0, dy=60):
            e = ease((t - start) / 0.6)
            if e <= 0:
                return
            a = piece.copy()
            if e < 1:
                a.putalpha(a.split()[3].point(lambda v: int(v * e)))
            x = W // 2 - a.width // 2 + int(dx * (1 - e))
            y = int(cy - a.height // 2 + dy * (1 - e) + 3 * math.sin(t * 1.4 + start * 5))
            img.alpha_composite(a, (x, y))
        flick = 1 if t > 0.5 or int(t * 20) % 2 else 0
        if flick:
            put(self.kick, self.ky, 0.0, dy=0)
        put(self.l1, self.y1, 0.15, dx=-80, dy=0)
        put(self.l2, self.y2, 0.45, dx=80, dy=0)


def hud_B(img, stats, t):
    c = (70, 230, 255, 255)
    d = ImageDraw.Draw(img)
    for side, (label, val) in zip((0, 1), stats):
        e = ease((t - 0.8 - side * 0.2) / 0.5)
        if e <= 0:
            continue
        x0 = (40 - int(320 * (1 - e))) if side == 0 else (770 + int(320 * (1 - e)))
        y0, w, h, k = 1250, 270, 120, 22
        for (ax, ay, bx, by) in [(0, 0, k, 0), (0, 0, 0, k), (w, 0, w - k, 0), (w, 0, w, k), (0, h, k, h),
                                 (0, h, 0, h - k), (w, h, w - k, h), (w, h, w, h - k)]:
            d.line([(x0 + ax, y0 + ay), (x0 + bx, y0 + by)], fill=c, width=4)
        d.text((x0 + 24, y0 + 22), label, font=T.font(T.F_MONO, 24), fill=c)
        vc = (240, 250, 255, 255) if side == 0 else (255, 95, 110, 255)
        if side == 1 and int(t * 2) % 2:
            vc = (255, 160, 170, 255)
        d.text((x0 + 24, y0 + 56), val, font=T.font(T.F_MONO, 44), fill=vc)


def terminal_C(img, lines, t):
    d = ImageDraw.Draw(img)
    ft = T.font(T.F_MONO, 26)
    shown = int(max(0, t - 0.6) * 28)
    for i, ln in enumerate(lines[:2]):
        n = max(0, min(len(ln), shown - sum(len(x) for x in lines[:i])))
        col = (90, 255, 110, 255) if ln.startswith(">") else (255, 90, 90, 255)
        txt = ln[:n]
        if 0 < n < len(ln) or (i == len(lines[:2]) - 1 and n == len(ln) and int(t * 2) % 2):
            txt += "_"
        d.text((120, 672 + i * 40), txt, font=ft, fill=col)


# ------------------------------------------------------------ captions
class Captions:
    """Pop-in caption box; words light up as they are spoken (karaoke)."""
    def __init__(self, design, groups, source, keywords=()):
        self.k, self.groups, self.source = design, groups, source
        self.kw = {w.lower().strip(".,'") for w in keywords}
        self.f = T.font(T.F_BOLD, 50)
        self.box_cache = {}

    def _box(self):
        if "box" not in self.box_cache:
            p = T.PAL[self.k]
            lay = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            b = (T.CAP_BOX[0], 20, T.CAP_BOX[2], 20 + T.CAP_BOX[3] - T.CAP_BOX[1])
            T.chamfer_box(d, b, p["border"] + (255,))
            d.text((W // 2, b[3] + 34), self.source, font=T.font(T.F_MONO, 22), fill=(170, 190, 205, 255), anchor="mm")
            self.box_cache["box"] = lay
        return self.box_cache["box"]

    def draw(self, img, t):
        cur = next((g for g in self.groups if g[0] <= t < g[1] + 0.15), None)
        p = T.PAL[self.k]
        box = self._box()
        if cur is None:
            img.alpha_composite(box, (0, T.CAP_BOX[1] - 20))
            return
        e = ease((t - cur[0]) / 0.18)
        dy = int(26 * (1 - e))
        img.alpha_composite(box, (0, T.CAP_BOX[1] - 20 + dy))
        d = ImageDraw.Draw(img)
        tab_x = T.CAP_BOX[0] + 40 + int(((t - cur[0]) / max(0.3, cur[1] - cur[0])) * 700)
        tab_x = min(tab_x, T.CAP_BOX[2] - 170)
        d.rectangle((tab_x, T.CAP_BOX[1] - 7 + dy, tab_x + 130, T.CAP_BOX[1] + 1 + dy), fill=p["tab"] + (255,))
        words = cur[2].split()
        lines, cur_l = [], []
        for w_ in words:
            test = " ".join(cur_l + [w_])
            if d.textlength(test, font=self.f) <= 800 or not cur_l:
                cur_l.append(w_)
            else:
                lines.append(cur_l); cur_l = [w_]
        lines.append(cur_l)
        lines = lines[:2]
        total = sum(len(w_) + 1 for w_ in words)
        spoken = (t - cur[0]) / max(0.2, cur[1] - cur[0]) * total
        cy = (T.CAP_BOX[1] + T.CAP_BOX[3]) / 2 - (len(lines) - 1) * 33 + dy
        acc = 0
        hi = p["tab"] if self.k != "D" else (255, 120, 220)
        for li, ln in enumerate(lines):
            full = " ".join(ln)
            x = W // 2 - d.textlength(full, font=self.f) / 2
            for w_ in ln:
                acc += len(w_) + 1
                key = w_.lower().strip(".,'?!") in self.kw
                if acc <= spoken + 1:
                    col = hi + (255,) if key else (255, 255, 255, 255)
                else:
                    col = (150, 160, 175, 255)
                d.text((x, cy + li * 66), w_, font=self.f, fill=col, anchor="lm")
                x += d.textlength(w_ + " ", font=self.f)


def camera(img, t, dur, loop=False):
    """Slow push-in (1.00 -> 1.04) so the whole frame is never static.
    loop=True: push in and back out (sin) so the last frame matches the first."""
    z = 1.0 + (0.04 * math.sin(math.pi * t / max(dur, 1)) if loop else 0.04 * (t / max(dur, 1)))
    if z <= 1.0005:
        return img
    cw, ch = int(W / z), int(H / z)
    x0, y0 = (W - cw) // 2, int((H - ch) * 0.45)
    return img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)
