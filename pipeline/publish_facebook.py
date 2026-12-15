#!/usr/bin/env python3
"""Agent 11: publish one rendered clip as a Facebook Page Reel (Graph API v25.0, 3-step flow).
Env: FB_PAGE_ID, FB_PAGE_TOKEN (GitHub Actions secrets - never logged).
Usage: publish_facebook.py spec.json video.mp4 [--draft | --schedule 2026-12-15T18:30:00+07:00]
--draft uploads without publishing (video_state=DRAFT) for the permission test.
Safety: publishing needs go_live=true; each step is retried on its own, and once the
finish step has succeeded the ID is saved and nothing is uploaded again. Prints JSON."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish_common as pc
import db

G = "https://graph.facebook.com/v25.0"
SLEEP = time.sleep


def http(req, timeout=60):  # single network entry point (tests replace it)
    return urllib.request.urlopen(req, timeout=timeout)


def post(url, params=None, data=None, headers=None, timeout=600):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    return json.load(http(urllib.request.Request(url + q, data=data if data is not None else b"", method="POST",
                                                 headers=headers or {}), timeout))


def retry(fn, what, tries=4):
    for a in range(tries):
        try:
            return fn()
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404):
                try:  # Graph error JSON (message/code only; it never contains the token)
                    er = json.loads(e.read().decode()).get("error", {})
                    e.msg = f"{e.msg}: code {er.get('code')}/{er.get('error_subcode')} {str(er.get('message'))[:160]}"
                except Exception:
                    pass
                raise
            err = e
        except Exception as e:
            err = e
        print(f"{what} attempt {a+1} failed: {type(err).__name__}: {str(err)[:200]}", file=sys.stderr)
        if a < tries - 1:
            SLEEP(2 ** a * 15)
    raise err


def page_token(page, tok):
    """If the secret holds a user token with a role on the Page, swap it for the Page's own token
    (a Page token made from a long-lived user token does not expire). Never printed."""
    if os.environ.get("FB_TEST_MODE"):
        return tok
    url = f"{G}/me/accounts?" + urllib.parse.urlencode({"fields": "id,access_token", "limit": "100", "access_token": tok})
    try:
        for a in json.load(urllib.request.urlopen(url, timeout=30)).get("data", []):
            if str(a.get("id")) == str(page) and a.get("access_token"):
                return a["access_token"]
    except Exception as e:
        print(f"page token lookup skipped: {type(e).__name__}", file=sys.stderr)
    return tok


def main(spec_path, video, draft=False, schedule=None):
    sp = json.load(open(spec_path)); cid = sp["content_id"]
    pc.require_go_live(not draft, cid)
    it = pc.item(cid)
    when = None
    if schedule:
        from datetime import datetime
        when = int(datetime.fromisoformat(schedule).timestamp())
        if when - time.time() < 12 * 60:
            raise pc.Refused(f"{cid}: Facebook needs the scheduled time at least ~10 minutes ahead ({schedule})")
    if it.get("facebook_post_id") and not (it.get("facebook_status") == "DRAFT" and not draft):
        print(json.dumps({"skipped": "already posted", "post_id": it["facebook_post_id"]})); return
    pc.check_marker(cid, "facebook")
    page, tok = os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"]
    tok = page_token(page, tok)
    size = os.path.getsize(video)
    try:
        vid = retry(lambda: post(f"{G}/{page}/video_reels", {"upload_phase": "start", "access_token": tok})["video_id"], "start")
        retry(lambda: post(f"https://rupload.facebook.com/video-upload/v25.0/{vid}", data=open(video, "rb").read(),
              headers={"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(size),
                       "Content-Type": "application/octet-stream"}), "transfer")
    except Exception as e:  # nothing is visible on the Page before the finish step
        pc.fail(cid, "facebook", f"{type(e).__name__}: {e}"); print(json.dumps({"failed": str(e)[:200]})); sys.exit(1)
    pc.set_fields(cid, facebook_status="UPLOADING")  # crash marker before the step that creates the post
    try:
        fin = {"access_token": tok, "video_id": vid, "upload_phase": "finish",
               "video_state": "DRAFT" if draft else ("SCHEDULED" if when else "PUBLISHED"),
               "description": sp["fb_caption"], "title": sp["fb_title"]}
        if when:
            fin["scheduled_publish_time"] = str(when)
        retry(lambda: post(f"{G}/{page}/video_reels", fin), "finish")
    except Exception as e:
        pc.set_fields(cid, error_message=f"facebook finish: {type(e).__name__}: {str(e)[:200]}")
        print(json.dumps({"failed": str(e)[:200], "marker": "UPLOADING"})); sys.exit(1)
    url = f"https://www.facebook.com/reel/{vid}"
    pc.record(cid, "facebook", vid, url, "DRAFT" if draft else ("SCHEDULED" if when else "PUBLISHING"))
    if when:
        pc.set_fields(cid, scheduled_at=schedule)
    st = {}
    for _ in range(40):  # wait for processing; a failure here never re-uploads
        try:
            st = json.load(http(urllib.request.Request(f"{G}/{vid}?fields=status&access_token={tok}")))["status"]
        except Exception as e:
            print(f"status check failed: {type(e).__name__}", file=sys.stderr); SLEEP(15); continue
        if st.get("video_status") == "error":
            pc.fail(cid, "facebook", json.dumps(st)[:300]); print(json.dumps({"post_id": vid, "error": st})); sys.exit(1)
        if st.get("video_status") in ("ready", "published") or st.get("publishing_phase", {}).get("status") == "complete" \
                or (when and st.get("processing_phase", {}).get("status") == "complete"):
            break
        SLEEP(15)
    if not draft and not when:
        pc.record(cid, "facebook", vid, url, "PUBLISHED")
    print(json.dumps({"post_id": vid, "url": url, "draft": draft, "scheduled": schedule, "status": st}))


def check():
    """Diagnostics only: which identity the secret is, its granted permissions, and whether a Page token is derived. Prints no token."""
    page, tok = os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"]
    def get(path, t):
        try:
            return json.load(urllib.request.urlopen(f"{G}/{path}{'&' if '?' in path else '?'}access_token={urllib.parse.quote(t)}", timeout=30))
        except urllib.error.HTTPError as e:
            return {"http": e.code, "error": json.loads(e.read().decode()).get("error", {}).get("message", "")[:160]}
    out = {"me": get("me?fields=id,name", tok)}
    out["permissions"] = [p["permission"] for p in get("me/permissions", tok).get("data", []) if p.get("status") == "granted"]
    out["page_lookup"] = {k: v for k, v in get(f"{page}?fields=id,name", tok).items() if k != "access_token"}
    pt = page_token(page, tok)
    out["page_token_derived"] = pt != tok
    out["accounts"] = [{"id": a.get("id"), "name": a.get("name"), "tasks": a.get("tasks")} for a in get("me/accounts", tok).get("data", [])]
    dbg = get(f"debug_token?input_token={urllib.parse.quote(tok)}", tok).get("data", {})
    out["token"] = {"type": dbg.get("type"), "valid": dbg.get("is_valid"), "expires_at": dbg.get("expires_at"),
                    "data_access_expires_at": dbg.get("data_access_expires_at"), "scopes": dbg.get("scopes")} if dbg else "debug_token unavailable"
    out["configured_page_id"] = page
    print(json.dumps(out, ensure_ascii=False))


def status_report():
    """Diagnostics only: live state of today's Facebook posts. Prints no token."""
    import datetime as _dt
    page, tok = os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"]
    tok = page_token(page, tok)
    pre = "AS2-" + _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=7))).strftime("%Y%m%d")
    for it in db.load()["items"]:
        if it["content_id"].startswith(pre) and it.get("facebook_post_id"):
            try:
                r = json.load(urllib.request.urlopen(f"{G}/{it['facebook_post_id']}?fields=status,published,permalink_url,created_time&access_token={urllib.parse.quote(tok)}", timeout=30))
            except urllib.error.HTTPError as e:
                r = {"http": e.code, "error": e.read().decode()[:200]}
            print(json.dumps({"id": it["content_id"], "post": it["facebook_post_id"], "result": r}, ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1:] == ["--status"]:
        status_report(); sys.exit(0)
    if sys.argv[1:] == ["--check"]:
        check(); sys.exit(0)
    sch = sys.argv[sys.argv.index("--schedule") + 1] if "--schedule" in sys.argv else None
    pc.run(lambda: main(sys.argv[1], sys.argv[2], "--draft" in sys.argv, sch))
