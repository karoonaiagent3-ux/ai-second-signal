"""Recovery + duplicate-post tests. No network, no secrets: platform APIs are faked.
Run: python -m pytest -q tests  (or python tests/test_safety.py)"""
import io, json, os, shutil, sys, tempfile, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))
import db, publish_common as pc, publish_youtube as yt, publish_facebook as fb

os.environ.update(YT_CLIENT_ID="x", YT_CLIENT_SECRET="x", YT_REFRESH_TOKEN="x", FB_PAGE_ID="1", FB_PAGE_TOKEN="x", FB_TEST_MODE="1", YT_TEST_MODE="1")
yt.SLEEP = fb.SLEEP = lambda s: None


class Resp(io.BytesIO):
    def __init__(self, obj=None, headers=None):
        super().__init__(json.dumps(obj or {}).encode()); self.headers = headers or {}


def http_err(code, headers=None):
    return urllib.error.HTTPError("u", code, "x", headers or {}, io.BytesIO(b"{}"))


def setup(go_live=False, approval=False):
    d = tempfile.mkdtemp()
    os.makedirs(f"{d}/data"); os.makedirs(f"{d}/config")
    db.DB, db.LOG = f"{d}/data/content_db.json", f"{d}/data/activity_log.jsonl"
    json.dump({"go_live": go_live, "approval_required": approval}, open(f"{d}/config/editorial.json", "w")); pc.ROOT = d
    it = db.add({"topic": "Test story", "primary_url": "https://example.org/a", "fact_check_status": "VERIFIED"}, "t")
    for s in ["RESEARCHING", "VERIFIED", "SCRIPTING", "PRODUCTION", "QC"]:
        it = db.transition(it["content_id"], s, it["rev"], "t")
    spec = {"content_id": it["content_id"], "yt_title": "T", "yt_description": "D", "hashtags": ["#a"],
            "fb_caption": "C", "fb_title": "T", "ai_disclosure": True}
    json.dump(spec, open(f"{d}/spec.json", "w")); open(f"{d}/v.mp4", "wb").write(b"0" * 1000)
    return d, it["content_id"]


def calls(log):
    return [c for c in log]


def fake_yt(script):
    """script: list of callables or responses, consumed per http() call; records (method, url)."""
    seen = []
    def h(req, timeout=60):
        seen.append((req.get_method(), req.full_url.split("?")[0]))
        step = script.pop(0)
        if isinstance(step, Exception): raise step
        return step
    return h, seen


def run(fn):
    try: fn(); return 0
    except SystemExit as e: return e.code
    except pc.Refused: return 3


def test_public_blocked_without_go_live():
    d, cid = setup(go_live=False)
    yt.http, seen = fake_yt([])
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "public")) == 3 and seen == []
    fb.http, seen = fake_yt([])
    assert run(lambda: fb.main(f"{d}/spec.json", f"{d}/v.mp4", draft=False)) == 3 and seen == []


def test_youtube_private_then_no_duplicate():
    d, cid = setup()
    tok = Resp({"access_token": "t"})
    yt.http, seen = fake_yt([tok, Resp({}, {"Location": "https://up/s1"}), Resp({"id": "VID1"})])
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "private")) == 0
    it = pc.item(cid); assert it["youtube_video_id"] == "VID1" and it["youtube_status"] == "PRIVATE"
    yt.http, seen = fake_yt([])  # second run: must not touch the network
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "private")) == 0 and seen == []


def test_transient_errors_resume_same_session():
    d, cid = setup()
    tok = Resp({"access_token": "t"})
    yt.http, seen = fake_yt([tok, http_err(503), Resp({}, {"Location": "https://up/s1"}),   # start retried (no video yet)
                             ConnectionResetError("reset"), http_err(308, {"Range": "bytes=0-499"}),  # transfer cut at 500
                             Resp({"id": "VID2"})])
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "private")) == 0
    posts = [s for s in seen if s[0] == "POST" and "upload" in s[1]]
    assert len(posts) == 2  # first start attempt failed with 503 -> only ONE session actually opened
    assert pc.item(cid)["youtube_video_id"] == "VID2"


def test_interrupted_upload_blocks_reupload():
    d, cid = setup()
    tok = Resp({"access_token": "t"})
    errs = []
    for _ in range(5): errs += [ConnectionResetError("x"), http_err(500)]
    yt.http, seen = fake_yt([tok, Resp({}, {"Location": "https://up/s1"})] + errs)
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "private")) == 1
    assert pc.item(cid)["youtube_status"] == "UPLOADING"
    yt.http, seen = fake_yt([])
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "private")) == 3 and seen == []


