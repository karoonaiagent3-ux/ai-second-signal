#!/usr/bin/env python3
"""Publish one rendered clip as a Facebook Page Reel (Graph API v25.0, 3-step flow).
Env: FB_PAGE_ID, FB_PAGE_TOKEN (GitHub Actions secrets - never logged).
Usage: publish_facebook.py spec.json video.mp4 [--draft]
--draft uploads without publishing (video_state=DRAFT) for permission tests."""
import json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db
G = "https://graph.facebook.com/v25.0"

def post(url, params=None, data=None, headers=None):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    req = urllib.request.Request(url + q, data=data if data is not None else b"", method="POST", headers=headers or {})
    return json.load(urllib.request.urlopen(req, timeout=600))

def main(spec_path, video, draft=False):
    sp = json.load(open(spec_path)); cid = sp["content_id"]
    it = next(i for i in db.load()["items"] if i["content_id"] == cid)
    if it.get("facebook_post_id"):
        print(json.dumps({"skipped": "already posted", "post_id": it["facebook_post_id"]})); return
    page, tok = os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"]
    for attempt in range(4):
        try:
            vid = post(f"{G}/{page}/video_reels", {"upload_phase": "start", "access_token": tok})["video_id"]
            size = os.path.getsize(video)
            post(f"https://rupload.facebook.com/video-upload/v25.0/{vid}", data=open(video, "rb").read(),
                 headers={"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(size),
                          "Content-Type": "application/octet-stream"})
            post(f"{G}/{page}/video_reels", {"access_token": tok, "video_id": vid, "upload_phase": "finish",
                 "video_state": "DRAFT" if draft else "PUBLISHED", "description": sp["fb_caption"], "title": sp["fb_title"]})
            for _ in range(40):  # wait for processing/publishing
                st = json.load(urllib.request.urlopen(f"{G}/{vid}?fields=status&access_token={tok}", timeout=60))["status"]
                if st.get("video_status") in ("ready", "published") or st.get("publishing_phase", {}).get("status") == "complete":
                    break
                if st.get("video_status") == "error":
                    raise RuntimeError(json.dumps(st)[:300])
                time.sleep(15)
            print(json.dumps({"video_id": vid, "url": f"https://www.facebook.com/reel/{vid}", "draft": draft, "status": st}))
            return
        except Exception as e:
            print(f"attempt {attempt+1} failed: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            time.sleep(2 ** attempt * 15)
    sys.exit(1)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--draft" in sys.argv)
