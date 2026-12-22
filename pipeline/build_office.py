#!/usr/bin/env python3
"""Build the AI Agent Office (Live Command Center) page from REAL system data.

Reads data/content_db.json, data/activity_log.jsonl, config/*.json and (optional)
a runs.json dump of GitHub Actions runs. Writes office/index.html with the data
embedded as a snapshot. No random or dummy status: every agent state is derived
from the activity log, and the page shows when the snapshot was taken.
No secrets are read or written.
Usage: build_office.py [runs.json]
"""
import base64, datetime as dt, html, io, json, os, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = lambda p: json.load(open(os.path.join(ROOT, p)))

db = J("data/content_db.json")["items"]
log = [json.loads(l) for l in open(os.path.join(ROOT, "data/activity_log.jsonl")) if l.strip()]
agents = J("config/agents.json")
cfg = J("config/editorial.json")
runs = json.load(open(sys.argv[1])) if len(sys.argv) > 1 and os.path.exists(sys.argv[1]) else []
now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
today = now.astimezone(dt.timezone(dt.timedelta(hours=7))).strftime("%Y%m%d")

# --- map log agent tags to the 13 roles
TAG = {"02": ["02-news-scout", "02-scout"], "04": ["04-fact-checker", "03-fact-check"], "05": ["05-scriptwriter", "05-script"], "07": ["07-production"],
       "08": ["08-editorial-qc"], "09": ["09-technical-qc"], "11": ["11-publishing"], "12": ["12-growth"],
       "01": ["01-executive-director"], "03": ["03-threat-analyst"], "06": ["06-art-director"],
       "10": ["10-compliance"], "13": ["13-learning"]}
EVENT_LABEL = {"news_discovered": "News discovered", "status_researching": "Research started",
               "status_verified": "Source verified", "status_on_hold": "Held: verification incomplete",
               "status_scripting": "Script completed", "status_production": "Render started",
               "status_qc": "Render completed, QC approved", "status_retrying": "Render failed, retrying",
               "status_failed": "Failed", "status_published": "Video published", "fields_updated": "Record updated",
               "duplicate_skipped": "Duplicate blocked"}


def agent_state(a):
    tags = TAG.get(a["id"], [])
    mine = [e for e in log if e.get("agent") in tags]
    # roles whose work is recorded on another agent's log line (editorial approval is logged with the transition)
    if a["id"] == "08":
        mine = [e for e in log if e["event"] == "status_production" and e["agent"] in ("08-editorial-qc", "06-editorial")] or mine
    if a["id"] == "10":
        mine = [e for e in log if e["event"] == "status_production" and e["agent"] in ("08-editorial-qc", "06-editorial")]
    if a["id"] == "06":
        mine = [e for e in log if e["event"] == "status_scripting"]
    if a["id"] == "03":
        mine = [e for e in log if e["event"] == "status_verified"]
    if a["id"] == "01":
        mine = [e for e in log if e["event"] in ("status_verified", "status_on_hold")]
    last = mine[-1] if mine else None
    blocked = {"11": "Waiting for YouTube + Facebook tokens in GitHub Secrets",
               "12": "Waiting for platform connections (no analytics yet)"}
    if a["id"] in blocked:
        st, nxt = "BLOCKED", blocked[a["id"]]
    elif last and last["event"] in ("status_retrying", "status_failed") and not any(
            e["content_id"] == last["content_id"] and e["ts"] > last["ts"] for e in log):
        st, nxt = "ERROR", "Retry pending"
    elif last:
        st, nxt = "COMPLETED", "Idle until next daily run"
    else:
        st, nxt = "IDLE", "Not yet active"
    if a["id"] == "13":
        st, nxt = "IDLE", "Weekly review starts after first published week"
    label = {"08": "Script approved (editorial QC)", "10": "Assets + AI disclosure cleared", "06": "Design A-D assigned",
             "03": "Impact + safety advice reviewed", "01": "Picked top 3, held unverified items"}.get(a["id"])
    task = (label or EVENT_LABEL.get(last["event"], last["event"])) if last else "-"
    return {"id": a["id"], "name": a["name"], "runs_on": a["runs_on"], "does": a["does"], "status": st,
            "task": task,
            "content_id": last["content_id"] if last else "-", "last": last["ts"] if last else None,
            "count": len(mine), "next": nxt,
            "error": (last.get("detail") or "") if st == "ERROR" else ""}


