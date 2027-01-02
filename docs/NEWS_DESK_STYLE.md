# News-desk style (sample, NOT the default yet)

Made 2 Jan 2027 after the owner shared a reference reel. The daily run keeps using docs/MOTION_REEL.md until the owner approves this style.

- Render: `python pipeline/news_reel.py docs/examples/news_desk/spec.json out.mp4` (needs the Kokoro model, see produce.yml).
- Layout: full-bleed sharp still, red tag, two-line headline (white + cyan), fact card with one big number, one-line karaoke caption.
- Motion: slow push-in, 0.3 s white flash on every shot, punch-in on a second picture inside a shot.
- Sound: voice at 1.12x, 0.14 s between lines, original 120 BPM bed made in code, ducked, mastered near -14 LUFS.
- Text stays clear of the Reels/Shorts buttons (see the comment in `pipeline/motion_reel/news.html`).
- Pictures: own 3D renders (`scene.html`, rendered with three.js), labelled "3D illustration". No press photos without a licence.
