"""Render posts without sending or publishing anything (quality check).
Usage: python engine/preview.py c001 r001  -> files in preview/"""
import os
import sys

from common import ROOT, load_post
from render_carousel import render as render_carousel

for pid in sys.argv[1:]:
    post = load_post(pid)
    out = os.path.join(ROOT, "preview", pid)
    if post["type"] == "reel" and post.get("format") == "broll":
        from render_broll import render as render_broll
        print(render_broll(post, out))
    elif post["type"] == "reel":
        from render_reel import render as render_reel
        print(render_reel(post, out))
    else:
        print(render_carousel(post, out))
