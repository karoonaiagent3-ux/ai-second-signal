#!/usr/bin/env python3
"""Render a clip with the motion engine (skins A-D + scene library).
Usage: reel.py spec.json out.mp4 [--still t1,t2]
The spec needs "reel": {"hook": {...}, "teaser": {...}, "cuts": [...], "scenes": [...]} (see docs/MOTION_REEL.md)."""
import json, math, os, shutil, subprocess, sys, tempfile, time
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import templates as T
T.STATIC = True
from render import tts, envelope, music, SR, FPS
from render_v2 import _Shift

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "pipeline", "motion_reel")
BB = {"A": (130, 408, 591, 1191), "B": (90, 345, 631, 1072), "C": (110, 460, 611, 961), "D": (120, 290, 601, 1241)}


def sprites(k, wd):
    x0, y0, x1, y1 = 180, 380, 900, 1700
    for name, e, b in (("closed", 0, 0), ("open", 1, 0), ("blink", 0, 1)):
        lay = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        T.PRES[k](_Shift(ImageDraw.Draw(lay), -x0, -y0), e, b, 0.0)
        lay.crop(BB[k]).save(os.path.join(wd, f"p{k}_{name}.png"))


def timing(lines, segs):
    out, k = [], 0
    for ln in lines:
        g = max(1, math.ceil(len(ln.split()) / 4)); gs = segs[k:k + g]; k += g
        words = []
        for s0, s1, txt in gs:
            ws = txt.split(); tot = sum(len(w) + 1 for w in ws); t = s0
            for w in ws:
                d = (s1 - s0) * (len(w) + 1) / tot; words.append([round(t, 3), round(t + d, 3), w]); t += d
        out.append({"text": ln, "start": round(gs[0][0], 3), "end": round(gs[-1][1], 3), "words": words})
    return out


def main(spec_path, out, stills=None):
    sp = json.load(open(spec_path)); k = sp["design"]; rl = sp["reel"]; t0 = time.time()
    wd = tempfile.mkdtemp(prefix="reel_")
    loop = sp.get("loop", True)
    audio, segs = tts(sp["lines"], sp.get("voice", "am_michael"), os.environ.get("MODEL_DIR", sp.get("model_dir", "models")),
                      **({"lead": 0.05, "tail": 0.2, "gap": 0.18} if loop else {}))
    dur = len(audio) / SR; n = int(math.ceil(dur * FPS)); env = envelope(audio, n)
    mix = audio + music(len(audio)); mix = mix / max(1.0, np.abs(mix).max() / 0.89)
    sf.write(os.path.join(wd, "vo.wav"), mix, SR)
    data = {"design": k, "loop": loop, "timing": {"dur": dur, "fps": FPS, "env": [round(float(e), 3) for e in env], "lines": timing(sp["lines"], segs)},
            "hook": rl.get("hook", {}), "teaser": rl.get("teaser"), "cuts": rl.get("cuts", list(range(1, len(sp["lines"])))), "scenes": rl.get("scenes", []), "kick": rl.get("kick")}
    json.dump(data, open(os.path.join(wd, "data.json"), "w"))
    sprites(k, wd)
    shutil.copy(os.path.join(HERE, "engine.html"), wd)
    shutil.copy(os.path.join(ROOT, "assets/brand/logo_badge.png"), os.path.join(wd, "logo.png"))
    os.makedirs(os.path.join(wd, "fonts"))
    for f in ("Inter-ExtraBold.otf", "Inter-Bold.otf", "JetBrainsMono-Bold.ttf", "LiberationSerif-Bold.ttf", "LiberationSerif-Italic.ttf"):
        shutil.copy(os.path.join(ROOT, "assets/fonts", f), os.path.join(wd, "fonts"))
    node = ["node", os.path.join(HERE, "render.js"), wd]
    env_ = dict(os.environ, NODE_PATH=os.environ.get("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()))
    if stills:
        subprocess.run(node + ["--still", stills], check=True, env=env_)
        for t in stills.split(","): shutil.copy(os.path.join(wd, f"st_{t}.png"), f"{out}_{t}.png")
    else:
        subprocess.run(node + [os.path.abspath(out)], check=True, env=env_)
    shutil.rmtree(wd, ignore_errors=True)
    print(json.dumps({"design": k, "engine": "motion_reel", "duration_s": round(dur, 2), "frames": n, "wall_s": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], a[3] if len(a) > 3 and a[2] == "--still" else None)
