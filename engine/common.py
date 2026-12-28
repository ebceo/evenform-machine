"""Shared helpers: config, state, secrets, GitHub draft release, git.

This repo and its Actions logs are PUBLIC. Secrets come only from environment
variables, and every error text goes through clean() before it is printed,
sent or saved.
"""
import datetime as dt
import json
import os
import re
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
STATE = ROOT / "state" / "pipeline.json"
INBOX = ROOT / "inbox"
POSTED = ROOT / "posted.md"
REPO = os.environ.get("GITHUB_REPOSITORY", "ebceo/evenform-machine")
TZ = ZoneInfo(CFG["timezone"])
SECRETS = ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "IG_USER_ID", "IG_ACCESS_TOKEN",
           "GITHUB_TOKEN", "GH_TOKEN", "SECRETS_PAT", "HANDOFF_KEY",
           "YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN", "YT_ACCESS_TOKEN",
           "FB_PAGE_ID", "FB_PAGE_TOKEN")


def env(name, required=True):
    value = os.environ.get(name, "").strip()
    if required and not value:
        raise SystemExit(f"Missing secret: {name} (GitHub > Settings > Secrets and variables > Actions)")
    return value


def clean(text):
    """Remove secret values and URL query strings (tokens, signed links)."""
    text = str(text)
    for name in SECRETS:
        value = os.environ.get(name, "").strip()
        if value:
            text = text.replace(value, "***")
    text = re.sub(r"\?[^\s'\"]+", "?...", text)
    return re.sub(r"\b(IG|EAA)[A-Za-z0-9_-]{30,}", "***", text)[:500]


def now():
    return dt.datetime.now(TZ)


# ---------------------------------------------------------------- state
def load_state():
    return json.loads(STATE.read_text(encoding="utf-8"))


def save_state(state):
    STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_inbox():
    """Submitted reels: {id: {id, rev, title, caption, asset, test, submitted_at}}."""
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(INBOX.glob("*.json"))}


def git_push(paths, message):
    """Commit the given paths and push to main. Raises if the push does not land."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    git("add", "-A", *paths)
    if git("diff", "--cached", "--quiet").returncode == 0:
        return
    done = git("commit", "-m", message)
    if done.returncode:
        raise RuntimeError(clean(done.stderr))
    for _ in range(4):
        git("fetch", "origin", "main")
        rebased = git("rebase", "--autostash", "origin/main")
        if rebased.returncode:
            git("rebase", "--abort")
            raise RuntimeError(clean(rebased.stderr))
        pushed = git("push", "origin", "HEAD:main")
        if pushed.returncode == 0:
            return
    raise RuntimeError(clean(pushed.stderr))


# ---------------------------------------------------------------- draft release
def _gh(method, url, **kw):
    token = env("GITHUB_TOKEN", False) or env("GH_TOKEN")
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
               **kw.pop("headers", {})}
    if not url.startswith("http"):
        url = f"https://api.github.com/repos/{REPO}/{url}"
    r = requests.request(method, url, headers=headers, timeout=300, **kw)
    if r.status_code >= 400:
        raise RuntimeError(f"GitHub {method} failed: {r.status_code} {clean(r.text)}")
    return r


def release(create=False):
    """The draft release that stores the videos. Drafts are visible only to people with write access."""
    for rel in _gh("GET", "releases?per_page=100").json():
        if rel["name"] == CFG["release_name"]:
            if not rel["draft"]:
                raise RuntimeError("The video release is not a draft any more. Set it back to draft first.")
            return rel
    if not create:
        raise RuntimeError("Draft release not found")
    return _gh("POST", "releases", json={
        "tag_name": CFG["release_name"], "name": CFG["release_name"], "draft": True,
        "body": "Private storage for reels waiting for approval. Keep this as a DRAFT."}).json()


def _asset(name):
    for a in _gh("GET", f"releases/{release()['id']}/assets?per_page=100").json():
        if a["name"] == name:
            return a
    raise RuntimeError(f"Video {name} not found on the draft release")


def asset_exists(name):
    rel = next((r for r in _gh("GET", "releases?per_page=100").json() if r["name"] == CFG["release_name"]), None)
    return bool(rel) and any(a["name"] == name and a["state"] == "uploaded" for a in
                             _gh("GET", f"releases/{rel['id']}/assets?per_page=100").json())


def upload_asset(path, name):
    rel = release(create=True)
    for a in _gh("GET", f"releases/{rel['id']}/assets?per_page=100").json():
        if a["name"] == name:
            _gh("DELETE", f"releases/assets/{a['id']}")
    with open(path, "rb") as f:
        _gh("POST", f"https://uploads.github.com/repos/{REPO}/releases/{rel['id']}/assets?name={name}",
            data=f, headers={"Content-Type": "video/mp4"})


def download_asset(name, path):
    r = _gh("GET", _asset(name)["url"], headers={"Accept": "application/octet-stream"}, stream=True)
    with open(path, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk)


def signed_asset_url(name):
    """A link to the draft video that works for a few minutes. Never print or save it."""
    r = _gh("GET", _asset(name)["url"], headers={"Accept": "application/octet-stream"}, allow_redirects=False)
    if "Location" not in r.headers:
        raise RuntimeError("GitHub gave no temporary link for the video")
    return r.headers["Location"]
