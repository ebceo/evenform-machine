"""Official Instagram API: publish a reel, and check the setup without posting."""
import json
import os
import time

import requests

from common import CFG, clean, env, signed_asset_url

# Instagram's "AI info" label: the voice is AI, and unlabelled realistic AI is not recommended to new people.
AI_LABEL = {"is_ai_generated": "true"} if CFG.get("ai_label") else {}


def token_kind():
    """Instagram Login tokens start with IG; Facebook Login tokens start with EAA."""
    return "instagram" if env("IG_ACCESS_TOKEN").startswith("IG") else "facebook"


def api(method, path, **params):
    host = "graph.instagram.com" if token_kind() == "instagram" else "graph.facebook.com"
    params["access_token"] = env("IG_ACCESS_TOKEN")
    where = {"params": params} if method == "GET" else {"data": params}
    r = requests.request(method, f"https://{host}/{CFG['graph_version']}/{path}", timeout=90, **where)
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError(f"Instagram answered {r.status_code} without JSON")
    if "error" in data:
        e = data["error"]
        raise RuntimeError(clean(f"Instagram error {e.get('code')}/{e.get('error_subcode')}: "
                                 f"{e.get('error_user_msg') or e.get('message')}"))
    return data


def token_info():
    """Meta's own description of a Facebook-type token (also used by Unified login): expiry, scopes, accounts."""
    return api("GET", "debug_token", input_token=env("IG_ACCESS_TOKEN")).get("data", {})


def permissions():
    """Permissions a Facebook-type token was given."""
    return sorted(p["permission"] for p in api("GET", "me/permissions").get("data", []) if p.get("status") == "granted")


def _portfolio_accounts():
    """IDs of the Instagram accounts in the business portfolios the token can see, and what went wrong."""
    portfolios, ids, errors = set(), set(), []

    def get(path, **params):
        try:
            return api("GET", path, **params)
        except RuntimeError as e:
            errors.append(f"{path.split('/')[-1]}: {e}")
            return {}
    portfolios.add(get("me", fields="client_business_id").get("client_business_id"))
    portfolios.update(b["id"] for b in get("me/businesses", fields="id").get("data", []))
    for b in portfolios - {None}:
        for edge in ("instagram_business_accounts", "owned_instagram_accounts"):
            ids.update(str(a["id"]) for a in get(f"{b}/{edge}", fields="id").get("data", []))
    return ids, errors


def _linked_accounts():
    """{account ID: username} of every Instagram account a Facebook-type token can use."""
    ids, errors = set(), []
    try:
        for scope in token_info().get("granular_scopes", []):
            if scope.get("scope", "").startswith("instagram_"):
                ids.update(str(i) for i in scope.get("target_ids", []))
    except RuntimeError as e:
        errors.append(str(e))
    try:
        for page in api("GET", "me/accounts", fields="instagram_business_account").get("data", []):
            if page.get("instagram_business_account"):
                ids.add(str(page["instagram_business_account"]["id"]))
    except RuntimeError as e:
        errors.append(str(e))
    found = {}
    for fields in ("user_id,username", "id,username"):  # a Unified login token may stand for the account itself
        try:
            me = api("GET", "me", fields=fields)
        except RuntimeError as e:
            errors.append(str(e))
            continue
        me = (me.get("data") or [me])[0]
        account = me.get("user_id") or me.get("id")
        if account and me.get("username"):
            return {str(account): me["username"]}
        if account:
            ids.add(str(account))
        errors.append(f"/me answered only with: {', '.join(me) or 'nothing'}")
    more, problems = _portfolio_accounts()
    ids |= more
    errors += problems
    for i in sorted(ids):
        try:
            name = api("GET", i, fields="username").get("username")
        except RuntimeError as e:
            errors.append(str(e))
            continue
        if name:
            found[i] = name
    if not found:
        raise RuntimeError("This token gives no Instagram account. " + " / ".join(dict.fromkeys(errors))[-420:])
    return found


