"""YouTube and Facebook numbers for Telegram, sent after the Instagram ones (engine/stats.py).

Each channel appears only when its secrets exist. This repo is public: the numbers go only to Telegram.
"""
import datetime as dt

import requests

import facebook
import youtube
from common import CFG, clean, env

SHOW = 3  # reels in each list
READ = {"youtube": 50, "facebook": 8}  # newest reels to read; Facebook needs several calls for each
FB_METRICS = {"views": "fb_reels_total_plays"}  # Meta removed post_impressions_unique in 2025


def latest(state, channel):
    """[(id, post)] of the newest reels that are on this channel."""
    posts = [(i, p) for i, p in state["posts"].items() if str(p.get(channel, "")).startswith("http") and p.get("published_at")]
    return sorted(posts, key=lambda x: x[1]["published_at"], reverse=True)[:READ[channel]]


def media_id(post, channel):
    return post[channel].rstrip("/").rsplit("/", 1)[-1]


def count(n, one, many):
    return f"{n:,} {one if n == 1 else many}"


def reel_lines(pid, post, now, n):
    hours = int((now - dt.datetime.fromisoformat(post["published_at"])).total_seconds() // 3600)
    age = f"{hours} h" if hours < 48 else f"{hours // 24} days"
    parts = [text for key, text in (("views", "👁 {:,} views"), ("likes", "❤️ {:,}"),
                                    ("comments", "💬 {:,}")) if n.get(key) is not None for text in [text.format(n[key])]]
    return ["", f"🎬 #{pid} {post['title']} · {age}", " · ".join(parts) or "no numbers yet"]


def report(posts, found, now):
    """The total, the most viewed and the newest reels. `found`: {reel id: numbers}."""
    seen = [(i, p) for i, p in posts if found[i].get("views") is not None]
    lines = []
    top = [x for x in sorted(seen, key=lambda x: found[x[0]]["views"], reverse=True) if found[x[0]]["views"]][:SHOW]
    if seen:
        lines.append(f"Last {len(seen)} reels: {sum(found[i]['views'] for i, _ in seen):,} views")
    if len(posts) > SHOW and top:
        lines += ["", "🏆 Most viewed"]
        for i, p in top:
            lines += reel_lines(i, p, now, found[i])[1:]
        lines += ["", "🆕 Newest"]
    for n, (i, p) in enumerate(posts[:SHOW]):
        lines += reel_lines(i, p, now, found[i])[0 if n or not (len(posts) > SHOW and top) else 1:]
    return lines


# ---------------------------------------------------------------- YouTube
def youtube_lines(state, now):
    access = youtube.token()
    mine = youtube.api("GET", "/youtube/v3/channels", access, params={"part": "statistics", "mine": "true"}).json().get("items", [])
    if not mine:
        raise RuntimeError("this Google account has no YouTube channel")
    total = mine[0]["statistics"]
    head = [count(int(total[k]), one, many) for k, one, many in (("subscriberCount", "subscriber", "subscribers"),
                                                                ("viewCount", "view in all", "views in all")) if k in total]
    lines = ["▶️ YouTube Shorts", " · ".join(head)]
    posts = latest(state, "youtube")
    if posts:
        ids = ",".join(media_id(p, "youtube") for _, p in posts)
        items = youtube.api("GET", "/youtube/v3/videos", access, params={"part": "statistics", "id": ids}).json().get("items", [])
        found = {v["id"]: v["statistics"] for v in items}
        fields = (("views", "viewCount"), ("likes", "likeCount"), ("comments", "commentCount"))
        numbers = {i: {k: int(s[f]) for k, f in fields if f in s} for i, p in posts for s in [found.get(media_id(p, "youtube"), {})]}
        lines += report(posts, numbers, now)
    return lines


# ---------------------------------------------------------------- Facebook
def graph(path, **params):
    url = f"https://graph.facebook.com/{CFG['graph_version']}/{path}"
    return facebook.answer(requests.get(url, timeout=60, params={**params, "access_token": env("FB_PAGE_TOKEN")}))


def facebook_reel(video, problems):
    """{name: number}. What Facebook refuses is left out, never shown as 0."""
    out = {}
    for key, metric in FB_METRICS.items():
        try:
            for d in graph(f"{video}/video_insights", metric=metric).get("data", []):
                n = (d.get("values") or [{}])[-1].get("value")
                if isinstance(n, int):
                    out[key] = n
        except RuntimeError as e:
            problems.append(clean(e))
    for key in ("likes", "comments"):
        try:
            n = graph(f"{video}/{key}", summary="true", limit=0).get("summary", {}).get("total_count")
        except RuntimeError as e:
            problems.append(clean(e))
            continue
        if n is not None:
            out[key] = n
    return out


def facebook_lines(state, now):
    problems = []
    n = graph(env("FB_PAGE_ID"), fields="followers_count").get("followers_count")
    lines = ["📘 Facebook Reels"] + ([count(n, "follower", "followers")] if n is not None else [])
    posts = latest(state, "facebook")
    lines += report(posts, {i: facebook_reel(media_id(p, "facebook"), problems) for i, p in posts}, now)
    if problems:
        lines += ["", "⚠️ Facebook did not give everything:", *list(dict.fromkeys(problems))[:2]]
    return lines


def send(state, now, say, wanted):
    """One message per wanted channel. A problem on one never hides the other."""
    for name, ready, lines in (("YouTube", youtube.ready, youtube_lines), ("Facebook", facebook.ready, facebook_lines)):
        if name.lower() not in wanted:
            continue
        if not ready():
            if len(wanted) == 1:  # asked for by name
                say(f"{name} is not connected: its secrets are missing on GitHub.")
            continue
        try:
            say("\n".join(lines(state, now)))
        except Exception as e:
            say(f"⚠️ I couldn't read the {name} numbers.\n{clean(e)}")
            print(f"{name} stats failed, see Telegram")