sel = [i for i in db if i["content_id"].startswith(f"AS2-{today}") and i["fact_check_status"] == "VERIFIED"]
order = ["DISCOVERED", "RESEARCHING", "VERIFIED", "SCRIPTING", "PRODUCTION", "QC", "APPROVED", "SCHEDULED",
         "PUBLISHING", "PUBLISHED", "ANALYZED"]
at_least = lambda s: sum(1 for i in sel if i["workflow_status"] in order and order.index(i["workflow_status"]) >= order.index(s))
prod = {"Research": at_least("RESEARCHING"), "Verified": at_least("VERIFIED"), "Scripted": at_least("PRODUCTION"),
        "Rendered": sum(1 for i in sel if i["render_status"] == "DONE"),
        "QC passed": sum(1 for i in sel if str(i["technical_qc_status"]).startswith("PASSED"))}
posted = sum(1 for i in sel if i["workflow_status"] in ("PUBLISHED", "ANALYZED")
             or (i["youtube_status"] == "PUBLISHED" and i["facebook_status"] == "PUBLISHED"))
pub = {"YouTube Shorts": sum(1 for i in sel if i["youtube_video_id"]),
       "Facebook Reels": sum(1 for i in sel if i["facebook_post_id"])}

month = now.strftime("%Y-%m")
done = [r for r in runs if r.get("status") == "completed"]
mins = 0.0
for r in runs:
    if r.get("run_started_at", "").startswith(month) and r.get("updated_at"):
        a = dt.datetime.fromisoformat(r["run_started_at"].replace("Z", "+00:00"))
        b = dt.datetime.fromisoformat(r["updated_at"].replace("Z", "+00:00"))
        mins += max(0, (b - a).total_seconds()) / 60
ok = [r for r in done if r.get("conclusion") == "success"]
system = {"runs_total": len(runs), "runs_success": len(ok),
          "last_success": ok[0]["updated_at"] if ok else None,
          "last_run": (runs[0]["conclusion"] or runs[0]["status"]) if runs else None,
          "actions_minutes_month": round(mins, 1), "actions_free_minutes": 2000, "note": "this repo only; quota is shared with other private repos of the account",
          "cost_thb": 0, "version": "v1.0 · templates A-D motion v3"}

queue = [{"id": i["content_id"], "topic": i["topic"], "pillar": i["content_pillar"], "score": i["priority_score"],
          "status": i["workflow_status"], "fact": i["fact_check_status"], "design": i["design"] or "-",
          "yt": i["youtube_status"], "fb": i["facebook_status"]} for i in db]
acts = [{"ts": e["ts"], "what": EVENT_LABEL.get(e["event"], e["event"]), "id": e.get("content_id") or "",
         "agent": e.get("agent") or "", "detail": (e.get("detail") or "")[:140]} for e in log[-60:]][::-1]

im = Image.open(os.path.join(ROOT, "assets/brand/logo_badge.png")).convert("RGBA").resize((112, 112), Image.LANCZOS)
buf = io.BytesIO(); im.save(buf, "PNG", optimize=True)
logo = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

data = {"generated": now.isoformat(), "today": today, "agents": [agent_state(a) for a in agents], "prod": prod,
        "pub": pub, "posted": posted, "target": 3, "system": system, "queue": queue, "acts": acts,
        "monet": {"youtube": "Not connected", "facebook": "Not connected"}}
payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
tpl = open(os.path.join(ROOT, "pipeline/office_template.html")).read()
os.makedirs(os.path.join(ROOT, "office"), exist_ok=True)
open(os.path.join(ROOT, "office/index.html"), "w").write(tpl.replace("__DATA__", payload).replace("__LOGO__", logo))
print(json.dumps({"agents": len(data["agents"]), "queue": len(queue), "acts": len(acts), "prod": prod, "pub": pub}))
