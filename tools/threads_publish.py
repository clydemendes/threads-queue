#!/usr/bin/env python3
"""Post the day's Threads posts through the official Threads API.

Runs on GitHub Actions every 10 minutes (see .github/workflows/threads.yml),
and can also be run on the Mac.

  python3 tools/threads_publish.py due              post the oldest post that is due (one per run)
  python3 tools/threads_publish.py check [DATE]     test everything for DATE without posting anything
  python3 tools/threads_publish.py list  [DATE]     show the schedule and what is already posted
  python3 tools/threads_publish.py now DATE NUMBER  publish one chosen post right away

Posts come from days/<DATE>/posts.md. Media is fetched by Threads from the
GitHub Pages copy of this repo (PAGES_BASE). What has been posted is recorded
in published.json, so nothing is posted twice.

The access token comes from THREADS_ACCESS_TOKEN (GitHub secret) or, on the
Mac, from the Keychain item saved by tools/threads_token.py. It is never printed.
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from posts_md import read_day, scheduled_at, split_topic_tag  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
API = "https://graph.threads.com/v1.0"
TZ = ZoneInfo(os.environ.get("TZ_NAME", "America/New_York"))
PAGES = os.environ.get("PAGES_BASE", "https://clydemendes.github.io/threads-queue").rstrip("/")
STATE = ROOT / "published.json"
MAX_LATE = dt.timedelta(hours=6)      # a post more than 6 h late is skipped, not posted
KEYCHAIN = ("threads-autopost", "access_token")


class ApiError(Exception):
    pass


def load_token():
    tok = os.environ.get("THREADS_ACCESS_TOKEN", "").strip()
    if not tok and sys.platform == "darwin":
        r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN[0], "-a", KEYCHAIN[1], "-w"],
                           capture_output=True, text=True)
        tok = r.stdout.strip()
    return tok


TOKEN = None


def call(method, path, params=None):
    """Call the Threads API. Errors carry Meta's message, never the token."""
    params = dict(params or {})
    params["access_token"] = TOKEN
    body = urllib.parse.urlencode(params)
    if method == "GET":
        req = urllib.request.Request(f"{API}/{path}?{body}")
    else:
        req = urllib.request.Request(f"{API}/{path}", data=body.encode(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace").replace(TOKEN, "***")
        raise ApiError(f"{method} /{path} -> HTTP {e.code}: {msg}") from None


def me():
    return call("GET", "me", {"fields": "id,username"})


def media_url(post):
    path = f"days/{post['date']}/{post['media']}"
    return f"{PAGES}/{urllib.parse.quote(path)}"


def kind(post):
    m = post["media"].lower()
    if m.endswith((".mp4", ".mov")):
        return "VIDEO"
    if m.endswith((".png", ".jpg", ".jpeg")):
        return "IMAGE"
    return "TEXT"


def make_container(uid, post):
    text, tag = split_topic_tag(post["text"])
    k = kind(post)
    params = {"media_type": k, "text": text}
    if tag:
        params["topic_tag"] = tag
    if k == "IMAGE":
        params["image_url"] = media_url(post)
    elif k == "VIDEO":
        params["video_url"] = media_url(post)
    cid = call("POST", f"{uid}/threads", params)["id"]
    # Meta: wait about 30 s, and for video poll until FINISHED (at most ~5 min).
    started = time.time()
    while True:
        time.sleep(10)
        st = call("GET", cid, {"fields": "status,error_message"})
        status = st.get("status")
        if status == "FINISHED" and time.time() - started >= 30:
            return cid
        if status in ("ERROR", "EXPIRED"):
            raise ApiError(f"container {status}: {st.get('error_message', '')}")
        if time.time() - started > 330:
            raise ApiError(f"container still {status} after 5 minutes")


def key(post):
    return f"{post['date']}#{post['n']}"


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(state):
    STATE.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def day_dirs(dates):
    out = []
    for d in dates:
        p = ROOT / "days" / d
        if (p / "posts.md").exists():
            out.append(p)
    return out


def already_on_threads(uid, post):
    """Safety net against double posts: is this text among the latest posts?"""
    text, _ = split_topic_tag(post["text"])
    head = " ".join(text.split())[:120]
    recent = call("GET", f"{uid}/threads", {"fields": "id,text,permalink", "limit": "25"}).get("data", [])
    for r in recent:
        if " ".join((r.get("text") or "").split()).startswith(head):
            return r
    return None


def cmd_due():
    now = dt.datetime.now(TZ)
    dates = [(now - dt.timedelta(days=1)).date().isoformat(), now.date().isoformat()]
    state = load_state()
    due, upcoming = [], []
    for d in day_dirs(dates):
        for p in read_day(d):
            if key(p) in state:
                continue
            at = scheduled_at(p, TZ)
            (due if at <= now else upcoming).append((at, p))
    if not due:
        nxt = min(upcoming, key=lambda x: x[0]) if upcoming else None
        print("Nothing due." + (f" Next: #{nxt[1]['n']} at {nxt[0]:%a %I:%M %p}." if nxt else ""))
        return
    at, post = min(due, key=lambda x: x[0])
    if now - at > MAX_LATE:
        print(f"Skipping {key(post)}: {now - at} late (more than {MAX_LATE}).")
        state[key(post)] = {"skipped": True, "reason": "too late", "at": now.isoformat()}
        save_state(state)
        return
    uid = me()["id"]
    dup = already_on_threads(uid, post)
    if dup:
        print(f"{key(post)} is already on Threads ({dup.get('permalink')}); recording it, not posting again.")
        state[key(post)] = {"id": dup["id"], "permalink": dup.get("permalink"), "at": now.isoformat(), "found": True}
        save_state(state)
        return
    print(f"Posting {key(post)} ({post['name']}), scheduled {at:%I:%M %p}, {kind(post)}")
    publish(uid, post, state)


def publish(uid, post, state):
    cid = make_container(uid, post)
    pid = call("POST", f"{uid}/threads_publish", {"creation_id": cid})["id"]
    # record it straight away, so a later error can't cause a second post
    state[key(post)] = {"id": pid, "at": dt.datetime.now(TZ).isoformat()}
    save_state(state)
    link = call("GET", pid, {"fields": "permalink"}).get("permalink")
    state[key(post)]["permalink"] = link
    save_state(state)
    print(f"Posted: {link}")


def cmd_now(date, number):
    """Publish one chosen post immediately, whatever its scheduled time."""
    state = load_state()
    post = next((p for p in read_day(ROOT / "days" / date) if p["n"] == number), None)
    if post is None:
        sys.exit(f"No post #{number} in days/{date}/posts.md")
    if key(post) in state:
        print(f"{key(post)} is already recorded ({state[key(post)].get('permalink')}); not posting again.")
        return
    uid = me()["id"]
    dup = already_on_threads(uid, post)
    if dup:
        state[key(post)] = {"id": dup["id"], "permalink": dup.get("permalink"), "found": True,
                            "at": dt.datetime.now(TZ).isoformat()}
        save_state(state)
        print(f"{key(post)} is already on Threads ({dup.get('permalink')}); not posting again.")
        return
    print(f"Posting {key(post)} now ({post['name']}), {kind(post)}")
    publish(uid, post, state)


def head(url):
    req = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.headers.get("Content-Type", ""), int(r.headers.get("Content-Length", 0))
    except urllib.error.HTTPError as e:
        return e.code, "", 0


def cmd_check(date):
    acct = me()
    print(f"Token OK: posting as @{acct['username']} (id {acct['id']})")
    try:
        lim = call("GET", f"{acct['id']}/threads_publishing_limit", {"fields": "quota_usage,config"})
        print(f"Posts used in the last 24 h: {lim['data'][0].get('quota_usage')}")
    except ApiError as e:
        print(f"(could not read the publishing limit: {e})")
    posts = read_day(ROOT / "days" / date)
    ok = True
    for p in posts:
        text, tag = split_topic_tag(p["text"])
        line = f"#{p['n']:>2} {p['time']:>8}  {kind(p):5}  {len(text)} chars  tag={tag}"
        if p["media"]:
            code, ctype, size = head(media_url(p))
            good = code == 200 and ctype.split(";")[0] in ("video/mp4", "video/quicktime", "image/png", "image/jpeg")
            ok &= good
            line += f"  media {code} {ctype} {size // 1024} KB" + ("" if good else "  <-- PROBLEM")
        print(line)
    if not ok:
        sys.exit("Some media links don't work yet (GitHub Pages may still be deploying). Nothing was posted.")
    # Dry run: let Threads fetch one video and one image. Containers are never
    # published; unused ones expire by themselves after 24 hours.
    for k in ("VIDEO", "IMAGE"):
        sample = next((p for p in posts if kind(p) == k), None)
        if sample:
            make_container(acct["id"], sample)
            print(f"Dry run: Threads fetched and accepted {sample['media']} (not posted)")
    print("All good. Nothing was posted.")


def cmd_list(date):
    state = load_state()
    for p in read_day(ROOT / "days" / date):
        s = state.get(key(p))
        status = (s.get("permalink") or "posted") if s and not s.get("skipped") else ("skipped" if s else "waiting")
        print(f"#{p['n']:>2} {p['time']:>8}  {p['name'][:40]:40}  {status}")


def main():
    global TOKEN
    mode = sys.argv[1] if len(sys.argv) > 1 else "due"
    date = sys.argv[2] if len(sys.argv) > 2 else dt.datetime.now(TZ).date().isoformat()
    if mode == "list":
        return cmd_list(date)
    TOKEN = load_token()
    if not TOKEN:
        if mode == "due":   # scheduled runs stay quiet until the token is saved
            return print("No Threads access token saved yet; nothing posted.")
        sys.exit("No Threads access token found. Run: python3 tools/threads_token.py")
    try:
        if mode == "due":
            cmd_due()
        elif mode == "check":
            cmd_check(date)
        elif mode == "now":
            if len(sys.argv) < 4:
                sys.exit("usage: threads_publish.py now DATE NUMBER")
            cmd_now(date, int(sys.argv[3]))
        else:
            sys.exit(__doc__)
    except ApiError as e:
        sys.exit(f"Threads API error: {e}")


if __name__ == "__main__":
    main()
