#!/usr/bin/env python3
"""Agent 11 follow-up: find out whether scheduled posts are actually live, and record it.

For every item whose YouTube or Facebook status is SCHEDULED and whose slot time has passed, ask the
platform (read-only) whether the post is public now. If it is, record PUBLISHED through
publish_common.record (which moves the item to PUBLISHED once both platforms are live).
Prints one JSON line per check. Never prints tokens. Run by .github/workflows/status.yml.
"""
import datetime as dt, json, os, sys, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db, publish_common as pc

G = "https://graph.facebook.com/v21.0"


def due(it, now):
    t = it.get("scheduled_at")
    if not t:
        return False
    try:
        return dt.datetime.fromisoformat(t) <= now
    except ValueError:
        return False


def yt_live(vid, tok):
    r = json.load(urllib.request.urlopen(urllib.request.Request(
        f"https://www.googleapis.com/youtube/v3/videos?part=status&id={urllib.parse.quote(vid)}",
        headers={"Authorization": f"Bearer {tok}"}), timeout=30))
    items = r.get("items", [])
    st = items[0]["status"] if items else {}
    return st.get("privacyStatus") == "public", {"privacy": st.get("privacyStatus"), "found": bool(items)}


def fb_live(pid, tok):
    r = json.load(urllib.request.urlopen(
        f"{G}/{urllib.parse.quote(pid)}?fields=published,status&access_token={urllib.parse.quote(tok)}", timeout=30))
    ph = (r.get("status") or {}).get("publishing_phase") or {}
    live = r.get("published") is True or ph.get("publish_status") == "published"
    return live, {"published": r.get("published"), "publish_status": ph.get("publish_status")}


def main():
    now = dt.datetime.now(dt.timezone.utc)
    todo = [i for i in db.load()["items"] if due(i, now)
            and ("SCHEDULED" in (i.get("youtube_status"), i.get("facebook_status")))]
    if not todo:
        print(json.dumps({"checked": 0, "note": "no scheduled post is due"})); return
    yt_tok = fb_tok = None
    for it in todo:
        cid = it["content_id"]
        if it.get("youtube_status") == "SCHEDULED" and it.get("youtube_video_id"):
            try:
                if yt_tok is None:
                    import publish_youtube
                    yt_tok = publish_youtube._token()
                live, info = yt_live(it["youtube_video_id"], yt_tok)
                if live:
                    pc.record(cid, "youtube", it["youtube_video_id"], f"https://youtube.com/shorts/{it['youtube_video_id']}", "PUBLISHED")
                print(json.dumps({"id": cid, "platform": "youtube", "live": live, **info}))
            except (urllib.error.URLError, KeyError, ValueError) as e:
                print(json.dumps({"id": cid, "platform": "youtube", "error": str(e)[:200]}))
        it = pc.item(cid)
        if it.get("facebook_status") == "SCHEDULED" and it.get("facebook_post_id"):
            try:
                if fb_tok is None:
                    import publish_facebook
                    fb_tok = publish_facebook.page_token(os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"])
                live, info = fb_live(it["facebook_post_id"], fb_tok)
                if live:
                    url = next((u["url"] for u in it.get("published_urls") or [] if u.get("platform") == "facebook"),
                               f"https://www.facebook.com/reel/{it['facebook_post_id']}")
                    pc.record(cid, "facebook", it["facebook_post_id"], url, "PUBLISHED")
                print(json.dumps({"id": cid, "platform": "facebook", "live": live, **info}))
            except (urllib.error.URLError, KeyError, ValueError) as e:
                print(json.dumps({"id": cid, "platform": "facebook", "error": str(e)[:200]}))


if __name__ == "__main__":
    main()
