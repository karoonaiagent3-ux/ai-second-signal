# News-desk style (owner approved 2 Jan 2027 for all daily clips)

Render: `python pipeline/news_reel.py spec.json out.mp4`. Check first, no model needed: `--check spec.json`. Cover: `--cover spec.json out.png`.
produce.yml picks this renderer for any spec with a `"news"` block. Examples: docs/examples/news_desk/spec.json and spec_bank.json.

## Look and pace (keep these)
- One sharp full-frame picture, slow push-in, 0.3 s white flash on each new shot, small punch-in on a second picture.
- Near-black background, white text, cyan accent, red tag. `"tone": "alert"` gives a red card; use it for warnings only.
- Voice at 1.12x with almost no gap between lines, one-line captions that light up word by word, quiet 120 BPM bed made in code.
- Text stays clear of the Reels/Shorts buttons. Do not move it lower or further right.

## Writing the spec
- `lines`: 5-7 lines, 55-160 words in total (20-58 s). Line 0 is the hook (under 12 words). The last line is the takeaway. No loop bridge line.
- `news.shots`: exactly one per line:
  - `images`: 1-2 names from the list below. Two pictures on lines longer than about 4 s. Never the same picture twice in a row or more than twice per clip. Vary the opening picture across the day's clips.
  - `tag`: 1-2 words in capitals (ROBOTICS, AI SECURITY, REALITY CHECK, PROTECT YOURSELF...).
  - `head`: two lines, at most 32 characters each.
  - `card`: one big fact (at most 22 characters) and 1-2 small lines (at most 48). At least 2 cards per clip end with outlet and date.
  - `credit`: leave out; it defaults to "3D illustration", which must stay on screen so nobody takes the picture for real footage.
- Every number and claim must be in the evidence file. Say who claims it.
- Keep the other spec fields (titles, captions, hashtags, sources, cover_hook, line1, line2) as before.

## Pictures (assets/stills)
`bank`, `camera_cctv`, `car`, `card_money`, `chart_up`, `chip`, `documents`, `envelope`, `face_scan`, `gavel`, `globe`, `grid_54`, `house`, `laptop_code`, `lock`, `lock_open`, `medical`, `microphone`, `moon_space`, `phone_bank`, `phone_call`, `phone_chat`, `robot_box`, `robot_face`, `robot_hand_key`, `robot_solo`, `robot_stack`, `robots_belt`, `servers`, `shield`, `smart_glasses`, `study`, `vinyl_music`, `warning`

- Pick the picture that fits the fact, not decoration. `grid_54` shows 54 of 100 and may only be used for a real 54%.
- New picture: add a scene to `pipeline/stills/scene.html`, then `npm i three` in a temp folder and run `THREE_DIR=<that folder> node pipeline/stills/shoot.js <name>`. Look at the result before using it.
- Real photos only with a licence that allows commercial use (public domain, CC0, CC BY). Put the file next to the spec, give its path in `images`, and name author and licence in `credit`.
