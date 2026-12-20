#!/usr/bin/env python3
"""Build preview.html for one day's Threads posts.

Reads days/<date>/posts.md and writes days/<date>/preview.html: every post with
its time, media (video or image) and a Copy button for the text.

usage: python3 tools/build_preview.py days/2026-12-20
"""
import html
import sys
from pathlib import Path

day = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from posts_md import read_day, title_of  # noqa: E402

title = title_of(day)
posts = read_day(day)

cards = []
for p in posts:
    src = html.escape(p["media"])
    if src.endswith((".mp4", ".mov")):
        media = f'<video src="{src}#t=0.1" controls muted loop playsinline preload="auto"></video>'
    elif src:
        media = f'<img src="{src}" alt="">'
    else:
        media = '<div class="none">text only</div>'
    n = len(p["text"])
    cards.append(f"""
<article>
  <div class="media">{media}</div>
  <div class="body">
    <div class="meta"><span class="time">{html.escape(p['time'])}</span> · #{p['n']} · {html.escape(p['name'])}</div>
    <div class="goal">goal: {html.escape(p['goal'])} · <span class="{'over' if n > 500 else 'ok'}">{n}/500</span> · file: <code>{src}</code></div>
    <pre>{html.escape(p['text'])}</pre>
    <button onclick="copyText(this)">Copy text</button>
  </div>
</article>""")

page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body {{ background:#07090d; color:#F3F7FD; font:16px/1.5 -apple-system, "SF Pro Display", sans-serif; margin:0; padding:32px 20px 80px; }}
h1 {{ font-size:26px; margin:0 auto 6px; max-width:980px; }}
.sub {{ color:#AEBCCF; max-width:980px; margin:0 auto 28px; }}
article {{ display:flex; gap:24px; max-width:980px; margin:0 auto 22px; background:#0f1520; border:1px solid #1f2a3a; border-radius:18px; padding:18px; }}
.media {{ flex:0 0 260px; }}
.media video, .media img {{ width:260px; border-radius:12px; display:block; background:#000; }}
.none {{ width:260px; height:120px; display:grid; place-items:center; color:#5E6B7E; border:1px dashed #2a3546; border-radius:12px; }}
.body {{ flex:1; min-width:0; }}
.meta {{ font-weight:700; font-size:18px; }} .time {{ color:#FFBD3F; }}
.goal {{ color:#AEBCCF; font-size:13px; margin-top:2px; }} .ok {{ color:#4ADE80; }} .over {{ color:#FF5449; font-weight:700; }}
code {{ color:#AEBCCF; }}
pre {{ white-space:pre-wrap; font:16px/1.5 -apple-system, sans-serif; background:#0a0e15; border-radius:12px; padding:14px 16px; margin:12px 0; }}
button {{ background:#FFBD3F; color:#111; border:0; border-radius:10px; padding:9px 16px; font-weight:700; cursor:pointer; }}
@media (max-width:700px) {{ article {{ flex-direction:column; }} .media, .media video, .media img {{ width:100%; flex-basis:auto; }} }}
</style></head><body>
<h1>{html.escape(title)}</h1>
<div class="sub">{len(posts)} posts · click a video to play it with sound · "Copy text" puts the post on your clipboard</div>
{''.join(cards)}
<script>
function copyText(b) {{
  navigator.clipboard.writeText(b.previousElementSibling.textContent).then(() => {{
    const t = b.textContent; b.textContent = 'Copied ✓'; setTimeout(() => b.textContent = t, 1200);
  }});
}}
</script></body></html>"""

out = day / "preview.html"
out.write_text(page)
print(f"wrote {out} ({len(posts)} posts)")
