"""How did other pages start? Prints the public history of professional accounts, oldest post first.

Official Business Discovery, public numbers of other pages only. Never our own: this log is public.
Run it from Actions > compare, with account names separated by spaces, or nothing for strategy/accounts.json.
"""
import json
import os
import re

import instagram
from common import ROOT, clean, env

POST = "{timestamp,media_product_type,media_type,like_count,comments_count,view_count,permalink}"
PAGES = 8  # of 50 posts each


def history(name):
    posts, after = [], ""
    for _ in range(PAGES):
        fields = f"business_discovery.username({name}){{followers_count,follows_count,media_count,media{after}.limit(50){POST}}}"
        page = instagram.api("GET", instagram.user_id(), fields=fields)["business_discovery"]
        media = page.get("media", {})
        posts += media.get("data", [])
        cursor = media.get("paging", {}).get("cursors", {}).get("after")
        if not cursor:
            break
        after = f".after({cursor})"
    return page, posts[::-1]


if __name__ == "__main__":
    names = re.findall(r"[a-z0-9._]+", env("ACCOUNTS").lower()) if os.environ.get("ACCOUNTS") else json.loads((ROOT / "strategy" / "accounts.json").read_text())
    for name in names[:25]:
        try:
            page, posts = history(name)
        except (RuntimeError, KeyError) as e:
            print(f"# {name} | not readable: {clean(e)}")
            continue
        print(f"# {name} | followers {page.get('followers_count')} | follows {page.get('follows_count')} | posts {page.get('media_count')} | read {len(posts)}")
        for p in posts:
            kind = "R" if p.get("media_product_type") == "REELS" else p.get("media_type", "?")[0]
            print("|".join(str(x) for x in (p["timestamp"][:16], kind, p.get("view_count", ""), p.get("like_count", ""), p.get("comments_count", ""), p["permalink"].rstrip("/").split("/")[-1])))
