"""Read a day's posts.md into a list of posts.

Shared by build_preview.py and threads_publish.py, so posts.md stays the one
place where the posts live.
"""
import datetime as dt
import re
from pathlib import Path


def read_day(day_dir):
    """Return the posts in days/<date>/posts.md, in order.

    Each post: n, time ("8:00 AM"), name, goal, media ("media/01-....mp4" or ""),
    text, and date (the folder name, "2026-12-20").
    """
    day_dir = Path(day_dir)
    md = (day_dir / "posts.md").read_text()
    posts = []
    for sec in re.split(r"\n## ", md)[1:]:
        head = sec.splitlines()[0]
        m = re.match(r"(\d+)\s*·\s*([^·]+?)\s*·\s*(.+)", head)
        text = re.search(r"```text\n(.*?)```", sec, re.S)
        if not m or not text:
            continue
        media = re.search(r"\*\*Media:\*\*\s*`([^`]+)`", sec)
        goal = re.search(r"\*\*Goal:\*\*\s*([^·\n]+)", sec)
        posts.append({
            "date": day_dir.name,
            "n": int(m.group(1)),
            "time": m.group(2).strip(),
            "name": m.group(3).strip(),
            "goal": goal.group(1).strip() if goal else "",
            "media": media.group(1) if media else "",
            "text": text.group(1).rstrip("\n"),
        })
    return posts


def title_of(day_dir):
    return (Path(day_dir) / "posts.md").read_text().splitlines()[0].lstrip("# ").strip()


def scheduled_at(post, tz):
    """The post's date + time as an aware datetime in tz."""
    d = dt.date.fromisoformat(post["date"])
    t = dt.datetime.strptime(post["time"].replace(" ", " ").upper(), "%I:%M %p").time()
    return dt.datetime.combine(d, t, tzinfo=tz)


def split_topic_tag(text):
    """Threads takes one topic tag. If the post ends with a lone '#Tag' line,
    return (text without it, 'Tag'); otherwise (text, None)."""
    lines = text.rstrip().split("\n")
    m = re.fullmatch(r"#([A-Za-z0-9_]{1,50})", lines[-1].strip())
    if not m:
        return text.rstrip(), None
    return "\n".join(lines[:-1]).rstrip(), m.group(1)