def test_go_live_switches_private_to_public_not_reupload():
    d, cid = setup(go_live=True)
    yt.http, _ = fake_yt([Resp({"access_token": "t"}), Resp({}, {"Location": "https://up/s"}), Resp({"id": "V"})])
    run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "private"))
    yt.http, seen = fake_yt([Resp({"access_token": "t"}), Resp({"id": "V"})])
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "public")) == 0
    assert seen[-1] == ("PUT", "https://www.googleapis.com/youtube/v3/videos") and pc.item(cid)["youtube_status"] == "PUBLISHED"


def test_facebook_finish_saved_and_status_poll_never_reuploads():
    d, cid = setup(go_live=True)
    fb.http, seen = fake_yt([Resp({"video_id": "R1"}), Resp({"success": True}), Resp({"success": True}),
                             ConnectionResetError("poll"), Resp({"status": {"video_status": "ready"}})])
    assert run(lambda: fb.main(f"{d}/spec.json", f"{d}/v.mp4", draft=False)) == 0
    assert sum(1 for s in seen if s[1].endswith("/video_reels")) == 2  # one start + one finish
    it = pc.item(cid); assert it["facebook_post_id"] == "R1" and it["facebook_status"] == "PUBLISHED"
    fb.http, seen = fake_yt([])
    assert run(lambda: fb.main(f"{d}/spec.json", f"{d}/v.mp4", draft=False)) == 0 and seen == []


def test_both_platforms_published_moves_item_to_published():
    d, cid = setup(go_live=True)
    yt.http, _ = fake_yt([Resp({"access_token": "t"}), Resp({}, {"Location": "https://up/s"}), Resp({"id": "V"})])
    run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "public"))
    fb.http, _ = fake_yt([Resp({"video_id": "R"}), Resp({}), Resp({}), Resp({"status": {"video_status": "ready"}})])
    run(lambda: fb.main(f"{d}/spec.json", f"{d}/v.mp4"))
    assert pc.item(cid)["workflow_status"] == "PUBLISHED"


def test_db_rules():
    d, cid = setup()
    again = db.add({"topic": "Test story", "primary_url": "https://example.org/a"}, "t")
    assert again["content_id"] == cid and len(db.load()["items"]) == 1          # duplicate blocked
    x = db.add({"topic": "Unverified", "primary_url": "https://example.org/b"}, "t")
    for s in ["RESEARCHING", "VERIFIED"]: x = db.transition(x["content_id"], s, x["rev"], "t")
    try: db.transition(x["content_id"], "SCRIPTING", x["rev"], "t"); assert False
    except ValueError: pass                                                       # verification gate
    try: db.transition(cid, "APPROVED", 0, "t"); assert False
    except RuntimeError: pass                                                     # stale rev lock
    it = pc.item(cid)
    for _ in range(4): it = db.transition(cid, "RETRYING", it["rev"], "t")
    assert it["workflow_status"] == "FAILED" and it["retry_count"] == 4           # retry limit 3



def test_approval_required_blocks_public_and_schedule_until_owner_approves():
    d, cid = setup(go_live=True, approval=True)
    yt.http, seen = fake_yt([]); fb.http, seen2 = fake_yt([])
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "public")) == 3
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "private", "2099-01-01T18:30:00+07:00")) == 3
    assert run(lambda: fb.main(f"{d}/spec.json", f"{d}/v.mp4", False, "2099-01-01T18:30:00+07:00")) == 3
    assert seen == [] and seen2 == []
    # private preview upload is still allowed before approval
    yt.http, _ = fake_yt([Resp({"access_token": "t"}), Resp({}, {"Location": "https://up/s"}), Resp({"id": "V"})])
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "private")) == 0
    it = pc.item(cid); db.transition_fields(cid, it["rev"], "owner-email", approval_status="APPROVED test")
    yt.http, seen = fake_yt([Resp({"access_token": "t"}), Resp({"id": "V"})])
    assert run(lambda: yt.main(f"{d}/spec.json", f"{d}/v.mp4", "private", "2099-01-01T18:30:00+07:00")) == 0
    assert seen[-1][0] == "PUT" and pc.item(cid)["youtube_status"] == "SCHEDULED"   # same video, no re-upload
    fb.http, seen = fake_yt([Resp({"video_id": "R"}), Resp({}), Resp({}), Resp({"status": {"video_status": "ready"}})])
    assert run(lambda: fb.main(f"{d}/spec.json", f"{d}/v.mp4", False, "2099-01-01T18:30:00+07:00")) == 0
    it = pc.item(cid); assert it["facebook_status"] == "SCHEDULED" and it["scheduled_at"].startswith("2099")
    fb.http, seen = fake_yt([])  # second run never re-posts
    assert run(lambda: fb.main(f"{d}/spec.json", f"{d}/v.mp4", False, "2099-01-01T18:30:00+07:00")) == 0 and seen == []

if __name__ == "__main__":
    fails = 0
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            try: f(); print("PASS", n)
            except Exception as e: fails += 1; print("FAIL", n, type(e).__name__, e)
    sys.exit(1 if fails else 0)
