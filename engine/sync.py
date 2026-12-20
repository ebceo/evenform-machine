"""Read Telegram: ✅/❌ button presses, feedback text and simple commands.

Commands: /status  (what's waiting, approved, published)
A message with a .mp4 link (or a video file) becomes a post to approve: see ready.py.
Any plain text you send after pressing ❌ is saved as feedback for the generator.
"""
import datetime as dt

from common import load_state, save_state, tg, tg_chat_id, tg_send


def sync(state):
    chat = tg_chat_id(state)
    updates = tg("getUpdates", offset=state.get("tg_offset", 0), timeout=0)
    for upd in updates:
        state["tg_offset"] = upd["update_id"] + 1
        cq = upd.get("callback_query")
        if cq:
            action, _, pid = cq.get("data", "").partition(":")
            post = state["posts"].get(pid)
            note = "Post non trovato"
            if post and post["status"] in ("pending", "approved", "rejected"):
                if action == "ok":
                    post["status"], note = "approved", "✅ Approvato: esce al prossimo orario"
                    post["approved_at"] = dt.datetime.utcnow().isoformat()
                elif action == "no":
                    post["status"], note = "rejected", "❌ Scartato. Se vuoi, scrivimi perché: lo uso per i prossimi"
                    state["last_rejected"] = pid
            elif post:
                note = f"Già {post['status']}"
            try:
                tg("answerCallbackQuery", callback_query_id=cq["id"], text=note[:190])
            except Exception:
                pass  # presses older than a few minutes can't be answered; the edit below still works
            if post and cq.get("message"):
                try:
                    tg("editMessageText", chat_id=chat, message_id=cq["message"]["message_id"],
                       text=cq["message"].get("text", "") + f"\n\n{note}")
                except Exception:
                    pass
            continue
        msg = upd.get("message") or {}
        if msg.get("chat", {}).get("id") != chat:
            continue  # ignore anyone else who finds the bot
        try:
            from ready import ingest
            if ingest(state, msg):
                continue  # a finished video: sent back for ✅/❌, not saved as feedback
        except Exception as e:
            tg_send(state, f"⚠️ Video non elaborato: {str(e)[:200]}")
            continue
        text = (msg.get("text") or "").strip()
        if text == "/status":
            counts = {}
            for p in state["posts"].values():
                counts[p["status"]] = counts.get(p["status"], 0) + 1
            tg_send(state, "📊 " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "vuoto")
        elif text and not text.startswith("/"):
            state.setdefault("feedback", []).append(
                {"post": state.get("last_rejected"), "note": text, "at": dt.date.today().isoformat()})
            tg_send(state, "📝 Feedback salvato, lo applico ai prossimi post.")
    return state


if __name__ == "__main__":
    s = load_state()
    save_state(sync(s))
