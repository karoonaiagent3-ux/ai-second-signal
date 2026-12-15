#!/usr/bin/env python3
"""Owner rule 15 Dec 2026: once clips are posted, delete our stored copies of the videos to save storage.
Deletes the rendered-video artifacts of GitHub Actions runs (the posts on YouTube/Facebook are never touched).
Every publish re-renders from specs/, so no step of the pipeline needs these files later.
Runs from approval.yml (21:30 Asia/Bangkok, after the last 20:00 slot). Keeps everything while any clip
is still waiting for a future posting time, and keeps artifacts younger than 3 hours."""
import datetime as dt, json, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db

REPO = os.environ.get("GITHUB_REPOSITORY", "karoonaiagent3-ux/ai-second-signal")
TOK = os.environ["GH_TOKEN"]
API = f"https://api.github.com/repos/{REPO}/actions/artifacts"


def call(url, method="GET"):
    req = urllib.request.Request(url, method=method, headers={"Authorization": f"Bearer {TOK}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r) if method == "GET" else None


def main():
    now = dt.datetime.now(dt.timezone.utc)
    waiting = [i["content_id"] for i in db.load()["items"]
               if i.get("scheduled_at") and dt.datetime.fromisoformat(i["scheduled_at"]) > now
               and i["workflow_status"] not in ("REJECTED", "FAILED")]
    if waiting:
        print(json.dumps({"kept_all": "clips still waiting to post", "ids": waiting})); return
    freed, n = 0, 0
    for page in range(1, 6):
        arts = call(f"{API}?per_page=100&page={page}")["artifacts"]
        for a in arts:
            age = now - dt.datetime.fromisoformat(a["created_at"].replace("Z", "+00:00"))
            if a["name"] == "videos" and not a["expired"] and age > dt.timedelta(hours=3):
                call(f"{API}/{a['id']}", "DELETE"); freed += a["size_in_bytes"]; n += 1
        if len(arts) < 100:
            break
    if n:
        db.log("storage_cleanup", "-", "12-ops", f"deleted {n} video artifacts, {freed / 1e6:.0f} MB")
    print(json.dumps({"deleted_artifacts": n, "freed_mb": round(freed / 1e6)}))


if __name__ == "__main__":
    main()
