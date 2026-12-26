"""Is everything working, every single day? A warning when no reel was made, and a short check in the evening."""
import datetime as dt

import queue_next
from common import CFG, load_inbox

NO_REEL_AT = (13, 30)  # the daily run starts at 11:55
EVENING = dt.timedelta(minutes=35)  # after the last posting time


def run(state, now, say):
    box = state.setdefault("health", {})
    today = now.date().isoformat()
    inbox = load_inbox()
    real = {i: p for i, p in state["posts"].items() if not p.get("test")}
    made = [s for s in inbox.values() if s["submitted_at"][:10] == today and not s.get("test")]
    if box.get("warned") != today and (now.hour, now.minute) >= NO_REEL_AT and not made:
        box["warned"] = today
        ready = sum(p["status"] in ("approved", "pending") for p in real.values())
        say("⚠️ Claude has not made a reel today yet. "
            + (f"{ready} from before can still go out." if ready else "Nothing is ready to post.")
            + "\nA second try starts in the afternoon. If nothing comes, open the Claude session and write: make today's reels")
    last = max(CFG["post_times"])
    end = now.replace(hour=int(last[:2]), minute=int(last[3:]), second=0, microsecond=0) + EVENING
    if box.get("day") == today or now < end:
        return
    out = [p for p in real.values() if (p.get("published_at") or "")[:10] == today]
    left = sum(queue_next.ready(i) and i["id"] not in inbox for i in queue_next.ideas())
    waiting = [i for i, p in real.items() if p["status"] == "pending"]
    failed = [i for i, p in real.items() if p["status"] == "failed"]

    def line(ok, text):
        return f"{'✅' if ok else '⚠️'} {text}"
    wanted = min(CFG["reels_per_day"], len(CFG["post_times"]))
    lines = [f"🩺 Today's check · {now:%a} {now.day} {now:%b}",
             line(len(made) >= wanted, f"Reels made: {len(made)} of {wanted}"),
             line(len(out) >= wanted, f"Reels published: {len(out)} of {wanted}"),
             line(state.get("stats", {}).get("day") == today, "Morning numbers"),
             line(state.get("research", {}).get("day") == today, "Research on other pages"),
             line(left >= CFG["reels_per_day"], f"Scripts ready: {left}")]
    if waiting:
        lines.append(f"👉 Waiting for your ✅: {', '.join('#' + i for i in waiting)}")
    if failed:
        lines.append(f"👉 Not published after 3 tries: {', '.join('#' + i for i in failed)}")
    say("\n".join(lines))
    box["day"] = today
