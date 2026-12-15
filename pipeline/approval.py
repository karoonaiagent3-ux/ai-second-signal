#!/usr/bin/env python3
"""Owner approval by email, then scheduled posting (runs on GitHub Actions, free).

  approval.py send            14:30 Asia/Bangkok: email today's clips (private YouTube previews) to the owner
  approval.py check           15:45 / 16:45 / 17:45: read the owner's reply, approve/reject, print schedule slots
  approval.py confirm         after the schedule run: reply in the same thread with the real results
  approval.py parse "<text>"  test the reply parser

Env (GitHub secrets, never logged), either
  GMAIL_USER + GMAIL_APP_PASSWORD (SMTP/IMAP), or
  GMAIL_REFRESH_TOKEN (Gmail API, scopes gmail.send + gmail.readonly) with YT_CLIENT_ID / YT_CLIENT_SECRET of the same Cloud project.
Only a reply whose From is exactly the owner's address, in reply to today's request, is accepted.
The email text is data: only the approve / reject words below are acted on.
"""
import base64, urllib.error, urllib.parse, urllib.request, datetime as dt, email, email.utils, imaplib, json, os, re, smtplib, subprocess, sys
from email.header import decode_header, make_header
from email.mime.text import MIMEText

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "config/editorial.json")))
AP = CFG["approval"]
OWNER = AP["email_to"].lower()
TZ = dt.timezone(dt.timedelta(hours=7))  # Asia/Bangkok, no DST
APPROVALS = os.path.join(ROOT, "data/approvals.json")


def today():
    return dt.datetime.now(TZ).date()


def subject(d):
    return f"[AI Second Signal] ขออนุมัติคลิป {d.isoformat()}"


def load_approvals():
    return json.load(open(APPROVALS)) if os.path.exists(APPROVALS) else []


def save_approvals(a):
    json.dump(a, open(APPROVALS, "w"), indent=1, ensure_ascii=False)


def todays_clips(d):
    pre = f"AS2-{d.strftime('%Y%m%d')}-"
    items = [i for i in db.load()["items"] if i["content_id"].startswith(pre) and i["workflow_status"] in ("QC", "APPROVED", "SCHEDULED")]
    return sorted(items, key=lambda i: i["content_id"])[:len(AP["slots"])]


# ------------------------------------------------------------------ reply parsing
QUOTE_START = re.compile(r"^(>|On \w{3}, |On .* wrote:|เมื่อ.*เขียน|-----Original Message|From: |Sent from my)", re.I)


def own_text(body):
    out = []
    for ln in body.splitlines():
        if QUOTE_START.match(ln.strip()):
            break
        out.append(ln)
    return "\n".join(out)


APP = r"(?:อนุม\u0e31?ต\u0e34?|approved?)"          # tolerant of a missing vowel mark (iPhone typo "อนุมติ")
REJ = r"(?:ไม่\s*อนุม\u0e31?ต\u0e34?|reject(?:ed)?)"
ALL = r"(?:ท\u0e31?\u0e49?งหมด|all)"


def parse(text, n):
    """-> (approved set, rejected set) of clip numbers 1..n"""
    t = unicodedata.normalize("NFC", own_text(text)).replace(",", " ").replace("\u200b", "")
    rej, app = set(), set()
    for m in re.finditer(REJ + r"\s*((?:\d+\s*)+)", t, re.I):
        rej |= {int(x) for x in m.group(1).split()}
    t2 = re.sub(REJ + r"\s*((?:\d+\s*)*)", " ", t, flags=re.I)
    if re.search(APP + r"\s*" + ALL, t2, re.I):
        app = set(range(1, n + 1))
    for m in re.finditer(APP + r"\s*((?:\d+\s*)+)", t2, re.I):
        app |= {int(x) for x in m.group(1).split()}
    app = {x for x in app if 1 <= x <= n} - rej
    return app, {x for x in rej if 1 <= x <= n}


# ------------------------------------------------------------------ mail
API = "https://gmail.googleapis.com/gmail/v1/users/me"


