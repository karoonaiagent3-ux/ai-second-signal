# AI SECOND SIGNAL — automated AI news & digital-safety newsroom

## Daily run: owner rules that override the scheduled prompt (read first)
- **Storage (owner rule 15 Dec 2026):** after clips are posted, stored video copies are deleted automatically (approval.yml `cleanup` at 21:30/22:52 deletes the rendered-video artifacts; artifacts also expire after 3 days). Never delete the posts themselves. Do not keep posted clips' .mp4 in project files.
- **Branch (owner rule 15 Dec 2026):** the daily run commits its work to `main` every day without asking (approval.yml, scheduling and the content DB all read `main`). If the session's own branch differs, fast-forward `main` to it after each push.
0. **Publishing = approval + schedule (owner rule 14 Dec 2026, overrides step 6 and step 8 email of the scheduled prompt):**
   - Morning run: after render + QC, dispatch produce with `publish=stage` (YouTube PRIVATE preview only). **Never dispatch `live`.**
     Code also refuses public/scheduled posts unless `approval_status` is APPROVED (`approval_required: true`).
   - Do not email from the morning run, and never approve anything yourself. `.github/workflows/approval.yml` (pipeline/approval.py) does it:
     14:30 emails the owner (backups 14:47 / 15:13; `send` runs once a day), 15:00-17:45 every 15 min reads the owner's reply (typo-tolerant, e.g. "อนุมติ")
     (only From slowpaceloudmouth@gmail.com), sets approval_status and dispatches `publish=schedule` with slots
     18:30 / 19:15 / 20:00 Asia/Bangkok in the order of the email; 18:20 emails the result. The morning run must finish staging by 14:00.
   - No approval by 17:45 = nothing is posted that day; say so in the next report.
   - Every clip needs at least 2 news inserts (`headlines`, `notice`, `clipping`, `ticker`) with headlines/quotes copied word for word from the evidence.
6. **Story mix (owner rule 14 Dec 2026):** not only bad news. Alternate every day: 15 Dec 2026 and every 2nd day after (15, 17, 19...) = 2 positive + 1 caution; the days between (16, 18, 20...) = 1 positive + 2 caution. Positive = cool new AI tools/features, impressive real use cases, or real ways people earn money with AI; caution = threats / protect yourself. If not enough verified fresh stories of a kind, use an evergreen of that kind and say so in the report. Earning stories: verified real examples only, no income promises, no investment/crypto/trading tips, no course or affiliate promotion. See `tone_mix_rule` and `pillar_target_mix` in config/editorial.json. Same verification and freshness rules apply.
1. **Captions (14 Dec 2026):** `yt_description` and `fb_caption` contain NO URLs, NO source list, NO reference credits and NO channel links. Only: short text + "Presenter and narration are AI-generated." (YT) / "AI-generated presenter and narration." (FB) + hashtags. Copy the format of `specs/AS2-20261214-003.json`. Sources stay in the `sources` field, evidence files and the DB.
2. **Evergreen backups:** if fewer than 3 fresh stories verify, use a ready `AS2-EG-NNN` clip first (see below). Keep at most 2-3 ready.
5. **Clip style (owner approved 14 Dec 2026): motion engine v5 + news inserts (v6). Reference clips: docs/examples/reel_{A,B,C,D}.spec.json = owner-approved `motion_v6_news_{A..D}.mp4`.** Every new spec must include a `"reel"` block and follow docs/MOTION_REEL.md
   (hook line 0, open loop line 1, payoff, last line bridges back to line 0, `loop` true, 5+ scene types, rotate designs A-D,
   never repeat the scene order of the previous 3 clips). Clippings and quotes must match the evidence word for word; no news screenshots, logos or photos.
3. **YouTube token:** the OAuth app is in Testing mode, so `YT_REFRESH_TOKEN` expires 7 days after the owner created it. On `invalid_grant`/401, tell the owner in the report to redo the OAuth Playground step. Never retry an item left in `UPLOADING`.
4. Add `cover_hook` (short question or hook, 5-7 words) to every spec; the workflow makes `out/<id>.cover.png`.


*Understand AI. Recognize the Risks. Stay Ahead.*

Zero-cost pipeline: research and verification (Claude scheduled task), then render (GitHub Actions, open-source tools), then publish (official YouTube and Meta APIs).

## Layout
| Path | What |
|---|---|
| `data/content_db.json` | Central Content Database, the single source of truth. Only edit it through `pipeline/db.py` |
| `data/evidence/*.json` | Evidence record per item: sources, dates, claims, corrections |
| `data/activity_log.jsonl` | Append-only activity log. It never contains secrets |
| `data/evergreen_bank.json` | Backup topics for slow news days. Each must pass verification before use |
| `specs/<content_id>.json` | Approved script, design, and platform metadata |
| `pipeline/templates.py` | **Master Templates A–D** (approved by the owner 14 Dec 2026, presenter centred) |
| `pipeline/motion.py` | Motion: animated backgrounds, text entrances, karaoke captions, camera push-in |
| `pipeline/render_v3.py` | Renders a spec with Kokoro TTS and ffmpeg into a 1080×1920 H.264/AAC MP4 |
| `pipeline/qc_technical.py` | Agent 09 technical QC (format, black frames, frozen frames, clipping, duration) |
| `pipeline/publish_youtube.py` / `publish_facebook.py` | Agent 11 uploads. Both are idempotent and retry with backoff |
| `config/` | Editorial rules, scoring, design rotation, and agent roles |
| `.github/workflows/produce.yml` | Render, QC, and (when enabled) publish |

## Rules enforced in code
- Only `VERIFIED` items can enter `SCRIPTING` (verification gate).
- An idempotency key blocks duplicate items. Publish scripts skip any item that already has a platform ID.
- An optimistic `rev` lock stops two agents from overwriting each other.
- Retries are limited to 3, then the item is set to `FAILED`.
- Secrets live only in GitHub Actions secrets: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, `FB_PAGE_ID`, `FB_PAGE_TOKEN`.

## Licences
- Voice: Kokoro-82M (Apache-2.0)
- Fonts: Inter, JetBrains Mono, DejaVu (open licences in `assets/fonts/`)
- Music: generated in code
- Presenters and graphics: original, drawn in code

## Evergreen backups (slow news days)
- `data/evergreen_bank.json`: 30 evergreen topics, each VERIFIED on 2026-12-14 with 1 primary + 2 independent sources (all opened). Any figure in a script must carry its year.
- Ready backup clips (ID series `AS2-EG-NNN`, not counted as daily news): AS2-EG-001 (EG-007, never share a one-time code, Design D), AS2-EG-002 (EG-010, family code word, Design A).
- Rule: the daily run uses a backup only when fewer than 3 fresh stories pass verification. Keep at most 2-3 backups ready; produce new ones from the bank as they are used.
