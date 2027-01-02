#!/usr/bin/env python3
"""Render a clip in the news-desk style (full-bleed stills, headline, fact card, karaoke caption).
Usage: news_reel.py spec.json out.mp4 [--still t1,t2] | --check spec.json | --cover spec.json out.png
The spec needs "lines" and "news": {"speed": 1.12, "shots": [...]}, one shot per line with:
images (names from assets/stills, or a path relative to the spec), tag, head [white, accent], card [big, line, line], tone (alert|info), credit."""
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
    """One-line caption groups: split at sentence ends, then into even parts so no word is left alone."""
    caps = []
    for row in rows:
        sent, parts = [], []
        for w in row:
            sent.append(w)
            if w[2][-1] in ".?!:": parts.append(sent); sent = []
        if sent: parts.append(sent)
        for p in parts:
            total = sum(len(w[2]) + 1 for w in p); aim = total / -(-total // width); buf, n = [], 0
            for w in p:
                if buf and n + len(w[2]) / 2 > aim: caps.append(buf); buf, n = [], 0
                buf.append(w); n += len(w[2]) + 1
            caps.append(buf)
    return caps


def still(name, base):
    p = f"{ROOT}/assets/stills/{name}.jpg"
    return p if os.path.exists(p) else os.path.join(base, name)


def check(spec):
    """Every problem with the spec's "news" block, as text. Empty list = ready to render."""
    sp = json.load(open(spec)); base = os.path.dirname(os.path.abspath(spec)); bad = []; shots = sp.get("news", {}).get("shots", []); used = []
    if len(shots) != len(sp["lines"]): bad.append(f"{len(sp['lines'])} lines but {len(shots)} shots: need one shot per line")
    for i, s in enumerate(shots):
        for k in ("tag", "head", "card", "images"):
            if not s.get(k): bad.append(f"shot {i}: {k} missing")
        if len(s.get("head", [])) != 2 or max(map(len, s.get("head") or [""])) > 32: bad.append(f"shot {i}: head needs 2 lines of at most 32 characters")
        c = s.get("card", [])
        if len(c) not in (2, 3) or len((c or [""])[0]) > 22 or max(map(len, c[1:] or [""])) > 48: bad.append(f"shot {i}: card needs a big line (max 22 characters) and 1-2 small lines (max 48)")
        for n in s.get("images", []):
            if not os.path.isfile(still(n, base)): bad.append(f"shot {i}: no picture called {n}")
            if used and used[-1] == n: bad.append(f"shot {i}: {n} twice in a row")
            used.append(n)
    for n in set(used):
        if used.count(n) > 2: bad.append(f"{n} used more than twice")
    words = sum(len(l.split()) for l in sp["lines"])
    if not 55 <= words <= 160: bad.append(f"{words} words: aim for 55-160 (about 20-58 s)")
    return bad


def workdir(shots, base):
    """Temp folder with the page, logo, fonts and pictures. Returns it and the shots with local picture names."""
    wd = tempfile.mkdtemp(prefix="news_"); res = []
    for i, s in enumerate(shots):
        imgs = []
        for j, n in enumerate(s["images"]):
            src = still(n, base); f = f"im{i}_{j}{os.path.splitext(src)[1]}"; shutil.copy(src, os.path.join(wd, f)); imgs.append(f)
        res.append(dict(s, images=imgs, credit=s.get("credit", "3D illustration")))
    shutil.copy(f"{HERE}/news.html", f"{wd}/engine.html"); shutil.copy(f"{ROOT}/assets/brand/logo_badge.png", f"{wd}/logo.png"); os.makedirs(f"{wd}/fonts")
    for f in ("Inter-ExtraBold.otf", "Inter-Bold.otf"): shutil.copy(f"{ROOT}/assets/fonts/{f}", f"{wd}/fonts")
    return wd, res


def node(wd, args):
    env = dict(os.environ, NODE_PATH=os.environ.get("NODE_PATH") or subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
    subprocess.run(["node", f"{HERE}/render.js", wd] + args, check=True, env=env)


def cover(spec, out):
    """Cover = first shot with the cover hook in the caption bar. No voice needed."""
    sp = json.load(open(spec)); wd, shots = workdir(sp["news"]["shots"][:1], os.path.dirname(os.path.abspath(spec)))
    hook = (sp.get("cover_hook") or sp.get("fb_title") or " ".join(shots[0]["head"])).split()
    json.dump({"timing": {"dur": 2, "fps": FPS}, "shots": [dict(shots[0], start=0, end=2)], "caps": [[[9, 9, w] for w in hook]]}, open(f"{wd}/data.json", "w"))
    node(wd, ["--still", "1"]); shutil.copy(f"{wd}/st_1.png", out); shutil.rmtree(wd, ignore_errors=True)


def main(spec, out, stills=None):
    sp = json.load(open(spec)); nw = sp["news"]; bad = check(spec)
    if bad: sys.exit("spec not ready:\n- " + "\n- ".join(bad))
    wd, pics = workdir(nw["shots"], os.path.dirname(os.path.abspath(spec)))
    vo, rows = voice(sp["lines"], sp.get("voice", "am_michael"), nw.get("speed", 1.12), os.environ.get("MODEL_DIR", "models"))
    dur = len(vo) / SR; shots = []
    for i, s in enumerate(pics):
        st = 0 if i == 0 else rows[i][0][0] - GAP / 2; en = dur if i == len(rows) - 1 else rows[i + 1][0][0] - GAP / 2
        shots.append(dict(s, start=st, end=en))
    vo = vo / np.abs(vo).max() * .8
    cuts = [s["start"] for s in shots[1:]]
    sf.write(f"{wd}/raw.wav", vo + bed(len(vo), cuts, vo) * nw.get("bed", .3), SR)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{wd}/raw.wav", "-af", "acompressor=threshold=-20dB:ratio=3:attack=5:release=80,loudnorm=I=-14:TP=-1.5:LRA=5", "-ar", "48000", f"{wd}/vo.wav"], check=True)
    json.dump({"timing": {"dur": dur, "fps": FPS}, "shots": shots, "caps": captions(rows)}, open(f"{wd}/data.json", "w"))
    node(wd, ["--still", stills] if stills else [os.path.abspath(out)])
    for t in stills.split(",") if stills else []: shutil.copy(f"{wd}/st_{t}.png", f"{out}_{t}.png")
    shutil.rmtree(wd, ignore_errors=True); print(json.dumps({"engine": "news_reel", "duration_s": round(dur, 2), "shots": [round(s["start"], 2) for s in shots]}))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "--check":
        bad = check(a[1]); print("\n".join(bad) or "ready"); sys.exit(bool(bad))
    if a[0] == "--cover": cover(a[1], a[2]); print(a[2]); sys.exit()
    main(a[0], a[1], a[3] if len(a) > 3 and a[2] == "--still" else None)
