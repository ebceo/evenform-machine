"""Every morning: which reels of other pages in our niche did far better than that page's usual?

Uses Instagram's official Business Discovery (public numbers of professional accounts; free, no scraping).
The list goes to Telegram. strategy/outliers.json keeps only links and "times its usual", so the daily run can
study the structure of a reel. Never their words, video or graphics.
"""
import datetime as dt
import json
from statistics import median

import instagram
from common import CFG, ROOT, TZ, clean

ACCOUNTS = ROOT / "strategy" / "accounts.json"
FOUND = ROOT / "strategy" / "outliers.json"
FIELDS = ("business_discovery.username({}){{followers_count,media.limit(40)"
          "{{permalink,timestamp,media_product_type,like_count,comments_count,view_count}}}}")
TIMES = 3.0  # at least this many times the page's usual
KEEP = 40


def reels(name):
    data = instagram.api("GET", instagram.user_id(), fields=FIELDS.format(name)).get("business_discovery", {})
    return [m for m in data.get("media", {}).get("data", []) if m.get("media_product_type") == "REELS"][:30]


def outliers(items, now):
    """The reels far above this page's own median, best first. Views, or likes where views are hidden."""
    by = "view_count" if sum(m.get("view_count") is not None for m in items) > len(items) / 2 else "like_count"
    items = [m for m in items if m.get(by) is not None]
    if len(items) < 8:
        return []
    usual = median(m[by] for m in items) or 1
    out = []
    for m in items:
        posted = dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(TZ)
        if m[by] / usual >= TIMES and now - posted <= dt.timedelta(days=60):
            out.append({"link": m["permalink"], "posted": posted.date().isoformat(), "times": round(m[by] / usual, 1),
                        "by": by.split("_")[0] + "s"})
    return sorted(out, key=lambda o: o["times"], reverse=True)


def run(state, now, say):
    box = state.setdefault("research", {})
    asked = box.pop("asked", False)
    today = now.date().isoformat()
    due = now.weekday() in CFG["research_days"] and now.hour >= 6 and box.get("day") != today
    if not due and not asked:
        return
    box["day"] = today  # set first: a refusal must not repeat every 15 minutes
    known = {o["link"]: o for o in (json.loads(FOUND.read_text(encoding="utf-8")) if FOUND.exists() else [])}
    fresh, failed, read = [], [], 0
    for name in json.loads(ACCOUNTS.read_text(encoding="utf-8")):
        try:
            found = outliers(reels(name), now)
            read += 1
        except RuntimeError as e:
            failed.append(f"@{name}: {clean(e)}")
            continue
        for o in found[:4]:
            if o["link"] not in known:
                fresh.append({"account": name, "found": today, **o})
    print(f"research: {read} pages read, {len(fresh)} new outliers" + "".join(f"\nnot read: {f}" for f in failed))
    if not read:
        if box.get("problem") != failed[:1]:
            say("⚠️ I couldn't read the other pages.\n" + "\n".join(failed[:3]))
        box["problem"] = failed[:1]
        return
    box.pop("problem", None)
    fresh.sort(key=lambda o: o["times"], reverse=True)
    FOUND.write_text(json.dumps([*fresh, *known.values()][:KEEP], indent=1) + "\n", encoding="utf-8")
    lines = [f"🔎 Research: {read} pages, {len(fresh)} new reels far above their page's usual"]
    lines += [f"{o['times']}x · @{o['account']} · {o['link']}" for o in fresh[:8]]
    if failed:
        lines += ["", f"Not readable: {len(failed)} of {read + len(failed)} pages"]
    say("\n".join(lines), disable_web_page_preview=True)
