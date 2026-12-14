#!/usr/bin/env python3
"""News inserts that make a clip feel like a real news story without copyrighted media.

Everything here is drawn by us: a newspaper-style clipping that quotes a verified
headline/sentence (short quote + outlet name, no logos, no photos from the article),
a rubber "VERIFIED" stamp, pop stickers and a tick-box checklist. An optional
"image" insert shows a public-domain/official picture from assets/public_domain/
(only files listed in that folder's LICENSES.json are allowed).

Spec field, e.g.:
"inserts": [
  {"line": 1, "type": "clip", "outlet": "GOOGLE SAFETY BLOG", "date": "DEC 10, 2026",
   "headline": "Our latest fraud and scams advisory",
   "quote": "scammers now use real-time face-swapping and voice-cloning software",
   "highlight": "face-swapping and voice-cloning", "stamp": "VERIFIED"},
  {"line": 2, "type": "sticker", "text": "NOT PROOF!"},
  {"line": 4, "type": "checklist", "items": ["End the call", "Never share a passcode"]}
]
"line" is the index of the narration line during which the insert is on screen.
"""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import templates as T

W, H = T.W, T.H
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERIF_B = os.path.join(ROOT, "assets/fonts/LiberationSerif-Bold.ttf")    # SIL OFL 1.1
SERIF_I = os.path.join(ROOT, "assets/fonts/LiberationSerif-Italic.ttf")  # SIL OFL 1.1


def ease(x):
    x = min(1.0, max(0.0, x)); return 1 - (1 - x) ** 3


def back(x):  # overshoot ease for "pop"
    x = min(1.0, max(0.0, x)); c = 1.9; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def wrap(d, text, f, maxw):
    out, cur = [], []
    for w in text.split():
        if cur and d.textlength(" ".join(cur + [w]), font=f) > maxw:
            out.append(" ".join(cur)); cur = [w]
        else:
            cur.append(w)
    if cur: out.append(" ".join(cur))
    return out


