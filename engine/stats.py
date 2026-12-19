"""Daily: collect Instagram insights for published posts into state/stats.csv
and send a short report to Telegram. The generator reads this file to copy what works."""
import csv
import datetime as dt
import os

from common import ROOT, ig, load_post, load_state, save_state, tg_send

STATS = os.path.join(ROOT, "state", "stats.csv")
FIELDS = ["date", "id", "type", "pillar", "hook", "days_live", "reach", "views", "saved", "shares",
          "likes", "comments", "follows"]
METRICS = ["reach", "views", "saved", "shares", "likes", "comments", "follows"]


def insights(media_id):
    out = {}
    try:
        data = ig("GET", f"{media_id}/insights", metric=",".join(METRICS))
        for m in data.get("data", []):
            out[m["name"]] = m["values"][0]["value"] if m.get("values") else m.get("total_value", {}).get("value", 0)
        return out
    except Exception:
        pass
    for m in METRICS:  # some metrics don't exist for some media types: ask one by one
        try:
            d = ig("GET", f"{media_id}/insights", metric=m)["data"][0]
            out[m] = d["values"][0]["value"] if d.get("values") else d.get("total_value", {}).get("value", 0)
        except Exception:
            out[m] = ""
    return out


def main():
    state = load_state()
    today = dt.date.today()
    rows = []
    for pid, meta in state["posts"].items():
        if meta.get("status") != "published" or not meta.get("ig_media_id"):
            continue
        days = (today - dt.date.fromisoformat(meta["published_at"][:10])).days
        if days > 30:
            continue
        post = load_post(pid)
        row = {"date": today.isoformat(), "id": pid, "type": post["type"], "pillar": post.get("pillar", ""),
               "hook": post.get("hook") or post.get("title", ""), "days_live": days}
        row.update(insights(meta["ig_media_id"]))
        rows.append(row)
    if not rows:
        print("Nothing published yet.")
        return
    new = not os.path.exists(STATS)
    with open(STATS, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)

    def n(v):
        return int(v) if str(v).isdigit() else 0
    rows.sort(key=lambda r: (n(r.get("saved")) * 2 + n(r.get("shares")) * 3) / max(n(r.get("reach")), 1), reverse=True)
    lines = [f"{r['id']} ({r['type']}): reach {r.get('reach')}, salvati {r.get('saved')}, "
             f"condivisi {r.get('shares')}, commenti {r.get('comments')}" for r in rows[:5]]
    tg_send(state, "📈 Report di oggi (migliori per salvataggi+condivisioni):\n" + "\n".join(lines))
    save_state(state)


if __name__ == "__main__":
    main()
