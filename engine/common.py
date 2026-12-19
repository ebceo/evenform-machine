"""Shared helpers: config, state, Telegram, Instagram Graph API, Gemini."""
import json
import os
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE_PATH = os.path.join(ROOT, "state", "state.json")
QUEUE_DIR = os.path.join(ROOT, "content", "queue")
MEDIA_DIR = os.path.join(ROOT, "media")

with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as _f:
    CFG = json.load(_f)


def env(name):
    val = os.environ.get(name, "").strip()
    if not val:
        raise SystemExit(f"Missing secret/env var: {name}")
    return val


# ---------------------------------------------------------------- state
def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {"tg_offset": 0, "tg_chat_id": None, "posts": {}}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def load_post(post_id):
    with open(os.path.join(QUEUE_DIR, f"{post_id}.json"), encoding="utf-8") as f:
        return json.load(f)


def queue_ids():
    return sorted(f[:-5] for f in os.listdir(QUEUE_DIR) if f.endswith(".json"))


def media_url(post_id, filename):
    return f"https://raw.githubusercontent.com/{CFG['repo']}/{CFG['branch']}/media/{post_id}/{filename}"


# ---------------------------------------------------------------- telegram
def tg(method, **kwargs):
    token = env("TELEGRAM_BOT_TOKEN")
    files = kwargs.pop("files", None)
    url = f"https://api.telegram.org/bot{token}/{method}"
    if files:
        r = requests.post(url, data=kwargs, files=files, timeout=60)
    else:
        r = requests.post(url, json=kwargs, timeout=60)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram {method} failed: {data.get('description')}")
    return data["result"]


def tg_chat_id(state):
    """The chat that pressed /start on the bot. Found once, then stored."""
    if state.get("tg_chat_id"):
        return state["tg_chat_id"]
    fixed = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if fixed:
        state["tg_chat_id"] = int(fixed)
        return state["tg_chat_id"]
    for upd in tg("getUpdates", timeout=0):
        msg = upd.get("message") or {}
        if msg.get("chat", {}).get("type") == "private":
            state["tg_chat_id"] = msg["chat"]["id"]
            return state["tg_chat_id"]
    raise SystemExit("No Telegram chat yet: open your bot on Telegram and press Start.")


def tg_send(state, text, **kwargs):
    return tg("sendMessage", chat_id=tg_chat_id(state), text=text, parse_mode="HTML",
              disable_web_page_preview=True, **kwargs)


# ---------------------------------------------------------------- instagram
def _ig_hosts():
    token = env("IG_ACCESS_TOKEN")
    # Instagram-login tokens start with IG; Facebook/system-user tokens with EAA.
    if token.startswith("IG"):
        return ["graph.instagram.com", "graph.facebook.com"]
    return ["graph.facebook.com", "graph.instagram.com"]


def ig(method, path, **params):
    token = env("IG_ACCESS_TOKEN")
    last = None
    for host in _ig_hosts():
        url = f"https://{host}/{CFG['graph_version']}/{path}"
        params["access_token"] = token
        r = requests.request(method, url, params=params if method == "GET" else None,
                             data=params if method != "GET" else None, timeout=60)
        data = r.json()
        if "error" not in data:
            return data
        last = data["error"]
        # an auth/host mismatch is worth trying on the other host; anything else is real
        if last.get("code") not in (190, 100, 2500) or last.get("error_subcode"):
            break
    raise RuntimeError(f"Instagram API error on {path}: {last}")


def ig_wait(container_id, tries=30, delay=10):
    for _ in range(tries):
        st = ig("GET", container_id, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Container {container_id} failed: {st}")
        time.sleep(delay)
    raise RuntimeError(f"Container {container_id} not ready in time")


# ---------------------------------------------------------------- gemini
def _gemini_models():
    key = env("GEMINI_API_KEY")
    r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                     params={"key": key, "pageSize": 200}, timeout=60)
    names = [m["name"].split("/", 1)[1] for m in r.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    flash = [n for n in names if "flash" in n and "image" not in n and "tts" not in n and "live" not in n]
    return flash or names


def gemini(prompt, json_out=True, temperature=0.9):
    key = env("GEMINI_API_KEY")
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature}}
    if json_out:
        body["generationConfig"]["responseMimeType"] = "application/json"
    candidates = [CFG["gemini_model"]] + _gemini_models()
    last = None
    for model in candidates:
        for attempt in range(3):
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                params={"key": key}, json=body, timeout=120)
            if r.status_code == 429:
                time.sleep(20 * (attempt + 1))
                continue
            break
        if r.status_code in (404, 400) and "not found" in r.text.lower():
            last = r.text
            continue
        if r.status_code != 200:
            last = r.text
            continue
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text) if json_out else text
    raise RuntimeError(f"Gemini failed: {last[:500] if last else 'no model'}")
