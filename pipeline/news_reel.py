#!/usr/bin/env python3
"""Render a clip in the news-desk style (full-bleed stills, headline, fact card, karaoke caption).
Usage: news_reel.py spec.json out.mp4 [--still t1,t2]
The spec needs "lines" and "news": {"speed": 1.12, "shots": [...]}, one shot per line with:
images (paths relative to the spec), tag, head [white, accent], card [big, line, line], tone (alert|info), credit."""
import json, math, os, shutil, subprocess, sys, tempfile
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import SR, FPS
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "pipeline", "motion_reel")
BPM, GAP, LEAD, TAIL = 120, 0.14, 0.08, 0.5


def voice(lines, name, speed, model_dir):
    from kokoro_onnx import Kokoro
    k = Kokoro(f"{model_dir}/kokoro-v1.0.onnx", f"{model_dir}/voices-v1.0.bin")
    out, times, t = [np.zeros(int(SR * LEAD), np.float32)], [], LEAD
    for ln in lines:
        s, _ = k.create(ln, voice=name, speed=speed, lang="en-us")
        on = np.where(np.abs(s) > 0.012)[0]; s = s[max(0, on[0] - 400):on[-1] + 900].astype(np.float32)
        ws = ln.split(); cost = [len(w) + 1 + (4 if w[-1] in ",.:?!" else 0) for w in ws]; x, d, row = t, len(s) / SR, []
        for w, c in zip(ws, cost):
            e = x + d * c / sum(cost); row.append([round(x, 3), round(e, 3), w]); x = e
        times.append(row); out += [s, np.zeros(int(SR * GAP), np.float32)]; t += d + GAP
    return np.concatenate(out + [np.zeros(int(SR * TAIL), np.float32)]), times


def bed(n, cuts, vo):
    """Original news pulse made in code: kick, hat, bass and pad at BPM, a whoosh per cut, ducked under the voice."""
    rng = np.random.default_rng(3); t = np.arange(n) / SR; beat = 60 / BPM; m = np.zeros(n)
    def put(at, s):
        i = max(0, int(at * SR)); s = s[:max(0, n - i)]; m[i:i + len(s)] += s
    x = np.arange(int(.3 * SR)) / SR; kick = np.sin(2 * np.pi * (48 * x + 5 * (1 - np.exp(-x * 32)))) * np.exp(-x * 13)
    y = np.arange(int(.05 * SR)) / SR; z = np.arange(int(.24 * SR)) / SR
    for b in range(int(n / SR / beat) + 1):
        put(b * beat, kick * .8); put((b + .5) * beat, np.diff(rng.normal(size=len(y) + 1)) * np.exp(-y * 90) * .09)
        root = (55, 55, 65.4, 49)[(b // 4) % 4]
        for q in (0, .5): put((b + q) * beat, np.tanh(2 * np.sin(2 * np.pi * root * z)) * np.exp(-z * 9) * .3)
    for f in (220, 261.6, 329.6): m += np.sin(2 * np.pi * f * t + np.sin(t * .7)) * .022
    hop = 240; e = np.sqrt(np.convolve(vo ** 2, np.ones(2400) / 2400, "same")); m *= 1 - .5 * np.clip(e / .06, 0, 1)
    for c in cuts:
        w = np.arange(int(.5 * SR)) / SR; s = np.cumsum(rng.normal(size=len(w))); s = np.diff(s, prepend=0) - np.roll(np.diff(s, prepend=0), 2) * .6
        put(c - .32, s * np.where(w < .32, (w / .32) ** 3, np.exp(-(w - .32) * 22)) * .16); put(c, kick * .9)
    return (m * np.minimum(1, (n / SR - t) / .5)).astype(np.float32)


def captions(rows, width=30):
    caps = []
    for row in rows:
        buf = []
        for w in row:
            if buf and len(" ".join(x[2] for x in buf + [w])) > width: caps.append(buf); buf = []
            buf.append(w)
            if w[2][-1] in ".?!:": caps.append(buf); buf = []
        if buf: caps.append(buf)
    return caps


def main(spec, out, stills=None):
    sp = json.load(open(spec)); nw = sp["news"]; base = os.path.dirname(os.path.abspath(spec)); wd = tempfile.mkdtemp(prefix="news_")
    assert len(nw["shots"]) == len(sp["lines"]), "one shot per line"
    vo, rows = voice(sp["lines"], sp.get("voice", "am_michael"), nw.get("speed", 1.12), os.environ.get("MODEL_DIR", "models"))
    dur = len(vo) / SR; shots = []
    for i, s in enumerate(nw["shots"]):
        st = 0 if i == 0 else rows[i][0][0] - GAP / 2; en = dur if i == len(rows) - 1 else rows[i + 1][0][0] - GAP / 2; imgs = []
        for j, p in enumerate(s["images"]):
            f = f"im{i}_{j}{os.path.splitext(p)[1]}"; shutil.copy(os.path.join(base, p), os.path.join(wd, f)); imgs.append(f)
        shots.append(dict(s, images=imgs, start=st, end=en))
    vo = vo / np.abs(vo).max() * .8
    cuts = [s["start"] for s in shots[1:]]
    sf.write(f"{wd}/raw.wav", vo + bed(len(vo), cuts, vo) * nw.get("bed", .3), SR)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{wd}/raw.wav", "-af", "acompressor=threshold=-20dB:ratio=3:attack=5:release=80,loudnorm=I=-14:TP=-1.5:LRA=5", "-ar", "48000", f"{wd}/vo.wav"], check=True)
    json.dump({"timing": {"dur": dur, "fps": FPS}, "shots": shots, "caps": captions(rows)}, open(f"{wd}/data.json", "w"))
    shutil.copy(f"{HERE}/news.html", f"{wd}/engine.html"); shutil.copy(f"{ROOT}/assets/brand/logo_badge.png", f"{wd}/logo.png"); os.makedirs(f"{wd}/fonts")
    for f in ("Inter-ExtraBold.otf", "Inter-Bold.otf"): shutil.copy(f"{ROOT}/assets/fonts/{f}", f"{wd}/fonts")
    env = dict(os.environ, NODE_PATH=os.environ.get("NODE_PATH") or subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
    subprocess.run(["node", f"{HERE}/render.js", wd] + (["--still", stills] if stills else [os.path.abspath(out)]), check=True, env=env)
    for t in stills.split(",") if stills else []: shutil.copy(f"{wd}/st_{t}.png", f"{out}_{t}.png")
    shutil.rmtree(wd, ignore_errors=True); print(json.dumps({"engine": "news_reel", "duration_s": round(dur, 2), "shots": [round(s["start"], 2) for s in shots]}))


if __name__ == "__main__":
    a = sys.argv[1:]; main(a[0], a[1], a[3] if len(a) > 3 and a[2] == "--still" else None)
