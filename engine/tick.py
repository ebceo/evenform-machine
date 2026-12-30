"""One pass of the pipeline, run by GitHub Actions:

1. read the Telegram buttons and replies
2. send newly submitted reels for approval
3. after 18:30 Rome time, publish the oldest approved reel (one a day)
4. send the free guide to people who commented the keyword
5. send the Instagram numbers: every morning, on Mondays for the week, and on /stats
6. post published reels on YouTube Shorts, judge reels after three days, and look at other pages every day, and check that everything ran

Everything is driven by state/pipeline.json, so running it twice is safe.
"""
import datetime as dt
import json
import re
import sys
import tempfile

import requests

import facebook
import handoff
import health
import instagram
import learn
import queue_next
import replies
import research
import stats
import tiktok
import youtube
from caption import problems
from common import (CFG, POSTED, asset_exists, clean, download_asset, env, git_push, load_inbox, load_state, now,
                    save_state)

GRACE_MIN = 45  # a press just before 18:30 may only be read a little after it
MIN_GAP = dt.timedelta(hours=1)  # two reels are never closer than this


# ---------------------------------------------------------------- telegram
def tg(method, files=None, **params):
    url = f"https://api.telegram.org/bot{env('TELEGRAM_BOT_TOKEN')}/{method}"
    r = requests.post(url, data=params, files=files, timeout=180) if files else \
        requests.post(url, json=params, timeout=60)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram {method}: {clean(data.get('description'))}")
    return data["result"]


def say(text, **kw):
    return tg("sendMessage", chat_id=env("TELEGRAM_CHAT_ID"), text=text[:4096], **kw)


def keyboard(pid, rev, approved=False):
    first = "✅ Approved" if approved else "✅ Publish"
    return {"inline_keyboard": [[{"text": first, "callback_data": f"publish:{pid}:{rev}"}],
                                [{"text": "🔁 Redo", "callback_data": f"redo:{pid}:{rev}"},
                                 {"text": "✏️ Edit caption", "callback_data": f"edit:{pid}:{rev}"}]]}


def label(pid, post):
    return f"#{pid} {post['title']}"


def video_caption(post):
    """Telegram allows 1,024 characters under a video."""
    text = ("🧪 TRIAL REEL: only non-followers will see it\n\n" if post.get("trial") else "") + post["caption"]
    return text if len(text) <= 1024 else text[:950] + "\n\n[… full caption in the next message]"


# ---------------------------------------------------------------- 1. approvals
def on_button(state, cq):
    action, pid, rev = (cq.get("data", "") + "::").split(":")[:3]
    post = state["posts"].get(pid)
    note = ""
    if not post or str(post["rev"]) != rev:
        note = "This button belongs to an older version."
    elif post["status"] in ("published", "publishing"):
        note = "This reel is already published."
    elif action == "publish":
        if post["status"] == "approved":
            note = "Already approved."
        elif post["status"] == "redo":
            note = "A new version is on its way. Approve that one."
        else:
            post.update(status="approved", approved_at=now().isoformat(), fails=0)
            note = f"✅ {label(pid, post)}: approved {when_text(plan(state, now())[pid], now())}."
            if post.get("test") or not CFG["publish_enabled"]:
                note += "\nDRY RUN: nothing will be posted on Instagram."
    elif action == "redo":
        post.update(status="redo", redo_note="")
        state["awaiting"] = {"kind": "redo", "id": pid}
        note = (f"🔁 {label(pid, post)}: will be made again.\nWant something changed? Reply with one message "
                "(for example: \"darker room, slower voice\"). Otherwise do nothing.")
        if post.get("test"):
            note += "\nThis is the test clip, so no new version will come."
    elif action == "edit":
        state["awaiting"] = {"kind": "caption", "id": pid}
        note = f"✏️ {label(pid, post)}: reply with the full new caption."
    try:
        tg("answerCallbackQuery", callback_query_id=cq["id"])
    except RuntimeError:
        pass  # Telegram only accepts this for a few minutes after the press
    if action == "publish" and post and post["status"] == "approved":
        refresh_message(pid, post)
    if note:
        extra = {"reply_markup": {"force_reply": True}} if action in ("edit", "redo") and post else {}
        sent = say(note, **extra)
        if extra and state.get("awaiting"):
            state["awaiting"]["prompt"] = sent["message_id"]


def refresh_message(pid, post):
    try:
        tg("editMessageCaption", chat_id=env("TELEGRAM_CHAT_ID"), message_id=post["message_id"],
           caption=video_caption(post), reply_markup=keyboard(pid, post["rev"], post["status"] == "approved"))
    except RuntimeError as e:
        print(f"message not refreshed: {e}")  # for example: nothing changed


