#!/usr/bin/env python3
"""Agent 09 - technical QC on a rendered file. Exit 1 on failure. Prints JSON report."""
import json, re, subprocess, sys

def run(args):
    return subprocess.run(args, capture_output=True, text=True).stderr + subprocess.run(args, capture_output=True, text=True).stdout

def main(path):
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate:format=duration", "-of", "json", path]))
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a = next((s for s in probe["streams"] if s["codec_type"] == "audio"), None)
    dur = float(probe["format"]["duration"])
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "volumedetect", "-vf",
        "blackdetect=d=0.3,freezedetect=n=0.001:d=1.5", "-f", "null", "-"], capture_output=True, text=True).stderr
    peak = float(re.search(r"max_volume: ([-0-9.]+) dB", log).group(1))
    checks = {
        "resolution_1080x1920": (v["width"], v["height"]) == (1080, 1920),
        "h264": v["codec_name"] == "h264", "fps_30": v["r_frame_rate"] == "30/1",
        "aac_48k": bool(a) and a["codec_name"] == "aac" and a["sample_rate"] == "48000",
        "duration_20_60s": 20 <= dur <= 60, "no_black_frames": "black_start" not in log,
        "no_frozen_video": "freeze_start" not in log, "no_audio_clipping": peak < -0.5,
    }
    rep = {"file": path, "duration_s": round(dur, 2), "peak_db": peak, "checks": checks, "passed": all(checks.values())}
    print(json.dumps(rep))
    sys.exit(0 if rep["passed"] else 1)

if __name__ == "__main__":
    main(sys.argv[1])
