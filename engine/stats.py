"""Instagram numbers in Telegram: every morning, a summary on Mondays, and on /stats.
YouTube and Facebook follow in their own messages (engine/channels.py).

This repo and its logs are public, so the numbers go only to Telegram. The history needed for "+12 since
yesterday" is saved encrypted (state/stats.enc), readable only with the HANDOFF_KEY secret.
"""
import datetime as dt
import json
import tempfile

import channels
import handoff
import instagram
from common import CFG, ROOT, TZ, clean, load_inbox

FILE = ROOT / "state" / "stats.enc"
KEEP_DAYS = 90
METRICS = ("views", "reach", "saved", "shares", "ig_reels_avg_watch_time")
CHANNELS = {"all": ("instagram", "youtube", "facebook"), "instagram": ("instagram",), "ig": ("instagram",),
            "facebook": ("facebook",), "fb": ("facebook",), "youtube": ("youtube",), "yt": ("youtube",)}
WARN_DAYS = 10  # before the Instagram token runs out


# ---------------------------------------------------------------- history
def load_history():
    if not FILE.exists():
        return {}
    with tempfile.NamedTemporaryFile() as tmp:
        handoff.decrypt(str(FILE), tmp.name)
        with open(tmp.name, encoding="utf-8") as f:
            return json.load(f)


def save_history(history):
    history = dict(sorted(history.items())[-KEEP_DAYS:])
    with tempfile.NamedTemporaryFile("w", encoding="utf-8") as tmp:
        json.dump(history, tmp)
        tmp.flush()
        handoff.encrypt(tmp.name, str(FILE))


def before(history, day):
    """The newest snapshot from `day` or earlier."""
    days = [d for d in history if d <= day.isoformat()]
    return history[max(days)] if days else None


# ---------------------------------------------------------------- reading Instagram
def value(item):
    if "total_value" in item:
        return item["total_value"].get("value")
    values = item.get("values") or [{}]
    return values[-1].get("value")


def insights(media, problems):
    """{metric: number}. A metric Instagram refuses is left out, never shown as 0."""
    def ask(names):
        data = instagram.api("GET", f"{media}/insights", metric=",".join(names)).get("data", [])
        return {d["name"]: value(d) for d in data if value(d) is not None}
    try:
        return ask(METRICS)
    except RuntimeError as e:
        first = clean(e)
    found = {}
    for name in METRICS:
        try:
            found.update(ask([name]))
        except RuntimeError as e:
            problems.append(f"{name}: {clean(e)}")
    if not found:
        problems[:] = [first]
    return found


def reach_yesterday(now, problems):
    """(people reached yesterday, how many of them were not followers or None)."""
    end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        data = instagram.api("GET", f"{instagram.user_id()}/insights", metric="reach", period="day",
                             metric_type="total_value", breakdown="follow_type",
                             since=int((end - dt.timedelta(days=1)).timestamp()), until=int(end.timestamp())).get("data", [])
    except RuntimeError as e:
        problems.append(f"account reach: {clean(e)}")
        return None, None
    total = data[0].get("total_value", {}) if data else {}
    parts = {r["dimension_values"][0]: r["value"] for b in total.get("breakdowns", []) for r in b.get("results", [])}
    return total.get("value"), parts.get("NON_FOLLOWER")


def snapshot(state, now, problems):
    me = instagram.api("GET", instagram.user_id(), fields="followers_count,media_count")
    inbox = load_inbox()
    titles = {p["permalink"]: f"#{i} {p['title']} [{inbox.get(i, {}).get('style', 'evenform')}]"
              for i, p in state["posts"].items() if p.get("permalink")}
    reels = {}
    media = instagram.api("GET", f"{instagram.user_id()}/media", limit=25,
                          fields="id,caption,permalink,timestamp,media_product_type,like_count,comments_count")
    for m in media.get("data", []):
        posted = dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(TZ)
        if m.get("media_product_type") != "REELS" or now - posted > dt.timedelta(days=30):
            continue
        caption = (m.get("caption") or "Reel").strip().splitlines()[0][:50]
        reels[m["id"]] = {"title": titles.get(m.get("permalink"), caption), "posted": posted.isoformat(),
                          "likes": m.get("like_count"), "comments": m.get("comments_count"), **insights(m["id"], problems)}
    return {"followers": me.get("followers_count"), "reels": reels}


# ---------------------------------------------------------------- writing
def change(new, old):
    if new is None or old is None:
        return ""
    return f" ({new - old:+,})"


