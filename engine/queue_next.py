"""What should be made now? Prints JSON for the daily Claude run (see automation/daily-reel.md).

{"do": "redo", ...}  a reel you sent back with 🔁, with your note
{"do": "new", ...}   the next idea in ideas.md that has a script
{"do": "nothing", "why": ...}

With --plan it prints what the plan step needs instead: scripts left, lessons and outliers.
"""
import json
import re
import sys

import learn
from common import CFG, ROOT, load_inbox, load_state, now
from handoff import CERT

PLACEHOLDER = "PASTE SCRIPT HERE"
IDEAS = ROOT / "ideas.md"


def split_style(text):
    """An optional first line "Style: graph" chooses the look; it is not spoken."""
    style, script = re.match(r"(?:style:[ \t]*([^\n]*)(?:\n|$))?(.*)", text.strip(), flags=re.I | re.S).groups()
    return {"script": script.strip(), "style": (style or "").strip().lower()}


def ideas():
    text = re.sub(r"<!--.*?-->", "", IDEAS.read_text(encoding="utf-8"), flags=re.S)
    parts = re.split(r"^## (\d+) \| ([a-z0-9-]+) \| (.+)$", text, flags=re.M)[1:]
    for i in range(0, len(parts), 4):
        yield {"id": parts[i], "slug": parts[i + 1], "title": parts[i + 2].strip(), **split_style(parts[i + 3])}


def recent_styles(inbox):
    """Main styles of the last reels, newest first."""
    real = sorted((s for s in inbox.values() if not s.get("test")), key=lambda s: s["submitted_at"], reverse=True)
    return [s.get("style", "evenform").split(",")[0].strip() for s in real[:5]]


def ready(idea):
    return bool(idea["script"]) and PLACEHOLDER not in idea["script"]


def add(title, script, taken=()):
    """Queue a script sent on Telegram. A title already in the list without a script gets this one.
    Returns (idea, None) or (None, reason)."""
    title = " ".join(title.replace("<!--", "").split())[:100]
    # a line must not look like a heading or open a comment, or it would break the file
    script = "\n".join(re.sub(r"^\s*#+\s*", "", line).rstrip() for line in script.replace("<!--", "").splitlines()).strip()
    if not title or not split_style(script)["script"]:
        return None, "it needs a title on the first line and the script below it"
    known = list(ideas())
    text = IDEAS.read_text(encoding="utf-8")
    same = next((i for i in known if i["title"].lower() == title.lower()), None)
    if same and (ready(same) or same["id"] in taken):
        return None, f"#{same['id']} already has this title. Use a different one"
    if same:
        head = re.search(rf"^## {same['id']} \| .*$", text, flags=re.M)
        after = re.search(r"^## ", text[head.end():], flags=re.M)
        rest = text[head.end() + after.start():] if after else ""
        text = f"{text[:head.end()]}\n\n{script}\n" + (f"\n{rest}" if rest else "")
        idea = {**same, **split_style(script)}
    else:
        number = max([int(i) for i in [*(k["id"] for k in known), *taken] if i.isdigit()], default=0) + 1
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-") or "reel"
        idea = {"id": f"{number:02d}", "slug": slug, "title": title, **split_style(script)}
        text = f"{text.rstrip()}\n\n## {idea['id']} | {slug} | {title}\n\n{script}\n"
    IDEAS.write_text(text, encoding="utf-8")
    return idea, None


def pick(redo_only=False):
    if not CERT.exists():
        return {"do": "nothing", "why": "handoff.crt is missing: run the setup-key workflow first"}
    inbox, posts = load_inbox(), load_state()["posts"]
    by_id = {i["id"]: i for i in ideas()}
    for pid, post in posts.items():
        sub = inbox.get(pid, {})
        if post["status"] == "redo" and not post.get("test") and sub.get("rev") == post["rev"] and pid in by_id:
            return {"do": "redo", "rev": post["rev"] + 1, "note": post.get("redo_note", ""),
                    "previous_caption": post["caption"], **by_id[pid],
                    "style": by_id[pid].get("style") or sub.get("style", "evenform")}
    if redo_only:
        return {"do": "nothing", "why": "no redo requested"}
    today = [s for s in inbox.values()
             if s["submitted_at"][:10] == now().date().isoformat() and s["rev"] == 1 and not s.get("test")]
    if len(today) >= CFG.get("reels_per_day", 1):
        return {"do": "nothing", "why": f"today's new reels are already submitted ({len(today)})"}
    open_ideas = [i for i in by_id.values() if i["id"] not in inbox]
    for idea in open_ideas:
        if ready(idea):
            return {"do": "new", "rev": 1, **idea, "recent_styles": recent_styles(inbox)}
    return {"do": "nothing", "why": f"no idea with a script ({len(open_ideas)} waiting for one)"}


def outlook():
    state, inbox = load_state(), load_inbox()
    left = [i["id"] for i in ideas() if ready(i) and i["id"] not in inbox]
    found = ROOT / "strategy" / "outliers.json"
    return {"scripts_left": left, "scripts_wanted": 3 * CFG.get("reels_per_day", 1), "lessons": learn.lessons(state)[:12],
            "outliers": json.loads(found.read_text(encoding="utf-8"))[:12] if found.exists() else []}


if __name__ == "__main__":
    print(json.dumps(outlook() if "--plan" in sys.argv else pick("--redo-only" in sys.argv), indent=2, ensure_ascii=False))
