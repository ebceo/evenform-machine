"""Posts every published reel on the Facebook Page too, through Meta's official Reels Publishing API.

Off until two secrets exist: FB_PAGE_ID and FB_PAGE_TOKEN (see README).
A reel goes there only after ✅ on Telegram and after Instagram has published it.
"""
import datetime as dt
import os
import re
import tempfile

import requests

import caption
from common import CFG, clean, download_asset, env, git_push, save_state

FRESH = dt.timedelta(hours=36)  # older reels are not sent when this is switched on later


def ready():
    return all(env(k, False) for k in ("FB_PAGE_ID", "FB_PAGE_TOKEN"))


def answer(r):
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code >= 300 or "error" in data or data.get("success") is False:
        e = data.get("error")
        why = e.get("error_user_msg") or e.get("message") if isinstance(e, dict) else "no reason given"
        raise RuntimeError(clean(f"Facebook error {r.status_code}: {why}"))
    return data


def reels(**params):
    url = f"https://graph.facebook.com/{CFG['graph_version']}/{env('FB_PAGE_ID')}/video_reels"
    return answer(requests.post(url, timeout=90, data={**params, "access_token": env("FB_PAGE_TOKEN")}))


def description(text):
    """The Instagram caption. Nobody answers the keyword on Facebook, so the guide line becomes a link."""
    text = re.sub(rf"^.*{re.escape(caption.CTA)}.*$", f"Free 7-Day Reset Guide: {CFG['guide_page']}", text, flags=re.I | re.M)
    return re.sub(r"^.*link in our bio.*\n?", "", text, flags=re.I | re.M).strip()


def upload(path):
    """Uploads the video. Nothing is visible yet. Returns the video ID."""
    box = reels(upload_phase="start")
    with open(path, "rb") as f:
        answer(requests.post(box["upload_url"], data=f, timeout=600, headers={
            "Authorization": f"OAuth {env('FB_PAGE_TOKEN')}", "offset": "0", "file_size": str(os.path.getsize(path))}))
    return box["video_id"]


def publish(video, title, text):
    label = {"is_ai_generated": "true"} if CFG.get("ai_label") else {}
    reels(upload_phase="finish", video_id=video, video_state="PUBLISHED", title=title[:255], description=description(text), **label)


def due(state, now):
    for pid, p in state["posts"].items():
        if p.get("status") == "published" and not p.get("test") and p.get("asset") and "facebook" not in p \
                and now - dt.datetime.fromisoformat(p["published_at"]) <= FRESH:
            return pid
    return None


def post_next(state, now, say):
    for pid, p in state["posts"].items():
        if p.get("facebook") == "uploading":  # the last run stopped halfway: never risk a second copy
            p["facebook"] = "unclear"
            say(f"⚠️ I'm not sure #{pid} {p['title']} reached Facebook. Look at the Page; I won't send it twice.")
    pid = due(state, now)
    if not pid:
        return
    post = state["posts"][pid]
    with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
        download_asset(post["asset"], tmp.name)
        post["facebook"] = "uploading"
        save_state(state)
        git_push(["state"], f"pipeline: facebook {pid}")
        try:
            video = upload(tmp.name)
            publish(video, post["title"], post["caption"])
        except RuntimeError as e:  # refused, so there is no copy there
            tries = state.setdefault("facebook", {}).setdefault("tries", {})
            tries[pid] = tries.get(pid, 0) + 1
            if tries[pid] < 3:
                del post["facebook"]
            else:
                post["facebook"] = "failed"
            say(f"⚠️ Facebook did not take #{pid} {post['title']} (attempt {tries[pid]} of 3).\n{clean(e)}")
            return
    post["facebook"] = f"https://www.facebook.com/reel/{video}"
    say(f"📘 Sent to Facebook Reels: #{pid} {post['title']}\n{post['facebook']}\nIt can take a few minutes to appear.")


def run(state, now, say):
    if not ready():
        return
    box = state.setdefault("facebook", {})
    try:
        post_next(state, now, say)
        box.pop("problem", None)
    except (RuntimeError, requests.RequestException) as e:
        problem = clean(e)
        if box.get("problem") != problem:  # say it once, not at every run
            say(f"⚠️ Facebook: {problem}")
        box["problem"] = problem
        print("facebook failed, see Telegram")