def age(reel, now):
    hours = int((now - dt.datetime.fromisoformat(reel["posted"])).total_seconds() // 3600)
    return f"{hours} h" if hours < 48 else f"{hours // 24} days"


def numbers(reel, old=None):
    old = old or {}
    top = [f"{icon} {reel[k]:,}{word}{change(reel[k], old.get(k))}" for icon, k, word in
           (("👁", "views", " views"), ("👤", "reach", " people")) if reel.get(k) is not None]
    small = [f"{icon} {reel[k]:,}{change(reel[k], old.get(k)) if reel[k] != old.get(k) else ''}" for icon, k in
             (("❤️", "likes"), ("💬", "comments"), ("🔖", "saved"), ("↗️", "shares")) if reel.get(k) is not None]
    if reel.get("ig_reels_avg_watch_time"):
        small.append(f"⏱ {reel['ig_reels_avg_watch_time'] / 1000:.1f} s average")
    return "\n".join(" · ".join(x) for x in (top, small) if x)


def newest(snap):
    return sorted(snap["reels"].items(), key=lambda r: r[1]["posted"], reverse=True)


def daily(snap, old, now, reach, problems):
    lines = [f"📊 Your numbers · {now:%a} {now.day} {now:%b}"]
    if snap["followers"] is not None:
        lines.append(f"Followers: {snap['followers']:,}{change(snap['followers'], (old or {}).get('followers'))}")
    people, new = reach
    if people is not None:
        share = f", {new / people:.0%} of them not followers" if people and new is not None else ""
        lines.append(f"Yesterday you reached {people:,} people{share}")
    for mid, reel in newest(snap)[:3]:
        lines += ["", f"🎬 {reel['title']} · {age(reel, now)}", numbers(reel, (old or {}).get("reels", {}).get(mid))]
    if not snap["reels"]:
        lines += ["", "No reels in the last 30 days."]
    if old:
        lines += ["", "In brackets: the change since the last morning report."]
    if problems:
        lines += ["", "⚠️ Instagram did not give everything:", *dict.fromkeys(problems[:3])]
    return "\n".join(lines)


def weekly(snap, old, now):
    start = now - dt.timedelta(days=7)
    reels = [r for _, r in newest(snap) if dt.datetime.fromisoformat(r["posted"]) >= start]
    lines = [f"🗓 Your week · {start.day} {start:%b} to {now.day} {now:%b}"]
    if snap["followers"] is not None:
        lines.append(f"Followers: {snap['followers']:,}{change(snap['followers'], (old or {}).get('followers'))}")
    if not reels:
        return "\n".join([*lines, "", "No reels were posted this week."])
    def total(k):
        return sum(r.get(k) or 0 for r in reels)
    lines.append(f"{len(reels)} {'reel' if len(reels) == 1 else 'reels'} · {total('views'):,} views · {total('saved'):,} saves · "
                 f"{total('shares'):,} shares · {total('comments'):,} comments")
    lines += ["", "By views:"]
    ranked = sorted(reels, key=lambda r: r.get("views") or 0, reverse=True)
    lines += [f"{n}. {r['title']} · {r.get('views') or 0:,} · {age(r, now)}" for n, r in enumerate(ranked, 1)]

    def kept(r):
        return ((r.get("saved") or 0) + (r.get("shares") or 0)) / r["reach"]
    rated = [r for r in reels if r.get("reach")]
    if len(rated) > 1 and any(map(kept, rated)):
        best = max(rated, key=kept)
        lines += ["", f"Saved or shared most for its size: {best['title']} ({kept(best) * 100:.1f} per 100 people)"]
    lines += ["", "Newer reels have had less time to collect views."]
    return "\n".join(lines)


# ---------------------------------------------------------------- the Instagram token
def token_days(now):
    """Days until the token stops working, or None if it has no end date."""
    info = instagram.token_info()
    ends = [info[k] for k in ("expires_at", "data_access_expires_at") if info.get(k)]
    return (dt.datetime.fromtimestamp(min(ends), TZ) - now).days if ends else None


def token_line(now, always):
    if instagram.token_kind() == "instagram":
        return ""  # refresh-token.yml renews this kind and reports problems itself
    try:
        days = token_days(now)
    except RuntimeError as e:
        return f"🔑 I couldn't read when the Instagram token ends: {clean(e)}" if always else ""
    if days is None:
        return "🔑 Instagram token: no end date." if always else ""
    if days <= WARN_DAYS:
        return f"⚠️ The Instagram token ends in {days} days. Make a new one before then, or posting stops."
    return f"🔑 Instagram token: good for {days} more days." if always else ""


# ---------------------------------------------------------------- when to send
def run(state, now, say):
    """Send what is due. The caller saves the state."""
    box = state.setdefault("stats", {})
    today = now.date()
    h, m = map(int, CFG["stats_time"].split(":"))
    due = box.get("day") != today.isoformat() and (now.hour, now.minute) >= (h, m)
    asked = box.pop("asked", [])  # names of channels
    if due or "instagram" in asked:
        instagram_report(state, now, say, due, "instagram" in asked)
    morning = due and box.get("day") == today.isoformat()  # not at every retry while Instagram fails in the morning
    others = CHANNELS["all"] if morning else asked
    if others:
        channels.send(state, now, say, others)


def instagram_report(state, now, say, due, asked):
    box, today = state["stats"], now.date()
    try:
        history, problems = load_history(), []
        snap = snapshot(state, now, problems)
        text = daily(snap, before(history, today - dt.timedelta(days=1)), now, reach_yesterday(now, problems), problems)
        monday = due and today.weekday() == 0
        extra = token_line(now, always=asked or monday)
        say(text + (f"\n\n{extra}" if extra else ""))
        if due:
            box["day"] = today.isoformat()  # set right after sending, so a problem below can't send it twice
        if monday:
            say(weekly(snap, before(history, today - dt.timedelta(days=7)), now))
        if due:
            history[today.isoformat()] = snap
            save_history(history)
        box.pop("problem", None)
        print("stats sent" + "".join(f"\nnot available: {p}" for p in dict.fromkeys(problems)))
    except Exception as e:
        problem = clean(e)
        if asked or box.get("problem") != problem:  # say it once, not at every run
            say(f"⚠️ I couldn't read the Instagram numbers.\n{problem}")
        box["problem"] = problem
        print("stats failed, see Telegram")
