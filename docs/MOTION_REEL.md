# Motion engine (renderer v5): skins A–D + scene library

> Older style. Since 2 Jan 2027 the daily clips use docs/NEWS_DESK_STYLE.md.

Owner approved this style on 14 Dec 2026 as the default for every clip. `pipeline/reel.py spec.json out.mp4`
renders any spec that has a `"reel"` block. Specs without it still use `render_v3.py`.

## Spec fields
- `design`: A neon cyberpunk (phone video-call frame, diagonal colour-bar wipes), B holo HUD (circular scanner, iris wipe),
  C terminal hacker (terminal window + red eye, glitch-slice wipes, mono type), D retro synthwave (CRT frame, sunset, blinds wipe).
- `lines`: line 0 = hook (< 12 words), line 1 = open loop ("Stay to the end for ..."), last line = short bridge that runs into line 0
  ("Because next time," / "And remember,"). `loop` defaults to true. Keep every fact from the verified evidence; restructure only.
- `reel.hook`: `accent` {word: "bad"|"acc"} (1–2 words), `glitch_at`, `scan_at` (words of line 0), `tag` (short label on the presenter at the end of the hook).
- `reel.teaser`: badge kept on screen until the payoff, e.g. `{"value":"2","label":"RULES ↓ END","from_line":1,"from_key":"scam","until_line":5}`.
- `reel.kick`: optional small header text; replaces the skin default (use it when "AI THREAT ..." does not fit a positive clip).
- `reel.cuts`: transitions, line indexes or `[line, word, nth]`.
- `reel.scenes`: list; each has `type`, `line`, optional `at` / `until` (word keys inside the line, `at_nth` / `until_nth` for repeats).

| type | use | main fields |
|---|---|---|
| bignum | open loop number | value, label, key, label_key, sub, sub_key |
| counter | a number from the evidence | to, prefix, suffix, label, key, at |
| clipping | newspaper card quoting the primary source (we draw it; quote < 15 words) | outlet, date, headline, quote, highlight, key |
| iconpop | one big icon moment | icon, label, sub, key, effect break/pulse/shake, color |
| faceswap / wave | deepfake face / voice clone | label, at |
| check | a check that fails | label, key, fail_text, at |
| idcard | status flips OK → bad, slash + stamp | title, field, ok, bad, key, stamp, stamp_key |
| iconcards | 1–4 flags / items | title, tag, color, items[{icon,text,key}] |
| rule | the payoff action | kicker, title, visual hangup/otp/mfa/lock/link/update/call/shield/bank, key |
| terminal | typed command lines | cmds, keys |
| gauge | rating level | label, levels, value, key, at |
| dots | N of total (e.g. US states) | total, lit, plus, label, key |
| quote | verbatim quote only | who, text, highlight, at |
| headlines | 1–3 real headlines (verbatim) dropping onto a pile, highlighter | items[{outlet,date,headline,hl,key}], stamp |
| notice | official advisory page (gov/company), verbatim quote | outlet, date, title, quote, highlight, key, stamp |
| ticker | breaking band above captions, our own words + source label | label, text |

Icons: app screen money link lock shield bank phone call warn robot mail key user update code globe heart eye hangup.

## Variety rule (daily run)
- Rotate designs A–D across the day's 3 clips (never two of the same design on one day).
- Each clip uses at least 5 scene types; never reuse the exact scene-type order of any of the previous 3 published clips.
- Choose scenes that fit the facts; never invent numbers, quotes or headlines. Quotes and clippings must match the evidence word for word.
- At least 2 news inserts per clip (headlines / notice / clipping / ticker).
- Duration 20–60 s (aim 28–45 s).

Examples: docs/examples/reel_A..D.spec.json.
