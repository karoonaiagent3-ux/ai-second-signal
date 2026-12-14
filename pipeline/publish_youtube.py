#!/usr/bin/env python3
"""Upload one rendered clip to YouTube (Data API v3, resumable upload).
Env: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (GitHub Actions secrets - never logged).
Usage: publish_youtube.py spec.json video.mp4 [--privacy private|unlisted|public]
Prints JSON {video_id, url}. Idempotent: skips if the DB already has a youtube_video_id."""
import json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db

def token():
    data = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                   "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data, timeout=30))["access_token"]

def main(spec_path, video, privacy="private"):
    sp = json.load(open(spec_path)); cid = sp["content_id"]
    it = next(i for i in db.load()["items"] if i["content_id"] == cid)
    if it.get("youtube_video_id"):
        print(json.dumps({"skipped": "already uploaded", "video_id": it["youtube_video_id"]})); return
    meta = {"snippet": {"title": sp["yt_title"], "description": sp["yt_description"], "categoryId": "25",
                        "tags": [h.lstrip("#") for h in sp["hashtags"]], "defaultLanguage": "en"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": bool(sp.get("ai_disclosure", True))}}
    size = os.path.getsize(video)
    for attempt in range(4):
        try:
            tok = token()
            req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                data=json.dumps(meta).encode(), method="POST", headers={"Authorization": f"Bearer {tok}",
                "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4",
                "X-Upload-Content-Length": str(size)})
            loc = urllib.request.urlopen(req, timeout=60).headers["Location"]
            up = urllib.request.Request(loc, data=open(video, "rb").read(), method="PUT",
                headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"})
            res = json.load(urllib.request.urlopen(up, timeout=600))
            vid = res["id"]
            print(json.dumps({"video_id": vid, "url": f"https://youtube.com/shorts/{vid}", "privacy": privacy}))
            return
        except Exception as e:  # transient errors: exponential backoff
            print(f"attempt {attempt+1} failed: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            time.sleep(2 ** attempt * 15)
    sys.exit(1)

if __name__ == "__main__":
    pv = sys.argv[sys.argv.index("--privacy") + 1] if "--privacy" in sys.argv else "private"
    main(sys.argv[1], sys.argv[2], pv)
