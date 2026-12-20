"""Finished videos made elsewhere (vidIQ, CapCut, ...) go straight to Telegram for ✅/❌.

How to use it: send the bot a message with the video link (.mp4) and, below it, the caption.
Or send the video file itself (max 20 MB, Telegram's limit for bots) with the caption.
At the next sync the bot sends the video back with the Approve / Discard buttons.
After ✅ it is published like any other post.
"""
import datetime as dt
import json
import os
import re
import subprocess

import requests

from common import MEDIA_DIR, QUEUE_DIR, env, queue_ids, tg, tg_send

URL_RE = re.compile(r"https?://\S+?\.mp4(?:\?\S*)?", re.I)

DEFAULT_CAPTION = ("Comment RESET for the free 7-Day Reset Guide.\n\n"
                   "#selfimprovement #productivity #healthyhabits #discipline")


def find_video_url(text):
    m = URL_RE.search(text or "")
    return m.group(0) if m else None


def _next_id():
    nums = [int(i[1:]) for i in queue_ids() if i.startswith("v") and i[1:].isdigit()]
    return f"v{(max(nums) + 1) if nums else 1:03d}"


def _download(url, path):
    with requests.get(url, stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)


def _telegram_file_url(file_id):
    info = tg("getFile", file_id=file_id)
    return f"https://api.telegram.org/file/bot{env('TELEGRAM_BOT_TOKEN')}/{info['file_path']}"


def _cover(video, cover):
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", video,
                        "-frames:v", "1", "-q:v", "2", cover], check=True, timeout=60)
    except Exception as e:
        print(f"cover skipped: {e}")


def ingest(state, msg):
    """Turn a Telegram message with a video (link or file) into a post waiting for approval.
    Returns True if the message held a video."""
    text = (msg.get("text") or msg.get("caption") or "").strip()
    url = find_video_url(text)
    file_obj = msg.get("video") or (msg.get("document") if (msg.get("document") or {}).get(
        "mime_type", "").startswith("video/") else None)
    if not url and not file_obj:
        return False

    pid = _next_id()
    folder = os.path.join(MEDIA_DIR, pid)
    os.makedirs(folder, exist_ok=True)
    video = os.path.join(folder, "reel.mp4")
    try:
        if file_obj:
            if file_obj.get("file_size", 0) > 20 * 1024 * 1024:
                raise RuntimeError("il file supera 20 MB: mandami il link .mp4 invece del file")
            _download(_telegram_file_url(file_obj["file_id"]), video)
        else:
            _download(url, video)
    except Exception as e:
        tg_send(state, f"⚠️ Non riesco a scaricare il video: {str(e)[:200]}")
        return True
    _cover(video, os.path.join(folder, "cover.jpg"))

    caption = URL_RE.sub("", text).strip() if url else text
    default_used = not caption
    post = {"id": pid, "type": "reel", "format": "ready", "pillar": "manual",
            "source": url or "telegram-file", "caption": caption or DEFAULT_CAPTION,
            "hook": (caption or "").split("\n")[0][:120]}
    with open(os.path.join(QUEUE_DIR, f"{pid}.json"), "w", encoding="utf-8") as f:
        json.dump(post, f, indent=2, ensure_ascii=False)

    from prepare import send_for_review  # here, not at the top: prepare imports sync
    send_for_review(state, post, [video], {"overall": None})
    state["posts"][pid] = {"status": "pending", "type": "reel", "score": None,
                           "sent_at": dt.datetime.utcnow().isoformat()}
    if default_used:
        tg_send(state, f"ℹ️ {pid}: nessuna caption nel messaggio, ho messo quella standard con RESET.")
    return True
