"""Daily: render the next posts, have them reviewed, send them to Telegram for ✅/❌.

Keeps a small backlog: if enough posts are already approved or waiting, it sends nothing.
Writes new posts with Gemini when the hand-written queue runs low.
"""
import datetime as dt
import os

from common import CFG, MEDIA_DIR, load_post, load_state, queue_ids, save_state, tg, tg_chat_id
from generate import generate, judge
from render_carousel import render as render_carousel
from sync import sync


def render(post):
    out = os.path.join(MEDIA_DIR, post["id"])
    if post["type"] == "reel":
        if post.get("format") == "ready":  # finished video sent on Telegram
            return [os.path.join(out, "reel.mp4")]
        if post.get("format") == "broll":
            from render_broll import render as render_broll
            return render_broll(post, out)
        from render_reel import render as render_reel
        return render_reel(post, out)
    return render_carousel(post, out)


def score_line(rev):
    if rev.get("overall") is None:
        return "Voto: n/d"
    return (f"Voto {rev['overall']}/10  (hook {rev.get('hook')}, valore {rev.get('value')}, "
            f"CTA {rev.get('cta')}, regole {rev.get('rules')})")


def send_for_review(state, post, files, rev):
    chat = tg_chat_id(state)
    if post["type"] == "reel":
        with open(files[0], "rb") as v:
            tg("sendVideo", chat_id=chat, files={"video": v}, supports_streaming="true")
    else:
        media, handles = [], {}
        for i, path in enumerate(files[:10]):
            handles[f"f{i}"] = open(path, "rb")
            media.append({"type": "photo", "media": f"attach://f{i}"})
        import json
        tg("sendMediaGroup", chat_id=chat, media=json.dumps(media), files=handles)
        for h in handles.values():
            h.close()
    issues = "\n".join(f"• {i}" for i in rev.get("issues", [])[:3])
    fix = f"\nSuggerimento: {rev['fix']}" if rev.get("fix") else ""
    text = (f"{post['id']} · {post['type']} · {post.get('pillar', '')}\n"
            f"{score_line(rev)}\n{issues}{fix}\n\nCaption:\n{post.get('caption', '')[:900]}")
    keyboard = {"inline_keyboard": [[{"text": "✅ Approva", "callback_data": f"ok:{post['id']}"},
                                     {"text": "❌ Scarta", "callback_data": f"no:{post['id']}"}]]}
    tg("sendMessage", chat_id=chat, text=text[:4000], reply_markup=keyboard)


def next_kind(state):
    """Alternate carousels and reels."""
    sent = [p for p in state["posts"].values() if p.get("sent_at")]
    sent.sort(key=lambda p: p["sent_at"])
    return "reel" if sent and sent[-1]["type"] == "carousel" else "carousel"


def main():
    state = sync(load_state())
    waiting = [p for p in state["posts"].values() if p["status"] in ("pending", "approved")]
    want = CFG["review_batch"] - max(0, len(waiting) - CFG["posts_per_day"])
    unsent = [i for i in queue_ids() if i not in state["posts"]]

    if len(unsent) < CFG["queue_low_threshold"]:
        for kind in ("carousel", "reel"):
            try:
                generate(kind, 2)
            except Exception as e:
                print(f"generate {kind} failed: {e}")
        unsent = [i for i in queue_ids() if i not in state["posts"]]

    sent_now = 0
    while sent_now < want and unsent:
        kind = next_kind(state)
        pick = next((i for i in unsent if load_post(i)["type"] == kind), unsent[0])
        unsent.remove(pick)
        post = load_post(pick)
        try:
            files = render(post)
            rev = judge(post)
            send_for_review(state, post, files, rev)
        except Exception as e:
            print(f"{pick} failed: {e}")
            state["posts"][pick] = {"status": "failed", "type": post["type"], "error": str(e)[:300]}
            continue
        state["posts"][pick] = {"status": "pending", "type": post["type"], "score": rev.get("overall"),
                                "sent_at": dt.datetime.utcnow().isoformat()}
        sent_now += 1
        save_state(state)

    if sent_now == 0:
        print("Backlog full or queue empty: nothing sent.")
    save_state(state)


if __name__ == "__main__":
    main()