def shadowed(card, blur=18, off=(10, 16), alpha=150):
    pad = blur * 3
    out = Image.new("RGBA", (card.width + pad * 2, card.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0)); sh.putalpha(card.split()[3].point(lambda v: v * alpha // 255))
    out.alpha_composite(sh, (pad + off[0], pad + off[1]))
    out = out.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(card, (pad, pad))
    return out


# ------------------------------------------------------------------ clipping
class Clipping:
    """Torn newspaper clipping: masthead, date, headline, quoted sentence; highlighter sweep."""
    CW = 860

    def __init__(self, ins):
        self.ins = ins
        rng = np.random.default_rng(5)
        tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        fm, fd = T.font(T.F_MONO, 26), T.font(T.F_MONO, 22)
        fh, fq = T.font(SERIF_B, 64), T.font(SERIF_I, 44)
        inner = self.CW - 110
        hl = wrap(tmp, ins["headline"], fh, inner)
        ql = wrap(tmp, "“" + ins["quote"] + "”", fq, inner)
        ch = 70 + 40 + 30 + 24 + len(hl) * 74 + 30 + len(ql) * 58 + 70
        paper = np.full((ch, self.CW, 3), (244, 239, 226), np.float32)
        paper += rng.normal(0, 5, (ch, self.CW, 1))  # grain
        yy = np.linspace(0, 1, ch)[:, None, None]; paper -= 14 * yy  # slight age gradient
        card = Image.fromarray(np.clip(paper, 0, 255).astype(np.uint8)).convert("RGBA")
        # torn top/bottom edges
        mask = Image.new("L", card.size, 255); md = ImageDraw.Draw(mask)
        for edge in (0, 1):
            pts, x = [], 0
            while x <= self.CW:
                j = int(rng.integers(4, 18)); pts.append((x, j if edge == 0 else ch - j)); x += int(rng.integers(10, 26))
            pts.append((self.CW, 0 if edge == 0 else ch))
            poly = [(0, 0)] + pts + [(self.CW, 0)] if edge == 0 else [(0, ch)] + pts + [(self.CW, ch)]
            md.polygon(poly, fill=0)
        card.putalpha(mask)
        d = ImageDraw.Draw(card)
        x0, y = 55, 60
        d.text((x0, y), ins["outlet"], font=fm, fill=(30, 30, 30, 255)); y += 40
        d.line((x0, y, self.CW - x0, y), fill=(30, 30, 30, 255), width=4)
        d.line((x0, y + 8, self.CW - x0, y + 8), fill=(30, 30, 30, 255), width=1); y += 24
        d.text((x0, y), ins.get("date", ""), font=fd, fill=(90, 90, 90, 255)); y += 46
        for ln in hl:
            d.text((x0, y), ln, font=fh, fill=(15, 15, 15, 255)); y += 74
        y += 24
        self.qlines, self.qy, self.fq, self.x0 = ql, y, fq, x0
        self.base = card
        # highlight span per quote line (pixel ranges)
        self.spans = []
        hi = ins.get("highlight", "")
        full = " ".join(ql)
        if hi and hi in full:
            a, b = full.index(hi), full.index(hi) + len(hi); pos = 0
            for i, ln in enumerate(ql):
                s, e = max(a, pos), min(b, pos + len(ln))
                if s < e:
                    xs = x0 + tmp.textlength(ln[:s - pos], font=fq); xe = x0 + tmp.textlength(ln[:e - pos], font=fq)
                    self.spans.append((i, xs, xe))
                pos += len(ln) + 1
        self.stamp = Stamp(ins["stamp"]) if ins.get("stamp") else None

    def render(self, tl):
        card = self.base.copy(); d = ImageDraw.Draw(card, "RGBA")
        # highlighter sweeps in 0.7-1.4 s
        hp = ease((tl - 0.7) / 0.7); tot = sum(e - s for _, s, e in self.spans) or 1; done = hp * tot
        for i, s, e in self.spans:
            w = min(e - s, max(0, done)); done -= (e - s)
            if w > 0:
                yy = self.qy + i * 58
                d.rectangle((s - 4, yy + 4, s + w + 4, yy + 52), fill=(255, 226, 40, 150))
        for i, ln in enumerate(self.qlines):
            d.text((self.x0, self.qy + i * 58), ln, font=self.fq, fill=(35, 35, 35, 255))
        return card

    def draw(self, img, tl, dur):
        e_in = ease(tl / 0.45); e_out = ease((tl - (dur - 0.35)) / 0.35)
        if e_in <= 0 or e_out >= 1: return
        card = shadowed(self.render(tl))
        ang = -3.5 + 1.5 * e_in + 0.6 * math.sin(tl * 1.7)
        card = card.rotate(ang, resample=Image.BICUBIC, expand=True)
        cx = W // 2 + int((1 - e_in) * 900) - int(e_out * 900)
        cy = 930 + int(4 * math.sin(tl * 2.1))
        img.alpha_composite(card, (cx - card.width // 2, cy - card.height // 2))
        if self.stamp:
            self.stamp.draw(img, tl - 1.5, (cx + 250, cy + card.height // 2 - 150))


class Stamp:
    def __init__(self, text):
        f = T.font(T.F_HEAD, 64)
        tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        tw = int(tmp.textlength(text, font=f))
        lay = Image.new("RGBA", (tw + 80, 130), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        col = (215, 30, 45, 235)
        d.rounded_rectangle((6, 6, lay.width - 6, lay.height - 6), 16, outline=col, width=8)
        d.text((lay.width // 2, lay.height // 2), text, font=f, fill=col, anchor="mm")
        rng = np.random.default_rng(9)  # worn ink
        a = np.asarray(lay.split()[3], np.float32) * (rng.random((lay.height, lay.width)) > 0.12)
        lay.putalpha(Image.fromarray(a.astype(np.uint8)))
        self.lay = lay.rotate(-12, resample=Image.BICUBIC, expand=True)

    def draw(self, img, tl, center):
        if tl <= 0: return
        s = 1.8 - 0.8 * ease(tl / 0.18)
        a = min(1.0, tl / 0.1)
        lay = self.lay.resize((int(self.lay.width * s), int(self.lay.height * s)), Image.BICUBIC)
        if a < 1: lay.putalpha(lay.split()[3].point(lambda v: int(v * a)))
        shake = int(10 * math.sin(tl * 60) * max(0, 1 - tl / 0.3)) if tl > 0.18 else 0
        img.alpha_composite(lay, (center[0] - lay.width // 2 + shake, center[1] - lay.height // 2))


# ------------------------------------------------------------------ sticker
class Sticker:
    def __init__(self, ins):
        sc = ins.get("scale", 1.0)
        f = T.font(T.F_HEAD, int(70 * sc))
        tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        tw = int(tmp.textlength(ins["text"], font=f))
        w, h = tw + int(120 * sc), int(150 * sc)
        lay = Image.new("RGBA", (w + 20, h + 50), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        bg = tuple(ins.get("color", (255, 214, 0)))
        d.rounded_rectangle((10, 10, w + 10, h + 10), 40, fill=(255, 255, 255, 255))  # die-cut white border
        d.rounded_rectangle((20, 20, w, h), 32, fill=bg + (255,))
        d.polygon([(60, h - 4), (120, h - 4), (70, h + 40)], fill=(255, 255, 255, 255))  # speech tail
        d.polygon([(70, h - 8), (112, h - 8), (76, h + 26)], fill=bg + (255,))
        d.text((w // 2 + 10, h // 2 + 14), ins["text"], font=f, fill=(20, 20, 20, 255), anchor="mm")
        self.lay = shadowed(lay, 10, (6, 8), 120)
        self.pos = tuple(ins.get("pos", (W // 2 + 150, 700)))

    def draw(self, img, tl, dur):
        if tl <= 0 or tl > dur: return
        s = back(tl / 0.35) * (1 - ease((tl - (dur - 0.25)) / 0.25))
        if s <= 0.02: return
        ang = 8 * math.sin(tl * 3)
        lay = self.lay.resize((max(1, int(self.lay.width * s)), max(1, int(self.lay.height * s))), Image.BICUBIC)
        lay = lay.rotate(ang, resample=Image.BICUBIC, expand=True)
        img.alpha_composite(lay, (self.pos[0] - lay.width // 2, self.pos[1] - lay.height // 2))


# ------------------------------------------------------------------ checklist
class Checklist:
    def __init__(self, ins):
        self.items = ins["items"]; self.f = T.font(T.F_HEAD, 58)

    def draw(self, img, tl, dur):
        if tl <= 0: return
        e_out = ease((tl - (dur - 0.3)) / 0.3)
        n = len(self.items); rowh = 120; w = 860; h = 60 + n * rowh
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.rounded_rectangle((0, 0, w - 1, h - 1), 34, fill=(250, 250, 252, 240))
        step = dur * 0.55 / n
        for i, it in enumerate(self.items):
            ti = tl - 0.15 - i * step
            y = 30 + i * rowh; ea = 0.35 + 0.65 * ease(ti / 0.25)
            d.rounded_rectangle((40, y + 15, 120, y + 95), 16, outline=(30, 30, 30, 255), width=6)
            ck = ease((ti - 0.25) / 0.3)
            if ck > 0:
                p1, p2, p3 = (52, y + 55), (75, y + 80), (112, y + 25)
                if ck < .5:
                    q = ck / .5; d.line([p1, (p1[0] + (p2[0] - p1[0]) * q, p1[1] + (p2[1] - p1[1]) * q)], fill=(20, 170, 80, 255), width=12)
                else:
                    q = (ck - .5) / .5
                    d.line([p1, p2, (p2[0] + (p3[0] - p2[0]) * q, p2[1] + (p3[1] - p2[1]) * q)], fill=(20, 170, 80, 255), width=12, joint="curve")
            d.text((150, y + 55), it, font=self.f, fill=(20, 20, 20, int(255 * ea)), anchor="lm")
        lay = shadowed(lay, 14, (8, 12), 130)
        x = W // 2 - lay.width // 2 - int(e_out * 1000)
        y = 900 - lay.height // 2 + int(30 * (1 - ease(tl / 0.35)))
        img.alpha_composite(lay, (x, y))


# ------------------------------------------------------------------ official image
class OfficialImage:
    """Public-domain/official image in a polaroid frame with credit line (must be listed in LICENSES.json)."""
    def __init__(self, ins):
        lic = json.load(open(os.path.join(ROOT, "assets/public_domain/LICENSES.json")))
        meta = lic[ins["file"]]  # KeyError = not cleared, refuse to render
        im = Image.open(os.path.join(ROOT, "assets/public_domain", ins["file"])).convert("RGB")
        im.thumbnail((780, 620))
        fr = Image.new("RGBA", (im.width + 40, im.height + 110), (252, 252, 250, 255))
        fr.paste(im, (20, 20))
        ImageDraw.Draw(fr).text((20, im.height + 45), meta["credit"], font=T.font(T.F_MONO, 22), fill=(60, 60, 60, 255))
        self.lay = shadowed(fr)

    def draw(self, img, tl, dur):
        e = ease(tl / 0.4); o = ease((tl - (dur - 0.3)) / 0.3)
        if e <= 0 or o >= 1: return
        lay = self.lay.rotate(4 - 2 * e, resample=Image.BICUBIC, expand=True)
        y = 840 - lay.height // 2 + int((1 - e) * 1200) - int(o * 1200)
        img.alpha_composite(lay, (W // 2 - lay.width // 2, y))


KINDS = {"clip": Clipping, "sticker": Sticker, "checklist": Checklist, "image": OfficialImage}


class Inserts:
    def __init__(self, spec, segs):
        self.items = []
        spans, k = [], 0  # render.tts splits each line into 4-word groups
        for ln in spec["lines"]:
            g = max(1, math.ceil(len(ln.split()) / 4)); spans.append((segs[k][0], segs[k + g - 1][1])); k += g
        for ins in spec.get("inserts", []):
            i = ins["line"]
            if i >= len(spans): continue
            s0, s1 = spans[i]
            if "until_line" in ins and ins["until_line"] < len(spans):
                s1 = spans[ins["until_line"]][0] - 0.3
            s0 += ins.get("delay", 0.0)
            self.items.append((s0, max(1.2, s1 - s0 + ins.get("hold", 0.3)), KINDS[ins["type"]](ins)))

    def active(self, t):
        return any(s0 <= t < s0 + d for s0, d, o in self.items if not isinstance(o, Sticker))

    def draw(self, img, t):
        for s0, dur, obj in self.items:
            if s0 <= t < s0 + dur:
                obj.draw(img, t - s0, dur)
