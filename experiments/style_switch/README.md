# Style-switch sample (blueprint + risograph halftone inserts)

Sample only, not part of the daily pipeline. Two short full-frame scenes (~6.8 s of a 38.8 s clip, ~18%)
replace the engine's frames over line 2 (blueprint drawing) and line 4 (red/blue halftone print);
voice, music and everything else come from the normal `reel.py` render of `specs/AS2-20261214-001.json`.

    MODEL_DIR=models python pipeline/reel.py specs/AS2-20261214-001.json base.mp4
    cp assets/brand/logo_badge.png experiments/style_switch/logo.png
    node experiments/style_switch/render_inserts.js experiments/style_switch/data.json frames
    python experiments/style_switch/comp.py base.mp4 sample.mp4   # run from the folder holding frames/

`data.json` holds the scene windows and word timings (from `reel.timing`).
