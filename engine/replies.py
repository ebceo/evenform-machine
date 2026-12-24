"""Send the free guide by private message to people who comment the keyword (config: guide_keyword, guide_url).

Instagram allows one private reply per comment, up to 7 days after it. This repo is public, so people are
remembered only as keyed hashes, and no name or comment text is printed or saved.
"""
import datetime as dt
import hashlib
import hmac
import json
import re

import requests

import instagram
from common import CFG, clean, env

MAX_AGE = dt.timedelta(days=6, hours=20)
MAX_PER_RUN = 40
BUSY = {1, 2, 4, 17, 32, 368, 613}  # limits and hiccups: stop now, try again at the next run
SETUP = {3, 10, 190, 200}  # a missing permission or a dead token: nobody's message would go out


def mark(value):
    return hmac.new(env("HANDOFF_KEY").encode(), str(value).encode(), hashlib.sha256).hexdigest()[:20]


def asked(text):
    return bool(re.search(rf"(?<!\w){re.escape(CFG['guide_keyword'])}(?!\w)", text or "", flags=re.I))


def message():
    return (f"Hey! Here's your free 7-Day Reset Guide:\n{CFG['guide_url']}\n\n"
            "Start with day 1 and keep it small.")


def comments(media):
    after = {}
    for _ in range(10):
        page = instagram.api("GET", f"{media}/comments", fields="id,text,timestamp,username,from", limit=50, **after)
        yield from page.get("data", [])
        cursor = page.get("paging", {}).get("cursors", {}).get("after")
        if not cursor or not page["paging"].get("next"):
            return
        after = {"after": cursor}


def waiting(now, done):
    """(comment ID, person hash) of everyone who asked and has not been answered, one per person."""
    me = instagram.api("GET", instagram.user_id(), fields="username").get("username")
    seen = set()
    for post in instagram.api("GET", f"{instagram.user_id()}/media", fields="id,comments_count", limit=25).get("data", []):
        if not post.get("comments_count"):
            continue
        for c in comments(post["id"]):
            name = c.get("username") or (c.get("from") or {}).get("username")
            person = (c.get("from") or {}).get("id") or name
            if not person or name == me or not asked(c.get("text")):
                continue
            if now - dt.datetime.strptime(c["timestamp"], "%Y-%m-%dT%H:%M:%S%z") > MAX_AGE:
                continue
            key = mark(person)
            if key not in done and key not in seen:
                seen.add(key)
                yield c["id"], key


def send_guides(state, now, say):
    if not CFG.get("guide_url"):
        return
    box = state.setdefault("guides", {"sent": [], "tries": {}})
    sent = 0
    problem = None
    for comment, key in waiting(now, set(box["sent"])):
        if sent >= MAX_PER_RUN:
            break
        try:
            instagram.api("POST", f"{instagram.user_id()}/messages", recipient=json.dumps({"comment_id": comment}),
                          message=json.dumps({"text": message()}))
        except requests.RequestException as e:
            print(f"guide not sent, trying later: {clean(e)}")
            break
        except RuntimeError as e:
            code = re.search(r"Instagram error (\d+)", str(e))
            code = int(code.group(1)) if code else 1
            print(f"guide not sent: {clean(e)}")
            if code in BUSY:
                break
            problem = clean(e)
            if code in SETUP:
                break
            box["tries"][key] = box["tries"].get(key, 0) + 1
            if box["tries"][key] >= 3:  # for example: this person does not accept messages
                del box["tries"][key]
                box["sent"].append(key)
            continue
        box["tries"].pop(key, None)
        box["sent"].append(key)
        sent += 1
    box["sent"] = box["sent"][-5000:]
    if sent:
        box.pop("problem", None)
        say(f"📩 Sent the guide to {sent} {'person' if sent == 1 else 'people'} who commented {CFG['guide_keyword']}.")
    if problem and box.get("problem") != problem:  # say it once, not every 15 minutes
        box["problem"] = problem
        say(f"⚠️ Somebody commented {CFG['guide_keyword']}, but Instagram refused the message with the guide.\n{problem}")
    print(f"guides sent: {sent}")


def thank_commenters(state, now, say):
    """Only when the owner asked (state["thank"]): like recent comments, and offer the guide to who has not had it."""
    if not state.get("thank"):
        return
    state.pop("thank")  # once, whatever happens: nobody gets a second message because of a retry
    box = state.setdefault("guides", {"sent": [], "tries": {}})
    me = instagram.user_id()
    mine = instagram.api("GET", me, fields="username").get("username")
    count = {"found": 0, "liked": 0, "sent": 0}
    problems = {}
    for post in instagram.api("GET", f"{me}/media", fields="id,comments_count", limit=25).get("data", []):
        for c in comments(post["id"]) if post.get("comments_count") else ():
            name = c.get("username") or (c.get("from") or {}).get("username")
            person = (c.get("from") or {}).get("id") or name
            if not person or name == mine or now - dt.datetime.strptime(c["timestamp"], "%Y-%m-%dT%H:%M:%S%z") > MAX_AGE:
                continue
            count["found"] += 1
            if "like" not in problems:
                try:
                    instagram.api("POST", f"{me}/likes", comment_id=c["id"])
                    count["liked"] += 1
                except (RuntimeError, requests.RequestException) as e:
                    problems["like"] = clean(e)
            key = mark(person)
            if key in box["sent"] or asked(c.get("text")) or "guide" in problems:  # Beacons answers the keyword
                continue
            try:
                instagram.api("POST", f"{me}/messages", recipient=json.dumps({"comment_id": c["id"]}), message=json.dumps(
                    {"text": f"Hey, thanks for your comment! Here's our free 7-Day Reset Guide, if you'd like it:\n{CFG['guide_page']}"}))
                box["sent"].append(key)
                count["sent"] += 1
            except (RuntimeError, requests.RequestException) as e:
                problems["guide"] = clean(e)
    lines = [f"💬 {count['found']} recent comments: {count['liked']} liked, guide sent to {count['sent']}."]
    lines += [f"⚠️ Instagram refused the {k}: {v}" for k, v in problems.items()]
    say("\n".join(lines))
    print("\n".join(lines))
