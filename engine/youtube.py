"""Posts every published reel on YouTube Shorts too, and answers the people who comment the keyword there.

Off until three secrets exist: YT_CLIENT_ID, YT_CLIENT_SECRET and YT_REFRESH_TOKEN (see README).
A reel goes there only after ✅ on Telegram and after Instagram has published it.
"""
import datetime as dt
import os
import re
import tempfile

import requests

import caption
from common import CFG, clean, download_asset, env, git_push, save_state
from replies import asked

API = "https://www.googleapis.com"
FRESH = dt.timedelta(hours=36)  # older reels are not sent when this is switched on later
MAX_REPLIES = 20


def ready():
    return all(env(k, False) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"))


def token():
    r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={
        "client_id": env("YT_CLIENT_ID"), "client_secret": env("YT_CLIENT_SECRET"),
        "refresh_token": env("YT_REFRESH_TOKEN"), "grant_type": "refresh_token"})
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"YouTube sign-in refused: {data.get('error')} {data.get('error_description', '')}")
    os.environ["YT_ACCESS_TOKEN"] = data["access_token"]  # clean() hides it from now on
    return data["access_token"]


def api(method, url, access, **kw):
    headers = {"Authorization": f"Bearer {access}", **kw.pop("headers", {})}
    r = requests.request(method, url if url.startswith("http") else API + url, headers=headers, timeout=600, **kw)
    if r.status_code >= 300:
        try:
            why = r.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            why = "no reason given"
        raise RuntimeError(clean(f"YouTube error {r.status_code}: {why}"))
    return r


def description(text):
    """The Instagram caption, with a guide line that works on YouTube."""
    text = re.sub(rf"^.*{re.escape(caption.CTA)}.*$", f"Free 7-Day Reset Guide: {CFG['guide_page']}", text, flags=re.I | re.M)
    text = re.sub(r"^.*link in our bio.*\n?", "", text, flags=re.I | re.M)
    return re.sub(r"[<>]", "", text).strip()[:4900]


def upload(path, title, text, access):
    """Returns (video ID, who can see it)."""
    body = {"snippet": {"title": re.sub(r"[<>]", "", title)[:100], "description": description(text),
                        "tags": [t[1:] for t in re.findall(r"#\w+", text)], "categoryId": "26", "defaultLanguage": "en"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    size = str(os.path.getsize(path))
    start = api("POST", "/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", access, json=body,
                headers={"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": size})
    with open(path, "rb") as f:
        done = api("PUT", start.headers["Location"], access, data=f, headers={"Content-Type": "video/mp4", "Content-Length": size}).json()
    return done["id"], done.get("status", {}).get("privacyStatus", "unknown")


def due(state, now):
    for pid, p in state["posts"].items():
        if p.get("status") == "published" and not p.get("test") and p.get("asset") and "youtube" not in p \
                and now - dt.datetime.fromisoformat(p["published_at"]) <= FRESH:
            return pid
    return None


def post_next(state, now, say, access):
    for pid, p in state["posts"].items():
        if p.get("youtube") == "uploading":  # the last run stopped halfway: never risk a second copy
            p["youtube"] = "unclear"
            say(f"⚠️ I'm not sure #{pid} {p['title']} reached YouTube. Look in YouTube Studio; I won't send it twice.")
    pid = due(state, now)
    if not pid:
        return
    post = state["posts"][pid]
    with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
        download_asset(post["asset"], tmp.name)
        post["youtube"] = "uploading"
        save_state(state)
        git_push(["state"], f"pipeline: youtube {pid}")
        try:
            video, seen = upload(tmp.name, post["title"], post["caption"], access)
        except RuntimeError as e:  # refused, so there is no copy there
            box = state.setdefault("youtube", {})
            tries = box.setdefault("tries", {})
            tries[pid] = tries.get(pid, 0) + 1
            if tries[pid] < 3:
                del post["youtube"]
            else:
                post["youtube"] = "failed"
            say(f"⚠️ YouTube did not take #{pid} {post['title']} (attempt {tries[pid]} of 3).\n{clean(e)}")
            return
    post["youtube"] = f"https://youtube.com/shorts/{video}"
    note = "" if seen == "public" else f"\n⚠️ YouTube made it {seen}. Change it in YouTube Studio."
    say(f"▶️ On YouTube Shorts: #{pid} {post['title']}\n{post['youtube']}{note}")


def answer(state, access):
    """Reply once, with the guide link, to every new comment with the keyword."""
    box = state.setdefault("youtube", {})
    done = box.setdefault("answered", [])
    me = api("GET", "/youtube/v3/channels?part=id&mine=true", access).json().get("items", [])
    if not me:
        raise RuntimeError("this Google account has no YouTube channel")
    me, sent = me[0]["id"], 0
    threads = api("GET", "/youtube/v3/commentThreads", access, params={
        "part": "snippet", "allThreadsRelatedToChannelId": me, "order": "time", "maxResults": 100}).json().get("items", [])
    for t in threads:
        top = t["snippet"]["topLevelComment"]["snippet"]
        if t["id"] in done or top.get("authorChannelId", {}).get("value") == me or sent >= MAX_REPLIES \
                or not asked(re.sub(r"<[^>]+>", " ", top.get("textDisplay", ""))):
            continue
        done.append(t["id"])  # first: if the reply fails halfway, nobody gets two
        api("POST", "/youtube/v3/comments?part=snippet", access, json={"snippet": {
            "parentId": t["id"], "textOriginal": f"Here's the free 7-Day Reset Guide: {CFG['guide_page']} Start with day 1 and keep it small."}})
        sent += 1
    box["answered"] = done[-500:]
    print(f"youtube replies: {sent}")


def run(state, now, say):
    if not ready():
        return
    box = state.setdefault("youtube", {})
    try:
        access = token()
        post_next(state, now, say, access)
        if any(str(p.get("youtube", "")).startswith("http") for p in state["posts"].values()):
            answer(state, access)
        box.pop("problem", None)
    except (RuntimeError, requests.RequestException) as e:
        problem = clean(e)
        if box.get("problem") != problem:  # say it once, not at every run
            say(f"⚠️ YouTube: {problem}")
        box["problem"] = problem
        print("youtube failed, see Telegram")
