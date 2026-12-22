"""What should be made now? Prints JSON for the daily Claude run (see automation/daily-reel.md).

{"do": "redo", ...}  a reel you sent back with 🔁, with your note
{"do": "new", ...}   the next idea in ideas.md that has a script
{"do": "nothing", "why": ...}
"""
import json
import re
import sys

from common import ROOT, load_inbox, load_state, now
from handoff import CERT

PLACEHOLDER = "PASTE SCRIPT HERE"


def ideas():
    text = re.sub(r"<!--.*?-->", "", (ROOT / "ideas.md").read_text(encoding="utf-8"), flags=re.S)
    parts = re.split(r"^## (\d+) \| ([a-z0-9-]+) \| (.+)$", text, flags=re.M)[1:]
    for i in range(0, len(parts), 4):
        yield {"id": parts[i], "slug": parts[i + 1], "title": parts[i + 2].strip(), "script": parts[i + 3].strip()}


def pick(redo_only=False):
    if not CERT.exists():
        return {"do": "nothing", "why": "handoff.crt is missing: run the setup-key workflow first"}
    inbox, posts = load_inbox(), load_state()["posts"]
    by_id = {i["id"]: i for i in ideas()}
    for pid, post in posts.items():
        sub = inbox.get(pid, {})
        if post["status"] == "redo" and not post.get("test") and sub.get("rev") == post["rev"] and pid in by_id:
            return {"do": "redo", "rev": post["rev"] + 1, "note": post.get("redo_note", ""),
                    "previous_caption": post["caption"], **by_id[pid]}
    if redo_only:
        return {"do": "nothing", "why": "no redo requested"}
    if any(s["submitted_at"][:10] == now().date().isoformat() and s["rev"] == 1 and not s.get("test") for s in inbox.values()):
        return {"do": "nothing", "why": "today's new reel is already submitted"}
    open_ideas = [i for i in by_id.values() if i["id"] not in inbox]
    for idea in open_ideas:
        if idea["script"] and PLACEHOLDER not in idea["script"]:
            return {"do": "new", "rev": 1, **idea}
    return {"do": "nothing", "why": f"no idea with a script ({len(open_ideas)} waiting for one)"}


if __name__ == "__main__":
    print(json.dumps(pick("--redo-only" in sys.argv), indent=2, ensure_ascii=False))
