"""Write new posts with Gemini (free tier) when the queue runs low.

Uses engine/rules.md, the best performers in state/stats.csv, recent hooks and
the owner's Telegram feedback, so new posts copy what works and avoid repeats.
Usage: python engine/generate.py [count]
"""
import csv
import json
import os
import re
import sys

from common import CFG, QUEUE_DIR, ROOT, gemini, load_state, queue_ids

STATS = os.path.join(ROOT, "state", "stats.csv")


def top_performers(n=5):
    if not os.path.exists(STATS):
        return []
    best = {}
    with open(STATS, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            reach = max(int(row.get("reach") or 0), 1)
            score = (int(row.get("saved") or 0) * 2 + int(row.get("shares") or 0) * 3
                     + int(row.get("comments") or 0)) / reach
            best[row["id"]] = (score, row)  # last row per post wins (latest numbers)
    ranked = sorted(best.values(), key=lambda x: x[0], reverse=True)[:n]
    return [{"type": r["type"], "pillar": r["pillar"], "hook": r["hook"],
             "reach": r["reach"], "saved": r["saved"], "shares": r["shares"]} for _, r in ranked]


def recent_hooks(n=40):
    hooks = []
    for pid in queue_ids()[-n:]:
        with open(os.path.join(QUEUE_DIR, f"{pid}.json"), encoding="utf-8") as f:
            p = json.load(f)
        hooks.append(p.get("hook") or p.get("title", ""))
    return hooks


def next_id(prefix):
    nums = [int(m.group(1)) for i in queue_ids() if (m := re.match(rf"{prefix}(\d+)$", i))]
    return f"{prefix}{(max(nums) + 1) if nums else 1:03d}"


def example(kind):
    for pid in reversed(queue_ids()):  # newest example = current format
        if pid.startswith(kind[0]):
            with open(os.path.join(QUEUE_DIR, f"{pid}.json"), encoding="utf-8") as f:
                return f.read()
    return ""


def generate(kind="carousel", count=1):
    with open(os.path.join(ROOT, "engine", "rules.md"), encoding="utf-8") as f:
        rules = f.read()
    reel_rules = ""
    if kind == "reel":
        with open(os.path.join(ROOT, "engine", "reel_rules.md"), encoding="utf-8") as f:
            reel_rules = f.read()
    state = load_state()
    feedback = state.get("feedback", [])[-15:]
    prompt = f"""You write Instagram content for @even.form.

{rules}
{reel_rules}

Best performing posts so far (copy their angle and structure, never their words):
{json.dumps(top_performers(), indent=1)}

Owner feedback on past drafts (follow it):
{json.dumps(feedback, indent=1)}

Recent hooks (do NOT repeat these topics or angles):
{json.dumps(recent_hooks(), indent=1)}

Exact JSON format of one {kind} (match every key):
{example(kind)}

Write {count} NEW {kind} posts. Return a JSON array of {count} objects in exactly that format.
Leave "id" as "" (it is filled in later)."""
    posts = gemini(prompt)
    if isinstance(posts, dict):
        posts = [posts]
    made = []
    for p in posts[:count]:
        p["id"] = next_id("c" if kind == "carousel" else "r")
        p["type"] = kind
        if kind == "reel":
            p["format"] = "broll"
        p["source"] = "gemini"
        with open(os.path.join(QUEUE_DIR, f"{p['id']}.json"), "w", encoding="utf-8") as f:
            json.dump(p, f, indent=2, ensure_ascii=False)
        made.append(p["id"])
    return made


JUDGE = """You are a strict Instagram content editor for @even.form.
Rules the post must follow:
{rules}

Score this {kind} from 1 to 10 on: hook (stops the scroll?), value (would a reader save it and actually do it?),
cta (does it make them want the free guide?), rules (follows every hard rule?).
"overall" is the lowest of the four, so one weak part sinks the post.
Return JSON: {{"hook":n,"value":n,"cta":n,"rules":n,"overall":n,"issues":["..."],"fix":"one concrete improvement"}}

POST:
{post}"""


def judge(post):
    with open(os.path.join(ROOT, "engine", "rules.md"), encoding="utf-8") as f:
        rules = f.read()
    try:
        return gemini(JUDGE.format(rules=rules, kind=post["type"], post=json.dumps(post, indent=1)),
                      temperature=0.2)
    except Exception as e:  # a failed review never blocks the pipeline
        return {"overall": None, "issues": [f"review unavailable: {e}"[:200]], "fix": ""}


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    kind = sys.argv[2] if len(sys.argv) > 2 else "carousel"
    print(generate(kind, n))
