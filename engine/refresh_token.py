"""Weekly: renew the 60-day Instagram token and save it back as the IG_ACCESS_TOKEN secret.

GitHub's built-in token cannot write secrets, so this needs SECRETS_PAT: a fine-grained personal
access token for this repo only, with the "Secrets: read and write" permission.
The new token is passed to gh through stdin and is never printed.
"""
import subprocess
import sys

import requests

from common import REPO, clean, env
from tick import say


def main():
    token = env("IG_ACCESS_TOKEN")
    if not token.startswith("IG"):
        return "This is a Facebook Login token, which this step can't renew. Create an Instagram Login token."
    pat = env("SECRETS_PAT", False)
    if not pat:
        return "The secret SECRETS_PAT is missing, so I can't save a renewed token."
    r = requests.get("https://graph.instagram.com/refresh_access_token", timeout=60,
                     params={"grant_type": "ig_refresh_token", "access_token": token})
    data = r.json()
    if "access_token" not in data:
        return f"Instagram refused: {clean((data.get('error') or {}).get('message'))}"
    saved = subprocess.run(["gh", "secret", "set", "IG_ACCESS_TOKEN", "--repo", REPO], text=True,
                           input=data["access_token"], capture_output=True,
                           env={"PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": "/tmp", "GH_TOKEN": pat})
    if saved.returncode:
        return "The token was renewed but GitHub did not save it. Check that SECRETS_PAT has not expired."
    print(f"Token renewed for {int(data.get('expires_in', 0)) // 86400} days")
    return None


if __name__ == "__main__":
    try:
        problem = main()
    except Exception as e:
        problem = clean(e)
    if problem:
        say(f"⚠️ Instagram token not renewed.\n{problem}\nWithout a renewal it expires 60 days after it was made.")
        sys.exit("Token not renewed, see Telegram")
