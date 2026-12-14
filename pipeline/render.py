#!/usr/bin/env python3
"""AI SECOND SIGNAL - proof-of-concept renderer.
Spec JSON -> Kokoro TTS voiceover -> procedural hologram presenter (centered,
mouth driven by voice loudness) -> 1080x1920 H.264/AAC MP4.
Usage: render.py spec.json out.mp4
"""
import json, math, subprocess, sys, time, wave
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 24000
import os
FONT_B = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "Inter-Bold.otf")
FONT_M = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "DejaVuSansMono.ttf")
CYAN, RED, WHITE = (60, 230, 255), (255, 70, 90), (235, 245, 255)


def tts(lines, voice, model_dir, lead=0.35, tail=0.6, gap=0.25):
    from kokoro_onnx import Kokoro
    k = Kokoro(f"{model_dir}/kokoro-v1.0.onnx", f"{model_dir}/voices-v1.0.bin")
    chunks, segs, t = [], [], lead
    chunks.append(np.zeros(int(SR * lead), np.float32))
    for line in lines:
        s, sr = k.create(line, voice=voice, speed=1.0, lang="en-us")
        assert sr == SR
        d = len(s) / SR
        # split into short subtitle groups (<= 5 words), time by character share
        words = line.split()
        groups = [" ".join(words[i:i + 4]) for i in range(0, len(words), 4)]
        total = sum(len(g) for g in groups)
        gt = t
        for g in groups:
            gd = d * len(g) / total
            segs.append((gt, gt + gd, g))
            gt += gd
        chunks.append(s.astype(np.float32))
        pause = np.zeros(int(SR * gap), np.float32)
        chunks.append(pause)
        t += d + gap
    audio = np.concatenate(chunks + [np.zeros(int(SR * tail), np.float32)])
    return audio, segs


def envelope(audio, n_frames):
    hop = SR // FPS
    env = np.array([np.sqrt(np.mean(audio[i * hop:(i + 1) * hop] ** 2) + 1e-9) for i in range(n_frames)])
    env = env / (np.percentile(env, 95) + 1e-9)
    sm = np.zeros_like(env)
    for i in range(len(env)):  # attack/release smoothing
        prev = sm[i - 1] if i else 0
        a = 0.6 if env[i] > prev else 0.35
        sm[i] = prev + a * (env[i] - prev)
    return np.clip(sm, 0, 1)


def music(n):
    t = np.arange(n) / SR
    pad = sum(np.sin(2 * np.pi * f * t) * a for f, a in [(55, .5), (82.4, .3), (110, .25), (164.8, .12)])
    pad *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.08 * t)
    pulse = np.sin(2 * np.pi * 880 * t) * np.exp(-((t % 1.0) * 30)) * 0.05
    out = (pad / 1.2 + pulse) * 0.06
    fade = np.minimum(1, np.minimum(t / 1.5, (t[-1] - t) / 1.5))
    return (out * fade).astype(np.float32)


