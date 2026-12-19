"""Setup check: Telegram, Gemini and Instagram. Run it from GitHub → Actions → check → Run workflow."""
from common import CFG, gemini, ig, load_state, save_state, tg, tg_send

state = load_state()
report = []

me = tg("getMe")
report.append(f"Telegram: ok (@{me['username']})")

try:
    out = gemini('Reply with JSON {"ok": true}', temperature=0)
    report.append(f"Gemini: ok ({out})")
except Exception as e:
    report.append(f"Gemini: ERRORE {str(e)[:200]}")

try:
    acc = ig("GET", CFG["ig_user_id"], fields="username,media_count")
    report.append(f"Instagram: ok (@{acc.get('username')}, {acc.get('media_count')} post)")
    lim = ig("GET", f"{CFG['ig_user_id']}/content_publishing_limit", fields="quota_usage,config")
    report.append(f"Limite pubblicazioni: {lim.get('data', [{}])[0]}")
except Exception as e:
    report.append(f"Instagram: ERRORE {str(e)[:300]}")

text = "🔧 Check della content machine\n" + "\n".join(report)
print(text)
tg_send(state, text)
save_state(state)
