#!/usr/bin/env python3
"""Cover image (1080x1920 PNG) for a clip, in the clip's own Design A-D.
Same background, centred presenter, headline and logo as the video, with the hook
(spec "cover_hook", else fb_title) in the caption box. No AI image services, no paid assets.
Usage: cover.py spec.json out.png"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import templates as T
T.STATIC = True
import motion as M
from render_v2 import _Shift

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cover(sp, out, t=2.4):
    k = sp["design"]
    img = Image.fromarray(T.BG[k](0.0).astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (T.W, T.H), (0, 0, 0, 0)); M.ANIM[k](ImageDraw.Draw(ov, "RGBA"), t); img.alpha_composite(ov)
    fr = np.asarray(img.convert("RGB"), dtype=np.float32)
    x0, y0, x1, y1 = 180, 380, 900, 1700
    lay = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    T.PRES[k](_Shift(ImageDraw.Draw(lay), -x0, -y0), 0.35, 0.0, t)
    fr[y0:y1, x0:x1] = T.glow_add(fr[y0:y1, x0:x1], lay, 14, T.PRES_GLOW[k])
    img = Image.fromarray(fr.astype(np.uint8)).convert("RGBA")
    if k == "C" and sp.get("terminal"): M.terminal_C(img, sp["terminal"], 9.0)
    if k == "B" and sp.get("hud"): M.hud_B(img, sp["hud"], 9.0)
    M.Header(k, sp["line1"], sp["line2"], sp.get("reel", {}).get("kick")).draw(img, 3.0)
    hook = sp.get("cover_hook") or sp.get("fb_title") or ""
    img.alpha_composite(T.caption_layer(k, hook.upper(), sp.get("source_label", "")))
    logo = Image.open(os.path.join(ROOT, "assets/brand/logo_badge.png")).convert("RGBA").resize((120, 120), Image.LANCZOS)
    img.alpha_composite(logo, (T.W // 2 - 60, 40))
    img.convert("RGB").save(out, optimize=True)


if __name__ == "__main__":
    cover(json.load(open(sys.argv[1])), sys.argv[2])
    print(sys.argv[2])
