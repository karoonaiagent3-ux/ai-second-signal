#!/usr/bin/env python3
"""Render a clip with templates A-D + full motion. Usage: render_v3.py spec.json out.mp4"""
import json, math, os, subprocess, sys, time
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import templates as T
T.STATIC = True
import motion as M
import inserts as I
from render import tts, envelope, music, SR, FPS
from render_v2 import _Shift

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def caption_groups(lines, segs, per=8):
    """Word-timed caption groups of <= per words that never cross a sentence end."""
    words = []  # (start, end, word)
    for s0, s1, txt in segs:
        ws = txt.split(); tot = sum(len(w) + 1 for w in ws); t = s0
        for w in ws:
            d = (s1 - s0) * (len(w) + 1) / tot; words.append((t, t + d, w)); t += d
    out, buf = [], []
    for w in words:
        buf.append(w)
        if len(buf) >= per or w[2][-1] in ".?!":
            out.append((buf[0][0], buf[-1][1], " ".join(x[2] for x in buf))); buf = []
    if buf:
        out.append((buf[0][0], buf[-1][1], " ".join(x[2] for x in buf)))
    return out


def main(spec_path, out):
    sp = json.load(open(spec_path)); k = sp["design"]; t0 = time.time()
    loop = bool(sp.get("loop"))  # seamless replay: last line runs into the first, last frame == first frame
    audio, segs = tts(sp["lines"], sp.get("voice", "am_michael"), os.environ.get("MODEL_DIR", sp.get("model_dir", "models")),
                      **({"lead": 0.05, "tail": 0.2, "gap": 0.18} if loop else {}))
    groups = caption_groups(sp["lines"], segs)
    dur = len(audio) / SR; n = int(math.ceil(dur * FPS)); env = envelope(audio, n)
    mix = audio + music(len(audio)); mix = mix / max(1.0, np.abs(mix).max() / 0.89)
    wav = out + ".wav"; sf.write(wav, mix, SR)
    base = T.BG[k](0.0).astype(np.uint8)
    logo = Image.open(os.path.join(ROOT, "assets/brand/logo_badge.png")).convert("RGBA").resize((120, 120), Image.LANCZOS)
    head = M.Header(k, sp["line1"], sp["line2"])
    news = I.Inserts(sp, segs)
    caps = M.Captions(k, groups, sp["source_label"], sp.get("keywords", []))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{T.W}x{T.H}",
        "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-g", "60", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", "-shortest", out],
        stdin=subprocess.PIPE)
    rng = np.random.default_rng(7); blinks = set(); f = 0
    while f < n: f += int(rng.integers(75, 140)); blinks.update(range(f, f + 4))
    x0, y0, x1, y1 = 180, 380, 900, 1700
    for i in range(n):
        tt = i / FPS
        img = Image.fromarray(base).convert("RGBA")
        ov = Image.new("RGBA", (T.W, T.H), (0, 0, 0, 0))
        M.ANIM[k](ImageDraw.Draw(ov, "RGBA"), tt)
        img.alpha_composite(ov)
        fr = np.asarray(img.convert("RGB"), dtype=np.float32)
        lay = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        T.PRES[k](_Shift(ImageDraw.Draw(lay), -x0, -y0), float(env[i]), 1.0 if i in blinks else 0.0, tt)
        fr[y0:y1, x0:x1] = T.glow_add(fr[y0:y1, x0:x1], lay, 14, T.PRES_GLOW[k])
        img = Image.fromarray(fr.astype(np.uint8)).convert("RGBA")
        if k == "C" and sp.get("terminal"): M.terminal_C(img, sp["terminal"], tt)
        if k == "B" and sp.get("hud"): M.hud_B(img, sp["hud"], tt)
        head.draw(img, tt + 5 if loop else tt)  # loop: title already in place on frame 0
        news.draw(img, tt)
        caps.draw(img, tt)
        la = 1.0 if loop else M.ease(tt / 0.5)
        if la > 0:
            lg = logo.copy(); lg.putalpha(lg.split()[3].point(lambda v: int(v * la)))
            img.alpha_composite(lg, (T.W // 2 - 60, 40))
        img = M.camera(img.convert("RGB"), tt, dur, loop)
        enc.stdin.write(img.tobytes())
    enc.stdin.close(); enc.wait(); os.remove(wav)
    print(json.dumps({"design": k, "duration_s": round(dur, 2), "frames": n, "wall_s": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