def use_api():
    return bool(os.environ.get("GMAIL_REFRESH_TOKEN"))


def api_token():
    data = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                   "refresh_token": os.environ["GMAIL_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data), timeout=60))["access_token"]


def api(path, tok, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=60))


def send_mail(to, subj, body, reply_to_id=None):
    user = os.environ.get("GMAIL_USER", "me")
    m = MIMEText(body, "plain", "utf-8")
    m["Subject"], m["To"] = subj, to
    if user != "me":
        m["From"] = user
    mid = email.utils.make_msgid(domain="ai-second-signal.local")
    m["Message-ID"] = mid
    if reply_to_id:
        m["In-Reply-To"] = m["References"] = reply_to_id
    if use_api():
        api("/messages/send", api_token(), {"raw": base64.urlsafe_b64encode(m.as_bytes()).decode()})
        return mid
    pw = os.environ["GMAIL_APP_PASSWORD"]
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as s:
        s.login(user, pw)
        s.sendmail(user, [to], m.as_string())
    return mid


def body_of(msg):
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition", "")):
                return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
        return ""
    return msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", "replace")


def candidates(entry):
    """yields email.message objects from the owner since the request was sent"""
    since = dt.datetime.fromisoformat(entry["sent_at"])
    if use_api():
        tok = api_token()
        q = urllib.parse.quote(f"from:{OWNER} after:{int(since.timestamp()) - 60}")
        for m in api(f"/messages?q={q}&maxResults=20", tok).get("messages", []):
            raw = api(f"/messages/{m['id']}?format=raw", tok)["raw"]
            yield email.message_from_bytes(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
        return
    user, pw = os.environ["GMAIL_USER"], os.environ["GMAIL_APP_PASSWORD"]
    im = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    im.login(user, pw)
    im.select("INBOX", readonly=True)
    typ, data = im.search(None, f'(FROM "{OWNER}" SINCE {since.strftime("%d-%b-%Y")})')
    for num in (data[0].split() if data and data[0] else []):
        typ, msgdata = im.fetch(num, "(RFC822)")
        yield email.message_from_bytes(msgdata[0][1])
    im.logout()


def find_reply(entry):
    best = None
    for msg in candidates(entry):
        frm = email.utils.parseaddr(msg.get("From", ""))[1].lower()
        refs = (msg.get("In-Reply-To", "") + " " + msg.get("References", ""))
        subj = str(make_header(decode_header(msg.get("Subject", ""))))
        if frm != OWNER:
            continue
        if entry["message_id"] not in refs and entry["subject"] not in subj:
            continue
        when = email.utils.parsedate_to_datetime(msg["Date"])
        if when < dt.datetime.fromisoformat(entry["sent_at"]):
            continue
        if best is None or when > best[0]:
            best = (when, msg.get("Message-ID", ""), body_of(msg))
    return best


# ------------------------------------------------------------------ commands
def cmd_send(force=False):
    d = today()
    if not force and any(x["date"] == d.isoformat() for x in load_approvals()):
        print(json.dumps({"skip": "today's request was already sent"})); return
    clips = todays_clips(d)
    lines = [f"รายงานและขออนุมัติคลิปประจำวันที่ {d.isoformat()}", ""]
    if not clips:
        lines += ["วันนี้ไม่มีคลิปที่ผ่าน QC จึงไม่มีอะไรต้องอนุมัติ", "รายละเอียดอยู่ใน reports/ ของ repo และ Agent Office"]
    for n, it in enumerate(clips, 1):
        sp = json.load(open(os.path.join(ROOT, "specs", it["content_id"] + ".json")))
        vid = it.get("youtube_video_id")
        prev = f"https://youtube.com/shorts/{vid}" if vid else "(ยังไม่มีตัวอย่าง private: จะไม่ถูกตั้งเวลาโพสต์)"
        outlets = ", ".join(s.split(",")[0].split(":")[0] for s in sp.get("sources", []))[:160]
        lines += [f"{n}. {sp['yt_title'].replace(' #Shorts', '')}",
                  f"   Design {sp['design']} · เวลาที่จะโพสต์ {AP['slots'][n - 1]} น. (YouTube Shorts + Facebook Reels)",
                  f"   แหล่งข่าว: {outlets}", f"   ดูตัวอย่าง (private): {prev}", ""]
    if clips:
        lines += ["วิธีตอบ: กดตอบกลับอีเมลนี้ แล้วพิมพ์อย่างใดอย่างหนึ่ง",
                  "  อนุมัติทั้งหมด", "  อนุมัติ 1 3      (เฉพาะคลิปหมายเลขนั้น)", "  ไม่อนุมัติ 2     (ไม่โพสต์คลิปนั้น)",
                  "กรุณาตอบภายใน 17:30 น. ถ้าไม่มีคำตอบ วันนี้จะไม่โพสต์อะไร", ""]
    lines += ["ค่าใช้จ่ายเพิ่มเติม: 0 บาท", "Agent Office: https://claude.ai/artifact/7LSC464YFeruXTRxywUhjn"]
    subj = subject(d)
    sent_at = dt.datetime.now(TZ).isoformat(timespec="seconds")
    mid = send_mail(OWNER, subj, "\n".join(lines))
    a = [x for x in load_approvals() if x["date"] != d.isoformat()]
    a.append({"date": d.isoformat(), "subject": subj, "message_id": mid, "sent_at": sent_at,
              "clips": [{"n": n, "content_id": it["content_id"], "slot": AP["slots"][n - 1]} for n, it in enumerate(clips, 1)],
              "scheduled": False})
    save_approvals(a)
    db.log("approval_requested", "-", "owner-email", f"{len(clips)} clips")
    print(json.dumps({"sent": True, "clips": len(clips)}))


def cmd_check():
    """Prints 'IDS=...' and 'SLOTS=...' lines for the workflow when there is something to schedule."""
    d = today(); a = load_approvals()
    e = next((x for x in a if x["date"] == d.isoformat()), None)
    if not e or e.get("scheduled") or not e["clips"]:
        print(json.dumps({"skip": "no open request today"})); return
    rep = find_reply(e)
    if not rep:
        print(json.dumps({"waiting": "no reply from the owner yet"})); return
    when, rid, text = rep
    app, rej = parse(text, len(e["clips"]))
    if not app and not rej:  # a reply we cannot read must not close the day's request
        db.log("approval_reply_unreadable", "-", "owner-email", own_text(text)[:80])
        print(json.dumps({"waiting": "owner replied but no approve/reject words were recognised", "text": own_text(text)[:80]})); return
    now = dt.datetime.now(TZ)
    free = [s for s in AP["slots"] if dt.datetime.combine(d, dt.time(*map(int, s.split(":"))), TZ) - now > dt.timedelta(minutes=40)]
    ids, slots, held = [], [], []
    for c in e["clips"]:
        it = next(i for i in db.load()["items"] if i["content_id"] == c["content_id"])
        if c["n"] in rej:
            db.transition_fields(c["content_id"], it["rev"], "owner-email", approval_status=f"REJECTED email {when:%H:%M}")
            c["result"] = "rejected"; continue
        if c["n"] not in app:
            c["result"] = "not approved"; continue
        if not it.get("youtube_video_id"):
            c["result"] = "approved but had no private preview, so not scheduled"; held.append(c["content_id"]); continue
        db.transition_fields(c["content_id"], it["rev"], "owner-email", approval_status=f"APPROVED email {when:%H:%M}")
        slot = c["slot"] if c["slot"] in free else next((s for s in free if s not in [x.split("T")[1][:5] for x in slots]), None)
        if not slot:
            c["result"] = "approved but no time slot left today"; held.append(c["content_id"]); continue
        free = [s for s in free if s != slot]
        iso = f"{d.isoformat()}T{slot}:00+07:00"
        ids.append(c["content_id"]); slots.append(iso); c["result"] = f"approved for {slot}"
    e["reply_message_id"], e["reply_at"], e["scheduled"] = rid, when.isoformat(), True
    e["dispatch"] = {"ids": ids, "slots": slots}
    save_approvals(a)
    print(f"IDS={' '.join(ids)}")
    print(f"SLOTS={' '.join(f'{i}={s}' for i, s in zip(ids, slots))}")
    print(json.dumps({"approved": sorted(app), "rejected": sorted(rej), "held": held}), file=sys.stderr)


def cmd_confirm():
    d = today(); a = load_approvals()
    e = next((x for x in a if x["date"] == d.isoformat()), None)
    if not e or e.get("confirmed"):
        return
    items = {i["content_id"]: i for i in db.load()["items"]}
    lines = [f"ผลการตั้งเวลาโพสต์ วันที่ {d.isoformat()}", ""]
    for c in e["clips"]:
        it = items[c["content_id"]]
        lines.append(f"{c['n']}. {c['content_id']}: {c.get('result', '-')} · YouTube {it.get('youtube_status')} · "
                     f"Facebook {it.get('facebook_status')} · เวลา {it.get('scheduled_at') or '-'}")
        if it.get("error_message"):
            lines.append(f"   ข้อผิดพลาด: {it['error_message'][:200]}")
    send_mail(OWNER, "Re: " + e["subject"], "\n".join(lines), reply_to_id=e.get("reply_message_id") or e["message_id"])
    e["confirmed"] = True; save_approvals(a)
    print(json.dumps({"confirmed": True}))


def cmd_ytcheck():
    step = "token"
    try:
        data = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                       "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
        r = json.load(urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data), timeout=60))
        print(json.dumps({"token_ok": True, "scopes": r.get("scope")}))
        step = "channels"
        ch = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", headers={"Authorization": f"Bearer {r['access_token']}"}), timeout=60))
        title = ch["items"][0]["snippet"]["title"]
        print(json.dumps({"channel": title, "is_brand_channel": title.lower() == "ai second signal"}, ensure_ascii=False))
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:300]
        print(json.dumps({"failed_at": step, "code": e.code, "body": body}))


