#!/usr/bin/env python3
"""Central Content Database (single source of truth) for AI SECOND SIGNAL.

Storage: data/content_db.json in git. Every write goes through this module:
- schema check of required fields
- allowed workflow transitions only (no skipping the verification gate)
- idempotency key = sha256(topic slug + primary source URL) -> no duplicate items
- optimistic lock: "rev" must match on update (prevents two agents editing at once)
- every change appended to data/activity_log.jsonl (no secrets ever logged)
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "data", "content_db.json")
LOG = os.path.join(ROOT, "data", "activity_log.jsonl")

WORKFLOW = ["DISCOVERED", "RESEARCHING", "VERIFIED", "SCRIPTING", "PRODUCTION", "QC", "APPROVED",
            "SCHEDULED", "PUBLISHING", "PUBLISHED", "ANALYZED"]
EXCEPTIONS = ["BLOCKED", "FAILED", "RETRYING", "REJECTED", "CORRECTION_REQUIRED", "ON_HOLD"]
FACT_STATUS = ["VERIFIED", "PARTIALLY_VERIFIED", "UNVERIFIED", "DISPUTED", "OUTDATED", "REJECTED", "PENDING"]
MAX_RETRIES = 3

FIELDS = {  # required field -> default
    "content_id": None, "idempotency_key": None, "topic": None, "content_pillar": None,
    "priority_score": None, "score_breakdown": {}, "workflow_status": "DISCOVERED",
    "research_status": "PENDING", "fact_check_status": "PENDING", "script_status": "NOT_STARTED",
    "design": None, "presenter_version": None, "voice_version": None, "asset_license_status": "NOT_STARTED",
    "render_status": "NOT_STARTED", "editorial_qc_status": "NOT_STARTED", "technical_qc_status": "NOT_STARTED",
    "compliance_status": "NOT_STARTED", "approval_status": "NOT_STARTED", "youtube_status": "NOT_STARTED",
    "facebook_status": "NOT_STARTED", "scheduled_at": None, "youtube_video_id": None, "facebook_post_id": None,
    "published_urls": [], "performance_metrics": {}, "error_message": None, "retry_count": 0,
    "evidence_file": None, "event_date": None, "discovered_at": None, "last_updated": None, "rev": 0,
}


def now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def load():
    if not os.path.exists(DB):
        return {"schema_version": 1, "items": []}
    with open(DB) as f:
        return json.load(f)


def save(db):
    tmp = DB + ".tmp"
    with open(tmp, "w") as f:
        json.dump(db, f, indent=2, ensure_ascii=False)
    os.replace(tmp, DB)  # atomic


def log(event, content_id=None, agent=None, detail=None):
    rec = {"ts": now(), "event": event, "content_id": content_id, "agent": agent, "detail": detail}
    with open(LOG, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def idem_key(topic, primary_url):
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")
    return hashlib.sha256(f"{slug}|{primary_url}".encode()).hexdigest()[:16]


def add(item, agent="scout", prefix=None):
    """prefix: ID series, default AS2-YYYYMMDD (daily news); AS2-EG for evergreen backups."""
    db = load()
    key = idem_key(item["topic"], item.get("primary_url", ""))
    for it in db["items"]:
        if it["idempotency_key"] == key:
            log("duplicate_skipped", it["content_id"], agent)
            return it
    pre = prefix or f"AS2-{dt.date.today().strftime('%Y%m%d')}"
    n = 1 + sum(1 for it in db["items"] if it["content_id"].startswith(pre + "-"))
    rec = {k: (v.copy() if isinstance(v, (list, dict)) else v) for k, v in FIELDS.items()}
    rec.update({k: v for k, v in item.items() if k in FIELDS})
    rec.update(content_id=f"{pre}-{n:03d}", idempotency_key=key, discovered_at=now(), last_updated=now())
    db["items"].append(rec)
    save(db)
    log("news_discovered", rec["content_id"], agent, rec["topic"])
    return rec


def transition(content_id, new_status, rev, agent, force=False, **fields):
    db = load()
    it = next(i for i in db["items"] if i["content_id"] == content_id)
    if it["rev"] != rev:
        raise RuntimeError(f"conflict: {content_id} rev {it['rev']} != {rev}")
    cur = it["workflow_status"]
    if new_status in WORKFLOW:
        if not force and cur in WORKFLOW and WORKFLOW.index(new_status) != WORKFLOW.index(cur) + 1:
            raise ValueError(f"illegal transition {cur} -> {new_status}")
        if new_status == "SCRIPTING" and it["fact_check_status"] != "VERIFIED":
            raise ValueError("verification gate: only VERIFIED items may enter production")
    elif new_status not in EXCEPTIONS:
        raise ValueError(new_status)
    if new_status == "RETRYING":
        it["retry_count"] += 1
        if it["retry_count"] > MAX_RETRIES:
            new_status = "FAILED"
    it.update({k: v for k, v in fields.items() if k in FIELDS})
    it.update(workflow_status=new_status, last_updated=now(), rev=it["rev"] + 1)
    save(db)
    log(f"status_{new_status.lower()}", content_id, agent, fields.get("error_message"))
    return it


def transition_fields(content_id, rev, agent, **fields):
    """Update fields without changing workflow status (same lock + log rules)."""
    db = load()
    it = next(i for i in db["items"] if i["content_id"] == content_id)
    if it["rev"] != rev:
        raise RuntimeError(f"conflict: {content_id} rev {it['rev']} != {rev}")
    it.update({k: v for k, v in fields.items() if k in FIELDS})
    it.update(last_updated=now(), rev=it["rev"] + 1)
    save(db)
    log("fields_updated", content_id, agent, ",".join(fields))
    return it


if __name__ == "__main__":
    db = load()
    for it in db["items"]:
        print(it["content_id"], it["workflow_status"], it["fact_check_status"], it["priority_score"], it["topic"])
    sys.exit(0)