NEW_HELP = ("Send the title on the first line and the script below it, one line per shot. For example:\n\n"
            "/new 5 rules for better sleep\nGo to bed at the same time.\nKeep the room dark.\n\n"
            "To choose the look, start the script with a line like: Style: graph")


def add_script(state, text):
    title, _, script = text.strip().partition("\n")
    idea, problem = queue_next.add(title, script, {*load_inbox(), *state["posts"]})
    if problem:
        say(f"⚠️ Script not added: {problem}.\n\n{NEW_HELP}")
        return
    say(f"📝 {label(idea['id'], idea)}: script saved, {len([x for x in idea['script'].splitlines() if x.strip()])} lines. "
        f"Style: {idea['style'] or 'I choose the one that fits'}. "
        "It's in the queue for the morning run, which makes one new reel a day.")


def queue_lines(state):
    done = {*load_inbox(), *state["posts"]}
    return [f"{label(i['id'], i)}: script ready" for i in queue_next.ideas() if queue_next.ready(i) and i["id"] not in done]


def on_text(state, msg):
    text = (msg.get("text") or "").strip()
    if not text:
        return
    new = re.match(r"/new(?:@\w+)?(?=\s|$)", text, flags=re.I)
    if new:
        state.pop("awaiting", None)
        if text[new.end():].strip():
            add_script(state, text[new.end():])
        else:
            sent = say(NEW_HELP.replace("/new ", ""), reply_markup={"force_reply": True})
            state["awaiting"] = {"kind": "new", "prompt": sent["message_id"]}
        return
    want = re.match(r"/stats(?:_([a-z]+))?(?:@\w+)?(?:\s+(\S+))?\s*$", text, flags=re.I)
    if want:
        name = (want[1] or want[2] or "all").lower()
        if name not in stats.CHANNELS:
            say("Send /stats for everything, or one channel: /stats_instagram, /stats_facebook, /stats_youtube")
            return
        box = state.setdefault("stats", {})  # answered at the end of this run, after publishing
        box["asked"] = sorted({*box.get("asked", []), *stats.CHANNELS[name]})
        return
    if re.match(r"/research(?:@\w+)?(?=\s|$)", text, flags=re.I):
        state.setdefault("research", {})["asked"] = True
        say("🔎 I'm looking at the other pages. The list comes in a moment.")
        return
    if text.startswith("/"):
        times = plan(state, now())
        lines = [f"{label(i, p)}: {p['status']}" + (f" {when_text(times[i], now())}" if i in times else "")
                 for i, p in state["posts"].items() if p["status"] != "published"]
        lines += queue_lines(state)
        mode = "ON" if CFG["publish_enabled"] else "OFF (dry run)"
        say(f"Instagram publishing: {mode}\n" + ("\n".join(lines) or "No reels waiting.") + "\n\nTo add a script, send /new\nFor your numbers, send /stats (or /stats_instagram, /stats_facebook, /stats_youtube)\nFor reels that work on other pages, send /research")
        return
    waiting = state.get("awaiting") or {}
    reply_to = (msg.get("reply_to_message") or {}).get("message_id")
    # a direct reply to a video means "new caption for this one", unless it is clearly just a comment or question
    pid = next((i for i, p in state["posts"].items() if reply_to and p.get("message_id") == reply_to), None)
    asked = waiting.get("kind") == "caption" and waiting.get("id") == pid
    if pid and not asked and "#" not in text:
        post = state["posts"][pid]
        say(f"{label(pid, post)} is {post['status']}. I did not change its caption, because your reply has no hashtags. "
            "To change it, press ✏️ Edit caption, or reply to the video with the full caption.")
        return
    kind = "caption" if pid else waiting.get("kind")
    if kind == "new":
        state.pop("awaiting", None)
        add_script(state, text)
        return
    pid = pid or waiting.get("id")
    post = state["posts"].get(pid)
    if not post or not kind:
        say("To change a caption, press ✏️ Edit caption, or reply to the video with the new text.")
        return
    state.pop("awaiting", None)
    if kind == "redo":
        if post["status"] == "redo":
            post["redo_note"] = text[:1000]
            say(f"📝 Noted for the new version of {label(pid, post)}.")
        return
    if post["status"] in ("published", "publishing"):
        say(f"{label(pid, post)} is already published, so its caption can't be changed from here.")
        return
    if len(text) > 2200:
        say("That caption is over Instagram's 2,200 characters. Send a shorter one.")
        state["awaiting"] = {"kind": "caption", "id": pid}
        return
    post["caption"] = text
    refresh_message(pid, post)
    warn = problems(text)
    say(f"✏️ Caption of {label(pid, post)} saved."
        + (" It is still approved." if post["status"] == "approved" else " Press ✅ Publish on the video to approve it.")
        + (("\n⚠️ Against your rules: " + "; ".join(warn)) if warn else ""))


