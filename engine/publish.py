"""At each posting time: publish the oldest approved post to Instagram."""
import datetime as dt
import os
import sys

import requests

from common import CFG, MEDIA_DIR, env, ig, ig_wait, load_post, load_state, media_url, save_state, tg_send
from sync import sync

IG = CFG["ig_user_id"]


def publish_carousel(post):
    folder = os.path.join(MEDIA_DIR, post["id"])
    files = sorted(f for f in os.listdir(folder) if f.endswith(".jpg"))
    children = []
    for f in files[:10]:
        c = ig("POST", f"{IG}/media", image_url=media_url(post["id"], f), is_carousel_item="true")
        children.append(c["id"])
    for c in children:
        ig_wait(c, tries=12, delay=5)
    box = ig("POST", f"{IG}/media", media_type="CAROUSEL", children=",".join(children),
             caption=post["caption"])
    ig_wait(box["id"])
    return box["id"]


def publish_reel(post):
    folder = os.path.join(MEDIA_DIR, post["id"])
    cover = media_url(post["id"], "cover.jpg") if os.path.exists(os.path.join(folder, "cover.jpg")) else None
    extra = {"cover_url": cover} if cover else {}
    try:
        # resumable upload: the video bytes go straight to Meta, no public link needed
        box = ig("POST", f"{IG}/media", media_type="REELS", upload_type="resumable",
                 caption=post["caption"], share_to_feed="true", **extra)
        path = os.path.join(folder, "reel.mp4")
        size = os.path.getsize(path)
        upload_uri = box.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{CFG['graph_version']}/{box['id']}"
        with open(path, "rb") as f:
            r = requests.post(upload_uri, data=f, timeout=300, headers={
                "Authorization": f"OAuth {env('IG_ACCESS_TOKEN')}", "offset": "0", "file_size": str(size)})
        if r.status_code >= 300:
            raise RuntimeError(r.text[:300])
    except Exception as e:
        print(f"resumable upload failed ({e}); trying public video_url")
        box = ig("POST", f"{IG}/media", media_type="REELS", video_url=media_url(post["id"], "reel.mp4"),
                 caption=post["caption"], share_to_feed="true", **extra)
    ig_wait(box["id"], tries=60, delay=10)
    return box["id"]


def main():
    state = sync(load_state())
    approved = sorted((p for p in state["posts"].items() if p[1]["status"] == "approved"),
                      key=lambda kv: kv[1].get("approved_at", ""))
    if not approved:
        tg_send(state, "⏰ Orario di pubblicazione: nessun post approvato. Approvane uno dai messaggi sopra.")
        save_state(state)
        return
    pid, meta = approved[0]
    post = load_post(pid)
    try:
        container = publish_reel(post) if post["type"] == "reel" else publish_carousel(post)
        res = ig("POST", f"{IG}/media_publish", creation_id=container)
        info = ig("GET", res["id"], fields="permalink")
        meta.update(status="published", ig_media_id=res["id"], permalink=info.get("permalink"),
                    published_at=dt.datetime.utcnow().isoformat())
        tg_send(state, f"🚀 Pubblicato {pid}\n{info.get('permalink', '')}")
    except Exception as e:
        meta["error"] = str(e)[:500]
        meta["fails"] = meta.get("fails", 0) + 1
        if meta["fails"] >= 3:
            meta["status"] = "failed"
        tg_send(state, f"⚠️ Pubblicazione di {pid} non riuscita (tentativo {meta['fails']}/3):\n{str(e)[:400]}")
        save_state(state)
        sys.exit(1)
    save_state(state)


if __name__ == "__main__":
    main()
