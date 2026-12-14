#!/usr/bin/env python3
"""Render a clip from a spec using templates A-D. Usage: render_v2.py spec.json out.mp4"""
import json, math, os, subprocess, sys, time
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import templates as T
from render import tts, envelope, music, SR, FPS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(spec_path, out):
    sp = json.load(open(spec_path)); k = sp["design"]; t0 = time.time()
    audio, segs = tts(sp["lines"], sp.get("voice", "am_michael"), sp["model_dir"])
    # captions = whole sentences (max 2 lines in the box)
    caps, t = [], 0.35
    for ln in sp["lines"]:
        st = [s for s in segs if s[0] >= t - 1e-6]
        dur = sum(s[1] - s[0] for s in segs if s[2] in ln and s[0] >= t - 1e-6)
    groups = []  # regroup 4-word segs into ~8-word captions
    buf = []
    for s in segs:
        buf.append(s)
        if len(buf) == 2: groups.append((buf[0][0], buf[-1][1], " ".join(b[2] for b in buf))); buf = []
    if buf: groups.append((buf[0][0], buf[-1][1], " ".join(b[2] for b in buf)))
    dur = len(audio) / SR; n = int(math.ceil(dur * FPS)); env = envelope(audio, n)
    mix = audio + music(len(audio)); mix = mix / max(1.0, np.abs(mix).max() / 0.89)
    wav = out + ".wav"; sf.write(wav, mix, SR)
    base = T.BG[k](0.0)
    logo = Image.open(os.path.join(ROOT, "assets/brand/logo_badge.png")).convert("RGBA").resize((120, 120), Image.LANCZOS)
    hdr = T.header(k, sp["line1"], sp["line2"], sp.get("terminal"))
    base = T.glow_add(base, hdr, 10, 0.6)
    over = [T.hud_B(sp["hud"])] if k == "B" and sp.get("hud") else []
    lg = Image.new("RGBA", (T.W, T.H), (0, 0, 0, 0)); lg.paste(logo, (T.W // 2 - 60, 40), logo); over.append(lg)
    capcache = {}
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{T.W}x{T.H}",
        "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-g", "60", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", "-shortest", out],
        stdin=subprocess.PIPE)
    rng = np.random.default_rng(7); blinks = set(); f = 0
    while f < n: f += int(rng.integers(75, 140)); blinks.update(range(f, f + 4))
    x0, y0, x1, y1 = 180, 380, 900, 1700  # presenter region (glow computed only here)
    for i in range(n):
        tt = i / FPS
        lay = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        d_shift = _Shift(d, -x0, -y0)
        T.PRES[k](d_shift, float(env[i]), 1.0 if i in blinks else 0.0, tt)
        fr = base.copy()
        fr[y0:y1, x0:x1] = T.glow_add(base[y0:y1, x0:x1], lay, 14, T.PRES_GLOW[k])
        cur = next((g for g in groups if g[0] <= tt < g[1] + 0.15), None)
        key = cur[2] if cur else ""
        if key not in capcache: capcache[key] = T.caption_layer(k, key, sp["source_label"])
        img = T.compose(fr, over + [capcache[key]])
        enc.stdin.write(img.tobytes())
    enc.stdin.close(); enc.wait(); os.remove(wav)
    print(json.dumps({"design": k, "duration_s": round(dur, 2), "frames": n, "wall_s": round(time.time() - t0, 1)}))


class _Shift:
    """Wraps ImageDraw so presenter code can draw in frame coordinates on a cropped layer."""
    def __init__(self, d, dx, dy): self.d, self.dx, self.dy = d, dx, dy
    def _p(self, v):
        if isinstance(v, (list, tuple)) and v and isinstance(v[0], (list, tuple)):
            return [(x + self.dx, y + self.dy) for x, y in v]
        if isinstance(v, (list, tuple)) and len(v) == 4 and not isinstance(v[0], (list, tuple)):
            return (v[0] + self.dx, v[1] + self.dy, v[2] + self.dx, v[3] + self.dy)
        return v
    def __getattr__(self, name):
        fn = getattr(self.d, name)
        return lambda xy, *a, **kw: fn(self._p(xy), *a, **kw)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
