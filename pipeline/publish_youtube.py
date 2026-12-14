#!/usr/bin/env python3
"""Agent 11: upload one rendered clip to YouTube (Data API v3, resumable upload).
Env: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (GitHub Actions secrets - never logged).
Usage: publish_youtube.py spec.json video.mp4 [--privacy private|unlisted|public] [--schedule 2026-12-15T18:30:00+07:00]
Safety: public needs go_live=true; no second upload if the DB has an ID or an interrupted
upload marker; an interrupted transfer is resumed on the same upload session, never restarted
as a new video. A clip uploaded privately for the test is switched to public on Go-Live
(videos.update) instead of being uploaded twice. Prints JSON."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish_common as pc

API = "https://www.googleapis.com"
SLEEP = time.sleep


def http(req, timeout=60):  # single network entry point (tests replace it)
    return urllib.request.urlopen(req, timeout=timeout)


def token():
    tok = _token()
    check_channel(tok)
    return tok


EXPECTED_CHANNEL = "AI SECOND SIGNAL"


def check_channel(tok):
    """Refuse to touch any channel but the brand channel (a token made with the wrong Google account would
    otherwise upload to the owner's personal channel)."""
    if os.environ.get("YT_TEST_MODE"):
        return
    r = json.load(urllib.request.urlopen(urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", headers={"Authorization": f"Bearer {tok}"}), timeout=30))
    titles = [i["snippet"]["title"] for i in r.get("items", [])]
    if EXPECTED_CHANNEL.lower() not in [t.lower() for t in titles]:
        raise pc.Refused(f"YouTube token belongs to channel {titles}, not {EXPECTED_CHANNEL}: redo the token with the brand channel")


def _token():
    data = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                   "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    return json.load(http(urllib.request.Request("https://oauth2.googleapis.com/token", data)))["access_token"]


def status_body(privacy, sp, publish_at=None):
    b = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
         "containsSyntheticMedia": bool(sp.get("ai_disclosure", True))}
    if publish_at:  # YouTube publishes it by itself at this time; the video must stay private until then
        b["privacyStatus"] = "private"; b["publishAt"] = publish_at
    return b


def retry(fn, what, tries=4):
    for a in range(tries):
        try:
            return fn()
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404):  # not transient: bad request, auth, quota, permission
                raise
            err = e
        except Exception as e:
            err = e
        print(f"{what} attempt {a+1} failed: {type(err).__name__}: {str(err)[:200]}", file=sys.stderr)
        if a < tries - 1:
            SLEEP(2 ** a * 15)
    raise err


def upload(loc, path, size, tok):
    """Send the file on one resumable session; after a failure ask the session how much
    arrived and continue from there. Never opens a second session (= never a second video)."""
    sent = 0
    for a in range(5):
        try:
            with open(path, "rb") as f:
                f.seek(sent)
                body = f.read()
            h = {"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"}
            if sent:
                h["Content-Range"] = f"bytes {sent}-{size-1}/{size}"
            return json.load(http(urllib.request.Request(loc, data=body, method="PUT", headers=h), timeout=900))
        except Exception as e:
            print(f"transfer attempt {a+1} failed: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            SLEEP(2 ** a * 10)
            try:  # where did the session stop?
                q = urllib.request.Request(loc, data=b"", method="PUT", headers={
                    "Authorization": f"Bearer {tok}", "Content-Range": f"bytes */{size}"})
                return json.load(http(q))  # 200/201: upload had actually completed
            except urllib.error.HTTPError as h:
                if h.code != 308:
                    raise
                rng = h.headers.get("Range")
                sent = int(rng.split("-")[1]) + 1 if rng else 0
    raise RuntimeError("transfer did not complete on the resumable session")


def main(spec_path, video, privacy="private", publish_at=None):
    sp = json.load(open(spec_path)); cid = sp["content_id"]
    pc.require_go_live(privacy == "public" or bool(publish_at), cid)
    it = pc.item(cid)
    if it.get("youtube_video_id"):
        vid = it["youtube_video_id"]
        if publish_at and it.get("youtube_status") not in ("PUBLISHED", "SCHEDULED"):
            tok = retry(token, "token")
            body = json.dumps({"id": vid, "status": status_body("private", sp, publish_at)}).encode()
            retry(lambda: http(urllib.request.Request(f"{API}/youtube/v3/videos?part=status", data=body, method="PUT",
                  headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})), "videos.update")
            pc.record(cid, "youtube", vid, f"https://youtube.com/shorts/{vid}", "SCHEDULED")
            pc.set_fields(cid, scheduled_at=publish_at)
            print(json.dumps({"video_id": vid, "scheduled": publish_at})); return
        if privacy == "public" and it.get("youtube_status") != "PUBLISHED":
            tok = retry(token, "token")
            body = json.dumps({"id": vid, "status": status_body("public", sp)}).encode()
            retry(lambda: http(urllib.request.Request(f"{API}/youtube/v3/videos?part=status", data=body, method="PUT",
                  headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})), "videos.update")
            pc.record(cid, "youtube", vid, f"https://youtube.com/shorts/{vid}", "PUBLISHED")
            print(json.dumps({"video_id": vid, "switched_to": "public"})); return
        print(json.dumps({"skipped": "already uploaded", "video_id": vid})); return
    pc.check_marker(cid, "youtube")
    meta = {"snippet": {"title": sp["yt_title"], "description": sp["yt_description"], "categoryId": "25",
                        "tags": [h.lstrip("#") for h in sp["hashtags"]], "defaultLanguage": "en"},
            "status": status_body(privacy, sp, publish_at)}
    size = os.path.getsize(video)
    try:
        tok = retry(token, "token")
        init = urllib.request.Request(f"{API}/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            data=json.dumps(meta).encode(), method="POST", headers={"Authorization": f"Bearer {tok}",
            "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(size)})
        loc = retry(lambda: http(init).headers["Location"], "start session")  # no video exists yet
    except Exception as e:
        pc.fail(cid, "youtube", f"{type(e).__name__}: {e}"); print(json.dumps({"failed": str(e)[:200]})); sys.exit(1)
    pc.set_fields(cid, youtube_status="UPLOADING")  # crash marker
    try:
        res = upload(loc, video, size, tok)
    except Exception as e:
        # leave UPLOADING: we cannot be sure YouTube has no copy, so a human checks before any retry
        pc.set_fields(cid, error_message=f"youtube transfer: {type(e).__name__}: {str(e)[:200]}")
        print(json.dumps({"failed": str(e)[:200], "marker": "UPLOADING"})); sys.exit(1)
    vid = res["id"]
    st = "SCHEDULED" if publish_at else ("PUBLISHED" if privacy == "public" else privacy.upper())
    pc.record(cid, "youtube", vid, f"https://youtube.com/shorts/{vid}", st)
    if publish_at:
        pc.set_fields(cid, scheduled_at=publish_at)
    print(json.dumps({"video_id": vid, "url": f"https://youtube.com/shorts/{vid}", "privacy": privacy, "scheduled": publish_at}))


if __name__ == "__main__":
    pv = sys.argv[sys.argv.index("--privacy") + 1] if "--privacy" in sys.argv else "private"
    sch = sys.argv[sys.argv.index("--schedule") + 1] if "--schedule" in sys.argv else None
    pc.run(lambda: main(sys.argv[1], sys.argv[2], pv, sch))