def poll(state):
    chat = env("TELEGRAM_CHAT_ID", False)
    updates = tg("getUpdates", offset=state["tg_offset"], timeout=0, allowed_updates=["message", "callback_query"])
    for upd in updates:
        state["tg_offset"] = upd["update_id"] + 1
        cq, msg = upd.get("callback_query"), upd.get("message")
        origin = str(((cq or {}).get("message") or msg or {}).get("chat", {}).get("id", ""))
        if not chat:
            # first setup: tell the sender their own chat ID, privately, never in the public log
            if msg and msg["chat"].get("type") == "private":
                tg("sendMessage", chat_id=origin, text=f"Your chat ID is {origin}\nSave it on GitHub as the "
                                                       "secret TELEGRAM_CHAT_ID.")
            continue
        if origin != chat:
            continue  # somebody else found the bot
        if cq:
            on_button(state, cq)
        elif msg:
            on_text(state, msg)


# ---------------------------------------------------------------- 2. new reels
def send_new(state):
    for pid, sub in load_inbox().items():
        try:
            send_one(state, pid, sub)
        except Exception as e:  # one broken video must not stop the others, or publishing
            key = f"{pid}:{sub['rev']}"
            print(f"{key} not sent: {clean(e)}")
            if state.get("send_error") != key:
                state["send_error"] = key
                say(f"⚠️ I couldn't send #{pid} {sub['title']} for approval. I'll keep trying.\n{clean(e)}")


def send_one(state, pid, sub):
    post = state["posts"].get(pid)
    rehearsed = post and post["status"] == "rehearsed" and CFG["publish_enabled"] and not post.get("test")
    if post and post["rev"] >= sub["rev"] and not rehearsed:
        return
    if sub.get("handoff") and not asset_exists(sub["asset"]):
        handoff.store(sub)
    # a rehearsed reel needs a fresh approval once publishing is real; keep its edited caption
    new = {k: sub[k] for k in ("rev", "title", "caption", "asset")}
    if sub.get("cover") is not None:
        new["cover"] = sub["cover"]
    if sub.get("trial"):
        new["trial"] = True
    if rehearsed:
        new["caption"] = post["caption"]
    new.update(status="pending", test=sub.get("test", False), sent_at=now().isoformat())
    with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
        download_asset(new["asset"], tmp.name)
        with open(tmp.name, "rb") as f:
            sent = tg("sendVideo", files={"video": (new["asset"], f, "video/mp4")},
                      chat_id=env("TELEGRAM_CHAT_ID"), caption=video_caption(new), width=1080, height=1920,
                      supports_streaming="true", reply_markup=json.dumps(keyboard(pid, new["rev"])))
    new["message_id"] = sent["message_id"]
    if len(new["caption"]) > 1024:
        say(new["caption"])
    state["posts"][pid] = new
    save_state(state)


# ---------------------------------------------------------------- 3. publish
def slots(day):
    """The posting times of the day `day` falls on."""
    return [day.replace(hour=int(t[:2]), minute=int(t[3:]), second=0, microsecond=0) for t in sorted(CFG["post_times"])]


def waiting(state):
    """Approved reels that are not out yet, oldest approval first."""
    return [i for _, i in sorted((p["approved_at"], i) for i, p in state["posts"].items() if p["status"] in ("approved", "publishing"))]


def published_times(state):
    return [dt.datetime.fromisoformat(p["published_at"]) for p in state["posts"].values() if p.get("published_at")]


def next_due(state, when):
    """The reel to post now. Each posting time takes one reel: the oldest approved one.
    A late start still posts, until the next posting time. An approval after the time waits for the next one."""
    passed = [s for s in slots(when) if s <= when]
    if not passed or any(t >= passed[-1] or when - t < MIN_GAP for t in published_times(state)):
        return None
    limit = passed[-1] + dt.timedelta(minutes=GRACE_MIN)
    ready = [i for i in waiting(state) if dt.datetime.fromisoformat(state["posts"][i]["approved_at"]) <= limit]
    return ready[0] if ready else None


def plan(state, when):
    """{id: posting time} for every approved reel, as things stand at `when`."""
    out, queue = {}, waiting(state)
    now_due = next_due(state, when)
    if now_due:
        out[now_due] = when
        queue.remove(now_due)
    free = [s for d in range(len(queue) + 1) for s in slots(when + dt.timedelta(days=d)) if s > when]
    return {**out, **dict(zip(queue, free))}


