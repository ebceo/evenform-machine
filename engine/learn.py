"""Three days after a reel is out: was it a hit, normal or a flop, and what should the next one change?

Every reel is compared with our other reels at the same age, from the morning numbers in state/stats.enc.
The owner gets the numbers on Telegram. This repo is public, so state/pipeline.json gets only the two words the
daily run needs: the verdict and the next step.
"""
import datetime as dt
from statistics import median

import stats

MIN_AGE, MAX_AGE = dt.timedelta(hours=60), dt.timedelta(hours=108)  # the first morning report after about three days
OTHERS = 4  # with fewer reels to compare with, a verdict would be luck
HIT, FLOP = 2.0, 0.5  # times our usual views

NEXT = {
    "remake": "Hit. Make it again 3 times: same idea and format, 3 new hooks.",
    "wider": "Many views, few reactions. Keep the hook style and move the topic closer to the guide.",
    "hook": "People who saw it liked it, but few saw it. Keep the topic, change the hook and the first 3 seconds.",
    "start": "Few views, and people left early. Shorter start, shorter lines.",
    "topic": "Few views and few reactions. Leave this topic for a while.",
    "keep": "Normal. Nothing to change because of this one.",
}


def at_three_days(history):
    """{media ID: its numbers in the first morning report after about three days}."""
    out = {}
    for day in sorted(history):
        for mid, reel in history[day].get("reels", {}).items():
            if mid in out or reel.get("views") is None:
                continue
            # the report leaves at stats_time or a little later; midday is close enough
            seen = dt.datetime.fromisoformat(f"{day}T10:00:00").replace(tzinfo=dt.datetime.fromisoformat(reel["posted"]).tzinfo)
            if MIN_AGE <= seen - dt.datetime.fromisoformat(reel["posted"]) <= MAX_AGE:
                out[mid] = reel
    return out


def reactions(reel):
    """Saves, sends and comments for every 100 people reached."""
    if not reel.get("reach"):
        return 0.0
    return 100 * sum(reel.get(k) or 0 for k in ("saved", "shares", "comments")) / reel["reach"]


def judge(reel, others):
    """(verdict, next step, times our usual views)."""
    usual = median(r["views"] for r in others) or 1
    times = reel["views"] / usual
    liked = reactions(reel) >= median(map(reactions, others)) and reactions(reel) > 0
    watch = [r["ig_reels_avg_watch_time"] for r in others if r.get("ig_reels_avg_watch_time")]
    left = bool(watch and reel.get("ig_reels_avg_watch_time")) and reel["ig_reels_avg_watch_time"] < 0.8 * median(watch)
    if times >= HIT:
        return "hit", "remake" if liked else "wider", times
    if times > FLOP:
        return "normal", "keep", times
    return "flop", "hook" if liked else "start" if left else "topic", times


def run(state, now, say):
    box, new = state.setdefault("learned", {}), {}
    today = now.date().isoformat()
    if state.get("learn_day") == today or state.get("stats", {}).get("day") != today:
        return  # once a day, after the morning numbers are saved
    history = stats.load_history()
    if today not in history:
        return
    ids = {f"#{pid} {p['title']}": pid for pid, p in state["posts"].items() if p.get("status") == "published"}
    ready, lines = at_three_days(history), []
    for mid, reel in ready.items():
        pid = ids.get(reel["title"].rsplit(" [", 1)[0])
        others = [r for m, r in ready.items() if m != mid]
        if not pid or pid in box or len(others) < OTHERS:
            continue
        verdict, step, times = judge(reel, others)
        new[pid] = {"verdict": verdict, "next": step}
        icon = {"hit": "🔥", "normal": "➖", "flop": "🧊"}[verdict]
        lines += ["", f"{icon} #{pid} {state['posts'][pid]['title']}",
                  f"{reel['views']:,} views in 3 days, {times:.1f}x our usual · {reactions(reel):.1f} reactions per 100 people",
                  NEXT[step]]
    if lines:
        say("🧠 What we learned" + "\n".join(["", *lines[1:]]))
    box.update(new)  # after the message, so a Telegram problem loses nothing
    state["learn_day"] = today
    print(f"learned: {len(new)}")


def lessons(state):
    """For the daily run: every judged reel, newest first."""
    return [{"id": pid, "title": state["posts"].get(pid, {}).get("title", ""), **v, "do": NEXT[v["next"]]}
            for pid, v in reversed(list(state.get("learned", {}).items()))]
