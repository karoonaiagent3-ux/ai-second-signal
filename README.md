# AI SECOND SIGNAL — automated AI news & digital-safety newsroom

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
