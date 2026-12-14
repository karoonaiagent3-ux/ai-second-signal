#!/usr/bin/env python3
"""Small CLI over db.py for the workflow: pending | rendered ID QCFILE | fail ID STAGE | status ID | clear-upload ID PLATFORM"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def item(cid):
    return next(i for i in db.load()["items"] if i["content_id"] == cid)

cmd = sys.argv[1]
if cmd == "pending":
    specs = {f[:-5] for f in os.listdir(os.path.join(ROOT, "specs")) if f.endswith(".json")}
    print(" ".join(sorted(i["content_id"] for i in db.load()["items"]
                          if i["content_id"] in specs and i["workflow_status"] in ("PRODUCTION", "RETRYING"))))
elif cmd == "rendered":
    it = item(sys.argv[2]); qc = json.load(open(sys.argv[3]))
    fields = dict(render_status="DONE", technical_qc_status="PASSED " + json.dumps(qc["checks"]))
    if it["workflow_status"] == "QC":  # re-render of an item already in QC: refresh fields only
        db.transition_fields(it["content_id"], it["rev"], "09-technical-qc", **fields)
    else:
        if it["workflow_status"] == "RETRYING":
            it = db.transition(it["content_id"], "PRODUCTION", it["rev"], "07-production", force=True)
        db.transition(it["content_id"], "QC", it["rev"], "09-technical-qc", **fields)
elif cmd == "fail":
    it = item(sys.argv[2])
    db.transition(it["content_id"], "RETRYING", it["rev"], "07-production", error_message=f"{sys.argv[3]} failed")
elif cmd == "status":
    print(item(sys.argv[2])["workflow_status"])
elif cmd == "approve":  # owner approved this clip by email reply; note = message id / time
    it = item(sys.argv[2]); note = " ".join(sys.argv[3:])[:120]
    db.transition_fields(it["content_id"], it["rev"], "owner-email", approval_status=f"APPROVED {note}".strip())
elif cmd == "reject":
    it = item(sys.argv[2]); note = " ".join(sys.argv[3:])[:120]
    db.transition_fields(it["content_id"], it["rev"], "owner-email", approval_status=f"REJECTED {note}".strip())
elif cmd == "clear-upload":  # human-only: after checking the channel has no copy of this clip
    it = item(sys.argv[2]); plat = sys.argv[3]
    assert plat in ("youtube", "facebook") and it[f"{plat}_status"] == "UPLOADING", "no interrupted upload to clear"
    db.transition_fields(it["content_id"], it["rev"], "owner", **{f"{plat}_status": "NOT_STARTED"})
    db.log(f"{plat}_marker_cleared", it["content_id"], "owner", "checked channel by hand")