def when_text(t, when):
    return "in a few minutes" if t <= when else f"for {t:%a %d %b}, {t:%H:%M} Rome time"


def remind(state):
    """In the hour before a posting time: nothing is approved, but a reel has been waiting for hours. Once a day."""
    today = now().date().isoformat()
    if waiting(state) or state.get("reminded") == today:
        return
    old = [(p["sent_at"], i) for i, p in state["posts"].items() if p["status"] == "pending" and not p.get("test")
           and now() - dt.datetime.fromisoformat(p["sent_at"]) > dt.timedelta(hours=3)]
    soon = next((s for s in slots(now()) if dt.timedelta(0) < s - now() <= dt.timedelta(hours=1)), None)
    if old and soon:
        pid = min(old)[1]
        state["reminded"] = today
        say(f"⏰ {label(pid, state['posts'][pid])} is not approved yet. Press ✅ Publish on the video and it goes out at {soon:%H:%M}.")


def finish(state, pid, post, link, note=""):
    post.update(status="published", permalink=link, published_at=now().isoformat())
    state["last_published"] = now().date().isoformat()
    with open(POSTED, "a", encoding="utf-8") as f:
        f.write(f"| {now():%Y-%m-%d %H:%M} | {pid} | {post['title'].replace('|', '/')} | {link} |\n")
    save_state(state)
    say(f"🚀 Published {label(pid, post)}\n{link}{note}")


def publish_due(state):
    pid = next_due(state, now())
    if not pid:
        return
    post = state["posts"][pid]
    if post.get("test") or not CFG["publish_enabled"]:
        post["status"] = "rehearsed"
        say(f"🧪 DRY RUN: {label(pid, post)} would have been published now. Nothing was posted.")
        return
    try:
        box = post.get("container")
        if box:
            # an earlier try stopped halfway: a container can be published only once, so its status says what happened
            code = instagram.status(box)
            if code == "PUBLISHED":
                finish(state, pid, post, instagram.find_published(post["caption"]) or "(link not found)")
                return
            if code != "FINISHED" or post.get("container_caption") != post["caption"]:
                box = None
        if not box:
            with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
                download_asset(post["asset"], tmp.name)
                box, _ = instagram.prepare(tmp.name, post["asset"], post["caption"], post.get("cover"),
                                           post.get("trial", False))
            post.update(status="publishing", container=box, container_caption=post["caption"])
            save_state(state)
            git_push(["state"], f"pipeline: publishing {pid}")  # saved before posting, so a crash can't post twice
        media = instagram.publish(box)
    except Exception as e:
        post["fails"] = post.get("fails", 0) + 1
        stop = post["fails"] >= 3
        if stop:
            post["status"] = "failed"
        say(f"⚠️ {label(pid, post)} was not published (attempt {post['fails']} of 3).\n{clean(e)}"
            + ("\nI stopped trying. Press ✅ Publish on the video to try again." if stop else "\nI'll try again at the next check."))
        return
    try:
        link = instagram.permalink(media)
    except Exception:
        link = "(link not found)"
    finish(state, pid, post, link, f"\nAI label: {instagram.ai_label(media)}" if instagram.AI_LABEL else "")


def main():
    state = load_state()
    failed = False
    steps = [poll, send_new, publish_due, remind] if env("TELEGRAM_CHAT_ID", False) else [poll]
    if len(steps) == 1:
        print("TELEGRAM_CHAT_ID is not set. Send the bot a message and run this again: it replies with your chat ID.")
    for step in steps:
        try:
            step(state)
        except Exception as e:
            print(f"{step.__name__} failed: {clean(e)}")
            failed = True
            break  # never publish without having read the latest buttons
    save_state(state)
    git_push(["state", "posted.md", "ideas.md"], "pipeline: update")
    if state["tg_offset"]:
        try:  # saved, so Telegram can forget these messages; otherwise automation/bell.js keeps ringing for them
            tg("getUpdates", offset=state["tg_offset"], timeout=0, limit=1)
        except Exception as e:
            print(f"messages not confirmed: {clean(e)}")
    if len(steps) > 1 and not failed:
        for extra in (replies.send_guides, replies.thank_commenters, youtube.run, facebook.run, tiktok.run,
                      stats.run, learn.run, research.run, health.run):
            try:  # last, after everything is saved, so a problem here can never touch a reel
                extra(state, now(), say)
            except (Exception, SystemExit) as e:
                print(f"{extra.__module__}.{extra.__name__} failed: {clean(e)}")
            save_state(state)
            git_push(["state", "strategy/outliers.json"], "pipeline: guides and stats")
    sys.exit(failed)


if __name__ == "__main__":
    main()
