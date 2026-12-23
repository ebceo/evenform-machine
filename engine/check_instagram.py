"""Tests the Instagram setup WITHOUT posting. It uploads the newest stored video and stops before
media_publish; Instagram discards unpublished uploads after 24 hours. The report goes to Telegram."""
import sys
import tempfile

import instagram
from common import clean, download_asset, load_inbox
from tick import say

lines, ok = [], True
try:
    kind = instagram.token_kind()
    lines.append(f"Token type: {'Instagram Login' if kind == 'instagram' else 'Unified or Facebook Login'}")
    if kind == "facebook":
        try:
            lines.append("Permissions: " + (", ".join(instagram.permissions()) or "none"))
        except RuntimeError as e:
            lines.append(f"Permissions unknown: {clean(e)}")
        print(lines[-1])
    me = instagram.api("GET", instagram.user_id(), fields="username")
    lines.append(f"Account: @{me.get('username')}")
    asset = max(load_inbox().values(), key=lambda s: s["submitted_at"])["asset"]
    with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
        download_asset(asset, tmp.name)
        _, how = instagram.prepare(tmp.name, asset, "Setup test, not published")
    lines.append(f"Upload accepted (method: {how}, AI label {'requested' if instagram.AI_LABEL else 'not requested'}). Nothing was posted.")
    for m in instagram.api("GET", f"{instagram.user_id()}/media", fields="id,permalink", limit=3).get("data", []):
        lines.append(f"AI label {instagram.ai_label(m['id'])}: {m.get('permalink')}")
except Exception as e:
    ok = False
    lines.append(f"Problem: {clean(e)}")
say(("✅ Instagram is ready\n" if ok else "❌ Instagram is not ready\n") + "\n".join(lines))
print("\n".join(l for l in lines if "AI label" in l))
print("ok" if ok else f"failed: {clean(lines[-1])}")  # public log: clean() removes the secrets
sys.exit(not ok)