def background():
    img = Image.new("RGB", (W, H), (4, 10, 18))
    d = ImageDraw.Draw(img)
    r = 34  # hex grid
    for row in range(0, H // int(r * 1.5) + 2):
        for col in range(0, W // int(r * 1.732) + 2):
            cx = col * r * 1.732 + (row % 2) * r * 0.866
            cy = row * r * 1.5
            pts = [(cx + r * math.cos(math.radians(60 * k + 30)), cy + r * math.sin(math.radians(60 * k + 30))) for k in range(6)]
            d.polygon(pts, outline=(10, 30, 42))
    vign = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vign).ellipse((-300, 200, W + 300, H - 100), fill=255)
    vign = vign.filter(ImageFilter.GaussianBlur(200))
    return Image.composite(img, Image.new("RGB", (W, H), (0, 3, 8)), vign)


def wrap(d, text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        test = (cur + " " + w).strip()
        if d.textlength(test, font=font) <= maxw:
            cur = test
        else:
            lines.append(cur); cur = w
    return lines + [cur]


def presenter(d, cx, cy, mouth, blink, t):
    """Original geometric hologram head, centered. mouth 0..1, blink 0..1."""
    s = 1.0 + 0.01 * math.sin(t * 1.3)
    def P(x, y): return (cx + x * s, cy + y * s + 4 * math.sin(t * 0.9))
    head = [P(0, -260), P(120, -220), P(170, -110), P(165, 20), P(130, 140), P(70, 220), P(0, 245),
            P(-70, 220), P(-130, 140), P(-165, 20), P(-170, -110), P(-120, -220)]
    d.polygon(head, fill=(0, 40, 55), outline=CYAN)
    inner = [P(0, -260), P(0, -120), P(-120, -220), P(0, -120), P(120, -220), P(170, -110), P(60, -60),
             P(0, -120), P(-60, -60), P(-170, -110), P(-165, 20), P(-60, -60), P(0, 10), P(60, -60), P(165, 20),
             P(130, 140), P(0, 10), P(-130, 140), P(-70, 220), P(0, 150), P(70, 220)]
    d.line(inner, fill=(30, 150, 180), width=2)
    eh = max(2, 18 * (1 - blink))
    for ex in (-70, 70):
        x, y = P(ex, -50)
        d.ellipse((x - 34, y - eh, x + 34, y + eh), outline=CYAN, width=4)
        d.ellipse((x - 9, y - min(eh, 9), x + 9, y + min(eh, 9)), fill=WHITE)
    mx, my = P(0, 120)
    mo = 6 + 46 * mouth
    d.ellipse((mx - 55 + 10 * mouth, my - mo / 2, mx + 55 - 10 * mouth, my + mo / 2), outline=CYAN, width=5,
              fill=(0, 20, 30))
    for i in range(4):  # projector rings
        ry = cy + 300 + i * 16
        rw = 190 - i * 18
        d.ellipse((cx - rw, ry - 14, cx + rw, ry + 14), outline=(40, 200, 230), width=2)


def main(spec_path, out):
    spec = json.load(open(spec_path))
    t0 = time.time()
    audio, segs = tts(spec["lines"], spec.get("voice", "am_michael"), spec["model_dir"])
    dur = len(audio) / SR
    n = int(math.ceil(dur * FPS))
    env = envelope(audio, n)
    mix = audio + music(len(audio))
    mix = mix / max(1.0, np.abs(mix).max() / 0.89)  # no clipping
    sf.write("/tmp/mix.wav", mix, SR)
    t_tts = time.time() - t0

    bg = background()
    logo = Image.open(spec["logo"]).convert("RGBA").resize((150, 150), Image.LANCZOS)
    fb, fh, fs, fm = (ImageFont.truetype(FONT_B, 62), ImageFont.truetype(FONT_B, 40),
                      ImageFont.truetype(FONT_B, 54), ImageFont.truetype(FONT_M, 26))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", "/tmp/mix.wav", "-c:v", "libx264", "-preset", "medium",
                            "-crf", "20", "-pix_fmt", "yuv420p", "-g", "60", "-c:a", "aac", "-b:a", "160k", "-ar",
                            "48000", "-ac", "2", "-movflags", "+faststart", "-shortest", out], stdin=subprocess.PIPE)
    rng = np.random.default_rng(7)
    blinks = set()
    f = 0
    while f < n:
        f += int(rng.integers(75, 140)); blinks.update(range(f, f + 4))
    for i in range(n):
        t = i / FPS
        img = bg.copy()
        glow = Image.new("RGB", (W, H), 0)
        g = ImageDraw.Draw(glow)
        presenter(g, W // 2, 900, env[i], 1.0 if i in blinks else 0.0, t)
        img = Image.composite(img, img, Image.new("L", (W, H), 255))
        img.paste(Image.blend(glow, glow.filter(ImageFilter.GaussianBlur(10)), 0.5), (0, 0),
                  glow.convert("L").point(lambda v: 255 if v > 8 else 0))
        d = ImageDraw.Draw(img)
        # header (top safe zone), brand mark
        img.paste(logo, (W // 2 - 75, 120), logo)
        tag = "◢ " + spec["kicker"] + " ◣"
        d.text((W // 2, 300), tag, font=fm, fill=CYAN, anchor="mm")
        y = 360
        for ln in wrap(d, spec["headline"], fb, 920):
            d.text((W // 2, y), ln, font=fb, fill=WHITE, anchor="mm"); y += 72
        d.text((W // 2, y + 6), spec["subhead"], font=fh, fill=RED, anchor="mm")
        # subtitles below presenter, above bottom platform UI (~bottom 22%)
        cur = next((s for s in segs if s[0] <= t < s[1]), None)
        if cur:
            box = (90, 1300, W - 90, 1440)
            d.rectangle(box, fill=(0, 12, 20), outline=CYAN, width=3)
            d.rectangle((90, 1294, 250, 1300), fill=RED)
            sz = 54
            while sz > 30 and d.textlength(cur[2], font=ImageFont.truetype(FONT_B, sz)) > 860:
                sz -= 2
            d.text((W // 2, 1370), cur[2], font=ImageFont.truetype(FONT_B, sz), fill=WHITE, anchor="mm")
        d.text((W // 2, 1480), "SOURCE: " + spec["source_label"], font=fm, fill=(120, 170, 190), anchor="mm")
        d.text((W // 2, 1520), "AI-generated presenter", font=fm, fill=(90, 130, 150), anchor="mm")
        enc.stdin.write(img.tobytes())
    enc.stdin.close(); enc.wait()
    print(json.dumps({"duration_s": round(dur, 2), "frames": n, "tts_s": round(t_tts, 1),
                      "total_wall_s": round(time.time() - t0, 1), "out": out}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