def user_id():
    """The account ID: the secret IG_USER_ID, or else looked up with the token."""
    if not env("IG_USER_ID", False):
        if token_kind() != "instagram":
            found = _linked_accounts()
            if len(found) > 1:  # never guess where to post
                raise RuntimeError("This token can use several accounts (" + ", ".join("@" + n for n in found.values())
                                   + "). Save the ID of the right one as the secret IG_USER_ID")
            os.environ["IG_USER_ID"] = next(iter(found))
            return env("IG_USER_ID")
        me = api("GET", "me", fields="user_id")
        me = (me.get("data") or [me])[0]
        if not me.get("user_id"):
            raise RuntimeError("Instagram did not return the account ID")
        os.environ["IG_USER_ID"] = str(me["user_id"])  # clean() hides it from now on
    return env("IG_USER_ID")


def _cover(seconds):
    """The frame shown on the profile. Without it Instagram takes the first one."""
    return {} if seconds is None else {"thumb_offset": str(int(seconds * 1000))}


def _trial(on):
    """A trial reel is shown only to people who don't follow the page. The owner shares it with everyone in the app."""
    return {"trial_params": json.dumps({"graduation_strategy": "MANUAL"})} if on else {}


def _resumable(path, caption, cover=None, trial=False):
    box = api("POST", f"{user_id()}/media", media_type="REELS", upload_type="resumable",
              caption=caption, share_to_feed="true", **AI_LABEL, **_cover(cover), **_trial(trial))
    url = box.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{CFG['graph_version']}/{box['id']}"
    with open(path, "rb") as f:
        r = requests.post(url, data=f, timeout=600, headers={
            "Authorization": f"OAuth {env('IG_ACCESS_TOKEN')}", "offset": "0",
            "file_size": str(os.path.getsize(path))})
    if r.status_code >= 300 or not r.json().get("success", True):
        raise RuntimeError(f"upload refused: {r.status_code} {clean(r.text)}")
    return box["id"]


def _from_link(asset, caption, cover=None, trial=False):
    return api("POST", f"{user_id()}/media", media_type="REELS", video_url=signed_asset_url(asset),
               caption=caption, share_to_feed="true", **AI_LABEL, **_cover(cover), **_trial(trial))["id"]


def status(container):
    return api("GET", container, fields="status_code").get("status_code")


def wait(container, tries=40, delay=15):
    code = None
    for _ in range(tries):
        code = status(container)
        if code in ("FINISHED", "PUBLISHED"):
            return code
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram could not process the video ({code})")
        time.sleep(delay)
    raise RuntimeError(f"Instagram is still processing the video ({code})")


def prepare(path, asset, caption, cover=None, trial=False):
    """Upload the reel and wait until it is ready. Posts nothing. Returns (container id, method used)."""
    try:
        box = _resumable(path, caption, cover, trial)
        wait(box)
        return box, "resumable"
    except Exception as e:
        print(f"Resumable upload did not work ({clean(e)}); using a temporary private link")
    box = _from_link(asset, caption, cover, trial)
    wait(box)
    return box, "temporary link"


def publish(container):
    return api("POST", f"{user_id()}/media_publish", creation_id=container)["id"]


def permalink(media_id):
    return api("GET", media_id, fields="permalink").get("permalink", "")


def ai_label(media_id):
    """What Instagram itself says about the AI label of a published post: on, off or unknown."""
    try:
        on = api("GET", media_id, fields="is_ai_generated").get("is_ai_generated")
    except Exception:  # only a check: it must never disturb publishing
        on = None
    return "unknown" if on is None else "on" if on else "off"


def find_published(caption):
    """After a crash: the recent post with this caption, if there is one."""
    for m in api("GET", f"{user_id()}/media", fields="id,permalink,caption", limit=10).get("data", []):
        if (m.get("caption") or "").strip() == caption.strip():
            return m.get("permalink", "")
    return ""