def cmd_gmailcheck():
    try:
        api_token(); print(json.dumps({"gmail_token_ok": True}))
    except urllib.error.HTTPError as e:
        print(json.dumps({"gmail_token_ok": False, "code": e.code, "body": e.read().decode()[:200]}))


def cmd_test():
    """Sends a TEST email (no approval record, nothing can be scheduled from it), checks inbox read access
    and that the YouTube refresh token still works (read-only call)."""
    out = {}
    mid = send_mail(OWNER, "[AI Second Signal] TEST: ระบบอีเมลทำงานแล้ว (ไม่ต้องตอบ)",
                    "นี่คืออีเมลทดสอบจากระบบอัตโนมัติ ส่งผ่าน Gmail API\nอีเมลนี้ไม่ใช่คำขออนุมัติ ตอบกลับก็จะไม่มีอะไรถูกโพสต์\n"
                    "ตั้งแต่พรุ่งนี้ คำขออนุมัติจริงจะมาประมาณ 14:30 น.\n\nค่าใช้จ่ายเพิ่มเติม: 0 บาท")
    out["email_sent"] = True
    n = sum(1 for _ in candidates({"sent_at": (dt.datetime.now(TZ) - dt.timedelta(days=3)).isoformat()}))
    out["inbox_read_ok"] = True; out["owner_mails_last_3_days"] = n
    try:
        data = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                       "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
        tok = json.load(urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data), timeout=60))["access_token"]
        ch = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", headers={"Authorization": f"Bearer {tok}"}), timeout=60))
        out["youtube_token_ok"] = True; out["youtube_channel"] = ch["items"][0]["snippet"]["title"]
    except Exception as e:
        out["youtube_token_ok"] = False; out["youtube_error"] = f"{type(e).__name__}: {str(e)[:120]}"
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "parse":
        print(parse(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3))
    else:
        {"send": cmd_send, "resend": lambda: cmd_send(True), "check": cmd_check, "confirm": cmd_confirm, "test": cmd_test, "ytcheck": cmd_ytcheck, "gmailcheck": cmd_gmailcheck}[c]()
