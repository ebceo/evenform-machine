"""After a reel is on Instagram, sends its TikTok text on Telegram, as a reply to the video, to post it by hand.

TikTok lets a new, unaudited app post only privately, so nothing is posted there automatically.
On while `tiktok_by_hand` in config.json is true.
"""
import datetime as dt
import re

import caption
from common import CFG

FRESH = dt.timedelta(hours=36)


def text_for(text):
    """The Instagram caption without the keyword: nobody answers it on TikTok."""
    text = re.sub(rf"^.*{re.escape(caption.CTA)}.*$", "Free 7-Day Reset Guide on our Instagram: @even.form", text, flags=re.I | re.M)
    return re.sub(r"^.*link in our bio.*\n?", "", text, flags=re.I | re.M).strip()


def run(state, now, say):
    if not CFG.get("tiktok_by_hand"):
        return
    for pid, p in state["posts"].items():
        if p.get("status") != "published" or p.get("test") or "tiktok" in p or not p.get("message_id") \
                or now - dt.datetime.fromisoformat(p["published_at"]) > FRESH:
            continue
        say(f"🎵 TikTok: save this video, post it and switch on the AI-generated label. The text is in the next message.\n#{pid} {p['title']}",
            reply_to_message_id=p["message_id"], allow_sending_without_reply=True)
        p["tiktok"] = "sent"
        say(text_for(p["caption"]))
