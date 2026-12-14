# AI SECOND SIGNAL — automated AI news & digital-safety newsroom

## Daily run: owner rules that override the scheduled prompt (read first)
1. **Captions (14 Dec 2026):** `yt_description` and `fb_caption` contain NO URLs, NO source list, NO reference credits and NO channel links. Only: short text + "Presenter and narration are AI-generated." (YT) / "AI-generated presenter and narration." (FB) + hashtags. Copy the format of `specs/AS2-20261214-003.json`. Sources stay in the `sources` field, evidence files and the DB.
2. **Evergreen backups:** if fewer than 3 fresh stories verify, use a ready `AS2-EG-NNN` clip first (see below). Keep at most 2-3 ready.
3a. **Clip structure (owner request 2026-12-14, renderer v4):** every spec must have
   - a hook as line 0 (a surprising claim or question, under 12 words) plus a `sticker` insert on line 0;
   - an open loop as line 1 ("Stay to the end for ...") whose payoff is the last full line, with a small teaser sticker (`scale` 0.6, `pos` [540,1320], `until_line` = payoff line);
   - `"loop": true` and a last short line that runs into line 0 (e.g. "Because next time," -> "That video call might not be...");
   - a `clip` insert: newspaper-style card we draw ourselves quoting the verified primary source (outlet name, date, real headline, quote under 15 words, `highlight`, `stamp`: "VERIFIED"). Never paste screenshots, logos or photos from news sites. Photos only from assets/public_domain/ listed in LICENSES.json (`image` insert);
   - 1-2 more `sticker`s and a `checklist` for the payoff. See pipeline/inserts.py and docs/examples/AS2-20261214-003_v4.spec.json.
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
