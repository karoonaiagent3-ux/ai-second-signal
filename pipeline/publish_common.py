"""Shared rules for Agent 11 (Publishing): Go-Live gate, crash marker, DB record.

Duplicate protection works in three layers:
1. If the DB already holds a platform ID for the item, nothing is uploaded again.
2. Before any upload the item is marked <platform>_status=UPLOADING and the DB is saved.
   If a run dies mid-upload, the next run sees UPLOADING and refuses to upload again
   (a human checks the channel, then clears it with: contentq.py clear-upload ID PLATFORM).
3. The platform ID is written to the DB the moment the platform returns it.
No secrets are ever passed to the log.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Refused(Exception):
    """A safety rule stopped the publish. Exit code 3, nothing uploaded."""


def go_live():
    return bool(json.load(open(os.path.join(ROOT, "config/editorial.json"))).get("go_live", False))


def item(cid):
    return next(i for i in db.load()["items"] if i["content_id"] == cid)


def require_go_live(public):
    if public and not go_live():
        raise Refused("go_live is false in config/editorial.json: public publishing needs the owner's Go-Live approval")


def check_marker(cid, platform):
    it = item(cid)
    if it.get(f"{platform}_status") == "UPLOADING":
        db.log(f"{platform}_upload_refused", cid, "11-publishing",
               "previous upload was interrupted; check the channel, then run contentq.py clear-upload")
        raise Refused(f"{cid}: an earlier {platform} upload was interrupted. Check the channel for this clip, "
                      f"then run: python pipeline/contentq.py clear-upload {cid} {platform}")


def set_fields(cid, **f):
    it = item(cid)
    return db.transition_fields(cid, it["rev"], "11-publishing", **f)


def record(cid, platform, pid, url, status):
    it = item(cid)
    urls = [u for u in it.get("published_urls") or [] if platform not in u.get("platform", "")]
    urls.append({"platform": platform, "url": url, "status": status})
    f = {f"{platform}_status": status, "published_urls": urls, "error_message": None}
    f["youtube_video_id" if platform == "youtube" else "facebook_post_id"] = pid
    it = set_fields(cid, **f)
    db.log(f"{platform}_{status.lower()}", cid, "11-publishing", url)
    if it["youtube_status"] == "PUBLISHED" and it["facebook_status"] == "PUBLISHED" and it["workflow_status"] != "PUBLISHED":
        db.transition(cid, "PUBLISHED", it["rev"], "11-publishing", force=True)
    return it


def fail(cid, platform, msg):
    set_fields(cid, **{f"{platform}_status": "FAILED", "error_message": msg[:300]})


def run(fn):
    """CLI wrapper: exit 0 ok/skip, 1 failed after retries, 3 refused by a safety rule."""
    try:
        fn()
    except Refused as e:
        print(json.dumps({"refused": str(e)}))
        sys.exit(3)
