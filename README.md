# Threads: daily "how I make my videos" posts

10 posts a day on Threads (@itsclydemendes), each one teaching one piece of how my
tech explainer videos are made. Every post has text plus a 5-second clip or an image.
Claude prepares tomorrow's posts, I review them, and GitHub posts them on schedule
through the official Threads API.

## The daily loop

1. **Each evening**, ask Claude: *"make tomorrow's Threads posts"*.
   Claude reads `content-log.md` (so no topic repeats), picks 10 new tips from the real
   video projects in `~/Movies/vox type how to filAI/Vox/`, and creates
   `days/<tomorrow's date>/` with `posts.md`, `media/` and `preview.html`.
2. **I review** `preview.html` and change anything that doesn't sound like me
   (edit `posts.md`, then ask Claude to rebuild the preview).
3. **Claude pushes the day to GitHub** once I say it's good. GitHub Pages hosts the media
   (Threads downloads it from there), and the "Threads autopost" workflow runs every
   10 minutes from 7 AM to 11 PM New York time and posts each post at (or a few minutes
   after) its time. My Mac can be off.
4. **I reply** to every comment in the first hour. Replies are what grows a Threads account.

## Commands

```
python3 tools/threads_publish.py list 2026-12-20     what is posted / still waiting
python3 tools/threads_publish.py check 2026-12-20    test the token + media without posting
gh workflow run threads.yml -f mode=now -f date=2026-12-20 -f number=1    publish one post right away
python3 tools/threads_token.py                       save a new token (hidden typing)
python3 tools/threads_token.py refresh               renew the token for 60 more days
```

On GitHub: Actions → Threads autopost → Run workflow (mode `check`, `due` or `list`).

**The token lasts 60 days.** Run `python3 tools/threads_token.py refresh` before the
date in `token-info.json` (any time after the first 24 hours).

To stop all posting: GitHub → Actions → Threads autopost → ⋯ → Disable workflow.

## Folder

```
days/<date>/            one folder per day: posts.md, media/, preview.html
published.json          what has been posted (written by the workflow), so nothing posts twice
content-log.md          every topic and clip already used
.github/workflows/      the schedule
tools/
  threads_publish.py    posts what is due through the Threads API
  threads_token.py      saves the access token in Keychain + GitHub secret
  posts_md.py           reads posts.md
  make_clip.sh          cut a 5 s clip from a finished video
  cards/                HTML templates for image cards + render.sh
  build_preview.py      build preview.html for a day
```

## Rules for the posts
- Under 500 characters, one idea per post, one topic tag (the last `#Tag` line becomes the Threads topic).
- Only real numbers and settings from my own projects. Nothing invented.
- No links in the post (a link costs reach; put it in a reply if needed).
- Mix of goals each day: replies (questions), reposts (saveable settings and lists), plus one "money" post.
- Clips: MP4, H.264, 30 fps, AAC 128 kbps, 1080×1920. Images: PNG 1080×1350.
